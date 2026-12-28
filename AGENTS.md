# AGENTS.md — Guía del proyecto para agentes

Lee este documento al inicio de la sesión. Contiene todo el contexto necesario
sobre el proyecto HMI industrial y **qué archivo modificar según la tarea**,
para no tener que revisar todo el source. La arquitectura detallada está en
[`docs/arquitectura.md`](docs/arquitectura.md).

---

## 0. Reglas duras

1. **`hmi/core/` no importa Qt** (`PySide6`/`PyQt`). Lo verifica
   `tests/test_core_no_qt.py`; el núcleo debe correr headless (web, CLI, CI).
2. **Un solo dueño del PLC.** Todo el tráfico Modbus pasa por
   `hmi/core/runtime.py` → `ModbusActor`. `hmi/core/instance_lock.py` impide
   dos procesos: el HMI y el servicio web son excluyentes (si el HMI corre, la
   web ya va dentro de él).
3. **Nombres simbólicos, nunca direcciones Modbus en el código.**
4. **La seguridad se valida en el servidor** (`MachineService`); deshabilitar
   un botón en HTML no es una regla.
5. **Idioma**: comentarios, documentación y mensajes en **español**.
6. **No toques `hmi/comms/plc_adapter/`** salvo que cambie el protocolo de
   comunicación.
7. **`plc/ma1_main.il` es el programa de trabajo** (CRLF); no mantener ST
   legacy.
8. **`config/app_config.json` es la plantilla versionada**: sin IP de simulador
   ni secretos. Para la máquina usa `config/app_config.local.json` (gitignored).
9. **La recolección de datos es opcional y no puede bloquear al PLC.** El
   colector solo encola en `hmi/db`; si la base falla se desactiva sola.
   `data/` no se versiona (`telemetry.enabled` por defecto `false`).

---

## 1. Qué es este proyecto

HMI industrial **PLC-agnóstico** en Python (PySide6 + pymodbus) para el control
de una **cepilladora / máscara brush ("Ma1")**. Se comunica con el PLC por
**Modbus TCP**; el mapeo de variables es **configurable por perfil JSON**, así
que cambiar de PLC no requiere tocar código.

El PLC ejecuta una rutina en **IL (KincoBuilder)** con 2 máquinas de estado
paralelas (rama Alambre y rama Pinza), sincronizadas, y un **multiplexor
Auto/Manual** (`SEL(MANUAL, Auto_*, CMD_*)`) para forzar salidas desde el HMI.
El servomotor es un **módulo independiente** que se puede controlar en cualquier
momento, incluso con la rutina en marcha.

Además del HMI Qt, existe un **núcleo headless** (`hmi/core/`, sin Qt) y una
**interfaz web** (FastAPI + WebSocket, `hmi/api/` + `hmi/web/`) para control y
supervisión desde móvil/tablet, con mando único por PIN.

- PLC objetivo: **Kinco K615S-16DT + 3x K621-16DX + 3x K622S-16DT** (IL +
  Modbus TCP).
- Perfil activo: `generic_kinco`.
- Idioma del código/comentarios: **español** (mantener esa convención).
- Python 3.10+, `PySide6>=6.6`, `pymodbus>=3.10`, `fastapi` y `uvicorn`
  (ver `requirements.txt`).

---

## 2. Mapa de archivos

| Ruta | Responsabilidad |
|------|-----------------|
| `hmi/main.py` | Punto de entrada. Carga y valida maquina+perfil, crea `MachineRuntime` + `ModbusWorker` + `MainWindow`, toma el **cerrojo de instancia unica** y arranca la **web embebida** (si `web.enabled`). Conecta automaticamente. |
| `hmi/core/` | **Nucleo sin Qt** (prohibido importar PySide6; hay test). `poller.py` (actor Modbus, unico dueno del adapter), `runtime.py` (`MachineRuntime`), `state.py` (`MachineState`: modo/pasos/alarmas/JSON), `lease.py` (mando unico + preempcion del panel), `service.py` (`MachineService`: validacion de comandos), `instance_lock.py` (un solo proceso dueno del PLC), `events.py`, `__main__.py` (consola headless). |
| `hmi/api/` | **API web**: `app.py` (REST + WebSocket + estaticos), `auth.py` (PIN PBKDF2, sesion HMAC, bloqueo por IP), `server.py` (`EmbeddedServer` para el HMI), `__main__.py` (servicio headless). |
| `hmi/db/` | **Persistencia opcional sin Qt**: `schema.sql`, `store.py` (SQLite WAL + hilo escritor), `collector.py` (eventos/ciclos/telemetria desde el bus), `retention.py`, `export.py`, `setup.py` (`build_telemetry`). Se activa con `telemetry.enabled`. |
| `hmi/diag_log.py` | **Log de texto del diagnostico** en `data/logs/diagnostics.log` (rotacion). Se suscribe a `EVENT_RAW`; modos `changes`/`all`/`off` y captura forzada desde la pestana. |
| `hmi/web/static/` | Interfaz web sin build: `index.html`, `style.css` (tokens replicados de `theme/tokens.py`, con test de paridad) y `app.js` (WebSocket + comandos). |
| `hmi/app_config.py` | Carga/guardado de la config efectiva: `app_config.json` + override `app_config.local.json` (merge recursivo). `save_app_config` escribe siempre en el local y de forma atomica. |
| `hmi/comms/plc_adapter/` | Paquete Modbus: `profile.py` (`TagInfo`, `PLCProfile`, validacion), `base.py` (`PLCAdapter` ABC), `modbus_tcp.py` (`ModbusTCPAdapter`, lectura en batch por chunks, escritura por tag). Import publico: `from hmi.comms.plc_adapter import ...`. |
| `hmi/comms/modbus_worker.py` | **Puente Qt sobre el nucleo** (`QObject`). Mantiene la API historica (`data_ready`, `connection_status`, `error_occurred`, `raw_data_ready`, `paused_changed`, `enqueue_write`, `enqueue_raw_read`, `set_paused`, `configure`, `load_new_profile`, `isRunning/start/stop`) pero delega en `MachineRuntime`. Acepta `runtime=` para compartirlo con la API. |
| `hmi/ui/theme/` | **Fuente unica de verdad visual**: `tokens.py` (colores/tipografia), `qss.py` (`APP_QSS`) y helpers `set_property`/`repolish`. No se escriben colores literales en vistas. |
| `hmi/logic/*.py` | **Dominio y mapeo**: `tags.py` (constantes de tags), `machine.py` (`MachineModel`, validacion maquina↔perfil e `interlocks`), `safety.py` (evaluador antichoque), `commands.py` (`CommandRouter`), `presenters.py` (dict→view model), `machine_mode.py`, `alarms.py`, `diagnostics.py`, `view_models.py`, `encoding.py`. Las vistas no conocen tags. |
| `hmi/ui/main_window.py` | Ventana principal delgada (shell + composition root). Crea `CommandRouter` y controladores, construye las vistas desde el registro y hace el wiring de señales. |
| `hmi/ui/registry.py` | **Registro de pestañas**: `TabSpec` (key, titulo, icono, fabrica, capacidades) y `build_views()`. Añadir una pestaña = crear la vista y registrar un `TabSpec`. |
| `hmi/ui/navigation.py` | Sidebar de navegacion (tiles 72x72, scroll y flechas). |
| `hmi/ui/controls_panel.py` | Panel derecho de controles: solo PARO y RESET. |
| `hmi/ui/alarm_bar.py` | Barra de alarmas con timestamps y boton Limpiar. |
| `hmi/ui/icons.py` | Iconos SVG de linea para la navegacion (`nav_icon`); usa `PySide6.QtSvg`, sin dependencias externas. |
| `hmi/ui/widgets/` | Paquete de componentes reutilizables: `leds.py`, `buttons.py`, `toggles.py`, `frames.py`, `displays.py`. Import publico: `from hmi.ui.widgets import ...`. Solo declaran propiedades (`variant`, `role`, `state`); el estilo vive en `hmi/ui/theme/`. |
| `hmi/ui/views/*.py` | Una clase por pestaña (solo presentacion): `work_view`, `debug_view`, `outputs_debug_view`, `sensors_view`, `servo_test_view`, `diagnostics_view`, `settings_view`. Exponen `render(view_model)` y emiten intenciones. |
| `config/app_config.json` | Plantilla versionada: `machine` activa, IP/puerto/`unit_id`/`timeout_ms`/`reconnect_ms`, `plc.profile`, polling (`interval_ms` critico / `display_ms` visualizacion), `web` (enabled/bind/port), `control` (lease, limites del servo, arranque remoto), `auth` (sin secretos), `telemetry` (recoleccion SQLite) y `diagnostics_log` (texto). |
| `config/app_config.local.json` | Override por máquina (gitignored): lo escribe `install.sh` con la IP del PLC y la UI al guardar. Tiene prioridad sobre el base. |
| `config/machines/ma1.json` | **Modelo de maquina**: perfil PLC por defecto, capacidades, pestañas, sensores, salidas, alarmas y presets de diagnostico. Cambiar estos elementos no requiere tocar Python. |
| `config/plc_profiles/generic_kinco.json` | **Perfil por defecto** (118 tags): mapeo simbólico→Modbus real. Comandos HMI en holding; servo en `135..161`; pasos en `300/301`. |
| `plc/ma1_main.il` | **Programa de trabajo por etapas** (IL, CRLF): servo + entradas + forzado manual; sección ETAPAS para crecer. |
| `plc/README.md` | Guía del programa por etapas, carga en KincoBuilder y cómo añadir etapas. |
| `plc/referencia/` | Programas de referencia (completo, test_servo, test_io, PTO, Delta) con README por carpeta. |
| `plc/legacy/` | Programas antiguos (`generic_main_il`, `generic_main_st`) conservados solo como referencia historica. **No usar en produccion ni mantener.** |
| `docs/README.md` | Indice de documentacion por audiencia. |
| `docs/ma1_flujo.md` | **Referencia humana del programa completo**: diagramas Mermaid, pseudocódigo, mapas I/O y `%V`. |
| `docs/arquitectura.md` | Capas, flujo de datos y puntos de extension. |
| `docs/diagnostico.md` | **Lector de diagnostico**: VW/VD/Q/I, presets, pausa del polling y limitacion de `%M`. |
| `tests/run_simulator.py` + `run_simulator.sh` | Simulador Modbus TCP con datos de demo (para probar sin PLC físico). |
| `tests/run_all.sh` | Bateria de pruebas offline (pytest + scripts), usada tambien en CI. |
| `tests/test_smoke.py` | Smoke tests: cargan todos los perfiles y arrancan la ventana en `offscreen`. |
| `tests/test_core_*.py`, `tests/test_api.py`, `tests/test_web_tokens.py` | Nucleo sin Qt (actor, estado, lease, servicio, cerrojo), API REST/WS, servidor embebido y paridad de tokens CSS. |
| `tests/test_adapter.py` | Test de escritura/lectura del adapter contra un simulador interno. |
| `plc/referencia/test_io/test_io.il` | Programa PLC **minimo de prueba** (HMI<->PLC<->I/O fisica). CRLF. |
| `plc/referencia/test_servo/test_servo.il` | Programa PLC de **servo** (pulsos/dir/enable, AXIS 0). CRLF. |
| `tests/test_io_hardware.py` | Prueba contra PLC fisico: `--hmi-to-plc`, `--plc-to-hmi`, `--scan`. |
| `tests/test_servo_hardware.py` | Prueba de servo + descubrimiento M/V (`--scan`, `--enable`, `--move`, `--jog`). |
| `hmi/ui/views/servo_test_view.py` | Pestana **"Servo"** (comandos y parametros en `%V`). Una sola pagina: estado, ENABLE/STOP/HOME/RESET, movimiento relativo por pulsos (ajuste fino +-1/+-10/+-100 y grueso +-1000) y MAXF 5000-30000. |
| `config/plc_profiles/test_kinco.json` | Perfil minimo **solo para pruebas fisicas** (no produccion). |
| `docs/pruebas_plc_fisico.md` | Guia paso a paso de pruebas con el K615S-16DT. |
| `docs/banco_io.md` | **Banco de pruebas**: inventario de sensores/valvulas, reglas antichoque, tablas de pasos, cruce de subrutinas y bitacora. |
| `docs/plc/minirrutinas.md` | **Mini-rutinas y ciclo continuo**: agrupacion de fases, sensores, armado en depuracion y plantilla para anadir nuevas. |
| `docs/kinco/memoria-retencion-y-backup.md` | Retencion (RAM/bateria) y backup permanente E²PROM. |
| `docs/modbus_generic_map.md` | **Mapa completo** de nombres simbólicos ↔ direcciones Modbus + secuencia. |
| `docs/maquina_referencia.md` | Referencia de diseño/depuración: I/O real, tablas de pasos, forzado manual. |
| `docs/requirements.md` | Requisitos de hardware y modos de operación. |
| `docs/ui_arquitectura.md` | **Arquitectura de la UI**: capas, archivos, tokens, propiedades dinamicas, tamanos tactiles, guia de cambios y pendientes. |
| `run_hmi.sh`, `run_simulator.sh` | Scripts de lanzamiento (crean `.venv` e instalan dependecias si falta). |
| `run_web.sh` | Arranca el servicio web headless (API + SPA sin Qt). |
| `AGENTS.md` | Instrucciones duras para agentes (reglas, mapa de capas, comandos y trampas). |
| `opencode.json` | Config de OpenCode: instrucciones adicionales (`docs/arquitectura.md`). |
| `.opencode/agents/` | Subagentes: `tests` (batería y diagnóstico), `plc` (revisión IL/Modbus), `web` (núcleo/API/SPA). |

### 2 bis. Qué tocar según la tarea

| Tarea | Ficheros |
|---|---|
| Nuevo tag / dirección Modbus | `config/plc_profiles/<perfil>.json` |
| Nuevo sensor/salida/alarma visible | `config/machines/<maquina>.json` (aparece solo en HMI y web) |
| Nueva regla/comando de mando | `hmi/core/service.py` + `tests/test_core_service.py` |
| Nueva acción en la web | `hmi/core/service.py`, `hmi/api/app.py` (si aplica), `hmi/web/static/` |
| Nueva pestaña del HMI Qt | `hmi/ui/views/` + `TabSpec` en `hmi/ui/registry.py` |
| Nuevo campo en el estado | `hmi/core/state.py` (`MachineSnapshot.to_dict`) + `app.js` |
| Nueva tabla/campo de datos | `hmi/db/schema.sql` + `hmi/db/store.py` + `hmi/db/collector.py` |
| Log de diagnóstico | `hmi/diag_log.py` + `hmi/ui/views/diagnostics_view.py` |
| Cambio de protocolo PLC | `hmi/comms/plc_adapter/` (implementación de `PLCAdapter`) |
| Lógica de PLC / secuencia | `plc/ma1_main.il` + `docs/ma1_flujo.md` |

---

## 3. Estructura de la Interfaz

### Layout Principal

```
┌──────────┬────────────────────────────────────┬────────────┐
│ SIDEBAR  │ HEADER (titulo + estado PLC)       │ CONTROLS   │
│ 96 px    │────────────────────────────────────│ 200 px     │
│  (NAV)   │ ALARM BAR (solo con alarmas)       │  PANEL     │
│          │────────────────────────────────────│            │
│          │          PESTANA ACTIVA            │            │
│          │          (MAIN CONTENT)            │            │
└──────────┴────────────────────────────────────┴────────────┘
```

La navegacion usa tiles cuadrados de 72x72 px (icono + etiqueta corta).
Si hay mas menus de los que caben, aparecen flechas arriba/abajo.

Ver `docs/ui_arquitectura.md` para el detalle de capas y estilos.

### Panel de Controles (derecha)

```
┌─────────────────────┐
│     CONTROLES        │
│  ─────────────────── │
│       PARO           │  ← 96px altura, ROJO con icono
│       RESET          │  ← 64px altura, gris con icono
└─────────────────────┘
```

No hay modos visibles ni selector: la vista activa define el comportamiento por
debajo. La cabecera solo muestra titulo, LED y estado del PLC.

```
Cabecera: [Titulo]                                  [LED] [PLC EN LINEA]
```

### Pestañas de Navegación

| Pestaña | View | Descripción |
|---------|------|-------------|
| Trabajo | `work_view` | Pantalla inicial: `CICLO CONTINUO` (repite sin pausa) o `UN SOLO CICLO`; estado breve y paso actual |
| Depuración | `debug_view` | Paso a paso por mini-rutinas completas: `PASO ADELANTE`, `PASO ATRÁS`, `IR AL PASO`; entra solo en RESET |
| Válvulas | `outputs_debug_view` | Unico acceso al control manual: confirmacion de RESET + PIN, forzado con confirmacion, LED real, APAGAR TODO y reglas antichoque; al salir apaga forzados |
| Sensores | `sensors_view` | Sensores en vivo en tarjetas con LED y nombre |
| Servo | `servo_test_view` | Estado, ENABLE/STOP/HOME/RESET, pulsos relativos ± dirección y MAXF 5000-30000 |
| Diagnostico | `diagnostics_view` | Lector Modbus VW/VD/Q/I, presets, AUTO y pausa del polling |
| Configuracion | `settings_view` | Perfil PLC, IP/puerto, guardar y reconectar |

Las pestañas visibles, su orden y las capacidades requeridas se declaran en
`hmi/ui/registry.py` y en `config/machines/ma1.json`.

---

## 4. Flujo de datos (cómo funciona)

```
[Vista Qt] --señal (tag, valor)-->  worker.enqueue_write(tag, valor)
                                          |
                                          v
[ModbusWorker polling]  ---------->  adapter.read_all_inputs()  (batch)
                                          |
                    data_ready(dict) <-----+  dict[tag] = valor
                                          |
                                          v
              MainWindow._on_data(data) -->  presenters --> cada view.render(vm)
```

- **Consulta de datos**: el worker emite `data_ready(data)` en cada poll;
  `MainWindow._on_data` pasa el dict por los presentadores y llama a
  `render(view_model)` en cada vista. Las vistas no conocen tags.
- **Escritura**: la vista emite una señal, que en `main_window.py` se conecta
  a `lambda tag, v: self._worker.enqueue_write(tag, v)`.
- **Nombres simbólicos**: el HMI nunca usa direcciones Modbus en duro; hace
  referencia a los nombres del perfil JSON.

---

## 4 bis. Núcleo headless y web

Un **solo proceso** puede ser dueño del PLC: `hmi/core/instance_lock.py` lo
garantiza (el segundo se niega a arrancar). Hay dos formas de ejecución,
excluyentes:

- `./run_hmi.sh` → HMI Qt + **web embebida** en un hilo (mismo runtime).
- `./run_web.sh` → servicio headless (sin Qt): API + web.

```text
Vista Qt ─┐
          ├─> MachineService ─> MachineRuntime ─> ModbusActor ─> PLC
Navegador ┘        (lease + reglas)
```

- `hmi/core/` **no importa Qt** (lo verifica `tests/test_core_no_qt.py`).
- `MachineState` interpreta el dict crudo: modo, pasos, sensores, salidas,
  servo y alarmas con hora.
- `MachineService` valida en servidor: lease, modo, RESET, MANUAL y límites.
  Ocultar un botón en HTML no es una regla.
- API: `/api/v1/state`, `/api/v1/commands/{accion}`, `/api/v1/control/*`,
  `WS /ws/state`, `/api/docs`. La web se sirve en `/`.
- Mando con PIN: `python -m hmi.api --set-pin` (hash en
  `app_config.local.json`, gitignored). Si no hay PIN configurado se usa `0000`
  por defecto (tambien para desbloquear el modo manual en el HMI).
- El arranque de ciclo desde web está **desactivado** por defecto
  (`control.remote_start_enabled`).
- Detalle operativo y de seguridad: [`docs/web.md`](docs/web.md).

**Añadir un comando web**: `_ACTIONS` + handler en `hmi/core/service.py`, test
en `tests/test_core_service.py`, botón en `hmi/web/static/index.html` y cableado
en `app.js`. **Añadir un campo en vivo**: `MachineSnapshot`/`to_dict()` en
`hmi/core/state.py` + `app.js`. Receta completa:
[`docs/desarrollo/como_anadir_web.md`](docs/desarrollo/como_anadir_web.md).

---

## 5. Comandos de Control (Modos)

Los comandos del HMI van en **`%V` (holding)**, no en coils: en el K615S el
área `%M` no se expone por Modbus TCP.

| Tag | Holding | Descripción |
|-----|---------|-------------|
| `CMD_START` | 100 | Inicio de ciclo |
| `CMD_CYCLE_STOP` | 101 | Paro al final del ciclo |
| `CMD_RESET` / `CMD_PAUSE` | 102 | Reset / paro inmediato |
| `MODE_AUTO` | 103 | Activar modo automático |
| `MODE_MANUAL` | 104 | Activar modo manual |
| `MODE_STEP` | 105 | Modo paso a paso |
| `MODE_DEBUG` | 106 | Flag de debug |
| `S4_CONTINUOUS` | 107 | Ciclo continuo |
| `S2_SINGLE` | 108 | Ciclo único |
| `BTN_STEP` | 109 | Botón paso siguiente |
| `CMD_ESTOP` | 110 | Paro de emergencia HMI (1 = activo) |
| `ACK_ALARMS` | 111 | Reconocer alarmas |

> Los comandos de flanco (START, STOP, RESET, BTN_STEP, HOME, MOVE, STOP,
> RESET_FAULT, ACK) los limpia el PLC después de aceptarlos. El HMI solo
> escribe `1`.

### Vistas y contexto de operacion

- El panel derecho solo tiene **PARO** y **RESET**; no hay modos visibles.
- La vista activa define el comportamiento por debajo:
  - **Trabajo** (`work`): automatico normal; botones `CICLO CONTINUO` y
    `UN SOLO CICLO`.
  - **Depuración** (`debug`): automatico + paso a paso; ejecuta mini-rutinas
    completas (ver `docs/plc/minirrutinas.md`).
  - **Válvulas** (`outputs`): control manual con PIN.
- Entrar en **Depuración**, **Válvulas** o **Servo** exige RESET; si no, se
  muestra aviso y no se cambia de vista. Las vistas de observacion
  (`Sensores`, `Diagnostico`, `Configuracion`) se abren siempre y no alteran el
  ciclo. Salir de **Valvulas** apaga forzados y vuelve a automatico.
- Sin PLC conectado se permite navegar por todas las vistas en modo consulta
  (sin PIN/RESET), con todos los controles de maquina deshabilitados y sin
  encolar escrituras; Configuracion sigue activa para reconectar.
- Cambiar entre **Trabajo**, **Depuracion** y **Valvulas** exige RESET.
- En Depuracion, `PASO ADELANTE` arma una mini-rutina y espera sus sensores
  internos (B3/B5 en MR1; B4/B1/B2 en MR2/MR3/MR4). `PASO ATRÁS` e `IR AL PASO`
  trabajan sobre el catalogo `steps.mini_routines` de `ma1.json`.

---

## 6. Alarmas

### AlarmBar

- Visible solo cuando hay alarmas activas
- Botón "Limpiar" borra visualmente las alarmas (reaparecen si condición física sigue activa)
- Formato: `⚠ Nombre Alarma HH:MM:SS`
- Timestamp actualizado cada vez que la alarma aparece

### Alarmas Configuradas

| Sensor | Tag | Descripción |
|--------|-----|-------------|
| H3 | `H3` (holding, addr 311) | Falta Nylon Alarma (`S8`) |
| H8 | `H8` (holding, addr 310) | Alarma Presion Baja (`NOT S23`) |
| Servo | `SERVO_FAULT` (holding, addr 312) | Fallo del servomotor |
| Paso | `STEP_TIMEOUT` (holding, addr 314) | Paso bloqueado > 10 s |

> Cualquier alarma para la rutina y enclava hasta RESET/ACK. El botón
> "Limpiar" envía `ACK_ALARMS` y oculta la barra; si la condición física sigue
> activa, reaparece en el siguiente poll. La lista visible vive en
> `config/machines/ma1.json`.

---

## 7. Cómo añadir un NUEVO tag / salida / sensor

1. **`config/plc_profiles/generic_kinco.json`** — dentro de `"tags"` añade la
   dirección Modbus:
   ```json
   "Y26": { "type": "coil", "address": <libre>, "description": "Salida nueva" }
   ```
   Tipos válidos: `coil` (salidas físicas), `discrete_input` (sensores),
   `holding_register` (comandos HMI, parámetros y estado).
   Recuerda: **los comandos del HMI van en holding**, no en coils.

2. **`config/machines/ma1.json`** — si debe verse en la UI:
   - Sensor: añade `{ "tag": "S24", "label": "..." }` a `"sensors"`.
   - Salida forzable: añade su comando en `%V` (holding) al perfil y una entrada
     a `"outputs"` con `command`, `feedback` y `label`. El PLC debe copiar el
     `CMD_*` a `%M` y meterlo en el multiplexor.
   - Alarma: añade `{ "tag": "H9", "label": "..." }` a `"alarms"`.

3. **Valida al arrancar**: `MachineModel.validate(perfil)` comprueba que los
   tags existen y que el tipo es el esperado (`discrete_input`, `coil`,
   `holding_register`). Si falta algo, el HMI no arranca y muestra el error.

4. **Documenta**: añade la fila en `docs/modbus_generic_map.md` y
   `docs/IO-PLC.csv`.

5. **Si aplica al PLC**: añade la lógica en `plc/ma1_main.il` (bloque de
   auto, mux y copia a `%Q`). Actualiza `docs/ma1_flujo.md`.

> **Regla de direcciones**: usa direcciones libres. Comandos HMI en holding
> `100+`; servo en `135..161`; pasos/estado en `300+`; alarmas en `310+`.
> Salidas físicas en coils `%Q` (0..55); sensores en discrete `%I` (0..55).
> Verifica en el JSON qué direcciones ya están ocupadas.

---

## 8. Cómo añadir una NUEVA pestaña / vista

Pasos exactos (modelo: `hmi/ui/views/outputs_debug_view.py`):

1. Crea `hmi/ui/views/<nombre>_view.py` con una clase `QWidget` de solo
   presentacion (usa `SectionFrame`, `ValveToggle`, `StatusLED` de
   `hmi/ui/widgets/`).
   - Expone `render(view_model)`; NO lee tags ni escribe al worker.
   - Emite intenciones semanticas (p. ej. `Signal(str, bool)`) y el
     `CommandRouter` de `hmi/logic/commands.py` las traduce a tags.
   - Implementa `update_data(self, data: dict)` si la vista se actualiza sola.

2. En `hmi/ui/registry.py`:
   - Añade una funcion fabrica que reciba `ViewContext` y devuelva la vista.
   - Añade un `TabSpec(key, titulo, etiqueta_nav, icono, fabrica, capacidades)`.
   - Añade la key a `"tabs"` de `config/machines/ma1.json`.
   - Si la vista necesita una capacidad nueva, añadela a `"capabilities"`.

3. En `hmi/ui/main_window.py` solo hay que conectar las señales de la vista en
   `_connect_signals` y llamar a su `render()` desde `_on_data` (o desde su
   controlador). El shell ya no conoce el orden ni los indices.

4. Actualiza la tabla de pestañas en `README.md` y `AGENTS.md`.

---

## 9. Convenciones importantes

- **Nombres simbólicos, nunca direcciones hardcodeadas.**
- Los comandos del HMI van en **`%V` (holding)**; el PLC los decodifica a `%M`.
  El forzado manual se escribe en `CMD_*` (holding) y el PLC combina con
  `SEL(MANUAL, Auto_*, CMD_*)`.
- Sensores del banco actual: `B1`–`B5` (`I5.3`–`I5.6` y `B5`=`I5.2`). E-stop físico:
  contacto **NO** en `I0.0` (`1 = pulsado`) para el PLC; el **NC** corta la
  potencia por hardware. `IN_POSITION` del servo está en `I0.2` y `HOME` en
  `I0.1`. Sin bypass `%M9.1`.
  Botonera/modos: comandos `%V` (`CMD_START`, `MODE_MANUAL`, `BTN_STEP`, ...).
- Registros de estado: `Paso_Alambre` (holding 300), `Paso_Pinza` (301),
  `MACHINE_STATE` (302).
- IL: memorias automáticas `Auto_*`, forzado manual `CMD_*`, salidas físicas
  `Y*`/`M*`, alarmas `H8`/`H3`.
- `CMD_Y5` (depuración, "sale pinza") y `CMD_Y9` (producción, "sube/baja pinza")
  **coexisten** en el perfil — no los confundas.
- Comentarios en código **en español**.
- **Un solo dueño del PLC**: todo el tráfico Modbus pasa por `hmi/core`.
  No crees adaptadores fuera del `MachineRuntime` ni arranques HMI y web a la
  vez (lo impide el cerrojo de instancia).
- **La seguridad se valida en el servidor** (`MachineService`), no en el HTML
  ni en la vista Qt.
- **`plc/ma1_main.il` es el programa de trabajo por etapas**. El programa
  completo de referencia es
  `plc/referencia/ma1_completo/ma1_main_completo.il`; `docs/ma1_flujo.md` es su
  referencia legible (diagramas + pseudocódigo). No se mantiene ST.

---

## 10. Comandos útiles

```bash
# Bateria offline (pytest + scripts; excluye pruebas de hardware)
./tests/run_all.sh

# Probar el adapter (levantar simulador interno + validar R/W)
.venv/bin/python tests/test_adapter.py

# Simulador local (sin PLC físico)
./run_simulator.sh 0.0.0.0 5020 generic_kinco

# HMI (lee config/app_config.json + config/machines/ma1.json)
./run_hmi.sh

# Web headless (sin Qt; el HMI debe estar parado)
.venv/bin/python -m hmi.api --set-pin   # cambiar PIN (por defecto 0000)
./run_web.sh

# Nucleo por consola (una lectura / resumen continuo)
.venv/bin/python -m hmi.core --once
.venv/bin/python -m hmi.core --host 192.168.0.252

# Historico (si telemetry.enabled=true): abrir la base o exportar
sqlite3 data/ma1.db "SELECT * FROM cycles ORDER BY start_utc DESC LIMIT 5;"
curl -b cookies.txt "http://localhost:8080/api/v1/export?table=events" -o eventos.csv
```

**IMPORTANTE al hacer pruebas locales:**
- Al arrancar, el HMI carga la maquina de `config/machines/ma1.json`, valida
  sus tags contra `plc.profile` y **conecta automáticamente** a la IP/puerto
  configurados. Si el PLC no responde, reintenta cada `plc.reconnect_ms`.
- Puedes cambiar de perfil en **Configuración**; se guarda en
  `config/app_config.local.json` (nunca en el fichero versionado).
- Para probar sin PLC, cambia la IP en la pestaña **Configuración** a
  `127.0.0.1:5020` y pulsa **GUARDAR Y RECONECTAR** (o crea
  `config/app_config.local.json`).
- Para volver a la IP real, repite el cambio desde **Configuración** o edita el
  local; el `app_config.json` versionado no se toca.
- **HMI y web no conviven como procesos separados**: si el HMI está encendido,
  la web ya está dentro de él; no lances `run_web.sh`. El cerrojo lo impide.
- La web usa el PIN de operario (por defecto `0000` si no se ha cambiado con
  `--set-pin`). El arranque remoto de ciclo está desactivado por defecto
  (`control.remote_start_enabled`).

---

## 11. Gotchas / qué evitar

- No hardcodear en `app_config.json` la IP del simulador; para la IP del PLC de
  una maquina concreta usa `config/app_config.local.json` (gitignored), que
  tiene prioridad y no ensucia el fichero versionado. La UI guarda ahi.
- El perfil por defecto es `generic_kinco` (`plc.profile` en `app_config.json`);
  el HMI arranca y valida maquina↔perfil antes de conectar. No hay
  `hmi_state.json`.
- No hardcodear direcciones Modbus en el HMI; todo debe pasar por el perfil JSON.
- Las listas visibles de sensores/salidas/alarmas viven en
  `config/machines/ma1.json`, no en `hmi/logic/tags.py`.
- En el K615S **`%M` no se expone por Modbus TCP**: los comandos del HMI van
  en `%V` (holding). No los pongas en coils.
- Sin modos visibles: la vista activa define el comportamiento. Para entrar en
  **Depuración**, **Válvulas** o **Servo** la máquina debe estar en RESET.
  **Válvulas** pide confirmación de RESET y PIN de operario (por defecto `0000`;
  se cambia con `python -m hmi.api --set-pin`) y al salir apaga los forzados.
- Al forzar salidas (modo manual) recuerda que se requiere `MODE_MANUAL = 1`
  (holding 104) y que el PLC debe estar en RESET.
- Las reglas antichoque se declaran en `config/machines/ma1.json` (`interlocks`)
  y se aplican en HMI y `MachineService`; por defecto están vacías. Al
  confirmarlas, trasladarlas también al PLC.
- En **MANUAL** las alarmas no bloquean el forzado: solo el E-stop. La rutina
  sigue parada por alarma, pero puedes mover valvulas/motores para diagnosticar.
- **Valvulas** muestra el nombre de la valvula, un LED **REAL** con la salida
  fisica (`Y*`/`M*`) y confirma antes de activar. Al entrar en manual se
  limpian los `CMD_*`; el boton **APAGAR TODO** tambien los pone a 0.
- La fórmula de holding es `100 + %VW/2`; no uses el número de `%VW` como
  dirección Modbus (p. ej. `VW400` es holding **300**, no 400).
- No edites `hmi/comms/plc_adapter/` salvo que cambies el protocolo de
  comunicación.
- Al añadir tags, verifica que las direcciones no colisionen con las existentes.
- El simulador reporta avisos de deprecación de pymodbus en el log: son inofensivos.
- Las vistas de sensores/salidas/alarmas se generan desde `ma1.json`; si un tag
  falta o tiene el tipo equivocado, el arranque falla con un mensaje claro.
- Los comandos/config/perfil que llegan al `ModbusWorker` se aplican en su hilo;
  no mutar el adaptador desde la UI.
- **La pausa del polling del Diagnóstico es global**: en modo embebido detiene
  también la web. Pendiente pasarla a congelación de pantalla por cliente.
- La web y el HMI comparten `MachineRuntime`; no crees otro adaptador ni otro
  `MachineRuntime` en el mismo proceso.
- **`data/` no se versiona** y la recolección viene **desactivada**
  (`telemetry.enabled=false`). Actívala solo cuando quieras empezar a guardar
  histórico; ver `docs/datos.md`.
- La purga de retención corre dentro del hilo escritor; no la muevas al hilo
  del PLC.
- El **log de diagnóstico** va aparte, en `data/logs/diagnostics.log` (texto
  plano con rotación); no está en SQLite ni depende de `telemetry.enabled`.
  El modo por defecto es `changes` para no inundar con AUTO.

---

## 12. Antes de commitear

1. `./tests/run_all.sh` en verde.
2. `ruff check hmi tests` limpio.
3. Si añadiste un tag, salida, pestaña o comando: actualiza `README.md`,
   `AGENTS.md` y la documentación de `docs/` que corresponda.
