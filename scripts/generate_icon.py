"""Generate a distinct, original geometric icon (Vinyl-Note emblem) for the app."""

from __future__ import annotations

import os
import struct
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "assets"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)

SVG_SOURCE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#171B24"/>
      <stop offset="100%" stop-color="#090B0F"/>
    </linearGradient>
    <radialGradient id="glow" cx="38%" cy="62%" r="55%">
      <stop offset="0%" stop-color="#14B8A6" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#14B8A6" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="mint" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#34D399"/>
      <stop offset="100%" stop-color="#06B6D4"/>
    </linearGradient>
    <linearGradient id="whiteStem" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#E2E8F0"/>
    </linearGradient>
  </defs>
  <rect x="24" y="24" width="464" height="464" rx="112" fill="url(#bg)" stroke="#2A303D" stroke-width="4"/>
  <rect x="24" y="24" width="464" height="464" rx="112" fill="url(#glow)"/>
  <!-- Outer subtle turntable arc -->
  <path d="M 118 258 A 108 108 0 0 0 232 426" fill="none" stroke="url(#mint)" stroke-width="16" stroke-linecap="round" opacity="0.32"/>
  <!-- Crisp geometric stem & angled ribbon flag -->
  <path d="M 254 322 L 254 134 C 254 114 274 114 286 118 L 380 152 C 396 158 396 176 390 194 L 382 210 C 376 222 362 222 350 216 L 296 196 L 296 322 Z" fill="url(#whiteStem)"/>
  <!-- Vinyl notehead disc -->
  <circle cx="214" cy="322" r="82" fill="url(#mint)"/>
  <circle cx="214" cy="322" r="54" fill="none" stroke="#090B0F" stroke-opacity="0.28" stroke-width="6"/>
  <circle cx="214" cy="322" r="25" fill="#0D1016"/>
</svg>
"""


def render_icon_image(size: int) -> QImage:
    """Render the Vinyl-Note emblem cleanly at the requested square pixel size."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / 512.0, size / 512.0)

    # Squircle background
    bg_rect = QRectF(24, 24, 464, 464)
    bg_path = QPainterPath()
    bg_path.addRoundedRect(bg_rect, 112, 112)

    bg_grad = QLinearGradient(24, 24, 488, 488)
    bg_grad.setColorAt(0.0, QColor("#171B24"))
    bg_grad.setColorAt(1.0, QColor("#090B0F"))
    painter.fillPath(bg_path, bg_grad)

    glow = QRadialGradient(QPointF(204, 310), 270)
    glow.setColorAt(0.0, QColor(20, 184, 166, 60))
    glow.setColorAt(1.0, QColor(20, 184, 166, 0))
    painter.fillPath(bg_path, glow)

    painter.setPen(QPen(QColor("#2A303D"), 4))
    painter.drawPath(bg_path)

    # Mint-to-cyan gradient for vinyl disc & orbital arc
    mint_grad = QLinearGradient(132, 240, 296, 404)
    mint_grad.setColorAt(0.0, QColor("#34D399"))
    mint_grad.setColorAt(1.0, QColor("#06B6D4"))

    # Subtle orbital acoustic arc around the disc (upper-left to bottom-left)
    arc_pen = QPen(QColor(45, 212, 191, 78), 16, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(arc_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(QRectF(100, 214, 216, 216), 118 * 16, 170 * 16)

    # Crisp geometric stem + angled ribbon flag (tangent flush at x=296)
    stem_grad = QLinearGradient(254, 118, 254, 322)
    stem_grad.setColorAt(0.0, QColor("#FFFFFF"))
    stem_grad.setColorAt(1.0, QColor("#DCE4EE"))

    stem_path = QPainterPath()
    stem_path.moveTo(254, 322)
    stem_path.lineTo(254, 134)
    stem_path.quadTo(254, 114, 274, 118)
    stem_path.lineTo(380, 152)
    stem_path.quadTo(396, 158, 392, 176)
    stem_path.lineTo(384, 206)
    stem_path.quadTo(379, 222, 362, 216)
    stem_path.lineTo(296, 194)
    stem_path.lineTo(296, 322)
    stem_path.closeSubpath()

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(stem_grad)
    painter.drawPath(stem_path)

    # Vinyl disc notehead on foreground left (right edge = 214 + 82 = 296)
    painter.setBrush(mint_grad)
    painter.drawEllipse(QPointF(214, 322), 82, 82)

    # Inner dark vinyl groove ring + spindle hole
    painter.setPen(QPen(QColor(9, 11, 15, 70), 6))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QPointF(214, 322), 54, 54)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0D1016"))
    painter.drawEllipse(QPointF(214, 322), 25, 25)

    painter.end()
    return img


def image_to_png_bytes(img: QImage) -> bytes:
    """Encode a QImage as PNG bytes in memory."""
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def build_ico_bytes(images: list[tuple[int, bytes]]) -> bytes:
    """Pack multiple PNG images into a standard Windows .ico container."""
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + (16 * count)
    entries = bytearray()
    payload = bytearray()

    for size, png_data in images:
        dim = 0 if size >= 256 else size
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_data), offset))
        payload.extend(png_data)
        offset += len(png_data)

    return header + bytes(entries) + bytes(payload)


def main() -> None:
    _app = QGuiApplication.instance() or QGuiApplication([])
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    (ASSETS_DIR / "app.svg").write_text(SVG_SOURCE, encoding="utf-8")

    png_256 = image_to_png_bytes(render_icon_image(256))
    (ASSETS_DIR / "app.png").write_bytes(png_256)

    ico_frames = [(size, image_to_png_bytes(render_icon_image(size))) for size in ICO_SIZES]
    (ASSETS_DIR / "app.ico").write_bytes(build_ico_bytes(ico_frames))
    print(f"Generated icons in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
