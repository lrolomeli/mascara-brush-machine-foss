# Plan de pruebas en KincoBuilder - Maquina Ma1

Protocolo de verificacion del programa completo de referencia
`plc/referencia/ma1_completo/ma1_main_completo.il` en KincoBuilder
(simulador / Online Monitor F6). Los numeros de `NETWORK` se refieren al IL.

> El programa de trabajo por etapas es `plc/ma1_main.il`. Para el, valida cada
> etapa segun `plc/README.md`; este plan aplica al programa completo.

> Antes de empezar: verificar el mapa `%I/%Q` y el E-stop segun
> [`verificacion_hardware.md`](verificacion_hardware.md).

## 0. Preparacion

- [ ] Cargar `plc/referencia/ma1_completo/ma1_main_completo.il` en KincoBuilder
      y compilar (0 errores).
- [ ] Descargar al PLC (o abrir el simulador).
- [ ] Abrir **Online Monitor (F6)** y vigilar: `%VW400`, `%VW402`, `%VW404`,
      `%M22.*`, `%M23.*`, `%M40.*`, `%M41.*`, `%M42.*`, `%M50.*`, `%M51.*`,
      `%M52.*`, `%Q*`, `%M70.*`.

## 1. Secuencias Alambre `AL_0..80` y Pinza `PZ_0..90`

- [ ] `MODE_MANUAL=0` (holding 104), `MODE_STEP=0` (105), E-stop libre
      (`I0.2=1`).
- [ ] Dar `CMD_START=1` (holding 100) con S14 (pinza abajo) activo.
- [ ] **Esperado**: `Paso_Alambre` recorre `0→10→20→30→40→50→60→70→80→0`
      y `Paso_Pinza` recorre `0→10→...→90→0` en paralelo.
- [ ] Verificar salidas por paso (ver `docs/ma1_flujo.md`).

## 2. Sincronizacion `AL_50` y cierre de ciclo `PZ_90`

- [ ] En `AL_50` debe **esperar** `S20` (lengueta final) **y** `S16` (pinza
      arriba) antes de pasar a `AL_60`.
- [ ] En `PZ_90` cierra el ciclo con `S13` (cepillado cortado); al activarse,
      `Auto_Y3` y `Auto_Y24` van a 0 y `Paso_Pinza=0`.

## 3. Modo paso a paso

- [ ] `MODE_STEP=1` (holding 105).
- [ ] **Esperado**: cada transicion de paso requiere un flanco de `BTN_STEP`
      (holding 109); sin el pulso, el paso se congela.
- [ ] El PLC limpia `BTN_STEP` despues de aceptarlo.

## 4. Modo manual

- [ ] `MODE_MANUAL=1` (holding 104).
- [ ] **Esperado**: la secuencia se resetea y las salidas siguen `CMD_*`
      (holding 112..131).
- [ ] Forzar `CMD_Y6=1` y comprobar que `Y6` (coil 10) se activa y `S11` pasa
      a OFF.
- [ ] `CMD_Y6=0` y comprobar que `S11` vuelve a ON.
- [ ] Con una alarma activa (H8/H3), en manual, forzar `CMD_Y6` y comprobar que
      `Y6` se activa: solo el E-stop debe bloquear el forzado.
- [ ] Pulsar **APAGAR SALIDAS** y comprobar que todos los `CMD_*` van a 0.

## 5. Paro de emergencia

- [ ] Con el ciclo en marcha, poner `I0.2=0` (o `CMD_ESTOP=1`, holding 110).
- [ ] **Esperado**: pasos a 0, `Auto_*` a 0, valvulas/motores a 0 y servo
      `PSTOP` + `Q0.3=0`.
- [ ] Las lamparas H8/H3 (`Q3.3/Q3.4`) siguen indicando su estado.

## 6. Alarmas

- [ ] H8 = `NOT S23`: con `S23=0`, `VW420=1` y la rutina se para.
- [ ] H3 = `S8`: con `S8=1`, `VW422=1` y la rutina se para.
- [ ] Fallo de servo: forzar un error de posicion; `VW424=1`, servo OFF y
      rutina parada.
- [ ] Timeout de paso: dejar un paso bloqueado > 10 s; `VW428=1`.
- [ ] RESET (holding 102) o ACK (111) limpian el enclavamiento si la condicion
      ya desaparecio.

## 7. Servo independiente

- [ ] Con la rutina parada: `CMD_ENABLE=1`, `CMD_HOME=1`, `CMD_MOVE=1` con
      `SERVO_POS`, `CMD_JOG_FWD/REV`, `CMD_STOP`.
- [ ] Con la rutina en marcha: repetir los comandos y comprobar que la rutina
      no se ve afectada.
- [ ] E-stop: el servo se detiene y `Q0.3` va a 0.

## 8. Validacion offline (antes del PLC)

- [ ] `python tests/test_io_map_consistency.py`
- [ ] `python tests/test_routine_sim.py`
- [ ] `python tests/test_adapter.py`
- [ ] `python tests/test_sim_server.py`
- [ ] `tests/run_simulator.py` modela la secuencia y el servo; sirve para
      ensayar el ciclo completo desde el HMI sin PLC.
