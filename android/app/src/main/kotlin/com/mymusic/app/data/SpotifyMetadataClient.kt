package com.mymusic.app.data

import com.mymusic.app.model.CollectionMetadata
import com.mymusic.app.model.ResourceKind
import com.mymusic.app.model.TrackMetadata
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull
import okhttp3.Credentials
import okhttp3.FormBody
import okhttp3.OkHttpClient
import okhttp3.Request
import java.util.concurrent.TimeUnit

class SpotifyFetchException(message: String) : RuntimeException(message)

class SpotifyMetadataClient(
    private val httpClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build(),
    private val apiBaseUrl: String = "https://api.spotify.com/v1",
    private val tokenUrl: String = "https://accounts.spotify.com/api/token",
    private val embedBaseUrl: String = "https://open.spotify.com/embed",
) {
    private val json = Json { ignoreUnknownKeys = true }

    @Volatile
    private var cachedToken: String? = null
    @Volatile
    private var tokenExpiresAtMs: Long = 0L

    suspend fun fetch(
        urlOrUri: String,
        clientId: String = "",
        clientSecret: String = "",
    ): CollectionMetadata = withContext(Dispatchers.IO) {
        val resource = SpotifyParser.parse(urlOrUri)
        val token = if (clientId.isNotBlank() && clientSecret.isNotBlank()) {
            fetchAccessToken(clientId.trim(), clientSecret.trim())
        } else {
            null
        }

        when (resource.kind) {
            ResourceKind.TRACK -> fetchTrack(resource.spotifyId, token)
            ResourceKind.ALBUM -> fetchAlbum(resource.spotifyId, token)
            ResourceKind.PLAYLIST -> fetchPlaylist(resource.spotifyId, token)
        }
    }

    suspend fun enrichTrack(
        track: TrackMetadata,
        clientId: String = "",
        clientSecret: String = "",
    ): TrackMetadata = withContext(Dispatchers.IO) {
        if (!track.needsEnrichment || track.spotifyId.isBlank()) return@withContext track

        val token = runCatching {
            if (clientId.isNotBlank() && clientSecret.isNotBlank()) {
                fetchAccessToken(clientId.trim(), clientSecret.trim())
            } else {
                null
            }
        }.getOrNull()

        if (token != null) {
            val apiResult = runCatching {
                val obj = apiGet("$apiBaseUrl/tracks/${track.spotifyId}", token)
                normalizeApiTrack(
                    obj,
                    playlistIndex = track.trackNumber,
                    playlistTotal = track.totalTracks,
                )
            }.getOrNull()
            if (apiResult != null) return@withContext apiResult
        }

        val embedResult = runCatching {
            val entity = fetchEmbedEntity("track", track.spotifyId)
            val perTrackCover = pickCoverFromSources(entity.obj("visualIdentity")?.arr("image"))
            val perTrackYear = entity.obj("releaseDate")?.str("isoString")?.take(4).orEmpty()
            val perTrackArtists = extractNames(entity.arr("artists"))
            track.copy(
                artists = perTrackArtists.ifEmpty { track.artists },
                albumArtists = perTrackArtists.ifEmpty { track.albumArtists },
                releaseYear = perTrackYear.ifEmpty { track.releaseYear },
                coverUrl = perTrackCover ?: track.coverUrl,
                needsEnrichment = false,
            )
        }.getOrNull()

        embedResult ?: track
    }

    suspend fun fetchCoverBytes(coverUrl: String?): ByteArray? = withContext(Dispatchers.IO) {
        if (coverUrl.isNullOrBlank()) return@withContext null
        runCatching {
            val req = Request.Builder().url(coverUrl).build()
            httpClient.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) null else resp.body?.bytes()?.takeIf { it.isNotEmpty() }
            }
        }.getOrNull()
    }

    @Synchronized
    private fun fetchAccessToken(clientId: String, clientSecret: String): String {
        val now = System.currentTimeMillis()
        val current = cachedToken
        if (current != null && now < tokenExpiresAtMs - 30_000) {
            return current
        }

        val form = FormBody.Builder()
            .add("grant_type", "client_credentials")
            .build()
        val req = Request.Builder()
            .url(tokenUrl)
            .header("Authorization", Credentials.basic(clientId, clientSecret))
            .post(form)
            .build()

        httpClient.newCall(req).execute().use { resp ->
            val body = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) {
                if (resp.code == 400 || resp.code == 401) {
                    throw SpotifyFetchException("Kredensial Spotify ditolak (${resp.code}). Periksa Client ID & Client Secret.")
                }
                throw SpotifyFetchException("Gagal autentikasi Spotify API (HTTP ${resp.code}).")
            }
            val parsed = json.parseToJsonElement(body).jsonObject
            val token = parsed.str("access_token")
                ?: throw SpotifyFetchException("Token Spotify API tidak ditemukan pada response.")
            val expiresIn = parsed["expires_in"]?.jsonPrimitive?.longOrNull ?: 3600L
            cachedToken = token
            tokenExpiresAtMs = now + expiresIn * 1000L
            return token
        }
    }

    private fun fetchTrack(trackId: String, token: String?): CollectionMetadata {
        if (token != null) {
            val raw = apiGet("$apiBaseUrl/tracks/$trackId", token)
            val track = normalizeApiTrack(raw)
                ?: throw SpotifyFetchException("Data track dari Spotify kosong atau tidak tersedia.")
            return CollectionMetadata(
                kind = ResourceKind.TRACK,
                spotifyId = trackId,
                name = track.title,
                ownerOrArtist = track.artistsText,
                coverUrl = track.coverUrl,
                tracks = listOf(track),
            )
        }

        val entity = fetchEmbedEntity("track", trackId)
        val title = entity.str("name") ?: entity.str("title") ?: "Unknown Track"
        val artists = extractNames(entity.arr("artists")).ifEmpty { listOf("Unknown Artist") }
        val coverUrl = pickCoverFromSources(entity.obj("visualIdentity")?.arr("image"))
        val year = entity.obj("releaseDate")?.str("isoString")?.take(4).orEmpty()
        val durationMs = entity["duration"]?.jsonPrimitive?.longOrNull ?: 0L
        val track = TrackMetadata(
            spotifyId = trackId,
            title = title,
            artists = artists,
            album = title,
            albumArtists = artists,
            releaseYear = year,
            trackNumber = 1,
            totalTracks = 1,
            discNumber = 1,
            durationMs = durationMs,
            coverUrl = coverUrl,
        )
        return CollectionMetadata(
            kind = ResourceKind.TRACK,
            spotifyId = trackId,
            name = title,
            ownerOrArtist = track.artistsText,
            coverUrl = coverUrl,
            tracks = listOf(track),
        )
    }

    private fun fetchAlbum(albumId: String, token: String?): CollectionMetadata {
        if (token != null) {
            val album = apiGet("$apiBaseUrl/albums/$albumId", token)
            val albumArtists = extractNames(album.arr("artists"))
            val coverUrl = pickCoverFromSources(album.arr("images"))
            val firstPage = album.obj("tracks")
                ?: album.obj("items")
                ?: apiGet("$apiBaseUrl/albums/$albumId/tracks?limit=50", token)
            val rawItems = collectPages(firstPage, token)
            val total = album["total_tracks"]?.jsonPrimitive?.intOrNull ?: rawItems.size.coerceAtLeast(1)

            val tracks = rawItems.mapIndexedNotNull { idx, item ->
                val obj = item.jsonObject
                normalizeApiTrack(
                    obj,
                    fallbackAlbum = album,
                    playlistIndex = obj["track_number"]?.jsonPrimitive?.intOrNull ?: (idx + 1),
                    playlistTotal = total,
                )
            }
            return CollectionMetadata(
                kind = ResourceKind.ALBUM,
                spotifyId = albumId,
                name = album.str("name") ?: "Unknown Album",
                ownerOrArtist = albumArtists.joinToString(", ").ifBlank { "Unknown Artist" },
                coverUrl = coverUrl,
                tracks = tracks,
            )
        }

        val entity = fetchEmbedEntity("album", albumId)
        val albumName = entity.str("name") ?: entity.str("title") ?: "Unknown Album"
        val owner = entity.str("subtitle") ?: "Unknown Artist"
        val coverUrl = pickCoverFromSources(entity.obj("coverArt")?.arr("sources"))
        val year = entity.obj("releaseDate")?.str("isoString")?.take(4).orEmpty()
        val tracks = parseEmbedTrackList(
            entity = entity,
            defaultAlbum = albumName,
            defaultAlbumArtists = listOf(owner),
            defaultYear = year,
            defaultCoverUrl = coverUrl,
            needsEnrichment = false,
        )
        return CollectionMetadata(
            kind = ResourceKind.ALBUM,
            spotifyId = albumId,
            name = albumName,
            ownerOrArtist = owner,
            coverUrl = coverUrl,
            tracks = tracks,
        )
    }

    private fun fetchPlaylist(playlistId: String, token: String?): CollectionMetadata {
        if (token == null) {
            return fetchPlaylistFromEmbed(playlistId, fallbackPlaylist = null)
        }

        val playlist = try {
            apiGet("$apiBaseUrl/playlists/$playlistId", token)
        } catch (ex: ApiStatusException) {
            if (ex.statusCode == 401 || ex.statusCode == 403 || ex.statusCode == 404) {
                return fetchPlaylistFromEmbed(playlistId, fallbackPlaylist = null)
            }
            throw ex
        }
        val owner = playlist.obj("owner")?.str("display_name") ?: "Spotify"
        val coverUrl = pickCoverFromSources(playlist.arr("images"))

        // Spotify 2026 Web API renamed playlist 'tracks' -> 'items' and entry 'track' -> 'item'.
        val tracksPage = playlist.obj("items") ?: playlist.obj("tracks") ?: run {
            try {
                apiGet("$apiBaseUrl/playlists/$playlistId/items?limit=100", token)
            } catch (ex: ApiStatusException) {
                if (ex.statusCode == 401 || ex.statusCode == 403 || ex.statusCode == 404) {
                    return fetchPlaylistFromEmbed(playlistId, fallbackPlaylist = playlist)
                }
                throw ex
            }
        }

        val rawEntries = collectPages(tracksPage, token)
        val validRawTracks = rawEntries.mapNotNull { entry ->
            val trackObj = entry.obj("item") ?: entry.obj("track") ?: return@mapNotNull null
            val name = trackObj.str("name") ?: return@mapNotNull null
            val type = trackObj.str("type") ?: "track"
            if (name.isBlank() || type != "track") null else trackObj
        }

        val total = validRawTracks.size
        val tracks = validRawTracks.mapIndexedNotNull { idx, rawTrack ->
            normalizeApiTrack(rawTrack, playlistIndex = idx + 1, playlistTotal = total)
        }
        if (tracks.isEmpty()) {
            val embedFallback = runCatching {
                fetchPlaylistFromEmbed(playlistId, fallbackPlaylist = playlist)
            }.getOrNull()
            if (embedFallback != null && embedFallback.tracks.isNotEmpty()) {
                return embedFallback
            }
        }
        return CollectionMetadata(
            kind = ResourceKind.PLAYLIST,
            spotifyId = playlistId,
            name = playlist.str("name") ?: "Unknown Playlist",
            ownerOrArtist = owner,
            coverUrl = coverUrl,
            tracks = tracks,
        )
    }

    private fun fetchPlaylistFromEmbed(
        playlistId: String,
        fallbackPlaylist: JsonObject?,
    ): CollectionMetadata {
        val entity = fetchEmbedEntity("playlist", playlistId)
        val name = fallbackPlaylist?.str("name")
            ?: entity.str("name")
            ?: entity.str("title")
            ?: "Unknown Playlist"
        val owner = fallbackPlaylist?.obj("owner")?.str("display_name")
            ?: entity.str("subtitle")
            ?: "Spotify"
        val coverUrl = pickCoverFromSources(fallbackPlaylist?.arr("images"))
            ?: pickCoverFromSources(entity.obj("coverArt")?.arr("sources"))

        val tracks = parseEmbedTrackList(
            entity = entity,
            defaultAlbum = name,
            defaultAlbumArtists = listOf(owner),
            defaultYear = "",
            defaultCoverUrl = coverUrl,
            needsEnrichment = true,
        )
        return CollectionMetadata(
            kind = ResourceKind.PLAYLIST,
            spotifyId = playlistId,
            name = name,
            ownerOrArtist = owner,
            coverUrl = coverUrl,
            tracks = tracks,
        )
    }

    private fun parseEmbedTrackList(
        entity: JsonObject,
        defaultAlbum: String,
        defaultAlbumArtists: List<String>,
        defaultYear: String,
        defaultCoverUrl: String?,
        needsEnrichment: Boolean,
    ): List<TrackMetadata> {
        val rawItems = entity.arr("trackList")?.mapNotNull { it as? JsonObject }.orEmpty()
            .filter { item ->
                val title = item.str("title")
                val type = item.str("entityType") ?: "track"
                !title.isNullOrBlank() && type == "track"
            }

        val total = rawItems.size
        return rawItems.mapIndexed { idx, item ->
            val uri = item.str("uri").orEmpty()
            val trackId = if (":" in uri) uri.substringAfterLast(":") else ""
            val artistsRaw = item.str("subtitle").orEmpty()
            val artists = artistsRaw.split(",").map { it.trim() }.filter { it.isNotEmpty() }
                .ifEmpty { listOf("Unknown Artist") }
            TrackMetadata(
                spotifyId = trackId,
                title = item.str("title")!!.trim(),
                artists = artists,
                album = defaultAlbum,
                albumArtists = defaultAlbumArtists,
                releaseYear = defaultYear,
                trackNumber = idx + 1,
                totalTracks = total,
                discNumber = 1,
                durationMs = item["duration"]?.jsonPrimitive?.longOrNull ?: 0L,
                coverUrl = defaultCoverUrl,
                needsEnrichment = needsEnrichment && trackId.isNotBlank(),
            )
        }
    }

    private fun collectPages(firstPage: JsonObject, token: String): List<JsonObject> {
        val out = mutableListOf<JsonObject>()
        var current: JsonObject? = firstPage
        while (current != null) {
            current.arr("items")?.forEach { el ->
                if (el is JsonObject) out += el
            }
            val nextUrl = current.str("next")
            current = if (!nextUrl.isNullOrBlank()) apiGet(nextUrl, token) else null
        }
        return out
    }

    private fun apiGet(url: String, token: String): JsonObject {
        val req = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $token")
            .get()
            .build()
        httpClient.newCall(req).execute().use { resp ->
            val body = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) {
                throw ApiStatusException(resp.code, mapApiError(resp.code))
            }
            return json.parseToJsonElement(body).jsonObject
        }
    }

    private fun fetchEmbedEntity(kind: String, id: String): JsonObject {
        val req = Request.Builder()
            .url("$embedBaseUrl/$kind/$id")
            .get()
            .build()
        httpClient.newCall(req).execute().use { resp ->
            if (resp.code == 404) {
                throw SpotifyFetchException("Item tidak ditemukan atau bersifat privat (404).")
            }
            if (!resp.isSuccessful) {
                throw SpotifyFetchException("Gagal membaca halaman embed Spotify (HTTP ${resp.code}).")
            }
            val html = resp.body?.string().orEmpty()
            val idx = html.indexOf(NEXT_DATA_MARKER)
            if (idx < 0) throw SpotifyFetchException("Data __NEXT_DATA__ tidak ditemukan di halaman embed.")
            val start = idx + NEXT_DATA_MARKER.length
            val end = html.indexOf("</script>", start)
            if (end < 0) throw SpotifyFetchException("Format JSON halaman embed Spotify tidak valid.")
            val root = json.parseToJsonElement(html.substring(start, end)).jsonObject
            val pageProps = root.obj("props")?.obj("pageProps")
            if (pageProps?.get("status")?.jsonPrimitive?.intOrNull == 404) {
                throw SpotifyFetchException("Playlist atau lagu tidak ditemukan / bersifat privat (404).")
            }
            return pageProps
                ?.obj("state")
                ?.obj("data")
                ?.obj("entity")
                ?: throw SpotifyFetchException("Playlist atau lagu tidak tersedia / bersifat privat.")
        }
    }

    private fun normalizeApiTrack(
        raw: JsonObject,
        fallbackAlbum: JsonObject? = null,
        playlistIndex: Int? = null,
        playlistTotal: Int? = null,
    ): TrackMetadata? {
        val title = raw.str("name")?.trim()?.takeIf { it.isNotEmpty() } ?: return null
        val albumObj = raw.obj("album") ?: fallbackAlbum
        val artists = extractNames(raw.arr("artists")).ifEmpty { listOf("Unknown Artist") }
        val albumArtists = extractNames(albumObj?.arr("artists")).ifEmpty { artists }
        val coverUrl = pickCoverFromSources(albumObj?.arr("images"))
        val releaseYear = albumObj?.str("release_date")?.take(4).orEmpty()
        val isrc = raw.obj("external_ids")?.str("isrc")

        val trackNumber = playlistIndex ?: (raw["track_number"]?.jsonPrimitive?.intOrNull ?: 1)
        val totalTracks = playlistTotal ?: (albumObj?.get("total_tracks")?.jsonPrimitive?.intOrNull ?: 1)

        return TrackMetadata(
            spotifyId = raw.str("id").orEmpty(),
            title = title,
            artists = artists,
            album = albumObj?.str("name")?.trim() ?: "Unknown Album",
            albumArtists = albumArtists,
            releaseYear = releaseYear,
            trackNumber = trackNumber,
            totalTracks = totalTracks,
            discNumber = raw["disc_number"]?.jsonPrimitive?.intOrNull ?: 1,
            durationMs = raw["duration_ms"]?.jsonPrimitive?.longOrNull ?: 0L,
            coverUrl = coverUrl,
            isrc = isrc,
            needsEnrichment = false,
        )
    }

    private fun mapApiError(status: Int): String = when (status) {
        401 -> "Kredensial Spotify ditolak (401). Periksa Client ID & Client Secret."
        403 -> "Akses Spotify API ditolak (403)."
        404 -> "Playlist, album, atau track tidak ditemukan / bersifat privat (404)."
        429 -> "Terkena batas permintaan Spotify API (429). Coba lagi sebentar."
        else -> "Error Spotify API ($status)."
    }

    private fun pickCoverFromSources(images: JsonArray?): String? {
        if (images == null || images.isEmpty()) return null
        return images.mapNotNull { it as? JsonObject }
            .filter { !it.str("url").isNullOrBlank() }
            .maxByOrNull { img ->
                val w = img["width"]?.jsonPrimitive?.intOrNull
                    ?: img["maxWidth"]?.jsonPrimitive?.intOrNull
                    ?: 0
                val h = img["height"]?.jsonPrimitive?.intOrNull
                    ?: img["maxHeight"]?.jsonPrimitive?.intOrNull
                    ?: 0
                w * h
            }
            ?.str("url")
    }

    private fun extractNames(items: JsonArray?): List<String> {
        if (items == null) return emptyList()
        return items.mapNotNull { (it as? JsonObject)?.str("name")?.trim()?.takeIf { n -> n.isNotEmpty() } }
    }

    private class ApiStatusException(val statusCode: Int, message: String) : RuntimeException(message)

    companion object {
        private const val NEXT_DATA_MARKER = "<script id=\"__NEXT_DATA__\" type=\"application/json\">"
    }
}

private fun JsonObject.str(key: String): String? =
    (this[key] as? kotlinx.serialization.json.JsonPrimitive)?.contentOrNull

private fun JsonObject.obj(key: String): JsonObject? = this[key] as? JsonObject

private fun JsonObject.arr(key: String): JsonArray? = this[key] as? JsonArray
