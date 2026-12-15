package com.mymusic.app.engine

import android.content.Context
import com.mymusic.app.data.SpotifyMetadataClient
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.CollectionMetadata
import com.mymusic.app.model.TrackMetadata
import com.mymusic.app.model.TrackStatus
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.io.File
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

data class TrackProgressEvent(
    val index: Int,
    val status: TrackStatus,
    val error: String = "",
)

data class CollectionRunSummary(
    val collectionName: String,
    val outputFolderDisplay: String,
    val total: Int,
    val completed: Int,
    val skipped: Int,
    val failed: Int,
    val cancelled: Int,
)

class AudioEngine(
    private val context: Context,
    private val spotifyClient: SpotifyMetadataClient,
) {
    private val initMutex = Mutex()
    @Volatile
    private var engineInitialized = false
    private val activeProcessIds = java.util.Collections.synchronizedSet(mutableSetOf<String>())
    private val json = Json { ignoreUnknownKeys = true }
    private val ffmpegRunner = AndroidFfmpegRunner(context)
    private val mediaStoreSaver = MediaStoreSaver(context)

    suspend fun ensureInitialized() = withContext(Dispatchers.IO) {
        if (engineInitialized) return@withContext
        initMutex.withLock {
            if (!engineInitialized) {
                val appCtx = context.applicationContext
                val prefs = appCtx.getSharedPreferences("mymusic_engine", Context.MODE_PRIVATE)
                val bundledTag = prefs.getString("bundled_ytdlp_tag", null)
                if (bundledTag != BUNDLED_YTDLP_TAG) {
                    val oldBin = File(appCtx.noBackupFilesDir, "youtubedl-android/yt-dlp/yt-dlp")
                    if (oldBin.exists()) {
                        oldBin.delete()
                    }
                }
                YoutubeDL.getInstance().init(appCtx)
                FFmpeg.getInstance().init(appCtx)
                if (bundledTag != BUNDLED_YTDLP_TAG) {
                    prefs.edit().putString("bundled_ytdlp_tag", BUNDLED_YTDLP_TAG).apply()
                }
                engineInitialized = true
            }
        }
    }

    suspend fun currentYtDlpVersion(): String = withContext(Dispatchers.IO) {
        ensureInitialized()
        YoutubeDL.getInstance().versionName(context.applicationContext) ?: BUNDLED_YTDLP_TAG
    }

    suspend fun updateYtDlp(): String = withContext(Dispatchers.IO) {
        ensureInitialized()
        val status = YoutubeDL.getInstance().updateYoutubeDL(
            context.applicationContext,
            YoutubeDL.UpdateChannel.STABLE,
        )
        val ver = YoutubeDL.getInstance().versionName(context.applicationContext) ?: BUNDLED_YTDLP_TAG
        when (status) {
            YoutubeDL.UpdateStatus.DONE -> "Engine updated ($ver)"
            YoutubeDL.UpdateStatus.ALREADY_UP_TO_DATE -> "Already up to date ($ver)"
            null -> "Status tidak diketahui ($ver)"
        }
    }

    companion object {
        const val BUNDLED_YTDLP_TAG = "2026.12.06"

        fun normalizeTargetIndices(totalTracks: Int, targetIndices: Collection<Int>?): Set<Int>? {
            if (targetIndices == null) return null
            return targetIndices.asSequence()
                .filter { it in 0 until totalTracks }
                .sorted()
                .toSet()
        }
    }

    fun cancelAll(cancelFlag: AtomicBoolean) {
        cancelFlag.set(true)
        synchronized(activeProcessIds) {
            activeProcessIds.forEach { pid ->
                runCatching { YoutubeDL.getInstance().destroyProcessById(pid) }
            }
            activeProcessIds.clear()
        }
    }

    suspend fun downloadCollection(
        collection: CollectionMetadata,
        settings: AppSettings,
        cancelFlag: AtomicBoolean,
        onTrackProgress: (TrackProgressEvent) -> Unit,
        onLog: (String) -> Unit,
        targetIndices: Collection<Int>? = null,
    ): CollectionRunSummary = withContext(Dispatchers.IO) {
        ensureInitialized()

        val folderName = NamingHelper.collectionFolderName(collection)
        val manifestDir = File(context.filesDir, "manifests")
        val manifest = DownloadManifest(File(manifestDir, "${collection.spotifyId}.json"))

        val total = collection.tracks.size
        val normalizedTargets = normalizeTargetIndices(total, targetIndices)
        val effectiveTotal = normalizedTargets?.size ?: total
        val padWidth = maxOf(2, total.coerceAtLeast(1).toString().length)
        var completed = 0
        var skipped = 0
        var failed = 0
        var cancelled = 0

        for ((idx, track) in collection.tracks.withIndex()) {
            if (normalizedTargets != null && idx !in normalizedTargets) {
                continue
            }
            if (cancelFlag.get()) {
                onTrackProgress(TrackProgressEvent(idx, TrackStatus.CANCELLED))
                cancelled++
                continue
            }

            val filename = NamingHelper.buildTrackFilename(track, settings, padWidth)
            val alreadyInLibrary = mediaStoreSaver.existsInMusicLibrary(folderName, filename)
            if (alreadyInLibrary || (manifest.isCompleted(track) && mediaStoreSaver.existsInMusicLibrary(
                    folderName,
                    manifest.recordedFilename(track) ?: filename,
                ))
            ) {
                onTrackProgress(TrackProgressEvent(idx, TrackStatus.SKIPPED))
                skipped++
                continue
            }

            onTrackProgress(TrackProgressEvent(idx, TrackStatus.QUEUED))
            try {
                processSingleTrack(
                    idx = idx,
                    track = track,
                    folderName = folderName,
                    filename = filename,
                    settings = settings,
                    manifest = manifest,
                    cancelFlag = cancelFlag,
                    onTrackProgress = onTrackProgress,
                )
                onLog("[OK] ${track.title} - ${track.artistsText}")
                completed++
            } catch (_: CancelledDownloadException) {
                onTrackProgress(TrackProgressEvent(idx, TrackStatus.CANCELLED))
                cancelled++
            } catch (ex: Exception) {
                val msg = ex.message ?: ex.javaClass.simpleName
                onLog("[GAGAL] ${track.title}: $msg")
                onTrackProgress(TrackProgressEvent(idx, TrackStatus.FAILED, msg))
                failed++
            }
        }

        CollectionRunSummary(
            collectionName = collection.name,
            outputFolderDisplay = "Music/MyMusic/$folderName",
            total = total,
            completed = completed,
            skipped = skipped,
            failed = failed,
            cancelled = cancelled,
        )
    }

    private suspend fun processSingleTrack(
        idx: Int,
        track: TrackMetadata,
        folderName: String,
        filename: String,
        settings: AppSettings,
        manifest: DownloadManifest,
        cancelFlag: AtomicBoolean,
        onTrackProgress: (TrackProgressEvent) -> Unit,
    ) {
        if (cancelFlag.get()) throw CancelledDownloadException()

        val tempDir = File(context.cacheDir, "track_${UUID.randomUUID()}")
        tempDir.mkdirs()
        try {
            onTrackProgress(TrackProgressEvent(idx, TrackStatus.DOWNLOADING))
            val videoUrl = findBestYoutubeUrl(track, settings, cancelFlag)
            if (cancelFlag.get()) throw CancelledDownloadException()

            val downloadedSource = downloadBestAudio(videoUrl, tempDir, cancelFlag)
            if (cancelFlag.get()) throw CancelledDownloadException()

            onTrackProgress(TrackProgressEvent(idx, TrackStatus.TAGGING))
            val enrichedTrack = if (track.needsEnrichment) {
                spotifyClient.enrichTrack(
                    track = track,
                    clientId = settings.spotifyClientId,
                    clientSecret = settings.spotifyClientSecret,
                )
            } else {
                track
            }

            val coverFile = spotifyClient.fetchCoverBytes(enrichedTrack.coverUrl)?.let { bytes ->
                File(tempDir, "cover.jpg").apply { writeBytes(bytes) }
            }

            if (cancelFlag.get()) throw CancelledDownloadException()

            onTrackProgress(TrackProgressEvent(idx, TrackStatus.CONVERTING))
            val converted = File(tempDir, "output.${settings.audioFormat.extension}")
            ffmpegRunner.transcodeAndTag(
                inputAudio = downloadedSource,
                outputAudio = converted,
                settings = settings,
                track = enrichedTrack,
                coverFile = coverFile,
            )

            mediaStoreSaver.saveToMusicLibrary(
                sourceFile = converted,
                folderName = folderName,
                filename = filename,
                format = settings.audioFormat,
            )
            manifest.markCompleted(track, filename)
            onTrackProgress(TrackProgressEvent(idx, TrackStatus.DONE))
        } finally {
            tempDir.deleteRecursively()
        }
    }

    private fun findBestYoutubeUrl(
        track: TrackMetadata,
        settings: AppSettings,
        cancelFlag: AtomicBoolean,
    ): String {
        val query = "ytsearch5:${track.title} ${track.primaryArtist} audio"
        val pid = "search_${UUID.randomUUID()}"
        val request = YoutubeDLRequest(query).apply {
            addOption("--dump-single-json")
            addOption("--skip-download")
            addOption("--no-warnings")
            addOption("--quiet")
            addOption("--no-playlist")
        }

        val response = executeWithCancel(request, pid, cancelFlag)
        val root = json.parseToJsonElement(response.out).jsonObject
        val entries = root["entries"]?.jsonArray?.mapNotNull { el ->
            val obj = el as? JsonObject ?: return@mapNotNull null
            val url = (obj["webpage_url"] ?: obj["url"])?.jsonPrimitive?.contentOrNull.orEmpty()
            YtSearchCandidate(
                title = obj["title"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                uploader = (obj["uploader"] ?: obj["channel"])?.jsonPrimitive?.contentOrNull.orEmpty(),
                durationSec = obj["duration"]?.jsonPrimitive?.doubleOrNull,
                url = url,
            )
        }.orEmpty()

        val chosen = CandidateMatcher.selectBestCandidate(
            entries = entries,
            track = track,
            useClosestMatch = settings.useClosestMatch,
        )
        return chosen.url
    }

    private fun downloadBestAudio(
        videoUrl: String,
        tempDir: File,
        cancelFlag: AtomicBoolean,
    ): File {
        val outTpl = File(tempDir, "source.%(ext)s").absolutePath
        val attempts = listOf<String?>(
            null,
            "youtube:player_client=android_vr,ios",
            "youtube:player_client=tv,web_safari",
        )

        var lastError: Exception? = null
        for (extractorArg in attempts) {
            if (cancelFlag.get()) throw CancelledDownloadException()
            tempDir.listFiles { f -> f.name.startsWith("source.") }?.forEach { it.delete() }

            val pid = "dl_${UUID.randomUUID()}"
            val req = YoutubeDLRequest(videoUrl).apply {
                addOption("-f", "bestaudio/best")
                addOption("-o", outTpl)
                addOption("--no-playlist")
                addOption("--no-warnings")
                addOption("--retries", "3")
                addOption("--fragment-retries", "3")
                if (extractorArg != null) {
                    addOption("--extractor-args", extractorArg)
                }
            }
            try {
                executeWithCancel(req, pid, cancelFlag)
                lastError = null
                break
            } catch (ex: CancelledDownloadException) {
                throw ex
            } catch (ex: Exception) {
                lastError = ex
            }
        }

        if (lastError != null) throw lastError

        return tempDir.listFiles { f ->
            f.isFile && f.name.startsWith("source.") && !f.name.endsWith(".part") && !f.name.endsWith(".ytdl")
        }?.firstOrNull()
            ?: throw IllegalStateException("File audio sumber tidak ditemukan setelah unduhan yt-dlp.")
    }

    private fun executeWithCancel(
        request: YoutubeDLRequest,
        processId: String,
        cancelFlag: AtomicBoolean,
    ) = try {
        activeProcessIds += processId
        if (cancelFlag.get()) throw CancelledDownloadException()
        YoutubeDL.getInstance().execute(request, processId, null)
    } catch (ex: YoutubeDL.CanceledException) {
        throw CancelledDownloadException()
    } finally {
        activeProcessIds -= processId
    }

    private class CancelledDownloadException : RuntimeException("Download cancelled")
}
