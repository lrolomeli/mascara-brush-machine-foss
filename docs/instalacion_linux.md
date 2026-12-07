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

El instalador pregunta antes de tocar paquetes del sistema. Al final ofrece
fijar la IP de la HMI y la del PLC (ver [Red del PLC](#red-del-plc-maquina-nueva)).

## Opciones

| Flag | Efecto |
|---|---|
| `--dry-run` | Muestra los comandos sin ejecutarlos. |
| `--no-system` | No instala paquetes del sistema; solo crea `.venv` e instala pip. |
| `--offline <dir>` | Instala dependencias desde un wheelhouse local (sin red). |
| `--with-desktop` | Crea `~/.local/share/applications/ma1-hmi.desktop`. |
| `--autostart` | Arranca el HMI al iniciar sesion. |
| `--kiosk` | Autostart + `xset s off -dpms` (sin blanking). |
| `--yes` | No pide confirmacion; usa valores por defecto en la red. |

Ejemplos:

```bash
./install.sh --dry-run                 # inspeccionar sin cambios
./install.sh --no-system               # solo entorno Python
./install.sh --kiosk --yes             # touchscreen dedicada
./install.sh --offline ./wheelhouse    # instalacion sin internet
```

## Red del PLC (maquina nueva)

Al terminar, `install.sh` pregunta si quieres fijar la IP de la HMI en la red
del PLC:

1. `IP de la HMI [192.168.0.20/24]`
2. `IP del PLC [192.168.0.252]` — por defecto, la de `config/app_config.json`
   (se guarda como override en `config/app_config.local.json`).

Aplica la IP con NetworkManager (`nmcli`) o `dhcpcd` en imagenes antiguas, sin
gateway ni DNS, y deja WiFi como ruta de internet (`never-default`).

La IP del PLC se guarda en `config/app_config.local.json` (gitignored), que
tiene prioridad sobre `app_config.json` sin modificar el fichero versionado.
El HMI carga ambos y los mezcla al arrancar.

Al final se comprueba con `ping` que el PLC responde y se muestra el comando
para volver a DHCP:

```bash
sudo nmcli connection modify "<perfil>" ipv4.method auto
sudo nmcli connection up "<perfil>"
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

## Interfaz web

El HMI incorpora la web en el mismo proceso (puerto **8080** por defecto). Si
quieres controlar la maquina **con el HMI apagado**, usa el servicio headless:

```bash
# Primera vez: PIN de operario (hash en config/app_config.local.json)
.venv/bin/python -m hmi.api --set-pin

./run_web.sh                 # http://<ip-de-la-maquina>:8080
```

- Abre el puerto en el firewall solo para la LAN de planta; no lo expongas a
  Internet sin VPN.
- `run_web.sh` y `./run_hmi.sh` son **excluyentes**: solo un proceso puede ser
  dueno del PLC (cerrojo de instancia).
- Si el HMI arranca por autostart, no actives tambien el servicio web.

Servicio systemd de ejemplo (usuario `ma1`, repo en `/home/ma1/ma1`):

```ini
[Unit]
Description=Ma1 core web (API + interfaz)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ma1
WorkingDirectory=/home/ma1/ma1
ExecStart=/home/ma1/ma1/.venv/bin/python -m hmi.api
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ma1-core
```

Detalles de acceso, API y seguridad: [`web.md`](web.md).

## Datos e historico

La recoleccion viene **desactivada**. Para empezar a guardar historico, activa
`telemetry.enabled` en `config/app_config.local.json` y reinicia:

```json
{ "telemetry": { "enabled": true } }
```

Los datos van a `data/ma1.db` (SQLite en WAL, gitignored). Copia en caliente:

```bash
sqlite3 data/ma1.db ".backup 'data/copia.db'"
```

Retencion, esquema y consultas: [`datos.md`](datos.md).

El **diagnostico** se guarda aparte, sin base de datos, en
`data/logs/diagnostics.log` (texto plano, rotacion 5 MB x 5). Ver
[`diagnostico.md`](diagnostico.md).

## Desinstalacion

```bash
./uninstall.sh          # borra .venv, lanzador y autostart
./uninstall.sh --yes
```

No se desinstalan paquetes del sistema ni se toca `config/`. Tambien pregunta
si quieres devolver la interfaz del PLC a DHCP.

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
