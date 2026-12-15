"""Refined dark design tokens and QSS stylesheet for MyMusic."""

from __future__ import annotations


def build_stylesheet(scale_percent: int = 100) -> str:
    """Return a smooth, modern dark QSS stylesheet scaled to the given percentage."""
    factor = max(0.75, min(2.0, scale_percent / 100.0))

    def px(value: int) -> int:
        return max(1, round(value * factor))

    base_font = px(13)
    title_font = px(17)
    preview_title_font = px(19)
    section_font = px(13)
    small_font = px(11)
    pad_sm = px(6)
    pad_md = px(12)
    radius_sm = px(8)
    radius_md = px(12)
    radius_pill = px(16)

    return f"""
    QWidget {{
        background-color: #0B0C10;
        color: #F4F4F5;
        font-family: "Segoe UI", "Segoe UI Variable Text", "Inter", sans-serif;
        font-size: {base_font}px;
    }}

    QMainWindow {{
        background-color: #0B0C10;
    }}

    QFrame#Card {{
        background-color: #13151B;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: {radius_md}px;
    }}

    QFrame#SubCard {{
        background-color: #181B23;
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: {radius_sm}px;
    }}

    QFrame#PreviewCard {{
        background-color: transparent;
        border: none;
    }}

    QFrame#HeaderBar {{
        background-color: #0E1015;
        border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    }}

    QLabel {{
        background-color: transparent;
    }}

    QLabel#AppTitle {{
        font-size: {title_font}px;
        font-weight: 700;
        color: #FAFAFA;
        letter-spacing: -0.3px;
    }}

    QLabel#PreviewTitle {{
        font-size: {preview_title_font}px;
        font-weight: 700;
        color: #FFFFFF;
        letter-spacing: -0.3px;
    }}

    QLabel#PreviewSubtitle {{
        font-size: {base_font}px;
        color: #D4D4D8;
    }}

    QLabel#SectionTitle {{
        font-size: {section_font}px;
        font-weight: 600;
        color: #E4E4E7;
    }}

    QLabel#Muted {{
        color: #9CA3AF;
        font-size: {small_font}px;
    }}

    QLabel#KindPill {{
        background-color: rgba(255, 255, 255, 0.10);
        color: #F4F4F5;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: {px(9)}px;
        padding: {px(2)}px {px(8)}px;
        font-size: {px(10)}px;
        font-weight: 700;
        letter-spacing: 0.6px;
    }}

    QLabel#PreviewLabel {{
        color: #D4D4D8;
        background-color: #0E1015;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: {radius_sm}px;
        padding: {pad_sm}px {pad_md}px;
        font-family: "Cascadia Code", "Consolas", monospace;
        font-size: {small_font}px;
    }}

    QLabel#StatusDotOk {{
        background-color: #22C55E;
        border-radius: {px(4)}px;
    }}

    QLabel#StatusDotWarn {{
        background-color: #F59E0B;
        border-radius: {px(4)}px;
    }}

    QLabel#StatusText {{
        color: #9CA3AF;
        font-size: {small_font}px;
        font-weight: 500;
    }}

    QFrame#NavSegment {{
        background-color: #161820;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: {radius_pill}px;
    }}

    QPushButton#NavButton {{
        background-color: transparent;
        color: #9CA3AF;
        border: none;
        border-radius: {px(12)}px;
        padding: {px(6)}px {px(14)}px;
        font-weight: 600;
    }}

    QPushButton#NavButton:hover {{
        color: #F4F4F5;
    }}

    QPushButton#NavButton:checked {{
        background-color: #252936;
        color: #FFFFFF;
    }}

    QLineEdit, QComboBox, QSpinBox {{
        background-color: #0E1015;
        color: #F4F4F5;
        border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: {radius_sm}px;
        padding: {px(8)}px {px(12)}px;
        selection-background-color: #1DB954;
        selection-color: #090A0C;
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid #1DB954;
        background-color: #11131A;
    }}

    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
        background-color: #101218;
        color: #52525B;
        border-color: rgba(255, 255, 255, 0.04);
    }}

    QComboBox::drop-down {{
        border: none;
        width: {px(24)}px;
    }}

    QComboBox QAbstractItemView {{
        background-color: #161922;
        color: #F4F4F5;
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: {radius_sm}px;
        selection-background-color: #252A38;
    }}

    QPushButton {{
        background-color: rgba(255, 255, 255, 0.05);
        color: #E4E4E7;
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: {px(10)}px;
        padding: {px(7)}px {px(14)}px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: rgba(255, 255, 255, 0.11);
        color: #FFFFFF;
        border-color: rgba(255, 255, 255, 0.18);
    }}

    QPushButton:pressed {{
        background-color: rgba(255, 255, 255, 0.04);
    }}

    QPushButton:disabled {{
        background-color: rgba(255, 255, 255, 0.02);
        color: #52525B;
        border-color: rgba(255, 255, 255, 0.04);
    }}

    QPushButton#SecondaryButton {{
        background-color: rgba(255, 255, 255, 0.055);
        color: #E4E4E7;
        border: 1px solid rgba(255, 255, 255, 0.11);
        border-radius: {px(10)}px;
        padding: {px(6)}px {px(14)}px;
        font-weight: 600;
    }}

    QPushButton#SecondaryButton:hover {{
        background-color: rgba(255, 255, 255, 0.11);
        color: #FFFFFF;
        border-color: rgba(255, 255, 255, 0.20);
    }}

    QPushButton#GhostButton {{
        background-color: transparent;
        color: #A1A1AA;
        border: 1px solid transparent;
        border-radius: {px(8)}px;
        padding: {px(4)}px {px(10)}px;
        font-size: {px(12)}px;
        font-weight: 600;
    }}

    QPushButton#GhostButton:hover {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #FFFFFF;
    }}

    QPushButton#PrimaryButton {{
        background-color: #1DB954;
        color: #06130A;
        border: 1px solid rgba(30, 215, 96, 0.45);
        border-radius: {px(10)}px;
        padding: {px(7)}px {px(16)}px;
        font-weight: 700;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: #1ED760;
        border-color: #4ADE80;
    }}

    QPushButton#PrimaryButton:pressed {{
        background-color: #17A348;
    }}

    QPushButton#PrimaryButton:disabled {{
        background-color: #153320;
        color: #4A7258;
        border-color: transparent;
    }}

    QPushButton#PrimaryPillButton {{
        background-color: #1DB954;
        color: #06130A;
        border: none;
        border-radius: {px(16)}px;
        padding: 0px {px(16)}px;
        font-size: {px(12)}px;
        font-weight: 700;
    }}

    QPushButton#PrimaryPillButton:hover {{
        background-color: #1ED760;
    }}

    QPushButton#PrimaryPillButton:disabled {{
        background-color: #1A2E22;
        color: #52735E;
    }}

    QPushButton#CardActionPill {{
        background-color: #FFFFFF;
        color: #090A0C;
        border: none;
        border-radius: {px(19)}px;
        padding: 0px {px(20)}px;
        font-weight: 700;
    }}

    QPushButton#CardActionPill:hover {{
        background-color: #1ED760;
        color: #051109;
    }}

    QPushButton#DangerButton {{
        background-color: rgba(239, 68, 68, 0.13);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.30);
        border-radius: {px(10)}px;
        padding: {px(7)}px {px(14)}px;
    }}

    QPushButton#DangerButton:hover {{
        background-color: rgba(239, 68, 68, 0.24);
        border-color: rgba(248, 113, 113, 0.45);
    }}

    QPushButton#DangerButton:disabled {{
        background-color: rgba(255, 255, 255, 0.02);
        color: #52525B;
        border-color: rgba(255, 255, 255, 0.04);
    }}

    QPushButton#RowActionBtn {{
        background-color: #12241B;
        color: #4ADE80;
        border: 1px solid rgba(34, 197, 94, 0.36);
        border-radius: {px(14)}px;
        padding: 0px {px(12)}px;
        font-size: {small_font}px;
        font-weight: 600;
    }}

    QPushButton#RowActionBtn:hover {{
        background-color: #1ED760;
        color: #06130A;
        border-color: #1ED760;
    }}

    QPushButton#RowRetryBtn {{
        background-color: #291418;
        color: #F87171;
        border: 1px solid rgba(248, 113, 113, 0.38);
        border-radius: {px(14)}px;
        padding: 0px {px(12)}px;
        font-size: {small_font}px;
        font-weight: 600;
    }}

    QPushButton#RowRetryBtn:hover {{
        background-color: #EF4444;
        color: #FFFFFF;
        border-color: #EF4444;
    }}

    QFrame#SelectionBar {{
        background-color: #112018;
        border: 1px solid rgba(29, 185, 84, 0.34);
        border-radius: {px(11)}px;
    }}

    QLabel#SelectionBadge {{
        background-color: rgba(29, 185, 84, 0.18);
        color: #4ADE80;
        border: 1px solid rgba(29, 185, 84, 0.32);
        border-radius: {px(11)}px;
        padding: {px(3)}px {px(10)}px;
        font-size: {px(12)}px;
        font-weight: 700;
    }}

    QProgressBar {{
        background-color: rgba(255, 255, 255, 0.10);
        border: none;
        border-radius: {px(3)}px;
        height: {px(6)}px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: #1ED760;
        border-radius: {px(3)}px;
    }}

    QTableWidget {{
        background-color: #13151B;
        alternate-background-color: #151820;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: {radius_md}px;
        gridline-color: transparent;
        outline: 0;
    }}

    QTableWidget::item {{
        padding: {px(6)}px {px(10)}px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }}

    QTableWidget::item:selected {{
        background-color: rgba(255, 255, 255, 0.06);
        color: #FFFFFF;
    }}

    QHeaderView::section {{
        background-color: #101218;
        color: #9CA3AF;
        border: none;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        padding: {px(9)}px {px(10)}px;
        font-size: {px(10)}px;
        font-weight: 700;
        letter-spacing: 0.6px;
        text-transform: uppercase;
    }}

    QPlainTextEdit {{
        background-color: #0E1015;
        color: #D4D4D8;
        border: 1px solid rgba(255, 255, 255, 0.07);
        border-radius: {radius_sm}px;
        font-family: "Cascadia Code", "Consolas", monospace;
        font-size: {small_font}px;
        padding: {pad_sm}px;
    }}

    QCheckBox {{
        spacing: {px(8)}px;
        color: #E4E4E7;
    }}

    QCheckBox::indicator {{
        width: {px(16)}px;
        height: {px(16)}px;
        border-radius: {px(4)}px;
        border: 1px solid rgba(255, 255, 255, 0.22);
        background-color: #0E1015;
    }}

    QCheckBox::indicator:checked {{
        background-color: #1DB954;
        border-color: #1DB954;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: {px(7)}px;
        margin: 4px 2px;
    }}

    QScrollBar::handle:vertical {{
        background: rgba(255, 255, 255, 0.16);
        border-radius: {px(3)}px;
        min-height: {px(28)}px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: rgba(255, 255, 255, 0.28);
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    """
