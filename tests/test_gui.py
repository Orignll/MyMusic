"""Automated PyQt6 GUI tests running offscreen."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QApplication

from mymusic.audio_engine import DownloadManager
from mymusic.config import AppConfig, find_ffmpeg, load_config
from mymusic.gui.main_window import MainWindow
from mymusic.gui.widgets import TrackTable, extract_dominant_color, render_rounded_cover
from mymusic.models import CollectionMetadata, TrackMetadata


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def _make_png_bytes(color: str) -> bytes:
    img = QImage(32, 32, QImage.Format.Format_ARGB32)
    img.fill(QColor(color))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


class _StubSpotifyClient:
    def __init__(self) -> None:
        self.fetch_calls = 0

    def fetch(self, _url: str) -> CollectionMetadata:
        self.fetch_calls += 1
        return CollectionMetadata(
            kind="playlist",
            spotify_id="pl_gui",
            name="Just Ado",
            owner_or_artist="Orignll",
            cover_url="https://img.example/cover.png",
            tracks=[
                TrackMetadata(
                    spotify_id="t1",
                    title="Alpha",
                    artists=["Artist One"],
                    album="Album",
                    album_artists=["Artist One"],
                    release_year="2025",
                    track_number=1,
                    total_tracks=3,
                    disc_number=1,
                    duration_ms=120000,
                ),
                TrackMetadata(
                    spotify_id="t2",
                    title="Beta",
                    artists=["Artist Two"],
                    album="Album",
                    album_artists=["Artist Two"],
                    release_year="2025",
                    track_number=2,
                    total_tracks=3,
                    disc_number=1,
                    duration_ms=140000,
                ),
                TrackMetadata(
                    spotify_id="t3",
                    title="Gamma",
                    artists=["Artist Three"],
                    album="Album",
                    album_artists=["Artist Three"],
                    release_year="2025",
                    track_number=3,
                    total_tracks=3,
                    disc_number=1,
                    duration_ms=160000,
                ),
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


def _pump_until_idle(qapp: QApplication, worker) -> None:
    for _ in range(120):
        qapp.processEvents()
        if worker is None or not worker.isRunning():
            break
        worker.wait(50)
    qapp.processEvents()


def test_dominant_color_and_rounded_cover(qapp) -> None:
    teal_bytes = _make_png_bytes("#2AB8C8")
    dominant = extract_dominant_color(teal_bytes)
    assert dominant.blue() > dominant.red()
    assert dominant.green() > dominant.red()

    pix = render_rounded_cover(teal_bytes, size=108, radius=12)
    assert pix.width() == 108
    assert pix.height() == 108


def test_settings_controls_and_persistence(qapp, tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    win = MainWindow(config_path=cfg_path, cover_fetcher=lambda _u: None)
    assert not win.windowIcon().isNull()

    win.btn_nav_settings.click()
    assert win.stack.currentIndex() == 1

    flac_idx = win.combo_format.findData("flac")
    win.combo_format.setCurrentIndex(flac_idx)
    assert win.combo_bitrate.isEnabled() is False
    assert win.filename_preview_label.text() == "01. Midnight City - M83.flac"

    opus_idx = win.combo_format.findData("opus")
    win.combo_format.setCurrentIndex(opus_idx)
    assert win.combo_bitrate.isEnabled() is True
    assert win.combo_sample_rate.isEnabled() is False
    assert win.combo_sample_rate.currentData() == 48000

    tpl_idx = win.combo_template.findData("artist_song")
    win.combo_template.setCurrentIndex(tpl_idx)
    win.chk_track_number.setChecked(False)
    assert win.filename_preview_label.text() == "M83 - Midnight City.opus"

    win.input_output_dir.setText(str(tmp_path / "downloads"))
    win.input_client_id.setText("cid_123")
    win.save_settings_from_form()

    reloaded = load_config(cfg_path)
    assert reloaded.audio_format == "opus"
    assert reloaded.filename_template == "artist_song"
    assert reloaded.include_track_number is False
    assert reloaded.spotify_client_id == "cid_123"
    win.close()


def test_preview_then_single_and_hold_select_downloads(qapp, tmp_path: Path) -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None

    stub_client = _StubSpotifyClient()
    teal_bytes = _make_png_bytes("#2AB8C8")
    cfg_path = tmp_path / "settings.json"
    win = MainWindow(
        config_path=cfg_path,
        client_factory=lambda _cfg: stub_client,
        manager_factory=lambda cfg: DownloadManager(
            cfg,
            provider=_StubAudioProvider(ffmpeg),
            ffmpeg_path=ffmpeg,
            cover_fetcher=lambda _url: None,
        ),
        cover_fetcher=lambda _url: teal_bytes,
    )
    win.config = AppConfig(output_dir=str(tmp_path / "out"), audio_format="mp3", bitrate_kbps=192)

    url = "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"
    win.url_input.setText(url)
    win.preview_from_input()
    _pump_until_idle(qapp, win.preview_worker)

    assert stub_client.fetch_calls == 1
    assert win.preview_card.title_label.text() == "Just Ado"
    assert win.track_table.rowCount() == 3
    assert win.track_table.item(0, TrackTable.COL_TITLE).text() == "Alpha"
    assert win.track_table.item(1, TrackTable.COL_STATUS).text() == "Ready"
    assert win.track_table.is_selection_mode is False
    assert win.track_table.isColumnHidden(TrackTable.COL_SELECT) is True
    assert win.track_table.cellWidget(0, TrackTable.COL_SELECT).isHidden() is True
    assert win.track_table.cellWidget(1, TrackTable.COL_STATUS) is not None

    # 1. Single-track download button on row 1 (Beta)
    win.download_single_track(1)
    _pump_until_idle(qapp, win.worker)

    assert stub_client.fetch_calls == 1
    assert win.track_table.item(0, TrackTable.COL_STATUS).text() == "Ready"
    assert win.track_table.item(1, TrackTable.COL_STATUS).text() == "Done"
    assert win.track_table.cellWidget(1, TrackTable.COL_STATUS) is None
    assert win.track_table.item(2, TrackTable.COL_STATUS).text() == "Ready"
    assert (tmp_path / "out" / "Just Ado" / "02. Beta - Artist Two.mp3").exists()
    assert not (tmp_path / "out" / "Just Ado" / "01. Alpha - Artist One.mp3").exists()

    # 2. Hold-to-select simulation: enter selection mode reveals checkboxes and hides row buttons
    win.track_table.enter_selection_mode(0)
    win.track_table.toggle_row(2)
    qapp.processEvents()
    assert win.track_table.is_selection_mode is True
    assert win.track_table.isColumnHidden(TrackTable.COL_SELECT) is False
    assert win.track_table.cellWidget(0, TrackTable.COL_SELECT).isHidden() is False
    assert win.track_table.cellWidget(0, TrackTable.COL_STATUS) is None
    assert win.track_table.selected_indices() == [0, 2]
    assert "2 tracks selected" in win.selection_bar.count_label.text()

    win.download_selected_tracks()
    _pump_until_idle(qapp, win.worker)

    assert win.track_table.is_selection_mode is False
    assert win.track_table.item(0, TrackTable.COL_STATUS).text() == "Done"
    assert win.track_table.item(2, TrackTable.COL_STATUS).text() == "Done"
    assert (tmp_path / "out" / "Just Ado" / "01. Alpha - Artist One.mp3").exists()
    assert (tmp_path / "out" / "Just Ado" / "03. Gamma - Artist Three.mp3").exists()
    win.close()
