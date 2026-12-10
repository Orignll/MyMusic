package com.mymusic.app.model

import kotlinx.serialization.Serializable

enum class ResourceKind {
    TRACK,
    ALBUM,
    PLAYLIST,
}

enum class AudioFormat(
    val extension: String,
    val displayName: String,
    val isLossless: Boolean = false,
) {
    MP3("mp3", "MP3", false),
    M4A("m4a", "M4A (AAC)", false),
    OPUS("opus", "Opus", false),
    FLAC("flac", "FLAC (Lossless)", true),
    WAV("wav", "WAV (Lossless)", true),
}

enum class FilenamePattern(val id: String, val label: String) {
    TITLE_ARTIST("song_artist", "Title - Artist"),
    ARTIST_TITLE("artist_song", "Artist - Title"),
    TITLE_ONLY("song_only", "Title Only"),
}

enum class TrackStatus(val label: String) {
    READY("Ready"),
    QUEUED("Queued"),
    DOWNLOADING("Downloading"),
    CONVERTING("Converting"),
    TAGGING("Tagging"),
    DONE("Done"),
    SKIPPED("Skipped"),
    FAILED("Failed"),
    CANCELLED("Cancelled"),
}

data class SpotifyResource(
    val kind: ResourceKind,
    val spotifyId: String,
    val sourceUrl: String,
)

@Serializable
data class TrackMetadata(
    val spotifyId: String,
    val title: String,
    val artists: List<String>,
    val album: String,
    val albumArtists: List<String>,
    val releaseYear: String,
    val trackNumber: Int,
    val totalTracks: Int,
    val discNumber: Int,
    val durationMs: Long,
    val coverUrl: String? = null,
    val isrc: String? = null,
    val needsEnrichment: Boolean = false,
) {
    val artistsText: String
        get() = if (artists.isNotEmpty()) artists.joinToString(", ") else "Unknown Artist"

    val primaryArtist: String
        get() = artists.firstOrNull()?.takeIf { it.isNotBlank() } ?: "Unknown Artist"

    val durationSeconds: Double
        get() = durationMs / 1000.0
}

data class CollectionMetadata(
    val kind: ResourceKind,
    val spotifyId: String,
    val name: String,
    val ownerOrArtist: String,
    val coverUrl: String? = null,
    val tracks: List<TrackMetadata> = emptyList(),
)

data class TrackUiItem(
    val index: Int,
    val track: TrackMetadata,
    val status: TrackStatus = TrackStatus.READY,
    val error: String = "",
)

data class AppSettings(
    val spotifyClientId: String = "",
    val spotifyClientSecret: String = "",
    val audioFormat: AudioFormat = AudioFormat.MP3,
    val bitrateKbps: Int = 320,
    val sampleRateHz: Int = 44100,
    val filenamePattern: FilenamePattern = FilenamePattern.TITLE_ARTIST,
    val includeTrackNumber: Boolean = true,
    val useClosestMatch: Boolean = false,
)
