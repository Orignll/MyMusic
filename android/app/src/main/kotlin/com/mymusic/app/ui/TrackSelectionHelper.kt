package com.mymusic.app.ui

import com.mymusic.app.model.TrackStatus
import com.mymusic.app.model.TrackUiItem

/** Pure state transition helpers for multi-select and subset track downloads. */
object TrackSelectionHelper {

    fun isTerminalStatus(status: TrackStatus): Boolean =
        status == TrackStatus.DONE ||
            status == TrackStatus.SKIPPED ||
            status == TrackStatus.FAILED ||
            status == TrackStatus.CANCELLED

    fun canDownloadSingle(status: TrackStatus): Boolean =
        status == TrackStatus.READY ||
            status == TrackStatus.FAILED ||
            status == TrackStatus.CANCELLED

    fun enterOrToggleOnLongPress(
        isSelectionMode: Boolean,
        selectedIndices: Set<Int>,
        index: Int,
        totalTracks: Int,
    ): Set<Int> {
        if (index !in 0 until totalTracks) return selectedIndices
        return if (!isSelectionMode) {
            setOf(index)
        } else {
            toggleIndex(selectedIndices, index, totalTracks)
        }
    }

    fun toggleIndex(
        selectedIndices: Set<Int>,
        index: Int,
        totalTracks: Int,
    ): Set<Int> {
        if (index !in 0 until totalTracks) return selectedIndices
        return if (index in selectedIndices) {
            selectedIndices - index
        } else {
            selectedIndices + index
        }
    }

    fun selectAll(totalTracks: Int): Set<Int> =
        if (totalTracks <= 0) emptySet() else (0 until totalTracks).toSet()

    fun filterQueueableIndices(
        requestedIndices: Collection<Int>,
        totalTracks: Int,
        activeIndices: Set<Int>,
        pendingBatches: List<List<Int>>,
    ): List<Int> {
        val pendingSet = HashSet<Int>()
        pendingBatches.forEach { batch -> pendingSet.addAll(batch) }
        return requestedIndices.asSequence()
            .filter { it in 0 until totalTracks }
            .distinct()
            .filter { it !in activeIndices && it !in pendingSet }
            .sorted()
            .toList()
    }

    fun applyStatusForIndices(
        tracks: List<TrackUiItem>,
        indices: Set<Int>,
        status: TrackStatus,
        error: String = "",
    ): List<TrackUiItem> {
        if (indices.isEmpty()) return tracks
        return tracks.map { item ->
            if (item.index in indices) {
                item.copy(status = status, error = error)
            } else {
                item
            }
        }
    }
}
