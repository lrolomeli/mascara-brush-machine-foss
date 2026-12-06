# ADR 0001 — Separar modelo de maquina y perfil PLC

## Contexto

El HMI nacio con un unico perfil PLC y con las listas de sensores, salidas y
alarmas hardcodeadas en `hmi/logic/tags.py`. Cambiar de PLC solo requeria otro
JSON, pero cambiar la composicion de la maquina obligaba a tocar Python.

## Decision

Separar dos conceptos:

- **Perfil PLC** (`config/plc_profiles/*.json`): nombres simbolicos -> tipo y
  direccion Modbus.
- **Modelo de maquina** (`config/machines/*.json`): que tags forman la UI, que
  pestanas se muestran y que capacidades tiene la maquina.

Al arrancar se valida que el modelo y el perfil son coherentes.

## Consecuencias

- Anadir sensores/salidas/alarmas visibles no requiere Python.
- Cambiar de PLC no requiere tocar la UI si el nuevo perfil respeta los nombres.
- El arranque falla con un error claro si falta un tag o el tipo no coincide.
- Las vistas especificas (servo) siguen siendo codigo, pero se activan por
  capacidad.
