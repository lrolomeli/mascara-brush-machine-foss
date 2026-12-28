# Interfaz web y API

Control y supervisión de la Ma1 desde cualquier dispositivo de la red local:
móvil, tablet u otro PC. No requiere instalar nada en el cliente ni compilar
JavaScript: el navegador carga la interfaz que sirve la propia máquina.

> **La web no es un dispositivo de seguridad.** El paro de emergencia físico
> sigue siendo la única protección real. La web es mando y supervisión.

## Dos modos de uso (nunca a la vez)

Solo puede haber **un dueño del enlace Modbus**. Un cerrojo de instancia
(`hmi/core/instance_lock.py`) lo garantiza: el segundo proceso que arranca se
niega con un mensaje claro.

| Modo | Cómo | Qué pasa |
|---|---|---|
| **HMI encendido** | `./run_hmi.sh` | El HMI Qt atiende el panel y expone la web en un hilo. Móvil y panel comparten estado. |
| **HMI apagado** | `./run_web.sh` | Servicio headless (sin Qt): API + web. El panel no está disponible. |

```bash
# Cambiar el PIN de operario (por defecto 0000)
.venv/bin/python -m hmi.api --set-pin

# Arrancar (lee config/app_config.json + app_config.local.json)
./run_web.sh

# Forzar bind/puerto
./run_web.sh --bind 0.0.0.0 --port 8080
```

El puerto por defecto es **8080** (`web.port`). La interfaz está en
`http://<ip-de-la-maquina>:8080/`.

## Acceso y mando

- **Lectura**: libre desde la LAN (estado, sensores, alarmas, servo).
- **Mando**: PIN de operario. Por defecto es `0000` hasta que se cambie con
  `--set-pin`; se guarda **hasheado** (PBKDF2) en
  `config/app_config.local.json`, nunca en el fichero versionado. El mismo PIN
  desbloquea el modo MANUAL en el HMI Qt desde la pestaña Válvulas.
- **Un solo operador**: quien manda toma el *lease* y lo renueva cada 4 s.
  El resto ve la máquina en solo lectura. Si el operador desaparece (WiFi,
  pestaña cerrada, móvil dormido), el mando caduca solo.
- **Panel local**: siempre gana. Al primer comando del panel, reclama el mando
  al instante y la web pasa a solo lectura. El mecanismo de aviso de 30 s
  queda para una solicitud explícita de control, no para el uso normal.
- **Al perder el mando** se apagan los forzados y `DEBUG`. **No** se para un
  ciclo automático en marcha.

### Qué se puede hacer desde la web

| Acción | Condición |
|---|---|
| INICIO | AUTOMÁTICO + tener el mando + `remote_start_enabled` (off por defecto) |
| PARO | operador autenticado (no exige el mando: parar nunca se bloquea) |
| RESET | tener el mando |
| PASO | AUTOMÁTICO + tener el mando |
| Ir a paso / paso atrás | AUTOMÁTICO + PASO A PASO + sin CONTINUO + tener el mando |
| Cambiar MANUAL/AUTOMÁTICO | máquina en RESET + tener el mando |
| CONTINUO / PASO A PASO | AUTOMÁTICO + tener el mando |
| DEBUG | MANUAL y sin CONTINUO + tener el mando |
| Forzar salida | MANUAL + tener el mando, solo tags del modelo de máquina |
| Mover servo ±N pulsos | RESET, sin fallo + tener el mando, límite `servo_max_delta` |
| Diagnóstico VW/VD/Q/I | operador autenticado |

El servidor aplica las reglas aunque el botón esté oculto en el navegador.

### Arranque remoto

Por defecto **deshabilitado**. Arrancar un ciclo automático por WiFi mientras
alguien está junto a la máquina es el riesgo principal de este modo. Si se
activa (`control.remote_start_enabled: true`), hazlo con norma de planta de
zona despejada y, si es posible, con aviso sonoro/luminoso.

## API

- `GET /api/v1/state` — estado completo (máquina + mando).
- `WS /ws/state` — estado en vivo a 5 Hz.
- `POST /api/v1/login` `{"pin": "..."}` — cookie de sesión.
- `POST /api/v1/logout`, `GET /api/v1/session`.
- `POST /api/v1/control/take|release|renew`.
- `POST /api/v1/commands/{accion}` `{"params": {...}}`.
- `GET /api/v1/diagnostics/read?area=holding&address=150&count=2`.
- `GET /api/v1/health`.
- `GET /api/v1/db/status` — estado de la recolección (filas, cola, tamaño).
- `GET /api/v1/history/events|cycles|telemetry` — histórico (requiere operador).
- `GET /api/v1/export?table=events|cycles|telemetry` — CSV.
- Documentación interactiva: `/api/docs`.

La recolección viene **desactivada** (`telemetry.enabled=false`). Con ella
activa, la web muestra la tarjeta **Historial** (últimos eventos/ciclos y
descarga CSV). Detalles: [`datos.md`](datos.md).

## Configuración

En `config/app_config.json` (valores por máquina, en el local):

```json
"web":     { "enabled": true, "bind": "0.0.0.0", "port": 8080 },
"control": {
  "remote_start_enabled": false,
  "servo_max_delta": 20000,
  "servo_min_speed": 5000,
  "servo_max_speed": 30000,
  "lease_timeout_s": 10,
  "lease_request_timeout_s": 30
},
"auth": { "session_hours": 12, "max_attempts": 5, "lockout_seconds": 300 }
```

`auth.operator_pin_hash` y `auth.secret` los escribe `python -m hmi.api --set-pin`
en `config/app_config.local.json` (gitignored).

## Seguridad

- **Red de planta, no Internet.** No expongas el puerto fuera de la LAN sin VPN.
- **WiFi**: usa WPA2/3 con clave fuerte. Un PIN por HTTP se puede capturar en
  una red abierta; para endurecerlo, pon TLS (certificado autofirmado) delante
  de uvicorn.
- El servidor bloquea la IP tras `auth.max_attempts` PIN incorrectos.
- Cabeceras `nosniff`, `DENY` y `no-referrer`. Cookie `HttpOnly` + `SameSite=Strict`.
- La lectura es anónima por diseño. Si no quieres ni eso, pon la máquina en una
  VLAN de planta.

## Tests

```bash
.venv/bin/python -m pytest tests/test_api.py tests/test_core_service.py \
    tests/test_core_lease.py tests/test_web_tokens.py -q
```

Los tests usan `FakeRuntime` y `TestClient`: no necesitan PLC ni navegador.
`tests/test_web_tokens.py` impide que el CSS se desincronice de
`hmi/ui/theme/tokens.py`.
