# Como anadir una maquina o cambiar de PLC

## Cambiar de PLC manteniendo la maquina

1. Crea un perfil nuevo en `config/plc_profiles/<perfil>.json` con los mismos
   nombres simbolicos que usa `config/machines/ma1.json`.
2. Cambia `plc.profile` en `config/app_config.local.json` (o desde la pestana
   **Configuracion**).
3. Arranca el HMI: la validacion comprobara tipos y tags antes de conectar.

## Cambiar de maquina

1. Crea `config/machines/<maquina>.json` con:
   - `id`, `name`, `plc_profile`;
   - `capabilities` (`steps`, `servo`, `manual_outputs`, `diagnostics`);
   - `tabs`;
   - `sensors`, `outputs`, `alarms`;
   - `diagnostics.presets`.
2. Asegurate de que todos los tags existen en el perfil PLC elegido.
3. Cambia `machine` en `config/app_config.json` o en el local.
4. Anade o adapta las vistas especificas (por ejemplo, el servo) si la nueva
   maquina no usa el mismo tipo de control.

## Capacidades

Las capacidades ocultan pestanas que no aplican. Por ejemplo, una maquina sin
servo puede declarar solo:

```json
"capabilities": ["steps", "manual_outputs", "diagnostics"]
```

y el registro no construira `servo` ni `servo_test`.
