# Estilo, tests y calidad

## Estilo

- Los colores y tipografias viven en `hmi/ui/theme/tokens.py`.
- El QSS global vive en `hmi/ui/theme/qss.py`.
- Las vistas no escriben colores literales: usan propiedades (`variant`,
  `role`, `state`) y `set_property`.
- La web replica esos tokens como variables CSS en `hmi/web/static/style.css`;
  `tests/test_web_tokens.py` impide que se desincronicen.
- **`hmi/core/` no importa Qt** (`PySide6`/`PyQt`); `tests/test_core_no_qt.py`
  lo verifica. El nucleo debe correr headless.
- La validacion de comandos vive en servidor (`hmi/core/service.py`), no en HTML.
- Los comentarios y la documentacion se escriben en espanol.

## Tests

```bash
# Bateria offline completa (sin PLC)
./tests/run_all.sh

# Solo pytest (smoke + unitarios)
.venv/bin/python -m pytest -q

# Lint
.venv/bin/ruff check hmi tests

# Nucleo + API + web (sin PLC ni navegador)
.venv/bin/python -m pytest tests/test_core_*.py tests/test_api.py \
    tests/test_web_tokens.py tests/test_db_*.py -q
```

Los tests de API usan `TestClient` y necesitan `httpx`, incluido en
`requirements-dev.txt`. No requieren PLC ni navegador.

Las pruebas que necesitan PLC fisico (`test_io_hardware.py`,
`test_servo_hardware.py`, `test_servo_sweep.py`) se excluyen por defecto con
`tests/conftest.py` y se ejecutan a mano.

## CI

`.github/workflows/ci.yml` ejecuta:

1. `ruff check hmi tests`
2. `./tests/run_all.sh`
3. `python -m compileall -q hmi tests`

## Limites de tamano

- Shell/componentes de UI: objetivo <= 300 lineas.
- Vistas complejas: dividir en secciones si superan ~400 lineas.
- El simulador (`tests/simulator/`) puede ser grande, pero su CLI debe quedar
  separada del modelo.
