"""Verifica que las constantes de `hmi/logic/tags.py` existen en algun perfil."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.logic import tags  # noqa: E402
from hmi.logic.machine import MachineModel  # noqa: E402

PROFILES_DIR = PROJECT_ROOT / "config" / "plc_profiles"
MACHINE = MachineModel.from_json(
    PROJECT_ROOT / "config" / "machines" / "ma1.json")


def main() -> int:
    known: set[str] = set()
    for path in PROFILES_DIR.glob("*.json"):
        with open(path, "r", encoding="utf-8") as f:
            known.update(json.load(f).get("tags", {}).keys())

    constants = [getattr(tags, name) for name in dir(tags)
                 if name.isupper() and isinstance(getattr(tags, name), str)]
    missing = sorted({c for c in constants if c not in known})

    if missing:
        print("[FAIL] constantes sin perfil:", missing)
        return 1

    list_tags = {sensor.tag for sensor in MACHINE.sensors}
    list_tags |= {output.command for output in MACHINE.outputs}
    list_tags |= {output.feedback for output in MACHINE.outputs}
    list_tags |= {alarm.tag for alarm in MACHINE.alarms}
    missing_lists = sorted(list_tags - known)
    if missing_lists:
        print("[FAIL] tags de listas sin perfil:", missing_lists)
        return 1

    print(f"[OK] {len(constants)} constantes y {len(list_tags)} tags de lista existen en perfiles")
    print("TEST TAGS PROFILE PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
