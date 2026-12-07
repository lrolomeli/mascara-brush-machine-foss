"""Test de integracion del PLCAdapter contra un servidor Modbus TCP simulado."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile  # noqa: E402
from pymodbus.datastore import (  # noqa: E402
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import StartTcpServer  # noqa: E402


def make_block(val=0, n=500):
    return ModbusSequentialDataBlock(1, [val] * n)


def main() -> int:
    store = ModbusDeviceContext(di=make_block(), co=make_block(),
                                hr=make_block(), ir=make_block())
    ctx = ModbusServerContext(devices={1: store})

    t = threading.Thread(
        target=lambda: StartTcpServer(ctx, address=("127.0.0.1", 15022)),
        daemon=True,
    )
    t.start()
    time.sleep(0.6)

    profile_path = PROJECT_ROOT / "config" / "plc_profiles" / "generic_kinco.json"
    prof = PLCProfile.from_json(profile_path)
    print(f"Perfil: {prof.name} ({len(prof.tags)} tags)")

    ad = ModbusTCPAdapter(prof, host="127.0.0.1", port=15022, unit_id=1, timeout=2)
    assert ad.connect(), "No se pudo conectar"
    print("[OK] Conexion establecida")

    tests = [
        ("CMD_START", 1),
        ("CMD_Y3", 1),
        ("CMD_M1", 1),
        ("BTN_STEP", 0),
        ("SERVO_POS_LO", 1234),
    ]
    for name, val in tests:
        assert ad.write_tag(name, val), f"write fallo: {name}"
        got = ad.read_tag(name)
        assert got == val, f"{name}: esperado {val}, obtenido {got}"
        print(f"[OK] write/read {name} = {got}")

    # Lecturas crudas para la pestana de diagnostico
    assert ad.write_tag("Paso_Alambre", 123), "write Paso_Alambre fallo"
    assert ad.read_raw_holding(300, 1) == [123]
    assert ad.write_tag("Y1", True), "write Y1 fallo"
    assert ad.read_raw_coils(8, 1) == [True]
    assert ad.read_raw_discrete(0, 1) == [False]
    print("[OK] lecturas raw holding/coils/discrete")

    time.sleep(0.2)
    data = ad.read_all_inputs()
    assert data["CMD_START"] == 1
    assert data["CMD_Y3"] == 1
    assert data["CMD_M1"] == 1
    assert data["SERVO_POS_LO"] == 1234
    assert data["S8"] is False
    print(f"[OK] read_all_inputs: {len(data)} tags")

    subset = ad.read_tags(["S8", "CMD_START", "SERVO_STATUS", "NO_EXISTE"])
    assert subset["CMD_START"] == 1
    assert subset["S8"] is False
    assert subset["SERVO_STATUS"] == 0
    assert "NO_EXISTE" not in subset
    print("[OK] read_tags por tipo")

    ad.disconnect()
    print("TEST PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
