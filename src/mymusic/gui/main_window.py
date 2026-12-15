"""Modern PyQt6 main window for MyMusic."""

from __future__ import annotations

import ctypes
import logging
import sys
from collections import deque
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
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
from mymusic.gui.icons import (
    download_icon,
    folder_icon,
    logs_icon,
    preview_icon,
    retry_icon,
    stop_icon,
)
from mymusic.gui.styles import build_stylesheet
from mymusic.gui.widgets import CollectionPreviewCard, HoverIconButton, SelectionActionBar, TrackTable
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
        self.track_job_queue: deque[list[int]] = deque()
        self.worker: DownloadWorker | None = None
        self.preview_worker: PreviewWorker | None = None
        self.previewed_url: str = ""
        self.previewed_collection: CollectionMetadata | None = None
        self.previewed_cover: bytes | None = None
        self.current_collection: CollectionMetadata | None = None
        self.last_output_dir: Path = Path(self.config.output_dir)
        self._track_states: dict[int, str] = {}
        self._track_errors: dict[int, str] = {}
        self._active_batch_indices: set[int] | None = None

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
        self.url_input.setFixedHeight(38)
        self.url_input.setPlaceholderText("https://open.spotify.com/playlist/... or spotify:track:...")
        self.url_input.returnPressed.connect(self._on_enter_pressed)

        self.btn_preview = HoverIconButton(
            "Preview",
            preview_icon("#E4E4E7", 14),
            preview_icon("#FFFFFF", 14),
            icon_size=14,
        )
        self.btn_preview.setObjectName("SecondaryButton")
        self.btn_preview.setFixedHeight(38)
        self.btn_preview.clicked.connect(self.preview_from_input)

        self.btn_download = QPushButton("Download")
        self.btn_download.setObjectName("PrimaryButton")
        self.btn_download.setIcon(download_icon("#06130A", 15))
        self.btn_download.setIconSize(QSize(15, 15))
        self.btn_download.setFixedHeight(38)
        self.btn_download.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download.clicked.connect(self.enqueue_from_input)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_stop.setIcon(stop_icon("#F87171", 12))
        self.btn_stop.setIconSize(QSize(12, 12))
        self.btn_stop.setFixedHeight(38)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.clicked.connect(self.stop_downloads)

        self.btn_open_folder = HoverIconButton(
            "Open Folder",
            folder_icon("#D4D4D8", 14),
            folder_icon("#FFFFFF", 14),
            icon_size=14,
        )
        self.btn_open_folder.setObjectName("SecondaryButton")
        self.btn_open_folder.setFixedHeight(38)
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

        # Selection Action Bar (revealed smoothly on hold)
        self.selection_bar = SelectionActionBar()
        self.selection_bar.select_all_clicked.connect(self._on_select_all)
        self.selection_bar.clear_clicked.connect(self._on_clear_selection)
        self.selection_bar.cancel_clicked.connect(self._on_cancel_selection)
        self.selection_bar.download_selected_clicked.connect(self.download_selected_tracks)
        layout.addWidget(self.selection_bar)

        # Track Table with per-row download button & hold-to-select checkboxes
        self.track_table = TrackTable()
        self.track_table.selection_mode_changed.connect(self._on_selection_mode_changed)
        self.track_table.selection_count_changed.connect(self._on_selection_count_changed)
        layout.addWidget(self.track_table, stretch=1)

        # Subtle interaction hint + Footer + Collapsible Log Drawer
        footer_row = QHBoxLayout()
        self.footer_status_label = QLabel("Idle · Hold a track to multi-select, or click Download per song")
        self.footer_status_label.setObjectName("Muted")
        self.btn_toggle_log = HoverIconButton(
            "Show Log",
            logs_icon("#D4D4D8", 13),
            logs_icon("#FFFFFF", 13),
            icon_size=13,
        )
        self.btn_toggle_log.setObjectName("SecondaryButton")
        self.btn_toggle_log.setFixedHeight(30)
        self.btn_toggle_log.setCheckable(True)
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
        self._active_batch_indices = None

        self.preview_card.set_collection(collection, cover_bytes, self.config, is_preview=True)
        self.preview_card.btn_card_action.setText("Download All")
        self._populate_track_table(collection, initial_status="ready")
        self.counters_label.setText(f"0 / {len(collection.tracks)}")
        self.progress_bar.setValue(0)
        self.footer_status_label.setText(
            f"Preview ready: '{collection.name}' ({len(collection.tracks)} tracks). Click Download per song or hold to select."
        )
        self._append_log(f"Preview '{collection.name}': {len(collection.tracks)} lagu siap diunduh.")

    def _on_preview_failed(self, message: str) -> None:
        self.btn_preview.setEnabled(True)
        self.previewed_collection = None
        self.previewed_url = ""
        self.preview_card.set_error_state(message)
        self.footer_status_label.setText(f"Preview error: {message}")
        QMessageBox.warning(self, "MyMusic Preview", message)

    def _on_selection_mode_changed(self, active: bool) -> None:
        self.selection_bar.set_expanded(active)
        self._refresh_all_row_actions()
        if not active:
            self._update_card_action_label()

    def _on_selection_count_changed(self, count: int) -> None:
        self.selection_bar.update_count(count)
        self._update_card_action_label()

    def _update_card_action_label(self) -> None:
        if self.track_table.is_selection_mode:
            count = len(self.track_table.selected_indices())
            self.preview_card.btn_card_action.setText(
                f"Download ({count})" if count > 0 else "Download All"
            )
        else:
            self.preview_card.btn_card_action.setText("Download All")

    def _on_select_all(self) -> None:
        self.track_table.select_all_rows()

    def _on_clear_selection(self) -> None:
        self.track_table.clear_selected_rows()

    def _on_cancel_selection(self) -> None:
        self.track_table.exit_selection_mode()

    def download_single_track(self, row_index: int) -> None:
        """Download or queue a single track from the preview table."""
        collection = self.current_collection or self.previewed_collection
        if collection is None or not (0 <= row_index < len(collection.tracks)):
            return

        self._track_states[row_index] = "queued"
        self._track_errors.pop(row_index, None)
        self._apply_row_status(row_index, "queued")

        if self.worker is not None and self.worker.isRunning():
            self.track_job_queue.append([row_index])
            self.footer_status_label.setText(
                f"Queued '{collection.tracks[row_index].title}'..."
            )
            return

        self._launch_download_worker(
            self.previewed_url,
            preloaded_collection=collection,
            preloaded_cover=self.previewed_cover,
            selected_indices=[row_index],
        )

    def download_selected_tracks(self) -> None:
        """Download all checked tracks from selection mode."""
        collection = self.current_collection or self.previewed_collection
        if collection is None:
            return
        indices = self.track_table.selected_indices()
        if not indices:
            return

        self.track_table.exit_selection_mode()
        for idx in indices:
            self._track_states[idx] = "queued"
            self._track_errors.pop(idx, None)
            self._apply_row_status(idx, "queued")

        if self.worker is not None and self.worker.isRunning():
            self.track_job_queue.append(indices)
            self.footer_status_label.setText(f"Queued {len(indices)} selected track(s)...")
            return

        self._launch_download_worker(
            self.previewed_url,
            preloaded_collection=collection,
            preloaded_cover=self.previewed_cover,
            selected_indices=indices,
        )

    def start_previewed_download(self) -> None:
        """Start downloading either selected tracks (if active) or the entire previewed collection."""
        if self.track_table.is_selection_mode:
            selected = self.track_table.selected_indices()
            if selected:
                self.download_selected_tracks()
                return
            self.track_table.exit_selection_mode()

        if self.previewed_collection is None:
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._launch_download_worker(
            self.previewed_url or self.url_input.text().strip(),
            preloaded_collection=self.previewed_collection,
            preloaded_cover=self.previewed_cover,
            selected_indices=None,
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
        self.track_job_queue.clear()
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
        if self.track_job_queue:
            collection = self.current_collection or self.previewed_collection
            next_indices = self.track_job_queue.popleft()
            if collection is not None:
                self._launch_download_worker(
                    self.previewed_url,
                    preloaded_collection=collection,
                    preloaded_cover=self.previewed_cover,
                    selected_indices=next_indices,
                )
                return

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
        selected_indices: list[int] | None = None,
    ) -> None:
        self._set_busy_state(True)
        self._active_batch_indices = set(selected_indices) if selected_indices is not None else None
        if preloaded_collection is None:
            self.track_table.reset_selection_state()
            self.track_table.setRowCount(0)
            self._track_states.clear()
            self._track_errors.clear()
            self.preview_card.set_loading_state("Fetching Spotify metadata...", target_url)
            self.footer_status_label.setText("Connecting to Spotify...")
        else:
            self.preview_card.set_collection(
                preloaded_collection, preloaded_cover, self.config, is_preview=False
            )
            if selected_indices is not None and len(selected_indices) == 1:
                t_name = preloaded_collection.tracks[selected_indices[0]].title
                self.footer_status_label.setText(f"Downloading '{t_name}'...")
            elif selected_indices is not None:
                self.footer_status_label.setText(
                    f"Downloading {len(selected_indices)} selected track(s)..."
                )
            else:
                self.footer_status_label.setText(
                    f"Starting download for '{preloaded_collection.name}'..."
                )

        self.worker = DownloadWorker(
            target_url,
            self.config,
            preloaded_collection=preloaded_collection,
            preloaded_cover=preloaded_cover,
            selected_indices=selected_indices,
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
        self.track_job_queue.clear()
        self._update_queue_bar()
        if self.worker is not None and self.worker.isRunning():
            self.btn_stop.setEnabled(False)
            self.footer_status_label.setText("Stopping...")
            self.worker.request_stop()

    def _populate_track_table(self, collection: CollectionMetadata, *, initial_status: str) -> None:
        total = len(collection.tracks)
        self.track_table.reset_selection_state()
        self.track_table.setRowCount(total)
        self._track_states = {i: initial_status for i in range(total)}
        self._track_errors.clear()
        for idx, track in enumerate(collection.tracks):
            self.track_table.install_row_checkbox(idx)

            num_item = QTableWidgetItem(str(track.track_number))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            num_item.setForeground(QColor("#9CA3AF"))
            title_item = QTableWidgetItem(track.title)
            artist_item = QTableWidgetItem(track.artists_text)
            artist_item.setForeground(QColor("#A1A1AA"))
            dur_item = QTableWidgetItem(_format_duration(track.duration_ms))
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dur_item.setForeground(QColor("#9CA3AF"))

            self.track_table.setItem(idx, TrackTable.COL_NUM, num_item)
            self.track_table.setItem(idx, TrackTable.COL_TITLE, title_item)
            self.track_table.setItem(idx, TrackTable.COL_ARTIST, artist_item)
            self.track_table.setItem(idx, TrackTable.COL_DURATION, dur_item)
            self._apply_row_status(idx, initial_status)

    def _apply_row_status(self, row: int, status: str, error: str = "") -> None:
        if row >= self.track_table.rowCount():
            return
        old_widget = self.track_table.cellWidget(row, TrackTable.COL_STATUS)
        if old_widget is not None:
            old_widget.hide()
            self.track_table.removeCellWidget(row, TrackTable.COL_STATUS)
            old_widget.setParent(None)
            old_widget.deleteLater()

        if not self.track_table.is_selection_mode and status in ("ready", "failed", "cancelled"):
            is_retry = status in ("failed", "cancelled")
            btn = HoverIconButton(
                "Retry" if is_retry else "Download",
                retry_icon("#F87171", 13) if is_retry else download_icon("#4ADE80", 13),
                retry_icon("#FFFFFF", 13) if is_retry else download_icon("#06130A", 13),
                icon_size=13,
            )
            btn.setObjectName("RowRetryBtn" if is_retry else "RowActionBtn")
            btn.setFixedSize(118, 28)
            if error:
                btn.setToolTip(error)
            btn.clicked.connect(lambda _checked=False, r=row: self.download_single_track(r))

            holder = QWidget()
            holder.setStyleSheet("background: transparent;")
            lay = QHBoxLayout(holder)
            lay.setContentsMargins(8, 4, 8, 4)
            lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(btn)
            self.track_table.setItem(row, TrackTable.COL_STATUS, self._make_status_item(status, error))
            self.track_table.setCellWidget(row, TrackTable.COL_STATUS, holder)
        else:
            self.track_table.setItem(row, TrackTable.COL_STATUS, self._make_status_item(status, error))

    def _refresh_all_row_actions(self) -> None:
        for row, status in self._track_states.items():
            self._apply_row_status(row, status, self._track_errors.get(row, ""))

    def _on_collection_loaded(self, collection: CollectionMetadata, cover_bytes: bytes | None) -> None:
        already_populated = (
            self.current_collection is not None
            and self.current_collection.spotify_id == collection.spotify_id
            and self.track_table.rowCount() == len(collection.tracks)
        )
        self.current_collection = collection
        self.preview_card.set_collection(collection, cover_bytes, self.config, is_preview=False)

        if not already_populated:
            self._populate_track_table(collection, initial_status="queued")
        elif self._active_batch_indices is not None:
            for idx in self._active_batch_indices:
                self._track_states[idx] = "queued"
                self._track_errors.pop(idx, None)
                self._apply_row_status(idx, "queued")
        else:
            for idx in range(len(collection.tracks)):
                self._track_states[idx] = "queued"
                self._track_errors.pop(idx, None)
                self._apply_row_status(idx, "queued")

        self._refresh_progress_counters()
        active_count = (
            len(self._active_batch_indices)
            if self._active_batch_indices is not None
            else len(collection.tracks)
        )
        self.footer_status_label.setText(f"Downloading {active_count} track(s)...")

    def _on_track_updated(self, result: TrackResult) -> None:
        if result.index >= self.track_table.rowCount():
            return
        self._track_states[result.index] = result.status
        if result.error:
            self._track_errors[result.index] = result.error
        else:
            self._track_errors.pop(result.index, None)
        self._apply_row_status(result.index, result.status, result.error)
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

        if self._active_batch_indices:
            batch_total = len(self._active_batch_indices)
            batch_finished = sum(
                1
                for i in self._active_batch_indices
                if self._track_states.get(i) in ("done", "skipped", "failed", "cancelled")
            )
            self.progress_bar.setValue(round((batch_finished / batch_total) * 100))
            self.counters_label.setText(
                f"{done + skipped}/{total} done · Batch {batch_finished}/{batch_total}"
            )
        else:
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
        if self.track_job_queue or self.url_queue:
            self._start_next_in_queue()
        else:
            self._active_batch_indices = None
            self._set_busy_state(False)
            if self.previewed_collection is not None:
                self.preview_card.btn_card_action.setVisible(True)
                self._update_card_action_label()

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
