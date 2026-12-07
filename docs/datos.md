# Recoleccion de datos

Historico local de la maquina en SQLite: eventos, ciclos y telemetria. Es
**opcional** y esta **desactivado por defecto**; cuando se activa, escribe en
un hilo aparte y nunca bloquea el polling ni el mando.

## Activar

En `config/app_config.local.json` (o en el base):

```json
{
  "telemetry": {
    "enabled": true,
    "path": "data/ma1.db",
    "rate_hz": 1,
    "retention_days": 30,
    "events_retention_days": 365,
    "cycles_retention_days": 365,
    "queue_max": 20000
  }
}
```

`enabled: false` deja todo apagado (la API de historial devuelve 503 y la web
muestra "Recoleccion desactivada"). Reinicia el HMI o `./run_web.sh` para
aplicarlo. La carpeta `data/` es local y esta en `.gitignore`.

## Que se guarda

| Tabla | Contenido |
|---|---|
| `events` | Alarmas (alta/baja), comandos aceptados y **rechazados** (con motivo), cambios de modo, mando (lease) y conexion/desconexion del PLC. |
| `cycles` | Ciclos de rutina de RESET a RESET: inicio, fin, pasos maximos, alarmas del ciclo, movimientos de servo y si termino sin alarmas. |
| `telemetry` | Serie temporal. Digitales **solo cuando cambian**; analogicos a `rate_hz`. |

### Nombres de telemetria

| Prefijo | Ejemplo | Significado |
|---|---|---|
| `sensor.` | `sensor.S8` | Sensor digital (0/1). |
| `output.` | `output.CMD_Y1` | Comando escrito por el HMI/PLC (0/1). |
| `output.real.` | `output.real.Y1` | Salida fisica real (0/1). |
| `step.` | `step.wire`, `step.grip` | Paso actual de cada rama. |
| `mode.` | `mode.manual`, `mode.in_reset` | Flags de modo. |
| `servo.` | `servo.position`, `servo.speed` | Analogicos del servo (posicion, objetivo, velocidad, par). |

Los eventos de comando guardan `actor` (cliente), `target` (accion), `value`
(parametros JSON) y `detail` (motivo del rechazo o `ok`).

> El **diagnostico** no va a esta base de datos: se escribe en texto plano en
> `data/logs/diagnostics.log` (con rotacion), para leerlo con `tail`/`grep`.
> Ver [`diagnostico.md`](diagnostico.md).

## Esquema

```text
events(id, ts_utc, kind, severity, actor, target, value, detail, seq, synced_at)
cycles(id, machine_id, start_utc, end_utc, completed, max_step_wire,
       max_step_grip, alarm_count, servo_moves, detail, seq, synced_at)
telemetry(id, ts_utc, tag, value, synced_at)
meta(key, value)
```

- Todas las fechas son **UTC ISO 8601** (`...Z`), ordenables como texto.
- SQLite en **WAL** y `synchronous=NORMAL`: buen rendimiento y resistencia a
  cortes, sin castigar la tarjeta en cada escritura.
- `seq` y `synced_at` estan reservados para el envio opcional a un servidor
  central (todavia no implementado).

## Retencion

- Telemetria: `retention_days` (30 por defecto).
- Eventos y ciclos: `events_retention_days` / `cycles_retention_days` (365).
- La purga corre cada hora dentro del hilo escritor, sin bloquear el resto.
- Si el envio central se activa en el futuro, solo se borrara lo ya sincronizado.

## Consultar y exportar

Con sesion de operario (`/api/v1/login`):

```bash
GET /api/v1/db/status
GET /api/v1/history/events?limit=50&kind=command
GET /api/v1/history/cycles?from=2026-01-01T00:00:00Z
GET /api/v1/history/telemetry?tag=servo.position&limit=1000
GET /api/v1/export?table=events        # CSV
```

En la web, la tarjeta **Historial** muestra los ultimos eventos/ciclos y
permite descargar el CSV. La telemetria se exporta por API.

Tambien puedes abrir la base directamente con cualquier herramienta SQLite,
pandas o DuckDB:

```python
import sqlite3, pandas as pd
con = sqlite3.connect("data/ma1.db")
df = pd.read_sql_query("SELECT * FROM cycles ORDER BY start_utc", con)
```

## Copias y mantenimiento

- Con el servicio parado: copia `data/ma1.db` (y `-wal`/`-shm` si existen).
- En caliente: usa `sqlite3 data/ma1.db ".backup 'copia.db'"`.
- No edites la base a mano mientras el servicio escribe.

## Limites y garantias

- La cola es acotada (`queue_max`). Si el disco no da abasto, se **descartan
  muestras de telemetria** (se cuenta en `db/status`); eventos y ciclos se
  intentan guardar siempre.
- Tras 10 fallos seguidos de escritura, la recoleccion se desactiva sola y la
  maquina sigue funcionando.
- El escritor nunca bloquea al actor Modbus: solo encola.
- `rate_hz` no debe bajar de 0.1; los digitales no dependen de el.
- En tarjetas SD, valora `retention_days` mas corto y copias periodicas.
