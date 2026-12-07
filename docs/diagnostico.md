# Diagnostico Modbus desde el HMI

La pestana **Diagnostico** permite leer direcciones Modbus **sin cerrar el HMI**
y sin abrir un segundo cliente. Usa la misma conexion del `ModbusWorker`.

## Que se puede leer

| Area | Direccion | Tipo | Ejemplo |
|---|---|---|---|
| `%VW` | palabra Modbus (holding) | WORD/INT | `VW420` -> holding 310 |
| `%VD` | dos palabras (32 bits) | DWORD | `VD116` -> holding 158/159 |
| `%Q` | coils | BOOL | `Q1.0` -> coil 8 |
| `%I` | discrete inputs | BOOL | `I0.1` -> discrete 1 |

> `%M` y `%MB` **no se exponen por Modbus** en el K615S. Para `%M22.7`,
> `%M24.0`, `%MB80..83`, etc. sigue siendo necesario KincoBuilder.

## Uso

1. Abre la pestana **Diagnostico** en el sidebar.
2. Elige el area (`VW`, `VD`, `Q`, `I`).
3. Escribe una lista separada por comas, espacios o saltos de linea:
   ```text
   VW404, VW420, VW422, VW424, VW428, VW120, VW122
   ```
   Tambien acepta prefijos mezclados:
   ```text
   VW420, VD116, Q1.0, I0.1
   ```
4. Pulsa **LEER**.
5. Activa **AUTO (500 ms)** para refrescar continuamente.
6. **PAUSAR HMI** detiene el polling normal del perfil; el PLC sigue ejecutando.
   La interfaz se congela y solo se actualiza la tabla de diagnostico.
   **REANUDAR** (desmarcar) vuelve al polling normal. Al salir de la pestana se
   reanuda automaticamente para no dejar el HMI congelado.

## Presets

- **Alarmas**: `VW404, VW420, VW422, VW424, VW428, VW120, VW122`
- **Servo**: `VW120, VW122, VD116, VW70, VW72, VW74, VW76, VW78, VW80, VW82`
- **E/S**: `I0.0, I0.1, I0.2, I0.3, Q1.0, Q1.1, Q2.0, Q3.0`

## Conversion `%VW` -> holding

```text
holding = 100 + VW / 2
```

- `VW420` -> **310**
- `VW404` -> **302**
- `VW120` -> **160**
- `VW74` -> **137**
- `VW80` -> **140**
- `VD116` -> **158/159** (bajo/alto)

`VW`/`VD` deben ser pares; Kinco no admite impares (`Error 041`).

## Log de texto

Las lecturas se pueden guardar en `data/logs/diagnostics.log` (texto plano,
rotacion 5 MB x 5). Una linea por valor:

```text
2026-12-07 10:15:23.123 [qt]  VW100    holding:150      word=42  0x002A  0b00101010
2026-12-07 10:15:26.501 [api:op-9f58] VW999 holding:599 word ERROR timeout de lectura
```

- `[qt]` o `[api:cliente]`: de donde vino la lectura.
- **REGISTRAR EN LOG** guarda todas las lecturas (tambien las de AUTO).
- **GUARDAR AHORA** guarda la tabla actual con la nota que escribas.
- Sin registrar, el modo `changes` solo guarda cuando cambian los valores.

`VW122` (`SERVO_ERRID`, incluido en el preset **Alarmas**) da la causa del
fallo del servo: `1..5` parametros de la instruccion, `80..83`
`PHOME/PABS/PJOG/PSTOP` y `90..92` timeout/watchdogs. Se limpia al pulsar
**RESET FALLO**.

`91` es el watchdog de BUSY: `%M22.5` activo sin operacion en curso. Tipico de
un arranque/descarga con una operacion a medias, porque `%M` es memoria
retenida. Desde la red 1 el estado del servo se limpia en el primer ciclo y
`RESET ESTADO` hace un reset completo; si vuelve a salir `91`, es un BUSY real.

`92` es el watchdog de STOP. `PSTOP` no tiene DONE: la parada es un pulso de
2 ticks y su error real se lee en `%MB83`. Con la correccion, una parada normal
no debe generar `92`; si vuelve a salir, el stop se quedo pegado.

Configuracion (`config/app_config.json`):

```json
"diagnostics_log": {
  "enabled": true,
  "path": "data/logs/diagnostics.log",
  "mode": "changes",
  "max_bytes": 5242880,
  "backups": 5
}
```

`mode`: `changes`, `all` u `off`. Para seguirlo en vivo:

```bash
tail -f data/logs/diagnostics.log
grep VW100 data/logs/diagnostics.log
```

## Seguridad

- La pestana es **solo lectura**: no escribe coils, holdings ni fuerza `%M`.
- Pausar el HMI **no para el PLC**; solo detiene el polling.
- **Aviso (modo embebido)**: la pausa del polling es del runtime compartido, asi
  que mientras el HMI la tiene activa **la web tambien deja de recibir datos**.
  Esta pendiente convertirla en una congelacion solo de la pantalla del HMI.
- Para mover la maquina sigue usando **Actuadores** o **Test Servo**.

## Desde la API web

Con el mando tomado (`/api/v1/control/take`), el operador puede leer areas
Modbus por REST:

```bash
GET /api/v1/diagnostics/read?area=holding&address=150&count=2
```

Areas validas: `holding`, `coil`, `discrete`. `address` es la direccion Modbus
cruda (aplica la formula `100 + %VW/2`) y `count` se limita a 16. Requiere
sesion de operario; es de solo lectura.
