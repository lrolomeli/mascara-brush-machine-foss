# Sub1 v1 (backup)

Copia de seguridad del programa `plc/ma1_main.il` antes de cambiar el orden de
la Subrutina 1. No es el programa activo.

## Secuencia guardada

| Paso | Salidas (V5, V2, V4, V3) | En AUTOMATICO | En PASO A PASO |
|---|---|---|---|
| 100 Reposo / Fin | 0,0,0,0 | `INICIO` | `BTN_STEP` |
| 110 V5 ON | 1,0,0,0 | inmediato | `BTN_STEP` |
| 120 V2 ON | 1,1,0,0 | B3 | `BTN_STEP` |
| 130 V4 ON | 1,1,1,0 | B5 | `BTN_STEP` |
| 140 V5, V2 y V4 OFF | 0,0,0,0 | B4 | `BTN_STEP` (salta 150) |
| 150 Espera B1 (todo OFF) | 0,0,0,0 | B1 | no se visita |
| 160 V3 ON | 0,0,0,1 | B2 | `BTN_STEP` |

- Registro: `Paso_Alambre` = `%VW400`.
- Salidas: V5=`%M40.5`, V2=`%M40.2`, V4=`%M40.4`, V3=`%M40.3`.
- Condiciones: B3=`%M35.5`, B5=`%M35.2`, B4=`%M35.6`, B1=`%M35.3`,
  B2=`%M35.4`.
- En PASO A PASO los sensores no bloquean; en AUTOMATICO si.
- Al llegar a B2 termina siempre en 100.

## Relacionados

- Commit de referencia: tag `sub1-v1`.
- El README de esta carpeta describe el estado de esa version.
