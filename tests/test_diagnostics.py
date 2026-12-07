"""Test de la logica del lector de diagnostico (sin Qt)."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.logic.diagnostics import (  # noqa: E402
    PRESETS,
    parse_tokens,
    result_from_values,
    vw_to_holding,
)


def main() -> int:
    assert vw_to_holding(0) == 100
    assert vw_to_holding(420) == 310
    assert vw_to_holding(116) == 158
    try:
        vw_to_holding(421)
    except ValueError:
        pass
    else:
        raise AssertionError("VW impar debe fallar")

    reqs = parse_tokens("VW420, VW422, VD116, Q1.0, I0.1", "VW")
    by_label = {r.label: r for r in reqs}
    assert by_label["VW420"].area == "holding"
    assert by_label["VW420"].address == 310
    assert by_label["VW420"].count == 1
    assert by_label["VW420"].dtype == "word"
    assert by_label["VD116"].address == 158
    assert by_label["VD116"].count == 2
    assert by_label["VD116"].dtype == "dword"
    assert by_label["Q1.0"].area == "coil"
    assert by_label["Q1.0"].address == 8
    assert by_label["Q1.0"].dtype == "bool"
    assert by_label["I0.1"].area == "discrete"
    assert by_label["I0.1"].address == 1

    bare = parse_tokens("420, 422", "VW")
    assert bare[0].address == 310 and bare[1].address == 311

    qbare = parse_tokens("8, 9", "Q")
    assert qbare[0].area == "coil" and qbare[0].address == 8

    for name, text in PRESETS.items():
        assert parse_tokens(text, "VW"), f"preset vacio: {name}"

    alarmas = {r.label: r for r in parse_tokens(PRESETS["Alarmas"], "VW")}
    assert "VW122" in alarmas
    assert alarmas["VW122"].address == 161

    word = result_from_values(by_label["VW420"], [0x1234])
    assert word.value == 0x1234
    assert word.hex_text == "0x1234"

    dword = result_from_values(by_label["VD116"], [0x5678, 0x1234])
    assert dword.value == 0x12345678
    assert dword.hex_text == "0x12345678"

    b = result_from_values(by_label["Q1.0"], [True])
    assert b.value is True and b.text == "ON"

    try:
        parse_tokens("VW99999", "VW")
    except ValueError:
        pass
    else:
        # VW99999 es impar -> debe fallar
        raise AssertionError("VW impar debe fallar")

    print("[OK] parseo VW/VD/Q/I, conversion y formateo")
    print("TEST DIAGNOSTICS PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
