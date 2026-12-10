package com.mymusic.app.engine

import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.AudioFormat
import com.mymusic.app.model.FilenamePattern
import com.mymusic.app.model.TrackMetadata
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class NamingAndManifestTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    private fun track(num: Int = 3, title: String = "Hello") = TrackMetadata(
        spotifyId = "id_$num",
        title = title,
        artists = listOf("Alice"),
        album = "Album",
        albumArtists = listOf("Alice"),
        releaseYear = "2025",
        trackNumber = num,
        totalTracks = 12,
        discNumber = 1,
        durationMs = 180_000L,
    )

    @Test
    fun sanitizesUnicodeAndBuildsTemplates() {
        assertEquals("こんにちは _ 世界_", NamingHelper.sanitizeFilename("こんにちは / 世界?"))

        val t = track()
        assertEquals(
            "03. Hello - Alice.mp3",
            NamingHelper.buildTrackFilename(t, AppSettings(filenamePattern = FilenamePattern.TITLE_ARTIST)),
        )
        assertEquals(
            "Alice - Hello.flac",
            NamingHelper.buildTrackFilename(
                t,
                AppSettings(
                    audioFormat = AudioFormat.FLAC,
                    filenamePattern = FilenamePattern.ARTIST_TITLE,
                    includeTrackNumber = false,
                ),
            ),
        )
    }

    @Test
    fun manifestPersistsCompletedTracks() {
        val file = tempFolder.newFile("manifest.json")
        val t = track(1, "Track One")
        val m1 = DownloadManifest(file)
        assertFalse(m1.isCompleted(t))

        m1.markCompleted(t, "01. Track One - Alice.mp3")
        val m2 = DownloadManifest(file)
        assertTrue(m2.isCompleted(t))
        assertEquals("01. Track One - Alice.mp3", m2.recordedFilename(t))
    }
}
