"""Unit tests for Spotify URL parsing and Spotify Web API metadata client."""

from __future__ import annotations

import pytest
from spotipy.exceptions import SpotifyException

from mymusic.spotify_client import (
    SpotifyCredentialsError,
    SpotifyFetchError,
    SpotifyMetadataClient,
    SpotifyUrlError,
    parse_spotify_url,
)


@pytest.mark.parametrize(
    ("raw_url", "expected_kind", "expected_id"),
    [
        (
            "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M?si=abc123",
            "playlist",
            "37i9dQZF1DXcBWIGoYBM5M",
        ),
        (
            "https://open.spotify.com/intl-id/album/4aawyAB9vmqN3uQ7FjRGTy",
            "album",
            "4aawyAB9vmqN3uQ7FjRGTy",
        ),
        (
            "https://open.spotify.com/embed/track/4cOdK2wGLETKBW3PvgPWqT",
            "track",
            "4cOdK2wGLETKBW3PvgPWqT",
        ),
        (
            "spotify:track:4cOdK2wGLETKBW3PvgPWqT",
            "track",
            "4cOdK2wGLETKBW3PvgPWqT",
        ),
        (
            "spotify:user:spotify:playlist:37i9dQZF1DXcBWIGoYBM5M",
            "playlist",
            "37i9dQZF1DXcBWIGoYBM5M",
        ),
    ],
)
def test_parse_spotify_url_valid(raw_url: str, expected_kind: str, expected_id: str) -> None:
    res = parse_spotify_url(raw_url)
    assert res.kind == expected_kind
    assert res.spotify_id == expected_id


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "https://example.com/playlist/37i9dQZF1DXcBWIGoYBM5M",
        "https://open.spotify.com/artist/0OdUWJ0sBjDrqHygGUXeCF",
        "https://open.spotify.com/episode/512ojhOuo1ktJprKbVcKyQ",
        "https://open.spotify.com/playlist/not_valid_id",
        "spotify:invalid:123",
    ],
)
def test_parse_spotify_url_invalid(bad_url: str) -> None:
    with pytest.raises(SpotifyUrlError):
        parse_spotify_url(bad_url)


class FakeSpotipy:
    """In-memory stub simulating spotipy.Spotify responses and pagination."""

    def __init__(self) -> None:
        self.pages: dict[str, dict] = {}
        self.error: SpotifyException | None = None

    def track(self, track_id: str) -> dict:
        if self.error:
            raise self.error
        return {
            "id": track_id,
            "name": "Never Gonna Give You Up",
            "artists": [{"name": "Rick Astley"}],
            "track_number": 1,
            "disc_number": 1,
            "duration_ms": 213573,
            "external_ids": {"isrc": "GBARL9300135"},
            "album": {
                "name": "Whenever You Need Somebody",
                "artists": [{"name": "Rick Astley"}],
                "release_date": "1987-11-16",
                "total_tracks": 10,
                "images": [
                    {"url": "https://img/small.jpg", "width": 64, "height": 64},
                    {"url": "https://img/large.jpg", "width": 640, "height": 640},
                ],
            },
        }

    def album(self, album_id: str) -> dict:
        if self.error:
            raise self.error
        self.pages["album_page_2"] = {
            "items": [
                {
                    "id": "track2",
                    "name": "Song Two",
                    "artists": [{"name": "Artist B"}],
                    "track_number": 2,
                    "disc_number": 1,
                    "duration_ms": 180000,
                }
            ],
            "next": None,
        }
        return {
            "id": album_id,
            "name": "Test Album",
            "artists": [{"name": "Artist A"}],
            "release_date": "2024-05-01",
            "total_tracks": 2,
            "images": [{"url": "https://img/album.jpg", "width": 640, "height": 640}],
            "tracks": {
                "items": [
                    {
                        "id": "track1",
                        "name": "Song One",
                        "artists": [{"name": "Artist A"}],
                        "track_number": 1,
                        "disc_number": 1,
                        "duration_ms": 200000,
                    }
                ],
                "next": "album_page_2",
            },
        }

    def playlist(self, playlist_id: str) -> dict:
        if self.error:
            raise self.error
        self.pages["pl_page_2"] = {
            "items": [
                {"track": None},
                {
                    "track": {
                        "type": "episode",
                        "name": "Ignored Episode",
                    }
                },
                {
                    "track": {
                        "id": "pl2",
                        "type": "track",
                        "name": "Playlist Track 2",
                        "artists": [{"name": "Artist 2"}],
                        "duration_ms": 195000,
                        "album": {
                            "name": "Album 2",
                            "release_date": "2022",
                            "images": [{"url": "https://img/t2.jpg", "width": 300, "height": 300}],
                        },
                    }
                },
            ],
            "next": None,
        }
        return {
            "id": playlist_id,
            "name": "Big Playlist",
            "owner": {"display_name": "Tester"},
            "images": [{"url": "https://img/pl.jpg", "width": 640, "height": 640}],
            "tracks": {
                "items": [
                    {
                        "track": {
                            "id": "pl1",
                            "type": "track",
                            "name": "Playlist Track 1",
                            "artists": [{"name": "Artist 1"}, {"name": "Feat Artist"}],
                            "duration_ms": 210000,
                            "album": {
                                "name": "Album 1",
                                "release_date": "2021-03-10",
                                "images": [{"url": "https://img/t1.jpg", "width": 640, "height": 640}],
                            },
                        }
                    }
                ],
                "next": "pl_page_2",
            },
        }

    def next(self, page: dict) -> dict | None:
        key = page.get("next")
        return self.pages.get(key) if key else None


def test_client_requires_credentials(monkeypatch) -> None:
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    with pytest.raises(SpotifyCredentialsError):
        SpotifyMetadataClient(client_id="", client_secret="")


def test_fetch_single_track() -> None:
    client = SpotifyMetadataClient(sp_client=FakeSpotipy())
    col = client.fetch("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT")
    assert col.kind == "track"
    assert col.name == "Never Gonna Give You Up"
    assert len(col.tracks) == 1
    t = col.tracks[0]
    assert t.cover_url == "https://img/large.jpg"
    assert t.release_year == "1987"
    assert t.isrc == "GBARL9300135"


def test_fetch_album_with_pagination() -> None:
    client = SpotifyMetadataClient(sp_client=FakeSpotipy())
    col = client.fetch("https://open.spotify.com/album/4aawyAB9vmqN3uQ7FjRGTy")
    assert col.kind == "album"
    assert col.name == "Test Album"
    assert len(col.tracks) == 2
    assert col.tracks[1].album == "Test Album"
    assert col.tracks[1].cover_url == "https://img/album.jpg"
    assert col.tracks[1].release_year == "2024"


def test_fetch_playlist_with_pagination_and_filters() -> None:
    client = SpotifyMetadataClient(sp_client=FakeSpotipy())
    col = client.fetch("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
    assert col.kind == "playlist"
    assert col.owner_or_artist == "Tester"
    assert len(col.tracks) == 2
    assert col.tracks[0].artists_text == "Artist 1, Feat Artist"
    assert col.tracks[0].track_number == 1
    assert col.tracks[1].track_number == 2
    assert col.tracks[1].total_tracks == 2


def test_spotify_404_raises_fetch_error() -> None:
    fake = FakeSpotipy()
    fake.error = SpotifyException(http_status=404, code=-1, msg="Not found")
    client = SpotifyMetadataClient(
        sp_client=fake,
        http_get=lambda _url, _hdr: (404, ""),
    )
    with pytest.raises(SpotifyFetchError, match="404"):
        client.fetch("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")


def test_playlist_supports_2026_items_and_item_schema() -> None:
    class _Schema2026Spotipy(FakeSpotipy):
        def playlist(self, playlist_id: str) -> dict:
            return {
                "id": playlist_id,
                "name": "Man I Trust Playlist",
                "owner": {"display_name": "Orignll"},
                "images": [{"url": "https://img/pl.jpg", "width": 640, "height": 640}],
                "items": {
                    "items": [
                        {"item": None},
                        {
                            "item": {
                                "id": "t2026",
                                "type": "track",
                                "name": "Show Me How",
                                "artists": [{"name": "Men I Trust"}],
                                "duration_ms": 215000,
                                "album": {
                                    "name": "Oncle Jazz",
                                    "release_date": "2019",
                                    "images": [{"url": "https://img/oncle.jpg", "width": 640, "height": 640}],
                                },
                            }
                        },
                    ],
                    "next": None,
                },
            }

    client = SpotifyMetadataClient(sp_client=_Schema2026Spotipy())
    col = client.fetch("https://open.spotify.com/playlist/7EXNXlsq3sK3fAr66mLcx3")
    assert col.name == "Man I Trust Playlist"
    assert len(col.tracks) == 1
    assert col.tracks[0].title == "Show Me How"
    assert col.tracks[0].artists == ["Men I Trust"]
    assert col.tracks[0].album == "Oncle Jazz"


def test_playlist_404_on_api_falls_back_to_embed_and_handles_embed_404_json() -> None:
    import json

    class _Restricted404PlaylistSpotipy(FakeSpotipy):
        def playlist(self, playlist_id: str) -> dict:
            raise SpotifyException(http_status=404, code=-1, msg="Resource not found")

    embed_payload = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "name": "Today's Top Hits",
                            "subtitle": "Spotify",
                            "coverArt": {"sources": [{"url": "https://img/tth.jpg", "width": 640, "height": 640}]},
                            "trackList": [
                                {
                                    "uri": "spotify:track:4cOdK2wGLETKBW3PvgPWqT",
                                    "title": "Public Song",
                                    "subtitle": "Pop Artist",
                                    "duration": 180000,
                                    "entityType": "track",
                                }
                            ],
                        }
                    }
                }
            }
        }
    }
    html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(embed_payload)}</script></html>'

    client = SpotifyMetadataClient(
        sp_client=_Restricted404PlaylistSpotipy(),
        http_get=lambda _url, _hdr: (200, html),
    )
    col = client.fetch("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
    assert col.name == "Today's Top Hits"
    assert len(col.tracks) == 1
    assert col.tracks[0].title == "Public Song"

    # Truly private / non-existent embed returns HTTP 200 with pageProps.status = 404 and no state
    private_html = '<html><script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"status":404}}}</script></html>'
    client_private = SpotifyMetadataClient(
        sp_client=_Restricted404PlaylistSpotipy(),
        http_get=lambda _url, _hdr: (200, private_html),
    )
    with pytest.raises(SpotifyFetchError, match="404"):
        client_private.fetch("https://open.spotify.com/playlist/0000000000000000000000")


def test_playlist_falls_back_to_embed_when_api_omits_tracks_and_401() -> None:
    import json

    class _RestrictedPlaylistSpotipy(FakeSpotipy):
        def playlist(self, playlist_id: str) -> dict:
            return {
                "id": playlist_id,
                "name": "MIT lv",
                "owner": {"display_name": "Orignll"},
                "images": [{"url": "https://mosaic.scdn.co/640/cover", "width": 640, "height": 640}],
            }

        def playlist_items(self, playlist_id: str, limit: int = 100) -> dict:
            raise SpotifyException(http_status=401, code=-1, msg="Valid user authentication required")

    embed_payload = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "name": "MIT lv",
                            "subtitle": "Orignll",
                            "coverArt": {"sources": [{"url": "https://mosaic/640", "width": 640, "height": 640}]},
                            "trackList": [
                                {
                                    "uri": "spotify:track:3adTKXlKNUwwEZswm4lxGz",
                                    "title": "Porcelain - live",
                                    "subtitle": "Men I Trust",
                                    "duration": 213529,
                                    "entityType": "track",
                                }
                            ],
                        }
                    }
                }
            }
        }
    }
    html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(embed_payload)}</script></html>'

    client = SpotifyMetadataClient(
        sp_client=_RestrictedPlaylistSpotipy(),
        http_get=lambda _url, _hdr: (200, html),
    )
    col = client.fetch("https://open.spotify.com/playlist/7EXNXlsq3sK3fAr66mLcx3")
    assert col.name == "MIT lv"
    assert col.owner_or_artist == "Orignll"
    assert col.cover_url == "https://mosaic.scdn.co/640/cover"
    assert len(col.tracks) == 1
    assert col.tracks[0].title == "Porcelain - live"
    assert col.tracks[0].artists == ["Men I Trust"]
    assert col.tracks[0].spotify_id == "3adTKXlKNUwwEZswm4lxGz"
    assert col.tracks[0].needs_enrichment is True

    enriched = client.enrich_track(col.tracks[0])
    assert enriched.album == "Whenever You Need Somebody"
    assert enriched.cover_url == "https://img/large.jpg"
    assert enriched.release_year == "1987"
    assert enriched.track_number == 1
    assert enriched.needs_enrichment is False


def test_enrich_track_falls_back_to_embed_track_when_api_fails() -> None:
    import json

    from mymusic.models import TrackMetadata

    class _FailingTrackSpotipy(FakeSpotipy):
        def track(self, track_id: str) -> dict:
            raise SpotifyException(http_status=403, code=-1, msg="Forbidden")

    embed_track = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "artists": [{"name": "Men I Trust"}],
                            "releaseDate": {"isoString": "2025-02-11T00:00:00Z"},
                            "visualIdentity": {
                                "image": [{"url": "https://img/per_track_640.jpg", "maxWidth": 640, "maxHeight": 640}]
                            },
                        }
                    }
                }
            }
        }
    }
    html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(embed_track)}</script></html>'

    client = SpotifyMetadataClient(
        sp_client=_FailingTrackSpotipy(),
        http_get=lambda _url, _hdr: (200, html),
    )
    base_track = TrackMetadata(
        spotify_id="3adTKXlKNUwwEZswm4lxGz",
        title="Porcelain - live",
        artists=["Men I Trust"],
        album="MIT lv",
        album_artists=["Orignll"],
        release_year="",
        track_number=4,
        total_tracks=44,
        disc_number=1,
        duration_ms=213529,
        cover_url="https://mosaic/shared.jpg",
        needs_enrichment=True,
    )
    enriched = client.enrich_track(base_track)
    assert enriched.cover_url == "https://img/per_track_640.jpg"
    assert enriched.release_year == "2025"
    assert enriched.track_number == 4
    assert enriched.needs_enrichment is False
