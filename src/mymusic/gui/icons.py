"""Resolution-independent QPainter vector icons rendered natively at the live display DPI."""

from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap

DrawFn = Callable[[QPainter, QRectF], None]


class _VectorIconEngine(QIconEngine):
    """Draw crisp vector icons directly onto Qt's live QPainter at exact display DPR."""

    def __init__(
        self,
        draw_fn: DrawFn,
        normal_color: str,
        hover_color: str | None = None,
        disabled_color: str = "#52525B",
        stroke_ratio: float = 0.115,
    ) -> None:
        super().__init__()
        self._draw_fn = draw_fn
        self._normal_color = normal_color
        self._hover_color = hover_color or normal_color
        self._disabled_color = disabled_color
        self._stroke_ratio = stroke_ratio

    def paint(
        self,
        painter: QPainter,
        rect: QRect,
        mode: QIcon.Mode,
        state: QIcon.State,
    ) -> None:
        if rect.isEmpty():
            return
        color_hex = self._normal_color
        if mode == QIcon.Mode.Disabled:
            color_hex = self._disabled_color
        elif mode == QIcon.Mode.Active:
            color_hex = self._hover_color

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        side = float(min(rect.width(), rect.height()))
        stroke = max(1.35, side * self._stroke_ratio)
        pen = QPen(
            QColor(color_hex),
            stroke,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        dx = rect.x() + (rect.width() - side) * 0.5
        dy = rect.y() + (rect.height() - side) * 0.5
        self._draw_fn(painter, QRectF(dx, dy, side, side))
        painter.restore()

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        pm = QPixmap(size)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        self.paint(painter, QRect(0, 0, size.width(), size.height()), mode, state)
        painter.end()
        return pm

    def clone(self) -> QIconEngine:
        return _VectorIconEngine(
            self._draw_fn,
            self._normal_color,
            self._hover_color,
            self._disabled_color,
            self._stroke_ratio,
        )


def draw_download_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    x0, y0 = r.x(), r.y()
    cx = x0 + s * 0.5
    p.drawLine(QPointF(cx, y0 + s * 0.16), QPointF(cx, y0 + s * 0.62))
    head = QPainterPath()
    head.moveTo(cx - s * 0.21, y0 + s * 0.44)
    head.lineTo(cx, y0 + s * 0.65)
    head.lineTo(cx + s * 0.21, y0 + s * 0.44)
    p.drawPath(head)
    tray = QPainterPath()
    tray.moveTo(x0 + s * 0.18, y0 + s * 0.68)
    tray.lineTo(x0 + s * 0.18, y0 + s * 0.82)
    tray.lineTo(x0 + s * 0.82, y0 + s * 0.82)
    tray.lineTo(x0 + s * 0.82, y0 + s * 0.68)
    p.drawPath(tray)


def draw_retry_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    arc_rect = QRectF(r.x() + s * 0.20, r.y() + s * 0.20, s * 0.60, s * 0.60)
    p.drawArc(arc_rect, 40 * 16, 280 * 16)
    head = QPainterPath()
    head.moveTo(r.x() + s * 0.64, r.y() + s * 0.16)
    head.lineTo(r.x() + s * 0.81, r.y() + s * 0.27)
    head.lineTo(r.x() + s * 0.68, r.y() + s * 0.41)
    p.drawPath(head)


def draw_search_preview_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    p.drawEllipse(QPointF(r.x() + s * 0.43, r.y() + s * 0.43), s * 0.24, s * 0.24)
    p.drawLine(QPointF(r.x() + s * 0.61, r.y() + s * 0.61), QPointF(r.x() + s * 0.82, r.y() + s * 0.82))


def draw_stop_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    p.setBrush(p.pen().color())
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(
        QRectF(r.x() + s * 0.22, r.y() + s * 0.22, s * 0.56, s * 0.56),
        max(1.8, s * 0.12),
        max(1.8, s * 0.12),
    )


def draw_folder_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    x0, y0 = r.x(), r.y()
    path = QPainterPath()
    path.moveTo(x0 + s * 0.14, y0 + s * 0.28)
    path.lineTo(x0 + s * 0.14, y0 + s * 0.78)
    path.lineTo(x0 + s * 0.86, y0 + s * 0.78)
    path.lineTo(x0 + s * 0.86, y0 + s * 0.35)
    path.lineTo(x0 + s * 0.50, y0 + s * 0.35)
    path.lineTo(x0 + s * 0.41, y0 + s * 0.24)
    path.lineTo(x0 + s * 0.14, y0 + s * 0.24)
    path.closeSubpath()
    p.drawPath(path)


def draw_close_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    p.drawLine(QPointF(r.x() + s * 0.25, r.y() + s * 0.25), QPointF(r.x() + s * 0.75, r.y() + s * 0.75))
    p.drawLine(QPointF(r.x() + s * 0.75, r.y() + s * 0.25), QPointF(r.x() + s * 0.25, r.y() + s * 0.75))


def draw_logs_glyph(p: QPainter, r: QRectF) -> None:
    s = r.width()
    p.drawLine(QPointF(r.x() + s * 0.20, r.y() + s * 0.30), QPointF(r.x() + s * 0.80, r.y() + s * 0.30))
    p.drawLine(QPointF(r.x() + s * 0.20, r.y() + s * 0.50), QPointF(r.x() + s * 0.80, r.y() + s * 0.50))
    p.drawLine(QPointF(r.x() + s * 0.20, r.y() + s * 0.70), QPointF(r.x() + s * 0.58, r.y() + s * 0.70))


def download_icon(color: str = "#06130A", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_download_glyph, color, hover_color))


def retry_icon(color: str = "#F87171", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_retry_glyph, color, hover_color))


def preview_icon(color: str = "#E4E4E7", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_search_preview_glyph, color, hover_color))


def stop_icon(color: str = "#F87171", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_stop_glyph, color, hover_color))


def folder_icon(color: str = "#D4D4D8", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_folder_glyph, color, hover_color))


def close_icon(color: str = "#A1A1AA", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_close_glyph, color, hover_color))


def logs_icon(color: str = "#D4D4D8", hover_color: str | None = None) -> QIcon:
    return QIcon(_VectorIconEngine(draw_logs_glyph, color, hover_color))
