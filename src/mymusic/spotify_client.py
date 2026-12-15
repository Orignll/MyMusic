"""Spotify URL/URI parser and Spotify Web API + Embed fallback metadata client."""

from __future__ import annotations

import json
import re
import threading
from typing import Any, Callable
from urllib.parse import urlparse

import requests
import spotipy
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyClientCredentials

from mymusic.config import load_spotify_credentials
from mymusic.models import CollectionMetadata, ResourceKind, SpotifyResource, TrackMetadata

_SUPPORTED_KINDS: tuple[ResourceKind, ...] = ("track", "album", "playlist")
_SPOTIFY_ID_RE = re.compile(r"^[A-Za-z0-9]{22}$")
_NEXT_DATA_MARKER = '<script id="__NEXT_DATA__" type="application/json">'


class SpotifyUrlError(ValueError):
    """Raised when a Spotify URL or URI is invalid or unsupported."""


class SpotifyCredentialsError(RuntimeError):
    """Raised when Spotify API credentials are missing or invalid."""


class SpotifyFetchError(RuntimeError):
    """Raised when fetching metadata from Spotify Web API fails."""


def parse_spotify_url(raw_input: str) -> SpotifyResource:
    """Parse a Spotify HTTP URL or spotify: URI into a SpotifyResource."""
    text = (raw_input or "").strip()
    if not text:
        raise SpotifyUrlError("Masukkan link atau URI Spotify yang valid.")

    if text.startswith("spotify:"):
        return _parse_spotify_uri(text)

    parsed = urlparse(text)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]

    if host != "open.spotify.com":
        raise SpotifyUrlError(
            "Link harus berasal dari open.spotify.com atau berupa spotify: URI."
        )

    segments = [seg for seg in parsed.path.split("/") if seg]
    if segments and segments[0].startswith("intl-"):
        segments = segments[1:]
    if segments and segments[0] == "embed":
        segments = segments[1:]

    if len(segments) < 2:
        raise SpotifyUrlError("Format link Spotify tidak dikenali.")

    kind_raw, spotify_id = segments[0].lower(), segments[1]
    return _build_resource(kind_raw, spotify_id, text)


def _parse_spotify_uri(uri: str) -> SpotifyResource:
    parts = [p for p in uri.split(":") if p]
    if len(parts) == 3:
        _, kind_raw, spotify_id = parts
    elif len(parts) == 5 and parts[1].lower() == "user":
        _, _, _, kind_raw, spotify_id = parts
    else:
        raise SpotifyUrlError("Format spotify: URI tidak dikenali.")
    return _build_resource(kind_raw.lower(), spotify_id, uri)


def _build_resource(kind_raw: str, spotify_id: str, source_url: str) -> SpotifyResource:
    if kind_raw in ("artist", "show", "episode", "user"):
        raise SpotifyUrlError(
            f"Tipe '{kind_raw}' belum didukung. Gunakan link track, album, atau playlist."
        )
    if kind_raw not in _SUPPORTED_KINDS:
        raise SpotifyUrlError(f"Tipe resource Spotify '{kind_raw}' tidak didukung.")
    if not _SPOTIFY_ID_RE.match(spotify_id):
        raise SpotifyUrlError(f"ID Spotify tidak valid: '{spotify_id}'.")

    kind: ResourceKind = kind_raw  # type: ignore[assignment]
    return SpotifyResource(kind=kind, spotify_id=spotify_id, source_url=source_url)


def _pick_cover_url(images: list[dict[str, Any]] | None) -> str | None:
    if not images:
        return None
    sorted_imgs = sorted(
        (img for img in images if isinstance(img, dict) and img.get("url")),
        key=lambda img: (img.get("width") or img.get("maxWidth") or 0)
        * (img.get("height") or img.get("maxHeight") or 0),
        reverse=True,
    )
    return sorted_imgs[0]["url"] if sorted_imgs else None


def _extract_names(items: list[dict[str, Any]] | None) -> list[str]:
    if not items:
        return []
    return [str(item["name"]).strip() for item in items if isinstance(item, dict) and item.get("name")]


def _extract_year(release_date: str | None) -> str:
    if not release_date:
        return ""
    return str(release_date).strip()[:4]


def _normalize_track(
    raw_track: dict[str, Any],
    *,
    fallback_album: dict[str, Any] | None = None,
    playlist_index: int | None = None,
    playlist_total: int | None = None,
) -> TrackMetadata | None:
    if not raw_track or not raw_track.get("name"):
        return None

    album_obj = raw_track.get("album") or fallback_album or {}
    artists = _extract_names(raw_track.get("artists"))
    album_artists = _extract_names(album_obj.get("artists")) or artists
    cover_url = _pick_cover_url(album_obj.get("images"))
    release_year = _extract_year(album_obj.get("release_date"))
    external_ids = raw_track.get("external_ids") or {}

    track_number = playlist_index if playlist_index is not None else int(raw_track.get("track_number") or 1)
    total_tracks = (
        playlist_total
        if playlist_total is not None
        else int(album_obj.get("total_tracks") or 1)
    )

    return TrackMetadata(
        spotify_id=str(raw_track.get("id") or ""),
        title=str(raw_track["name"]).strip(),
        artists=artists or ["Unknown Artist"],
        album=str(album_obj.get("name") or "Unknown Album").strip(),
        album_artists=album_artists or ["Unknown Artist"],
        release_year=release_year,
        track_number=track_number,
        total_tracks=total_tracks,
        disc_number=int(raw_track.get("disc_number") or 1),
        duration_ms=int(raw_track.get("duration_ms") or 0),
        cover_url=cover_url,
        isrc=external_ids.get("isrc"),
    )


def _default_http_get(url: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
    resp = requests.get(url, headers=headers or {}, timeout=15)
    return resp.status_code, resp.text


def _extract_embed_state(html: str) -> dict[str, Any]:
    idx = html.find(_NEXT_DATA_MARKER)
    if idx < 0:
        raise SpotifyFetchError("Halaman embed Spotify tidak berisi data __NEXT_DATA__.")
    start = idx + len(_NEXT_DATA_MARKER)
    end = html.find("</script>", start)
    if end < 0:
        raise SpotifyFetchError("Format JSON halaman embed Spotify tidak valid.")
    data = json.loads(html[start:end])
    page_props = (data.get("props") or {}).get("pageProps") or {}
    state = page_props.get("state")
    if not isinstance(state, dict):
        if page_props.get("status") == 404:
            raise SpotifyFetchError("Playlist atau item tidak ditemukan / bersifat privat (404).")
        raise SpotifyFetchError("Playlist tidak tersedia atau bersifat privat.")
    return state


class SpotifyMetadataClient:
    """Fetch normalized playlist, album, and track metadata via Spotify Web API + Embed fallback."""

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        *,
        sp_client: Any = None,
        http_get: Callable[[str, dict[str, str] | None], tuple[int, str]] = _default_http_get,
    ) -> None:
        self._http_get = http_get
        self._sp_lock = threading.Lock()
        if sp_client is not None:
            self._sp = sp_client
            return

        env_id, env_secret = load_spotify_credentials()
        cid = (client_id if client_id is not None else env_id).strip()
        secret = (client_secret if client_secret is not None else env_secret).strip()
        if not cid or not secret:
            raise SpotifyCredentialsError(
                "SPOTIFY_CLIENT_ID dan SPOTIFY_CLIENT_SECRET belum diisi. "
                "Tambahkan ke file .env atau menu Settings."
            )

        auth_manager = SpotifyClientCredentials(client_id=cid, client_secret=secret)
        self._sp = spotipy.Spotify(auth_manager=auth_manager, requests_timeout=15)

    def fetch(self, url_or_uri: str) -> CollectionMetadata:
        """Parse a Spotify URL/URI and fetch full metadata including all paginated tracks."""
        resource = parse_spotify_url(url_or_uri)
        try:
            if resource.kind == "track":
                return self._fetch_track(resource.spotify_id)
            if resource.kind == "album":
                return self._fetch_album(resource.spotify_id)
            return self._fetch_playlist(resource.spotify_id)
        except SpotifyException as exc:
            raise _map_spotify_exception(exc) from exc
        except (SpotifyUrlError, SpotifyCredentialsError, SpotifyFetchError):
            raise
        except Exception as exc:
            raise SpotifyFetchError(f"Gagal mengambil data dari Spotify: {exc}") from exc

    def _fetch_track(self, track_id: str) -> CollectionMetadata:
        raw = self._sp.track(track_id)
        track = _normalize_track(raw)
        if track is None:
            raise SpotifyFetchError("Data track dari Spotify kosong atau tidak tersedia.")
        return CollectionMetadata(
            kind="track",
            spotify_id=track_id,
            name=track.title,
            owner_or_artist=track.artists_text,
            cover_url=track.cover_url,
            tracks=[track],
        )

    def _fetch_album(self, album_id: str) -> CollectionMetadata:
        album = self._sp.album(album_id)
        album_artists = _extract_names(album.get("artists"))
        cover_url = _pick_cover_url(album.get("images"))
        album_tracks_page = (
            album.get("tracks")
            if isinstance(album.get("tracks"), dict)
            else album.get("items")
            if isinstance(album.get("items"), dict)
            else self._sp.album_tracks(album_id, limit=50)
        )
        raw_items = self._collect_pages(album_tracks_page)
        total = int(album.get("total_tracks") or len(raw_items) or 1)

        tracks: list[TrackMetadata] = []
        for idx, item in enumerate(raw_items, start=1):
            track = _normalize_track(
                item,
                fallback_album=album,
                playlist_index=int(item.get("track_number") or idx),
                playlist_total=total,
            )
            if track is not None:
                tracks.append(track)

        return CollectionMetadata(
            kind="album",
            spotify_id=album_id,
            name=str(album.get("name") or "Unknown Album").strip(),
            owner_or_artist=", ".join(album_artists) if album_artists else "Unknown Artist",
            cover_url=cover_url,
            tracks=tracks,
        )

    def _fetch_playlist(self, playlist_id: str) -> CollectionMetadata:
        try:
            playlist = self._sp.playlist(playlist_id)
        except SpotifyException as exc:
            if getattr(exc, "http_status", None) in (401, 403, 404):
                # Spotify Web API Client Credentials / Dev Mode restricts certain public
                # & Spotify-curated playlists with 403/404; fall back to public Embed data.
                return self._fetch_playlist_from_embed(playlist_id, fallback_playlist=None)
            raise

        owner = (playlist.get("owner") or {}).get("display_name") or "Spotify"
        cover_url = _pick_cover_url(playlist.get("images"))

        # Spotify 2026 Web API renamed playlist 'tracks' -> 'items' (and 'track' -> 'item').
        tracks_page = (
            playlist.get("items")
            if isinstance(playlist.get("items"), dict)
            else playlist.get("tracks")
            if isinstance(playlist.get("tracks"), dict)
            else None
        )
        if tracks_page is None:
            try:
                tracks_page = self._sp.playlist_items(playlist_id, limit=100)
            except SpotifyException as exc:
                if getattr(exc, "http_status", None) in (401, 403, 404):
                    return self._fetch_playlist_from_embed(playlist_id, fallback_playlist=playlist)
                raise

        raw_entries = self._collect_pages(tracks_page)
        valid_raw_tracks: list[dict[str, Any]] = []
        for entry in raw_entries:
            if not isinstance(entry, dict):
                continue
            track_obj = entry.get("item") if isinstance(entry.get("item"), dict) else entry.get("track")
            if isinstance(track_obj, dict) and track_obj.get("name"):
                if track_obj.get("type", "track") == "track":
                    valid_raw_tracks.append(track_obj)

        total = len(valid_raw_tracks)
        tracks: list[TrackMetadata] = []
        for idx, raw_track in enumerate(valid_raw_tracks, start=1):
            track = _normalize_track(
                raw_track,
                playlist_index=idx,
                playlist_total=total,
            )
            if track is not None:
                tracks.append(track)

        if not tracks:
            try:
                embed_col = self._fetch_playlist_from_embed(playlist_id, fallback_playlist=playlist)
                if embed_col.tracks:
                    return embed_col
            except SpotifyFetchError:
                pass

        return CollectionMetadata(
            kind="playlist",
            spotify_id=playlist_id,
            name=str(playlist.get("name") or "Unknown Playlist").strip(),
            owner_or_artist=str(owner).strip(),
            cover_url=cover_url,
            tracks=tracks,
        )

    def _fetch_playlist_from_embed(
        self,
        playlist_id: str,
        *,
        fallback_playlist: dict[str, Any] | None = None,
    ) -> CollectionMetadata:
        status, html = self._http_get(f"https://open.spotify.com/embed/playlist/{playlist_id}", None)
        if status == 404:
            raise SpotifyFetchError("Playlist tidak ditemukan atau bersifat privat (404).")
        if status >= 400:
            raise SpotifyFetchError(f"Gagal membaca embed playlist Spotify (HTTP {status}).")

        state = _extract_embed_state(html)
        entity = state.get("data", {}).get("entity") or {}
        if not entity:
            raise SpotifyFetchError("Playlist tidak tersedia atau bersifat privat.")

        api_name = (fallback_playlist or {}).get("name")
        api_owner = ((fallback_playlist or {}).get("owner") or {}).get("display_name")
        api_cover = _pick_cover_url((fallback_playlist or {}).get("images"))

        name = str(api_name or entity.get("name") or entity.get("title") or "Unknown Playlist").strip()
        owner = str(api_owner or entity.get("subtitle") or "Spotify").strip()
        cover_url = api_cover or _pick_cover_url((entity.get("coverArt") or {}).get("sources"))

        raw_track_list = [
            item
            for item in (entity.get("trackList") or [])
            if isinstance(item, dict) and item.get("title") and item.get("entityType", "track") == "track"
        ]
        total = len(raw_track_list)
        tracks: list[TrackMetadata] = []
        for idx, item in enumerate(raw_track_list, start=1):
            uri = str(item.get("uri") or "")
            track_id = uri.split(":")[-1] if ":" in uri else ""
            artists_raw = str(item.get("subtitle") or "").strip()
            artists = [a.strip() for a in artists_raw.split(",") if a.strip()] or ["Unknown Artist"]
            tracks.append(
                TrackMetadata(
                    spotify_id=track_id,
                    title=str(item["title"]).strip(),
                    artists=artists,
                    album=name,
                    album_artists=[owner],
                    release_year="",
                    track_number=idx,
                    total_tracks=total,
                    disc_number=1,
                    duration_ms=int(item.get("duration") or 0),
                    cover_url=cover_url,
                    needs_enrichment=bool(track_id),
                )
            )

        return CollectionMetadata(
            kind="playlist",
            spotify_id=playlist_id,
            name=name,
            owner_or_artist=owner,
            cover_url=cover_url,
            tracks=tracks,
        )

    def enrich_track(self, track: TrackMetadata) -> TrackMetadata:
        """Fetch per-track album, release year, and cover art for embed-sourced playlist tracks."""
        if not track.needs_enrichment or not track.spotify_id:
            return track

        try:
            with self._sp_lock:
                raw = self._sp.track(track.spotify_id)
            enriched = _normalize_track(
                raw,
                playlist_index=track.track_number,
                playlist_total=track.total_tracks,
            )
            if enriched is not None:
                return enriched
        except Exception:
            pass

        try:
            status, html = self._http_get(
                f"https://open.spotify.com/embed/track/{track.spotify_id}",
                None,
            )
            if status < 400:
                state = _extract_embed_state(html)
                entity = state.get("data", {}).get("entity") or {}
                per_track_cover = _pick_cover_url((entity.get("visualIdentity") or {}).get("image"))
                per_track_year = _extract_year((entity.get("releaseDate") or {}).get("isoString"))
                per_track_artists = _extract_names(entity.get("artists"))
                return TrackMetadata(
                    spotify_id=track.spotify_id,
                    title=track.title,
                    artists=per_track_artists or track.artists,
                    album=track.album,
                    album_artists=per_track_artists or track.album_artists,
                    release_year=per_track_year or track.release_year,
                    track_number=track.track_number,
                    total_tracks=track.total_tracks,
                    disc_number=track.disc_number,
                    duration_ms=track.duration_ms,
                    cover_url=per_track_cover or track.cover_url,
                    isrc=track.isrc,
                    needs_enrichment=False,
                )
        except Exception:
            pass

        return track

    def _collect_pages(self, page: dict[str, Any] | None) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        current = page
        while current:
            items.extend(current.get("items") or [])
            current = self._sp.next(current) if current.get("next") else None
        return items


def _map_spotify_exception(exc: SpotifyException) -> SpotifyFetchError:
    status = getattr(exc, "http_status", None)
    if status == 401:
        return SpotifyFetchError("Kredensial Spotify ditolak (401). Periksa Client ID & Client Secret.")
    if status == 404:
        return SpotifyFetchError("Playlist, album, atau track tidak ditemukan / bersifat privat (404).")
    if status == 429:
        return SpotifyFetchError("Terkena batas permintaan Spotify API (429). Coba lagi sebentar.")
    return SpotifyFetchError(f"Error Spotify API ({status}): {exc.msg}")
