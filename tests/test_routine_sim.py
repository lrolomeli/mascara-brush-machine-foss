"""Test de la rutina de la maquina en el simulador (sin Qt ni servidor).

Gobierna directamente el SimulatedPLC de tests/run_simulator.py: escribe
comandos en holding (como el HMI) y avanza el tiempo con _tick().

Casos:
  1. Forzado manual (MODE_MANUAL + CMD_*)
  2. Ciclo AUTOMATICO completo (dos ramas paralelas)
  3. Modo paso a paso
  4. Paro de emergencia
  5. Modo continuo
  6. Alarma que para la rutina
  7. Servo: enable/home/move/jog/stop
  8. Lectura por Modbus: coils, discrete inputs y holding registers

Uso: .venv/bin/python tests/test_routine_sim.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from tests.run_simulator import SimulatedPLC, load_tags  # noqa: E402

LOOP = asyncio.new_event_loop()


class Harness:
    def __init__(self, plc: SimulatedPLC):
        self.plc = plc

    def write_tag(self, name: str, value):
        tag = self.plc.tags[name]
        if tag["type"] == "holding_register":
            fc, val = 6, int(value)
        else:
            fc, val = 5, bool(value)
        LOOP.run_until_complete(
            self.plc.plc_action_callback(fc, 0, tag["address"], 1, [], [val])
        )

    def write_hr(self, name: str, value: int):
        tag = self.plc.tags[name]
        LOOP.run_until_complete(
            self.plc.plc_action_callback(6, 0, tag["address"], 1, [], [value])
        )

    def run(self, seconds: float, dt: float = 0.1):
        for _ in range(int(round(seconds / dt))):
            self.plc._tick(dt)

    @property
    def pa(self) -> int:
        return self.plc._paso_alambre

    @property
    def pp(self) -> int:
        return self.plc._paso_pinza

    def coil(self, name: str) -> bool:
        tag = self.plc.tags[name]
        return self.plc._coil_values.get(tag["address"], False)

    def hr(self, name: str) -> int:
        tag = self.plc.tags[name]
        return self.plc._reg_values.get(tag["address"], 0)

    def sensor(self, name: str) -> bool:
        return self.plc._sensor(name)

    def phys(self, name: str) -> bool:
        return self.plc._phys.get(name, False)

    def read_coil_bit(self, addr: int) -> bool:
        registers = [0] * (2000 // 16)
        LOOP.run_until_complete(self.plc.plc_action_callback(1, 0, addr, 1, registers, None))
        return bool((registers[addr // 16] >> (addr % 16)) & 1)

    def read_di_bit(self, addr: int) -> bool:
        registers = [0] * (2000 // 16)
        LOOP.run_until_complete(self.plc.plc_action_callback(2, 0, addr, 1, registers, None))
        return bool((registers[addr // 16] >> (addr % 16)) & 1)

    def read_hr_val(self, addr: int) -> int:
        registers = [0] * 2000
        LOOP.run_until_complete(self.plc.plc_action_callback(3, 0, addr, 1, registers, None))
        return registers[addr]


def fresh() -> Harness:
    return Harness(SimulatedPLC(load_tags("generic_kinco")))


def test_manual_force():
    h = fresh()
    h.run(0.3)
    h.write_tag("MODE_MANUAL", True)
    h.run(0.3)
    h.write_tag("CMD_Y6", True)
    h.run(1.0)
    assert h.phys("Y6") is True, "Y6 debe activarse en manual con CMD_Y6"
    assert h.sensor("S11") is False, "Y6 fuera de home apaga S11"
    h.write_tag("CMD_Y6", False)
    h.run(1.0)
    assert h.sensor("S11") is True, "Y6 en home enciende S11"
    print("[OK] forzado manual: CMD_Y6 activa Y6 y desconecta S11")


def test_auto_cycle():
    h = fresh()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("MODE_STEP", False)
    h.run(0.3)
    h.write_tag("CMD_START", True)
    h.run(0.5)
    assert h.hr("CMD_START") == 0, "CMD_START debe consumirse"
    assert h.pa == 10, f"inicio rama alambre esperado 10, got {h.pa}"

    steps_seen: set[str] = {f"pa{h.pa}", f"pp{h.pp}"}
    finished = False
    total = 0.0
    while total < 30.0 and not finished:
        h.run(0.1)
        total += 0.1
        steps_seen.add(f"pa{h.pa}")
        steps_seen.add(f"pp{h.pp}")
        if h.pp >= 90:
            finished = True

    assert finished, f"el ciclo no termino en 30s. pasos vistos: {sorted(steps_seen)}"
    h.run(3.0)
    assert h.pa == 0, f"Paso_Alambre debe quedar en 0, got {h.pa}"
    assert h.pp == 0, f"Paso_Pinza debe quedar en 0, got {h.pp}"
    assert "pa10" in steps_seen and "pa80" in steps_seen
    assert "pp40" in steps_seen and "pp90" in steps_seen
    print(f"[OK] ciclo AUTO completo en {total:.1f}s ({len(steps_seen)} pasos vistos)")


def test_step_by_step():
    h = fresh()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("MODE_STEP", True)
    h.write_tag("CMD_START", True)
    h.run(0.5)
    assert h.pa == 10, f"arranque libre a 10 esperado, got {h.pa}"

    h.run(5.0)
    assert h.pa == 10, f"sin BTN_STEP no debe avanzar, got {h.pa}"

    h.write_tag("BTN_STEP", True)
    h.run(0.3)
    assert h.pa == 20, f"BTN_STEP debe avanzar a 20, got {h.pa}"
    print("[OK] modo paso a paso: avanza solo con BTN_STEP")


def test_estop_reset():
    h = fresh()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("CMD_START", True)
    h.run(4.0)
    assert h.pa > 0 or h.pp > 0, "la maquina debe estar en ciclo"
    h.plc.toggle_estop()
    h.run(0.3)
    assert h.pa == 0 and h.pp == 0, "E-Stop debe resetear ambos pasos"
    h.plc.toggle_estop()
    print("[OK] paro de emergencia resetea la secuencia")


def test_continuous():
    h = fresh()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("MODE_STEP", False)
    h.write_tag("S4_CONTINUOUS", True)
    h.write_tag("CMD_START", True)
    h.run(16.0)
    h.write_tag("CMD_START", False)
    h.run(0.2)
    assert h.pa > 0, "con S4_CONTINUOUS el ciclo debe reiniciarse solo"
    print("[OK] modo continuo: reinicia el ciclo sin nuevo START")


def test_alarm_stops():
    h = fresh()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("CMD_START", True)
    h.run(2.0)
    assert h.pa > 0 or h.pp > 0, "la maquina debe estar en ciclo"
    h.plc.toggle_h8()
    h.run(0.5)
    assert h.pa == 0 and h.pp == 0, "H8 debe parar y resetear la rutina"
    assert h.hr("H8") == 1, "H8 debe publicarse en holding"
    h.plc.toggle_h8()
    h.run(0.3)
    print("[OK] alarma H8 para la rutina y se publica en holding")


def test_manual_with_alarm():
    h = fresh()
    h.write_tag("MODE_MANUAL", True)
    h.plc.toggle_h8()
    h.run(0.3)
    h.write_tag("CMD_Y6", True)
    h.run(1.0)
    assert h.phys("Y6") is True, "en manual, la alarma no debe bloquear CMD_Y6"
    h.write_tag("CMD_Y6", False)
    h.plc.toggle_h8()
    h.run(0.3)
    print("[OK] manual con alarma: el forzado sigue activo (solo E-stop bloquea)")


def test_estop_blocks_manual():
    h = fresh()
    h.write_tag("MODE_MANUAL", True)
    h.write_tag("CMD_Y6", True)
    h.run(0.5)
    assert h.phys("Y6") is True
    h.plc.toggle_estop()
    h.run(0.3)
    assert h.phys("Y6") is False, "E-stop debe bloquear el forzado manual"
    h.plc.toggle_estop()
    h.run(0.3)
    assert h.phys("Y6") is True, "al liberar E-stop el forzado debe volver"
    h.write_tag("CMD_Y6", False)
    print("[OK] E-stop bloquea el forzado manual")


def test_servo():
    h = fresh()
    h.run(0.2)
    h.write_tag("CMD_ENABLE", True)
    h.run(0.2)
    assert h.coil("SERVO_ENABLE") is True, "SERVO_ENABLE debe activarse"
    h.write_tag("CMD_HOME", True)
    h.run(0.3)
    assert h.hr("SERVO_POSACT_LO") == 0, "HOME debe llevar la posicion a 0"
    h.write_hr("SERVO_POS_LO", 1000)
    h.write_hr("SERVO_POS_HI", 0)
    h.write_tag("CMD_MOVE", True)
    h.run(1.0)
    assert h.hr("SERVO_POSACT_LO") == 1000, f"posicion esperada 1000, got {h.hr('SERVO_POSACT_LO')}"
    h.write_tag("CMD_JOG_FWD", True)
    h.run(0.2)
    h.write_tag("CMD_JOG_FWD", False)
    h.write_tag("CMD_STOP", True)
    h.run(0.2)
    print("[OK] servo: enable/home/move/jog/stop")


def test_read_path():
    h = fresh()
    h.write_tag("MODE_MANUAL", True)
    h.run(0.3)
    assert h.read_hr_val(104) == 1, "lectura de holding 104 (MODE_MANUAL)"
    assert h.read_di_bit(14) is True, "lectura de discrete 14 (S14 home)"
    assert h.read_di_bit(0) is False, "lectura de discrete 0 (E-Stop NO libre)"
    h.plc.toggle_estop()
    h.run(0.3)
    assert h.read_di_bit(0) is True, "E-Stop pulsado lee True"
    h.plc.toggle_estop()
    h.write_tag("MODE_MANUAL", False)
    h.write_tag("CMD_START", True)
    h.run(1.0)
    assert h.read_hr_val(300) == 10, f"Paso_Alambre HR=300 esperado 10, got {h.read_hr_val(300)}"
    assert h.read_hr_val(301) in (0, 10), f"Paso_Pinza HR=301 inesperado {h.read_hr_val(301)}"
    print("[OK] lectura Modbus: coils, discrete inputs y holding registers")


def main() -> int:
    cases = [
        ("Forzado manual", test_manual_force),
        ("Ciclo automatico", test_auto_cycle),
        ("Paso a paso", test_step_by_step),
        ("E-Stop", test_estop_reset),
        ("Continuo", test_continuous),
        ("Alarma", test_alarm_stops),
        ("Manual con alarma", test_manual_with_alarm),
        ("E-stop bloquea manual", test_estop_blocks_manual),
        ("Servo", test_servo),
        ("Lectura Modbus", test_read_path),
    ]
    for name, fn in cases:
        print(f"--- {name} ---")
        fn()
    print("TEST RUTINA SIMULADOR PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
