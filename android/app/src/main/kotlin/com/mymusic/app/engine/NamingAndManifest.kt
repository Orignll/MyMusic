package com.mymusic.app.engine

import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.CollectionMetadata
import com.mymusic.app.model.FilenamePattern
import com.mymusic.app.model.ResourceKind
import com.mymusic.app.model.TrackMetadata
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File

object NamingHelper {
    private val invalidCharsRegex = Regex("[<>:\"/\\\\|?*\\x00-\\x1f]")
    private val whitespaceRegex = Regex("\\s+")

    fun sanitizeFilename(name: String, maxLength: Int = 140): String {
        var cleaned = invalidCharsRegex.replace(name.trim(), "_")
        cleaned = whitespaceRegex.replace(cleaned, " ").trim(' ', '.')
        if (cleaned.isEmpty()) cleaned = "untitled"
        if (cleaned.length > maxLength) {
            cleaned = cleaned.take(maxLength).trimEnd(' ', '.').ifEmpty { "untitled" }
        }
        return cleaned
    }

    fun buildTrackFilename(track: TrackMetadata, settings: AppSettings, padWidth: Int = 2): String {
        val title = track.title.ifBlank { "Unknown Title" }
        val artist = track.artistsText

        val core = when (settings.filenamePattern) {
            FilenamePattern.ARTIST_TITLE -> "$artist - $title"
            FilenamePattern.TITLE_ONLY -> title
            FilenamePattern.TITLE_ARTIST -> "$title - $artist"
        }

        val stem = if (settings.includeTrackNumber) {
            val prefix = track.trackNumber.coerceAtLeast(1).toString().padStart(padWidth, '0')
            "$prefix. $core"
        } else {
            core
        }

        return "${sanitizeFilename(stem)}.${settings.audioFormat.extension}"
    }

    fun collectionFolderName(collection: CollectionMetadata): String {
        if (collection.kind == ResourceKind.TRACK) return "MyMusic"
        return sanitizeFilename(collection.name.ifBlank { collection.spotifyId })
    }
}

@Serializable
private data class ManifestPayload(
    val version: Int = 1,
    val completed: Map<String, String> = emptyMap(),
)

class DownloadManifest(private val manifestFile: File) {
    private val json = Json {
        prettyPrint = true
        ignoreUnknownKeys = true
    }
    private val completed: MutableMap<String, String> = load()

    private fun load(): MutableMap<String, String> {
        if (!manifestFile.exists()) return mutableMapOf()
        return runCatching {
            val parsed = json.decodeFromString<ManifestPayload>(manifestFile.readText(Charsets.UTF_8))
            parsed.completed.toMutableMap()
        }.getOrDefault(mutableMapOf())
    }

    @Synchronized
    fun isCompleted(track: TrackMetadata): Boolean {
        return completed.containsKey(trackKey(track))
    }

    @Synchronized
    fun recordedFilename(track: TrackMetadata): String? {
        return completed[trackKey(track)]
    }

    @Synchronized
    fun markCompleted(track: TrackMetadata, filename: String) {
        completed[trackKey(track)] = filename
        manifestFile.parentFile?.mkdirs()
        manifestFile.writeText(json.encodeToString(ManifestPayload(completed = completed)), Charsets.UTF_8)
    }

    companion object {
        fun trackKey(track: TrackMetadata): String {
            return if (track.spotifyId.isNotBlank()) {
                track.spotifyId
            } else {
                "${track.trackNumber}:${track.title}:${track.artistsText}"
            }
        }
    }
}
