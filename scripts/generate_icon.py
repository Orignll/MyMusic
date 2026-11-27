"""Generate crisp geometric SVG, PNG, and multi-size ICO icons for MyMusic."""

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
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1A1E26"/>
      <stop offset="100%" stop-color="#0B0D11"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="32%" r="55%">
      <stop offset="0%" stop-color="#1DB954" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#1DB954" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="emerald" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#22E568"/>
      <stop offset="100%" stop-color="#179C46"/>
    </linearGradient>
  </defs>
  <rect x="24" y="24" width="464" height="464" rx="108" fill="url(#bg)" stroke="#2C313D" stroke-width="4"/>
  <rect x="24" y="24" width="464" height="464" rx="108" fill="url(#glow)"/>
  <!-- Symmetric audio equalizer bars -->
  <rect x="88" y="204" width="32" height="104" rx="16" fill="url(#emerald)" opacity="0.72"/>
  <rect x="140" y="152" width="32" height="168" rx="16" fill="url(#emerald)"/>
  <rect x="340" y="152" width="32" height="168" rx="16" fill="url(#emerald)"/>
  <rect x="392" y="204" width="32" height="104" rx="16" fill="url(#emerald)" opacity="0.72"/>
  <!-- Center download arrow -->
  <path d="M256 122 L256 284" stroke="#F8FAFC" stroke-width="34" stroke-linecap="round"/>
  <path d="M210 240 L256 292 L302 240" fill="none" stroke="#F8FAFC" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"/>
  <!-- Bottom dock bar -->
  <rect x="152" y="348" width="208" height="28" rx="14" fill="#F8FAFC"/>
</svg>
"""


def render_icon_image(size: int) -> QImage:
    """Render the MyMusic icon cleanly at the requested square pixel size."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / 512.0, size / 512.0)

    # Squircle background
    bg_rect = QRectF(24, 24, 464, 464)
    bg_path = QPainterPath()
    bg_path.addRoundedRect(bg_rect, 108, 108)

    bg_grad = QLinearGradient(0, 24, 0, 488)
    bg_grad.setColorAt(0.0, QColor("#1A1E26"))
    bg_grad.setColorAt(1.0, QColor("#0B0D11"))
    painter.fillPath(bg_path, bg_grad)

    glow = QRadialGradient(QPointF(256, 168), 260)
    glow.setColorAt(0.0, QColor(29, 185, 84, 56))
    glow.setColorAt(1.0, QColor(29, 185, 84, 0))
    painter.fillPath(bg_path, glow)

    painter.setPen(QPen(QColor("#2C313D"), 4))
    painter.drawPath(bg_path)

    # Emerald audio bars
    bar_grad = QLinearGradient(0, 148, 0, 328)
    bar_grad.setColorAt(0.0, QColor("#22E568"))
    bar_grad.setColorAt(1.0, QColor("#179C46"))
    painter.setPen(Qt.PenStyle.NoPen)

    outer_grad = QLinearGradient(0, 200, 0, 312)
    outer_grad.setColorAt(0.0, QColor(34, 229, 104, 185))
    outer_grad.setColorAt(1.0, QColor(23, 156, 70, 185))

    for rect, brush in (
        (QRectF(88, 204, 32, 104), outer_grad),
        (QRectF(140, 152, 32, 168), bar_grad),
        (QRectF(340, 152, 32, 168), bar_grad),
        (QRectF(392, 204, 32, 104), outer_grad),
    ):
        painter.setBrush(brush)
        painter.drawRoundedRect(rect, 16, 16)

    # Crisp white center download arrow
    arrow_pen = QPen(QColor("#F8FAFC"), 34, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(arrow_pen)
    painter.drawLine(QPointF(256, 122), QPointF(256, 284))

    chevron = QPainterPath()
    chevron.moveTo(210, 240)
    chevron.lineTo(256, 292)
    chevron.lineTo(302, 240)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(chevron)

    # Bottom dock bar
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRoundedRect(QRectF(152, 348, 208, 28), 14, 14)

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
