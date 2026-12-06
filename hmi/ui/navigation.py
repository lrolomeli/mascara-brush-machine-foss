"""Sidebar de navegacion con scroll y flechas."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hmi.ui.icons import nav_icon
from hmi.ui.registry import TabSpec


class NavigationSidebar(QWidget):
    """Sidebar vertical con tiles de navegacion."""

    view_selected = Signal(str)

    def __init__(self, tabs: list[TabSpec], parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(96)
        self._tabs = tabs
        self._buttons: dict[str, QToolButton] = {}
        self._current = ""
        self._overflow = False
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 20, 12, 16)

        title = QLabel("MA1")
        title.setProperty("role", "brandSmall")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(4)

        self._btn_up = self._nav_arrow("chevron_up", "Subir")
        self._btn_up.clicked.connect(lambda: self._scroll(-80))
        layout.addWidget(self._btn_up, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("navScroll")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._list = QWidget()
        self._list.setProperty("role", "container")
        nav_layout = QVBoxLayout(self._list)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(8)
        nav_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        for tab in self._tabs:
            btn = QToolButton()
            btn.setProperty("variant", "nav")
            btn.setText(tab.nav_label)
            btn.setToolTip(tab.title)
            btn.setIcon(nav_icon(tab.icon))
            btn.setIconSize(QSize(22, 22))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setFixedSize(72, 72)
            btn.setObjectName(tab.key)
            btn.toggled.connect(
                lambda checked, key=tab.key: self._on_toggled(checked, key))
            self._buttons[tab.key] = btn
            nav_layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._scroll_area.setWidget(self._list)
        layout.addWidget(self._scroll_area, 1)

        self._btn_down = self._nav_arrow("chevron_down", "Bajar")
        self._btn_down.clicked.connect(lambda: self._scroll(80))
        layout.addWidget(self._btn_down, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._btn_up.hide()
        self._btn_down.hide()

        scroll_bar = self._scroll_area.verticalScrollBar()
        scroll_bar.valueChanged.connect(self._schedule_arrows)
        scroll_bar.rangeChanged.connect(self._schedule_arrows)
        QTimer.singleShot(0, self._update_arrows)

    def _nav_arrow(self, icon_name: str, tooltip: str) -> QToolButton:
        btn = QToolButton()
        btn.setProperty("variant", "navArrow")
        btn.setIcon(nav_icon(icon_name, size=18))
        btn.setIconSize(QSize(18, 18))
        btn.setFixedSize(72, 48)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _schedule_arrows(self, *_args) -> None:
        QTimer.singleShot(0, self._update_arrows)

    def _update_arrows(self) -> None:
        content_height = self._list.sizeHint().height()
        viewport_height = self._scroll_area.viewport().height()
        overflow = content_height > viewport_height

        if overflow != self._overflow:
            self._overflow = overflow
            self._btn_up.setVisible(overflow)
            self._btn_down.setVisible(overflow)

        if not overflow:
            return

        bar = self._scroll_area.verticalScrollBar()
        self._btn_up.setEnabled(bar.value() > bar.minimum())
        self._btn_down.setEnabled(bar.value() < bar.maximum())

    def _scroll(self, delta: int) -> None:
        bar = self._scroll_area.verticalScrollBar()
        bar.setValue(bar.value() + delta)

    def _on_toggled(self, checked: bool, key: str) -> None:
        if not checked:
            return
        self._current = key
        self._update_icons()
        self.view_selected.emit(key)
        btn = self._buttons[key]
        QTimer.singleShot(
            0, lambda b=btn: self._scroll_area.ensureWidgetVisible(b, 0, 8))

    def _update_icons(self) -> None:
        for key, btn in self._buttons.items():
            btn.setIcon(nav_icon(key, key == self._current))

    def select(self, key: str) -> None:
        """Selecciona una pestana y emite ``view_selected`` una sola vez."""
        btn = self._buttons[key]
        if not btn.isChecked():
            btn.setChecked(True)
        else:
            self._current = key
            self._update_icons()
            self.view_selected.emit(key)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        QTimer.singleShot(0, self._update_arrows)
