# Como anadir una accion o un campo a la web

La web (`hmi/web/static/`) no habla Modbus ni decide reglas: pinta el estado que
publica el nucleo y manda acciones a `MachineService`. El orden correcto es
**servidor primero, interfaz despues**.

## 1. Accion nueva (comando)

1. Anade la accion al mapa `_ACTIONS` de `hmi/core/service.py`:

   ```python
   _ACTIONS = {
       ...
       "mi_accion": "_mi_accion",
   }
   ```

2. Implementa el handler con sus reglas. Usa los helpers existentes
   (`_bool_param`, `_int_param`, `_require_servo_ready`) y lanza
   `CommandRejected(motivo, codigo)` si no procede:

   ```python
   def _mi_accion(self, params: dict) -> None:
       if not self._state.snapshot.in_reset:
           raise CommandRejected("exige RESET", "not_in_reset")
       self._router.mi_accion(self._int_param(params, "valor"))
   ```

   - Acciones **de flanco** (START, STOP, HOME...) van por `CommandRouter` y el
     PLC las limpia.
   - Acciones **de nivel** (forzado, modo...) escriben el valor y se limpian al
     perder el mando (`_clear_level_commands`).

3. Decide si es publica (sin lease) anadiendola a `PUBLIC_ACTIONS`. Por defecto
   **no**: exige el mando. Solo parar/reconocer alarmas deberian ser publicas.

4. Test en `tests/test_core_service.py`: caso permitido y caso rechazado.
   Si tiene endpoint propio, test tambien en `tests/test_api.py`.

5. Interfaz: anade el boton en `hmi/web/static/index.html`, cablealo en
   `app.js` con `comando("mi_accion", {valor})` y ajusta su `disabled` en
   `pintar()` segun `puedeMandar()` y el estado.

## 2. Campo nuevo en el estado

1. Anade el dato a `MachineSnapshot` y a `to_dict()` en
   `hmi/core/state.py` (el JSON que consume todo el mundo).
2. Si viene de tags, derivelo en `_rebuild()`; si es una alarma o un evento,
   usa el modelo de maquina o el timestamp correspondiente.
3. Pintalo en `app.js` (`pintar()` y, si es una lista nueva, un helper tipo
   `pintarLeds`).
4. Test en `tests/test_core_state.py`.

No hace falta tocar nada para un **sensor, salida o alarma** que ya exista en
`config/machines/<maquina>.json`: aparecen solos en HMI y web.

## 3. Seccion nueva en la SPA

- Anade el bloque en `index.html` dentro de `<main>`.
- Estiliza con las variables de `style.css`; **no escribas colores literales**:
  deben salir de `hmi/ui/theme/tokens.py` (hay un test de paridad).
- Si necesitas un endpoint nuevo, crealo en `hmi/api/app.py` y protegelo con
  `Depends(require_operator)` salvo que sea de solo lectura.

## 4. Reglas que no se negocian

- La validacion vive en `MachineService`. Deshabilitar un boton en HTML no es
  una regla de seguridad.
- Toda escritura pasa por `CommandRouter` o `MachineRuntime.write`; nunca
  abras un adaptador Modbus desde la API.
- El estado se calcula en el nucleo (sin Qt) y se publica como JSON.
- Comentarios y textos en espanol.

## 5. Verificacion

```bash
.venv/bin/python -m pytest tests/test_core_service.py tests/test_api.py \
    tests/test_core_state.py tests/test_web_tokens.py -q
./tests/run_all.sh
.venv/bin/ruff check hmi tests
```
