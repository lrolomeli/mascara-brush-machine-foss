"""Carga y guardado de ``config/app_config.json`` con override por maquina.

El fichero base esta versionado en el repo. Cada maquina puede sobreescribir
valores en ``config/app_config.local.json`` (gitignored): lo escribe por
ejemplo ``install.sh`` al fijar la IP del PLC durante el setup.

Reglas:

- ``load_app_config()`` mezcla base + local (el local gana en las hojas).
- ``save_app_config()`` escribe siempre en el local. Asi los cambios hechos
  desde la UI no ensucian nunca el fichero versionado.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
APP_CONFIG_NAME = "app_config.json"
APP_CONFIG_LOCAL_NAME = "app_config.local.json"


def _read_json(path: Path) -> dict:
    """Lee un JSON de disco; devuelve {} si no existe o esta corrupto."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def deep_merge(base: dict, override: dict) -> dict:
    """Mezcla recursiva de diccionarios: ``override`` gana en las hojas."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_app_config(config_dir: Path | None = None) -> dict:
    """Devuelve la configuracion efectiva (base + override local)."""
    base_dir = Path(config_dir) if config_dir is not None else CONFIG_DIR
    base = _read_json(base_dir / APP_CONFIG_NAME)
    local = _read_json(base_dir / APP_CONFIG_LOCAL_NAME)
    return deep_merge(base, local)


def save_app_config(cfg: dict, config_dir: Path | None = None) -> Path:
    """Guarda ``cfg`` en el override local de la maquina."""
    base_dir = Path(config_dir) if config_dir is not None else CONFIG_DIR
    path = base_dir / APP_CONFIG_LOCAL_NAME
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(cfg, indent=4) + "\n", encoding="utf-8")
    tmp_path.replace(path)
    return path
