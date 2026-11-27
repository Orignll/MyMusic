"""Tests for application configuration and environment helpers."""

from pathlib import Path

from mymusic.config import (
    AppConfig,
    find_ffmpeg,
    load_config,
    load_spotify_credentials,
    save_config,
)


def test_default_config_values() -> None:
    cfg = AppConfig()
    assert cfg.audio_format == "mp3"
    assert cfg.bitrate_kbps == 320
    assert cfg.sample_rate == 44100
    assert cfg.max_workers == 4
    assert cfg.output_dir.endswith("MyMusic")


def test_invalid_config_values_are_normalized() -> None:
    cfg = AppConfig(
        audio_format="invalid",
        bitrate_kbps=999,
        sample_rate=12345,
        filename_template="bad",
        max_workers=99,
        ui_scale_percent=500,
    )
    assert cfg.audio_format == "mp3"
    assert cfg.bitrate_kbps == 320
    assert cfg.sample_rate == 44100
    assert cfg.filename_template == "song_artist"
    assert cfg.max_workers == 8
    assert cfg.ui_scale_percent == 200


def test_save_and_load_config_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    cfg = AppConfig(
        output_dir=str(tmp_path / "music"),
        audio_format="flac",
        bitrate_kbps=256,
        include_track_number=False,
    )
    save_config(cfg, target)
    loaded = load_config(target)
    assert loaded == cfg


def test_load_spotify_credentials_from_env_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SPOTIFY_CLIENT_ID=test_id\nSPOTIFY_CLIENT_SECRET=test_secret\n",
        encoding="utf-8",
    )
    cid, secret = load_spotify_credentials(env_file)
    assert cid == "test_id"
    assert secret == "test_secret"


def test_ffmpeg_is_available() -> None:
    assert find_ffmpeg() is not None


def test_find_ffmpeg_prefers_bundled_meipass(tmp_path: Path, monkeypatch) -> None:
    import sys

    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    bundled = tmp_path / exe_name
    bundled.write_bytes(b"stub")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert find_ffmpeg() == str(bundled)
