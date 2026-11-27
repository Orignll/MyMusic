"""Integration tests for FFmpeg transcoding and Mutagen metadata/cover tagging."""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path

import pytest
from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from mutagen.oggopus import OggOpus
from mutagen.wave import WAVE

from mymusic.audio_engine import build_ffmpeg_command
from mymusic.config import AppConfig, find_ffmpeg
from mymusic.models import TrackMetadata
from mymusic.tagger import tag_audio_file

# Minimal valid 1x1 transparent PNG bytes.
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def _sample_track() -> TrackMetadata:
    return TrackMetadata(
        spotify_id="track123",
        title="Test Song",
        artists=["Artist One", "Artist Two"],
        album="Test Album",
        album_artists=["Artist One"],
        release_year="2025",
        track_number=2,
        total_tracks=8,
        disc_number=1,
        duration_ms=1000,
    )


@pytest.mark.parametrize("audio_format", ["mp3", "m4a", "flac", "opus", "wav"])
def test_transcode_and_tag_all_formats(tmp_path: Path, audio_format: str) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    src_wav = tmp_path / "silence.wav"
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.2", str(src_wav)],
        check=True,
        capture_output=True,
    )

    cfg = AppConfig(audio_format=audio_format, bitrate_kbps=192, sample_rate=44100)
    out_file = tmp_path / f"out.{audio_format}"
    cmd = build_ffmpeg_command(ffmpeg, src_wav, out_file, cfg)
    subprocess.run(cmd, check=True, capture_output=True)
    assert out_file.exists() and out_file.stat().st_size > 0

    track = _sample_track()
    tag_audio_file(out_file, track, _TINY_PNG)

    if audio_format == "mp3":
        tags = ID3(str(out_file))
        assert str(tags["TIT2"]) == "Test Song"
        assert str(tags["TPE1"]) == "Artist One, Artist Two"
        assert len(tags.getall("APIC")) == 1
    elif audio_format == "m4a":
        tags = MP4(str(out_file)).tags
        assert tags is not None
        assert tags["\xa9nam"] == ["Test Song"]
        assert len(tags["covr"]) == 1
    elif audio_format == "flac":
        audio = FLAC(str(out_file))
        assert audio["TITLE"] == ["Test Song"]
        assert len(audio.pictures) == 1
    elif audio_format == "opus":
        audio = OggOpus(str(out_file))
        assert audio["TITLE"] == ["Test Song"]
        assert "metadata_block_picture" in audio
    elif audio_format == "wav":
        audio = WAVE(str(out_file))
        assert audio.tags is not None
        assert str(audio.tags["TIT2"]) == "Test Song"
