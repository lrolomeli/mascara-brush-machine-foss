# Mapa Modbus - Maquina Ma1 (K615S-16DT + K621/K622)

Este documento describe el mapeo entre los nombres simbolicos del HMI y las
direcciones Modbus reales del PLC Kinco. El perfil activo es
`config/plc_profiles/generic_kinco.json`.

> **Programa de trabajo:** [`plc/ma1_main.il`](../plc/ma1_main.il) (por etapas).
> **Programa completo de referencia:** [`plc/referencia/ma1_completo/ma1_main_completo.il`](../plc/referencia/ma1_completo/ma1_main_completo.il).
> **Version legible:** [`ma1_flujo.md`](ma1_flujo.md).

## 1. Reglas de direccionamiento (confirmadas en K615S-16DT)

| Area | Regla | Ejemplo |
|---|---|---|
| Coils | `%Q` desde 0 | `Q1.0` -> coil 8 |
| Discrete inputs | `%I` desde 0 | `S8 = I1.0` -> DI 8 |
| Holding registers | `100 + %VW/2` | `VW400` -> holding 300 |

- El area **`%M` no se expone por Modbus TCP** en el K615S. Por eso todos los
  comandos del HMI van en `%V` (holding).
- Kinco no admite `%VW` impares: los registros de 16 bits se direccionan en
  `VW` pares. Los `VD` ocupan dos `VW` (p. ej. `VD104` = `VW104` + `VW106`).
- La CPU (salidas de transistor) se reserva para el servo:
  `Q0.0` pulso, `Q0.2` direccion, `Q0.3` enable. Las valvulas y motores van en
  los modulos de salida a rele.

## 2. Entradas (`%I` -> discrete inputs)

> Cableado actual del banco: E-stop NO en I0.0; sensores B1..B4 en
> I5.2..I5.6. El servo sigue en I0.1 (HOME) e I0.2 (IN_POSITION).
> Los S8..S23 son del modelo antiguo y no estan cableados.

| Tag | `%I` | Modbus DI | Descripcion |
|---|---|---|---|
| ESTOP_BTN | I0.0 | 0 | Paro emergencia NO (1 = pulsado; NC corta potencia) |
| HOME_SENSOR | I0.1 | 1 | Servo home / proximidad |
| IN_POSITION | I0.2 | 2 | Servo in-position |
| S23 | I0.3 | 3 | Presion neumatica (legacy) |
| S8 | I1.0 | 8 | Falta cerda / nylon (legacy) |
| S9 | I1.1 | 9 | Orientador listo |
| S10 | I1.2 | 10 | Camino libre rasuradora |
| S11 | I1.3 | 11 | Rasuradora bajando |
| S12 | I1.4 | 12 | Tijera arriba |
| S13 | I1.5 | 13 | Cepillo cortado |
| S14 | I1.6 | 14 | Pinza abajo |
| S15 | I1.7 | 15 | Pinza fuera |
| S16 | I2.0 | 16 | Pinza arriba |
| S17 | I2.1 | 17 | Pinza adelante |
| S18 | I2.2 | 18 | Entra cizalla |
| S19 | I2.3 | 19 | Regresa cuchilla |
| S20 | I2.4 | 20 | Lengueta final de carrera |
| S21 | I2.5 | 21 | Peine cargado |
| S22 | I2.6 | 22 | Alambre adelante (legacy) |
| - | I2.7 | 23 | Libre |
| B5 | I5.2 | 42 | Cuchilla dobladora termina |
| B1 | I5.3 | 43 | Empuje adelante |
| B2 | I5.4 | 44 | Lengueta adelante |
| B3 | I5.5 | 45 | Senal para cizallar |
| B4 | I5.6 | 46 | Regreso cuchilla dobladora |

## 3. Salidas (`%Q` -> coils)

> En el banco actual: **V1 rasador de cerda = Y3/Q1.1**, **V2 cuchilla
> dobladora = Y6/Q1.2**, **V3 lengueta = Y7/Q1.3**, **V4 cizalla alambre =
> Y8/Q1.4**, **V5 bajar/empujar alambre = Y9/Q1.5**. Son etiquetas
> temporales. El resto de salidas son del modelo antiguo y no estan cableadas.

| Tag | `%Q` | Coil | Modulo |
|---|---|---|---|
| SERVO_PULSE | Q0.0 | 0 | CPU transistor |
| SERVO_DIR | Q0.2 | 2 | CPU transistor |
| SERVO_ENABLE | Q0.3 | 3 | CPU transistor |
| Y1 | Q1.0 | 8 | K622S-16DT |
| Y3 | Q1.1 | 9 | K622S-16DT |
| Y6 | Q1.2 | 10 | K622S-16DT |
| Y7 | Q1.3 | 11 | K622S-16DT |
| Y8 | Q1.4 | 12 | K622S-16DT |
| Y9 | Q1.5 | 13 | K622S-16DT |
| Y10 | Q1.6 | 14 | K622S-16DT |
| Y11 | Q1.7 | 15 | K622S-16DT |
| Y12 | Q2.0 | 16 | K622S-16DT |
| Y14 | Q2.1 | 17 | K622S-16DT |
| Y15 | Q2.2 | 18 | K622S-16DT |
| Y16 | Q2.3 | 19 | K622S-16DT |
| Y17 | Q2.4 | 20 | K622S-16DT |
| Y18 | Q2.5 | 21 | K622S-16DT |
| Y24 | Q2.6 | 22 | K622S-16DT |
| Y25 | Q2.7 | 23 | K622S-16DT |
| M1 | Q3.0 | 24 | K622S-16DT (2) |
| M2 | Q3.1 | 25 | K622S-16DT (2) |
| M3 | Q3.2 | 26 | K622S-16DT (2) |
| H8_LAMP | Q3.3 | 27 | K622S-16DT (2), opcional |
| H3_LAMP | Q3.4 | 28 | K622S-16DT (2), opcional |
| Y5 | Q3.5 | 29 | K622S-16DT (2), opcional |

## 4. Comandos del HMI (`%V` -> holding)

| Tag | `%VW` | Holding | Tipo |
|---|---|---|---|
| CMD_START | 0 | 100 | pulso |
| CMD_CYCLE_STOP | 2 | 101 | pulso |
| CMD_RESET / CMD_PAUSE | 4 | 102 | pulso |
| MODE_AUTO | 6 | 103 | nivel |
| MODE_MANUAL | 8 | 104 | nivel |
| MODE_STEP | 10 | 105 | nivel |
| MODE_DEBUG | 12 | 106 | nivel |
| S4_CONTINUOUS | 14 | 107 | nivel |
| S2_SINGLE | 16 | 108 | nivel |
| BTN_STEP | 18 | 109 | pulso |
| CMD_ESTOP | 20 | 110 | nivel |
| ACK_ALARMS | 22 | 111 | pulso |
| CMD_Y1 | 24 | 112 | nivel |
| CMD_Y3 | 26 | 113 | nivel |
| CMD_Y5 | 28 | 114 | nivel |
| CMD_Y6 | 30 | 115 | nivel |
| CMD_Y7 | 32 | 116 | nivel |
| CMD_Y8 | 34 | 117 | nivel |
| CMD_Y9 | 36 | 118 | nivel |
| CMD_Y10 | 38 | 119 | nivel |
| CMD_Y11 | 40 | 120 | nivel |
| CMD_Y12 | 42 | 121 | nivel |
| CMD_Y14 | 44 | 122 | nivel |
| CMD_Y15 | 46 | 123 | nivel |
| CMD_Y16 | 48 | 124 | nivel |
| CMD_Y17 | 50 | 125 | nivel |
| CMD_Y18 | 52 | 126 | nivel |
| CMD_Y24 | 54 | 127 | nivel |
| CMD_Y25 | 56 | 128 | nivel |
| CMD_M1 | 58 | 129 | nivel |
| CMD_M2 | 60 | 130 | nivel |
| CMD_M3 | 62 | 131 | nivel |
| CMD_STEP_PREV | 84 | 142 | pulso |
| CMD_STEP_JUMP | 86 | 143 | pulso |
| STEP_TARGET | 88 | 144 | valor |
| SUB_SELECT | 90 | 145 | valor |
| SERVO_DISABLED | 92 | 146 | nivel |

> `CMD_STEP_PREV`, `CMD_STEP_JUMP`, `STEP_TARGET` y `SUB_SELECT` son la
> interfaz de depuración de subrutinas (paso atrás, salto y subrutina activa).
> El PLC los atiende solo en STEP + DEBUG.

> Los comandos de **flanco** (START, STOP, RESET, BTN_STEP, HOME, MOVE, STOP,
> RESET_FAULT, ACK) los limpia el PLC despues de aceptarlos. El HMI solo
> escribe `1`; no necesita escribir `0`.

## 5. Servo (`%V` -> holding)

| Tag | `%VW` | Holding | Descripcion |
|---|---|---|---|
| CMD_ENABLE | 70 | 135 | Enable (nivel) |
| CMD_HOME | 72 | 136 | Home (flanco) |
| CMD_MOVE | 74 | 137 | Move absoluto (flanco) |
| CMD_JOG_FWD | 76 | 138 | Jog adelante (nivel) |
| CMD_JOG_REV | 78 | 139 | Jog atras (nivel) |
| CMD_STOP | 80 | 140 | Stop (flanco) |
| CMD_RESET_FAULT | 82 | 141 | Reset de fallo (flanco) |
| SERVO_MINF | 100 | 150 | Frecuencia inicial (Hz) |
| SERVO_TIME | 102 | 151 | Accel/decel (ms) |
| SERVO_MAXF | 104/106 | 152/153 | Frecuencia maxima (`VD104`) |
| SERVO_POS | 108/110 | 154/155 | Posicion objetivo (`VD108`) |
| SERVO_DIRC | 112 | 156 | Direccion de homing |
| SERVO_MODE | 114 | 157 | Modo de homing |
| SERVO_POS_ACT | 116/118 | 158/159 | Posicion actual (`VD116`) |
| SERVO_STATUS | 120 | 160 | 0 off, 1 idle, 2 home, 3 move, 4 jog, 5 stop, 9 fault |
| SERVO_ERRID | 122 | 161 | Codigo de error: 1-5 parametros, 80-83 PHOME/PABS/PJOG/PSTOP, 90-92 timeout/watchdog |
| SERVO_SPEED | 124 | 162 | Legacy (vista "Servo"); reservado |
| SERVO_POS_TARGET | 126 | 163 | Legacy (vista "Servo"); reservado |
| SERVO_ACTUAL_SPEED | 130 | 165 | Reservado (0) |
| SERVO_TORQUE | 132 | 166 | Reservado (0) |

> La vista **"Servo"** usa los tags reales (`CMD_*`, `SERVO_*`). La vista
> **"Servo"** es legacy y solo conserva el jog; el resto de sus controles son
> reservados.

## 6. Estado y alarmas (`%V` -> holding)

| Tag | `%VW` | Holding | Descripcion |
|---|---|---|---|
| Paso_Alambre | 400 | 300 | Paso rama alambre |
| Paso_Pinza / STEP_NUMBER | 402 | 301 | Paso rama pinza |
| MACHINE_STATE | 404 | 302 | 1 idle, 2 auto, 3 paso, 4 manual, 5 estop, 6 alarma |
| Paso_Sub3 | 406 | 303 | Paso de la subrutina 3 |
| SUB_ID | 408 | 304 | Subrutina activa en debug |
| H8 | 420 | 310 | Baja presion (`NOT S23`) |
| H3 | 422 | 311 | Falta nylon (`S8`) |
| SERVO_FAULT | 424 | 312 | Fallo del servo |
| SERVO_NOT_HOMED | 426 | 313 | Servo sin referenciar (estado) |
| STEP_TIMEOUT | 428 | 314 | Paso bloqueado > 10 s |

## 7. Secuencia de la maquina

1. **Rama Alambre** (`Paso_Alambre`): 0 -> 10 -> ... -> 80 -> 0.
2. **Rama Pinza** (`Paso_Pinza`): 0 -> 10 -> ... -> 90 -> 0.
3. **Sincronizacion**: `AL_50` espera `S20` (lengueta) y `S16` (pinza arriba).
4. **Fin de ciclo**: `PZ_90` cierra con `S13` (cepillado cortado).
5. **Servo**: modulo independiente; no participa en el `CASE`. Se controla por
   `%V` en cualquier momento. Solo E-stop o fallo del servo lo detienen.

## 8. Alarmas

Todas las alarmas paran la rutina y enclavan hasta `RESET`/`ACK`:

| Alarma | Condicion | Accion |
|---|---|---|
| H8 | `NOT S23` | Valvulas/motores a 0 |
| H3 | `S8` | Valvulas/motores a 0 |
| SERVO_FAULT | `ERR` de PHOME/PABS/PJOG | Servo OFF + rutina parada |
| STEP_TIMEOUT | Paso > 10 s sin cambiar (solo AUTO) | Valvulas/motores a 0 |
| E-stop | `I0.0 = 1` (NO pulsado) o `CMD_ESTOP = 1` | Todo a 0 + servo PSTOP/OFF |

`SERVO_NOT_HOMED` es informativo y **no** para la rutina.

**Excepcion de manual:** en `MODE_MANUAL` la copia a `%Q` solo se bloquea por
E-stop. El enclavamiento de alarma sigue parando la rutina, pero permite forzar
salidas desde **Actuadores** para diagnostico. En automatico, cualquier alarma
fuerza valvulas/motores a 0.
