package com.mymusic.app.engine

import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.AudioFormat
import com.mymusic.app.model.TrackMetadata
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class FfmpegCommandBuilderTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    private fun track() = TrackMetadata(
        spotifyId = "t1",
        title = "Usseewa",
        artists = listOf("Ado"),
        album = "Kyogen",
        albumArtists = listOf("Ado"),
        releaseYear = "2022",
        trackNumber = 1,
        totalTracks = 14,
        discNumber = 1,
        durationMs = 206_000L,
    )

    @Test
    fun buildsMp3CommandWithAttachedArtworkAndMetadata() {
        val input = tempFolder.newFile("in.webm")
        val output = tempFolder.newFile("out.mp3")
        val cover = tempFolder.newFile("cover.jpg").apply { writeBytes(byteArrayOf(1, 2, 3)) }

        val cmd = FfmpegCommandBuilder.buildCommand(
            ffmpegPath = "/libffmpeg.so",
            inputAudio = input,
            outputAudio = output,
            settings = AppSettings(audioFormat = AudioFormat.MP3, bitrateKbps = 320, sampleRateHz = 44100),
            track = track(),
            coverFile = cover,
        )
        assertTrue(cmd.contains("libmp3lame"))
        assertTrue(cmd.contains("320k"))
        assertTrue(cmd.contains("mjpeg"))
        assertTrue(cmd.contains("title=Usseewa"))
        assertTrue(cmd.contains("album=Kyogen"))
        assertTrue(cmd.contains("date=2022"))
    }

    @Test
    fun forces48kHzForOpus() {
        val input = tempFolder.newFile("in.webm")
        val output = tempFolder.newFile("out.opus")

        val cmd = FfmpegCommandBuilder.buildCommand(
            ffmpegPath = "/libffmpeg.so",
            inputAudio = input,
            outputAudio = output,
            settings = AppSettings(audioFormat = AudioFormat.OPUS, bitrateKbps = 192, sampleRateHz = 44100),
            track = track(),
            coverFile = null,
        )
        val arIndex = cmd.indexOf("-ar")
        assertTrue(arIndex >= 0 && cmd[arIndex + 1] == "48000")
        assertTrue(cmd.contains("libopus"))
    }
}
