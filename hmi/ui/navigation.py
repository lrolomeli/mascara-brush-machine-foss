"""Sidebar de navegacion paginada con flechas fijas arriba/abajo."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hmi.ui.icons import nav_icon
from hmi.ui.registry import TabSpec

MAX_VISIBLE_TABS = 6
MIN_TAB_HEIGHT = 72
MAX_TAB_HEIGHT = 96
ARROW_SLOT_HEIGHT = 44
SPACING = 8
MARGIN_X = 12
MARGIN_Y = 16


class NavigationSidebar(QWidget):
    """Sidebar vertical con pestañas paginadas y flechas fijas."""

    view_selected = Signal(str)

    def __init__(self, tabs: list[TabSpec], parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(96)
        self._tabs = list(tabs)
        self._buttons: dict[str, QToolButton] = {}
        self._order: dict[str, int] = {
            tab.key: index for index, tab in enumerate(self._tabs)}
        self._current = ""
        self._page = 0
        self._page_start = 0
        self._visible_count = max(1, min(MAX_VISIBLE_TABS, len(self._tabs)))
        self._last_render: tuple[int, int, int] | None = None
        self._build_ui()

    # ------------------------------------------------------------------
    # Construccion
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACING)
        layout.setContentsMargins(MARGIN_X, MARGIN_Y, MARGIN_X, MARGIN_Y)

        title = QLabel("MA1")
        title.setProperty("role", "brandSmall")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        self._title = title

        self._btn_up = self._nav_arrow("chevron_up", "Pestañas anteriores")
        self._btn_up.clicked.connect(lambda: self._go_page(-1))
        layout.addWidget(self._arrow_slot(self._btn_up))

        self._list = QWidget()
        self._list.setProperty("role", "container")
        self._list_layout = QVBoxLayout(self._list)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(SPACING)
        layout.addWidget(self._list, 1)

        self._btn_down = self._nav_arrow("chevron_down", "Pestañas siguientes")
        self._btn_down.clicked.connect(lambda: self._go_page(1))
        layout.addWidget(self._arrow_slot(self._btn_down))

        self._list_layout.addStretch(1)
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
            btn.setFixedWidth(72)
            btn.setFixedHeight(MIN_TAB_HEIGHT)
            btn.setObjectName(tab.key)
            btn.toggled.connect(
                lambda checked, key=tab.key: self._on_toggled(checked, key))
            self._buttons[tab.key] = btn
            self._list_layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
        self._list_layout.addStretch(1)
        self._render_page()

    def _arrow_slot(self, button: QToolButton) -> QWidget:
        """Contenedor fijo para que la simetria no cambie al ocultar flechas."""
        slot = QWidget()
        slot.setProperty("role", "container")
        slot.setFixedHeight(ARROW_SLOT_HEIGHT)
        slot_layout = QVBoxLayout(slot)
        slot_layout.setContentsMargins(0, 0, 0, 0)
        slot_layout.setSpacing(0)
        slot_layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignCenter)
        return slot

    def _nav_arrow(self, icon_name: str, tooltip: str) -> QToolButton:
        btn = QToolButton()
        btn.setProperty("variant", "navArrow")
        btn.setIcon(nav_icon(icon_name, size=18))
        btn.setIconSize(QSize(18, 18))
        btn.setFixedSize(72, ARROW_SLOT_HEIGHT)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    # ------------------------------------------------------------------
    # Paginacion
    # ------------------------------------------------------------------
    def _available_tabs_height(self) -> float:
        total = self.height()
        if total <= 1:
            total = 720
        title_h = max(18.0, float(self._title.sizeHint().height()))
        return max(64.0, total - 2 * MARGIN_Y - title_h
                   - 2 * ARROW_SLOT_HEIGHT - 3 * SPACING)

    def _page_metrics(self) -> tuple[int, int]:
        total = len(self._tabs)
        if total == 0:
            return 0, MIN_TAB_HEIGHT
        available = self._available_tabs_height()
        caben = int((available + SPACING) // (MIN_TAB_HEIGHT + SPACING))
        visible = max(1, min(MAX_VISIBLE_TABS, total, caben))
        alto = int((available - SPACING * (visible - 1)) // visible)
        alto = max(60, min(MAX_TAB_HEIGHT, alto))
        return visible, alto

    def _render_page(self) -> None:
        total = len(self._tabs)
        if total == 0:
            self._btn_up.hide()
            self._btn_down.hide()
            return
        visible, alto = self._page_metrics()
        size_changed = visible != self._visible_count
        if size_changed and self._current in self._order:
            # Al cambiar el tamano de pagina, mantener visible la actual.
            self._page = self._order[self._current] // visible
        self._visible_count = visible
        total_pages = max(1, (total + visible - 1) // visible)
        self._page = max(0, min(self._page, total_pages - 1))
        # Paginas disjuntas: cada pagina empieza donde termina la anterior.
        self._page_start = self._page * visible
        firma = (self._page, visible, alto)
        if firma == self._last_render:
            self._update_arrows()
            return
        self._last_render = firma

        self._list.setUpdatesEnabled(False)
        try:
            fin = min(total, self._page_start + visible)
            for idx, tab in enumerate(self._tabs):
                btn = self._buttons[tab.key]
                visible_btn = self._page_start <= idx < fin
                if visible_btn:
                    btn.setFixedHeight(alto)
                btn.setVisible(visible_btn)
        finally:
            self._list.setUpdatesEnabled(True)
        self._update_arrows()

    def _update_arrows(self) -> None:
        total = len(self._tabs)
        self._btn_up.setVisible(self._page > 0)
        self._btn_down.setVisible(
            (self._page + 1) * self._visible_count < total)

    def _go_page(self, direction: int) -> None:
        total = len(self._tabs)
        visible = max(1, self._visible_count)
        total_pages = max(1, (total + visible - 1) // visible)
        nueva = max(0, min(self._page + direction, total_pages - 1))
        if nueva == self._page:
            return
        self._page = nueva
        self._render_page()

    def _ensure_visible(self, key: str) -> None:
        index = self._order.get(key)
        if index is None:
            return
        pagina = index // max(1, self._visible_count)
        if pagina != self._page:
            self._page = pagina
            self._render_page()

    # ------------------------------------------------------------------
    # Seleccion
    # ------------------------------------------------------------------
    def _on_toggled(self, checked: bool, key: str) -> None:
        if not checked:
            return
        self._current = key
        self._update_icons()
        self._ensure_visible(key)
        self.view_selected.emit(key)

    def _update_icons(self) -> None:
        for key, btn in self._buttons.items():
            index = self._order[key]
            icon_name = self._tabs[index].icon
            btn.setIcon(nav_icon(icon_name, key == self._current))

    def select(self, key: str) -> None:
        """Selecciona una pestana y emite ``view_selected`` una sola vez."""
        btn = self._buttons[key]
        if not btn.isChecked():
            btn.setChecked(True)
        else:
            self._current = key
            self._ensure_visible(key)
            self._update_icons()
            self.view_selected.emit(key)

    def set_current(self, key: str) -> None:
        """Marca una pestana como activa sin emitir ``view_selected``."""
        if key not in self._buttons:
            return
        self._current = key
        btn = self._buttons[key]
        btn.blockSignals(True)
        btn.setChecked(True)
        btn.blockSignals(False)
        self._ensure_visible(key)
        self._update_icons()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render_page()
