package com.mymusic.app.engine

import android.content.Context
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.AudioFormat
import com.mymusic.app.model.TrackMetadata
import java.io.File

class TranscodeException(message: String) : RuntimeException(message)

object FfmpegCommandBuilder {
    fun buildCommand(
        ffmpegPath: String,
        inputAudio: File,
        outputAudio: File,
        settings: AppSettings,
        track: TrackMetadata,
        coverFile: File? = null,
    ): List<String> {
        val cmd = mutableListOf(
            ffmpegPath,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            inputAudio.absolutePath,
        )

        val fmt = settings.audioFormat
        val validCover = coverFile?.takeIf {
            it.exists() &&
                it.length() > 0 &&
                (fmt == AudioFormat.MP3 || fmt == AudioFormat.M4A || fmt == AudioFormat.FLAC)
        }

        if (validCover != null) {
            cmd += listOf("-i", validCover.absolutePath, "-map", "0:a", "-map", "1:v")
        } else {
            cmd += listOf("-vn")
        }

        val sampleRate = if (fmt == AudioFormat.OPUS) 48000 else settings.sampleRateHz
        cmd += listOf("-ar", sampleRate.toString())

        when (fmt) {
            AudioFormat.MP3 -> {
                cmd += listOf("-c:a", "libmp3lame", "-b:a", "${settings.bitrateKbps}k", "-id3v2_version", "3")
                if (validCover != null) {
                    cmd += listOf(
                        "-c:v",
                        "mjpeg",
                        "-metadata:s:v",
                        "title=Album cover",
                        "-metadata:s:v",
                        "comment=Cover (front)",
                    )
                }
            }
            AudioFormat.M4A -> {
                cmd += listOf("-c:a", "aac", "-b:a", "${settings.bitrateKbps}k", "-movflags", "+faststart")
                if (validCover != null) {
                    cmd += listOf("-c:v", "copy", "-disposition:v:0", "attached_pic")
                }
            }
            AudioFormat.OPUS -> {
                cmd += listOf("-c:a", "libopus", "-b:a", "${settings.bitrateKbps}k")
            }
            AudioFormat.FLAC -> {
                cmd += listOf("-c:a", "flac")
                if (validCover != null) {
                    cmd += listOf("-c:v", "copy", "-disposition:v:0", "attached_pic")
                }
            }
            AudioFormat.WAV -> {
                cmd += listOf("-c:a", "pcm_s16le", "-write_id3v2", "1")
            }
        }

        val albumArtist = track.albumArtists.joinToString(", ").ifBlank { track.artistsText }
        cmd += listOf("-metadata", "title=${track.title}")
        cmd += listOf("-metadata", "artist=${track.artistsText}")
        cmd += listOf("-metadata", "album=${track.album}")
        cmd += listOf("-metadata", "album_artist=$albumArtist")
        if (track.releaseYear.isNotBlank()) {
            cmd += listOf("-metadata", "date=${track.releaseYear}")
        }
        cmd += listOf("-metadata", "track=${track.trackNumber}/${track.totalTracks.coerceAtLeast(1)}")
        cmd += listOf("-metadata", "disc=${track.discNumber.coerceAtLeast(1)}")

        cmd += outputAudio.absolutePath
        return cmd
    }
}

class AndroidFfmpegRunner(private val context: Context) {
    fun transcodeAndTag(
        inputAudio: File,
        outputAudio: File,
        settings: AppSettings,
        track: TrackMetadata,
        coverFile: File?,
    ) {
        val ffmpegBin = File(context.applicationInfo.nativeLibraryDir, "libffmpeg.so")
        if (!ffmpegBin.exists()) {
            throw TranscodeException("Binary FFmpeg tidak ditemukan di paket aplikasi.")
        }

        val pythonPkgLib = File(context.noBackupFilesDir, "youtubedl-android/packages/python/usr/lib")
        val ffmpegPkgLib = File(context.noBackupFilesDir, "youtubedl-android/packages/ffmpeg/usr/lib")
        val ldPaths = listOfNotNull(
            pythonPkgLib.takeIf { it.exists() }?.absolutePath,
            ffmpegPkgLib.takeIf { it.exists() }?.absolutePath,
            context.applicationInfo.nativeLibraryDir,
        ).joinToString(":")

        val primaryCmd = FfmpegCommandBuilder.buildCommand(
            ffmpegPath = ffmpegBin.absolutePath,
            inputAudio = inputAudio,
            outputAudio = outputAudio,
            settings = settings,
            track = track,
            coverFile = coverFile,
        )

        val firstRun = runProcess(primaryCmd, ldPaths)
        if (firstRun.exitCode == 0 && outputAudio.exists() && outputAudio.length() > 0L) {
            return
        }

        // Retry without cover image if artwork stream format caused FFmpeg error.
        if (coverFile != null) {
            outputAudio.delete()
            val fallbackCmd = FfmpegCommandBuilder.buildCommand(
                ffmpegPath = ffmpegBin.absolutePath,
                inputAudio = inputAudio,
                outputAudio = outputAudio,
                settings = settings,
                track = track,
                coverFile = null,
            )
            val fallbackRun = runProcess(fallbackCmd, ldPaths)
            if (fallbackRun.exitCode == 0 && outputAudio.exists() && outputAudio.length() > 0L) {
                return
            }
            throw TranscodeException(fallbackRun.stderr.ifBlank { "FFmpeg gagal dengan kode ${fallbackRun.exitCode}" })
        }

        throw TranscodeException(firstRun.stderr.ifBlank { "FFmpeg gagal dengan kode ${firstRun.exitCode}" })
    }

    private data class ProcessResult(val exitCode: Int, val stderr: String)

    private fun runProcess(command: List<String>, ldLibraryPath: String): ProcessResult {
        val pb = ProcessBuilder(command)
        pb.redirectErrorStream(true)
        if (ldLibraryPath.isNotBlank()) {
            pb.environment()["LD_LIBRARY_PATH"] = ldLibraryPath
        }
        val proc = pb.start()
        val output = proc.inputStream.bufferedReader().readText()
        val exitCode = proc.waitFor()
        return ProcessResult(exitCode, output.trim())
    }
}
