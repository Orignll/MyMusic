package com.mymusic.app.engine

import com.mymusic.app.model.TrackMetadata
import org.junit.Assert.assertEquals
import org.junit.Test

class CandidateMatcherTest {

    private fun sampleTrack() = TrackMetadata(
        spotifyId = "sp1",
        title = "Midnight City",
        artists = listOf("M83"),
        album = "Hurry Up",
        albumArtists = listOf("M83"),
        releaseYear = "2011",
        trackNumber = 1,
        totalTracks = 10,
        discNumber = 1,
        durationMs = 243_000L,
    )

    @Test
    fun prefersOfficialAudioOverRemix() {
        val candidates = listOf(
            YtSearchCandidate("M83 - Midnight City (Sped Up Remix)", "Fan", 200.0, "https://yt/remix"),
            YtSearchCandidate("M83 - Midnight City (Official Audio)", "M83 - Topic", 244.0, "https://yt/official"),
        )
        val chosen = CandidateMatcher.selectBestCandidate(candidates, sampleTrack())
        assertEquals("https://yt/official", chosen.url)
    }

    @Test(expected = AudioMatchException::class)
    fun rejectsDurationMismatchWhenClosestMatchOff() {
        val candidates = listOf(
            YtSearchCandidate("M83 - Midnight City", "M83", 450.0, "https://yt/long"),
        )
        CandidateMatcher.selectBestCandidate(candidates, sampleTrack(), useClosestMatch = false)
    }

    @Test
    fun allowsDurationMismatchWhenClosestMatchEnabled() {
        val candidates = listOf(
            YtSearchCandidate("M83 - Midnight City", "M83", 450.0, "https://yt/long"),
        )
        val chosen = CandidateMatcher.selectBestCandidate(candidates, sampleTrack(), useClosestMatch = true)
        assertEquals("https://yt/long", chosen.url)
    }
}
