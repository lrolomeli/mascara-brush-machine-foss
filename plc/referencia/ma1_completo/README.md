# Ma1 completo (referencia)

Programa completo de la maquina:

- 2 ramas paralelas: Alambre y Pinza.
- Servo independiente.
- Multiplexor Auto/Manual.
- Alarmas H8/H3/fallo de servo/timeout de paso.

- **Perfil HMI:** `generic_kinco`.
- **Mapa:** `docs/modbus_generic_map.md`, `docs/IO-PLC.csv`.
- **Flujo:** `docs/ma1_flujo.md`.
- **Estado:** referencia principal para construir por etapas. No es el
  programa de trabajo actual.
- **KincoBuilder:** IL, CRLF.

Se usa para copiar las networks de secuencia, timers y alarmas al programa
[`../../ma1_main.il`](../../ma1_main.il) cuando cada etapa este cableada y
validada.
