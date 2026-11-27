"""Tests for filename sanitization, templates, and resume manifest."""

from pathlib import Path

from mymusic.config import AppConfig
from mymusic.manifest import DownloadManifest
from mymusic.models import CollectionMetadata, TrackMetadata
from mymusic.naming import build_track_filename, resolve_collection_dir, sanitize_filename


def _sample_track(number: int = 3, title: str = "Song: Test?", artists: list[str] | None = None) -> TrackMetadata:
    return TrackMetadata(
        spotify_id=f"id_{number}",
        title=title,
        artists=artists or ["Artist A", "Artist B"],
        album="Album",
        album_artists=["Artist A"],
        release_year="2024",
        track_number=number,
        total_tracks=12,
        disc_number=1,
        duration_ms=200000,
    )


def test_sanitize_filename_preserves_unicode_and_strips_reserved() -> None:
    assert sanitize_filename("こんにちは / 世界?") == "こんにちは _ 世界_"
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("   ...  ") == "untitled"


def test_build_track_filename_templates() -> None:
    track = _sample_track(number=3, title="Hello", artists=["Alice"])

    cfg1 = AppConfig(filename_template="song_artist", include_track_number=True, audio_format="mp3")
    assert build_track_filename(track, cfg1) == "03. Hello - Alice.mp3"

    cfg2 = AppConfig(filename_template="artist_song", include_track_number=False, audio_format="flac")
    assert build_track_filename(track, cfg2) == "Alice - Hello.flac"

    cfg3 = AppConfig(filename_template="song_only", include_track_number=True, audio_format="m4a")
    assert build_track_filename(track, cfg3, pad_width=3) == "003. Hello.m4a"


def test_resolve_collection_dir(tmp_path: Path) -> None:
    track_col = CollectionMetadata(kind="track", spotify_id="t1", name="One", owner_or_artist="A")
    assert resolve_collection_dir(track_col, tmp_path) == tmp_path

    pl_col = CollectionMetadata(kind="playlist", spotify_id="p1", name="Chill / Mix", owner_or_artist="User")
    assert resolve_collection_dir(pl_col, tmp_path) == tmp_path / "Chill _ Mix"


def test_manifest_resume_tracking(tmp_path: Path) -> None:
    track = _sample_track(number=1, title="Track One", artists=["Solo"])
    target = tmp_path / "01. Track One - Solo.mp3"
    manifest = DownloadManifest(tmp_path)

    assert manifest.is_completed(track, target) is False
    target.write_bytes(b"audio-bytes")
    manifest.mark_completed(track, target)

    reloaded = DownloadManifest(tmp_path)
    assert reloaded.is_completed(track, target) is True
