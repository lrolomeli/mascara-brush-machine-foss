# Arquitectura de la interfaz (PySide6)

Documento de referencia para mantener y mejorar el HMI sin romper la coherencia
visual. La regla principal: **los colores, tamanos y estados viven en un solo
lugar (`theme.py`)**; las vistas solo describen estructura y semantica.

---

## 1. Orden de capas

```
hmi/main.py ................ arranque (HiDPI + tema + composition root)
        │
        ▼
hmi/ui/ ................... Presentacion
   theme.py, icons.py, widgets.py   primitivos visuales
   views/*.py                        vistas delgadas (render(state))
   main_window.py                    shell + navegacion + wiring
        │
        ▼
hmi/logic/ ................ Dominio y mapeo (NUEVO)
   tags.py          constantes de tags
   commands.py      CommandRouter: intencion -> escritura
   view_models.py   dataclasses de estado
   presenters.py    dict crudo -> view models
   machine_mode.py  MachineModeController
   alarms.py        AlarmController
   servo_sweep.py   ServoSweepController
   encoding.py      join_dint / split_dint
        │
        ▼
hmi/comms/ ................ Modelo / transporte (sin Qt widgets)
   plc_adapter.py, modbus_worker.py
```

Reglas de dependencia:

- `ui → logic → comms` (nunca al reves).
- Las **vistas no conocen tags**: reciben view models y emiten intenciones semanticas.
- Solo `logic` conoce los nombres de tags (`tags.py`) y su traduccion (`commands.py`).
- `logic` no importa `hmi.ui.*` (no widgets).
- `theme` no importa vistas ni controladores.

Si una vista necesita un color nuevo, **no se escribe el color en la vista**:
se agrega un token o una propiedad en `theme.py`.

---

## 2. Archivos y responsabilidades

| Archivo | Responsabilidad | Que se modifica aqui |
|---|---|---|
| `hmi/main.py` | Arranque: carga config, HiDPI, tema, worker y `MainWindow`. | Politica HiDPI (`main.py:51`), `apply_theme()` (`main.py:55`), config de PLC/polling, tamano de arranque. |
| `hmi/ui/theme.py` | Fuente unica de verdad visual. | Tokens (`theme.py:13-38`), QSS global (`APP_QSS`, `theme.py:41`), helpers (`theme.py:536-545`). |
| `hmi/ui/widgets.py` | Componentes reutilizables entre vistas. | `StatusLED` (40), `SimpleLED` (78), `IndustrialButton` (105), `ModeToggle` (148), `ValveToggle` (215), `ServoPositionDisplay` (270), `SectionFrame` (298), `AlarmIcon` (319), `AlarmCard` (429), `MachineStateDisplay` (488). |
| `hmi/ui/main_window.py` | Shell, navegacion y **composition root** (crea router y controladores). | `AlarmBar`, `_build_ui`, header, sidebar, flechas, panel de controles, `_connect_signals` (wiring de controladores y vistas). |
| `hmi/logic/tags.py` | Constantes de tags + listas `SENSORS`/`OUTPUTS`/`ALARMS`. | Al agregar un tag nuevo del PLC. |
| `hmi/logic/commands.py` | `CommandRouter`: traduce intenciones a escrituras. | Al agregar un comando nuevo. |
| `hmi/logic/presenters.py` | Funciones puras `dict -> view model`. | Al agregar/renombrar tags de lectura. |
| `hmi/logic/machine_mode.py` | Modo MANUAL/AUTOMATIC, hold y gating de DEBUG. | Logica de modo. |
| `hmi/logic/alarms.py` | Alarmas activas con timestamp estable. | Nueva alarma o regla. |
| `hmi/logic/servo_sweep.py` | Maquina de estados del barrido de frecuencia. | Logica del barrido. |
| `hmi/logic/view_models.py` | `SensorItem`, `OutputItem`, `ServoStatus`, `SweepRow`, `MachineMode`. | Al cambiar el estado que consume una vista. |
| `hmi/ui/views/sensors_view.py` | Sensores en vivo (solo presentacion). | `__init__(items)` + `render(list[SensorItem])` (80). |
| `hmi/ui/views/outputs_debug_view.py` | Forzado manual de salidas. | `__init__(items)`, `render()` (81), `set_mode()` (74). |
| `hmi/ui/views/manual_view.py` | Depuracion paso a paso. | `render(paso_alambre, paso_pinza)` (52). |
| `hmi/ui/views/servo_view.py` | Control de servo por secciones. | Secciones Posicion/Jog/Velocidad, `render(ServoStatus)` (233). |
| `hmi/ui/views/servo_test_view.py` | Test de servo (pulsos/dir/enable + barrido). | 3 secciones; emite intenciones y `render(ServoTestStatus)` (383); `add_sweep_row`. |
| `hmi/ui/views/settings_view.py` | Perfil de PLC, IP/puerto, guardar y reconectar. | `_build_ui()`, `render(connected)` (153). |
| `hmi/ui/icons.py` | Iconos SVG de linea para navegacion y acciones. | `_ICONS`, `icon(name, color)` y `nav_icon(name, active)`. Incluye `play`, `stop` y `reset`. Sin dependencias externas (usa `PySide6.QtSvg`). |

---

## 3. Como se construye la ventana

`MainWindow._build_ui()` compone tres zonas:

```
┌──────────────┬─────────────────────────────────────┬──────────────────┐
│  SIDEBAR     │  HEADER (titulo + estado PLC)       │  CONTROLES       │
│  96 px       │  ───────────────────────────────    │  200 px          │
│              │  ALARM BAR (solo si hay alarmas)    │  modo            │
│  navegacion  │                                     │  INICIO / PARO   │
│  (auto-      │  QStackedWidget                     │  RESET           │
│   exclusive) │    vista activa                     │  CONTINUO/DEBUG  │
└──────────────┴─────────────────────────────────────┴──────────────────┘
```

- El **header** reemplaza los titulos que antes repetia cada vista. El titulo
  se actualiza en `_on_nav_toggled()` (`main_window.py:390`).
- La **sidebar** usa `QToolButton[variant="nav"]` de 72x72 px con icono SVG,
  etiqueta corta y `:checked` para el estado activo. Los iconos se refrescan en
  `_update_nav_icons()` (`main_window.py:403`).
- El **panel de controles** mide 200 px. INICIO/PARO son de 168x96 px y
  RESET de 168x64 px. El selector MANUAL/AUTOMATIC va en dos filas.
- Si hay mas menus de los que caben, aparecen flechas arriba/abajo y la lista
  usa `QScrollArea` (`_update_nav_arrows`, `_scroll_nav`).
- `TAB_NAMES` (`main_window.py:46`) define el orden de navegacion. **El orden
  de `self._stacked.addWidget(...)` debe coincidir exactamente** porque el
  indice se calcula con `list(self._nav_buttons.keys()).index(view_key)`.

---

## 4. Flujo de datos y reglas de actualizacion

```
ModbusWorker.data_ready(dict)
        ├── MachineModeController.update_data -> state_changed -> MainWindow
        ├── AlarmController.update_data       -> alarms_changed -> AlarmBar
        └── MainWindow._on_data
                 └── presenters.<x>_state(data) -> view.render(view_model)

ModbusWorker.connection_status(bool)
        ├── MainWindow._on_connection
        └── MachineModeController.set_connected
```

Reglas para no perder fluidez:

1. **No reconstruir widgets en cada poll.** `AlarmController` y
   `AlarmBar.update_alarms()` comparan la firma y solo actuan cuando cambia.
2. **No reaplicar estilos en cada poll.** Usar guardas de estado:
   - `ValveToggle.set_state()` y `setEnabled()` salen si no cambia nada.
   - `ModeToggle.setEnabled()` sale si no cambia nada.
   - `OutputsDebugView.set_mode()` sale si el modo es el mismo.
3. **Cambios visuales con `set_property()`**, no con `setStyleSheet()`.
   `set_property()` solo hace `unpolish/polish` cuando el valor cambia.
4. Las vistas exponen `render(view_model)`; **no leen tags**. El mapeo
   `dict -> view model` vive en `hmi/logic/presenters.py`.

---

## 5. Convencion de estilos (propiedades dinamicas)

En `theme.py` el QSS selecciona widgets por propiedades. En los archivos de UI
solo se declaran esas propiedades:

| Propiedad | Valores | Uso |
|---|---|---|
| `variant` | `primary`, `secondary`, `danger`, `warning`, `ghost`, `nav`, `segment`, `tile` | Botones. |
| `role` | `brand`, `title`, `section`, `muted`, `value`, `valueSmall`, `itemTitle`, `accent`, `success`, `warning`, `danger`, `banner`, `card`, `segmented`, `alarm`, `sensorTile`, `container` | Labels, frames y contenedores. |
| `state` | `on` / `off` (sensor), `ok` / `alarm` / `unknown` (tarjeta de alarma) | Estado visual de una tarjeta. |

Ejemplos:

```python
btn.setProperty("variant", "nav")  # QToolButton 72x72
label.setProperty("role", "muted")
card.setProperty("role", "sensorTile")
card.setProperty("state", "on")

# Cambio en tiempo de ejecucion (reaplica QSS solo si cambia):
from hmi.ui.theme import set_property
set_property(self._conn_label, "role", "success")
```

Contenedores transparentes: cualquier `QWidget` intermedio debe llevar
`role="container"` para no pintar el fondo global (`theme.py:64`).

---

## 6. Tokens y reglas visuales

Paleta actual (azul frio como unico acento):

| Token | Valor | Uso |
|---|---|---|
| `BG` | `#0b0f14` | Fondo general. |
| `SURFACE` | `#11161d` | Sidebar, panel de controles, tarjetas. |
| `SURFACE_ALT` | `#171e27` | Botones secundarios, inputs, hover. |
| `BORDER` / `BORDER_STRONG` | `#222b36` / `#2f3a48` | Bordes. |
| `TEXT` / `MUTED` | `#e6edf3` / `#8b98a8` | Texto principal / secundario. |
| `ACCENT` | `#4c8dff` | Unico acento (seleccion, foco, boton primario). |
| `SUCCESS`, `WARNING`, `DANGER` | `#22c55e`, `#f59e0b`, `#ef4444` | Solo estado semantico (LED, alarma, paro). |

Reglas:

- Sin gradientes, sin sombras, sin bordes de 3 px.
- Un solo acento; verde/rojo/ambar solo para estado.
- Radios: 10 px en tarjetas y botones, 8 px en inputs.
- Espaciado en multiplos de 4/8; margenes de contenido 24 px.
- Tipografia: Inter/Noto Sans/Segoe UI; numeros en monoespaciada.
- Iconos: SVG inline en `hmi/ui/icons.py`, renderizados con `PySide6.QtSvg`.
  No se usan archivos de recursos ni dependencias externas. Las acciones usan
  `play`, `stop` y `reset` a la izquierda del texto.

### Objetivos tactiles

| Elemento | Minimo |
|---|---|
| Boton primario (INICIO/PARO) | 96 px |
| Boton secundario (RESET/PASO) | 64 px |
| Nav (tile cuadrado) / segmento de modo | 72 px / 56 px |
| Tarjeta/toggle de salida | 64 px |
| Checkbox | 40 px (indicador 22 px) |
| Slider | 48 px de alto, handle 28 px |

---

## 7. Guia rapida: donde tocar segun el cambio

| Quiero... | Modificar |
|---|---|
| Cambiar colores o radios | `hmi/ui/theme.py` (tokens y `APP_QSS`). |
| Cambiar tamano/estilo de un boton | `IndustrialButton` en `widgets.py` + selector `[variant=...]` en `theme.py`. |
| Agregar una pantalla | Crear `views/mi_view.py`, importarla en `main_window.py`, agregarla a `TAB_NAMES` y al `QStackedWidget` **en el mismo orden**. |
| Agregar un widget reutilizable | `widgets.py`; usar propiedades, nunca colores literales. |
| Agregar una alarma | `_on_data()` en `main_window.py` y la lista de `AlarmBar`. |
| Agregar un dato del PLC | Perfil JSON + `update_data()` de la vista correspondiente. |
| Cambiar el panel de controles | `_build_controls_panel()` (`main_window.py:330`). |
| Cambiar el header | `_build_header()` (`main_window.py:194`). |
| Cambiar la navegacion | `TAB_NAMES` (`main_window.py:46`), `NAV_LABELS` (57) y `_build_sidebar()` (216). |

---

## 8. Estado actual y pendientes

Hecho en esta iteracion:

- Tema centralizado con azul frio (`#4c8dff`) como unico acento.
- Estilo Fusion + HiDPI + fuente unica.
- Shell con header, sidebar de 96 px (tiles 72x72) y panel de controles de 200 px.
- Navegacion con scroll y flechas arriba/abajo que aparecen solo si hay overflow.
- Botones grandes (64/96 px) con icono a la izquierda y tarjetas de sensores/salidas.
- Eliminacion de estilos inline en las vistas activas.
- Eliminacion de reconstruccion de alarmas y reaplicacion de QSS en cada poll.
- Corregidos tamanos verticales de `SectionFrame`/`ServoPositionDisplay`
  (`Maximum`) y alineacion superior de las secciones.
- Refactor por capas: `hmi/logic/` (tags, commands, presenters, controladores)
  y vistas delgadas con `render(view_model)`; se eliminaron `auto_view.py` y
  `debug_view.py` (codigo muerto).

Pendientes sugeridos:

1. Revisar el layout vertical de Servo/Test Servo en 1280x720 (hoy pensado
   para 1920x1080).
2. Revisar contraste de `ACCENT` sobre texto blanco en botones primarios.
3. Evaluar un modo claro usando los mismos tokens (no implementado).
4. Anadir capturas de referencia en `docs/ui/` para comparar cambios visuales.

---

## 9. Verificacion

```bash
# 1. Compilacion
.venv/bin/python -m compileall -q hmi

# 2. Smoke test sin pantalla (crea MainWindow y renderiza todas las vistas)
QT_QPA_PLATFORM=offscreen .venv/bin/python - <<'PY'
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from hmi.ui.theme import apply_theme
from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile
from hmi.comms.modbus_worker import ModbusWorker
from hmi.ui.main_window import MainWindow

app = QApplication(sys.argv)
apply_theme(app)
p = Path("config/plc_profiles/generic_kinco.json")
adapter = ModbusTCPAdapter(profile=PLCProfile.from_json(p), host="127.0.0.1",
                           port=502, unit_id=1, timeout=0.5)
worker = ModbusWorker(adapter=adapter, poll_interval_ms=1000)
win = MainWindow(worker, profile_name="generic_kinco")
win.resize(1920, 1080)
win.show()
app.processEvents()
for key in ("sensors", "outputs", "manual", "servo", "servo_test", "settings"):
    win._nav_buttons[key].setChecked(True)
    app.processEvents()
    win.grab().save(f"/tmp/hmi_{key}.png")
print("smoke ok")
PY

# 3. Tests existentes
.venv/bin/python -m pytest -q
```
