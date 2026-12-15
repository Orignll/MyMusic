"""Crisp QPainter vector icons so buttons render sharply at any DPI without font fallbacks."""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _render_vector_pixmap(
    draw_fn: Callable[[QPainter, float], None],
    color_hex: str,
    size: int = 16,
) -> QPixmap:
    # Render at 2x scale for crisp HiDPI edges.
    px = size * 2
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color_hex), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    draw_fn(painter, float(px))
    painter.end()
    pm.setDevicePixelRatio(2.0)
    return pm


def _build_icon(
    draw_fn: Callable[[QPainter, float], None],
    normal_color: str,
    disabled_color: str = "#52525B",
    size: int = 15,
) -> QIcon:
    icon = QIcon()
    normal_pm = _render_vector_pixmap(draw_fn, normal_color, size)
    disabled_pm = _render_vector_pixmap(draw_fn, disabled_color, size)
    icon.addPixmap(normal_pm, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(normal_pm, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(disabled_pm, QIcon.Mode.Disabled, QIcon.State.Off)
    return icon


def _draw_download(p: QPainter, s: float) -> None:
    cx = s * 0.5
    p.drawLine(QPointF(cx, s * 0.18), QPointF(cx, s * 0.63))
    head = QPainterPath()
    head.moveTo(cx - s * 0.19, s * 0.45)
    head.lineTo(cx, s * 0.65)
    head.lineTo(cx + s * 0.19, s * 0.45)
    p.drawPath(head)
    tray = QPainterPath()
    tray.moveTo(s * 0.20, s * 0.68)
    tray.lineTo(s * 0.20, s * 0.81)
    tray.lineTo(s * 0.80, s * 0.81)
    tray.lineTo(s * 0.80, s * 0.68)
    p.drawPath(tray)


def _draw_retry(p: QPainter, s: float) -> None:
    rect = QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56)
    p.drawArc(rect, 45 * 16, 275 * 16)
    head = QPainterPath()
    head.moveTo(s * 0.62, s * 0.19)
    head.lineTo(s * 0.78, s * 0.28)
    head.lineTo(s * 0.67, s * 0.42)
    p.drawPath(head)


def _draw_search_preview(p: QPainter, s: float) -> None:
    p.drawEllipse(QPointF(s * 0.43, s * 0.43), s * 0.23, s * 0.23)
    p.drawLine(QPointF(s * 0.60, s * 0.60), QPointF(s * 0.80, s * 0.80))


def _draw_stop(p: QPainter, s: float) -> None:
    col = p.pen().color()
    p.setBrush(col)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), 4.0, 4.0)


def _draw_folder(p: QPainter, s: float) -> None:
    path = QPainterPath()
    path.moveTo(s * 0.16, s * 0.30)
    path.lineTo(s * 0.16, s * 0.77)
    path.lineTo(s * 0.84, s * 0.77)
    path.lineTo(s * 0.84, s * 0.36)
    path.lineTo(s * 0.49, s * 0.36)
    path.lineTo(s * 0.41, s * 0.25)
    path.lineTo(s * 0.16, s * 0.25)
    path.closeSubpath()
    p.drawPath(path)


def _draw_close(p: QPainter, s: float) -> None:
    p.drawLine(QPointF(s * 0.26, s * 0.26), QPointF(s * 0.74, s * 0.74))
    p.drawLine(QPointF(s * 0.74, s * 0.26), QPointF(s * 0.26, s * 0.74))


def _draw_logs(p: QPainter, s: float) -> None:
    p.drawLine(QPointF(s * 0.22, s * 0.30), QPointF(s * 0.78, s * 0.30))
    p.drawLine(QPointF(s * 0.22, s * 0.50), QPointF(s * 0.78, s * 0.50))
    p.drawLine(QPointF(s * 0.22, s * 0.70), QPointF(s * 0.58, s * 0.70))


def download_icon(color: str = "#06130A", size: int = 15) -> QIcon:
    return _build_icon(_draw_download, color, size=size)


def retry_icon(color: str = "#F87171", size: int = 14) -> QIcon:
    return _build_icon(_draw_retry, color, size=size)


def preview_icon(color: str = "#E4E4E7", size: int = 14) -> QIcon:
    return _build_icon(_draw_search_preview, color, size=size)


def stop_icon(color: str = "#F87171", size: int = 13) -> QIcon:
    return _build_icon(_draw_stop, color, size=size)


def folder_icon(color: str = "#D4D4D8", size: int = 14) -> QIcon:
    return _build_icon(_draw_folder, color, size=size)


def close_icon(color: str = "#A1A1AA", size: int = 13) -> QIcon:
    return _build_icon(_draw_close, color, size=size)


def logs_icon(color: str = "#D4D4D8", size: int = 14) -> QIcon:
    return _build_icon(_draw_logs, color, size=size)
