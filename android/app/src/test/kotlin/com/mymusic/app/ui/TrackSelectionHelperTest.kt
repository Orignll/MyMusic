package com.mymusic.app.ui

import com.mymusic.app.model.TrackMetadata
import com.mymusic.app.model.TrackStatus
import com.mymusic.app.model.TrackUiItem
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TrackSelectionHelperTest {

    private fun item(index: Int, status: TrackStatus = TrackStatus.READY, error: String = "") =
        TrackUiItem(
            index = index,
            track = TrackMetadata(
                spotifyId = "track_$index",
                title = "Track $index",
                artists = listOf("Artist"),
                album = "Playlist",
                albumArtists = listOf("Artist"),
                releaseYear = "2026",
                trackNumber = index + 1,
                totalTracks = 5,
                discNumber = 1,
                durationMs = 180_000L,
            ),
            status = status,
            error = error,
        )

    @Test
    fun longPressEntersSelectionAndTogglesThereafter() {
        val entered = TrackSelectionHelper.enterOrToggleOnLongPress(
            isSelectionMode = false,
            selectedIndices = emptySet(),
            index = 2,
            totalTracks = 5,
        )
        assertEquals(setOf(2), entered)

        val added = TrackSelectionHelper.toggleIndex(entered, index = 4, totalTracks = 5)
        assertEquals(setOf(2, 4), added)

        val toggledViaLongPress = TrackSelectionHelper.enterOrToggleOnLongPress(
            isSelectionMode = true,
            selectedIndices = added,
            index = 2,
            totalTracks = 5,
        )
        assertEquals(setOf(4), toggledViaLongPress)

        assertEquals(setOf(4), TrackSelectionHelper.toggleIndex(toggledViaLongPress, index = 9, totalTracks = 5))
    }

    @Test
    fun selectAllAndQueueFilteringDeduplicateActiveAndPendingTracks() {
        assertEquals(setOf(0, 1, 2, 3), TrackSelectionHelper.selectAll(4))
        assertEquals(emptySet<Int>(), TrackSelectionHelper.selectAll(0))

        val queueable = TrackSelectionHelper.filterQueueableIndices(
            requestedIndices = listOf(4, 1, 2, 4, -1, 8, 3),
            totalTracks = 5,
            activeIndices = setOf(1),
            pendingBatches = listOf(listOf(3)),
        )
        assertEquals(listOf(2, 4), queueable)
    }

    @Test
    fun applyStatusForIndicesUpdatesOnlyRequestedRows() {
        val original = listOf(
            item(0, TrackStatus.DONE),
            item(1, TrackStatus.FAILED, error = "network"),
            item(2, TrackStatus.READY),
        )
        val updated = TrackSelectionHelper.applyStatusForIndices(
            tracks = original,
            indices = setOf(1),
            status = TrackStatus.QUEUED,
            error = "",
        )
        assertEquals(TrackStatus.DONE, updated[0].status)
        assertEquals(TrackStatus.QUEUED, updated[1].status)
        assertEquals("", updated[1].error)
        assertEquals(TrackStatus.READY, updated[2].status)
    }

    @Test
    fun singleDownloadEligibilityAndTerminalChecksMatchExpectedStatuses() {
        assertTrue(TrackSelectionHelper.canDownloadSingle(TrackStatus.READY))
        assertTrue(TrackSelectionHelper.canDownloadSingle(TrackStatus.FAILED))
        assertTrue(TrackSelectionHelper.canDownloadSingle(TrackStatus.CANCELLED))
        assertFalse(TrackSelectionHelper.canDownloadSingle(TrackStatus.QUEUED))
        assertFalse(TrackSelectionHelper.canDownloadSingle(TrackStatus.DOWNLOADING))
        assertFalse(TrackSelectionHelper.canDownloadSingle(TrackStatus.DONE))

        assertTrue(TrackSelectionHelper.isTerminalStatus(TrackStatus.DONE))
        assertTrue(TrackSelectionHelper.isTerminalStatus(TrackStatus.SKIPPED))
        assertTrue(TrackSelectionHelper.isTerminalStatus(TrackStatus.FAILED))
        assertTrue(TrackSelectionHelper.isTerminalStatus(TrackStatus.CANCELLED))
        assertFalse(TrackSelectionHelper.isTerminalStatus(TrackStatus.READY))
    }
}
