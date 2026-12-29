"""Tests de la barra lateral paginada."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.ui.navigation import NavigationSidebar  # noqa: E402
from hmi.ui.registry import TabSpec  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None


def _app() -> QApplication:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return _APP


def _tabs(n: int) -> list[TabSpec]:
    return [
        TabSpec(f"t{i}", f"Tab {i}", f"T{i}", "sensors", lambda ctx: None)
        for i in range(n)
    ]


def _visibles(sidebar: NavigationSidebar) -> list[str]:
    return [key for key, btn in sidebar._buttons.items()
            if not btn.isHidden()]


def test_paginas_completas_y_flechas_solo_si_hay_mas_tabs():
    _app()
    sidebar = NavigationSidebar(_tabs(7))
    sidebar.resize(96, 600)
    sidebar._render_page()

    assert sidebar._visible_count == 5
    assert _visibles(sidebar) == ["t0", "t1", "t2", "t3", "t4"]
    assert sidebar._btn_up.isHidden() is True
    assert sidebar._btn_down.isHidden() is False
    assert all(btn.height() >= 60 for btn in sidebar._buttons.values()
               if not btn.isHidden())

    # Salta de pagina sin solaparse: solo las pestañas nuevas.
    sidebar._btn_down.click()
    assert sidebar._page_start == 5
    assert _visibles(sidebar) == ["t5", "t6"]
    assert sidebar._btn_up.isHidden() is False
    assert sidebar._btn_down.isHidden() is True

    sidebar._btn_up.click()
    assert sidebar._page_start == 0
    assert _visibles(sidebar) == ["t0", "t1", "t2", "t3", "t4"]


def test_altura_grande_muestra_seis_y_salta_pagina():
    _app()
    sidebar = NavigationSidebar(_tabs(7))
    sidebar.resize(96, 720)
    sidebar._render_page()

    assert sidebar._visible_count == 6
    assert _visibles(sidebar) == [f"t{i}" for i in range(6)]
    sidebar._btn_down.click()
    assert sidebar._page_start == 6
    assert _visibles(sidebar) == ["t6"]
    assert sidebar._btn_down.isHidden() is True
    assert sidebar._btn_up.isHidden() is False


def test_select_ensure_visible_y_emite_una_vez():
    _app()
    sidebar = NavigationSidebar(_tabs(7))
    sidebar.resize(96, 600)
    sidebar._render_page()
    eventos: list[str] = []
    sidebar.view_selected.connect(eventos.append)

    sidebar.select("t6")
    assert sidebar._page_start == 5
    assert "t6" in _visibles(sidebar)
    assert _visibles(sidebar) == ["t5", "t6"]
    assert eventos == ["t6"]

    # set_current no emite.
    sidebar.set_current("t0")
    assert eventos == ["t6"]
    assert "t0" in _visibles(sidebar)


def test_flecha_abajo_funciona_con_tab_actual_seleccionado():
    _app()
    sidebar = NavigationSidebar(_tabs(7))
    sidebar.resize(96, 600)
    sidebar._render_page()
    eventos: list[str] = []
    sidebar.view_selected.connect(eventos.append)

    sidebar._buttons["t0"].click()
    assert eventos == ["t0"]
    assert _visibles(sidebar) == ["t0", "t1", "t2", "t3", "t4"]

    # Con t0 seleccionado, abajo no debe rebotar a la pagina de t0.
    sidebar._btn_down.click()
    assert sidebar._page == 1
    assert _visibles(sidebar) == ["t5", "t6"]
    assert sidebar._btn_up.isHidden() is False
    assert sidebar._btn_down.isHidden() is True

    sidebar._btn_up.click()
    assert sidebar._page == 0
    assert "t0" in _visibles(sidebar)


def test_click_en_tab_visible_no_relayout_el_sidebar(monkeypatch):
    _app()
    sidebar = NavigationSidebar(_tabs(7))
    sidebar.resize(96, 600)
    sidebar._render_page()
    llamadas: list[bool] = []
    original = sidebar._render_page

    def contar():
        llamadas.append(True)
        original()

    monkeypatch.setattr(sidebar, "_render_page", contar)
    sidebar._buttons["t2"].click()
    assert llamadas == []
    sidebar._buttons["t3"].click()
    assert llamadas == []
    # Cambiar de pagina si llama una vez.
    sidebar._btn_down.click()
    assert len(llamadas) == 1
