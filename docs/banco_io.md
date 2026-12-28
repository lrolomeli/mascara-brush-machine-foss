# Banco de pruebas — rutina nueva

Documento de trabajo para cablear, programar y depurar la rutina nueva de la
Ma1. Se actualiza a mano conforme se conectan sensores y válvulas.

> **Fuente de verdad:** el PLC (`plc/ma1_main.il`). Este documento es la
> especificación legible y la bitácora. Si algo no coincide, manda el PLC.

## Cómo rellenar este documento

El orden importa: cada sección alimenta a la siguiente.

1. **Salidas (sección 2).** Una fila por actuador real. Anota el tipo de
   válvula, qué hace sin tensión, si es monoestable o biestable y qué bobina
   lo mueve en cada sentido. Mide el tiempo de carrera cuando lo tengas.
2. **Entradas (sección 3).** Una fila por sensor. Indica si es NO/NC, qué
   posición detecta y si está activo en reposo.
3. **Antichoque (sección 4).** Una regla por dependencia: "X solo puede
   moverse si Y está en ...". Si un actuador es independiente, márcalo `INDEP`
   en la sección 2 y no le pongas regla.
4. **Reparto (sección 5).** Decide qué actuadores y sensores pertenecen a
   Sub1, Sub2 y Sub3. Un actuador debe tener un dueño claro; si lo comparten,
   dilo aquí.
5. **Pasos (sección 6).** Numera de 10 en 10 (o de 100 en 100) para poder
   insertar pasos futuros sin renumerar. **Un movimiento por paso**, salvo que
   dos actuadores sean independientes y seguros en paralelo. En cada fila:
   - `Salidas (completo)`: todas las salidas de esa subrutina, encendidas y
     apagadas. No escribas solo el cambio.
   - `Precondiciones`: lo que debe estar en posición antes de energizar.
   - `Avanza`: sensor, timer o `BTN_STEP` que permite pasar al siguiente.
   - `Timeout`: tiempo máximo; si no llega, alarma.
   - `Retroceso`: qué bobina/salida deja el actuador en la posición de este
     paso al volver atrás.
   - `PRE`: marca los pasos que pueden adelantarse si sus precondiciones se
     cumplen.
6. **Cruce (sección 7).** Define el paso exacto de Sub3 que libera a Sub1 y
   Sub2, y qué significa `DONE1`, `DONE2` y `DONE3`.
7. **Catálogo del HMI.** Copia los mismos valores y etiquetas a
   `config/machines/ma1.json` (`steps.subroutines`). El HMI usa ese catálogo
   para el selector, "paso atrás" y las validaciones. Si cambias un paso en el
   Markdown, cámbialo también ahí y en el PLC.
8. **Programa PLC.** Con la tabla cerrada se escribe un network por paso:
   comparar el registro, fijar las salidas completas, evaluar la condición y
   mover al siguiente paso. Los timers van reservados por subrutina.

Reglas para que la secuencia sea segura:

- Ningún paso debe depender del **orden** del programa: si necesita una
  posición, se escribe en `Precondiciones`.
- El paso 0 (o el de reposo) debe dejar el actuador en su posición segura.
- Si un actuador puede moverse antes, se marca `PRE`; si no, espera.
- No mezcles en el mismo paso dos actuadores que puedan chocar.
- Todo paso necesita timeout, aunque sea largo.
- Los sensores mandan; los timers son respaldo cuando no hay sensor.


## 0. Reglas de diseño

1. **Pasos autocontenidos.** Cada paso declara el estado completo de las
   salidas de su subrutina (ON y OFF), no solo los cambios. Así avanzar,
   retroceder o saltar solo cambia el número de paso.
2. **Enclavamientos explícitos.** Cada actuador que dependa de la posición de
   otro lleva su regla antichoque escrita en la tabla de pasos y en el PLC.
   No se asume nada por el orden del programa.
3. **Actuadores independientes.** Los que pueden moverse sin esperar a otros
   se marcan como `INDEP`; si además pueden adelantarse, se marcan `PRE`.
4. **Pre-movimientos.** Un `PRE` puede ejecutarse antes de su paso nominal si
   sus enclavamientos se cumplen; sigue perteneciendo a la subrutina y se
   documenta como paso propio o como acción temprana.
5. **Debug secuencial.** En depuración se ejecuta Sub1 → Sub2 → Sub3, un paso
   por pulsación. En producción, Sub1 y Sub2 van en paralelo y Sub3 arranca
   cuando ambas terminan.
6. **Cruce por paso de liberación.** Sub3 habilita a Sub1/Sub2 al llegar a un
   paso concreto (`SUB3_RELEASE_STEP`). Sub3 termina su unidad sin esperar.
7. **Seguridad en el PLC.** El HMI puede validar y avisar, pero el PLC es quien
   impide energizar una salida si falta una precondición. En debug, un salto a
   un paso bloqueado se rechaza y se muestra el enclavamiento pendiente.
8. **Depuración sin recompilar.** `MODE_STEP` y `MODE_DEBUG` activan la
   depuración; a 0, el mismo programa produce en automático.
9. **Pruebas sin servo.** Marca **SERVO NO INSTALADO (sin servo)** en la
   pestaña Servo: el PLC ignora alarmas y comandos de servo; el E-stop y las
   válvulas siguen funcionando. Desmárcalo al reconectar el servo.

## 1. Estado del banco

| Campo | Valor |
|---|---|
| Fecha de montaje | ___ |
| PLC / CPU | K615S-16DT |
| Módulos | ___ |
| Programa cargado | `plc/ma1_main.il` (versión ___) |
| Perfil HMI | `generic_kinco` |
| Responsable | ___ |
| Observaciones | ___ |

## 2. Inventario de salidas

Tipo de válvula: `5/2 mono`, `5/2 bi`, `3/2`, motor, etc.
Reposo: posición física sin tensión.
`INDEP`: puede moverse sin depender de otro actuador.
`PRE`: puede adelantarse a su paso nominal.
`Bobina avance` / `Bobina retroceso`: solo para biestables.

| Tag HMI | Salida | Dispositivo | Tipo | Reposo | Bobina avance | Bobina retroceso | INDEP | PRE | Tiempo medido | Probado |
|---|---|---|---|---|---|---|---|---|---|---|
| `CMD_Y3` | `Y3` / Q1.1 | V1 · Rasador de cerda | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y6` | `Y6` / Q1.2 | V2 · Cuchilla dobladora | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y7` | `Y7` / Q1.3 | V3 · Lengüeta | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y8` | `Y8` / Q1.4 | V4 · Cizalla alambre | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y9` | `Y9` / Q1.5 | V5 · Bajar alambre y empujarlo adelante | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |

> Etiquetas temporales; se cambiarán cuando se cierre el nombre final.
> Añadir aquí las salidas nuevas cuando se cableen.

## 3. Inventario de entradas

| Tag HMI | Entrada | Dispositivo | Tipo | NO/NC | Detecta | Activo en reposo | Probado |
|---|---|---|---|---|---|---|---|
| `ESTOP_BTN` | `I0.0` | Paro emergencia | botón | NO | Pulsado = 1 (el NC corta potencia) | no | [ ] |
| `IN_POSITION` | `I0.2` | Servo | - | - | In-position | - | [ ] |
| `HOME_SENSOR` | `I0.1` | Servo | - | - | Home | - | [ ] |
| `B1` | `I5.3` | Empuje adelante | ___ | ___ | ___ | ___ | [ ] |
| `B2` | `I5.4` | Lengüeta adelante | ___ | ___ | ___ | ___ | [ ] |
| `B3` | `I5.5` | Señal para cizallar | ___ | ___ | ___ | ___ | [ ] |
| `B4` | `I5.6` | Regreso cuchilla dobladora | ___ | ___ | ___ | ___ | [ ] |
| `B5` | `I5.2` | Cuchilla dobladora termina | ___ | ___ | ___ | ___ | [ ] |

## 4. Reglas antichoque (dependencias entre actuadores)

Cada fila es una regla que el PLC debe cumplir antes de energizar una salida.
Añadir tantas filas como haga falta.

| Actuador que se mueve | Requiere que... | No puede moverse si... | Tipo | Notas |
|---|---|---|---|---|
| ___ | ___ está en ___ | ___ está en ___ | bloqueo | ___ |
| ___ | ___ | ___ | bloqueo | ___ |
| ___ | ___ | ___ | aviso | ___ |

> `bloqueo`: la salida no se energiza hasta que se cumpla.
> `aviso`: solo se muestra en el HMI; no impide el movimiento.
> Los actuadores `INDEP` no necesitan fila aquí.

### Reglas configurables en `config/machines/ma1.json`

Las reglas bloqueantes ya tienen soporte en el modelo (`interlocks`) y se
aplican en el HMI y en `MachineService`. **Por defecto la lista está vacía**
hasta conocer los choques reales entre válvulas. Formato:

```json
"interlocks": [
    {
        "command": "CMD_Y8",
        "requires_on": ["CMD_Y6"],
        "requires_off": ["CMD_Y9", "CMD_Y7"]
    }
]
```

- `command`: salida (comando `CMD_*`) que se quiere activar.
- `requires_on`: salidas que deben estar activas **y confirmadas** por su
  realimentación antes de permitirla.
- `requires_off`: salidas que deben estar apagadas antes de permitirla.
- Apagar una salida nunca se bloquea. En manual, el HMI muestra el motivo en
  la tarjeta y `MachineService` rechaza la escritura incompatible.
- Cuando las reglas se confirmen, hay que trasladarlas también al PLC
  (`plc/ma1_main.il`, bloque de salidas) para que sean la última barrera.

## 5. Reparto por subrutina

| Sub | Nombre | Actuadores | Sensores | Cruce | Notas |
|---|---|---|---|---|---|
| 1 | ___ | ___ | ___ | fin de unidad | ___ |
| 2 | ___ | ___ | ___ | fin de unidad | ___ |
| 3 | ___ | ___ | ___ | `SUB3_RELEASE_STEP` | ___ |

## 6. Tablas de pasos

`Salidas`: estado **completo** de las salidas de esa subrutina en ese paso.
`Precondiciones`: sensores o posiciones que deben cumplirse antes de energizar.
`Avanza`: condición para pasar al siguiente paso (sensor, timer o `BTN_STEP`).
`Retroceso`: qué debe quedar activo al volver a este paso (normalmente ya lo
define `Salidas`; se anota si hay bobina de retorno).
`PRE`: el paso puede adelantarse si sus precondiciones se cumplen.

### Sub1

| Paso | Etiqueta | Actuador | Salidas (completo) | Precondiciones | Avanza | Timeout | Retroceso | PRE | Notas |
|---|---|---|---|---|---|---|---|---|---|
| 100 | Reposo / Fin | — | V5=0, V2=0, V4=0, V3=0 | — | START o `BTN_STEP` | — | — | — | V1 no se toca |
| 110 | V2 ON | V2 | V5=0, V2=1, V4=0, V3=0 | — | AUTO **B3** (I5.5) · PASO `BTN_STEP` | — | — | — | inicio; V5 sigue OFF |
| 120 | V4 ON | V4 | V5=0, V2=1, V4=1, V3=0 | — | AUTO **B5** (I5.2) · PASO `BTN_STEP` | — | — | — | ___ |
| 130 | V2 y V4 OFF | V2, V4 | V5=0, V2=0, V4=0, V3=0 | — | AUTO **B4** (I5.6) · PASO `BTN_STEP` | — | — | — | todo OFF |
| 140 | V5 ON | V5 | V5=1, V2=0, V4=0, V3=0 | — | AUTO **B1** (I5.3) · PASO `BTN_STEP` | — | — | — | V5 se enciende en B4 |
| 150 | V3 ON | V3 | V5=1, V2=0, V4=0, V3=1 | — | AUTO **B2** (I5.4) → 100 · PASO `BTN_STEP` → 100 | — | — | — | B2 apaga V5 y V3 |

### Sub2

| Paso | Etiqueta | Actuador | Salidas (completo) | Precondiciones | Avanza | Timeout | Retroceso | PRE | Notas |
|---|---|---|---|---|---|---|---|---|---|
| 200 | Reposo | — | ___ | ___ | inicio | — | — | — | ___ |
| 210 | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] | ___ |
| 220 | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] | ___ |
| 290 | Fin Sub2 | — | ___ | ___ | `DONE2` | — | — | — | ___ |

### Sub3

| Paso | Etiqueta | Actuador | Salidas (completo) | Precondiciones | Avanza | Timeout | Retroceso | PRE | Notas |
|---|---|---|---|---|---|---|---|---|---|
| 300 | Reposo | — | ___ | `DONE1` y `DONE2` | inicio | — | — | — | ___ |
| 310 | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] | ___ |
| 330 | **Libera Sub1/Sub2** | — | ___ | ___ | ___ | — | — | — | `SUB3_RELEASE_STEP` |
| 390 | Fin Sub3 | — | ___ | ___ | `DONE3` | — | — | — | ___ |

> **Depuración (mini-rutinas)**: ver `docs/plc/minirrutinas.md`. En la vista
> Depuración cada pulsación ejecuta una mini-rutina completa con sus sensores
> internos: MR1 = 100+110+120 (Doblado del alambre); MR2 = 130 (Regresa la
> cuchilla); MR3 = 140 (Se empuja el alambre hacia la lengüeta); MR4 = 150
> (La lengüeta empuja el alambre hacia la zona de armado). MR2+MR3+MR4 forman
> el transporte del alambre hacia la cerda. En automático mandan los sensores
> B3, B5, B4, B1 y B2; con ciclo continuo B2 en 150 salta directo a 110.

> El paso de liberación es el punto donde Sub3 ya no necesita el recurso
> compartido. A partir de ahí, Sub1 y Sub2 pueden empezar la unidad siguiente.

## 7. Cruce entre subrutinas

```text
Sub1 ─┐
      ├─ DONE1 y DONE2 ──> UNIT_READY ──> arranca Sub3
Sub2 ─┘                                      │
                                             ├─ paso de liberación ──> REL12
                                             │        (Sub1/Sub2 pueden
                                             │         empezar otra unidad)
                                             └─ sigue hasta DONE3
```

| Flag | Significado |
|---|---|
| `DONE1` / `DONE2` | Sub1 / Sub2 han terminado la unidad actual |
| `UNIT_READY` | Hay una unidad terminada esperando a Sub3 |
| `REL12` | Sub3 llegó al paso de liberación |
| `SUB3_RUN` | Sub3 está procesando una unidad |
| `SUB1_RUN` / `SUB2_RUN` | Productores en marcha |

Reglas:
1. Sub1 y Sub2 arrancan juntas al inicio de ciclo.
2. Sub3 no arranca hasta `DONE1 AND DONE2`.
3. Sub1/Sub2 no empiezan otra unidad hasta `REL12` (o hasta que Sub3 esté parada).
4. Solo puede haber una unidad preparada esperando a Sub3.
5. Al terminar Sub3, si hay unidad preparada, arranca con ella.

## 8. Memoria de depuracion (implementada)

| Tag | Holding | `%V` | Tipo | Descripcion |
|---|---|---|---|---|
| `CMD_STEP_PREV` | 142 | `VW84` | pulso | Reservado; el HMI usa `CMD_STEP_JUMP` |
| `CMD_STEP_JUMP` | 143 | `VW86` | pulso | Aplicar `SUB_SELECT` + `STEP_TARGET` |
| `STEP_TARGET` | 144 | `VW88` | valor | Paso destino |
| `SUB_SELECT` | 145 | `VW90` | valor | Subrutina destino en debug |
| `SERVO_DISABLED` | 146 | `VW92` | nivel | 1 = servo no instalado (pruebas sin servo) |
| `Paso_Sub3` | 303 | `VW406` | valor | Paso de la subrutina 3 |
| `SUB_ID` | 304 | `VW408` | valor | Subrutina activa en debug |

Flags internos: `%M60.0–%M60.7` reservados para RUN/DONE/READY/REL12,
`%M61.x` para debug/hold. Timers `T40+` Sub1, `T50+` Sub2, `T60+` Sub3.

El catalogo que usa el HMI para validar pasos y mostrar etiquetas vive en
`config/machines/ma1.json` (`steps.subroutines`). Debe coincidir con las
tablas de este documento y con el PLC.

## 9. Bitácora de pruebas

| Fecha | Prueba | Sub / pasos | Resultado | Tiempo | Incidencias |
|---|---|---|---|---|---|
| ___ | I/O manual | Sensores/Actuadores | ___ | ___ | ___ |
| ___ | Sub1 paso a paso | 100 → 190 | ___ | ___ | ___ |
| ___ | Sub1 continuo | 100 → 190 | ___ | ___ | ___ |
| ___ | Cruce Sub1/Sub2 | ___ | ___ | ___ | ___ |
| ___ | Sub3 + liberación | ___ | ___ | ___ | ___ |

## 10. Direcciones libres

Anotar aquí lo que se va ocupando para no repetir.

| Área | Ocupadas | Libres | Notas |
|---|---|---|---|
| Salidas `%Q` | 0, 2, 3 (servo), 9–13 (V1–V5) | 8, 14–29 | ___ |
| Entradas `%I` | 0 (E-stop), 1 (HOME), 2 (IN_POSITION), 3, 8–22, 42–46 (B5, B1–B4) | 4–7, 23–26, 31–41, 47+ | ___ |
| Holding | 100–166, 300–314 | 167–299 | ___ |
| `%VW` | 0–146, 400–428 | 148–398 | ___ |

## 11. Decisiones y pendientes

- [ ] Identificar que válvula física es V1…V5 y su tipo (monoestable / biestable).
- [ ] Identificar que posición detecta B1…B5 (B1-B4 hechos; B5 por conectar).
- [ ] Rellenar la matriz antichoque.
- [ ] Definir el paso de liberación de Sub3.
- [ ] Confirmar si hay actuadores `PRE`.
- [x] Añadir los tags de depuración al perfil y al modelo de máquina.
- [ ] Implementar Sub1 en el PLC.
- [ ] Probar Sub1 con el simulador y con la máquina.
