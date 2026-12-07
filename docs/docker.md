# HMI Ma1 en Docker

Empaquetado reproducible para correr en cualquier Linux con display. El
contenedor monta el socket X11 del host (funciona tambien sobre Wayland via
XWayland) y usa `network_mode: host` para hablar Modbus TCP con el PLC.

## Archivos

| Archivo | Proposito |
|---|---|
| `Dockerfile` | Imagen Debian slim con libs Qt/X11 y la app. |
| `.dockerignore` | Excluye venv, git y estado local. |
| `docker-compose.yml` | Servicios `hmi`, `core` (perfil `web`) y `simulator` (perfil `sim`). |
| `run_hmi_docker.sh` | Autoriza X11 y arranca compose. |

## Uso rapido (X11)

```bash
./run_hmi_docker.sh          # solo HMI
./run_hmi_docker.sh sim      # HMI + simulador Modbus
```

El script valida `DISPLAY`, ejecuta `xhost +si:localuser:$USER` (y lo revoca al
salir) y levanta `docker compose up --build`.

Manual equivalente:

```bash
xhost +si:localuser:$USER
docker compose up --build
xhost -si:localuser:$USER
```

El volumen `./config:/app/config` conserva `app_config.json`,
`app_config.local.json`, los perfiles y la definicion de maquina; no hace falta
rebuild para cambiar IP, perfil o reconectar.

## Servicio web headless (sin Qt)

El servicio `core` (perfil `web`) expone la API y la interfaz web sin HMI.
Es **excluyente con `hmi`**: solo un proceso puede ser dueno del PLC (cerrojo
de instancia), asi que no levantes los dos a la vez.

```bash
docker compose --profile web up -d --build core
# http://<ip-de-la-maquina>:8080
```

Primera vez, para definir el PIN de operario (se guarda hasheado en
`config/app_config.local.json`):

```bash
docker compose run --rm core python -m hmi.api --set-pin
```

Nota: el contenedor `hmi` **tambien** sirve la web en el puerto 8080 mientras
esta encendido (la lleva embebida y comparte el runtime); no hace falta el
servicio `core` en ese caso. Detalles: [`web.md`](web.md).

## Datos e historico

El volumen `./data:/app/data` conserva la base SQLite entre reinicios del
contenedor. Viene desactivada; activala con `telemetry.enabled` en
`config/app_config.local.json` y reinicia el servicio. Copia con:

```bash
docker compose exec core sqlite3 /app/data/ma1.db ".backup '/app/data/copia.db'"
```

Detalles: [`datos.md`](datos.md).

El **diagnostico** se guarda aparte en `data/logs/diagnostics.log` (texto plano,
rotacion 5 MB x 5) y tambien persiste gracias al volumen `./data`. Ver
[`diagnostico.md`](diagnostico.md).

## Wayland nativo

Si prefieres el plugin Wayland (sin XWayland):

```bash
docker run --rm -it --network host \
  -e QT_QPA_PLATFORM=wayland \
  -e WAYLAND_DISPLAY="$WAYLAND_DISPLAY" \
  -e XDG_RUNTIME_DIR=/tmp \
  -v "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY:/tmp/$WAYLAND_DISPLAY" \
  -v "$PWD/config:/app/config" \
  ma1-hmi
```

La imagen no incluye `libwayland-client` por defecto; agrega la dependencia en
el `Dockerfile` si usas esta via.

## Kiosk sin escritorio (eglfs/linuxfb)

Para una touchscreen dedicada sin entorno grafico:

```bash
docker run --rm --privileged --network host \
  --device /dev/dri --device /dev/input \
  -e QT_QPA_PLATFORM=eglfs \
  -v "$PWD/config:/app/config" \
  ma1-hmi
```

- Requiere acceso a `/dev/dri` (GPU) y `/dev/input` (touch).
- Depende del hardware; puede necesitar `libinput` y variables `QT_QPA_EGLFS_*`.
- Mas portable: usar X11 con un servidor X minimo o Wayland.

## Multi-arquitectura (amd64 + arm64)

```bash
docker buildx create --use --name ma1-builder   # una sola vez
docker buildx build --platform linux/amd64,linux/arm64 -t ma1-hmi:latest .
```

## Pruebas headless (sin display)

```bash
docker build -t ma1-hmi .
docker run --rm -e QT_QPA_PLATFORM=offscreen ma1-hmi python -m compileall -q hmi tests
docker run --rm -e QT_QPA_PLATFORM=offscreen ma1-hmi python tests/test_presenters.py
```

## Troubleshooting

- **`cannot connect to X server`**: revisa `DISPLAY`, existe
  `$HOME/.Xauthority` y que corriste `xhost`.
- **`xcb-cursor0` faltante**: la imagen ya lo incluye; si modificas el
  `Dockerfile`, no quites `libxcb-cursor0`.
- **Pantalla negra en Wayland**: usa `QT_QPA_PLATFORM=xcb` o exporta el socket
  Wayland correctamente.
- **No llega al PLC**: `network_mode: host` es lo mas simple; con red bridge
  el contenedor necesita ruta hacia la LAN del PLC.
- **Touch no responde**: con X11 lo maneja el host; en eglfs asegurate de los
  `--device /dev/input/*` y permisos.
