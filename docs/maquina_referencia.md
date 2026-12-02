# Referencia de la Máquina Ma1 (Cepilladora / Brush Mask)

Este documento consolida, en un solo lugar, la información de diseño y depuración
de los antiguos archivos `docs/ma1st.st`, `docs/ma1-rutina-debug.st`,
`docs/activacion-manual-valvula.st` y `docs/inoutmem.csv`, que fueron retirados
del repositorio.

> **Programa completo de referencia:** `plc/referencia/ma1_completo/ma1_main_completo.il`
> — 2 ramas paralelas + servo independiente + multiplexor Auto/Manual. La
> versión legible es [`ma1_flujo.md`](ma1_flujo.md). El programa de trabajo
> actual es `plc/ma1_main.il` (por etapas). Este documento es una **referencia
> histórica de diseño y depuración**; las tablas de pasos se mantienen como
> apoyo, no como código vivo.

---

## 1. Entradas / Salidas reales (de `inoutmem.csv`)

Mapeo físico real de la máquina. La lista completa de direcciones Modbus está en
[`docs/modbus_generic_map.md`](modbus_generic_map.md).

> **Mapa canónico alineado al IL:** las direcciones `%I/%Q/%M` reales y su
> estado de verificación están en [`IO-PLC.csv`](IO-PLC.csv) (fuente de verdad:
> `plc/ma1_main.il`). El plano original sin tocar quedó en
> [`IO-PLC_plano_original.csv`](IO-PLC_plano_original.csv). Las discrepancias
> están marcadas como `VERIFICAR`; ver [`verificacion_hardware.md`](verificacion_hardware.md).

### Entradas (botonera y selectores)

| Símb. | Nombre real                 | Descripción                              |
|-------|-----------------------------|------------------------------------------|
| S5    | START                       | Botón de arranque                        |
| S3    | STOP                        | Botón de paro                            |
| S1    | EMERGENCY_STOP              | Paro de emergencia (NC)                  |
| S4    | MODE_CONTINUOUS             | Selector ciclo continuo                  |
| S2    | MODE_SINGLE                 | Selector ciclo único                     |
| S_MAN | MODE_MANUAL                 | Selector modo manual                     |
| S_PASO| MODE_STEP_BY_STEP           | Selector modo paso a paso                |
| BTN_PASO | BTN_STEP                 | Botón avance único de paso               |

### Entradas (sensores)

| Símb. | Descripción                                   |
|-------|-----------------------------------------------|
| S18   | Sensor cuchilla / dobla alambre               |
| S21   | Sensor peine / fin alambre atrás              |
| S14   | Sensor pinza abajo                            |
| S9    | Sensor orientador / fin de alambre            |
| S19   | Sensor regresa dobla alambre                  |
| S22   | Sensor empuja alambre adelante                |
| S15   | Sensor pinza fuera                            |
| S10   | Sensor pinza posicionada / mitad de camino    |
| S20   | Sensor lengueta final de carrera              |
| S16   | Sensor pinza arriba                           |
| S17   | Sensor pinza adentro                          |
| S11   | Sensor rasurador bajando / posición tijera    |
| S12   | Sensor tijera arriba / cierre                 |
| S13   | Sensor cepillo cortado                        |
| S8    | Sensor de cerda                               |
| S23   | Sensor presión neumática                      |

### Salidas

| Símb.   | Descripción                                    |
|---------|------------------------------------------------|
| M1      | Motor giro principal / retorcido               |
| M2      | Motor rasurado                                 |
| M3      | Motor aspirado / succión                       |
| Y24     | Actuador peine / dobladora / cachador adelante |
| **Y25** | **Cachador atrás** (no mapeado en el perfil)   |
| Y1      | Válvula orientadores                           |
| Y17     | Válvula cizalla / alambre                      |
| Y3      | Abrir / cerrar chucks                          |
| Y18     | Empujar alambre adelante                       |
| Y10     | Abre / cierra pinza                            |
| Y11     | Centrar pinza / orientación                    |
| Y16     | Válvula lengueta                               |
| Y15     | Peine y dobladora de alambre                   |
| Y9      | Subir / bajar pinza                            |
| Y14     | Baja pinza a posición / rasador                |
| Y6      | Sube pinza / cabezal rasurado                  |
| Y12     | Sube cachador / meter o sacar pinza            |
| Y7      | Sube / baja tijera                             |
| Y8      | Abre / cierra tijera                           |
| Y_CUCH  | Y_CuchillaAlambre (cuchilla de alambre directa)|
| H8      | Alarma baja presión                            |
| H3      | Alarma nylon                                   |

### Temporizadores (TON)

| Símb. | Tiempo | Función                                        |
|-------|--------|------------------------------------------------|
| T27   | 2.5 s  | Arranque y orientación                         |
| T114  | 1.5 s  | Agarre y apertura pinza                        |
| T4    | 1.0 s  | Salida pinza                                   |
| T1    | 3.0 s  | Rasurado motor M2                              |
| T5    | 2.0 s  | Corte tijera / final                           |

---

## 2. Diseño original — dos ramas paralelas (de `ma1st.st`)

Estructura implementada en `plc/referencia/ma1_completo/ma1_main_completo.il` (la versión completa,
con las correcciones anotadas abajo). `Paso_Alambre` (izquierda, alambre/cerda)
y `Paso_Pinza` (derecha, pinza/giro) avanzan en paralelo y se sincronizan.

### Rama Alambre (`Paso_Alambre`)

| Paso | Acción / salidas                        | Condición para avanzar       |
|------|-----------------------------------------|------------------------------|
| 0    | Espera de inicio                        | `S5_START AND S14`           |
| 10   | Y15, Y14, Y9 ON                         | Sensor `S18`                 |
| 20   | Y17 ON (cizalla)                        | Sensor `S21`                 |
| 30   | Y17, Y15 OFF                            | Sensor `S19`                 |
| 40   | Y18 ON (empuja alambre)                 | Sensor `S22`                 |
| 50   | Y16 ON (lengueta) — **sincronización**  | `S20 (lengueta) AND S16 (pinza arriba)` |
| 60   | Y18 OFF, Y12 ON                         | Sensor `S17`                 |
| 70   | Y14 OFF, Y10 ON, Y16 OFF                | Timer `T_1T5`                |
| 80   | Y12 OFF — fin de ciclo alambre          | → 0                          |

### Rama Pinza (`Paso_Pinza`)

| Paso | Acción / salidas                        | Condición para avanzar       |
|------|-----------------------------------------|------------------------------|
| 0    | Espera de orientación                   | `Paso_Alambre >= 10 AND T_2T5.Q` |
| 10   | Y3 ON, Y10 OFF                          | Timer `T_1T3`                |
| 20   | Y11, Y12 OFF                            | Sensor `S15`                 |
| 30   | M1 ON, Y9 OFF                           | Sensor `S10` (M1 para con `T_2T4.Q`) |
| 40   | M2, Y6, Y11 ON; CATCHER OFF             | Timer `T_1T1` (rasurado)     |
| 50   | M2, Y6 OFF                              | Sensor `S11`                 |
| 60   | Y7 ON                                   | Sensor `S12` (tijera arriba) |
| 70   | Y8 ON (abre/cierra tijera)              | Timer `T_2T7`                |
| 80   | Y8 OFF                                  | Timer `T_2T6`                |
| 90   | Y7 OFF, CATCHER ON — **fin de ciclo**   | `S13` (cepillado cortado)    |

### Correcciones aplicadas en producción (`plc/referencia/ma1_completo/ma1_main_completo.il`)

1. **Paso 90 de `Paso_Pinza`**: en el diseño original el paso quedaba colgado
   porque dependía del temporizador `T_NEW`, consultado en un paso distinto al
   que lo activaba. Se corrigió cerrando el ciclo con el sensor **`S13`**
   (cepillado cortado).
2. Se añadió **`M3` (aspirado)** al multiplexor (solo forzable manual).
3. Se añadieron las alarmas **`H8 := NOT S23`** (baja presión) y **`H3 := S8`**
   (nylon), y se mapeó la salida física real **`Y24` (CACHADOR)** en el mux.

---

## 3. Secuencia de depuración — máquina única (de `ma1-rutina-debug.st`)

Variante **secuencial (una sola máquina de estados)** `Paso` 0–100, pensada para
depurar el ciclo de forma lineal. Es **distinta** de la lógica de 2 ramas de
producción; sirve como referencia simplificada.

| Paso | Acción / salidas                        | Condición para avanzar       |
|------|-----------------------------------------|------------------------------|
| 0    | Espera de inicio                        | `START AND EMERGENCY_STOP`   |
| 10   | Y14, Y24 ON (arranque)                  | Timer `T27` (2.5 s)          |
| 20   | Y11 ON (orientación)                    | Sensor `S14`                 |
| 30   | Y3 ON (chucks)                          | Timer `T114` (1.5 s)         |
| 40   | Y10 ON (apertura pinza)                 | Timer `T4` (1.0 s)           |
| 50   | Y5 ON (salida pinza)                    | Sensor `S15`                 |
| 60   | M1, Y6 ON (giro y subida)               | Sensor `S10`                 |
| 70   | M2 ON (rasurado)                        | Timer `T1` (3.0 s)           |
| 80   | (preparación tijera)                    | Sensor `S11`                 |
| 90   | Y7, Y8 ON (corte tijera)                | Timer `T5` (2.0 s)           |
| 100  | Y12 ON (disparo final)                  | Sensor `S9` → `MODE_CONTINUOUS ? 10 : 0` |

Indicador de retención: `Falla_Bloqueante := (Paso > 0) AND NOT CondicionSiguiente`.

---

## 4. Forzado manual de cada salida (de `activacion-manual-valvula.st`)

Programa de diagnóstico para **activar cada salida una a una** desde el HMI.
La pestaña **"Actuadores"** del HMI materializa este modo. Requiere
`MODE_MANUAL` ON y usa el multiplexor:

    Yn := SEL(MODE_MANUAL, Auto_YN, CMD_YN)

Salidas forzables (`CMD_*`, holding escritos por el HMI):

Y1, Y3, Y5, Y6, Y7, Y8, Y10, Y11, Y12, Y14, Y15, Y16, Y17, Y18, Y24, Y25,
M1, M2 y M3.

> Nota: este esquema usa **`CMD_Y5`** (sale pinza); el perfil `generic_kinco.json`
> incluye `CMD_Y5` y `Y5` para soportarlo.

---

## 5. Correspondencia Actuador → Sensor(es) → Timer (simulación)

Documentación del simulador (`tests/run_simulator.py`). El simulador ejecuta la
**rutina del PLC** (`plc/referencia/ma1_completo/ma1_main_completo.il`, ver Sección 2) sobre una **planta
física** modelada: cada actuador tiene posiciones (fwd/home) y sensores por
posición, con tiempos de carrera (`TRAVEL`). Los sensores que gobierna un
actuador aparecen en ambas posiciones; el valor de la posición contraria se
aplica al cambiar de posición.

### 5.1 Sensores por Posición

| Actuador | Fwd (ON)                | Home (OFF)                    | Notas |
|----------|-------------------------|-------------------------------|-------|
| Y1  | S9                      | —                             | orientador |
| Y5  | S15                     | —                             | comparte S15 con Y11 |
| Y6  | — (S11 OFF)             | S11                           | rasurado: baja y regresa |
| Y7  | S12, S13 OFF            | S13                           | tijera: S12 arriba / S13 cepillado cortado |
| Y8  | —                       | —                             | sin sensor (timer) |
| Y10 | —                       | —                             | sin sensor (timer) |
| Y11 | S15 OFF                 | S15                           | púa pinza |
| Y12 | S17                     | —                             | pinza adelante (`S17` se activa en fwd) |
| Y14 | —                       | —                             | sin sensor (timer) |
| Y15 | S18, S21, S19 OFF       | S19                           | pasa previa |
| Y16 | S20                     | —                             | lengüeta (fwd rápido) |
| Y17 | —                       | —                             | sin sensor (timer) |
| Y18 | S22                     | —                             | pelador |
| Y24 | —                       | —                             | catcher (timer) |
| M1/M2/M3 | —                   | —                             | motores (sin sensor) |

> **Corrección de polaridad vs. doc antiguo:** `Y12` activa `S17` en fwd (no es
> "S17 en posición inicial"), `Y15` tiene `S18/S21` en fwd y `S19` en home (no
> al revés), y `Y7` además gobierna `S13` en su posición home.

### 5.2 Lógica de Y9 (3 Posiciones)

Y9 controla el cilindro múltiple de la pinza con sensor en cada posición:

| Acción | Tiempo | Sensores Activos |
|--------|--------|------------------|
| Y9=ON (subiendo) | 0.0s | S14=OFF, S10=OFF, S16=OFF |
| | 0.5s | S10=ON, S16=OFF (intermedio) |
| | 1.0s | S10=OFF, S16=ON (arriba) |
| Y9=OFF (bajando) | 0.0s | S16=OFF |
| | 2.2s | S10=ON (intermedio, después de T_2T4) |
| | 2.8s | S10=OFF, S14=ON (abajo = home) |

- **S10 es solo lectura** — no activa nada directamente, pero la secuencia
  de la máquina lo usa como condición para avanzar (Paso_Pinza 30→40).
- La bajada pasa por S10 **después** de `T_2T4` (2.0s) para respetar el
  apagado de `M1` en el ST.

### 5.3 Tiempos (PT reales del ST y carreras de planta)

TON de la rutina (PT reales de `ma1_main.il`; ver Sección 2 del simulador):

| Timer | PT    | Condición IN          | Usado en     |
|-------|-------|-----------------------|--------------|
| T_2T5 | 2.5 s | Paso_Alambre = 10     | Pinza 0→10   |
| T_1T3 | 1.5 s | Paso_Pinza = 10       | Pinza 10→20  |
| T_2T4 | 2.0 s | Paso_Pinza = 30       | apaga M1     |
| T_1T1 | 3.0 s | Paso_Pinza = 40       | Pinza 40→50  |
| T_1T5 | 1.5 s | Paso_Alambre = 70     | Alambre 70→80 |
| T_2T7 | 2.0 s | Paso_Pinza = 70*      | Pinza 70→80  |
| T_2T6 | 1.5 s | Paso_Pinza = 80       | Pinza 80→90  |

\* Desviación del simulador: el ST gatea `T_2T7` con `Paso_Pinza = 60` pero lo
consume en el 70; al salir de 60 el TON se reinicia y `Q` queda FALSO (cuelga).
En el simulador se gatea en el paso que lo espera (70).

Carreras de planta (`TRAVEL` en `tests/run_simulator.py`): Y1/Y5/Y6/Y7/Y8/Y10/
Y12/Y14/Y17/Y24 = 0.4s, Y11 = 0.3s, Y16 = 0.1s, Y18 = 0.2s, y
`Y15 = {"fwd": 2.6, "home": 0.3}`. Y9: 0.5/1.0 (subida), 2.2/2.8 (bajada).

El ciclo completo dura aproximadamente **14 segundos**.

### 5.4 Alarmas y Paro de Emergencia

| Alarma | Tag Modbus | Condición Física | Control en el simulador |
|--------|------------|------------------|-------------------------|
| Baja presión | H8 | `NOT S23` | `h8` (default AUTO) |
| Falta nylon | H3 | `S8` | `h3` (default AUTO) |
| E-Stop | S1 | NC físico | `e` (default libre/ON) |

### 5.5 Estados Iniciales de Sensores (al arrancar el simulador)

| Sensor | Valor | Descripción |
|--------|-------|-------------|
| S8  | OFF | Sensor de cerda/nylon (ON = alarma H3) |
| S14 | ON  | Pinza abajo (home, Y9 en 0) |
| S15 | ON  | Pinza retraída (home, Y11) |
| S13 | ON  | Tijera abajo / cepillado cortado (home, Y7) |
| S11 | ON  | Rasurado arriba (home, Y6) |
| S19 | ON  | Pasa previa retraída (home, Y15) |
| S23 | ON  | Presencia de presión neumática |
| discreta 24 | ON | E-Stop libre (NC) |
| S16, S17, S20, S22, S9, S12 | OFF | actuadores en reposo |

### 5.6 Notas de Implementación para el Simulador

- El simulador usa `SimDevice` de pymodbus con un `action callback` que
  intercepta las lecturas **y escrituras** Modbus. Las escrituras de la HMI se
  guardan en `_coil_written`/`_reg_written` (botones, modos y forzado manual);
  los botones `CMD_START`/`CMD_CYCLE_STOP`/`BTN_STEP` se consumen como pulsos.
- Salidas físicas = coils `Y*`/`M*`. El multiplexor es
  `Yn := SEL(S_MANUAL, Auto_Yn, CMD_Yn)`.
- `M3`: en AUTO el ST no lo enciende (OFF); en manual se fuerza con `CMD_M3`.
- Al terminar el ciclo de alambre (paso 80) el simulador retrae `Y9` para que
  `S14` vuelva y el reinicio no se cuelgue (el ST no lo explicita).

Para cambiar un sensor dinámicamente desde el HMI se escribe el `CMD_*` del
actuador correspondiente en modo manual (pestaña "Depar. Salidas").