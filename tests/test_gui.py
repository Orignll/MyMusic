"""Automated PyQt6 GUI tests running offscreen."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtWidgets import QApplication

from mymusic.audio_engine import DownloadManager
from mymusic.config import AppConfig, find_ffmpeg, load_config
from mymusic.gui.main_window import MainWindow
from mymusic.models import CollectionMetadata, TrackMetadata


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


class _StubSpotifyClient:
    def fetch(self, _url: str) -> CollectionMetadata:
        return CollectionMetadata(
            kind="playlist",
            spotify_id="pl_gui",
            name="GUI Test Mix",
            owner_or_artist="Tester",
            tracks=[
                TrackMetadata(
                    spotify_id="t1",
                    title="Alpha",
                    artists=["Artist One"],
                    album="Album",
                    album_artists=["Artist One"],
                    release_year="2025",
                    track_number=1,
                    total_tracks=1,
                    disc_number=1,
                    duration_ms=120000,
                )
            ],
        )


class _StubAudioProvider:
    def __init__(self, ffmpeg_path: str) -> None:
        self.ffmpeg_path = ffmpeg_path

    def search_and_download(self, _track: TrackMetadata, temp_dir: Path, **kwargs) -> Path:
        out = temp_dir / "source.wav"
        subprocess.run(
            [self.ffmpeg_path, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.1", str(out)],
            check=True,
            capture_output=True,
        )
        return out


def test_settings_controls_and_persistence(qapp, tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    win = MainWindow(config_path=cfg_path)
    assert not win.windowIcon().isNull()

    # Switch to Settings page
    win.btn_nav_settings.click()
    assert win.stack.currentIndex() == 1

    # Lossless format disables bitrate combo
    flac_idx = win.combo_format.findData("flac")
    win.combo_format.setCurrentIndex(flac_idx)
    assert win.combo_bitrate.isEnabled() is False
    assert win.filename_preview_label.text() == "01. Midnight City - M83.flac"

    # Opus locks sample rate to 48 kHz
    opus_idx = win.combo_format.findData("opus")
    win.combo_format.setCurrentIndex(opus_idx)
    assert win.combo_bitrate.isEnabled() is True
    assert win.combo_sample_rate.isEnabled() is False
    assert win.combo_sample_rate.currentData() == 48000

    # Template toggle updates preview
    tpl_idx = win.combo_template.findData("artist_song")
    win.combo_template.setCurrentIndex(tpl_idx)
    win.chk_track_number.setChecked(False)
    assert win.filename_preview_label.text() == "M83 - Midnight City.opus"

    # Save and reload
    win.input_output_dir.setText(str(tmp_path / "downloads"))
    win.input_client_id.setText("cid_123")
    win.save_settings_from_form()

    reloaded = load_config(cfg_path)
    assert reloaded.audio_format == "opus"
    assert reloaded.filename_template == "artist_song"
    assert reloaded.include_track_number is False
    assert reloaded.spotify_client_id == "cid_123"
    win.close()


def test_gui_download_flow_updates_table_and_progress(qapp, tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    cfg_path = tmp_path / "settings.json"
    win = MainWindow(
        config_path=cfg_path,
        client_factory=lambda _cfg: _StubSpotifyClient(),
        manager_factory=lambda cfg: DownloadManager(
            cfg,
            provider=_StubAudioProvider(ffmpeg),
            ffmpeg_path=ffmpeg,
            cover_fetcher=lambda _url: None,
        ),
    )
    win.config = AppConfig(output_dir=str(tmp_path / "out"), audio_format="mp3", bitrate_kbps=192)
    win.url_input.setText("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
    win.enqueue_from_input()

    assert win.worker is not None
    # Process Qt events until QThread completes
    for _ in range(100):
        qapp.processEvents()
        if not win.worker.isRunning():
            break
        win.worker.wait(50)
    qapp.processEvents()

    assert win.track_table.rowCount() == 1
    assert win.track_table.item(0, 1).text() == "Alpha"
    assert win.track_table.item(0, 4).text() == "Done"
    assert win.progress_bar.value() == 100
    assert (tmp_path / "out" / "GUI Test Mix" / "01. Alpha - Artist One.mp3").exists()
    win.close()
