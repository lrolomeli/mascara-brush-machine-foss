"""Test de la configuracion unica del HMI y el perfil por defecto."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.comms.plc_adapter import PLCProfile  # noqa: E402


def main() -> int:
    cfg_path = PROJECT_ROOT / "config" / "app_config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    plc = cfg["plc"]

    assert plc["profile"] == "generic_kinco", "el perfil por defecto debe ser generic_kinco"
    assert plc["ip"], "falta plc.ip"
    assert int(plc["port"]) > 0, "puerto invalido"
    assert int(plc["unit_id"]) > 0, "unit_id invalido"
    assert int(plc["timeout_ms"]) > 0, "timeout_ms invalido"
    assert int(plc["reconnect_ms"]) > 0, "reconnect_ms invalido"

    profile_path = (PROJECT_ROOT / "config" / "plc_profiles"
                    / f"{plc['profile']}.json")
    assert profile_path.exists(), f"no existe {profile_path}"

    prof = PLCProfile.from_json(profile_path)
    assert prof.tags, "el perfil por defecto no tiene tags"
    assert "CMD_START" in prof.tags
    assert "Paso_Alambre" in prof.tags
    assert "CMD_ENABLE" in prof.tags

    print(f"[OK] app_config: perfil={plc['profile']} ip={plc['ip']}:{plc['port']}")
    print(f"[OK] perfil con {len(prof.tags)} tags")
    print("TEST APP CONFIG PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
