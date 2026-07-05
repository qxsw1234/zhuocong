from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QMenu, QVBoxLayout, QWidget


COLORS = {
    "bg": "#0e1117",
    "panel": "rgba(18, 23, 33, 235)",
    "panel_alt": "rgba(24, 31, 44, 230)",
    "card": "rgba(29, 36, 52, 230)",
    "card_soft": "rgba(35, 43, 61, 210)",
    "line": "rgba(132, 245, 255, 45)",
    "line_strong": "rgba(132, 245, 255, 105)",
    "text": "#eef6ff",
    "muted": "#91a1b7",
    "subtle": "#65748a",
    "cyan": "#6ee7f9",
    "pink": "#ff7ab6",
    "green": "#83f7a5",
    "yellow": "#ffd166",
    "danger": "#ff5c8a",
    "purple": "#b69cff",
}

RADIUS = 10


APP_QSS = f"""
QDialog {{
    background: {COLORS["bg"]};
    color: {COLORS["text"]};
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QWidget {{
    color: {COLORS["text"]};
    selection-background-color: rgba(110, 231, 249, 95);
}}
QLabel {{
    color: {COLORS["text"]};
}}
QGroupBox {{
    background: {COLORS["panel_alt"]};
    border: 1px solid {COLORS["line"]};
    border-radius: {RADIUS}px;
    margin-top: 14px;
    padding: 14px 12px 12px 12px;
    font-weight: 700;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 8px;
    color: {COLORS["cyan"]};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background: rgba(9, 13, 20, 210);
    border: 1px solid {COLORS["line"]};
    border-radius: 8px;
    color: {COLORS["text"]};
    padding: 7px 9px;
    min-height: 22px;
}}
QTextEdit {{
    padding: 10px;
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{
    border: 1px solid {COLORS["cyan"]};
}}
QComboBox::drop-down {{
    width: 24px;
    border: 0;
}}
QComboBox QAbstractItemView {{
    background: #141a25;
    border: 1px solid {COLORS["line_strong"]};
    color: {COLORS["text"]};
    selection-background-color: rgba(110, 231, 249, 70);
    outline: 0;
}}
QPushButton {{
    background: rgba(41, 51, 72, 230);
    border: 1px solid {COLORS["line"]};
    border-radius: 8px;
    color: {COLORS["text"]};
    padding: 7px 12px;
    min-height: 24px;
    font-weight: 650;
}}
QPushButton:hover {{
    background: rgba(54, 68, 94, 235);
    border-color: {COLORS["line_strong"]};
}}
QPushButton:pressed {{
    background: rgba(25, 31, 44, 240);
}}
QPushButton:disabled {{
    color: {COLORS["subtle"]};
    background: rgba(31, 37, 50, 140);
}}
QPushButton#primaryButton {{
    background: rgba(88, 214, 224, 220);
    border-color: rgba(132, 245, 255, 150);
    color: #071118;
}}
QPushButton#dangerButton {{
    background: rgba(117, 34, 58, 220);
    border-color: rgba(255, 92, 138, 120);
}}
QCheckBox {{
    spacing: 8px;
    color: {COLORS["text"]};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid {COLORS["line_strong"]};
    background: rgba(8, 12, 18, 220);
}}
QCheckBox::indicator:checked {{
    background: {COLORS["cyan"]};
    border-color: {COLORS["cyan"]};
}}
QProgressBar {{
    background: rgba(7, 10, 15, 220);
    border: 1px solid {COLORS["line"]};
    border-radius: 7px;
    color: {COLORS["text"]};
    min-height: 16px;
    text-align: center;
}}
QProgressBar::chunk {{
    border-radius: 6px;
    background: {COLORS["cyan"]};
}}
QListWidget, QTableWidget {{
    background: rgba(10, 14, 21, 210);
    border: 1px solid {COLORS["line"]};
    border-radius: 10px;
    color: {COLORS["text"]};
    gridline-color: rgba(132, 245, 255, 30);
    outline: 0;
}}
QListWidget::item {{
    border-radius: 8px;
    padding: 9px;
    margin: 3px;
}}
QListWidget::item:selected, QTableWidget::item:selected {{
    background: rgba(110, 231, 249, 70);
}}
QHeaderView::section {{
    background: rgba(24, 31, 44, 245);
    color: {COLORS["muted"]};
    border: 0;
    border-bottom: 1px solid {COLORS["line"]};
    padding: 7px;
    font-weight: 700;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 3px;
}}
QScrollBar::handle:vertical {{
    background: rgba(145, 161, 183, 125);
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: rgba(110, 231, 249, 150);
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollArea {{
    border: 0;
    background: transparent;
}}
QDialogButtonBox QPushButton {{
    min-width: 84px;
}}
"""


MENU_QSS = f"""
QMenu {{
    background: rgba(13, 17, 25, 245);
    border: 1px solid {COLORS["line_strong"]};
    border-radius: 10px;
    color: {COLORS["text"]};
    padding: 8px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QMenu::item {{
    padding: 8px 28px 8px 12px;
    border-radius: 7px;
}}
QMenu::item:selected {{
    background: rgba(110, 231, 249, 60);
}}
QMenu::separator {{
    height: 1px;
    background: {COLORS["line"]};
    margin: 7px 4px;
}}
"""


PET_BUBBLE_QSS = f"""
QLabel {{
    color: {COLORS["text"]};
    background: rgba(12, 16, 24, 218);
    border: 1px solid {COLORS["line_strong"]};
    border-radius: 11px;
    padding: 9px 10px;
    font-size: 13px;
}}
"""

PET_CLOSE_QSS = """
QPushButton {
    color: #f5fbff;
    background: rgba(14, 17, 24, 185);
    border: 1px solid rgba(255, 122, 182, 115);
    border-radius: 11px;
    font-size: 14px;
    font-weight: bold;
    padding: 0;
}
QPushButton:hover {
    background: rgba(255, 92, 138, 220);
    border: 1px solid rgba(255, 160, 196, 235);
}
"""


def apply_dialog_theme(widget: QWidget) -> None:
    widget.setStyleSheet(APP_QSS)


def style_menu(menu: QMenu) -> QMenu:
    menu.setStyleSheet(MENU_QSS)
    return menu


def card(parent: QWidget | None = None, object_name: str = "card") -> QFrame:
    frame = QFrame(parent)
    frame.setObjectName(object_name)
    frame.setStyleSheet(
        f"""
        QFrame#{object_name} {{
            background: {COLORS["card"]};
            border: 1px solid {COLORS["line"]};
            border-radius: {RADIUS}px;
        }}
        """
    )
    return frame


def section_title(text: str, note: str = "") -> QWidget:
    frame = QFrame()
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 4)
    layout.setSpacing(3)
    title = QLabel(text)
    title.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {COLORS['text']};")
    layout.addWidget(title)
    if note:
        label = QLabel(note)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {COLORS['muted']};")
        layout.addWidget(label)
    return frame


def badge(text: str, tone: str = "cyan") -> QLabel:
    color = COLORS.get(tone, COLORS["cyan"])
    label = QLabel(text)
    label.setAlignment(Qt.AlignCenter)
    label.setStyleSheet(
        f"""
        QLabel {{
            color: {color};
            background: rgba(255, 255, 255, 18);
            border: 1px solid {color};
            border-radius: 8px;
            padding: 3px 8px;
            font-weight: 700;
        }}
        """
    )
    return label
