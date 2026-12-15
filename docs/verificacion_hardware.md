# Verificacion de hardware - Maquina Ma1

Checklist para cuadrar el cableado/plano fisico con el mapa declarado en
`plc/ma1_main.il` (programa por etapas) y el completo de referencia
`plc/referencia/ma1_completo/ma1_main_completo.il`. El detalle por senal esta en
[`IO-PLC.csv`](IO-PLC.csv).

> Estado: **pendiente de verificar en campo**. El cableado no estaba hecho al
> crear este mapa; se puede ajustar el CSV y el IL a la instalacion real.

## 1. Entradas fisicas (`%I`) - banco actual

El IL espeja entradas de forma **secuencial** en `NETWORK 2`:

- `ESTOP_BTN` (NO) = `%I0.0` -> `%M32.0` (`1 = pulsado`)
- `HOME_SENSOR` = `%I0.1` -> `%M32.1`
- `IN_POSITION` = `%I0.2` -> `%M32.2`
- `B1..B4` = `%I5.3..%I5.6` -> `%M35.3..%M35.6`
- `B5` = `%I5.2` -> `%M35.2` (cuchilla dobladora termina)
- Los antiguos `S8..S23` (`%I1.x/%I2.x/%I0.3`) siguen espejados, pero **no
  estan cableados** en el banco.

- [ ] Confirmar `ESTOP_BTN` en `%I0.0` (1 = pulsado).
- [ ] Confirmar `B1..B4` en `%I5.3..%I5.6`.
- [ ] Identificar que sensor fisico corresponde a cada B1..B4.
- [ ] Confirmar `HOME` en `%I0.1` e `IN_POSITION` en `%I0.2`.

## 2. Salidas fisicas (`%Q`) - Y*, M*, H*

El IL copia las salidas deseadas `%M50.0..%M52.5` a `%Q` en `NETWORK 48`:

| Salida | IL `%Q` | Modbus coil | Modulo |
|--------|---------|-------------|--------|
| Y1 | `%Q1.0` | 8 | K622S-16DT |
| Y3 | `%Q1.1` | 9 | K622S-16DT |
| Y6 | `%Q1.2` | 10 | K622S-16DT |
| Y7 | `%Q1.3` | 11 | K622S-16DT |
| Y8 | `%Q1.4` | 12 | K622S-16DT |
| Y9 | `%Q1.5` | 13 | K622S-16DT |
| Y10 | `%Q1.6` | 14 | K622S-16DT |
| Y11 | `%Q1.7` | 15 | K622S-16DT |
| Y12 | `%Q2.0` | 16 | K622S-16DT |
| Y14 | `%Q2.1` | 17 | K622S-16DT |
| Y15 | `%Q2.2` | 18 | K622S-16DT |
| Y16 | `%Q2.3` | 19 | K622S-16DT |
| Y17 | `%Q2.4` | 20 | K622S-16DT |
| Y18 | `%Q2.5` | 21 | K622S-16DT |
| Y24 | `%Q2.6` | 22 | K622S-16DT |
| Y25 | `%Q2.7` | 23 | K622S-16DT |
| M1 | `%Q3.0` | 24 | K622S-16DT (2) |
| M2 | `%Q3.1` | 25 | K622S-16DT (2) |
| M3 | `%Q3.2` | 26 | K622S-16DT (2) |
| H8 | `%Q3.3` | 27 | K622S-16DT (2), opcional |
| H3 | `%Q3.4` | 28 | K622S-16DT (2), opcional |
| Y5 | `%Q3.5` | 29 | K622S-16DT (2), opcional |
| SERVO_PULSE | `%Q0.0` | 0 | CPU transistor |
| SERVO_DIR | `%Q0.2` | 2 | CPU transistor |
| SERVO_ENABLE | `%Q0.3` | 3 | CPU transistor |

- [ ] Confirmar la asignacion de `%Q.x` de cada actuador segun el plano.
- [ ] Confirmar la base Modbus de los coils de cada modulo (`Q1.0` = coil 8,
      `Q3.0` = coil 24, etc.).
- [ ] Confirmar que `%Q0.0/%Q0.2` son las salidas de pulso/direccion del AXIS 0.
- [ ] Confirmar que `Q0.4..Q0.7` (transistores) no se usan para reles.

## 3. Paro de emergencia

El IL calcula `ESTOP_OK`:

    ESTOP_OK = NOT %I0.0 AND NOT CMD_ESTOP

El contacto **NC** del pulsador corta fisicamente la potencia (proteccion
primaria); el **NO** va a `%I0.0` para que el PLC lo detecte. No hay bypass
`%M9.1`.

- [ ] Confirmar que el E-stop NO esta en `%I0.0` (1 = pulsado).
- [ ] Confirmar que el NC corta la potencia de valvulas/servo.
- [ ] Confirmar que `CMD_ESTOP` (holding 110, 1 = activo) tambien para.
- [ ] Con E-stop activo: valvulas/motores a 0, servo `PSTOP` y `Q0.3=0`.
- [ ] En MANUAL, el forzado de valvulas/motores solo queda bloqueado por
      E-stop; el enclavamiento de alarma no impide forzar (diagnostico).

## 4. Alarmas H8 / H3 / servo / timeout

El IL calcula:

- `H8 = NOT S23` -> `%VW420` (holding 310)
- `H3 = S8` -> `%VW422` (holding 311)
- `SERVO_FAULT` -> `%VW424` (holding 312)
- `STEP_TIMEOUT` -> `%VW428` (holding 314)

- [ ] Confirmar la polaridad de S23 (presion) y S8 (nylon).
- [ ] Confirmar que H8/H3 paran la rutina y enclavan hasta RESET/ACK.
- [ ] Decidir si se cablean las lamparas fisicas `Q3.3/Q3.4`.

## 5. Ciclo continuo / unico

- [ ] `S4_CONTINUOUS` (holding 107) implementa el ciclo continuo.
- [ ] `S2_SINGLE` (holding 108) fuerza un solo ciclo.
- [ ] Sin continuo, al terminar el ciclo la maquina queda en RESET.
