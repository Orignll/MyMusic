package com.mymusic.app.data

import com.mymusic.app.model.ResourceKind
import org.junit.Assert.assertEquals
import org.junit.Test

class SpotifyParserTest {

    @Test
    fun parsesStandardLocaleEmbedAndUris() {
        val pl = SpotifyParser.parse("https://open.spotify.com/playlist/7EXNXlsq3sK3fAr66mLcx3?si=abc")
        assertEquals(ResourceKind.PLAYLIST, pl.kind)
        assertEquals("7EXNXlsq3sK3fAr66mLcx3", pl.spotifyId)

        val alb = SpotifyParser.parse("https://open.spotify.com/intl-id/album/4aawyAB9vmqN3uQ7FjRGTy")
        assertEquals(ResourceKind.ALBUM, alb.kind)
        assertEquals("4aawyAB9vmqN3uQ7FjRGTy", alb.spotifyId)

        val trk = SpotifyParser.parse("https://open.spotify.com/embed/track/4cOdK2wGLETKBW3PvgPWqT")
        assertEquals(ResourceKind.TRACK, trk.kind)

        val uri = SpotifyParser.parse("spotify:user:spotify:playlist:37i9dQZF1DXcBWIGoYBM5M")
        assertEquals(ResourceKind.PLAYLIST, uri.kind)
        assertEquals("37i9dQZF1DXcBWIGoYBM5M", uri.spotifyId)
    }

    @Test(expected = SpotifyUrlException::class)
    fun rejectsArtistLinks() {
        SpotifyParser.parse("https://open.spotify.com/artist/0OdUWJ0sBjDrqHygGUXeCF")
    }

    @Test(expected = SpotifyUrlException::class)
    fun rejectsNonSpotifyUrls() {
        SpotifyParser.parse("https://example.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
    }
}
