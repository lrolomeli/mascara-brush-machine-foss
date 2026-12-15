"""Test de consistencia del mapa I/O HMI <-> Modbus <-> PLC (mapa nuevo).

Verifica que `config/plc_profiles/generic_kinco.json`:
- no tenga claves duplicadas ni colisiones (salvo alias conocidos);
- use las direcciones confirmadas del K615S (coils = %Q, discrete = %I,
  holding = 100 + VW/2);
- coincida con `docs/IO-PLC.csv` y con `plc/ma1_main.il`.

Ejecutar:  python tests/test_io_map_consistency.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROFILE = PROJECT_ROOT / "config" / "plc_profiles" / "generic_kinco.json"
IL = PROJECT_ROOT / "plc" / "ma1_main.il"
IO_CSV = PROJECT_ROOT / "docs" / "IO-PLC.csv"

ALIASES = [
    {"CMD_RESET", "CMD_PAUSE"},
    {"CMD_START", "S5_START"},
    {"CMD_CYCLE_STOP", "S3_STOP"},
    {"MODE_MANUAL", "S_MANUAL"},
    {"MODE_STEP", "S_STEP_BY_STEP"},
    {"S8", "SENSOR_1"},
    {"S23", "SENSOR_2"},
    {"CMD_JOG_FWD", "SERVO_JOG_FWD"},
    {"CMD_JOG_REV", "SERVO_JOG_REV"},
    {"SERVO_POSACT_LO", "SERVO_POS_ACTUAL"},
    {"Paso_Pinza", "STEP_NUMBER"},
]


def load_raw():
    return json.loads(PROFILE.read_text(encoding="utf-8"),
                      object_pairs_hook=lambda pairs: pairs)


def check_no_duplicate_keys(pairs, path=""):
    seen = Counter(k for k, _ in pairs)
    for k, v in pairs:
        if seen[k] > 1:
            raise AssertionError(f"clave duplicada en JSON: {path}{k}")
        if isinstance(v, list):
            check_no_duplicate_keys(v, path + k + "/")


def is_alias(a: str, b: str) -> bool:
    return any(a in grp and b in grp for grp in ALIASES)


def main() -> int:
    check_no_duplicate_keys(load_raw())
    print("[OK] JSON sin claves duplicadas")

    data = json.loads(PROFILE.read_text(encoding="utf-8"))
    tags = data["tags"]

    # 1. Comandos del HMI en holding (no coils: %M no se expone por Modbus)
    expected_hr = {
        "CMD_START": 100,
        "CMD_CYCLE_STOP": 101,
        "CMD_RESET": 102,
        "MODE_AUTO": 103,
        "MODE_MANUAL": 104,
        "MODE_STEP": 105,
        "MODE_DEBUG": 106,
        "S4_CONTINUOUS": 107,
        "S2_SINGLE": 108,
        "BTN_STEP": 109,
        "CMD_ESTOP": 110,
        "ACK_ALARMS": 111,
        "CMD_Y1": 112,
        "CMD_Y3": 113,
        "CMD_Y5": 114,
        "CMD_Y6": 115,
        "CMD_Y7": 116,
        "CMD_Y8": 117,
        "CMD_Y9": 118,
        "CMD_Y10": 119,
        "CMD_Y11": 120,
        "CMD_Y12": 121,
        "CMD_Y14": 122,
        "CMD_Y15": 123,
        "CMD_Y16": 124,
        "CMD_Y17": 125,
        "CMD_Y18": 126,
        "CMD_Y24": 127,
        "CMD_Y25": 128,
        "CMD_M1": 129,
        "CMD_M2": 130,
        "CMD_M3": 131,
        "CMD_ENABLE": 135,
        "CMD_HOME": 136,
        "CMD_MOVE": 137,
        "CMD_JOG_FWD": 138,
        "CMD_JOG_REV": 139,
        "CMD_STOP": 140,
        "CMD_RESET_FAULT": 141,
        "SERVO_DISABLED": 146,
    }
    for name, addr in expected_hr.items():
        assert tags[name]["type"] == "holding_register", f"{name} no es holding"
        assert tags[name]["address"] == addr, f"{name} != {addr}"

    # 2. Parametros y estado del servo
    expected_servo = {
        "SERVO_MINF": 150,
        "SERVO_TIME": 151,
        "SERVO_MAXF_LO": 152,
        "SERVO_MAXF_HI": 153,
        "SERVO_POS_LO": 154,
        "SERVO_POS_HI": 155,
        "SERVO_DIRC": 156,
        "SERVO_MODE": 157,
        "SERVO_POSACT_LO": 158,
        "SERVO_POSACT_HI": 159,
        "SERVO_STATUS": 160,
        "SERVO_ERRID": 161,
    }
    for name, addr in expected_servo.items():
        assert tags[name]["address"] == addr, f"{name} != {addr}"

    # 3. Pasos y estado
    assert tags["Paso_Alambre"]["address"] == 300
    assert tags["Paso_Pinza"]["address"] == 301
    assert tags["STEP_NUMBER"]["address"] == 301
    assert tags["MACHINE_STATE"]["address"] == 302
    assert tags["H8"]["address"] == 310
    assert tags["H3"]["address"] == 311
    assert tags["SERVO_FAULT"]["address"] == 312
    assert tags["SERVO_NOT_HOMED"]["address"] == 313
    assert tags["STEP_TIMEOUT"]["address"] == 314
    print("[OK] comandos, servo y estado en las direcciones esperadas")

    # 4. Sensores en discrete (mapa limpio I1.0..I2.6 + I0.3)
    expected_di = {
        "S8": 8, "S9": 9, "S10": 10, "S11": 11, "S12": 12, "S13": 13,
        "S14": 14, "S15": 15, "S16": 16, "S17": 17, "S18": 18, "S19": 19,
        "S20": 20, "S21": 21, "S22": 22, "S23": 3,
        "ESTOP_BTN": 0, "IN_POSITION": 2, "HOME_SENSOR": 1,
        "B1": 43, "B2": 44, "B3": 45, "B4": 46, "B5": 42,
    }
    for name, addr in expected_di.items():
        assert tags[name]["type"] == "discrete_input", f"{name} no es discrete"
        assert tags[name]["address"] == addr, f"{name} != {addr}"

    # 5. Salidas en coils
    expected_coil = {
        "Y1": 8, "Y3": 9, "Y6": 10, "Y7": 11, "Y8": 12, "Y9": 13,
        "Y10": 14, "Y11": 15, "Y12": 16, "Y14": 17, "Y15": 18, "Y16": 19,
        "Y17": 20, "Y18": 21, "Y24": 22, "Y25": 23,
        "M1": 24, "M2": 25, "M3": 26,
        "Y5": 29, "H8_LAMP": 27, "H3_LAMP": 28,
        "SERVO_PULSE": 0, "SERVO_DIR": 2, "SERVO_ENABLE": 3,
    }
    for name, addr in expected_coil.items():
        assert tags[name]["type"] == "coil", f"{name} no es coil"
        assert tags[name]["address"] == addr, f"{name} != {addr}"
    print("[OK] sensores y salidas en las direcciones esperadas")

    # 6. Sin colisiones dentro de cada espacio Modbus (salvo alias)
    by_type: dict[str, list[tuple[str, int]]] = {}
    for name, info in tags.items():
        by_type.setdefault(info["type"], []).append((name, info["address"]))
    for t, items in by_type.items():
        used: dict[int, list[str]] = {}
        for name, addr in items:
            used.setdefault(addr, []).append(name)
        for addr, names in used.items():
            for i in range(len(names)):
                for j in range(i + 1, len(names)):
                    if not is_alias(names[i], names[j]):
                        raise AssertionError(
                            f"colision {t} addr {addr}: {names[i]} vs {names[j]}")
    print("[OK] sin colisiones de direccion (salvo alias conocidos)")

    # 7. El IL existe y contiene las instrucciones clave
    il = IL.read_text(encoding="utf-8")
    for token in ("PHOME", "PABS", "PJOG", "PSTOP", "%VW400", "%VW402"):
        assert token in il, f"falta {token} en el IL"
    assert "%VW100" in il and "%VD104" in il and "%VD108" in il
    print("[OK] IL con servo y pasos")

    # 8. IO-PLC.csv alineado con el mapa nuevo
    rows = {}
    for line in IO_CSV.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split(",")
        if len(parts) >= 5:
            rows[parts[1]] = (parts[3], int(parts[4]))
    expected_csv = {
        "S8": ("%I1.0", 8),
        "S23": ("%I0.3", 3),
        "Y1": ("%Q1.0", 8),
        "Y24": ("%Q2.6", 22),
        "M1": ("%Q3.0", 24),
        "CMD_START": ("%VW0", 100),
        "Paso_Alambre": ("%VW400", 300),
        "Paso_Pinza": ("%VW402", 301),
    }
    for name, (il_addr, modbus) in expected_csv.items():
        assert rows.get(name) == (il_addr, modbus), \
            f"IO-PLC.csv {name}: {rows.get(name)} != {(il_addr, modbus)}"
    print("[OK] IO-PLC.csv coincide con el mapa nuevo")

    print("TEST CONSISTENCIA I/O PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
