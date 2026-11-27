"""Custom polished PyQt6 widgets for Spotify-inspired preview cards and status pills."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
)

from mymusic.config import AppConfig
from mymusic.models import CollectionMetadata


def extract_dominant_color(image_bytes: bytes | None) -> QColor:
    """Compute a tasteful dominant accent color from cover artwork bytes."""
    fallback = QColor("#1DB954")
    if not image_bytes:
        return fallback
    img = QImage.fromData(image_bytes)
    if img.isNull():
        return fallback

    tiny = img.scaled(24, 24, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    r_acc = g_acc = b_acc = weight_acc = 0.0
    for y in range(tiny.height()):
        for x in range(tiny.width()):
            col = tiny.pixelColor(x, y)
            sat = col.saturationF()
            val = col.valueF()
            if val < 0.12:
                continue
            weight = 0.25 + (sat * 1.8)
            r_acc += col.red() * weight
            g_acc += col.green() * weight
            b_acc += col.blue() * weight
            weight_acc += weight

    if weight_acc <= 0:
        return fallback

    avg = QColor(
        min(255, round(r_acc / weight_acc)),
        min(255, round(g_acc / weight_acc)),
        min(255, round(b_acc / weight_acc)),
    )
    h, s, v, _ = avg.getHsvF()
    # Keep hue intact while ensuring balanced richness on dark background.
    return QColor.fromHsvF(max(0.0, h), max(0.28, min(0.78, s)), max(0.45, min(0.78, v)))


def render_rounded_cover(image_bytes: bytes | None, size: int = 108, radius: int = 12) -> QPixmap:
    """Create a smooth antialiased rounded-square cover pixmap or placeholder."""
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    painter.setClipPath(clip)

    loaded = QImage.fromData(image_bytes) if image_bytes else QImage()
    if not loaded.isNull():
        scaled = loaded.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        sx = max(0, (scaled.width() - size) // 2)
        sy = max(0, (scaled.height() - size) // 2)
        painter.drawImage(0, 0, scaled, sx, sy, size, size)
    else:
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor("#222632"))
        grad.setColorAt(1.0, QColor("#151821"))
        painter.fillRect(0, 0, size, size, grad)
        painter.setPen(QPen(QColor("#1DB954"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy = size / 2, size / 2
        for dx, h in ((-16, 18), (-6, 30), (4, 22), (14, 14)):
            painter.drawLine(QPointF(cx + dx, cy - h / 2), QPointF(cx + dx, cy + h / 2))

    painter.setClipping(False)
    painter.setPen(QPen(QColor(255, 255, 255, 28), 1))
    painter.drawRoundedRect(QRectF(0.5, 0.5, size - 1, size - 1), radius, radius)
    painter.end()
    return out


def format_total_duration(total_ms: int) -> str:
    """Format total playlist/album duration neatly."""
    total_sec = max(0, total_ms // 1000)
    hours, rem = divmod(total_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours} hr {minutes} min"
    if minutes > 0:
        return f"{minutes} min {seconds:02d} sec"
    return f"{seconds} sec"


class CollectionPreviewCard(QFrame):
    """Spotify-style adaptive preview card showing cover art, metadata, and progress."""

    download_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("PreviewCard")
        self._accent = QColor("#1DB954")
        self._build_ui()
        self.set_idle_state()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(18)

        self.cover_label = QLabel()
        self.cover_label.setFixedSize(108, 108)
        self.cover_label.setStyleSheet("background: transparent;")
        root.addWidget(self.cover_label)

        center = QVBoxLayout()
        center.setSpacing(5)
        center.setContentsMargins(0, 2, 0, 2)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.kind_badge = QLabel("SPOTIFY")
        self.kind_badge.setObjectName("KindPill")
        self.state_badge = QLabel("Paste link to preview")
        self.state_badge.setObjectName("Muted")
        badge_row.addWidget(self.kind_badge)
        badge_row.addWidget(self.state_badge)
        badge_row.addStretch(1)
        center.addLayout(badge_row)

        self.title_label = QLabel("Ready to download")
        self.title_label.setObjectName("PreviewTitle")
        self.title_label.setWordWrap(False)
        center.addWidget(self.title_label)

        self.subtitle_label = QLabel("Paste any Spotify playlist, album, or track URL above and click Preview.")
        self.subtitle_label.setObjectName("PreviewSubtitle")
        center.addWidget(self.subtitle_label)

        self.meta_label = QLabel("")
        self.meta_label.setObjectName("Muted")
        center.addWidget(self.meta_label)

        center.addSpacing(4)

        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)

        self.counters_label = QLabel("0 / 0")
        self.counters_label.setObjectName("Muted")
        prog_row.addWidget(self.progress_bar, stretch=1)
        prog_row.addWidget(self.counters_label)
        center.addLayout(prog_row)

        root.addLayout(center, stretch=1)

        right_col = QVBoxLayout()
        right_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_col.setSpacing(6)

        self.btn_card_action = QPushButton("Download")
        self.btn_card_action.setObjectName("CardActionPill")
        self.btn_card_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_card_action.clicked.connect(self.download_clicked.emit)
        self.btn_card_action.setVisible(False)

        right_col.addWidget(self.btn_card_action)
        root.addLayout(right_col)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)

        # Base gradient smoothly tinted by cover art's dominant color
        base = QLinearGradient(0, 0, self.width(), self.height())
        tinted = QColor(self._accent)
        tinted.setAlpha(58)
        base.setColorAt(0.0, QColor("#181B22"))
        base.setColorAt(1.0, QColor("#12141A"))
        painter.fillPath(path, base)

        glow = QRadialGradient(QPointF(88, self.height() * 0.45), max(240.0, self.width() * 0.55))
        glow.setColorAt(0.0, tinted)
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillPath(path, glow)

        painter.setPen(QPen(QColor(255, 255, 255, 22), 1))
        painter.drawPath(path)
        painter.end()

    def set_idle_state(self) -> None:
        self._accent = QColor("#1DB954")
        self.cover_label.setPixmap(render_rounded_cover(None, 108, 12))
        self.kind_badge.setText("SPOTIFY")
        self.state_badge.setText("Ready")
        self.title_label.setText("No link loaded yet")
        self.subtitle_label.setText("Paste a Spotify playlist, album, or track URL and click Preview.")
        self.meta_label.setText("")
        self.counters_label.setText("0 / 0")
        self.progress_bar.setValue(0)
        self.btn_card_action.setVisible(False)
        self.update()

    def set_loading_state(self, message: str, url: str) -> None:
        self.kind_badge.setText("LOADING")
        self.state_badge.setText("Connecting...")
        self.title_label.setText(message)
        self.subtitle_label.setText(url)
        self.meta_label.setText("Fetching tracklist and cover artwork from Spotify Web API...")
        self.counters_label.setText("...")
        self.progress_bar.setValue(0)
        self.btn_card_action.setVisible(False)
        self.update()

    def set_collection(
        self,
        collection: CollectionMetadata,
        cover_bytes: bytes | None,
        config: AppConfig,
        *,
        is_preview: bool,
    ) -> None:
        self._accent = extract_dominant_color(cover_bytes)
        self.cover_label.setPixmap(render_rounded_cover(cover_bytes, 108, 12))

        kind_map = {"playlist": "PLAYLIST", "album": "ALBUM", "track": "TRACK"}
        self.kind_badge.setText(kind_map.get(collection.kind, "SPOTIFY"))
        self.state_badge.setText("Preview · Ready to download" if is_preview else "Active download")
        self.title_label.setText(collection.name)

        total = len(collection.tracks)
        total_ms = sum(t.duration_ms for t in collection.tracks)
        kind_word = "Playlist" if collection.kind == "playlist" else (
            "Album" if collection.kind == "album" else "Track"
        )
        self.subtitle_label.setText(
            f"{kind_word} by {collection.owner_or_artist} · {total} tracks · {format_total_duration(total_ms)}"
        )

        fmt_info = config.audio_format.upper()
        if config.audio_format not in ("flac", "wav"):
            fmt_info += f" · {config.bitrate_kbps} kbps"
        self.meta_label.setText(f"Output: {fmt_info}  ·  Folder: {config.output_dir}")

        self.btn_card_action.setVisible(is_preview and total > 0)
        self.update()

    def set_error_state(self, message: str) -> None:
        self._accent = QColor("#EF4444")
        self.kind_badge.setText("ERROR")
        self.state_badge.setText("Could not load")
        self.title_label.setText("Unable to load Spotify item")
        self.subtitle_label.setText(message)
        self.meta_label.setText("")
        self.btn_card_action.setVisible(False)
        self.update()


class StatusPillDelegate(QStyledItemDelegate):
    """Paint clean translucent rounded status pills inside the track table."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:  # type: ignore[override]
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, QColor(255, 255, 255, 14))

        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        fg = index.data(Qt.ItemDataRole.ForegroundRole)
        color = fg.color() if hasattr(fg, "color") else QColor("#A1A1AA")

        pill_w = min(option.rect.width() - 16, 102)
        pill_h = 24
        pill_rect = QRectF(
            option.rect.center().x() - pill_w / 2,
            option.rect.center().y() - pill_h / 2,
            pill_w,
            pill_h,
        )

        bg = QColor(color)
        bg.setAlpha(32)
        border = QColor(color)
        border.setAlpha(84)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(pill_rect, 12, 12)

        font = QFont(option.font)
        font.setPointSizeF(max(8.5, font.pointSizeF() - 0.5))
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()
