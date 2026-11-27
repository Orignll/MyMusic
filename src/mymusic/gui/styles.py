"""Refined dark design tokens and QSS stylesheet for MyMusic."""

from __future__ import annotations


def build_stylesheet(scale_percent: int = 100) -> str:
    """Return a clean, cohesive dark QSS stylesheet scaled to the given percentage."""
    factor = max(0.75, min(2.0, scale_percent / 100.0))

    def px(value: int) -> int:
        return max(1, round(value * factor))

    base_font = px(13)
    title_font = px(18)
    section_font = px(14)
    small_font = px(11)
    pad_sm = px(6)
    pad_md = px(12)
    pad_lg = px(18)
    radius_sm = px(6)
    radius_md = px(10)
    radius_pill = px(15)

    return f"""
    QWidget {{
        background-color: #0E0F12;
        color: #F4F4F5;
        font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif;
        font-size: {base_font}px;
    }}

    QMainWindow {{
        background-color: #0E0F12;
    }}

    QFrame#Card {{
        background-color: #16181D;
        border: 1px solid #242730;
        border-radius: {radius_md}px;
    }}

    QFrame#SubCard {{
        background-color: #121418;
        border: 1px solid #20232C;
        border-radius: {radius_sm}px;
    }}

    QFrame#HeaderBar {{
        background-color: #0E0F12;
        border-bottom: 1px solid #1E2028;
    }}

    QLabel#AppTitle {{
        font-size: {title_font}px;
        font-weight: 700;
        color: #FAFAFA;
        letter-spacing: -0.3px;
    }}

    QLabel#SectionTitle {{
        font-size: {section_font}px;
        font-weight: 600;
        color: #E4E4E7;
    }}

    QLabel#Muted {{
        color: #A1A1AA;
        font-size: {small_font}px;
    }}

    QLabel#PreviewLabel {{
        color: #D4D4D8;
        background-color: #111317;
        border: 1px solid #242730;
        border-radius: {radius_sm}px;
        padding: {pad_sm}px {pad_md}px;
        font-family: "Cascadia Code", "Consolas", monospace;
        font-size: {small_font}px;
    }}

    QLabel#StatusPillOk {{
        background-color: rgba(29, 185, 84, 0.14);
        color: #4ADE80;
        border: 1px solid rgba(29, 185, 84, 0.30);
        border-radius: {px(10)}px;
        padding: {px(2)}px {px(8)}px;
        font-size: {small_font}px;
        font-weight: 600;
    }}

    QLabel#StatusPillWarn {{
        background-color: rgba(245, 158, 11, 0.14);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.30);
        border-radius: {px(10)}px;
        padding: {px(2)}px {px(8)}px;
        font-size: {small_font}px;
        font-weight: 600;
    }}

    QFrame#NavSegment {{
        background-color: #16181D;
        border: 1px solid #242730;
        border-radius: {radius_pill}px;
    }}

    QPushButton#NavButton {{
        background-color: transparent;
        color: #A1A1AA;
        border: none;
        border-radius: {px(12)}px;
        padding: {px(6)}px {px(14)}px;
        font-weight: 600;
    }}

    QPushButton#NavButton:hover {{
        color: #F4F4F5;
    }}

    QPushButton#NavButton:checked {{
        background-color: #232630;
        color: #FAFAFA;
    }}

    QLineEdit, QComboBox, QSpinBox {{
        background-color: #111317;
        color: #F4F4F5;
        border: 1px solid #272A34;
        border-radius: {radius_sm}px;
        padding: {px(7)}px {px(10)}px;
        selection-background-color: #1DB954;
        selection-color: #090A0C;
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid #1DB954;
    }}

    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
        background-color: #121418;
        color: #52525B;
        border-color: #1E2028;
    }}

    QComboBox::drop-down {{
        border: none;
        width: {px(22)}px;
    }}

    QComboBox QAbstractItemView {{
        background-color: #16181D;
        color: #F4F4F5;
        border: 1px solid #2A2D38;
        selection-background-color: #232630;
    }}

    QPushButton {{
        background-color: #1E2028;
        color: #F4F4F5;
        border: 1px solid #2B2E39;
        border-radius: {radius_sm}px;
        padding: {px(8)}px {px(14)}px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: #262934;
        border-color: #363A48;
    }}

    QPushButton:disabled {{
        background-color: #15171C;
        color: #52525B;
        border-color: #1F222A;
    }}

    QPushButton#PrimaryButton {{
        background-color: #1DB954;
        color: #07120B;
        border: none;
        font-weight: 700;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: #1ED760;
    }}

    QPushButton#PrimaryButton:disabled {{
        background-color: #163823;
        color: #4E7A5D;
    }}

    QPushButton#DangerButton {{
        background-color: rgba(239, 68, 68, 0.14);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.35);
    }}

    QPushButton#DangerButton:hover {{
        background-color: rgba(239, 68, 68, 0.24);
    }}

    QPushButton#DangerButton:disabled {{
        background-color: #15171C;
        color: #52525B;
        border-color: #1F222A;
    }}

    QProgressBar {{
        background-color: #111317;
        border: 1px solid #242730;
        border-radius: {px(4)}px;
        height: {px(8)}px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: #1DB954;
        border-radius: {px(3)}px;
    }}

    QTableWidget {{
        background-color: #16181D;
        alternate-background-color: #14161B;
        border: 1px solid #242730;
        border-radius: {radius_md}px;
        gridline-color: transparent;
        outline: 0;
    }}

    QTableWidget::item {{
        padding: {px(6)}px {px(8)}px;
        border-bottom: 1px solid #1E2129;
    }}

    QTableWidget::item:selected {{
        background-color: #20242E;
        color: #FAFAFA;
    }}

    QHeaderView::section {{
        background-color: #121418;
        color: #A1A1AA;
        border: none;
        border-bottom: 1px solid #242730;
        padding: {px(8)}px;
        font-size: {small_font}px;
        font-weight: 600;
        text-transform: uppercase;
    }}

    QPlainTextEdit {{
        background-color: #111317;
        color: #D4D4D8;
        border: 1px solid #242730;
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
        border: 1px solid #3A3F4D;
        background-color: #111317;
    }}

    QCheckBox::indicator:checked {{
        background-color: #1DB954;
        border-color: #1DB954;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: {px(8)}px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: #2B2E39;
        border-radius: {px(4)}px;
        min-height: {px(24)}px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: #3F4454;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    """
