"""Test del override local de app_config (base + app_config.local.json)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.app_config import deep_merge, load_app_config, save_app_config  # noqa: E402


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        cfg_dir = Path(tmp)
        base = {
            "plc": {
                "ip": "192.168.0.252",
                "port": 502,
                "profile": "generic_kinco",
                "unit_id": 1,
            },
            "polling": {"interval_ms": 100},
        }
        _write(cfg_dir / "app_config.json", base)

        # Sin override: se devuelve el base tal cual.
        assert load_app_config(cfg_dir) == base

        # Con override: solo pisa plc.ip y conserva el resto.
        _write(cfg_dir / "app_config.local.json", {"plc": {"ip": "10.0.0.5"}})
        merged = load_app_config(cfg_dir)
        assert merged["plc"]["ip"] == "10.0.0.5"
        assert merged["plc"]["port"] == 502
        assert merged["plc"]["profile"] == "generic_kinco"
        assert merged["polling"]["interval_ms"] == 100

        # Guardar escribe en el local si existe, sin tocar el base.
        merged["plc"]["port"] = 5020
        saved = save_app_config(merged, cfg_dir)
        assert saved == cfg_dir / "app_config.local.json"
        local = json.loads(saved.read_text(encoding="utf-8"))
        assert local["plc"]["port"] == 5020
        assert json.loads((cfg_dir / "app_config.json").read_text()) == base

    with tempfile.TemporaryDirectory() as tmp:
        cfg_dir = Path(tmp)
        _write(cfg_dir / "app_config.json", {"plc": {"ip": "1.2.3.4"}})
        saved = save_app_config({"plc": {"ip": "5.6.7.8"}}, cfg_dir)
        assert saved == cfg_dir / "app_config.local.json"
        assert json.loads((cfg_dir / "app_config.json").read_text()) == {
            "plc": {"ip": "1.2.3.4"}
        }

    assert deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"c": 3}}) == {
        "a": {"b": 1, "c": 3}
    }

    print("[OK] override local de app_config")
    print("TEST APP CONFIG LOCAL PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
