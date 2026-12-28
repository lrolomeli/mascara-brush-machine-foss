# HMI Industrial — Máquina Ma1 (Cepilladora / Brush Mask)

> **Para agentes de desarrollo (vibe coding):** lee primero [`AGENTS.md`](AGENTS.md) —
> contiene la guía del proyecto con qué archivo modificar según la tarea.

HMI industrial **PLC-agnóstico** (Python + PySide6 + pymodbus) para la reprogramación
y control de una cepilladora/máscara brush ("Ma1"). Se comunica con el PLC por
**Modbus TCP** y el mapeo de variables es totalmente configurable por perfil JSON,
de modo que **cambiar de PLC no requiere tocar el código**.

El PLC ejecuta una rutina en **IL (KincoBuilder)** con dos máquinas de estado
paralelas (rama Alambre y rama Pinza), sincronizadas y con multiplexor
Auto/Manual para forzar salidas desde el HMI. El **servomotor** es un módulo
independiente que se puede controlar en cualquier momento.

---

## Características

- **HMI PLC-agnóstico**: perfiles de direccionamiento cargados desde JSON.
  Perfil actual: `generic_kinco` (Kinco K5s / **K615S 16DT**).
- **Comunicación Modbus TCP** con polling en dos ritmos (250 ms para alarmas,
  estado y servo; 1 s para sensores y salidas), reconexión automática y
  **un único dueño del enlace** (núcleo sin Qt).
- **6 pestañas de operación** en el HMI Qt (ver [Interfaz](#interfaz-hmi)).
- **Interfaz web y API REST/WebSocket** para móvil/tablet: lectura libre, mando
  con PIN y un solo operador. Ver [`docs/web.md`](docs/web.md).
- **Núcleo headless** (`python -m hmi.core`) y servicio web sin Qt
  (`./run_web.sh`) para controlar la máquina con el HMI apagado.
- **Recolección opcional en SQLite** de eventos, ciclos y telemetría, con
  retención configurable, API de historial y exportación CSV. Ver
  [`docs/datos.md`](docs/datos.md).
- **Log de diagnóstico** en texto plano con rotación y captura desde la
  pestaña (REGISTRAR / GUARDAR AHORA). Ver
  [`docs/diagnostico.md`](docs/diagnostico.md).
- **Trabajo manual con válvulas** en la pestaña Válvulas: se activa desde ahí
  con confirmación de **RESET** y PIN de operario (por defecto `0000`, cambiable
  con `--set-pin`), confirmación al activar cada válvula, LED **REAL**
  (`Y*`/`M*`), botón **APAGAR TODO** y reglas antichoque configurables.
- **Alarmas dinámicas** con timestamp en barra superior central.
- **Lector de diagnóstico Modbus** integrado (VW/VD/Q/I) con presets, AUTO y
  pausa del polling; solo lectura.
- **Sin modos visibles**: la vista activa define el comportamiento. Panel
  derecho solo con **PARO** y **RESET**.
- **Trabajo** (inicial): `CICLO CONTINUO` y `UN SOLO CICLO` (el continuo
  repite sin pausa al terminar).
- **Depuración**: ejecuta mini-rutinas completas con `PASO ADELANTE`,
  `PASO ATRÁS` e `IR AL PASO` (ver `docs/plc/minirrutinas.md`).
- **Válvulas**: control manual con PIN/reset al entrar; al salir apaga forzados.
- **Programa IL por etapas** en `plc/ma1_main.il`; programa completo de
  referencia en `plc/referencia/ma1_completo/ma1_main_completo.il` y flujo en
  `docs/ma1_flujo.md`.
- Tema oscuro industrial, pantalla completa 1920×1080.

---

## Arquitectura

```
┌────────────────────────────  HMI (Python/Qt)  ────────────────────────────┐
│  hmi/main.py        → entrada, valida maquina+perfil, arranca QApplication  │
│  hmi/ui/main_window.py → shell delgado + composicion de controladores      │
│  hmi/ui/registry.py → registro de pestanas (TabSpec + fabricas de vistas)   │
│  hmi/logic/*        → tags, machine, commands, presenters, controladores     │
│  hmi/ui/views/*     → DashboardView, ServoView, OutputsDebugView,          │
│                       SensorsView, ServoTestView, DiagnosticsView,           │
│                       SettingsView                                           │
│  hmi/ui/widgets/    → LEDs, botones, toggles, frames y displays             │
│  hmi/ui/controls_panel.py / navigation.py / alarm_bar.py → shell            │
│  hmi/core/          → núcleo sin Qt: actor Modbus, estado, lease, servicio   │
│  hmi/api/ + hmi/web/ → API REST/WebSocket e interfaz web (sin build)        │
│  hmi/comms/plc_adapter/ → perfiles + capa Modbus TCP                        │
│  hmi/comms/modbus_worker.py → puente Qt sobre el núcleo                     │
└────────────────────────────────────────────────────────────────────────────┘
                                  │  Modbus TCP
┌─────────────────────────────────▼──────────────────────────────────────────┐
│  PLC Kinco (K5s / K615S 16DT)  —  IL (KincoBuilder)                        │
│  plc/ma1_main.il → base por etapas (servo + E/S manuales)                  │
│  plc/referencia/ma1_completo/ → programa completo (2 ramas + servo)        │
└────────────────────────────────────────────────────────────────────────────┘
```

**Flujo de datos:**
1. El HMI referencia **nombres simbólicos** (`CMD_Y3`, `Paso_Pinza`, `S8`, …).
2. El archivo de perfil (`config/plc_profiles/*.json`) define la **dirección física**
   Modbus de cada nombre.
3. El `ModbusWorker` hace polling en dos grupos: crítico (alarmas, estado y
   servo) y visualización (sensores y salidas), y encola las escrituras.
4. El PLC calcula cada salida como un multiplexor `SEL(MANUAL, Auto_Yn, CMD_Yn)`:
   automático (secuencia) o forzado manual (desde el HMI).

---

## Requisitos

- Python **3.10+**
- OS: Linux (se desarrolla contra pantalla táctil 1920×1080)
- PLC con soporte Modbus TCP e IL (KincoBuilder)

### Dependencias (`requirements.txt`)

```
PySide6 >= 6.6
pymodbus >= 3.10
fastapi >= 0.115
uvicorn >= 0.30
```

> `pymodbus>=3.10` es necesario porque el codigo usa `device_id=` (antes
> `slave=`). Para desarrollo: `pip install -r requirements-dev.txt` (incluye
> pytest y ruff).

---

## Instalación

### Nativa (recomendada para la máquina real)

`install.sh` detecta la distribución (Debian/Ubuntu, Fedora/RHEL, Arch),
instala las dependencias del sistema, crea `.venv` y verifica la instalación.
Al final ofrece configurar la **IP fija de la HMI y del PLC** (ver
[`docs/instalacion_linux.md`](docs/instalacion_linux.md#red-del-plc-maquina-nueva)).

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

> Al arrancar, el HMI carga la maquina de `config/machines/ma1.json`, valida
> sus tags contra `config/plc_profiles/generic_kinco.json` y **conecta
> automáticamente** a la IP/puerto configurados. Si el PLC no responde,
> reintenta cada `plc.reconnect_ms`.
> Puedes cambiar de perfil en **Configuración**; se guarda en
> `config/app_config.local.json` (nunca en el fichero versionado).
> Para probar contra el simulador, cambia la IP/puerto a `127.0.0.1:5020` y pulsa
> **GUARDAR Y RECONECTAR**.

### 3. Interfaz web (sin Qt)

La web funciona de dos formas, y **nunca las dos a la vez**: un cerrojo de
instancia impide que dos procesos sean dueños del PLC.

- **Con el HMI encendido**: el propio HMI expone la API web en un hilo.
  Móvil y panel comparten estado y enlace Modbus.
- **Con el HMI apagado**: `./run_web.sh` arranca un servicio headless con la
  API y la web.

```bash
# Cambiar el PIN de operario (por defecto 0000; se guarda hasheado en el local)
.venv/bin/python -m hmi.api --set-pin

./run_web.sh              # http://<ip-de-la-maquina>:8080
```

La lectura es libre en la LAN. Para mandar hace falta el PIN y **tomar el
control**: solo hay un operador a la vez; el resto ve la máquina en solo
lectura. El arranque de ciclo desde web está **desactivado por defecto**
(`control.remote_start_enabled`). Detalles, API y seguridad:
[`docs/web.md`](docs/web.md).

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
| **Trabajo** | Pantalla inicial. `CICLO CONTINUO` (repite sin pausa) o `UN SOLO CICLO`. Estado breve y paso actual discreto. |
| **Depuración** | Paso a paso por mini-rutinas completas: `PASO ADELANTE`, `PASO ATRÁS`, `IR AL PASO`. Requiere RESET para entrar. |
| **Válvulas** | Único acceso al control manual: confirmación de **RESET** + **PIN** (por defecto `0000`), forzado con confirmación, LED real, **APAGAR TODO** y reglas antichoque configurables. |
| **Sensores** | Vista en vivo de todos los sensores en tarjetas con LED y nombres completos. |
| **Servo**            | Control del servo: estado, ENABLE/STOP/HOME/RESET, movimiento relativo por pulsos (ajuste ±1/±10/±100 y ±1000, dirección) y velocidad MAXF 5000–30000. |
| **Diagnostico**      | Lector Modbus VW/VD/Q/I, presets, AUTO y pausa del polling. Solo lectura. |
| **Configuracion**    | Perfil de PLC, IP/puerto y **Guardar y reconectar**.                         |

### Panel de Controles (lado derecho)

```
┌─────────────────────┐
│     CONTROLES        │
│  ─────────────────── │
│       PARO           │  ← 96px altura, ROJO con icono
│       RESET          │  ← 64px altura, gris con icono
└─────────────────────┘
```

**Vistas y controles:**
- El panel derecho solo tiene **PARO** y **RESET**.
- La máquina arranca en **Trabajo**. La vista activa determina el comportamiento por debajo; no hay selector de modo.
- Entrar en **Depuración**, **Válvulas** o **Servo** exige RESET; si no, se avisa y no se cambia de vista.
- **Sin PLC conectado** se pueden visitar todas las vistas en modo consulta (sin PIN ni RESET), con todos los controles de máquina deshabilitados; Configuración sigue activa para reconectar.
- **Sensores**, **Diagnóstico** y **Configuración** se abren siempre y no alteran el ciclo.
- **Válvulas**: confirmación + PIN al entrar; al salir se apagan forzados y se vuelve a automático.
- **Depuración**: sin checkbox; activa el paso a paso automáticamente y ejecuta mini-rutinas completas.

### AlarmBar (barra superior central)

- **Visible**: solo cuando hay alarmas activas
- **Oculta**: cuando no hay alarmas
- **Botón "Limpiar"**: borra visualmente las alarmas (reaparecen si la condición física sigue activa)
- **Formato**: `⚠ Nombre Alarma HH:MM:SS`
- **Alarmas configurables**: en el banco actual, fallo de servo y timeout de
  paso. H3 (Falta Nylon) y H8 (Presión Baja) son del modelo antiguo. Cualquier
  alarma para la rutina.

---

## Perfil de PLC (JSON)

Cada perfil en `config/plc_profiles/` define el mapeo simbólico → dirección Modbus:

```json
{
  "name": "Kinco Ma1 (K615S + K621/K622)",
  "tags": {
    "CMD_START":  { "type": "holding_register", "address": 100, "description": "Boton Arranque" },
    "S13":        { "type": "discrete_input", "address": 13, "description": "Sensor cepillo cortado" },
    "CMD_Y3":     { "type": "holding_register", "address": 113, "description": "Forzado manual Y3 chucks" },
    "Paso_Pinza": { "type": "holding_register", "address": 301, "description": "Estado rama pinza" }
  }
}
```

Perfiles incluidos:
- `generic_kinco.json` — **activo**. Kinco Ma1 (K615S + K621/K622), mapa nuevo.
- `generic_modbus.json` — perfil genérico de referencia.
- `delta_dvp.json` — ejemplo Delta DVP.
- `test_kinco.json` — solo para pruebas de servo en banco.

Selecciona el perfil activo en la pestaña Configuración. El valor por defecto es
`generic_kinco` (`plc.profile` en `config/app_config.json`); al arrancar el HMI
valida la maquina y el perfil y conecta automáticamente.

La composicion de la maquina (sensores, salidas, alarmas, pestañas y presets de
diagnostico) vive en `config/machines/ma1.json`. Añadir o quitar elementos de
esas listas no requiere tocar Python.

---

## Comandos de Control (Modo)

Los comandos del HMI van en **`%V` (holding)**, porque el área `%M` no se expone
por Modbus TCP en el K615S.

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

---

## Documentación

- [`docs/modbus_generic_map.md`](docs/modbus_generic_map.md) — mapa detallado de
  variables, direcciones y secuencia de la máquina.
- [`docs/requirements.md`](docs/requirements.md) — requisitos de hardware y modos.
- [`plc/ma1_main.il`](plc/ma1_main.il) — programa de trabajo por etapas (IL,
  CRLF): servo + entradas + forzado manual + sección ETAPAS.
- [`plc/README.md`](plc/README.md) — guía del programa por etapas y referencias.
- [`plc/referencia/ma1_completo/ma1_main_completo.il`](plc/referencia/ma1_completo/ma1_main_completo.il)
  — programa completo de referencia: 2 ramas + servo + alarmas.
- [`docs/ma1_flujo.md`](docs/ma1_flujo.md) — versión legible: diagramas Mermaid,
  pseudocódigo y mapas de E/S.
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
# Bateria offline completa (pytest + scripts; excluye hardware)
./tests/run_all.sh

# Levanta un simulador interno y valida escritura/lectura del adapter
.venv/bin/python tests/test_adapter.py

# Prueba contra un PLC Kinco fisico (HMI->PLC, PLC->HMI, escaneo de mapeo)
.venv/bin/python tests/test_io_hardware.py --ip 192.168.0.252 --scan
.venv/bin/python tests/test_io_hardware.py --ip 192.168.0.252 --hmi-to-plc

# Prueba de servo (pulsos + direccion + enable) y descubrimiento M/V
.venv/bin/python tests/test_servo_hardware.py --ip 192.168.0.252 --scan
.venv/bin/python tests/test_servo_hardware.py --ip 192.168.0.252 --status

# Servo: prueba contra PLC fisico (enable, move, jog)
```

Guia completa de pruebas fisicas: [`docs/pruebas_plc_fisico.md`](docs/pruebas_plc_fisico.md).

---

## Seguridad

- **E-Stop** debe detener todos los actuadores de forma inmediata.
- El PLC valida que E-Stop esté desactivado antes de permitir el arranque.
- El estado de la máquina se reporta al HMI en cada ciclo de polling.
- Trabajar siempre en modo manual con las protecciones de la máquina activas
  al forzar salidas.
- No hay modos visibles: la vista activa define el comportamiento. Para
  Depuración/Válvulas/Servo se exige RESET; el control manual pide confirmación
  y PIN de operario.

---

## Estado del Proyecto (Diciembre 2026)

### Completado
- [x] Interfaz HMI Qt con tema oscuro industrial (6 pestañas)
- [x] Comunicación Modbus TCP con polling, reconexión y cerrojo de instancia
- [x] Sensores, Actuadores (comando + LED real), Depuración por pasos, Servo,
      Servo y Diagnóstico
- [x] AlarmBar dinámica con timestamps
- [x] Modelo de máquina JSON (`config/machines/ma1.json`) validado contra el perfil
- [x] Núcleo sin Qt: runtime, estado, lease y servicio de mando
- [x] API REST/WebSocket + interfaz web con PIN y mando único
- [x] Persistencia SQLite de eventos, ciclos y telemetría (opcional)
- [x] Simulador Modbus TCP y batería offline/CI

### En Progreso
- [ ] Pruebas de integración con PLC físico
- [ ] Activar y validar la recolección en producción

### Pendiente
- [ ] TLS para la web en WiFi
- [ ] Diagnóstico y Configuración en la interfaz web
- [ ] Historial de alarmas persistente
