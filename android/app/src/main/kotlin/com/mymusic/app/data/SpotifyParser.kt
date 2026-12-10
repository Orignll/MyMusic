package com.mymusic.app.data

import com.mymusic.app.model.ResourceKind
import com.mymusic.app.model.SpotifyResource
import java.net.URI

class SpotifyUrlException(message: String) : IllegalArgumentException(message)

object SpotifyParser {
    private val spotifyIdRegex = Regex("^[A-Za-z0-9]{22}$")
    private val unsupportedKinds = setOf("artist", "show", "episode", "user")

    fun parse(rawInput: String): SpotifyResource {
        val text = rawInput.trim()
        if (text.isEmpty()) {
            throw SpotifyUrlException("Masukkan link atau URI Spotify yang valid.")
        }

        if (text.startsWith("spotify:")) {
            return parseUri(text)
        }

        val uri = runCatching { URI(text) }.getOrElse {
            throw SpotifyUrlException("Format link Spotify tidak valid.")
        }
        val rawHost = uri.host?.lowercase().orEmpty().removePrefix("www.")
        if (rawHost != "open.spotify.com") {
            throw SpotifyUrlException("Link harus berasal dari open.spotify.com atau berupa spotify: URI.")
        }

        val segments = uri.path
            ?.split("/")
            ?.filter { it.isNotBlank() }
            ?.toMutableList()
            ?: mutableListOf()

        if (segments.isNotEmpty() && segments.first().startsWith("intl-")) {
            segments.removeAt(0)
        }
        if (segments.isNotEmpty() && segments.first() == "embed") {
            segments.removeAt(0)
        }
        if (segments.size < 2) {
            throw SpotifyUrlException("Format link Spotify tidak dikenali.")
        }

        return buildResource(segments[0].lowercase(), segments[1], text)
    }

    private fun parseUri(uri: String): SpotifyResource {
        val parts = uri.split(":").filter { it.isNotBlank() }
        return when {
            parts.size == 3 -> buildResource(parts[1].lowercase(), parts[2], uri)
            parts.size == 5 && parts[1].equals("user", ignoreCase = true) ->
                buildResource(parts[3].lowercase(), parts[4], uri)
            else -> throw SpotifyUrlException("Format spotify: URI tidak dikenali.")
        }
    }

    private fun buildResource(kindRaw: String, spotifyId: String, sourceUrl: String): SpotifyResource {
        if (kindRaw in unsupportedKinds) {
            throw SpotifyUrlException("Tipe '$kindRaw' belum didukung. Gunakan link track, album, atau playlist.")
        }
        val kind = when (kindRaw) {
            "track" -> ResourceKind.TRACK
            "album" -> ResourceKind.ALBUM
            "playlist" -> ResourceKind.PLAYLIST
            else -> throw SpotifyUrlException("Tipe resource Spotify '$kindRaw' tidak didukung.")
        }
        if (!spotifyIdRegex.matches(spotifyId)) {
            throw SpotifyUrlException("ID Spotify tidak valid: '$spotifyId'.")
        }
        return SpotifyResource(kind = kind, spotifyId = spotifyId, sourceUrl = sourceUrl)
    }
}
