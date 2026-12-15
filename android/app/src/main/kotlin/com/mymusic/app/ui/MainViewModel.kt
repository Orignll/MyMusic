package com.mymusic.app.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.mymusic.app.data.SettingsRepository
import com.mymusic.app.data.SpotifyMetadataClient
import com.mymusic.app.engine.AudioEngine
import com.mymusic.app.engine.DownloadForegroundService
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.CollectionMetadata
import com.mymusic.app.model.TrackStatus
import com.mymusic.app.model.TrackUiItem
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.concurrent.atomic.AtomicBoolean

enum class AppTab {
    DOWNLOADER,
    SETTINGS,
}

data class MainUiState(
    val activeTab: AppTab = AppTab.DOWNLOADER,
    val urlInput: String = "",
    val queue: List<String> = emptyList(),
    val isPreviewLoading: Boolean = false,
    val loadingMessage: String = "",
    val previewError: String? = null,
    val previewedUrl: String = "",
    val collection: CollectionMetadata? = null,
    val coverBytes: ByteArray? = null,
    val tracks: List<TrackUiItem> = emptyList(),
    val isSelectionMode: Boolean = false,
    val selectedIndices: Set<Int> = emptySet(),
    val activeBatchIndices: Set<Int> = emptySet(),
    val activeBatchFinishedCount: Int = 0,
    val isDownloading: Boolean = false,
    val footerStatus: String = "Idle",
    val logs: List<String> = emptyList(),
    val showLogs: Boolean = false,
    val settings: AppSettings = AppSettings(),
    val settingsSavedMessage: String = "",
    val engineVersion: String = AudioEngine.BUNDLED_YTDLP_TAG,
    val isUpdatingEngine: Boolean = false,
    val engineUpdateMessage: String = "",
) {
    val apiConfigured: Boolean
        get() = settings.spotifyClientId.isNotBlank() && settings.spotifyClientSecret.isNotBlank()

    val finishedCount: Int
        get() = tracks.count { TrackSelectionHelper.isTerminalStatus(it.status) }

    val progressTotalCount: Int
        get() = if (isDownloading && activeBatchIndices.isNotEmpty()) {
            activeBatchIndices.size
        } else {
            tracks.size
        }

    val progressFinishedCount: Int
        get() = if (isDownloading && activeBatchIndices.isNotEmpty()) {
            activeBatchFinishedCount
        } else {
            finishedCount
        }
}

class MainViewModel(application: Application) : AndroidViewModel(application) {
    private val settingsRepo = SettingsRepository(application)
    private val spotifyClient = SpotifyMetadataClient()
    private val audioEngine = AudioEngine(application, spotifyClient)

    private val _uiState = MutableStateFlow(MainUiState(settings = settingsRepo.load()))
    val uiState: StateFlow<MainUiState> = _uiState.asStateFlow()

    private var activeJob: Job? = null
    private var cancelFlag = AtomicBoolean(false)
    private val pendingTrackBatches = ArrayDeque<List<Int>>()

    fun selectTab(tab: AppTab) {
        _uiState.update { it.copy(activeTab = tab, settingsSavedMessage = "") }
    }

    fun updateUrlInput(text: String) {
        _uiState.update { it.copy(urlInput = text) }
    }

    fun toggleLogs() {
        _uiState.update { it.copy(showLogs = !it.showLogs) }
    }

    fun saveSettings(newSettings: AppSettings) {
        val normalized = if (newSettings.audioFormat.name == "OPUS") {
            newSettings.copy(sampleRateHz = 48000)
        } else {
            newSettings
        }
        settingsRepo.save(normalized)
        _uiState.update {
            it.copy(
                settings = normalized,
                settingsSavedMessage = "Settings saved",
            )
        }
        appendLog("Pengaturan disimpan.")
    }

    fun updateYtDlpEngine() {
        if (_uiState.value.isUpdatingEngine || _uiState.value.isDownloading) return
        viewModelScope.launch {
            _uiState.update {
                it.copy(isUpdatingEngine = true, engineUpdateMessage = "Checking for updates...")
            }
            try {
                val msg = audioEngine.updateYtDlp()
                val ver = audioEngine.currentYtDlpVersion()
                _uiState.update {
                    it.copy(
                        isUpdatingEngine = false,
                        engineVersion = ver,
                        engineUpdateMessage = msg,
                    )
                }
                appendLog(msg)
            } catch (ex: Exception) {
                val err = "Update gagal: ${ex.message ?: ex.javaClass.simpleName}"
                _uiState.update {
                    it.copy(isUpdatingEngine = false, engineUpdateMessage = err)
                }
                appendLog(err)
            }
        }
    }

    fun previewFromInput() {
        val raw = _uiState.value.urlInput.trim()
        if (raw.isEmpty() || _uiState.value.isPreviewLoading || _uiState.value.isDownloading) return
        val firstUrl = raw.split(Regex("\\s+")).first()

        viewModelScope.launch {
            pendingTrackBatches.clear()
            _uiState.update {
                it.copy(
                    isPreviewLoading = true,
                    loadingMessage = "Fetching Spotify preview...",
                    previewError = null,
                    isSelectionMode = false,
                    selectedIndices = emptySet(),
                    activeBatchIndices = emptySet(),
                    activeBatchFinishedCount = 0,
                    footerStatus = "Loading preview...",
                )
            }
            try {
                val cfg = _uiState.value.settings
                val col = spotifyClient.fetch(
                    urlOrUri = firstUrl,
                    clientId = cfg.spotifyClientId,
                    clientSecret = cfg.spotifyClientSecret,
                )
                val coverUrl = col.coverUrl ?: col.tracks.firstOrNull { !it.coverUrl.isNullOrBlank() }?.coverUrl
                val cover = spotifyClient.fetchCoverBytes(coverUrl)

                val items = col.tracks.mapIndexed { idx, track ->
                    TrackUiItem(index = idx, track = track, status = TrackStatus.READY)
                }
                _uiState.update {
                    it.copy(
                        isPreviewLoading = false,
                        previewedUrl = firstUrl,
                        collection = col,
                        coverBytes = cover,
                        tracks = items,
                        footerStatus = "Preview ready: '${col.name}' (${col.tracks.size} tracks).",
                    )
                }
                appendLog("Preview '${col.name}': ${col.tracks.size} lagu siap diunduh.")
            } catch (ex: Exception) {
                val msg = ex.message ?: "Gagal memuat preview Spotify."
                _uiState.update {
                    it.copy(
                        isPreviewLoading = false,
                        previewError = msg,
                        footerStatus = "Preview error: $msg",
                    )
                }
                appendLog("Preview error: $msg")
            }
        }
    }

    fun enqueueOrDownload() {
        val state = _uiState.value
        val raw = state.urlInput.trim()

        if (raw.isEmpty()) {
            if (state.collection != null && !state.isDownloading) {
                startPreloadedDownload(state.collection, state.coverBytes)
            }
            return
        }

        val tokens = raw.split(Regex("\\s+")).map { it.trim() }.filter { it.isNotEmpty() }
        if (tokens.size == 1 &&
            state.collection != null &&
            tokens.first() == state.previewedUrl &&
            !state.isDownloading
        ) {
            _uiState.update { it.copy(urlInput = "") }
            startPreloadedDownload(state.collection, state.coverBytes)
            return
        }

        _uiState.update {
            it.copy(
                urlInput = "",
                queue = it.queue + tokens,
            )
        }
        if (!state.isDownloading) {
            processNextInQueue()
        }
    }

    fun startPreviewedDownload() {
        val state = _uiState.value
        val col = state.collection ?: return
        if (state.isDownloading) return
        pendingTrackBatches.clear()
        _uiState.update {
            it.copy(
                urlInput = "",
                isSelectionMode = false,
                selectedIndices = emptySet(),
            )
        }
        startPreloadedDownload(col, state.coverBytes)
    }

    fun enterOrToggleSelectionOnLongPress(index: Int) {
        _uiState.update { state ->
            val nextSelected = TrackSelectionHelper.enterOrToggleOnLongPress(
                isSelectionMode = state.isSelectionMode,
                selectedIndices = state.selectedIndices,
                index = index,
                totalTracks = state.tracks.size,
            )
            state.copy(
                isSelectionMode = true,
                selectedIndices = nextSelected,
            )
        }
    }

    fun toggleTrackSelection(index: Int) {
        _uiState.update { state ->
            if (!state.isSelectionMode) return@update state
            val nextSelected = TrackSelectionHelper.toggleIndex(
                selectedIndices = state.selectedIndices,
                index = index,
                totalTracks = state.tracks.size,
            )
            state.copy(selectedIndices = nextSelected)
        }
    }

    fun selectAllTracks() {
        _uiState.update { state ->
            state.copy(
                isSelectionMode = true,
                selectedIndices = TrackSelectionHelper.selectAll(state.tracks.size),
            )
        }
    }

    fun clearTrackSelection() {
        _uiState.update { state ->
            state.copy(selectedIndices = emptySet())
        }
    }

    fun exitSelectionMode() {
        _uiState.update { state ->
            state.copy(
                isSelectionMode = false,
                selectedIndices = emptySet(),
            )
        }
    }

    fun downloadSingleTrack(index: Int) {
        enqueueTrackSubset(listOf(index))
    }

    fun downloadSelectedTracks() {
        val selected = _uiState.value.selectedIndices.sorted()
        if (selected.isEmpty()) return
        exitSelectionMode()
        enqueueTrackSubset(selected)
    }

    private fun enqueueTrackSubset(indices: List<Int>) {
        val state = _uiState.value
        val collection = state.collection ?: return
        val newIndices = TrackSelectionHelper.filterQueueableIndices(
            requestedIndices = indices,
            totalTracks = collection.tracks.size,
            activeIndices = state.activeBatchIndices,
            pendingBatches = pendingTrackBatches.toList(),
        )
        if (newIndices.isEmpty()) return

        val queuedSet = newIndices.toSet()
        _uiState.update { st ->
            st.copy(
                previewError = null,
                tracks = TrackSelectionHelper.applyStatusForIndices(
                    tracks = st.tracks,
                    indices = queuedSet,
                    status = TrackStatus.QUEUED,
                    error = "",
                ),
            )
        }

        if (state.isDownloading) {
            pendingTrackBatches.addLast(newIndices)
            val msg = if (newIndices.size == 1) {
                "Lagu #${newIndices.first() + 1} masuk antrian."
            } else {
                "${newIndices.size} lagu terpilih masuk antrian."
            }
            _uiState.update { it.copy(footerStatus = msg) }
            appendLog(msg)
        } else {
            launchDownload(
                url = "",
                preloaded = collection,
                preloadedCover = state.coverBytes,
                targetIndices = newIndices,
            )
        }
    }

    fun clearQueue() {
        _uiState.update { it.copy(queue = emptyList()) }
    }

    fun stopDownloads() {
        val strandedIndices = pendingTrackBatches.flatten().toSet()
        pendingTrackBatches.clear()
        _uiState.update { st ->
            st.copy(
                queue = emptyList(),
                tracks = TrackSelectionHelper.applyStatusForIndices(
                    tracks = st.tracks,
                    indices = strandedIndices,
                    status = TrackStatus.CANCELLED,
                ),
                footerStatus = "Stopping...",
            )
        }
        audioEngine.cancelAll(cancelFlag)
        DownloadForegroundService.stop(getApplication())
    }

    private fun processNextInQueue() {
        val nextUrl = _uiState.value.queue.firstOrNull()
        if (nextUrl == null) {
            _uiState.update {
                it.copy(
                    isDownloading = false,
                    activeBatchIndices = emptySet(),
                    activeBatchFinishedCount = 0,
                )
            }
            DownloadForegroundService.stop(getApplication())
            return
        }
        _uiState.update { it.copy(queue = it.queue.drop(1)) }
        launchDownload(url = nextUrl, preloaded = null, preloadedCover = null)
    }

    private fun startPreloadedDownload(collection: CollectionMetadata, cover: ByteArray?) {
        launchDownload(url = "", preloaded = collection, preloadedCover = cover)
    }

    private fun launchDownload(
        url: String,
        preloaded: CollectionMetadata?,
        preloadedCover: ByteArray?,
        targetIndices: List<Int>? = null,
    ) {
        activeJob?.cancel()
        cancelFlag = AtomicBoolean(false)
        val context = getApplication<Application>()

        activeJob = viewModelScope.launch {
            var currentUrl = url
            var currentPreloaded = preloaded
            var currentCover = preloadedCover
            var currentTargets = targetIndices

            while (true) {
                executeDownloadTask(
                    context = context,
                    url = currentUrl,
                    preloaded = currentPreloaded,
                    preloadedCover = currentCover,
                    targetIndices = currentTargets,
                )

                if (cancelFlag.get()) break

                val nextBatch = if (pendingTrackBatches.isNotEmpty() && _uiState.value.collection != null) {
                    pendingTrackBatches.removeFirst()
                } else {
                    null
                }
                if (nextBatch != null) {
                    currentUrl = ""
                    currentPreloaded = _uiState.value.collection
                    currentCover = _uiState.value.coverBytes
                    currentTargets = nextBatch
                    continue
                }

                val nextQueuedUrl = _uiState.value.queue.firstOrNull()
                if (nextQueuedUrl != null) {
                    _uiState.update { it.copy(queue = it.queue.drop(1)) }
                    currentUrl = nextQueuedUrl
                    currentPreloaded = null
                    currentCover = null
                    currentTargets = null
                    continue
                }

                break
            }

            _uiState.update {
                it.copy(
                    isDownloading = false,
                    activeBatchIndices = emptySet(),
                    activeBatchFinishedCount = 0,
                )
            }
            DownloadForegroundService.stop(context)
        }
    }

    private suspend fun executeDownloadTask(
        context: Application,
        url: String,
        preloaded: CollectionMetadata?,
        preloadedCover: ByteArray?,
        targetIndices: List<Int>?,
    ) {
        val requestedSet = targetIndices?.toSet()
        _uiState.update {
            it.copy(
                isDownloading = true,
                previewError = null,
                isSelectionMode = if (requestedSet == null) false else it.isSelectionMode,
                selectedIndices = if (requestedSet == null) emptySet() else it.selectedIndices,
                activeBatchIndices = requestedSet ?: emptySet(),
                activeBatchFinishedCount = 0,
                loadingMessage = "Fetching Spotify metadata...",
                footerStatus = "Starting download...",
            )
        }

        try {
            val cfg = _uiState.value.settings
            val collection = preloaded ?: spotifyClient.fetch(
                urlOrUri = url,
                clientId = cfg.spotifyClientId,
                clientSecret = cfg.spotifyClientSecret,
            )
            val cover = preloadedCover ?: run {
                val coverUrl = collection.coverUrl
                    ?: collection.tracks.firstOrNull { !it.coverUrl.isNullOrBlank() }?.coverUrl
                spotifyClient.fetchCoverBytes(coverUrl)
            }

            val targetSet = requestedSet?.filter { it in collection.tracks.indices }?.toSet()
            val batchTotal = targetSet?.size ?: collection.tracks.size
            val initialTracks = if (targetSet != null && _uiState.value.tracks.size == collection.tracks.size) {
                TrackSelectionHelper.applyStatusForIndices(
                    tracks = _uiState.value.tracks,
                    indices = targetSet,
                    status = TrackStatus.QUEUED,
                    error = "",
                )
            } else {
                collection.tracks.mapIndexed { idx, t ->
                    val status = if (targetSet == null || idx in targetSet) {
                        TrackStatus.QUEUED
                    } else {
                        TrackStatus.READY
                    }
                    TrackUiItem(index = idx, track = t, status = status)
                }
            }
            val activeIndices = targetSet ?: collection.tracks.indices.toSet()

            _uiState.update {
                it.copy(
                    collection = collection,
                    coverBytes = cover,
                    tracks = initialTracks,
                    activeBatchIndices = activeIndices,
                    activeBatchFinishedCount = 0,
                    footerStatus = if (targetSet != null && batchTotal == 1) {
                        "Downloading '${collection.tracks[targetSet.first()].title}'..."
                    } else {
                        "Downloading $batchTotal track(s)..."
                    },
                )
            }

            DownloadForegroundService.updateProgress(
                context = context,
                title = "MyMusic · ${collection.name}",
                text = "Menyiapkan $batchTotal lagu...",
                progress = 0,
                max = batchTotal.coerceAtLeast(1),
            )

            val summary = audioEngine.downloadCollection(
                collection = collection,
                settings = cfg,
                cancelFlag = cancelFlag,
                targetIndices = targetIndices,
                onTrackProgress = { evt ->
                    _uiState.update { st ->
                        val updated = st.tracks.map { item ->
                            if (item.index == evt.index) {
                                item.copy(status = evt.status, error = evt.error)
                            } else {
                                item
                            }
                        }
                        val batchFinished = updated.count {
                            it.index in activeIndices && TrackSelectionHelper.isTerminalStatus(it.status)
                        }
                        DownloadForegroundService.updateProgress(
                            context = context,
                            title = "MyMusic · ${collection.name}",
                            text = "$batchFinished / $batchTotal selesai",
                            progress = batchFinished,
                            max = batchTotal.coerceAtLeast(1),
                        )
                        st.copy(
                            tracks = updated,
                            activeBatchFinishedCount = batchFinished,
                        )
                    }
                },
                onLog = { line -> appendLog(line) },
            )

            val doneFooter = when {
                targetSet != null && batchTotal == 1 -> {
                    val title = collection.tracks[targetSet.first()].title
                    "Selesai '$title': ${summary.completed} ok, ${summary.skipped} skip, ${summary.failed} gagal"
                }
                targetSet != null -> {
                    "Selesai $batchTotal lagu dari '${summary.collectionName}': ${summary.completed} ok, ${summary.skipped} skip, ${summary.failed} gagal (${summary.outputFolderDisplay})"
                }
                else -> {
                    "Selesai '${summary.collectionName}': ${summary.completed} ok, ${summary.skipped} skip, ${summary.failed} gagal (${summary.outputFolderDisplay})"
                }
            }
            _uiState.update { it.copy(footerStatus = doneFooter) }
        } catch (ex: Exception) {
            val msg = ex.message ?: "Download failed"
            _uiState.update {
                it.copy(
                    previewError = msg,
                    footerStatus = "Error: $msg",
                )
            }
            appendLog("Error: $msg")
        }
    }

    private fun appendLog(line: String) {
        _uiState.update { st ->
            st.copy(logs = (st.logs + line).takeLast(120))
        }
    }
}
