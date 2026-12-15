package com.mymusic.app.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AudioEngineTargetTest {

    @Test
    fun normalizeTargetIndicesPreservesNullForFullCollection() {
        assertNull(AudioEngine.normalizeTargetIndices(totalTracks = 10, targetIndices = null))
    }

    @Test
    fun normalizeTargetIndicesFiltersOutOfRangeAndDeduplicatesSorted() {
        val result = AudioEngine.normalizeTargetIndices(
            totalTracks = 5,
            targetIndices = listOf(4, -2, 1, 4, 12, 0),
        )
        assertEquals(setOf(0, 1, 4), result)
    }

    @Test
    fun normalizeTargetIndicesPreservesEmptySubset() {
        val result = AudioEngine.normalizeTargetIndices(
            totalTracks = 5,
            targetIndices = emptyList(),
        )
        assertEquals(emptySet<Int>(), result)
    }
}
