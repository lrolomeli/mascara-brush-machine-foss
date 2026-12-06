# Pendientes a ejecutar

Estado: mapa nuevo, programa completo de referencia y programa de trabajo por
etapas **`plc/ma1_main.il`** creados. El perfil
`generic_kinco.json` y `docs/IO-PLC.csv` ya estan alineados. Queda la
verificacion en hardware/KincoBuilder.

## 1. Mapa HMI <-> Modbus <-> PLC (offline HECHO)

- [x] Comandos del HMI en `%V` (holding), porque `%M` no se expone por Modbus
      TCP en el K615S.
- [x] Formula confirmada: `holding = 100 + %VW/2`.
- [x] Pasos en `%VW400/%VW402` -> holding **300/301**.
- [x] Servo en la CPU (Q0.0 pulso, Q0.2 dir, Q0.3 enable); valvulas/motores en
      los modulos K622S.
- [x] Perfil `config/plc_profiles/generic_kinco.json` reescrito.
- [x] `docs/IO-PLC.csv`, `docs/modbus_generic_map.md` y `docs/ma1_flujo.md`
      actualizados.
- [x] Actuadores con comando + LED **REAL** (`Y*`/`M*`), boton **APAGAR SALIDAS**
      y limpieza automatica de `CMD_*` al entrar en manual.
- [x] En manual, el forzado solo queda bloqueado por E-stop (no por alarma);
      la rutina sigue parada por alarma.
- [x] HMI: perfil por defecto en `app_config.json` (`generic_kinco`),
      auto-conexion al arrancar, IP/perfil guardados desde Configuracion y
      eliminado `hmi_state.json`.
- [x] HMI: pestana **Diagnostico** (VW/VD/Q/I, presets, AUTO y pausa del
      polling) usando la misma conexion del worker. Ver `docs/diagnostico.md`.
- [ ] Confirmar en KincoBuilder el direccionamiento de los modulos 2 y 3
      (`Q3.x..Q6.x`, `I3.x..I6.x`) y la base de coils de cada modulo.
- [ ] Confirmar que `%Q0.0/%Q0.2` son las salidas de pulso/direccion del AXIS 0
      en la CPU K615S-16DT.

## 2. Hardware - pendiente de campo

- [ ] Verificar el offset real de cada sensor S8..S23 segun el cableado nuevo
      (`S8..S15 = I1.0..I1.7`, `S16..S22 = I2.0..I2.6`, `S23 = I0.3`).
- [ ] Verificar la asignacion de `%Q` de valvulas/motores segun el plano
      (`Y* = Q1.x/Q2.x`, `M1..M3 = Q3.0..Q3.2`, `Y5 = Q3.5`).
- [ ] Confirmar que el E-stop fisico (`I0.2`, NC) se refleja en `%M32.2` y que
      `0` = emergencia activa.
- [ ] Confirmar la polaridad de H8 (`NOT S23`) y H3 (`S8`).
- [ ] **Quitar el bypass temporal de banco** (`S %M9.1` en `plc/ma1_main.il`)
      cuando se conecte el E-stop fisico `I0.2`.
- [ ] Decidir si se cablean las lamparas fisicas H8/H3 (`Q3.3/Q3.4`).

## 3. Pruebas en KincoBuilder (simulador / Online Monitor F6)

- [ ] Cargar `plc/ma1_main.il` (etapas) en KincoBuilder y compilar (0 errores).
- [ ] Cargar `plc/referencia/ma1_completo/ma1_main_completo.il` como referencia
      del programa completo.
- [ ] Secuencia Alambre `AL_0..80` y Pinza `PZ_0..90`.
- [ ] Sincronizacion `AL_50` (S20+S16) y cierre `PZ_90` (S13).
- [ ] Modo paso a paso: `MODE_STEP` congela; `BTN_STEP` avanza.
- [ ] Modo manual: `MODE_MANUAL` fuerza salidas via `CMD_*` y limpia `Auto_*`.
- [ ] E-stop: `I0.2=0` apaga valvulas/motores y deshabilita el servo.
- [ ] Alarmas: H8/H3/fallo de servo/timeout paran la rutina y enclavan hasta
      RESET/ACK.
- [ ] Servo: ENABLE/HOME/MOVE/JOG/STOP con la rutina parada y en marcha.

## 4. Documentacion - HECHO

- [x] `docs/ma1_flujo.md` con diagramas Mermaid y pseudocodigo.
- [x] `docs/modbus_generic_map.md` con el mapa nuevo.
- [x] `docs/IO-PLC.csv` con el mapa nuevo.
- [x] Guia de sintaxis Kinco en `docs/kinco/`.
- [x] Actualizar `README.md`, `AGENTS.md`, `docs/README.md` y
      `docs/arquitectura.md` al modelo de maquina + registro de pestañas.

## 5. Pruebas con PLC fisico (K615S-16DT) - EN CURSO

- [x] Guia paso a paso: [`docs/pruebas_plc_fisico.md`](pruebas_plc_fisico.md).
- [x] Programa PLC minimo de comunicacion: `plc/referencia/test_io/test_io.il` (CRLF).
- [x] Programa PLC de servo: `plc/referencia/test_servo/test_servo.il` (CRLF).
- [x] Script de comunicacion/descubrimiento: `tests/test_io_hardware.py`.
- [x] Script de servo/descubrimiento: `tests/test_servo_hardware.py`.
- [x] Perfil minimo HMI: `config/plc_profiles/test_kinco.json`.
- [x] Pestana HMI **"Test Servo"** (`hmi/ui/views/servo_test_view.py`).
- [x] Mapeo Modbus confirmado: `holding = 100 + VW/2`; `Q->coils` desde 0;
      `I->discrete` desde 0; `%M` no expuesto.
- [x] Prueba de servo por script: ENABLE, MOVE absoluto, JOG.
- [x] Barrido de frecuencia: `tests/test_servo_sweep.py`.
- [ ] Probar el programa completo de referencia
      `plc/referencia/ma1_completo/ma1_main_completo.il` en el PLC real.
- [x] Config local separada: la UI y `install.sh` escriben en
      `config/app_config.local.json`; `config/app_config.json` queda como
      plantilla versionada. Los backups antiguos ya no son necesarios.

## 5. Nucleo headless y web (HECHO, con pendientes)

- [x] Nucleo sin Qt (`hmi/core/`): actor Modbus, estado, lease y servicio.
- [x] Cerrojo de instancia: HMI y web no pueden ser duenos del PLC a la vez.
- [x] API REST/WebSocket y SPA sin build (`hmi/api/`, `hmi/web/static/`).
- [x] PIN PBKDF2, sesion HMAC, bloqueo por IP y mando unico con caducidad.
- [x] El panel local reclama el mando al instante; la web pasa a solo lectura.
- [x] Arranque de ciclo remoto desactivado por defecto.
- [x] Persistencia SQLite: eventos, ciclos y telemetria (retencion 30 dias).
- [x] API de historial y exportacion CSV, con seccion en la web.
- [ ] Activar `telemetry.enabled` en produccion y validar retencion/copias.
- [ ] Envio opcional a un servidor central (store-and-forward).
- [ ] TLS para el PIN en WiFi.
- [ ] Diagnostico y Configuracion en la interfaz web (la API ya los expone).
- [ ] Pausa del polling por cliente: hoy la del HMI es global y congela la web.

## Referencia

- Programa de trabajo: `plc/ma1_main.il` (CRLF).
- Programa completo de referencia: `plc/referencia/ma1_completo/ma1_main_completo.il`.
- Version legible: `docs/ma1_flujo.md`.
- Mapa Modbus: `docs/modbus_generic_map.md`.
- Perfil PLC: `config/plc_profiles/generic_kinco.json`.
- Mapa I/O: `docs/IO-PLC.csv`.
- Guia de sintaxis Kinco: `docs/kinco/README.md`.
- `.gitattributes` fuerza CRLF en `*.il`.
