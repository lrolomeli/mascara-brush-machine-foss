# Instalacion nativa en Linux

Script `install.sh` que detecta la distribucion, instala dependencias,
crea `.venv` y deja el HMI listo. Alternativa a Docker, recomendada para la
maquina industrial real (usa GPU y touch/input directos).

## Requisitos

- Debian/Ubuntu, Fedora/RHEL o Arch (y derivados: Manjaro, CachyOS).
- Python **3.10+** (el script verifica; `pip` y `venv` los instala si faltan).
- `sudo` disponible (o ejecutar como root).
- Entorno grafico X11 o Wayland para la GUI.

> Alpine/openSUSE no estan soportados por el script nativo (los wheels de
> PySide6 requieren glibc). Usa Docker en ese caso: ver `docs/docker.md`.

## Uso rapido

```bash
git clone <repo>
cd ma1
./install.sh
./run_hmi.sh
```

El instalador pregunta antes de tocar paquetes del sistema.

## Opciones

| Flag | Efecto |
|---|---|
| `--dry-run` | Muestra los comandos sin ejecutarlos. |
| `--no-system` | No instala paquetes del sistema; solo crea `.venv` e instala pip. |
| `--offline <dir>` | Instala dependencias desde un wheelhouse local (sin red). |
| `--with-desktop` | Crea `~/.local/share/applications/ma1-hmi.desktop`. |
| `--autostart` | Arranca el HMI al iniciar sesion. |
| `--kiosk` | Autostart + `xset s off -dpms` (sin blanking). |
| `--yes` | No pide confirmacion. |

Ejemplos:

```bash
./install.sh --dry-run                 # inspeccionar sin cambios
./install.sh --no-system               # solo entorno Python
./install.sh --kiosk --yes             # touchscreen dedicada
./install.sh --offline ./wheelhouse    # instalacion sin internet
```

## Instalacion offline

En una maquina con internet, descarga los wheels de la misma plataforma:

```bash
python3 -m pip download -r requirements.txt -d wheelhouse
```

Copia el repo + `wheelhouse/` a la maquina destino y ejecuta:

```bash
./install.sh --offline ./wheelhouse
```

## Kiosk / autostart

`--kiosk` crea un autostart que lanza el HMI a pantalla completa y desactiva
el blanking con `xset s off -dpms`. Para revertirlo:

```bash
./uninstall.sh          # borra autostart y venv
```

Si usas un gestor de sesion que ignora `~/.config/autostart`, crea un servicio
systemd de usuario que ejecute `run_hmi.sh`.

## Desinstalacion

```bash
./uninstall.sh          # borra .venv, lanzador y autostart
./uninstall.sh --yes
```

No se desinstalan paquetes del sistema ni se toca `config/`.

## Verificacion

```bash
./install.sh --no-system
QT_QPA_PLATFORM=offscreen .venv/bin/python -m compileall -q hmi tests
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_presenters.py
./run_hmi.sh
```

## Troubleshooting

- **`xcb-cursor0` / `QXcbConnection`**: falta `libxcb-cursor0` (Debian) o
  `xcb-util-cursor` (Arch/Fedora). Reinstala con `./install.sh`.
- **Wayland**: Qt elige Wayland si esta disponible; si da problemas, fuerza
  X11/XWayland con `QT_QPA_PLATFORM=xcb ./run_hmi.sh`.
- **`Cannot connect to X server`**: ejecuta el HMI desde la sesion grafica
  (no por SSH sin `-X` ni desde una TTY).
- **Pantalla en blanco o negra**: prueba `QT_QPA_PLATFORM=xcb` y revisa la
  resolucion de la touchscreen (objetivo 1920x1080).
- **Permisos de touch**: el usuario debe pertenecer al grupo del dispositivo
  (`input`/`video` segun la distro).
