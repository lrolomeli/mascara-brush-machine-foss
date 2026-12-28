"""Iconos de linea para la navegacion.

SVG inline renderizado con QtSvg (incluido en PySide6). No agrega
dependencias externas ni archivos de recursos.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from hmi.ui import theme

_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
    'fill="none" stroke="{color}" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
)

_ICONS = {
    "work": (
        '<rect x="4" y="4" width="16" height="16" rx="2"/>'
        '<path d="M10 8.5l6 3.5-6 3.5V8.5z"/>'
    ),
    "debug": (
        '<path d="M5 7h9M18 7h1M5 12h4M13 12h6M5 17h11M20 17h-1"/>'
        '<circle cx="16" cy="7" r="2"/>'
        '<circle cx="11" cy="12" r="2"/>'
        '<circle cx="18" cy="17" r="2"/>'
    ),
    "dashboard": (
        '<rect x="4" y="4" width="6" height="6" rx="1"/>'
        '<rect x="14" y="4" width="6" height="6" rx="1"/>'
        '<rect x="4" y="14" width="6" height="6" rx="1"/>'
        '<rect x="14" y="14" width="6" height="6" rx="1"/>'
    ),
    "sensors": (
        '<circle cx="12" cy="12" r="2.6"/>'
        '<path d="M12 4.5a7.5 7.5 0 0 1 7.5 7.5"/>'
        '<path d="M12 1.5a10.5 10.5 0 0 1 10.5 10.5"/>'
        '<path d="M8.5 15.5A7.5 7.5 0 0 1 4.5 12"/>'
    ),
    "outputs": (
        '<rect x="3" y="7" width="18" height="10" rx="5"/>'
        '<circle cx="8" cy="12" r="2.5"/>'
    ),
    "manual": (
        '<path d="M4 20h4v-4h4v-4h4V8h4"/>'
        '<path d="M15 10l3-3 3 3"/>'
    ),
    "servo": (
        '<circle cx="12" cy="12" r="3.4"/>'
        '<path d="M12 3v2.6M12 18.4V21M3 12h2.6M18.4 12H21"/>'
        '<path d="M5.6 5.6l1.9 1.9M16.5 16.5l1.9 1.9"/>'
        '<path d="M18.4 5.6l-1.9 1.9M7.5 16.5l-1.9 1.9"/>'
    ),
    "diagnostics": (
        '<circle cx="10" cy="10" r="5.5"/>'
        '<path d="M14.2 14.2L20 20"/>'
        '<path d="M7 10h2l1-2 1.5 4 1-2H15"/>'
    ),
    "settings": (
        '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/>'
        '<circle cx="16" cy="7" r="2"/>'
        '<circle cx="8" cy="17" r="2"/>'
    ),
    "chevron_up": '<path d="M6 14l6-6 6 6"/>',
    "chevron_down": '<path d="M6 10l6 6 6-6"/>',
    "play": '<path d="M8 5l11 7-11 7V5z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "reset": (
        '<path d="M3 12a9 9 0 1 0 3-6.7"/>'
        '<path d="M3 4v5h5"/>'
    ),
}


@lru_cache(maxsize=None)
def _render(name: str, color: str, size: int) -> QPixmap:
    body = _ICONS[name]
    svg = _SVG_TEMPLATE.format(color=color, body=body)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))

    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()

    pixmap.setDevicePixelRatio(scale)
    return pixmap


def icon(name: str, color: str, size: int = 22,
         disabled_color: str | None = None) -> QIcon:
    qicon = QIcon(_render(name, color, size))
    if disabled_color is not None:
        qicon.addPixmap(_render(name, disabled_color, size),
                        QIcon.Mode.Disabled, QIcon.State.Off)
    return qicon


def nav_icon(name: str, active: bool = False, size: int = 22) -> QIcon:
    color = theme.ACCENT if active else theme.MUTED
    return icon(name, color, size)
