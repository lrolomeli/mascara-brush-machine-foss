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
| `CMD_Y1` | `Y1` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y3` | `Y3` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y5` | `Y5` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y6` | `Y6` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y7` | `Y7` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y8` | `Y8` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y9` | `Y9` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y10` | `Y10` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y11` | `Y11` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y12` | `Y12` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y14` | `Y14` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y15` | `Y15` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y16` | `Y16` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y17` | `Y17` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y18` | `Y18` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y24` | `Y24` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_Y25` | `Y25` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_M1` | `M1` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_M2` | `M2` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |
| `CMD_M3` | `M3` | ___ | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] |

## 3. Inventario de entradas

| Tag HMI | Entrada | Dispositivo | Tipo | NO/NC | Detecta | Activo en reposo | Probado |
|---|---|---|---|---|---|---|---|
| `S8` | `I1.0` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S9` | `I1.1` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S10` | `I1.2` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S11` | `I1.3` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S12` | `I1.4` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S13` | `I1.5` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S14` | `I1.6` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S15` | `I1.7` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S16` | `I2.0` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S17` | `I2.1` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S18` | `I2.2` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S19` | `I2.3` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S20` | `I2.4` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S21` | `I2.5` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S22` | `I2.6` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S23` | `I0.3` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `IN_POSITION` | `I0.0` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `HOME_SENSOR` | `I0.1` | ___ | ___ | ___ | ___ | ___ | [ ] |
| `S1_EMERGENCY_STOP` | `I0.2` | ___ | ___ | ___ | ___ | ___ | [ ] |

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
| 100 | Reposo | — | ___ | ___ | inicio | — | — | — | ___ |
| 110 | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] | ___ |
| 120 | ___ | ___ | ___ | ___ | ___ | ___ | ___ | [ ] | ___ |
| 190 | Fin Sub1 | — | ___ | ___ | `DONE1` | — | — | — | ___ |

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
| Salidas `%Q` | 0, 2, 3, 8–29 | ___ | ___ |
| Entradas `%I` | 0–3, 8–22 | ___ | ___ |
| Holding | 100–166, 300–314 | 167–299 | ___ |
| `%VW` | 0–132, 400–428 | 134–398 | ___ |

## 11. Decisiones y pendientes

- [ ] Confirmar tipo de cada válvula (monoestable / biestable).
- [ ] Rellenar la matriz antichoque.
- [ ] Definir el paso de liberación de Sub3.
- [ ] Confirmar si hay actuadores `PRE`.
- [ ] Añadir los tags de depuración al perfil y al modelo de máquina.
- [ ] Implementar Sub1 en el PLC.
- [ ] Probar Sub1 con el simulador y con la máquina.
