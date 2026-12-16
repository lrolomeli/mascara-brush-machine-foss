# Programas de referencia - Ma1

Estos programas **no son el programa de trabajo actual**. Se conservan como
referencia, historico y herramientas de banco. El programa activo es
[`../ma1_main.il`](../ma1_main.il).

| Carpeta | Programa | Uso | Estado |
|---|---|---|---|
| `ma1_completo/` | `ma1_main_completo.il` | Programa completo: 2 ramas + servo + alarmas | Referencia principal |
| `sub1_v1/` | `ma1_main.il` | Backup de Sub1 anterior (V5 inicial, V5 OFF en B4) | Historico |
| `test_servo/` | `test_servo.il` | Test de servo por `%V` | Validado en banco |
| `test_io/` | `test_io.il` | Comunicacion HMI <-> PLC <-> I/O | Validado en banco |
| `test_servo_pto/` | `test_servo_pto.il` | Tren de pulsos PWM standalone | Banco |
| `delta_main/` | `delta_main.st` | Ejemplo Delta DVP | Ejemplo, no usar |

Los programas antiguos (`generic_main_il`, `generic_main_st`) se conservan en
[`../legacy/`](../legacy/) solo como referencia historica. **No usar en
produccion.**

## Notas

- `ma1_completo` y `ma1_main.il` comparten el mismo mapa `%V`/Modbus y el perfil
  `generic_kinco`. El completo sirve para copiar las etapas cuando toque.
- `test_servo` y `test_io` usan KincoBuilder y CRLF.
- `generic_main_*` usan el mapa antiguo (comandos en coils/%M). En el K615S el
  area `%M` no se expone por Modbus TCP, asi que **no son aptos para produccion**
  en ese PLC.
- `delta_main` es un ejemplo de otra marca; no se usa en esta maquina.
