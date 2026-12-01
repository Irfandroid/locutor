"""Retro '90s shareware skin: cream paper, 2 px ink borders, zero radius.

One stylesheet, no custom paint code, native window chrome kept.
"""

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

PAPER = "#F4EBDD"
PANEL = "#FFF9EE"
INK = "#241F1C"
INK_SOFT = "#4A3F36"
TEAL = "#1F6F6B"
RUST = "#A63D2A"
MUSTARD = "#C98A1B"
LINE = "#C9BBA6"
LINE_DARK = "#8E7F6A"
CREAM = "#FFF6E4"

QSS = f"""
QWidget {{ background: {PAPER}; color: {INK}; }}
QMainWindow::separator {{ background: {LINE_DARK}; width: 2px; height: 2px; }}

QToolBar {{ background: {PANEL}; border: 0; border-bottom: 2px solid {INK};
            spacing: 6px; padding: 5px 6px; }}
QToolButton {{ background: {PAPER}; color: {INK}; border: 2px solid {INK};
               padding: 4px 9px; }}
QToolButton:hover {{ background: {CREAM}; }}
QToolButton:pressed {{ background: {INK}; color: {CREAM}; }}
QToolButton:disabled {{ color: {LINE_DARK}; border-color: {LINE}; }}

QPushButton {{ background: {PAPER}; color: {INK}; border: 2px solid {INK};
               padding: 5px 12px; }}
QPushButton:hover {{ background: {CREAM}; }}
QPushButton:pressed {{ background: {INK}; color: {CREAM}; }}
QPushButton:disabled {{ color: {LINE_DARK}; border-color: {LINE}; }}
QPushButton:default {{ border-color: {RUST}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background: {PANEL}; border: 2px solid {LINE_DARK}; padding: 3px 6px;
    selection-background-color: {TEAL}; selection-color: {CREAM}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 2px solid {RUST}; }}
QComboBox::drop-down {{ border-left: 2px solid {LINE_DARK}; width: 18px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 2px solid {INK};
    selection-background-color: {TEAL}; selection-color: {CREAM}; }}

QTableWidget {{ background: {PANEL}; alternate-background-color: #FBF3E3;
    gridline-color: {LINE}; border: 2px solid {INK};
    selection-background-color: {TEAL}; selection-color: {CREAM}; }}
QHeaderView::section {{ background: {INK}; color: {CREAM}; border: 0;
    border-right: 2px solid {PAPER}; padding: 4px 6px; font-weight: bold; }}
QTableCornerButton::section {{ background: {INK}; border: 0; }}

QScrollBar:vertical {{ background: {PAPER}; width: 14px; border-left: 2px solid {LINE}; }}
QScrollBar:horizontal {{ background: {PAPER}; height: 14px; border-top: 2px solid {LINE}; }}
QScrollBar::handle {{ background: {LINE_DARK}; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {INK_SOFT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QStatusBar {{ background: {PANEL}; border-top: 2px solid {INK}; color: {INK_SOFT}; }}
QStatusBar::item {{ border: 0; }}
QSplitter::handle {{ background: {LINE}; }}

QToolTip {{ background: {INK}; color: {CREAM}; border: 2px solid {MUSTARD};
            padding: 3px 6px; }}
QDialog {{ background: {PAPER}; }}
QLabel {{ background: transparent; }}
QCheckBox {{ background: transparent; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 2px solid {INK};
                        background: {PANEL}; }}
QCheckBox::indicator:checked {{ background: {TEAL}; border: 2px solid {INK}; }}
QMenu {{ background: {PANEL}; border: 2px solid {INK}; }}
QMenu::item:selected {{ background: {TEAL}; color: {CREAM}; }}
QLabel#banner {{ background: #FBF3E3; border: 2px solid {MUSTARD};
                 padding: 6px 8px; }}
"""

EMPTY_STATE_QSS = f"""
QLabel#emptyState {{
    background: {PANEL}; border: 2px dashed {LINE_DARK}; color: {INK_SOFT};
    padding: 24px;
}}
"""


def apply(app: QApplication) -> None:
    app.setFont(QFont("Tahoma", 9))
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(PAPER))
    palette.setColor(QPalette.ColorRole.Base, QColor(PANEL))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(INK))
    palette.setColor(QPalette.ColorRole.Text, QColor(INK))
    palette.setColor(QPalette.ColorRole.Button, QColor(PAPER))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(INK))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(TEAL))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(CREAM))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(INK))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(CREAM))
    app.setPalette(palette)
    app.setStyleSheet(QSS + EMPTY_STATE_QSS)
