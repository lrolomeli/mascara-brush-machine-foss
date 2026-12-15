# PLC - Maquina Ma1

## Programa de trabajo

- **`ma1_main.il`** — programa principal **por etapas**.
  - IL para KincoBuilder (CRLF).
  - Perfil HMI: `generic_kinco`.
  - Mapa: `docs/modbus_generic_map.md` y `docs/IO-PLC.csv`.

### Etapa 0 (incluida)

- Servo independiente: `ENABLE`, `HOME`, `MOVE`, `JOG+/-`, `STOP`, `RESET_FAULT`.
- Espejo de todas las entradas `%I -> %M`.
- Forzado manual de las salidas configuradas (valvulas + motores) desde **Actuadores**.
- E-stop fisico: contacto NC en serie con la potencia (hardware) y contacto
  NO en `I0.0` para el PLC (1 = pulsado), mas `CMD_ESTOP` del HMI.
- Alarma de fallo de servo.
- **Debug de pasos**: registros `Paso_Sub3` y `SUB_ID`, comandos
  `CMD_STEP_JUMP`/`STEP_TARGET`/`SUB_SELECT` y saltos validados por rango.
  El catalogo de pasos vive en `config/machines/ma1.json`.
- **Sub1** en `Paso_Alambre` (`%VW400`), pasos `100..160`:
  - 110 V5 ON; 120 V2 ON; 130 V4 ON; 140 V5, V2 y V4 OFF; 150 espera B1;
    160 V3 ON; 100 Reposo/Fin.
  - En AUTO: 120 espera B3, 130 espera B5, 140 espera B4, 150 espera B1 y
    160 espera B2. B1..B4 = `I5.3..I5.6`, B5 = `I5.2`.
  - En PASO A PASO los sensores se ignoran: cada pulsacion de `BTN_STEP`
    avanza un paso y desde 140 se salta a 160.
  - Al llegar a B2 termina siempre en 100 (no reinicia solo).
- Sin timers de produccion, sin H8/H3/timeout.

### Que no incluye todavia

- Sub2, Sub3 y la sincronizacion entre subrutinas.
- Los timers de produccion.
- Las alarmas H8/H3 y el timeout de paso.
- El ciclo continuo/unico (Sub1 termina siempre en Reposo).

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
   - **Servo**: controlar el servo. **MOVER** usa la POS actual del campo;
     **RESET ESTADO** recupera BUSY/STOP/fallo.
   - **Diagnostico**: leer VW/VD/Q/I sin cerrar el HMI; pausa opcional del
     polling. `%M` no se puede leer por Modbus.
   - **Depuracion**: pasos Sub1/Sub2/Sub3, siguiente/atras, ir a paso y reset
     de secuencia. Los saltos exigen AUTOMATICO + PASO A PASO y sin CONTINUO.
     El catalogo se edita en `config/machines/ma1.json`.
4. La IP/puerto se cambian en **Configuracion** con **Guardar y reconectar**.

## Como anadir una etapa

1. Cablea la entrada y comprueba que se ve en **Sensores**.
2. Cablea la salida y pruebala en **Actuadores**.
3. Documenta el paso en `docs/banco_io.md` (salidas completas, precondiciones,
   condicion de avance, timeout y retroceso).
4. Anade el paso al catalogo de `config/machines/ma1.json`
   (`steps.subroutines`) con el mismo valor y etiqueta.
5. Anade la network en `plc/ma1_main.il`, bloque `NETWORK 11-34: ETAPAS`.
6. Patron:
   - No ejecutar en manual: `LD %M3.6` / `JMPC ETAPAS_END`.
   - Leer sensores `%M30.x` / `%M31.x`.
   - Escribir **todas** las salidas de la subrutina (`Auto_*`: `%M40.x`,
     `%M41.x`, `%M42.x`), encendidas y apagadas.
   - Condicion de avance: `LDN %M3.7` / `OR %M21.2` / `AND` sensor/timer.
   - Si hace falta, declara un `TON` propio (`T40+` Sub1, `T50+` Sub2,
     `T60+` Sub3) y usa su salida.
   - Al cambiar de subrutina en debug, escribe `SUB_ID` (`%VW408`).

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

- **E-stop actual:** el contacto **NC** corta fisicamente la potencia de
  valvulas/servo (proteccion ante fallo del PLC). El contacto **NO** va a
  `I0.0` y el PLC lo lee como `1 = pulsado`; `%M9.1` ya no se usa (no hay
  bypass).
- El E-stop NO **no es fail-safe por si solo**: si se corta el cable del NO, el
  PLC no se entera. La proteccion real es el NC en serie con la potencia.
- El **E-stop fisico** debe cortar el servo por hardware.
- En manual, las alarmas no bloquean el forzado; solo el E-stop.
- Antes de mover la maquina, comprueba que la zona esta libre.
