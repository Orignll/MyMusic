package com.mymusic.app.data

import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test

class SpotifyMetadataClientTest {

    private fun fakeClient(handler: (String) -> Pair<Int, String>): SpotifyMetadataClient {
        val okHttp = OkHttpClient.Builder()
            .addInterceptor { chain ->
                val req = chain.request()
                val (code, body) = handler(req.url.toString())
                val mime = if (body.trimStart().startsWith("<")) "text/html" else "application/json"
                Response.Builder()
                    .request(req)
                    .protocol(Protocol.HTTP_1_1)
                    .code(code)
                    .message("OK")
                    .body(body.toResponseBody(mime.toMediaType()))
                    .build()
            }
            .build()
        return SpotifyMetadataClient(httpClient = okHttp)
    }

    @Test
    fun parsesPlaylistWith2026ItemsAndItemSchema() = runBlocking {
        val client = fakeClient { url ->
            when {
                url.contains("/api/token") -> 200 to """{"access_token":"tok","expires_in":3600}"""
                url.endsWith("/playlists/7EXNXlsq3sK3fAr66mLcx3") -> 200 to """
                    {
                      "name": "Man I Trust Playlist",
                      "owner": {"display_name": "Orignll"},
                      "images": [{"url": "https://img/pl.jpg", "width": 640, "height": 640}],
                      "items": {
                        "items": [
                          {
                            "item": {
                              "id": "trk1",
                              "type": "track",
                              "name": "Show Me How",
                              "artists": [{"name": "Men I Trust"}],
                              "duration_ms": 215000,
                              "album": {"name": "Oncle Jazz", "release_date": "2019", "images": []}
                            }
                          }
                        ],
                        "next": null
                      }
                    }
                """.trimIndent()
                else -> 404 to "{}"
            }
        }

        val col = client.fetch(
            urlOrUri = "https://open.spotify.com/playlist/7EXNXlsq3sK3fAr66mLcx3",
            clientId = "id",
            clientSecret = "sec",
        )
        assertEquals("Man I Trust Playlist", col.name)
        assertEquals(1, col.tracks.size)
        assertEquals("Show Me How", col.tracks[0].title)
        assertEquals("Men I Trust", col.tracks[0].artistsText)
    }

    @Test
    fun fallsBackToEmbedOn404AndReportsTrue404WhenEmbedAlsoMissing() = runBlocking {
        val embedHtml = """
            <html><script id="__NEXT_DATA__" type="application/json">{
              "props":{"pageProps":{"state":{"data":{"entity":{
                "name":"Today's Top Hits",
                "subtitle":"Spotify",
                "coverArt":{"sources":[{"url":"https://img/tth.jpg","width":640,"height":640}]},
                "trackList":[{"uri":"spotify:track:abc123","title":"Public Hit","subtitle":"Singer","duration":190000,"entityType":"track"}]
              }}}}}
            }</script></html>
        """.trimIndent()

        val clientPublic = fakeClient { url ->
            when {
                url.contains("/api/token") -> 200 to """{"access_token":"tok","expires_in":3600}"""
                url.contains("/v1/playlists/") -> 404 to """{"error":{"status":404}}"""
                url.contains("/embed/playlist/") -> 200 to embedHtml
                else -> 404 to "{}"
            }
        }

        val col = clientPublic.fetch(
            urlOrUri = "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M",
            clientId = "id",
            clientSecret = "sec",
        )
        assertEquals("Today's Top Hits", col.name)
        assertEquals(1, col.tracks.size)
        assertEquals("Public Hit", col.tracks[0].title)

        val privateEmbedHtml = """
            <html><script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"status":404}}}</script></html>
        """.trimIndent()
        val clientPrivate = fakeClient { url ->
            when {
                url.contains("/api/token") -> 200 to """{"access_token":"tok","expires_in":3600}"""
                url.contains("/v1/playlists/") -> 404 to """{"error":{"status":404}}"""
                url.contains("/embed/playlist/") -> 200 to privateEmbedHtml
                else -> 404 to "{}"
            }
        }

        try {
            clientPrivate.fetch(
                urlOrUri = "https://open.spotify.com/playlist/0000000000000000000000",
                clientId = "id",
                clientSecret = "sec",
            )
            fail("Expected SpotifyFetchException for private/nonexistent playlist")
        } catch (ex: SpotifyFetchException) {
            assertEquals("Playlist atau lagu tidak ditemukan / bersifat privat (404).", ex.message)
        }
    }
}
