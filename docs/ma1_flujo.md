# Flujo y pseudocodigo - Maquina Ma1

> **Programa de referencia:** [`plc/referencia/ma1_completo/ma1_main_completo.il`](../plc/referencia/ma1_completo/ma1_main_completo.il)
> (IL para KincoBuilder, CRLF). Este documento describe el **programa completo**
> (2 ramas + servo + alarmas): diagramas de flujo, estados y pseudocodigo.
>
> El **programa de trabajo por etapas** es [`plc/ma1_main.il`](../plc/ma1_main.il);
> empieza solo con servo + entradas + forzado manual y crece añadiendo etapas en
> el bloque `NETWORK 11-34`. Cuando una etapa este validada, se puede contrastar
> con este documento y con el programa completo.

---

## 1. Diagrama de bloques del programa

```mermaid
flowchart TD
    I[Entradas %I<br/>sensores + servo + E-stop] --> M[Espejo %I -> %M]
    V[Comandos HMI %V<br/>holding] --> D[Decodificacion + flancos]
    M --> S[Seguridad<br/>E-stop / alarmas]
    D --> S
    S --> MOD[Modos<br/>AUTO / STEP / MANUAL]
    MOD --> CIC[Arranque / paro / continuo / unico]
    CIC --> SEQ[Secuencia 2 ramas<br/>Alambre + Pinza]
    SEQ --> MUX[Mux Auto/Manual]
    CIC --> SERVO[Gestor del servo<br/>independiente]
    MUX --> Q[Salidas %Q<br/>valvulas + motores]
    SERVO --> QS[Salidas servo<br/>Q0.0 / Q0.2 / Q0.3]
    SEQ --> ST[Estado %V<br/>pasos + alarmas]
    SERVO --> ST
    ST --> HMI[HMI por Modbus]
```

**Regla clave:** el servo corre en paralelo y **no** forma parte del `CASE` de
la secuencia. Se puede mandar ENABLE/HOME/MOVE/JOG/STOP en cualquier momento,
aunque la rutina este en marcha. Solo el E-stop y un fallo del servo lo paran.

---

## 2. Mapa de entradas (`%I`)

| `%I` | Senal | Modbus DI | Modulo |
|---|---|---|---|
| I0.0 | SERVO_IN_POSITION | 0 | CPU |
| I0.1 | SERVO_HOME | 1 | CPU |
| I0.2 | S1_EMERGENCY_STOP (NC, 1 = libre) | 2 | CPU |
| I0.3 | S23 presion neumatica | 3 | CPU |
| I1.0 | S8 falta cerda | 8 | K621-16DX |
| I1.1 | S9 orientador listo | 9 | K621-16DX |
| I1.2 | S10 camino libre rasuradora | 10 | K621-16DX |
| I1.3 | S11 rasuradora bajando | 11 | K621-16DX |
| I1.4 | S12 tijera arriba | 12 | K621-16DX |
| I1.5 | S13 cepillo cortado | 13 | K621-16DX |
| I1.6 | S14 pinza abajo | 14 | K621-16DX |
| I1.7 | S15 pinza fuera | 15 | K621-16DX |
| I2.0 | S16 pinza arriba | 16 | K621-16DX |
| I2.1 | S17 pinza adelante | 17 | K621-16DX |
| I2.2 | S18 entra cizalla | 18 | K621-16DX |
| I2.3 | S19 regresa cuchilla | 19 | K621-16DX |
| I2.4 | S20 lengueta final | 20 | K621-16DX |
| I2.5 | S21 peine cargado | 21 | K621-16DX |
| I2.6 | S22 alambre adelante | 22 | K621-16DX |
| I2.7 | libre | 23 | K621-16DX |

> Los modulos de entrada 2 y 3 (`I3.0..I6.7`, DI 24..55) quedan libres.

---

## 3. Mapa de salidas (`%Q`)

| `%Q` | Senal | Modbus coil | Modulo |
|---|---|---|---|
| Q0.0 | SERVO_PULSE (AXIS 0) | 0 | CPU transistor |
| Q0.2 | SERVO_DIR (AXIS 0) | 2 | CPU transistor |
| Q0.3 | SERVO_ENABLE | 3 | CPU transistor |
| Q1.0 | Y1 orientadores | 8 | K622S-16DT |
| Q1.1 | Y3 chucks | 9 | K622S-16DT |
| Q1.2 | Y6 cabezal rasurado | 10 | K622S-16DT |
| Q1.3 | Y7 tijera | 11 | K622S-16DT |
| Q1.4 | Y8 abre/cierra tijera | 12 | K622S-16DT |
| Q1.5 | Y9 sube/baja pinza | 13 | K622S-16DT |
| Q1.6 | Y10 abre/cierra pinza | 14 | K622S-16DT |
| Q1.7 | Y11 centrar pinza | 15 | K622S-16DT |
| Q2.0 | Y12 meter/sacar pinza | 16 | K622S-16DT |
| Q2.1 | Y14 rasador | 17 | K622S-16DT |
| Q2.2 | Y15 peine/dobladora | 18 | K622S-16DT |
| Q2.3 | Y16 lengueta | 19 | K622S-16DT |
| Q2.4 | Y17 cizalla | 20 | K622S-16DT |
| Q2.5 | Y18 empujar alambre | 21 | K622S-16DT |
| Q2.6 | Y24 cachador | 22 | K622S-16DT |
| Q2.7 | Y25 cachador atras | 23 | K622S-16DT |
| Q3.0 | M1 retorcido | 24 | K622S-16DT (2) |
| Q3.1 | M2 rasurado | 25 | K622S-16DT (2) |
| Q3.2 | M3 aspirado | 26 | K622S-16DT (2) |
| Q3.3 | Lampara H8 (opcional) | 27 | K622S-16DT (2) |
| Q3.4 | Lampara H3 (opcional) | 28 | K622S-16DT (2) |
| Q3.5 | Y5 sale pinza (opcional) | 29 | K622S-16DT (2) |

> La CPU (transistores) solo se usa para el servo. Q0.1 y Q0.4..Q0.7 quedan
> libres. Los modulos de salida 3 (`Q5.0..Q6.7`, coils 40..55) quedan libres.

---

## 4. Mapa `%V` (holding = `100 + VW/2`)

### 4.1 Comandos de maquina

| `%VW` | Holding | Tag | Tipo |
|---|---|---|---|
| 0 | 100 | CMD_START | pulso |
| 2 | 101 | CMD_CYCLE_STOP | pulso |
| 4 | 102 | CMD_RESET | pulso |
| 6 | 103 | MODE_AUTO | nivel |
| 8 | 104 | MODE_MANUAL | nivel |
| 10 | 105 | MODE_STEP | nivel |
| 12 | 106 | MODE_DEBUG | nivel |
| 14 | 107 | S4_CONTINUOUS | nivel |
| 16 | 108 | S2_SINGLE | nivel |
| 18 | 109 | BTN_STEP | pulso |
| 20 | 110 | CMD_ESTOP | nivel (1 = activo) |
| 22 | 111 | ACK_ALARMS | pulso |

### 4.2 Forzado manual

| `%VW` | Holding | Tag |
|---|---|---|
| 24 | 112 | CMD_Y1 |
| 26 | 113 | CMD_Y3 |
| 28 | 114 | CMD_Y5 |
| 30 | 115 | CMD_Y6 |
| 32 | 116 | CMD_Y7 |
| 34 | 117 | CMD_Y8 |
| 36 | 118 | CMD_Y9 |
| 38 | 119 | CMD_Y10 |
| 40 | 120 | CMD_Y11 |
| 42 | 121 | CMD_Y12 |
| 44 | 122 | CMD_Y14 |
| 46 | 123 | CMD_Y15 |
| 48 | 124 | CMD_Y16 |
| 50 | 125 | CMD_Y17 |
| 52 | 126 | CMD_Y18 |
| 54 | 127 | CMD_Y24 |
| 56 | 128 | CMD_Y25 |
| 58 | 129 | CMD_M1 |
| 60 | 130 | CMD_M2 |
| 62 | 131 | CMD_M3 |

### 4.3 Servo

| `%VW` | Holding | Tag |
|---|---|---|
| 70 | 135 | CMD_ENABLE |
| 72 | 136 | CMD_HOME |
| 74 | 137 | CMD_MOVE |
| 76 | 138 | CMD_JOG_FWD |
| 78 | 139 | CMD_JOG_REV |
| 80 | 140 | CMD_STOP |
| 82 | 141 | CMD_RESET_FAULT |
| 100 | 150 | SERVO_MINF |
| 102 | 151 | SERVO_TIME |
| 104/106 | 152/153 | SERVO_MAXF (`VD104`) |
| 108/110 | 154/155 | SERVO_POS (`VD108`) |
| 112 | 156 | SERVO_DIRC |
| 114 | 157 | SERVO_MODE |
| 116/118 | 158/159 | SERVO_POS_ACT (`VD116`) |
| 120 | 160 | SERVO_STATUS |
| 122 | 161 | SERVO_ERRID |

`SERVO_ERRID` (VW122): `1..5` error de parametros de la instruccion de
posicion, `80..83` error de `PHOME/PABS/PJOG/PSTOP`, `90..92` timeout de
movimiento / watchdog BUSY / watchdog STOP. Se limpia con `RESET_FAULT`.

> El estado interno del servo (`%M22.2..%M22.5` y `%M23.0..%M23.3`) se limpia
> en el primer ciclo y en `RESET_FAULT`: `%M` es memoria retenida y, sin esto,
> un BUSY o un EXEC viejo puede provocar un fallo falso (codigo 91) o un
> movimiento al arrancar.
>
> `PSTOP` no tiene salida DONE (solo ERR): la parada se pide con un pulso de
> 2 ticks y su error real, si lo hay, se lee en `%MB83` -> `VW122`.

### 4.4 Estado y alarmas

| `%VW` | Holding | Tag |
|---|---|---|
| 400 | 300 | Paso_Alambre |
| 402 | 301 | Paso_Pinza |
| 404 | 302 | MACHINE_STATE |
| 420 | 310 | H8 |
| 422 | 311 | H3 |
| 424 | 312 | SERVO_FAULT |
| 426 | 313 | SERVO_NOT_HOMED |
| 428 | 314 | STEP_TIMEOUT |

`MACHINE_STATE`: `1` idle, `2` auto, `3` paso a paso, `4` manual, `5` E-stop,
`6` alarma.

---

## 5. Rama Alambre

```mermaid
flowchart TD
    A0["0: espera S14"] -->|S14| A10["10: Y15 + Y14 + Y9"]
    A10 -->|S18| A20["20: Y17"]
    A20 -->|S21| A30["30: Y17 off + Y15 off"]
    A30 -->|S19| A40["40: Y18"]
    A40 -->|S22| A50["50: Y16<br/>sincronizacion"]
    A50 -->|"S20 AND S16"| A60["60: Y18 off + Y12"]
    A60 -->|S17| A70["70: Y14 off + Y10 + Y16 off"]
    A70 -->|T_1T5| A80["80: Y12 off"]
    A80 --> A0
```

| Paso | Accion | Avanza con |
|---|---|---|
| 0 | Espera pinza abajo | S14 |
| 10 | Y15, Y14, Y9 ON | S18 |
| 20 | Y17 ON | S21 |
| 30 | Y17 OFF, Y15 OFF | S19 |
| 40 | Y18 ON | S22 |
| 50 | Y16 ON | S20 **AND** S16 |
| 60 | Y18 OFF, Y12 ON | S17 |
| 70 | Y14 OFF, Y10 ON, Y16 OFF | T_1T5 (1.5 s) |
| 80 | Y12 OFF, fin de rama | vuelve a 0 |

En modo paso a paso cada transicion requiere un flanco de `BTN_STEP`.

---

## 6. Rama Pinza

```mermaid
flowchart TD
    P0["0: espera Alambre>=10 y T_2T5"] --> P10["10: Y3 on + Y10 off"]
    P10 -->|T_1T3| P20["20: Y11 off + Y12 off"]
    P20 -->|S15| P30["30: M1 on + Y9 off"]
    P30 -->|S10| P40["40: M2 + Y6 + Y11 on<br/>Y24 off"]
    P40 -->|T_1T1| P50["50: M2 off + Y6 off"]
    P50 -->|S11| P60["60: Y7 on"]
    P60 -->|S12| P70["70: Y8 on"]
    P70 -->|T_2T7| P80["80: Y8 off"]
    P80 -->|T_2T6| P90["90: Y7 off + Y24 on"]
    P90 -->|S13| P0
```

| Paso | Accion | Avanza con |
|---|---|---|
| 0 | Espera rama Alambre y T_2T5 | Alambre >= 10 **y** T_2T5 |
| 10 | Y3 ON, Y10 OFF | T_1T3 (1.5 s) |
| 20 | Y11 OFF, Y12 OFF | S15 |
| 30 | M1 ON, Y9 OFF | S10 (M1 para con T_2T4) |
| 40 | M2, Y6, Y11 ON; Y24 OFF | T_1T1 (3.0 s) |
| 50 | M2 OFF, Y6 OFF | S11 |
| 60 | Y7 ON | S12 |
| 70 | Y8 ON | T_2T7 (2.0 s) |
| 80 | Y8 OFF | T_2T6 (1.5 s) |
| 90 | Y7 OFF, Y24 ON | S13 (fin de ciclo) |

---

## 7. Gestor del servo (independiente)

```mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> IDLE: ENABLE + E-stop libre
    IDLE --> HOMING: HOME
    IDLE --> MOVING: MOVE
    IDLE --> JOG: JOG+ / JOG-
    HOMING --> IDLE: DONE (HOMED=1)
    MOVING --> IDLE: DONE
    JOG --> IDLE: suelta JOG o STOP
    IDLE --> STOPPING: STOP / E-stop / disable
    HOMING --> FAULT: ERR / timeout
    MOVING --> FAULT: ERR / timeout
    STOPPING --> IDLE: fin del pulso PSTOP
    FAULT --> DISABLED: RESET_FAULT
    STOPPING --> DISABLED: E-stop
```

Pseudocodigo:

```text
si E-stop o fallo:
    Q0.3 = 0; PSTOP (pulso); estado = DISABLED/FAULT

si flanco ENABLE y E-stop libre y sin fallo:
    latch_enable = 1

Q0.3 = latch_enable AND E-stop libre AND NOT fallo

si flanco HOME y Q0.3 y not busy:
    HOME_REQ = 1; busy = 1; homing = 1

si flanco MOVE y Q0.3 y not busy:
    MOVE_REQ = 1; busy = 1; moving = 1

si JOG+ o JOG- y Q0.3 y not busy:
    JOG_REQ = 1; busy = 1; jogging = 1
    DIRC = 0 para JOG+, 1 para JOG-

si suelta JOG o STOP:
    STOP_REQ = 1

si DONE:
    si homing: HOMED = 1
    limpiar REQ, busy, homing, moving, jogging

si ERR o timeout 30 s:
    FAULT = 1; HOMED = 0; Q0.3 = 0; STOP_REQ = 1

cada scan:
    VD116 = SMD212
    estado -> VW120
```

Notas:

- `PHOME` usa `MODE`/`DIRC` de `%VW114`/`%VW112` y `MINF`/`MAXF`/`TIME` de
  `%VW100`/`%VD104`/`%VW102`.
- `PABS` usa la posicion objetivo `%VD108`.
- `PJOG` usa `%VD104` y la direccion interna `%VW146` (0 = adelante, 1 = atras).
- Los comandos HOME/MOVE/STOP/RESET_FAULT son **flanco**; el PLC limpia el
  registro (`%VW`) en el flanco, **aunque la peticion no se acepte**, para evitar
  comandos stale. ENABLE y JOG son **nivel**.
- Cada instruccion tiene su **DONE/ERR separado** (`%M90.0/1` PHOME, `.2/3` PABS,
  `.4/5` PJOG, `.6` PSTOP); no se comparte un unico DONE.
- Watchdogs: `T32` (3 s) si BUSY queda sin peticion activa; `T33` (3 s) si
  STOP_REQ no termina; `T30` (30 s) para homing/moving. Cualquiera marca fallo.
- En el HMI, **MOVER escribe la POS actual** antes de lanzar `CMD_MOVE`; no hace
  falta pulsar APLICAR solo para mover. **RESET ESTADO** envia reset general +
  reset de fallo para recuperar BUSY/STOP/fallo.
- El servo no se detiene por H8/H3/timeout de paso; solo por E-stop o fallo
  propio. Si se quiere que cualquier alarma lo pare, agregar `ANDN %M3.0` a la
  condicion de `Q0.3`.

---

## 8. Modos, arranque y alarmas

```text
modo efectivo (solo se engancha en RESET):
    MANUAL = MODE_MANUAL OR (NOT MODE_AUTO AND NOT MODE_MANUAL)
    STEP   = MODE_STEP AND NOT MANUAL

arranque (flanco CMD_START):
    requiere E-stop libre, sin alarma, sin manual, pasos = 0 y S14
    CYCLE_ACTIVE = 1

paro de ciclo (CMD_CYCLE_STOP):
    CYCLE_STOP_REQ = 1
    la secuencia termina el ciclo actual y luego CYCLE_ACTIVE = 0

reset (CMD_RESET):
    pasos = 0, Auto_* = 0, CYCLE_ACTIVE = 0, alarm latch = 0

fin de ciclo:
    si NO continuo o hay paro o es unico:
        CYCLE_ACTIVE = 0
```

Alarmas:

| Alarma | Condicion | Accion |
|---|---|---|
| H8 baja presion | `NOT S23` | para rutina; valvulas/motores a 0 |
| H3 falta nylon | `S8` | para rutina; valvulas/motores a 0 |
| Fallo de servo | `ERR` de PHOME/PABS/PJOG | para rutina; servo OFF |
| Timeout de paso | paso > 10 s sin cambiar (solo AUTO) | para rutina; valvulas/motores a 0 |
| E-stop | `I0.2 = 0` o `CMD_ESTOP = 1` | para todo; servo PSTOP + OFF |

Todas las alarmas se enclavan hasta que la condicion desaparece y el operador
pulsa **RESET** (o **Limpiar** en la barra de alarmas, que envia `ACK_ALARMS`).
`SERVO_NOT_HOMED` es solo un estado informativo, no una alarma.

**Forzado manual con alarma:** en `MODE_MANUAL` la copia a `%Q` solo queda
bloqueada por el **E-stop**. El enclavamiento de alarma sigue parando la rutina,
pero no impide forzar valvulas/motores desde **Actuadores** para diagnosticar o
sacar la maquina del estado de alarma. En automatico, cualquier alarma sigue
forzando las salidas a 0.

**Actuadores:** cada tile muestra el estado del comando (`CMD_*`) y un LED
**REAL** con el estado fisico (`Y*`/`M*`). El boton **APAGAR SALIDAS** pone todos
los `CMD_*` a 0; ademas, al entrar en MANUAL se limpian automaticamente.

---

## 9. Mapa de memoria interna (`%M`)

| Grupo | Direccion | Uso |
|---|---|---|
| Comandos | `%M0.0..%M1.1`, `%M2.4` | START/STOP/RESET/MODOS/BTN_STEP |
| Seguridad | `%M0.3`, `%M2.5..%M3.7`, `%M4.7` | ESTOP_OK, ciclo, alarmas, modos, OUTPUT_ENABLE |
| Forzado | `%M12.4..%M15.5`, `%M25.0..%M25.2` | CMD_Y*/CMD_M* |
| Auto | `%M40.0..%M42.3` | salidas automaticas |
| Deseadas | `%M50.0..%M52.5` | resultado del mux |
| Timers | `%M70.0..%M70.6` | Q de T20..T26 |
| Servo | `%M22.0..%M23.7` | estado interno del servo |
| Sensores | `%M30.0..%M32.3` | espejo de %I |
