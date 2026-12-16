"""Custom polished PyQt6 widgets for Spotify-inspired preview cards and status pills."""

from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    pyqtSignal,
)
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
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon

from mymusic.config import AppConfig
from mymusic.gui.icons import close_icon, download_icon, draw_download_glyph, draw_retry_glyph
from mymusic.models import CollectionMetadata


class HoverIconButton(QPushButton):
    """PushButton that swaps its crisp vector icon seamlessly on hover."""

    def __init__(
        self,
        text: str,
        normal_icon: QIcon,
        hover_icon: QIcon | None = None,
        *,
        icon_size: int = 14,
    ) -> None:
        super().__init__(text)
        self._normal_icon = normal_icon
        self._hover_icon = hover_icon or normal_icon
        self.setIcon(normal_icon)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        if self.isEnabled():
            self.setIcon(self._hover_icon)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self.setIcon(self._normal_icon)
        super().leaveEvent(event)


class RowActionButton(QPushButton):
    """Compact custom-painted HD rounded button for table rows (zero QSS/DPR clipping)."""

    def __init__(self, text: str, *, is_retry: bool = False) -> None:
        super().__init__(text)
        self._is_retry = is_retry
        self._hovered = False
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        f = QFont(self.font())
        f.setPointSizeF(8.75)
        f.setWeight(QFont.Weight.DemiBold)
        self.setFont(f)
        text_w = self.fontMetrics().horizontalAdvance(text)
        # Compact proportions aligned with header action buttons (fits comfortably inside item padding).
        btn_w = max(92, min(126, round(12 + 5 + text_w + 22)))
        self.setFixedSize(btn_w, 25)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        pressed = self.isDown()
        if self._is_retry:
            if pressed:
                bg = QColor("#DC2626")
                border = QColor("#DC2626")
                fg = QColor("#FFFFFF")
            elif self._hovered:
                bg = QColor("#EF4444")
                border = QColor("#F87171")
                fg = QColor("#FFFFFF")
            else:
                bg = QColor(239, 68, 68, 28)
                border = QColor(248, 113, 113, 92)
                fg = QColor("#F87171")
        else:
            if pressed:
                bg = QColor("#17A348")
                border = QColor("#17A348")
                fg = QColor("#06130A")
            elif self._hovered:
                bg = QColor("#1DB954")
                border = QColor("#1ED760")
                fg = QColor("#06130A")
            else:
                bg = QColor(29, 185, 84, 28)
                border = QColor(74, 222, 128, 86)
                fg = QColor("#4ADE80")

        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 7.0, 7.0)

        font = QFont(self.font())
        font.setPointSizeF(8.75)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)

        fm = painter.fontMetrics()
        label = self.text()
        text_w = fm.horizontalAdvance(label)
        icon_s = 12.0
        gap = 5.0
        content_w = icon_s + gap + text_w
        start_x = (self.width() - content_w) * 0.5
        cy = self.height() * 0.5

        glyph_pen = QPen(
            fg,
            1.5,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(glyph_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        glyph_rect = QRectF(start_x, cy - icon_s * 0.5, icon_s, icon_s)
        if self._is_retry:
            draw_retry_glyph(painter, glyph_rect)
        else:
            draw_download_glyph(painter, glyph_rect)

        painter.setPen(fg)
        text_rect = QRectF(start_x + icon_s + gap, 0.0, text_w + 2.0, float(self.height()))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        painter.end()


class ModernCheckBox(QCheckBox):
    """Custom-painted rounded dark checkbox with antialiased vector checkmark."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hovered = False

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)

        if self.isChecked():
            fill = QColor("#1ED760" if self._hovered else "#1DB954")
            painter.setBrush(fill)
            painter.setPen(QPen(fill, 1.5))
            painter.drawRoundedRect(rect, 5, 5)

            check_pen = QPen(
                QColor("#06130A"),
                2.2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(check_pen)
            cx, cy = self.width() / 2.0, self.height() / 2.0
            check = QPainterPath()
            check.moveTo(cx - 4.0, cy + 0.2)
            check.lineTo(cx - 1.1, cy + 3.2)
            check.lineTo(cx + 4.4, cy - 2.9)
            painter.drawPath(check)
        else:
            painter.setBrush(QColor("#1E2432" if self._hovered else "#151923"))
            border_col = QColor(30, 215, 96, 175) if self._hovered else QColor(255, 255, 255, 76)
            painter.setPen(QPen(border_col, 1.5))
            painter.drawRoundedRect(rect, 5, 5)
        painter.end()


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
        self.btn_card_action.setIcon(download_icon("#090A0C"))
        self.btn_card_action.setIconSize(QSize(14, 14))
        self.btn_card_action.setFixedHeight(34)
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
        table = self.parent()
        if isinstance(table, QTableWidget) and table.cellWidget(index.row(), index.column()) is not None:
            # Row action button owns this cell; keep only the subtle bottom divider line.
            painter.save()
            painter.setPen(QPen(QColor(255, 255, 255, 10), 1))
            painter.drawLine(option.rect.bottomLeft(), option.rect.bottomRight())
            painter.restore()
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, QColor(255, 255, 255, 14))

        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        fg = index.data(Qt.ItemDataRole.ForegroundRole)
        color = fg.color() if hasattr(fg, "color") else QColor("#A1A1AA")

        pill_w = min(option.rect.width() - 22, 94)
        pill_h = 24
        pill_rect = QRectF(
            option.rect.center().x() - pill_w / 2,
            option.rect.center().y() - pill_h / 2,
            pill_w,
            pill_h,
        )

        bg = QColor(color)
        bg.setAlpha(30)
        border = QColor(color)
        border.setAlpha(84)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(pill_rect, 7, 7)

        font = QFont(option.font)
        font.setPointSizeF(max(8.5, font.pointSizeF() - 0.5))
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


class SelectionActionBar(QFrame):
    """Smoothly animated selection toolbar shown when multi-select mode is active."""

    select_all_clicked = pyqtSignal()
    clear_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    download_selected_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("SelectionBar")
        self.setMaximumHeight(0)
        self.setVisible(False)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        self.count_label = QLabel("0 tracks selected")
        self.count_label.setObjectName("SelectionBadge")
        self.count_label.setFixedHeight(28)
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_all = QPushButton("Select All")
        self.btn_all.setObjectName("BarButton")
        self.btn_all.setFixedHeight(28)
        self.btn_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_all.clicked.connect(self.select_all_clicked.emit)

        self.btn_none = QPushButton("Clear")
        self.btn_none.setObjectName("BarButton")
        self.btn_none.setFixedHeight(28)
        self.btn_none.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_none.clicked.connect(self.clear_clicked.emit)

        divider = QFrame()
        divider.setFixedSize(1, 18)
        divider.setStyleSheet("background-color: rgba(255, 255, 255, 0.10); border: none;")

        self.btn_cancel = HoverIconButton(
            "Cancel",
            close_icon("#A1A1AA"),
            close_icon("#FFFFFF"),
            icon_size=11,
        )
        self.btn_cancel.setObjectName("BarButton")
        self.btn_cancel.setFixedHeight(28)
        self.btn_cancel.clicked.connect(self.cancel_clicked.emit)

        self.btn_download_selected = QPushButton("Download")
        self.btn_download_selected.setObjectName("PrimaryPillButton")
        self.btn_download_selected.setIcon(download_icon("#06130A"))
        self.btn_download_selected.setIconSize(QSize(13, 13))
        self.btn_download_selected.setFixedHeight(28)
        self.btn_download_selected.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download_selected.clicked.connect(self.download_selected_clicked.emit)

        layout.addWidget(self.count_label)
        layout.addStretch(1)
        layout.addWidget(self.btn_all)
        layout.addWidget(self.btn_none)
        layout.addWidget(divider)
        layout.addWidget(self.btn_cancel)
        layout.addWidget(self.btn_download_selected)

        self._anim = QPropertyAnimation(self, b"maximumHeight", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)
        self._target_visible = False

    def set_expanded(self, expanded: bool) -> None:
        if expanded == self._target_visible and (
            (expanded and self.isVisible()) or (not expanded and not self.isVisible())
        ):
            return
        self._target_visible = expanded
        self._anim.stop()
        if expanded:
            self.setVisible(True)
            target_h = max(46, self.sizeHint().height())
            self._anim.setStartValue(self.maximumHeight())
            self._anim.setEndValue(target_h)
        else:
            current_h = self.height() if self.isVisible() else self.maximumHeight()
            self.setMaximumHeight(current_h)
            self._anim.setStartValue(current_h)
            self._anim.setEndValue(0)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._target_visible:
            self.setMaximumHeight(16777215)
        else:
            self.setVisible(False)

    def update_count(self, count: int) -> None:
        self.count_label.setText(f"{count} track{'s' if count != 1 else ''} selected")
        self.btn_download_selected.setEnabled(count > 0)
        self.btn_download_selected.setText(
            f"Download ({count})" if count > 0 else "Download"
        )


class TrackTable(QTableWidget):
    """Track list supporting press-and-hold multi-select with smooth column reveal."""

    selection_mode_changed = pyqtSignal(bool)
    selection_count_changed = pyqtSignal(int)

    COL_SELECT = 0
    COL_NUM = 1
    COL_TITLE = 2
    COL_ARTIST = 3
    COL_DURATION = 4
    COL_STATUS = 5

    def __init__(self) -> None:
        super().__init__(0, 6)
        self.setHorizontalHeaderLabels(["", "#", "Title", "Artist", "Duration", "Status"])
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.verticalHeader().setDefaultSectionSize(42)
        self.setItemDelegateForColumn(self.COL_STATUS, StatusPillDelegate(self))

        header = self.horizontalHeader()
        header.setMinimumSectionSize(0)
        header.setSectionResizeMode(self.COL_SELECT, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_NUM, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_TITLE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_ARTIST, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_DURATION, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(self.COL_STATUS, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(self.COL_SELECT, 0)
        self.setColumnHidden(self.COL_SELECT, True)
        self.setColumnWidth(self.COL_NUM, 44)
        self.setColumnWidth(self.COL_DURATION, 96)
        self.setColumnWidth(self.COL_STATUS, 154)

        self._selection_mode = False
        self._checkboxes: dict[int, QCheckBox] = {}
        self._checkbox_containers: dict[int, QWidget] = {}
        self._press_pos: QPoint | None = None
        self._press_row: int = -1
        self._hold_triggered = False

        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.setInterval(380)
        self._hold_timer.timeout.connect(self._on_hold_timeout)

        self._col_anim = QVariantAnimation(self)
        self._col_anim.setDuration(220)
        self._col_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._col_anim.valueChanged.connect(lambda val: self.setColumnWidth(self.COL_SELECT, int(val)))
        self._col_anim.finished.connect(self._on_col_anim_finished)

    @property
    def is_selection_mode(self) -> bool:
        return self._selection_mode

    def reset_selection_state(self) -> None:
        self._col_anim.stop()
        self._checkboxes.clear()
        self._checkbox_containers.clear()
        was_active = self._selection_mode
        self._selection_mode = False
        self.setColumnWidth(self.COL_SELECT, 0)
        self.setColumnHidden(self.COL_SELECT, True)
        if was_active:
            self.selection_mode_changed.emit(False)
        self.selection_count_changed.emit(0)

    def install_row_checkbox(self, row: int) -> None:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cb = ModernCheckBox()
        cb.toggled.connect(lambda _checked: self.selection_count_changed.emit(len(self.selected_indices())))
        lay.addWidget(cb)
        self._checkbox_containers[row] = container
        self._checkboxes[row] = cb
        self.setCellWidget(row, self.COL_SELECT, container)
        # Apply visibility AFTER setCellWidget, because Qt marks cell widgets visible on insertion.
        cb.setVisible(self._selection_mode)
        container.setVisible(self._selection_mode)

    def enter_selection_mode(self, initial_row: int | None = None) -> None:
        if not self._selection_mode:
            self._selection_mode = True
            self.setColumnHidden(self.COL_SELECT, False)
            self.setColumnWidth(self.COL_SELECT, 0)
            for container in self._checkbox_containers.values():
                container.setVisible(True)
            for cb in self._checkboxes.values():
                cb.setVisible(True)
            self._animate_select_column(40)
            self.selection_mode_changed.emit(True)
        if initial_row is not None and initial_row in self._checkboxes:
            self._checkboxes[initial_row].setChecked(True)
        self.selection_count_changed.emit(len(self.selected_indices()))

    def _on_col_anim_finished(self) -> None:
        if not self._selection_mode:
            self.setColumnHidden(self.COL_SELECT, True)
            for container in self._checkbox_containers.values():
                container.setVisible(False)
            for cb in self._checkboxes.values():
                cb.setVisible(False)

    def exit_selection_mode(self) -> None:
        for cb in self._checkboxes.values():
            cb.blockSignals(True)
            cb.setChecked(False)
            cb.blockSignals(False)
        if self._selection_mode:
            self._selection_mode = False
            self._animate_select_column(0)
            self.selection_mode_changed.emit(False)
        self.selection_count_changed.emit(0)

    def select_all_rows(self) -> None:
        if not self._selection_mode:
            self.enter_selection_mode()
        for cb in self._checkboxes.values():
            cb.blockSignals(True)
            cb.setChecked(True)
            cb.blockSignals(False)
        self.selection_count_changed.emit(len(self.selected_indices()))

    def clear_selected_rows(self) -> None:
        for cb in self._checkboxes.values():
            cb.blockSignals(True)
            cb.setChecked(False)
            cb.blockSignals(False)
        self.selection_count_changed.emit(0)

    def toggle_row(self, row: int) -> None:
        cb = self._checkboxes.get(row)
        if cb is not None:
            cb.setChecked(not cb.isChecked())

    def selected_indices(self) -> list[int]:
        return [row for row in sorted(self._checkboxes) if self._checkboxes[row].isChecked()]

    def _animate_select_column(self, target_width: int) -> None:
        self._col_anim.stop()
        self._col_anim.setStartValue(self.columnWidth(self.COL_SELECT))
        self._col_anim.setEndValue(target_width)
        self._col_anim.start()

    def _on_hold_timeout(self) -> None:
        if self._press_row >= 0 and self.rowCount() > 0:
            self._hold_triggered = True
            self.enter_selection_mode(self._press_row)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self.rowCount() > 0:
            idx = self.indexAt(event.pos())
            if idx.isValid() and idx.column() != self.COL_STATUS:
                self._press_pos = event.pos()
                self._press_row = idx.row()
                self._hold_triggered = False
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    self._hold_triggered = True
                    if not self._selection_mode:
                        self.enter_selection_mode(idx.row())
                    else:
                        self.toggle_row(idx.row())
                    return
                self._hold_timer.start()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._press_pos is not None:
            if (event.pos() - self._press_pos).manhattanLength() > 8:
                self._hold_timer.stop()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._hold_timer.stop()
        if (
            event.button() == Qt.MouseButton.LeftButton
            and not self._hold_triggered
            and self._selection_mode
            and self._press_row >= 0
        ):
            idx = self.indexAt(event.pos())
            if idx.isValid() and idx.row() == self._press_row and idx.column() != self.COL_STATUS:
                self.toggle_row(self._press_row)
        self._press_pos = None
        self._press_row = -1
        self._hold_triggered = False
        super().mouseReleaseEvent(event)

