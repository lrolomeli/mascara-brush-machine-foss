# Como anadir un tag, sensor, salida o alarma

## 1. Direccion Modbus

Anade el tag en `config/plc_profiles/generic_kinco.json`:

```json
"Y26": { "type": "coil", "address": 26, "description": "Salida nueva" }
```

Tipos validos:

- `coil`: salidas fisicas `%Q`.
- `discrete_input`: sensores `%I`.
- `holding_register`: comandos HMI, parametros y estado `%V`.
- `input_register`: solo lectura (no se puede escribir desde el HMI).

## 2. Composicion de la maquina

En `config/machines/ma1.json`:

- Sensor: anade `{ "tag": "S24", "label": "..." }` a `"sensors"`.
- Salida forzable: anade a `"outputs"`:
  ```json
  { "command": "CMD_Y26", "feedback": "Y26", "label": "Y26 Cachador atras" }
  ```
- Alarma: anade `{ "tag": "H9", "label": "..." }` a `"alarms"`.

El campo `feedback` es el tag del coil que refleja la salida fisica.

## 3. Validacion

Al arrancar, `MachineModel.validate(perfil)` comprueba:

- que el tag existe en el perfil;
- que el sensor es `discrete_input`;
- que el comando es `holding_register`;
- que el feedback es `coil`;
- que la alarma es `holding_register`.

Si algo falla, el HMI muestra un error claro y no arranca.

## 4. PLC y documentacion

- Si la salida es nueva, anade el multiplexor y la copia a `%Q` en
  `plc/ma1_main.il`.
- Actualiza `docs/modbus_generic_map.md` y `docs/IO-PLC.csv`.
- Ejecuta `./tests/run_all.sh`.

## 5. Direcciones

Usa direcciones libres:

- comandos HMI: holding `100+`;
- servo: `135..161`;
- pasos/estado: `300+`;
- alarmas: `310+`;
- salidas fisicas: coils `0..55`;
- sensores: discrete `0..55`.

## 6. Interfaz web

No hay que tocar JavaScript: la web se pinta desde
`MachineState.snapshot.to_dict()`, que usa el mismo modelo de maquina. Un
sensor, salida o alarma nuevo aparece automaticamente en el HMI y en la web.

Solo si el tag necesita un **comando nuevo** (no solo mostrarse) hay que
tocarlo en servidor; ver
[`como_anadir_web.md`](como_anadir_web.md).
