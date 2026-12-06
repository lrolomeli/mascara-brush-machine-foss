# PLC - Maquina Ma1

## Programa de trabajo

- **`ma1_main.il`** — programa principal **por etapas**.
  - IL para KincoBuilder (CRLF).
  - Perfil HMI: `generic_kinco`.
  - Mapa: `docs/modbus_generic_map.md` y `docs/IO-PLC.csv`.

### Etapa 0 (incluida)

- Servo independiente: `ENABLE`, `HOME`, `MOVE`, `JOG+/-`, `STOP`, `RESET_FAULT`.
- Espejo de todas las entradas `%I -> %M`.
- Forzado manual de las 20 salidas (valvulas + motores) desde **Actuadores**.
- E-stop fisico `I0.2` + `CMD_ESTOP`.
- Alarma de fallo de servo.
- Sin secuencia automatica, sin timers de produccion, sin H8/H3/timeout.

### Que no incluye todavia

- La secuencia de 2 ramas (Alambre/Pinza).
- Los timers de produccion.
- Las alarmas H8/H3 y el timeout de paso.
- El ciclo continuo/unico.

Todo eso esta en el programa completo de referencia:
`referencia/ma1_completo/ma1_main_completo.il`.

## Como cargarlo

1. Abrir KincoBuilder.
2. Crear un proyecto para **K615S-16DT** (+ modulos K621/K622).
3. Pegar el contenido de `plc/ma1_main.il` en el programa principal.
4. Compilar (0 errores) y descargar.
5. Poner el PLC en RUN.

> El archivo debe conservar **CRLF**. `.gitattributes` lo fuerza en `*.il`.

## Como probarlo con el HMI

1. `./run_hmi.sh`.
2. El HMI carga `generic_kinco` y conecta automaticamente.
3. Pestanas:
   - **Sensores**: ver entradas.
   - **Actuadores**: forzar cada salida (comando + LED REAL).
   - **Test Servo**: controlar el servo. **MOVER** usa la POS actual del campo;
     **RESET ESTADO** recupera BUSY/STOP/fallo.
   - **Diagnostico**: leer VW/VD/Q/I sin cerrar el HMI; pausa opcional del
     polling. `%M` no se puede leer por Modbus.
   - **Depuracion**: pasos a 0 hasta que anadas la secuencia.
4. La IP/puerto se cambian en **Configuracion** con **Guardar y reconectar**.

## Como anadir una etapa

1. Cablea la entrada y comprueba que se ve en **Sensores**.
2. Cablea la salida y pruebala en **Actuadores**.
3. Anade la network en `plc/ma1_main.il`, bloque `NETWORK 11-34: ETAPAS`.
4. Patron:
   - No ejecutar en manual: `LD %M3.6` / `JMPC ETAPAS_END`.
   - Leer sensores `%M30.x` / `%M31.x`.
   - Escribir `Auto_*` (`%M40.x` / `%M41.x` / `%M42.x`).
   - Si hace falta, declara un `TON` propio (p. ej. `T40`) y usa `T40.Q`.
5. Documenta la etapa en este README o en el plan de pruebas.

## Referencias

Todo lo anterior esta en [`referencia/`](referencia/README.md):

- `ma1_completo/` — programa completo 2 ramas + servo + alarmas.
- `test_servo/` — test de servo validado en banco.
- `test_io/` — test minimo de comunicacion/E-S.
- `test_servo_pto/` — generador PWM standalone.
- `delta_main/` — ejemplo Delta DVP.

Los programas antiguos `generic_main_il` y `generic_main_st` estan en
[`legacy/`](legacy/), conservados solo como referencia historica. **No usar en
produccion.**

## Seguridad

- **BYPASS TEMPORAL DE BANCO activo:** `plc/ma1_main.il` pone `%M9.1=1` en el
  init, lo que **ignora el E-stop fisico `I0.2`**. Es solo para pruebas de banco.
  Cuando conectes el E-stop real, elimina el bloque de init que hace `S %M9.1`
  (o cambialo por `R %M9.1`).
- El **E-stop fisico** debe cortar el servo por hardware.
- En manual, las alarmas no bloquean el forzado; solo el E-stop.
- Antes de mover la maquina, comprueba que la zona esta libre.
