"""Modern PyQt6 main window for MyMusic."""

from __future__ import annotations

import ctypes
import logging
import sys
from collections import deque
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mymusic import __version__
from mymusic.audio_engine import DownloadManager, DownloadSummary, TrackResult, TrackStatus
from mymusic.config import (
    AppConfig,
    SUPPORTED_BITRATES,
    SUPPORTED_SAMPLE_RATES,
    default_config_path,
    find_asset,
    find_ffmpeg,
    load_config,
    load_spotify_credentials,
    save_config,
)
from mymusic.gui.styles import build_stylesheet
from mymusic.gui.widgets import CollectionPreviewCard, StatusPillDelegate
from mymusic.gui.worker import DownloadWorker, PreviewWorker
from mymusic.models import CollectionMetadata, TrackMetadata
from mymusic.naming import build_track_filename
from mymusic.spotify_client import SpotifyMetadataClient
from mymusic.tagger import download_cover_bytes

_STATUS_META: dict[str, tuple[str, str]] = {
    "ready": ("Ready", "#A1A1AA"),
    "queued": ("Queued", "#A1A1AA"),
    "downloading": ("Downloading", "#38BDF8"),
    "converting": ("Converting", "#FBBF24"),
    "tagging": ("Tagging", "#A78BFA"),
    "done": ("Done", "#4ADE80"),
    "skipped": ("Skipped", "#2DD4BF"),
    "failed": ("Failed", "#F87171"),
    "cancelled": ("Cancelled", "#71717A"),
}

_FORMAT_LABELS = [
    ("MP3", "mp3"),
    ("M4A (AAC)", "m4a"),
    ("Opus", "opus"),
    ("FLAC (Lossless)", "flac"),
    ("WAV (Lossless)", "wav"),
]

_TEMPLATE_LABELS = [
    ("Title - Artist", "song_artist"),
    ("Artist - Title", "artist_song"),
    ("Title Only", "song_only"),
]

_SCALE_OPTIONS = [75, 100, 125, 150, 175, 200]


def _format_duration(duration_ms: int) -> str:
    total_sec = max(0, duration_ms // 1000)
    minutes, seconds = divmod(total_sec, 60)
    return f"{minutes}:{seconds:02d}"


def _enable_windows_dark_titlebar(window: QMainWindow) -> None:
    """Apply native Windows 10/11 dark mode title bar when supported."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(window.winId())
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1)
        # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE (Win 10 20H1+ / Win 11)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def _setup_file_logger(log_dir: Path) -> logging.Logger:
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("mymusic.gui")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_dir / "mymusic.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    return logger


class MainWindow(QMainWindow):
    """Primary desktop window with Preview, Downloader, and Settings views."""

    def __init__(
        self,
        *,
        config_path: Path | None = None,
        client_factory: Callable[[AppConfig], SpotifyMetadataClient] | None = None,
        manager_factory: Callable[[AppConfig], DownloadManager] | None = None,
        cover_fetcher: Callable[[str | None], bytes | None] = download_cover_bytes,
    ) -> None:
        super().__init__()
        self.config_path = config_path or default_config_path()
        self.config = load_config(self.config_path)
        self._client_factory = client_factory
        self._manager_factory = manager_factory
        self._cover_fetcher = cover_fetcher
        self._logger = _setup_file_logger(self.config_path.parent)

        self.url_queue: deque[str] = deque()
        self.worker: DownloadWorker | None = None
        self.preview_worker: PreviewWorker | None = None
        self.previewed_url: str = ""
        self.previewed_collection: CollectionMetadata | None = None
        self.previewed_cover: bytes | None = None
        self.current_collection: CollectionMetadata | None = None
        self.last_output_dir: Path = Path(self.config.output_dir)
        self._track_states: dict[int, TrackStatus] = {}

        self.setWindowTitle(f"MyMusic {__version__}")
        icon_file = find_asset("app.ico") or find_asset("app.png")
        if icon_file is not None:
            self.setWindowIcon(QIcon(str(icon_file)))
        self._apply_window_size_and_style()
        self._build_ui()
        self._load_settings_into_form()
        self._refresh_readiness_pills()
        _enable_windows_dark_titlebar(self)

    def _apply_window_size_and_style(self) -> None:
        scale = self.config.ui_scale_percent / 100.0
        self.setStyleSheet(build_stylesheet(self.config.ui_scale_percent))
        self.resize(round(940 * min(scale, 1.35)), round(690 * min(scale, 1.35)))
        self.setMinimumSize(780, 580)

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_header())

        self.stack = QStackedWidget()
        self.downloader_page = self._build_downloader_page()
        self.settings_page = self._build_settings_page()
        self.stack.addWidget(self.downloader_page)
        self.stack.addWidget(self.settings_page)
        root_layout.addWidget(self.stack, stretch=1)

        self.setCentralWidget(root)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("HeaderBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(22, 12, 22, 12)
        layout.setSpacing(12)

        logo_png = find_asset("app.png")
        if logo_png is not None:
            logo_label = QLabel()
            pixmap = QPixmap(str(logo_png)).scaled(
                36,
                36,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_label.setPixmap(pixmap)
            logo_label.setFixedSize(36, 36)
            layout.addWidget(logo_label)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title = QLabel("MyMusic")
        title.setObjectName("AppTitle")
        subtitle = QLabel(f"Spotify Downloader & Audio Converter · v{__version__}")
        subtitle.setObjectName("Muted")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        layout.addLayout(title_col)

        layout.addStretch(1)

        indicator_row = QHBoxLayout()
        indicator_row.setContentsMargins(0, 0, 6, 0)
        indicator_row.setSpacing(6)
        self.api_dot = QLabel()
        self.api_dot.setFixedSize(8, 8)
        self.api_label = QLabel("Spotify API")
        self.api_label.setObjectName("StatusText")
        indicator_row.addWidget(self.api_dot)
        indicator_row.addWidget(self.api_label)
        layout.addLayout(indicator_row)

        nav_frame = QFrame()
        nav_frame.setObjectName("NavSegment")
        nav_layout = QHBoxLayout(nav_frame)
        nav_layout.setContentsMargins(4, 4, 4, 4)
        nav_layout.setSpacing(4)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.btn_nav_downloader = QPushButton("Downloader")
        self.btn_nav_downloader.setObjectName("NavButton")
        self.btn_nav_downloader.setCheckable(True)
        self.btn_nav_downloader.setChecked(True)
        self.btn_nav_downloader.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nav_downloader.clicked.connect(lambda: self.stack.setCurrentIndex(0))

        self.btn_nav_settings = QPushButton("Settings")
        self.btn_nav_settings.setObjectName("NavButton")
        self.btn_nav_settings.setCheckable(True)
        self.btn_nav_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nav_settings.clicked.connect(lambda: self.stack.setCurrentIndex(1))

        self.nav_group.addButton(self.btn_nav_downloader)
        self.nav_group.addButton(self.btn_nav_settings)
        nav_layout.addWidget(self.btn_nav_downloader)
        nav_layout.addWidget(self.btn_nav_settings)
        layout.addWidget(nav_frame)

        return header

    def _build_downloader_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(14)

        # Input Card
        input_card = QFrame()
        input_card.setObjectName("Card")
        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(16, 14, 16, 14)
        input_layout.setSpacing(10)

        lbl_row = QHBoxLayout()
        lbl_title = QLabel("Spotify Link or URI")
        lbl_title.setObjectName("SectionTitle")
        lbl_hint = QLabel("Press Enter or click Preview first · or Download directly")
        lbl_hint.setObjectName("Muted")
        lbl_row.addWidget(lbl_title)
        lbl_row.addStretch(1)
        lbl_row.addWidget(lbl_hint)
        input_layout.addLayout(lbl_row)

        entry_row = QHBoxLayout()
        entry_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://open.spotify.com/playlist/... or spotify:track:...")
        self.url_input.returnPressed.connect(self._on_enter_pressed)

        self.btn_preview = QPushButton("Preview")
        self.btn_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_preview.clicked.connect(self.preview_from_input)

        self.btn_download = QPushButton("Download")
        self.btn_download.setObjectName("PrimaryButton")
        self.btn_download.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download.clicked.connect(self.enqueue_from_input)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_stop.setEnabled(False)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.clicked.connect(self.stop_downloads)

        self.btn_open_folder = QPushButton("Open Folder")
        self.btn_open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_folder.clicked.connect(self.open_output_folder)

        entry_row.addWidget(self.url_input, stretch=1)
        entry_row.addWidget(self.btn_preview)
        entry_row.addWidget(self.btn_download)
        entry_row.addWidget(self.btn_stop)
        entry_row.addWidget(self.btn_open_folder)
        input_layout.addLayout(entry_row)

        # Queue bar (hidden when empty)
        self.queue_bar = QFrame()
        self.queue_bar.setObjectName("SubCard")
        queue_layout = QHBoxLayout(self.queue_bar)
        queue_layout.setContentsMargins(12, 6, 12, 6)
        self.queue_label = QLabel("")
        self.queue_label.setObjectName("Muted")
        self.btn_clear_queue = QPushButton("Clear Queue")
        self.btn_clear_queue.clicked.connect(self.clear_queue)
        queue_layout.addWidget(self.queue_label, stretch=1)
        queue_layout.addWidget(self.btn_clear_queue)
        self.queue_bar.setVisible(False)
        input_layout.addWidget(self.queue_bar)

        layout.addWidget(input_card)

        # Spotify-inspired Adaptive Preview & Progress Card
        self.preview_card = CollectionPreviewCard()
        self.preview_card.download_clicked.connect(self.start_previewed_download)
        # Expose convenience aliases for compatibility and clarity
        self.collection_title_label = self.preview_card.title_label
        self.collection_meta_label = self.preview_card.subtitle_label
        self.counters_label = self.preview_card.counters_label
        self.progress_bar = self.preview_card.progress_bar
        layout.addWidget(self.preview_card)

        # Track Table
        self.track_table = QTableWidget(0, 5)
        self.track_table.setHorizontalHeaderLabels(["#", "Title", "Artist", "Duration", "Status"])
        self.track_table.verticalHeader().setVisible(False)
        self.track_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.track_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.track_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.track_table.setAlternatingRowColors(True)
        self.track_table.setShowGrid(False)
        self.track_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.track_table.verticalHeader().setDefaultSectionSize(38)
        self.track_table.setItemDelegateForColumn(4, StatusPillDelegate(self.track_table))

        header = self.track_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.track_table.setColumnWidth(0, 48)
        self.track_table.setColumnWidth(3, 96)
        self.track_table.setColumnWidth(4, 136)

        layout.addWidget(self.track_table, stretch=1)

        # Footer + Collapsible Log Drawer
        footer_row = QHBoxLayout()
        self.footer_status_label = QLabel("Idle")
        self.footer_status_label.setObjectName("Muted")
        self.btn_toggle_log = QPushButton("Show Log")
        self.btn_toggle_log.setCheckable(True)
        self.btn_toggle_log.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_log.toggled.connect(self._toggle_log_drawer)
        footer_row.addWidget(self.footer_status_label, stretch=1)
        footer_row.addWidget(self.btn_toggle_log)
        layout.addLayout(footer_row)

        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumHeight(135)
        self.log_output.setVisible(False)
        layout.addWidget(self.log_output)

        return page

    def _build_settings_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(14)

        # Card 1: Spotify Web API
        api_card = QFrame()
        api_card.setObjectName("Card")
        api_grid = QGridLayout(api_card)
        api_grid.setContentsMargins(16, 14, 16, 14)
        api_grid.setSpacing(10)

        api_header = QLabel("Spotify Web API Credentials")
        api_header.setObjectName("SectionTitle")
        api_hint = QLabel("Free Client ID & Secret from developer.spotify.com/dashboard (stored locally).")
        api_hint.setObjectName("Muted")
        api_grid.addWidget(api_header, 0, 0, 1, 3)
        api_grid.addWidget(api_hint, 1, 0, 1, 3)

        self.input_client_id = QLineEdit()
        self.input_client_id.setPlaceholderText("Spotify Client ID (optional if set in .env)")
        self.input_client_secret = QLineEdit()
        self.input_client_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_client_secret.setPlaceholderText("Spotify Client Secret (optional if set in .env)")

        self.btn_toggle_secret = QPushButton("Show")
        self.btn_toggle_secret.setCheckable(True)
        self.btn_toggle_secret.toggled.connect(self._toggle_secret_visibility)

        api_grid.addWidget(QLabel("Client ID"), 2, 0)
        api_grid.addWidget(self.input_client_id, 2, 1, 1, 2)
        api_grid.addWidget(QLabel("Client Secret"), 3, 0)
        api_grid.addWidget(self.input_client_secret, 3, 1)
        api_grid.addWidget(self.btn_toggle_secret, 3, 2)
        layout.addWidget(api_card)

        # Card 2: Audio Output & Quality
        audio_card = QFrame()
        audio_card.setObjectName("Card")
        audio_grid = QGridLayout(audio_card)
        audio_grid.setContentsMargins(16, 14, 16, 14)
        audio_grid.setSpacing(10)

        audio_header = QLabel("Audio Format & Quality")
        audio_header.setObjectName("SectionTitle")
        audio_grid.addWidget(audio_header, 0, 0, 1, 4)

        self.combo_format = QComboBox()
        for label, value in _FORMAT_LABELS:
            self.combo_format.addItem(label, value)
        self.combo_format.currentIndexChanged.connect(self._on_format_or_naming_changed)

        self.combo_bitrate = QComboBox()
        for br in SUPPORTED_BITRATES:
            self.combo_bitrate.addItem(f"{br} kbps", br)

        self.combo_sample_rate = QComboBox()
        for sr in SUPPORTED_SAMPLE_RATES:
            label = "44.1 kHz" if sr == 44100 else "48 kHz"
            self.combo_sample_rate.addItem(label, sr)

        self.format_note_label = QLabel("")
        self.format_note_label.setObjectName("Muted")

        audio_grid.addWidget(QLabel("Format"), 1, 0)
        audio_grid.addWidget(self.combo_format, 1, 1)
        audio_grid.addWidget(QLabel("Bitrate"), 1, 2)
        audio_grid.addWidget(self.combo_bitrate, 1, 3)
        audio_grid.addWidget(QLabel("Sample Rate"), 2, 0)
        audio_grid.addWidget(self.combo_sample_rate, 2, 1)
        audio_grid.addWidget(self.format_note_label, 2, 2, 1, 2)
        layout.addWidget(audio_card)

        # Card 3: Output Folder & Naming
        naming_card = QFrame()
        naming_card.setObjectName("Card")
        naming_grid = QGridLayout(naming_card)
        naming_grid.setContentsMargins(16, 14, 16, 14)
        naming_grid.setSpacing(10)

        naming_header = QLabel("Output Folder & File Naming")
        naming_header.setObjectName("SectionTitle")
        naming_grid.addWidget(naming_header, 0, 0, 1, 3)

        self.input_output_dir = QLineEdit()
        self.btn_browse_output = QPushButton("Browse...")
        self.btn_browse_output.clicked.connect(self._browse_output_dir)

        self.combo_template = QComboBox()
        for label, value in _TEMPLATE_LABELS:
            self.combo_template.addItem(label, value)
        self.combo_template.currentIndexChanged.connect(self._update_filename_preview)

        self.chk_track_number = QCheckBox("Prefix track number (e.g. 01.)")
        self.chk_track_number.toggled.connect(self._update_filename_preview)

        self.filename_preview_label = QLabel("")
        self.filename_preview_label.setObjectName("PreviewLabel")

        naming_grid.addWidget(QLabel("Output Folder"), 1, 0)
        naming_grid.addWidget(self.input_output_dir, 1, 1)
        naming_grid.addWidget(self.btn_browse_output, 1, 2)
        naming_grid.addWidget(QLabel("Filename Pattern"), 2, 0)
        naming_grid.addWidget(self.combo_template, 2, 1)
        naming_grid.addWidget(self.chk_track_number, 2, 2)
        naming_grid.addWidget(QLabel("Preview"), 3, 0)
        naming_grid.addWidget(self.filename_preview_label, 3, 1, 1, 2)
        layout.addWidget(naming_card)

        # Card 4: Performance & Matching
        adv_card = QFrame()
        adv_card.setObjectName("Card")
        adv_grid = QGridLayout(adv_card)
        adv_grid.setContentsMargins(16, 14, 16, 14)
        adv_grid.setSpacing(10)

        adv_header = QLabel("Performance, Matching & Display")
        adv_header.setObjectName("SectionTitle")
        adv_grid.addWidget(adv_header, 0, 0, 1, 4)

        self.spin_workers = QSpinBox()
        self.spin_workers.setRange(1, 8)

        self.combo_scale = QComboBox()
        for pct in _SCALE_OPTIONS:
            self.combo_scale.addItem(f"{pct}%", pct)

        self.chk_closest_match = QCheckBox("Use closest duration match if strict title/artist match fails")

        self.input_cookies = QLineEdit()
        self.input_cookies.setPlaceholderText("Optional YouTube cookies.txt path (for bot-check bypass)")
        self.btn_browse_cookies = QPushButton("Browse...")
        self.btn_browse_cookies.clicked.connect(self._browse_cookies_file)
        self.btn_clear_cookies = QPushButton("Clear")
        self.btn_clear_cookies.clicked.connect(lambda: self.input_cookies.clear())

        adv_grid.addWidget(QLabel("Parallel Downloads"), 1, 0)
        adv_grid.addWidget(self.spin_workers, 1, 1)
        adv_grid.addWidget(QLabel("Window Scale"), 1, 2)
        adv_grid.addWidget(self.combo_scale, 1, 3)
        adv_grid.addWidget(self.chk_closest_match, 2, 0, 1, 4)
        adv_grid.addWidget(QLabel("YouTube Cookies"), 3, 0)
        adv_grid.addWidget(self.input_cookies, 3, 1, 1, 2)

        cookie_btns = QHBoxLayout()
        cookie_btns.setSpacing(6)
        cookie_btns.addWidget(self.btn_browse_cookies)
        cookie_btns.addWidget(self.btn_clear_cookies)
        adv_grid.addLayout(cookie_btns, 3, 3)
        layout.addWidget(adv_card)

        # Settings Footer Actions
        actions_row = QHBoxLayout()
        self.btn_open_logs = QPushButton("Open Logs Folder")
        self.btn_open_logs.clicked.connect(self.open_logs_folder)

        self.btn_reset_settings = QPushButton("Reset Defaults")
        self.btn_reset_settings.clicked.connect(self._reset_settings_to_default)

        self.settings_saved_label = QLabel("")
        self.settings_saved_label.setObjectName("Muted")

        self.btn_save_settings = QPushButton("Save Settings")
        self.btn_save_settings.setObjectName("PrimaryButton")
        self.btn_save_settings.clicked.connect(self.save_settings_from_form)

        actions_row.addWidget(self.btn_open_logs)
        actions_row.addWidget(self.btn_reset_settings)
        actions_row.addStretch(1)
        actions_row.addWidget(self.settings_saved_label)
        actions_row.addWidget(self.btn_save_settings)
        layout.addLayout(actions_row)
        layout.addStretch(1)

        scroll.setWidget(container)
        return scroll

    def _toggle_secret_visibility(self, checked: bool) -> None:
        self.input_client_secret.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )
        self.btn_toggle_secret.setText("Hide" if checked else "Show")

    def _toggle_log_drawer(self, checked: bool) -> None:
        self.log_output.setVisible(checked)
        self.btn_toggle_log.setText("Hide Log" if checked else "Show Log")

    def _refresh_readiness_pills(self) -> None:
        ffmpeg_ok = find_ffmpeg() is not None
        cid, secret = load_spotify_credentials(config=self.config)
        api_ok = bool(cid and secret)

        self.api_dot.setObjectName("StatusDotOk" if api_ok else "StatusDotWarn")
        self.api_label.setText("Spotify API" if api_ok else "Spotify API (Setup)")
        tooltip = (
            f"Spotify API: {'Ready' if api_ok else 'Client ID/Secret belum diisi'}\n"
            f"FFmpeg: {'Ready' if ffmpeg_ok else 'Tidak ditemukan'}"
        )
        self.api_dot.setToolTip(tooltip)
        self.api_label.setToolTip(tooltip)

        self.api_dot.style().unpolish(self.api_dot)
        self.api_dot.style().polish(self.api_dot)

    def _load_settings_into_form(self) -> None:
        self.input_client_id.setText(self.config.spotify_client_id)
        self.input_client_secret.setText(self.config.spotify_client_secret)
        self.input_output_dir.setText(self.config.output_dir)
        self.spin_workers.setValue(self.config.max_workers)
        self.chk_track_number.setChecked(self.config.include_track_number)
        self.chk_closest_match.setChecked(self.config.use_closest_match)
        self.input_cookies.setText(self.config.youtube_cookies_path)

        self._select_combo_data(self.combo_format, self.config.audio_format)
        self._select_combo_data(self.combo_bitrate, self.config.bitrate_kbps)
        self._select_combo_data(self.combo_sample_rate, self.config.sample_rate)
        self._select_combo_data(self.combo_template, self.config.filename_template)
        self._select_combo_data(self.combo_scale, self.config.ui_scale_percent)

        self._on_format_or_naming_changed()

    @staticmethod
    def _select_combo_data(combo: QComboBox, value: object) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _on_format_or_naming_changed(self) -> None:
        fmt = self.combo_format.currentData()
        is_lossless = fmt in ("flac", "wav")
        is_opus = fmt == "opus"

        self.combo_bitrate.setEnabled(not is_lossless)
        self.combo_sample_rate.setEnabled(not is_opus)
        if is_opus:
            self._select_combo_data(self.combo_sample_rate, 48000)

        if is_lossless:
            self.format_note_label.setText("Lossless container (bitrate setting does not apply)")
        elif is_opus:
            self.format_note_label.setText("Opus always outputs at 48 kHz")
        else:
            self.format_note_label.setText("")

        self._update_filename_preview()

    def _update_filename_preview(self) -> None:
        temp_cfg = AppConfig(
            audio_format=self.combo_format.currentData() or "mp3",
            filename_template=self.combo_template.currentData() or "song_artist",
            include_track_number=self.chk_track_number.isChecked(),
        )
        sample = TrackMetadata(
            spotify_id="preview",
            title="Midnight City",
            artists=["M83"],
            album="Hurry Up, We're Dreaming",
            album_artists=["M83"],
            release_year="2011",
            track_number=1,
            total_tracks=10,
            disc_number=1,
            duration_ms=243000,
        )
        self.filename_preview_label.setText(build_track_filename(sample, temp_cfg))

    def _browse_output_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Output Folder", self.input_output_dir.text())
        if chosen:
            self.input_output_dir.setText(chosen)

    def _browse_cookies_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Select YouTube Cookies File",
            "",
            "Text Files (*.txt);;All Files (*)",
        )
        if chosen:
            self.input_cookies.setText(chosen)

    def _reset_settings_to_default(self) -> None:
        self.config = AppConfig(
            spotify_client_id=self.config.spotify_client_id,
            spotify_client_secret=self.config.spotify_client_secret,
        )
        save_config(self.config, self.config_path)
        self._load_settings_into_form()
        self._apply_window_size_and_style()
        self._refresh_readiness_pills()
        self.settings_saved_label.setText("Defaults restored")

    def save_settings_from_form(self) -> None:
        """Validate, apply, and persist settings from the Settings UI."""
        self.config = AppConfig(
            output_dir=self.input_output_dir.text().strip(),
            audio_format=self.combo_format.currentData() or "mp3",
            bitrate_kbps=int(self.combo_bitrate.currentData() or 320),
            sample_rate=int(self.combo_sample_rate.currentData() or 44100),
            filename_template=self.combo_template.currentData() or "song_artist",
            include_track_number=self.chk_track_number.isChecked(),
            max_workers=self.spin_workers.value(),
            use_closest_match=self.chk_closest_match.isChecked(),
            ui_scale_percent=int(self.combo_scale.currentData() or 100),
            youtube_cookies_path=self.input_cookies.text().strip(),
            spotify_client_id=self.input_client_id.text().strip(),
            spotify_client_secret=self.input_client_secret.text().strip(),
        )
        save_config(self.config, self.config_path)
        self._apply_window_size_and_style()
        self._refresh_readiness_pills()
        self.settings_saved_label.setText("Settings saved")
        self._append_log("Pengaturan disimpan.")

    def _on_enter_pressed(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.enqueue_from_input()
        else:
            self.preview_from_input()

    def preview_from_input(self) -> None:
        """Fetch and display Spotify metadata & cover preview without downloading audio."""
        raw = self.url_input.text().strip()
        if not raw:
            return
        first_url = raw.split()[0].strip()
        if self.preview_worker is not None and self.preview_worker.isRunning():
            return

        self.btn_preview.setEnabled(False)
        self.track_table.setRowCount(0)
        self._track_states.clear()
        self.preview_card.set_loading_state("Fetching Spotify preview...", first_url)
        self.footer_status_label.setText("Loading preview...")

        self.preview_worker = PreviewWorker(
            first_url,
            self.config,
            client_factory=self._client_factory,
            cover_fetcher=self._cover_fetcher,
        )
        self.preview_worker.preview_loaded.connect(
            lambda col, cov: self._on_preview_loaded(first_url, col, cov)
        )
        self.preview_worker.failed_error.connect(self._on_preview_failed)
        self.preview_worker.start()

    def _on_preview_loaded(
        self,
        source_url: str,
        collection: CollectionMetadata,
        cover_bytes: bytes | None,
    ) -> None:
        self.btn_preview.setEnabled(True)
        self.previewed_url = source_url
        self.previewed_collection = collection
        self.previewed_cover = cover_bytes
        self.current_collection = collection

        self.preview_card.set_collection(collection, cover_bytes, self.config, is_preview=True)
        self._populate_track_table(collection, initial_status="ready")
        self.counters_label.setText(f"0 / {len(collection.tracks)}")
        self.progress_bar.setValue(0)
        self.footer_status_label.setText(
            f"Preview ready: '{collection.name}' ({len(collection.tracks)} tracks). Click Download to start."
        )
        self._append_log(f"Preview '{collection.name}': {len(collection.tracks)} lagu siap diunduh.")

    def _on_preview_failed(self, message: str) -> None:
        self.btn_preview.setEnabled(True)
        self.previewed_collection = None
        self.previewed_url = ""
        self.preview_card.set_error_state(message)
        self.footer_status_label.setText(f"Preview error: {message}")
        QMessageBox.warning(self, "MyMusic Preview", message)

    def start_previewed_download(self) -> None:
        """Start downloading the currently previewed collection immediately."""
        if self.previewed_collection is None:
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._launch_download_worker(
            self.previewed_url or self.url_input.text().strip(),
            preloaded_collection=self.previewed_collection,
            preloaded_cover=self.previewed_cover,
        )
        self.url_input.clear()

    def enqueue_from_input(self) -> None:
        """Parse one or more pasted URLs and start or append to queue."""
        raw = self.url_input.text().strip()
        if not raw:
            if self.previewed_collection is not None and (
                self.worker is None or not self.worker.isRunning()
            ):
                self.start_previewed_download()
            return

        urls = [token.strip() for token in raw.split() if token.strip()]
        if (
            len(urls) == 1
            and self.previewed_collection is not None
            and urls[0] == self.previewed_url
            and (self.worker is None or not self.worker.isRunning())
        ):
            self.url_input.clear()
            self.start_previewed_download()
            return

        for u in urls:
            self.url_queue.append(u)
        self.url_input.clear()
        self._update_queue_bar()

        if self.worker is None or not self.worker.isRunning():
            self._start_next_in_queue()

    def clear_queue(self) -> None:
        """Remove all pending URLs from the queue."""
        self.url_queue.clear()
        self._update_queue_bar()

    def _update_queue_bar(self) -> None:
        if not self.url_queue:
            self.queue_bar.setVisible(False)
            return
        preview = self.url_queue[0]
        if len(preview) > 58:
            preview = preview[:55] + "..."
        self.queue_label.setText(f"Queued ({len(self.url_queue)}): Next -> {preview}")
        self.queue_bar.setVisible(True)

    def _start_next_in_queue(self) -> None:
        if not self.url_queue:
            self._set_busy_state(False)
            return
        next_url = self.url_queue.popleft()
        self._update_queue_bar()
        self._launch_download_worker(next_url)

    def _launch_download_worker(
        self,
        target_url: str,
        *,
        preloaded_collection: CollectionMetadata | None = None,
        preloaded_cover: bytes | None = None,
    ) -> None:
        self._set_busy_state(True)
        if preloaded_collection is None:
            self.track_table.setRowCount(0)
            self._track_states.clear()
            self.preview_card.set_loading_state("Fetching Spotify metadata...", target_url)
            self.footer_status_label.setText("Connecting to Spotify...")
        else:
            self.preview_card.set_collection(
                preloaded_collection, preloaded_cover, self.config, is_preview=False
            )
            self.footer_status_label.setText(f"Starting download for '{preloaded_collection.name}'...")

        self.worker = DownloadWorker(
            target_url,
            self.config,
            preloaded_collection=preloaded_collection,
            preloaded_cover=preloaded_cover,
            client_factory=self._client_factory,
            manager_factory=self._manager_factory,
            cover_fetcher=self._cover_fetcher,
        )
        self.worker.collection_loaded.connect(self._on_collection_loaded)
        self.worker.track_updated.connect(self._on_track_updated)
        self.worker.log_message.connect(self._append_log)
        self.worker.finished_summary.connect(self._on_download_finished)
        self.worker.failed_error.connect(self._on_download_failed)
        self.worker.start()

    def _set_busy_state(self, busy: bool) -> None:
        self.btn_stop.setEnabled(busy)
        self.btn_preview.setEnabled(not busy)
        self.btn_download.setText("Add to Queue" if busy else "Download")

    def stop_downloads(self) -> None:
        """Cancel the current download and clear any remaining queued URLs."""
        self.url_queue.clear()
        self._update_queue_bar()
        if self.worker is not None and self.worker.isRunning():
            self.btn_stop.setEnabled(False)
            self.footer_status_label.setText("Stopping...")
            self.worker.request_stop()

    def _populate_track_table(self, collection: CollectionMetadata, *, initial_status: str) -> None:
        total = len(collection.tracks)
        self.track_table.setRowCount(total)
        self._track_states = {i: "queued" for i in range(total)}
        for idx, track in enumerate(collection.tracks):
            num_item = QTableWidgetItem(str(track.track_number))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            num_item.setForeground(QColor("#9CA3AF"))
            title_item = QTableWidgetItem(track.title)
            artist_item = QTableWidgetItem(track.artists_text)
            artist_item.setForeground(QColor("#A1A1AA"))
            dur_item = QTableWidgetItem(_format_duration(track.duration_ms))
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dur_item.setForeground(QColor("#9CA3AF"))
            status_item = self._make_status_item(initial_status)

            self.track_table.setItem(idx, 0, num_item)
            self.track_table.setItem(idx, 1, title_item)
            self.track_table.setItem(idx, 2, artist_item)
            self.track_table.setItem(idx, 3, dur_item)
            self.track_table.setItem(idx, 4, status_item)

    def _on_collection_loaded(self, collection: CollectionMetadata, cover_bytes: bytes | None) -> None:
        self.current_collection = collection
        total = len(collection.tracks)
        self.preview_card.set_collection(collection, cover_bytes, self.config, is_preview=False)
        self._populate_track_table(collection, initial_status="queued")
        self._refresh_progress_counters()
        self.footer_status_label.setText(f"Downloading {total} track(s)...")

    def _on_track_updated(self, result: TrackResult) -> None:
        if result.index >= self.track_table.rowCount():
            return
        self._track_states[result.index] = result.status
        item = self._make_status_item(result.status, result.error)
        self.track_table.setItem(result.index, 4, item)
        self._refresh_progress_counters()

    @staticmethod
    def _make_status_item(status: str, error: str = "") -> QTableWidgetItem:
        label, color_hex = _STATUS_META.get(status, ("Queued", "#A1A1AA"))
        item = QTableWidgetItem(label)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setForeground(QColor(color_hex))
        if error:
            item.setToolTip(error)
        return item

    def _refresh_progress_counters(self) -> None:
        total = len(self._track_states)
        if total == 0:
            self.progress_bar.setValue(0)
            self.counters_label.setText("0 / 0")
            return
        done = sum(1 for s in self._track_states.values() if s == "done")
        skipped = sum(1 for s in self._track_states.values() if s == "skipped")
        failed = sum(1 for s in self._track_states.values() if s == "failed")
        cancelled = sum(1 for s in self._track_states.values() if s == "cancelled")
        finished = done + skipped + failed + cancelled

        self.progress_bar.setValue(round((finished / total) * 100))
        self.counters_label.setText(
            f"{finished}/{total} · Done {done} · Skip {skipped} · Fail {failed}"
        )

    def _on_download_finished(self, summary: DownloadSummary) -> None:
        self.last_output_dir = summary.output_dir
        self.preview_card.state_badge.setText("Completed")
        self.footer_status_label.setText(
            f"Finished '{summary.collection_name}': {summary.completed} done, "
            f"{summary.skipped} skipped, {summary.failed} failed"
        )
        if self.url_queue:
            self._start_next_in_queue()
        else:
            self._set_busy_state(False)

    def _on_download_failed(self, message: str) -> None:
        self.preview_card.set_error_state(message)
        self.footer_status_label.setText(f"Error: {message}")
        if not self.url_queue:
            self._set_busy_state(False)
            QMessageBox.warning(self, "MyMusic", message)
        else:
            self._start_next_in_queue()

    def _append_log(self, message: str) -> None:
        self._logger.info(message)
        self.log_output.appendPlainText(message)

    def open_output_folder(self) -> None:
        """Open the active output folder in the system file manager."""
        target = self.last_output_dir if self.last_output_dir.exists() else Path(self.config.output_dir)
        target.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def open_logs_folder(self) -> None:
        """Open the folder containing mymusic.log and settings.json."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.config_path.parent)))

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.preview_worker is not None and self.preview_worker.isRunning():
            self.preview_worker.wait(1000)
        if self.worker is not None and self.worker.isRunning():
            self.worker.request_stop()
            self.worker.wait(2000)
        super().closeEvent(event)


def run_app() -> int:
    """Launch the MyMusic PyQt6 desktop application."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("MyMusic")
    icon_file = find_asset("app.ico") or find_asset("app.png")
    if icon_file is not None:
        app.setWindowIcon(QIcon(str(icon_file)))
    window = MainWindow()
    window.show()
    return app.exec()
