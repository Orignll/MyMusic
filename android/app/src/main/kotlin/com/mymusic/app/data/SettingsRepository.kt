package com.mymusic.app.data

import android.content.Context
import android.content.SharedPreferences
import com.mymusic.app.model.AppSettings
import com.mymusic.app.model.AudioFormat
import com.mymusic.app.model.FilenamePattern

class SettingsRepository(context: Context) {
    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun load(): AppSettings {
        val formatName = prefs.getString(KEY_FORMAT, AudioFormat.MP3.name) ?: AudioFormat.MP3.name
        val format = AudioFormat.entries.firstOrNull { it.name == formatName } ?: AudioFormat.MP3

        val patternId = prefs.getString(KEY_PATTERN, FilenamePattern.TITLE_ARTIST.id)
        val pattern = FilenamePattern.entries.firstOrNull { it.id == patternId }
            ?: FilenamePattern.TITLE_ARTIST

        val bitrate = prefs.getInt(KEY_BITRATE, 320).takeIf { it in SUPPORTED_BITRATES } ?: 320
        val sampleRate = prefs.getInt(KEY_SAMPLE_RATE, 44100).takeIf { it in SUPPORTED_SAMPLE_RATES } ?: 44100

        return AppSettings(
            spotifyClientId = prefs.getString(KEY_CLIENT_ID, "")?.trim().orEmpty(),
            spotifyClientSecret = prefs.getString(KEY_CLIENT_SECRET, "")?.trim().orEmpty(),
            audioFormat = format,
            bitrateKbps = bitrate,
            sampleRateHz = sampleRate,
            filenamePattern = pattern,
            includeTrackNumber = prefs.getBoolean(KEY_TRACK_NUMBER, true),
            useClosestMatch = prefs.getBoolean(KEY_CLOSEST_MATCH, false),
        )
    }

    fun save(settings: AppSettings) {
        prefs.edit()
            .putString(KEY_CLIENT_ID, settings.spotifyClientId.trim())
            .putString(KEY_CLIENT_SECRET, settings.spotifyClientSecret.trim())
            .putString(KEY_FORMAT, settings.audioFormat.name)
            .putInt(KEY_BITRATE, settings.bitrateKbps)
            .putInt(KEY_SAMPLE_RATE, settings.sampleRateHz)
            .putString(KEY_PATTERN, settings.filenamePattern.id)
            .putBoolean(KEY_TRACK_NUMBER, settings.includeTrackNumber)
            .putBoolean(KEY_CLOSEST_MATCH, settings.useClosestMatch)
            .apply()
    }

    companion object {
        private const val PREFS_NAME = "mymusic_settings"
        private const val KEY_CLIENT_ID = "spotify_client_id"
        private const val KEY_CLIENT_SECRET = "spotify_client_secret"
        private const val KEY_FORMAT = "audio_format"
        private const val KEY_BITRATE = "bitrate_kbps"
        private const val KEY_SAMPLE_RATE = "sample_rate_hz"
        private const val KEY_PATTERN = "filename_pattern"
        private const val KEY_TRACK_NUMBER = "include_track_number"
        private const val KEY_CLOSEST_MATCH = "use_closest_match"

        val SUPPORTED_BITRATES = listOf(128, 192, 256, 320)
        val SUPPORTED_SAMPLE_RATES = listOf(44100, 48000)
    }
}
