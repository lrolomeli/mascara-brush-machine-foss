# HMI Industrial — Máquina Ma1 (Cepilladora / Brush Mask)

> **Para agentes de desarrollo (vibe coding):** lee primero [`VCG.md`](VCG.md) —
> contiene la guía del proyecto con qué archivo modificar según la tarea.

HMI industrial **PLC-agnóstico** (Python + PySide6 + pymodbus) para la reprogramación
y control de una cepilladora/máscara brush ("Ma1"). Se comunica con el PLC por
**Modbus TCP** y el mapeo de variables es totalmente configurable por perfil JSON,
de modo que **cambiar de PLC no requiere tocar el código**.

El PLC ejecuta una rutina en **Structured Text** (ST) con dos máquinas de estado
paralelas (rama Alambre y rama Pinza), sincronizadas y con multiplexor
Auto/Manual para forzar salidas desde el HMI.

---

## Características

- **HMI PLC-agnóstico**: perfiles de direccionamiento cargados desde JSON.
  Perfil actual: `generic_kinco` (Kinco K5s / **K615S 16DT**).
- **Comunicación Modbus TCP** con polling configurable (100 ms por defecto),
  reconexión automática y worker en hilo (`QThread`).
- **6 pestañas de operación** (ver [Interfaz](#interfaz-hmi)).
- **Fuerza manual individual** de cada salida física (~19 salidas) con panel de
  sensores en vivo para depuración.
- **Alarmas dinámicas** con timestamp en barra superior central.
- **Selector de modo** MANUAL/AUTOMATIC en panel de controles.
- **Rutina ST** de la máquina real portada y corregida en `plc/generic_main.st`.
- Tema oscuro industrial, pantalla completa 1920×1080.

---

## Arquitectura

```
┌────────────────────────────  HMI (Python/Qt)  ────────────────────────────┐
│  hmi/main.py        → entrada, carga config, arranca QApplication          │
│  hmi/ui/main_window.py → ventana principal + AlarmBar + pestañas            │
│  hmi/logic/*        → tags, commands, presenters, controladores              │
│  hmi/ui/views/*     → ManualView, ServoView, OutputsDebugView,             │
│                       SensorsView, ServoTestView, SettingsView               │
│  hmi/ui/widgets.py  → ModeToggle, ValveToggle, IndustrialButton,            │
│                       ServoPositionDisplay, AlarmCard, SimpleLED             │
│  hmi/comms/plc_adapter.py → capa Modbus TCP + PLCProfile (lee perfil JSON) │
│  hmi/comms/modbus_worker.py → hilo de polling y cola de lecturas/escritas   │
└────────────────────────────────────────────────────────────────────────────┘
                                  │  Modbus TCP
┌─────────────────────────────────▼──────────────────────────────────────────┐
│  PLC Kinco (K5s / K615S 16DT)  —  Structured Text                          │
│  plc/generic_main.st → 2 ramas paralelas + multiplexor SEL(AUTO, CMD)      │
└────────────────────────────────────────────────────────────────────────────┘
```

**Flujo de datos:**
1. El HMI referencia **nombres simbólicos** (`S5_START`, `CMD_Y3`, `Paso_Pinza`, …).
2. El archivo de perfil (`config/plc_profiles/*.json`) define la **dirección física**
   Modbus de cada nombre.
3. El `ModbusWorker` hace polling de las entradas y encola las escrituras.
4. El PLC calcula cada salida como un multiplexor `SEL(S_MANUAL, Auto_Yn, CMD_Yn)`:
   automático (secuencia) o forzado manual (desde el HMI).

---

## Requisitos

- Python **3.10+**
- OS: Linux (se desarrolla contra pantalla táctil 1920×1080)
- PLC con soporte Modbus TCP y Structured Text

### Dependencias (`requirements.txt`)

```
PySide6 >= 6.6
pymodbus >= 3.6
```

---

## Instalación

### Nativa (recomendada para la máquina real)

`install.sh` detecta la distribución (Debian/Ubuntu, Fedora/RHEL, Arch),
instala las dependencias del sistema, crea `.venv` y verifica la instalación.

```bash
git clone git@github.com:lrolomeli/mascara-brush-machine-foss.git
cd mascara-brush-machine-foss
./install.sh            # ver docs/instalacion_linux.md para opciones
./run_hmi.sh
```

Opciones útiles: `--no-system`, `--offline <dir>`, `--with-desktop`,
`--autostart`, `--kiosk`, `--dry-run`. Ver
[`docs/instalacion_linux.md`](docs/instalacion_linux.md).

### Docker

Para reproducibilidad o equipos sin entorno preparado:

```bash
./run_hmi_docker.sh          # solo HMI
./run_hmi_docker.sh sim      # HMI + simulador Modbus
```

Ver [`docs/docker.md`](docs/docker.md) (X11, Wayland, kiosk, multi-arch).

### Manual

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

---

## Uso

### 1. Simulador (sin PLC físico)

El simulador (`tests/run_simulator.py`) ejecuta la **rutina del PLC** y la
**planta física** en Modbus TCP, lo que permite probar el HMI completo — ciclo
AUTO, paso a paso y forzado manual — sin PLC físico. Documentación completa:
[`docs/simulador.md`](docs/simulador.md).

```bash
./run_simulator.sh 0.0.0.0 5020 generic_kinco
```

El ciclo completo tarda ~14 segundos. Al arrancar, el simulador presenta
sensores de reposo (S8, S14, S15, S19, S23 y otros), E-Stop libre, y está
listo para recibir INICIO desde el HMI. Comandos de la terminal del
simulador: `e` (E-Stop), `h3`/`h8` (toggle alarmas), `s` (estado), `q` (salir).

### 2. HMI

```bash
./run_hmi.sh
```

> Al arrancar **no hay perfil seleccionado**: la IP/puerto por defecto es
> `192.168.0.252:502` (de `config/app_config.json`) y no conecta hasta elegir un
> perfil en la pestaña **Configuración**. El último perfil se recuerda en
> `config/hmi_state.json` y se precarga al reiniciar. Para probar contra el
> simulador, cambia la IP/puerto a `127.0.0.1:5020` o edita el JSON.

---

## Interfaz HMI

> Arquitectura, tokens de color, convenciones de estilo y guía de cambios:
> [`docs/ui_arquitectura.md`](docs/ui_arquitectura.md).

### Layout Principal

```
┌────────────────────────────────────────────────────────┐
│ SIDEBAR │ HEADER (título + estado PLC)                 │ CONTROLS │
│ 96 px   │                                              │ 200 px   │
│  (NAV)  │──────────────────────────────────────────────│  PANEL   │
│         │ ALARM BAR (solo cuando hay alarmas)          │          │
│         │──────────────────────────────────────────────│          │
│         │              PESTANA ACTIVA                  │          │
│         │              (MAIN CONTENT)                   │          │
└─────────┴───────────────────────────────────────────────┴──────────┘
```

### Pestañas de Navegación

| Pestaña              | Descripción                                                                 |
|----------------------|-----------------------------------------------------------------------------|
| **Sensores**         | Vista en vivo de todos los sensores en tarjetas con LED y nombres completos. |
| **Actuadores**       | Forzado individual de cada salida (Y*/M*) + aviso si no está en Manual.     |
| **Depuracion por pasos** | Displays de paso (Alambre/Pinza) + botón PASO SIGUIENTE               |
| **Servo**            | Control de posición, Jog y velocidad del servomotor.                        |
| **Test Servo**       | Prueba de servo (pulsos/dir/enable): Parámetros, Control (estado + comandos) y Barrido. |
| **Configuracion**    | Selección de perfil de PLC, IP/puerto y test de conexión.                    |

### Panel de Controles (lado derecho)

```
┌─────────────────────┐
│     CONTROLES        │
│  ─────────────────── │
│  [MANUAL]            │  ← selector en dos filas
│  [AUTOMATIC]         │
│  ─────────────────── │
│       INICIO         │  ← 96px altura, azul con icono (solo AUTOMATIC)
│       PARO           │  ← 96px altura, ROJO con icono
│       RESET          │  ← 64px altura, gris con icono
│  ─────────────────── │
│  [ ] CONTINUO        │  ← solo en AUTOMATIC
│  [ ] DEBUG           │  ← solo en MANUAL
└─────────────────────┘
```

**Lógica del ModeToggle:**
- Solo habilitable cuando la máquina está en RESET (`Paso_Alambre == 0` y `Paso_Pinza == 0`)
- En modo AUTOMATIC: muestra INICIO y CONTINUO, oculta DEBUG
- En modo MANUAL: muestra DEBUG, oculta INICIO y CONTINUO
- DEBUG checkbox deshabilitado si CONTINUO está activo

### AlarmBar (barra superior central)

- **Visible**: solo cuando hay alarmas activas
- **Oculta**: cuando no hay alarmas
- **Botón "Limpiar"**: borra visualmente las alarmas (reaparecen si la condición física sigue activa)
- **Formato**: `⚠ Nombre Alarma HH:MM:SS`
- **Alarma configurable**: H3 (Falta Nylon), H8 (Presión Baja)

---

## Perfil de PLC (JSON)

Cada perfil en `config/plc_profiles/` define el mapeo simbólico → dirección Modbus:

```json
{
  "name": "Kinco (Genérico ST)",
  "tags": {
    "CMD_START":  { "type": "coil", "address": 0, "description": "Boton Arranque" },
    "S13":        { "type": "discrete_input", "address": 13, "description": "Sensor cepillo cortado" },
    "CMD_Y3":     { "type": "coil", "address": 102, "description": "Forzado manual Y3 chucks" },
    "Paso_Pinza": { "type": "holding_register", "address": 401, "description": "Estado rama pinza" }
  }
}
```

Perfiles incluidos:
- `generic_kinco.json` — **activo**. Kinco genérico (K5s / K615S 16DT), 95 tags.
- `generic_modbus.json` — perfil genérico de referencia.
- `delta_dvp.json` — ejemplo Delta DVP.

Selecciona el perfil activo en la pestaña Configuración (por defecto ninguno; el
último elegido se recuerda en `config/hmi_state.json`).

---

## Coils de Control (Modo)

| Tag | Address | Descripción |
|-----|---------|-------------|
| `MODE_AUTO` | 4 | Activar modo automático |
| `MODE_MANUAL` | 5 | Activar modo manual |
| `MODE_STEP` | 6 | Modo paso a paso |
| `MODE_DEBUG` | 7 | Flag de debug |
| `S4_CONTINUOUS` | - | Ciclo continuo |
| `CMD_PAUSE` | - | Reset/Pause |
| `CMD_START` | - | Inicio de ciclo |
| `CMD_CYCLE_STOP` | - | Paro de ciclo |
| `BTN_STEP` | - | Botón paso siguiente |

---

## Documentación

- [`docs/modbus_generic_map.md`](docs/modbus_generic_map.md) — mapa detallado de
  variables, direcciones y secuencia de la máquina.
- [`docs/requirements.md`](docs/requirements.md) — requisitos de hardware y modos.
- [`plc/generic_main.st`](plc/generic_main.st) — rutina ST de trabajo del PLC
  (portada y corregida; 2 ramas paralelas + multiplexor Auto/Manual).
- [`docs/maquina_referencia.md`](docs/maquina_referencia.md) — referencia de
  diseño y depuración de la máquina: I/O real, tablas de pasos (rama paralela y
  secuencia de depuración) y forzado manual de salidas.
- [`docs/instalacion_linux.md`](docs/instalacion_linux.md) — instalación nativa
  (`install.sh`), kiosk, offline y troubleshooting.
- [`docs/docker.md`](docs/docker.md) — empaquetado Docker: X11, Wayland, kiosk
  y multi-arch.
- [`docs/ui_arquitectura.md`](docs/ui_arquitectura.md) — arquitectura de la UI y
  guía de estilos.

---

## Test

```bash
# Levanta un simulador interno y valida escritura/lectura del adapter
.venv/bin/python tests/test_adapter.py

# Prueba contra un PLC Kinco fisico (HMI->PLC, PLC->HMI, escaneo de mapeo)
.venv/bin/python tests/test_io_hardware.py --ip 192.168.0.252 --scan
.venv/bin/python tests/test_io_hardware.py --ip 192.168.0.252 --hmi-to-plc

# Prueba de servo (pulsos + direccion + enable) y descubrimiento M/V
.venv/bin/python tests/test_servo_hardware.py --ip 192.168.0.252 --scan
.venv/bin/python tests/test_servo_hardware.py --ip 192.168.0.252 --status

# Barrido de frecuencia del servo (def. 30 kHz..40 kHz, paso 500 Hz)
.venv/bin/python tests/test_servo_sweep.py --ip 192.168.0.252
```

Guia completa de pruebas fisicas: [`docs/pruebas_plc_fisico.md`](docs/pruebas_plc_fisico.md).

---

## Seguridad

- **E-Stop** debe detener todos los actuadores de forma inmediata.
- El PLC valida que E-Stop esté desactivado antes de permitir el arranque.
- El estado de la máquina se reporta al HMI en cada ciclo de polling.
- Trabajar siempre en modo manual con las protecciones de la máquina activas
  al forzar salidas.
- El toggle de modo (MANUAL/AUTOMATIC) solo está habilitado cuando la máquina
  está en estado de RESET.

---

## Estado del Proyecto (Septiembre 2026)

### Completado
- [x] Interfaz HMI con tema oscuro industrial
- [x] Comunicación Modbus TCP con polling
- [x] Vista de Sensores con LEDs y nombres completos
- [x] Vista de Actuadores con toggles para forzar salidas
- [x] Vista Depuracion por pasos (Paso Alambre, Paso Pinza, botón PASO SIGUIENTE)
- [x] AlarmBar dinámica con timestamps y botón limpiar
- [x] ModeToggle MANUAL/AUTOMATIC con lógica de visibilidad
- [x] Panel de controles con RESET, PARO (rojo), INICIO, CONTINUO, DEBUG
- [x] Conexión desconexión visual en sidebar
- [x] Perfil generic_kinco con mapeo completo de tags

### En Progreso
- [ ] Pruebas de integración con PLC físico
- [ ] Ajuste fino de tiempos de polling

### Pendiente
- [ ] Vista Servo (reservada para future implementation)
- [ ] Validación de seguridad E-Stop en HMI
- [ ] Historial de alarmas (persistencia)
