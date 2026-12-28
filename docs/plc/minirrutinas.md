# Mini-rutinas de la Ma1

Una **mini-rutina** es la unidad funcional mínima que se ejecuta completa en
la vista **Depuración**. Puede incluir varias fases del registro
`Paso_Alambre` (`%VW400`), varios actuadores, sensores y esperas.

- En **Trabajo** y en automático, las mini-rutinas se encadenan solas.
- En **Depuración**, `PASO ADELANTE` arma y ejecuta una mini-rutina completa;
  al terminar se detiene en la siguiente mini-rutina.
- `PASO ATRÁS` vuelve al inicio de la mini-rutina anterior.
- `IR AL PASO` salta al inicio de la mini-rutina elegida.

No se inventan nombres: cada mini-rutina se identifica por `MRn` y una
descripción breve de lo que ocurre.

## Subrutina 1

| Mini-rutina | Fases | Descripción | Salidas | Sensores / fin |
|---|---|---|---|---|
| **MR1** | 100 → 110 → 120 | **Doblado del alambre** | 100: todo OFF · 110: V2 · 120: V2 + V4 | 100→110: `START` o `BTN_STEP` · 110 espera **B3** · 120 espera **B5** (fin MR1) |
| **MR2** | 130 | **Regresa la cuchilla** | Todo OFF | Espera **B4** (pasa a MR3) |
| **MR3** | 140 | **Se empuja el alambre hacia la lengüeta** | V5 | Espera **B1** (pasa a MR4) |
| **MR4** | 150 | **La lengüeta empuja el alambre hacia la zona de armado** | V5 + V3 | Espera **B2** (en automático: 100 o 110 si ciclo continuo) |

### Rutina compuesta

- **MR2 + MR3 + MR4** forman el transporte del alambre hacia la cerda.
- **Subrutina 1 completa** = MR1 (doblado) + MR2 + MR3 + MR4 (transporte).

## Actuadores y sensores

### Actuadores

| Código | Nombre | Salida física | Comando HMI | Memoria PLC |
|---|---|---|---|---|
| V1 | Rasador de cerda (no usada en Sub1) | Q1.1 / Y3 | `CMD_Y3` | `%M40.0` |
| V2 | Cuchilla dobladora | Q1.2 / Y6 | `CMD_Y6` | `%M40.2` |
| V3 | Lengüeta | Q1.3 / Y7 | `CMD_Y7` | `%M40.3` |
| V4 | Cizalla alambre | Q1.4 / Y8 | `CMD_Y8` | `%M40.4` |
| V5 | Bajar alambre y empujarlo adelante | Q1.5 / Y9 | `CMD_Y9` | `%M40.5` |

### Sensores

| Código | Nombre | Entrada | Memoria PLC |
|---|---|---|---|
| B1 | Empuje adelante | I5.3 | `%M35.3` |
| B2 | Lengüeta adelante | I5.4 | `%M35.4` |
| B3 | Señal para cizallar | I5.5 | `%M35.5` |
| B4 | Regreso cuchilla dobladora | I5.6 | `%M35.6` |
| B5 | Cuchilla dobladora termina | I5.2 | `%M35.2` |

## Comportamiento en Depuración (PLC)

- `%M3.7` = depuración activa (`MODE_STEP` efectivo, se engancha en RESET).
- `%M25.3` = mini-rutina armada por `BTN_STEP` (`%M21.2`) en espera de su
  sensor de fin.
- MR1: al pulsar `PASO ADELANTE` en 100/110/120, el PLC pasa de 100 a 110 y
  avanza con **B3** y **B5** hasta llegar a 130.
- MR2/MR3/MR4: al pulsar `PASO ADELANTE` se arma la mini-rutina y espera su
  sensor (**B4**, **B1**, **B2**); al cumplirse avanza a la siguiente y se
  desarma.
- Salir de Depuración o pulsar `RESET` desarma y limpia `%M3.7`.

## Ciclo continuo

Con `S4_CONTINUOUS` (`%M1.0`) activo, al completar MR4 con **B2** el paso 150
pasa directamente a 110 (inicio de MR1) sin pausa. Sin continuo pasa a 100.
`PARO`, `RESET`, alarma o E-stop cortan el ciclo continuo.

## Cómo añadir una mini-rutina

1. Añadir/tener las fases necesarias en `plc/ma1_main.il` (bloque `NETWORK 11`),
   dejando claras salidas, sensores, condición de fin y estado seguro.
2. Declarar la mini-rutina en `config/machines/ma1.json` dentro de
   `steps.mini_routines`:
   ```json
   { "id": "MR5", "sub": 1, "label": "Descripción de lo que ocurre",
     "entry": 160, "steps": [160, 170] }
   ```
   `entry` debe ser una fase de `steps` y estar en la subrutina indicada; las
   fases no pueden repetirse entre mini-rutinas.
3. Actualizar este documento y `docs/banco_io.md`.
4. Probar en automático y en Depuración (adelante, atrás e ir al paso).
