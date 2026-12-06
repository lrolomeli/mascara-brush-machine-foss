"""Widgets reutilizables de la HMI.

Los estilos viven en ``hmi.ui.theme``; aqui solo se declaran propiedades
semanticas para que la hoja de estilos global decida la apariencia.
"""

from __future__ import annotations

from hmi.ui.widgets.buttons import IndustrialButton
from hmi.ui.widgets.displays import ServoPositionDisplay
from hmi.ui.widgets.frames import SectionFrame
from hmi.ui.widgets.leds import SimpleLED, StatusLED
from hmi.ui.widgets.toggles import ModeToggle, ValveToggle

__all__ = [
    "IndustrialButton",
    "ModeToggle",
    "SectionFrame",
    "ServoPositionDisplay",
    "SimpleLED",
    "StatusLED",
    "ValveToggle",
]
