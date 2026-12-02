# VCG.md — Guía del proyecto para agentes de vibe coding

Lee este documento al inicio de la sesión. Contiene todo el contexto necesario
sobre el proyecto HMI industrial y **qué archivo modificar según la tarea**,
para no tener que revisar todo el source.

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

- PLC objetivo: **Kinco K615S-16DT + 3x K621-16DX + 3x K622S-16DT** (IL +
  Modbus TCP).
- Perfil activo: `generic_kinco`.
- Idioma del código/comentarios: **español** (mantener esa convención).
- Python 3.10+, `PySide6>=6.6`, `pymodbus>=3.6` (ver `requirements.txt`).

---

## 2. Mapa de archivos

| Ruta | Responsabilidad |
|------|-----------------|
| `hmi/main.py` | Punto de entrada. Carga `app_config.json` (IP/puerto/perfil), crea `ModbusTCPAdapter` + `ModbusWorker` + `MainWindow`, y **arranca el worker/conecta automáticamente** con el perfil por defecto (`generic_kinco`). |
| `hmi/comms/plc_adapter.py` | Capa Modbus. Clases: `TagInfo` (tipo+dirección), `PLCProfile` (lee JSON, método `from_json`), `PLCAdapter` (ABC), `ModbusTCPAdapter` (lectura en batch con `_merge_ranges`, escritura por tag). **NO tocar salvo cambio de protocolo.** |
| `hmi/comms/modbus_worker.py` | `QThread` de polling (100 ms). Señales: `data_ready(dict)`, `connection_status(bool)`, `error_occurred(str)`. Métodos: `enqueue_write(tag, value)`, `configure(...)`, `load_new_profile(path)`, `stop()`. Reintenta conexión cada `reconnect_ms`. |
| `hmi/ui/theme.py` | **Fuente unica de verdad visual**: tokens de color (`BG`, `SURFACE`, `ACCENT`...), QSS global (`APP_QSS`) y helpers `set_property`/`repolish`. No se escriben colores literales en vistas. |
| `hmi/logic/*.py` | **Dominio y mapeo**: `tags.py` (constantes), `commands.py` (`CommandRouter`), `presenters.py` (dict→view model), `machine_mode.py`, `alarms.py`, `servo_sweep.py`, `view_models.py`, `encoding.py`. Las vistas no conocen tags. |
| `hmi/ui/main_window.py` | Ventana principal (shell + composition root). Crea `CommandRouter` y controladores, hace el wiring de señales y renderiza cada vista con presentadores. |
| `hmi/ui/icons.py` | Iconos SVG de linea para la navegacion (`nav_icon`); usa `PySide6.QtSvg`, sin dependencias externas. |
| `hmi/ui/widgets.py` | Componentes reutilizables: `ModeToggle`, `ValveToggle`, `StatusLED`, `SectionFrame`, `IndustrialButton`, `ServoPositionDisplay`, `SimpleLED`. Solo declaran propiedades (`variant`, `role`, `state`); el estilo vive en `theme.py`. |
| `hmi/ui/views/*.py` | Una clase por pestaña (solo presentacion): `sensors_view`, `outputs_debug_view`, `manual_view`, `servo_view`, `servo_test_view`, `settings_view`. Exponen `render(view_model)` y emiten intenciones. |
| `config/app_config.json` | IP/puerto/`unit_id`/`timeout_ms`/`reconnect_ms` + **`plc.profile` por defecto** + polling + tamaño de pantalla. |
| `config/plc_profiles/generic_kinco.json` | **Perfil por defecto** (118 tags): mapeo simbólico→Modbus real. Comandos HMI en holding; servo en `135..161`; pasos en `300/301`. |
| `plc/ma1_main.il` | **Programa de trabajo por etapas** (IL, CRLF): servo + entradas + forzado manual; sección ETAPAS para crecer. |
| `plc/README.md` | Guía del programa por etapas, carga en KincoBuilder y cómo añadir etapas. |
| `plc/referencia/` | Programas de referencia (completo, test_servo, test_io, PTO, legacy, Delta) con README por carpeta. |
| `docs/ma1_flujo.md` | **Referencia humana del programa completo**: diagramas Mermaid, pseudocódigo, mapas I/O y `%V`. |
| `plc/referencia/generic_main_st/generic_main.st` / `plc/referencia/generic_main_il/generic_main.il` | Versiones **legacy** (sin servo y con mapa viejo). No mantener. |
| `tests/run_simulator.py` + `run_simulator.sh` | Simulador Modbus TCP con datos de demo (para probar sin PLC físico). |
| `tests/test_adapter.py` | Test de escritura/lectura del adapter contra un simulador interno. |
| `plc/referencia/test_io/test_io.il` | Programa PLC **minimo de prueba** (HMI<->PLC<->I/O fisica). CRLF. |
| `plc/referencia/test_servo/test_servo.il` | Programa PLC de **servo** (pulsos/dir/enable, AXIS 0). CRLF. |
| `tests/test_io_hardware.py` | Prueba contra PLC fisico: `--hmi-to-plc`, `--plc-to-hmi`, `--scan`. |
| `tests/test_servo_hardware.py` | Prueba de servo + descubrimiento M/V (`--scan`, `--enable`, `--move`, `--jog`). |
| `tests/test_servo_sweep.py` | Barrido de frecuencia del servo (def. 30 kHz..40 kHz, paso 500 Hz; `--from/--to/--step` o `--freqs`) buscando el limite fiable; replica la secuencia JOG+/JOG- y reporta deltas de posicion. |
| `hmi/ui/views/servo_test_view.py` | Pestana **"Test Servo"** (comandos y parametros en `%V`). 3 secciones navegables: Parametros, Control (estado + comandos + reset estado) y **Barrido**. |
| `config/plc_profiles/test_kinco.json` | Perfil minimo **solo para pruebas fisicas** (no produccion). |
| `docs/pruebas_plc_fisico.md` | Guia paso a paso de pruebas con el K615S-16DT. |
| `docs/kinco/memoria-retencion-y-backup.md` | Retencion (RAM/bateria) y backup permanente E²PROM. |
| `docs/modbus_generic_map.md` | **Mapa completo** de nombres simbólicos ↔ direcciones Modbus + secuencia. |
| `docs/maquina_referencia.md` | Referencia de diseño/depuración: I/O real, tablas de pasos, forzado manual. |
| `docs/requirements.md` | Requisitos de hardware y modos de operación. |
| `docs/ui_arquitectura.md` | **Arquitectura de la UI**: capas, archivos, tokens, propiedades dinamicas, tamanos tactiles, guia de cambios y pendientes. |
| `run_hmi.sh`, `run_simulator.sh` | Scripts de lanzamiento (crean `.venv` e instalan dependecias si falta). |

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
│  [MANUAL]            │  ← ModeToggle vertical (habilitado solo en RESET)
│  [AUTOMATIC]         │
│  ─────────────────── │
│       INICIO         │  ← 96px altura, azul con icono (solo AUTOMATIC)
│       PARO           │  ← 96px altura, ROJO con icono
│       RESET          │  ← 64px altura, gris con icono
│  ─────────────────── │
│  [ ] CONTINUO        │  ← solo AUTOMATIC
│  [ ] PASO A PASO     │  ← solo AUTOMATIC
│  [ ] DEBUG           │  ← solo MANUAL
└─────────────────────┘
```

### Pestañas de Navegación

| Pestaña | View | Descripción |
|---------|------|-------------|
| Depuracion por pasos | `manual_view` | Displays Paso Alambre/Pinza + botón PASO SIGUIENTE |
| Servo | `servo_view` | Posicion/Jog/Velocidad del servomotor |
| Test Servo | `servo_test_view` | Secciones Parametros/Control (estado + comandos)/**Barrido** (servo de `ma1_main.il`) |
| Sensores | `sensors_view` | Sensores en vivo en tarjetas con LED y nombre |
| Actuadores | `outputs_debug_view` | Forzado de salidas Y*/M* (comando + LED real, boton apagar todas) |
| Configuracion | `settings_view` | Perfil PLC, IP/puerto, guardar y reconectar |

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
              MainWindow._on_data(data) -->  cada view.update_data(data)
```

- **Consulta de datos**: el worker emite `data_ready(data)` en cada poll; cada
  vista implementa `update_data(data: dict)` y lee `data.get("mi_tag")`.
- **Escritura**: la vista emite una señal, que en `main_window.py` se conecta
  a `lambda tag, v: self._worker.enqueue_write(tag, v)`.
- **Nombres simbólicos**: el HMI nunca usa direcciones Modbus en duro; hace
  referencia a los nombres del perfil JSON.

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

### Lógica del ModeToggle

- **Solo habilitable** cuando `Paso_Alambre == 0` y `Paso_Pinza == 0` (estado RESET)
- **AUTOMATIC**: muestra INICIO y CONTINUO, oculta DEBUG
- **MANUAL**: oculta INICIO y CONTINUO, muestra DEBUG
- **DEBUG** deshabilitado si CONTINUO está activo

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
> "Limpiar" de la barra envía `ACK_ALARMS` al PLC.

---

## 7. Cómo añadir un NUEVO tag / salida / sensor

Ejemplo: añadir la salida física `Y25` (cachador atrás) o un sensor nuevo.
Hay que tocar archivos en este orden:

1. **`config/plc_profiles/generic_kinco.json`** — dentro de `"tags"` añade:
   ```json
   "Y26": { "type": "coil", "address": <libre>, "description": "Salida nueva" }
   ```
   Tipos válidos: `coil` (salidas físicas), `discrete_input` (sensores),
   `holding_register` (comandos HMI, parámetros y estado).
   Recuerda: **los comandos del HMI van en holding**, no en coils.

2. **Si es salida física forzable manualmente**: añade su comando en `%V`
   (holding), p. ej. `"CMD_Y26": { "type": "holding_register", "address": <libre> }`.
   El PLC debe copiarlo a `%M` y meterlo en el multiplexor.

3. **Si debe verse en Actuadores**: añade la entrada a `OUTPUTS` en
   `hmi/logic/tags.py` (formato `("CMD_Yx", "Yx Etiqueta")`).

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

Pasos exactos (modelo: `outputs_debug_view.py`):

1. Crea `hmi/ui/views/<nombre>_view.py` con una clase `QWidget` de solo
   presentacion (usa `SectionFrame`, `ValveToggle`, `StatusLED` de `widgets.py`).
   - Expone `render(view_model)`; NO lee tags ni escribe al worker.
   - Emite intenciones semanticas (p. ej. `Signal(str, bool)`) y el
     `CommandRouter` de `hmi/logic/commands.py` las traduce a tags.
   - Implementa `update_data(self, data: dict)`.

2. En `hmi/ui/main_window.py`:
   - Importa la clase nueva.
   - Añádela a `TAB_NAMES` si quieres que aparezca en el sidebar.
   - Instánciala (`self._mi_view = MiView()`) y añádela al stacked:
     `self._stacked.addWidget(self._mi_view)`.
   - Conecta sus señales de escritura al worker en `_connect_signals`.
   - Llama `self._mi_view.update_data(data)` dentro de `_on_data`.

3. Actualiza la tabla de pestañas en `README.md` y `VCG.md`.

---

## 9. Convenciones importantes

- **Nombres simbólicos, nunca direcciones hardcodeadas.**
- Los comandos del HMI van en **`%V` (holding)**; el PLC los decodifica a `%M`.
  El forzado manual se escribe en `CMD_*` (holding) y el PLC combina con
  `SEL(MANUAL, Auto_*, CMD_*)`.
- Sensores reales: `S8`–`S23` (discrete inputs). E-stop físico: `I0.2`.
  Botonera/modos: comandos `%V` (`CMD_START`, `MODE_MANUAL`, `BTN_STEP`, ...).
- Registros de estado: `Paso_Alambre` (holding 300), `Paso_Pinza` (301),
  `MACHINE_STATE` (302).
- IL: memorias automáticas `Auto_*`, forzado manual `CMD_*`, salidas físicas
  `Y*`/`M*`, alarmas `H8`/`H3`.
- `CMD_Y5` (depuración, "sale pinza") y `CMD_Y9` (producción, "sube/baja pinza")
  **coexisten** en el perfil — no los confundas.
- Comentarios en código **en español**.
- **`plc/ma1_main.il` es el programa de trabajo por etapas**. El programa
  completo de referencia es
  `plc/referencia/ma1_completo/ma1_main_completo.il`; `docs/ma1_flujo.md` es su
  referencia legible (diagramas + pseudocódigo). No se mantiene ST.

---

## 10. Comandos útiles

```bash
# Probar el adapter (levantar simulador interno + validar R/W)
.venv/bin/python tests/test_adapter.py

# Simulador local (sin PLC físico)
./run_simulator.sh 0.0.0.0 5020 generic_kinco

# HMI (lee config/app_config.json)
./run_hmi.sh
```

**IMPORTANTE al hacer pruebas locales:**
- Al arrancar, el HMI carga el perfil de `config/app_config.json` (`plc.profile`,
  por defecto `generic_kinco`) y **conecta automáticamente** a la IP/puerto
  configurados. Si el PLC no responde, reintenta cada `plc.reconnect_ms`.
- Puedes cambiar de perfil en **Configuración**; se guarda en `app_config.json`.
- Para probar sin PLC, apunta al simulador editando `config/app_config.json`
  a `127.0.0.1:5020` (o cambia IP en la pestaña **Configuración** y pulsa
  **GUARDAR Y RECONECTAR**).
- **Siempre restaura** `config/app_config.json` a la IP real después de probar
  (haz backup antes con `cp config/app_config.json /tmp/...`).

---

## 11. Gotchas / qué evitar

- No tocar `config/app_config.json` sin backup, ni commitearlo con IP del simulador.
- El perfil por defecto es `generic_kinco` (`plc.profile` en `app_config.json`);
  el HMI arranca y conecta solo. No hay `hmi_state.json`.
- No hardcodear direcciones Modbus en el HMI; todo debe pasar por el perfil JSON.
- En el K615S **`%M` no se expone por Modbus TCP**: los comandos del HMI van
  en `%V` (holding). No los pongas en coils.
- Al forzar salidas (modo manual) recuerda que se requiere `MODE_MANUAL = 1`
  (holding 104) y que el PLC debe estar en RESET.
- En **MANUAL** las alarmas no bloquean el forzado: solo el E-stop. La rutina
  sigue parada por alarma, pero puedes mover valvulas/motores para diagnosticar.
- **Actuadores** muestra el comando (`CMD_*`) y un LED **REAL** con la salida
  fisica (`Y*`/`M*`). Al entrar en manual se limpian los `CMD_*`; el boton
  **APAGAR SALIDAS** tambien los pone a 0.
- La fórmula de holding es `100 + %VW/2`; no uses el número de `%VW` como
  dirección Modbus (p. ej. `VW400` es holding **300**, no 400).
- No edites `hmi/comms/plc_adapter.py` salvo que cambies el protocolo de comunicación.
- Al añadir tags, verifica que las direcciones no colisionen con las existentes.
- El simulador reporta avisos de deprecación de pymodbus en el log: son inofensivos.
- `ValveToggle.setEnabled(False)` no propaga a hijos automáticamente; el widget
  `ValveToggle` tiene su propio `setEnabled` que reimplementa la funcionalidad.
