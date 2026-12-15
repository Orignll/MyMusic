"""Unit tests for candidate matching and parallel DownloadManager."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path

import pytest

from mymusic.audio_engine import (
    AudioMatchError,
    DownloadManager,
    select_best_candidate,
)
from mymusic.config import AppConfig, find_ffmpeg
from mymusic.models import CollectionMetadata, TrackMetadata


def _make_track(idx: int = 1, title: str = "Midnight City", artist: str = "M83") -> TrackMetadata:
    return TrackMetadata(
        spotify_id=f"sp_{idx}",
        title=title,
        artists=[artist],
        album="Hurry Up, We're Dreaming",
        album_artists=[artist],
        release_year="2011",
        track_number=idx,
        total_tracks=2,
        disc_number=1,
        duration_ms=243000,
    )


def test_select_best_candidate_prefers_clean_official_match() -> None:
    track = _make_track()
    entries = [
        {
            "title": "M83 - Midnight City (Sped Up Remix)",
            "uploader": "Random",
            "duration": 210,
            "webpage_url": "https://yt/remix",
        },
        {
            "title": "M83 - Midnight City (Official Audio)",
            "uploader": "M83 - Topic",
            "duration": 244,
            "webpage_url": "https://yt/official",
        },
    ]
    chosen = select_best_candidate(entries, track)
    assert chosen["webpage_url"] == "https://yt/official"


def test_select_best_candidate_rejects_duration_mismatch() -> None:
    track = _make_track()
    entries = [
        {
            "title": "M83 - Midnight City",
            "uploader": "M83",
            "duration": 400,
            "webpage_url": "https://yt/long",
        }
    ]
    with pytest.raises(AudioMatchError):
        select_best_candidate(entries, track, use_closest_match=False)

    fallback = select_best_candidate(entries, track, use_closest_match=True)
    assert fallback["webpage_url"] == "https://yt/long"


class FakeAudioProvider:
    """Writes a tiny real WAV file so FFmpeg + Mutagen run cleanly without network."""

    def __init__(self, ffmpeg_path: str) -> None:
        self.ffmpeg_path = ffmpeg_path
        self.calls: list[str] = []

    def search_and_download(self, track: TrackMetadata, temp_dir: Path, **kwargs) -> Path:
        self.calls.append(track.spotify_id)
        out = temp_dir / "source.wav"
        subprocess.run(
            [self.ffmpeg_path, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.1", str(out)],
            check=True,
            capture_output=True,
        )
        return out


def test_download_manager_parallel_and_resume_skip(tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    cfg = AppConfig(output_dir=str(tmp_path), audio_format="mp3", bitrate_kbps=192, max_workers=2)
    provider = FakeAudioProvider(ffmpeg)
    manager = DownloadManager(
        cfg,
        provider=provider,
        ffmpeg_path=ffmpeg,
        cover_fetcher=lambda _url: None,
    )

    t1 = _make_track(1, "Track Alpha", "Artist One")
    t2 = _make_track(2, "Track Beta", "Artist Two")
    collection = CollectionMetadata(
        kind="playlist",
        spotify_id="pl123",
        name="My Playlist",
        owner_or_artist="Tester",
        tracks=[t1, t2],
    )

    events: list[str] = []
    summary1 = manager.download_collection(
        collection,
        on_progress=lambda r: events.append(f"{r.index}:{r.status}"),
    )
    assert summary1.total == 2
    assert summary1.completed == 2
    assert summary1.failed == 0
    assert (tmp_path / "My Playlist" / "01. Track Alpha - Artist One.mp3").exists()
    assert (tmp_path / "My Playlist" / "02. Track Beta - Artist Two.mp3").exists()

    # Second run should skip both tracks via manifest/file check without calling provider again.
    provider.calls.clear()
    summary2 = manager.download_collection(collection)
    assert summary2.skipped == 2
    assert summary2.completed == 0
    assert provider.calls == []


def test_download_manager_respects_cancel_event(tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    cfg = AppConfig(output_dir=str(tmp_path), audio_format="mp3", max_workers=1)
    provider = FakeAudioProvider(ffmpeg)
    manager = DownloadManager(cfg, provider=provider, ffmpeg_path=ffmpeg, cover_fetcher=lambda _u: None)

    collection = CollectionMetadata(
        kind="track",
        spotify_id="t1",
        name="Cancelled Track",
        owner_or_artist="Artist",
        tracks=[_make_track(1, "Cancelled Track", "Artist")],
    )
    cancel = threading.Event()
    cancel.set()

    summary = manager.download_collection(collection, cancel_event=cancel)
    assert summary.cancelled == 1
    assert summary.completed == 0
    assert provider.calls == []


def test_download_manager_enriches_per_track_cover_and_album(tmp_path: Path) -> None:
    from mutagen.id3 import ID3

    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    cfg = AppConfig(output_dir=str(tmp_path), audio_format="mp3", bitrate_kbps=192, max_workers=1)
    provider = FakeAudioProvider(ffmpeg)
    fetched_urls: list[str | None] = []

    def _enrich(track: TrackMetadata) -> TrackMetadata:
        return TrackMetadata(
            spotify_id=track.spotify_id,
            title=track.title,
            artists=track.artists,
            album="Real Album Name",
            album_artists=track.album_artists,
            release_year="2025",
            track_number=track.track_number,
            total_tracks=track.total_tracks,
            disc_number=1,
            duration_ms=track.duration_ms,
            cover_url="https://img/per_track_cover.jpg",
            needs_enrichment=False,
        )

    def _cover(url: str | None) -> bytes | None:
        fetched_urls.append(url)
        return None

    manager = DownloadManager(
        cfg,
        provider=provider,
        ffmpeg_path=ffmpeg,
        cover_fetcher=_cover,
        track_enricher=_enrich,
    )
    track = TrackMetadata(
        spotify_id="t_enrich",
        title="Enrich Song",
        artists=["Artist"],
        album="Shared Playlist",
        album_artists=["Owner"],
        release_year="",
        track_number=1,
        total_tracks=1,
        disc_number=1,
        duration_ms=200000,
        cover_url="https://mosaic/shared.jpg",
        needs_enrichment=True,
    )
    collection = CollectionMetadata(
        kind="playlist",
        spotify_id="pl_e",
        name="Shared Playlist",
        owner_or_artist="Owner",
        tracks=[track],
    )
    summary = manager.download_collection(collection)
    assert summary.completed == 1
    assert fetched_urls == ["https://img/per_track_cover.jpg"]

    out_mp3 = tmp_path / "Shared Playlist" / "01. Enrich Song - Artist.mp3"
    tags = ID3(str(out_mp3))
    assert str(tags["TALB"]) == "Real Album Name"
    assert str(tags["TDRC"]) == "2025"


def test_ytdlp_provider_base_opts_detects_js_runtime(monkeypatch) -> None:
    from mymusic.audio_engine import YtDlpAudioProvider

    monkeypatch.setattr("shutil.which", lambda name: "C:/node.exe" if name == "node" else None)
    opts = YtDlpAudioProvider()._base_opts()
    assert opts["js_runtimes"] == {"node": {"path": "C:/node.exe"}}
    assert opts["retries"] == 3


def test_download_manager_subset_track_indices(tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    cfg = AppConfig(output_dir=str(tmp_path), audio_format="mp3", bitrate_kbps=192, max_workers=1)
    provider = FakeAudioProvider(ffmpeg)
    manager = DownloadManager(cfg, provider=provider, ffmpeg_path=ffmpeg, cover_fetcher=lambda _u: None)

    tracks = [_make_track(1, "First", "A1"), _make_track(2, "Second", "A2"), _make_track(3, "Third", "A3")]
    collection = CollectionMetadata(
        kind="playlist",
        spotify_id="pl_sub",
        name="Subset Mix",
        owner_or_artist="Tester",
        tracks=tracks,
    )
    summary = manager.download_collection(collection, track_indices=[1])
    assert summary.total == 1
    assert summary.completed == 1
    assert summary.results[0].index == 1
    assert provider.calls == ["sp_2"]
    assert not (tmp_path / "Subset Mix" / "01. First - A1.mp3").exists()
    assert (tmp_path / "Subset Mix" / "02. Second - A2.mp3").exists()
