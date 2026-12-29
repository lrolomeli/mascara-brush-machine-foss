# Arquitectura de la interfaz (PySide6)

Documento de referencia para mantener y mejorar el HMI sin romper la coherencia
visual. La regla principal: **los colores, tamanos y estados viven en un solo
lugar (`hmi/ui/theme/`)**; las vistas solo describen estructura y semantica.

---

## 1. Orden de capas

```
hmi/main.py ................ arranque (valida maquina<->perfil, HiDPI + tema)
        │
        ▼
hmi/ui/ ................... Presentacion
   theme/                           tokens + QSS
   widgets/                         primitivos visuales
   views/*.py                       vistas delgadas (render(state))
   registry.py                      TabSpec + fabricas de vistas
   main_window.py                   shell delgado + wiring
        │
        ▼
hmi/logic/ ................ Dominio y mapeo
   tags.py          constantes de tags
   machine.py       MachineModel + validacion + reglas antichoque
   safety.py        Evaluador puro de reglas antichoque
   commands.py      CommandRouter: intencion -> escritura
   view_models.py   dataclasses de estado
   presenters.py    dict crudo -> view models
   machine_mode.py  MachineModeController
   alarms.py        AlarmController
   encoding.py      join_dint / split_dint
        │
        ▼
hmi/comms/ ................ Modelo / transporte (sin Qt widgets)
   plc_adapter/ (profile, base, modbus_tcp), modbus_worker.py
```

Reglas de dependencia:

- `ui → logic → comms` (nunca al reves).
- Las **vistas no conocen tags**: reciben view models y emiten intenciones semanticas.
- Solo `logic` conoce los nombres de tags (`tags.py`) y su traduccion (`commands.py`).
- `logic` no importa `hmi.ui.*` (no widgets).
- `theme` no importa vistas ni controladores.

Si una vista necesita un color nuevo, **no se escribe el color en la vista**:
se agrega un token o una propiedad en `hmi/ui/theme/`.

---

## 2. Archivos y responsabilidades

| Archivo | Responsabilidad | Que se modifica aqui |
|---|---|---|
| `hmi/main.py` | Arranque: carga config, maquina y perfil, valida, HiDPI, tema, worker y `MainWindow`. | Politica HiDPI, `apply_theme()`, config de PLC/polling, validacion maquina↔perfil. |
| `hmi/ui/theme/` | Fuente unica de verdad visual. | `tokens.py` (colores/tipografia), `qss.py` (`APP_QSS`), helpers `set_property`/`repolish`. |
| `hmi/ui/widgets/` | Componentes reutilizables entre vistas. | `leds.py`, `buttons.py`, `toggles.py`, `frames.py`, `displays.py`. Import publico desde `hmi.ui.widgets`. |
| `hmi/ui/registry.py` | **Registro de pestañas**: `TabSpec`, capacidades y fabricas de vistas. Primera pestaña: Trabajo. | Al agregar/quitar una pestaña o una capacidad. |
| `hmi/ui/navigation.py` | Sidebar paginada: 5-6 pestañas visibles según altura, flechas fijas arriba/abajo solo si hay pestañas ocultas y salto de página completo. | Al cambiar el comportamiento de la navegacion. |
| `hmi/ui/controls_panel.py` | Panel derecho de controles: solo PARO y RESET. | Al cambiar los controles globales. |
| `hmi/ui/alarm_bar.py` | Barra de alarmas. | Formato y comportamiento de alarmas. |
| `hmi/ui/main_window.py` | Shell delgado + composition root. | Wiring de señales y configuracion de conexion. |
| `hmi/logic/tags.py` | Constantes de tags usadas por el codigo. | Al agregar un tag nuevo del PLC. |
| `hmi/logic/machine.py` | Modelo de maquina (`MachineModel`) y validacion contra el perfil. | Sensores, salidas, alarmas, pestañas y capacidades. |
| `hmi/logic/commands.py` | `CommandRouter`: traduce intenciones a escrituras. | Al agregar un comando nuevo. |
| `hmi/logic/presenters.py` | Funciones puras `dict -> view model`. | Al agregar/renombrar tags de lectura. |
| `hmi/logic/machine_mode.py` | Modo MANUAL/AUTOMATIC y estado de depuracion. | Logica de modo. |
| `hmi/logic/alarms.py` | Alarmas activas con timestamp estable. | Nueva alarma o regla. |
| `hmi/logic/view_models.py` | `SensorItem`, `OutputItem`, `ServoStatus`, `MachineMode`. | Al cambiar el estado que consume una vista. |
| `hmi/ui/views/sensors_view.py` | Sensores en vivo (solo presentacion). | `__init__(items)` + `render(list[SensorItem])` (80). |
| `hmi/ui/views/work_view.py` | Trabajo: ciclos automáticos. | `CICLO CONTINUO` / `UN SOLO CICLO`, estado breve y paso actual; `render(StepsState)` y `apply_mode(MachineMode, pending=...)`. |
| `hmi/ui/views/debug_view.py` | Depuración: mini-rutinas paso a paso. | `PASO ADELANTE`, `PASO ATRÁS`, `IR AL PASO` (combo de `MachineModel.mini_routines`); `render(StepsState)` y `apply_mode(MachineMode, pending=...)`. |
| `hmi/ui/views/outputs_debug_view.py` | Válvulas: control manual con PIN y reglas antichoque. | `set_access(is_manual, authorized, pending=...)`, confirmación al activar, `render()`. La entrada/salida del manual se decide en `MainWindow` al navegar. |
| `hmi/ui/views/servo_test_view.py` | Servo (pulsos/dir/enable). | Una pagina; emite intenciones y `render(ServoTestStatus)`. |
| `hmi/ui/views/diagnostics_view.py` | Lector Modbus VW/VD/Q/I, presets, AUTO y pausa del polling. | `read_requested`, `pause_requested`, `render_raw(results)`. |
| `hmi/ui/views/settings_view.py` | Perfil de PLC, IP/puerto, guardar y reconectar. | `_build_ui()`, `render(connected)`. |
| `config/machines/ma1.json` | Composicion visible de la maquina. | Sensores, salidas, alarmas, pestañas, capacidades y presets. |
| `config/plc_profiles/generic_kinco.json` | Mapa simbolico -> Modbus. | Direcciones y tipos de tag. |
| `hmi/ui/icons.py` | Iconos SVG de linea para navegacion y acciones. | `_ICONS`, `icon(name, color)` y `nav_icon(name, active)`. Incluye `play`, `stop` y `reset`. Sin dependencias externas (usa `PySide6.QtSvg`). |

---

## 3. Como se construye la ventana

`MainWindow._build_ui()` compone tres zonas:

```
┌──────────────┬─────────────────────────────────────┬──────────────────┐
│  SIDEBAR     │  HEADER (titulo + estado PLC)       │  CONTROLES       │
│  96 px       │  ───────────────────────────────    │  200 px          │
│              │  ALARM BAR (solo si hay alarmas)    │  PARO            │
│  navegacion  │                                     │  RESET           │
│  (auto-      │  QStackedWidget                     │                  │
│   exclusive) │    vista activa                     │                  │
└──────────────┴─────────────────────────────────────┴──────────────────┘
```

- El **header** muestra el titulo de la pestana activa; se actualiza en
  `MainWindow._on_view_selected()`.
- La **sidebar** (`hmi/ui/navigation.py`) usa `QToolButton[variant="nav"]` con
  icono SVG, etiqueta corta y `:checked` para el estado activo. Pagina de 5 a 6
  pestañas según la altura (altura de tile 60-96 px), mantiene slots fijos para
  flechas arriba/abajo (visibles solo si hay pestañas ocultas en esa dirección)
  y al pulsar una flecha pasa a la página siguiente/anterior sin solaparse (las pestañas de la página anterior desaparecen).
- El **panel de controles** (`hmi/ui/controls_panel.py`) mide 200 px y solo
  tiene PARO (168x96) y RESET (168x64). No hay modos visibles ni selector.
- La primera pestaña es **Trabajo**. **Depuración** y **Válvulas** cambian el
  comportamiento por debajo al entrar/salir; para entrar en Depuración,
  Válvulas o Servo se exige RESET (aviso y no se cambia de vista).
- Entrar en **Válvulas** pide confirmación de RESET + PIN de operario (por
  defecto `0000`; se cambia con `--set-pin`); salir apaga forzados y vuelve a
  automático. `Sensores`, `Diagnóstico` y `Configuración` se abren siempre.
- Sin PLC conectado la navegación es libre (modo consulta) sin PIN ni RESET;
  `WorkView`, `DebugView`, `OutputsDebugView`, `ServoTestView` y el panel de
  controles quedan deshabilitados; `Configuración` sigue activa.
- Si hay mas menus de los que caben, aparecen flechas arriba/abajo y la lista
  salta por páginas completas; nunca se corta una pestaña a medias.
- `hmi/ui/registry.py` define el orden y las pestanas visibles. Ya no hay
  indices manuales: `MainWindow` cambia de vista con
  `self._stacked.setCurrentWidget(widget)`.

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

`ModbusWorker` es un puente `QObject` sobre `hmi/core` (`MachineRuntime`): ya no
posee el hilo. Los eventos llegan del actor Modbus y se reemiten como señales Qt
en el hilo grafico. Con `runtime=` comparte el mismo enlace con la API web.

Reglas para no perder fluidez:

1. **No reconstruir widgets en cada poll.** `AlarmController` y
   `AlarmBar.update_alarms()` comparan la firma y solo actuan cuando cambia.
2. **No reaplicar estilos en cada poll.** Usar guardas de estado:
   - `ValveToggle.set_state()` y `setEnabled()` salen si no cambia nada.
   - `OutputsDebugView.set_access()` sale si el estado es el mismo.
3. **Cambios visuales con `set_property()`**, no con `setStyleSheet()`.
   `set_property()` solo hace `unpolish/polish` cuando el valor cambia.
4. Las vistas exponen `render(view_model)`; **no leen tags**. El mapeo
   `dict -> view model` vive en `hmi/logic/presenters.py`.

---

## 5. Convencion de estilos (propiedades dinamicas)

En `theme/qss.py` el QSS selecciona widgets por propiedades. En los archivos de UI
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
`role="container"` para no pintar el fondo global (`theme/qss.py`).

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
| Nav (tile cuadrado) | 72 px |
| Tarjeta/toggle de salida | 64 px |
| Checkbox | 40 px (indicador 22 px) |
| Slider | 48 px de alto, handle 28 px |

---

## 7. Guia rapida: donde tocar segun el cambio

| Quiero... | Modificar |
|---|---|
| Cambiar colores o radios | `hmi/ui/theme/tokens.py` y `hmi/ui/theme/qss.py`. |
| Cambiar tamano/estilo de un boton | `hmi/ui/widgets/buttons.py` + selector `[variant=...]` en `theme/qss.py`. |
| Agregar una pantalla | Crear `views/mi_view.py`, registrar un `TabSpec` en `registry.py` y añadir la key a `config/machines/ma1.json`. |
| Agregar un widget reutilizable | `hmi/ui/widgets/`; usar propiedades, nunca colores literales. |
| Agregar una alarma | `config/machines/ma1.json` (`alarms`) + tag en el perfil PLC. |
| Agregar un sensor o salida | `config/machines/ma1.json` + tags en el perfil PLC. |
| Cambiar el panel de controles | `hmi/ui/controls_panel.py`. |
| Cambiar el header | `_build_header()` en `main_window.py`. |
| Cambiar la navegacion | `hmi/ui/navigation.py` y el orden de `TAB_SPECS` en `registry.py`. |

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
- Refactor por capas: `hmi/logic/` (tags, machine, commands, presenters,
  controladores) y vistas delgadas con `render(view_model)`; se eliminaron
  `auto_view.py`, `debug_view.py` y widgets sin uso.
- Modelo de maquina en `config/machines/ma1.json` con validacion contra el
  perfil PLC al arrancar.
- Registro de pestanas (`hmi/ui/registry.py`): añadir una vista ya no obliga a
  tocar indices ni el orden del `QStackedWidget`.
- Shell dividido en `navigation.py`, `controls_panel.py`, `alarm_bar.py` y
  `main_window.py` (<= ~300 lineas).
- `widgets.py` y `theme.py` partidos en paquetes; `plc_adapter.py` partido en
  `profile.py`, `base.py` y `modbus_tcp.py`.

Pendientes sugeridos:

1. [x] Layout revisado a 1280x720 (150%): scroll central y sin desbordes.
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
from hmi.logic.machine import MachineModel
from hmi.ui.main_window import MainWindow

app = QApplication(sys.argv)
apply_theme(app)
p = Path("config/plc_profiles/generic_kinco.json")
machine = MachineModel.from_json(Path("config/machines/ma1.json"))
adapter = ModbusTCPAdapter(profile=PLCProfile.from_json(p), host="127.0.0.1",
                           port=502, unit_id=1, timeout=0.5)
worker = ModbusWorker(adapter=adapter, poll_interval_ms=1000)
win = MainWindow(worker, profile_name="generic_kinco", machine=machine)
win.resize(1920, 1080)
win.show()
app.processEvents()
for key in ("sensors", "outputs", "manual", "servo", "settings"):
    win._nav_buttons[key].setChecked(True)
    app.processEvents()
    win.grab().save(f"/tmp/hmi_{key}.png")
print("smoke ok")
PY

# 3. Tests existentes
.venv/bin/python -m pytest -q
```
