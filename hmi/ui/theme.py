"""Tema visual unico del HMI.

Tokens de color y una hoja de estilos global. Los widgets solo declaran
propiedades semanticas (`variant`, `role`, `state`, `active`) y este modulo
decide como se ven.
"""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget

BG = "#0b0f14"
SURFACE = "#11161d"
SURFACE_ALT = "#171e27"
SURFACE_HOVER = "#1e2733"
BORDER = "#222b36"
BORDER_STRONG = "#2f3a48"
TEXT = "#e6edf3"
MUTED = "#8b98a8"
DISABLED = "#55616f"

ACCENT = "#4c8dff"
ACCENT_HOVER = "#6ba1ff"
ACCENT_PRESSED = "#3a78e0"
ACCENT_SOFT = "#16243d"

SUCCESS = "#22c55e"
SUCCESS_SOFT = "#12251a"
WARNING = "#f59e0b"
WARNING_SOFT = "#2a2110"
DANGER = "#ef4444"
DANGER_STRONG = "#dc2626"
DANGER_PRESSED = "#b91c1c"
DANGER_SOFT = "#2a1416"

FONT_FAMILY = "'Inter', 'Noto Sans', 'Segoe UI', sans-serif"
MONO_FAMILY = "'JetBrains Mono', 'Consolas', monospace"


APP_QSS = f"""
* {{
    font-family: {FONT_FAMILY};
}}
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-size: 14px;
}}
QMainWindow, QDialog {{
    background-color: {BG};
}}
QLabel {{
    background: transparent;
}}
QWidget#sidebar {{
    background-color: {SURFACE};
    border-right: 1px solid {BORDER};
}}
QWidget#controlsPanel {{
    background-color: {SURFACE};
    border-left: 1px solid {BORDER};
}}
QWidget[role="container"] {{
    background: transparent;
}}
QScrollArea#navScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#navScroll > QWidget > QWidget {{
    background: transparent;
}}

QLabel[role="brand"] {{
    font-size: 24px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel[role="brandSmall"] {{
    font-size: 16px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel[role="title"] {{
    font-size: 22px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel[role="section"] {{
    font-size: 11px;
    font-weight: 600;
    color: {MUTED};
}}
QLabel[role="muted"] {{
    color: {MUTED};
    font-size: 13px;
}}
QLabel[role="value"] {{
    font-family: {MONO_FAMILY};
    font-size: 30px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel[role="valueSmall"] {{
    font-family: {MONO_FAMILY};
    font-size: 18px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel[role="itemTitle"] {{
    font-size: 16px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel[role="accent"] {{
    color: {ACCENT};
    font-weight: 600;
}}
QLabel[role="success"] {{
    color: {SUCCESS};
    font-weight: 600;
}}
QLabel[role="warning"] {{
    color: {WARNING};
    font-weight: 600;
}}
QLabel[role="danger"] {{
    color: {DANGER};
    font-weight: 600;
}}
QLabel[role="banner"] {{
    background-color: {WARNING_SOFT};
    color: {WARNING};
    border: 1px solid {WARNING};
    border-radius: 10px;
    padding: 12px 16px;
    font-weight: 600;
}}

QFrame[role="card"] {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame[role="card"][state="ok"] {{
    background-color: {SUCCESS_SOFT};
    border-color: {SUCCESS};
}}
QFrame[role="card"][state="alarm"] {{
    background-color: {DANGER_SOFT};
    border-color: {DANGER};
}}
QFrame[role="card"][state="unknown"] {{
    background-color: {SURFACE};
    border-color: {BORDER};
}}
QFrame[role="segmented"] {{
    background-color: {BG};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame[role="alarm"] {{
    background-color: {DANGER_SOFT};
    border: 1px solid {DANGER};
    border-radius: 10px;
}}
QFrame[role="sensorTile"] {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame[role="sensorTile"][state="on"] {{
    background-color: {SUCCESS_SOFT};
    border-color: {SUCCESS};
}}
QFrame[role="separator"] {{
    background-color: {BORDER};
    border: none;
}}

QPushButton {{
    background-color: transparent;
    color: {TEXT};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 14px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {SURFACE_HOVER};
}}
QPushButton:pressed {{
    background-color: {BORDER};
}}
QPushButton:disabled {{
    color: {DISABLED};
    background-color: transparent;
}}

QPushButton[variant="primary"] {{
    background-color: {ACCENT};
    color: #ffffff;
    border: 1px solid {ACCENT};
    border-radius: 10px;
    padding: 0 20px;
}}
QPushButton[variant="primary"]:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton[variant="primary"]:pressed {{
    background-color: {ACCENT_PRESSED};
    border-color: {ACCENT_PRESSED};
}}
QPushButton[variant="primary"]:checked {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border-color: {ACCENT};
}}
QPushButton[variant="primary"]:disabled {{
    background-color: {SURFACE_ALT};
    color: {DISABLED};
    border-color: {BORDER};
}}

QPushButton[variant="danger"] {{
    background-color: {DANGER_STRONG};
    color: #ffffff;
    border: 1px solid {DANGER_STRONG};
    border-radius: 10px;
    padding: 0 20px;
}}
QPushButton[variant="danger"]:hover {{
    background-color: {DANGER};
    border-color: {DANGER};
}}
QPushButton[variant="danger"]:pressed {{
    background-color: {DANGER_PRESSED};
    border-color: {DANGER_PRESSED};
}}
QPushButton[variant="danger"]:checked {{
    background-color: {DANGER_SOFT};
    color: {DANGER};
    border-color: {DANGER};
}}
QPushButton[variant="danger"]:disabled {{
    background-color: {SURFACE_ALT};
    color: {DISABLED};
    border-color: {BORDER};
}}

QPushButton[variant="warning"] {{
    background-color: #b45309;
    color: #ffffff;
    border: 1px solid #b45309;
    border-radius: 10px;
    padding: 0 20px;
}}
QPushButton[variant="warning"]:hover {{
    background-color: {WARNING};
    border-color: {WARNING};
}}
QPushButton[variant="warning"]:pressed {{
    background-color: #92400e;
    border-color: #92400e;
}}

QPushButton[variant="secondary"] {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
    padding: 0 20px;
}}
QPushButton[variant="secondary"]:hover {{
    background-color: {SURFACE_HOVER};
    border-color: {ACCENT};
}}
QPushButton[variant="secondary"]:pressed {{
    background-color: {SURFACE};
}}
QPushButton[variant="secondary"]:checked {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border-color: {ACCENT};
}}
QPushButton[variant="secondary"]:disabled {{
    background-color: {SURFACE};
    color: {DISABLED};
    border-color: {BORDER};
}}

QPushButton[variant="ghost"] {{
    background-color: transparent;
    color: {MUTED};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 6px 14px;
}}
QPushButton[variant="ghost"]:hover {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
    border-color: {ACCENT};
}}

QToolButton[variant="nav"] {{
    background-color: transparent;
    color: {MUTED};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 6px 2px 4px 2px;
    font-size: 10px;
    font-weight: 600;
}}
QToolButton[variant="nav"]:hover {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
}}
QToolButton[variant="nav"]:checked {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border-color: {ACCENT};
}}
QToolButton[variant="navArrow"] {{
    background-color: transparent;
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QToolButton[variant="navArrow"]:hover {{
    background-color: {SURFACE_ALT};
    border-color: {BORDER_STRONG};
}}
QToolButton[variant="navArrow"]:disabled {{
    border-color: {BORDER};
    background-color: {SURFACE};
}}

QPushButton[variant="segment"] {{
    background-color: transparent;
    color: {MUTED};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 52px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton[variant="segment"]:hover {{
    background-color: {SURFACE};
    color: {TEXT};
}}
QPushButton[variant="segment"]:checked {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border-color: {ACCENT};
}}
QPushButton[variant="segment"]:disabled {{
    color: {DISABLED};
    background-color: transparent;
}}

QPushButton[variant="tile"] {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 0 12px;
    min-height: 64px;
    font-size: 14px;
    font-weight: 600;
}}
QPushButton[variant="tile"]:hover {{
    background-color: {SURFACE_HOVER};
    border-color: {BORDER_STRONG};
}}
QPushButton[variant="tile"]:pressed {{
    background-color: {SURFACE};
}}
QPushButton[variant="tile"]:checked {{
    background-color: {ACCENT_SOFT};
    color: {ACCENT};
    border-color: {ACCENT};
}}
QPushButton[variant="tile"]:disabled {{
    background-color: {BG};
    color: {DISABLED};
    border-color: {BORDER};
}}

QCheckBox {{
    background: transparent;
    color: {MUTED};
    spacing: 10px;
    min-height: 40px;
    font-size: 13px;
    font-weight: 600;
}}
QCheckBox:hover {{
    color: {TEXT};
}}
QCheckBox:checked {{
    color: {TEXT};
}}
QCheckBox::indicator {{
    width: 22px;
    height: 22px;
    border: 2px solid {BORDER_STRONG};
    border-radius: 6px;
    background-color: {BG};
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}
QCheckBox::indicator:disabled {{
    background-color: {SURFACE};
    border-color: {BORDER};
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {{
    background-color: {BG};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 8px 12px;
    min-height: 28px;
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {ACCENT};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {DISABLED};
    background-color: {SURFACE};
    border-color: {BORDER};
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
    outline: none;
}}

QSlider::groove:horizontal {{
    height: 8px;
    background: {SURFACE_HOVER};
    border-radius: 4px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 4px;
}}
QSlider::handle:horizontal {{
    background: {TEXT};
    width: 28px;
    height: 28px;
    margin: -10px 0;
    border-radius: 14px;
    border: 2px solid {BG};
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT_HOVER};
}}

QTableWidget, QTableView {{
    background-color: {SURFACE};
    alternate-background-color: {SURFACE_ALT};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    gridline-color: {BORDER};
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
}}
QTableWidget::item, QTableView::item {{
    padding: 6px;
}}
QHeaderView::section {{
    background-color: {SURFACE_ALT};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px;
    font-size: 12px;
    font-weight: 600;
}}
QTableCornerButton::section {{
    background-color: {SURFACE_ALT};
    border: none;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {SURFACE_HOVER};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {BORDER_STRONG};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {SURFACE_HOVER};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QMessageBox {{
    background-color: {SURFACE};
}}
QToolTip {{
    background-color: {SURFACE_ALT};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    padding: 6px 8px;
}}
"""


def repolish(widget: QWidget) -> None:
    """Reaplica la hoja de estilos tras cambiar una propiedad dinamica."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_property(widget: QWidget, name: str, value: object) -> None:
    """Cambia una propiedad dinamica solo si realmente cambia."""
    if widget.property(name) == value:
        return
    widget.setProperty(name, value)
    repolish(widget)


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setFont(QFont("Inter", 10))
    app.setStyleSheet(APP_QSS)
