"""Servidor Modbus TCP simulado de la maquina Ma1 (mapa nuevo).

Simula el PLC Kinco con el mapa de `config/plc_profiles/generic_kinco.json`:

- Comandos del HMI en %V (holding); el simulador los consume y limpia.
- Sensores en discrete inputs.
- Salidas fisicas en coils.
- Alarmas y estado en holding.
- Servo independiente: enable/home/move/jog/stop con posicion simulada.

Uso: .venv/bin/python tests/run_simulator.py [ip] [puerto] [perfil]
Por defecto: 0.0.0.0:5020 con el perfil generic_kinco.json

Comandos interactivos:
  h3 -> toggle alarma H3 (falta nylon)
  h8 -> toggle alarma H8 (baja presion)
  e  -> toggle paro de emergencia (S1)
  s  -> mostrar estado actual
  q  -> salir

La rutina portada es la del programa completo de referencia
`plc/referencia/ma1_completo/ma1_main_completo.il` (2 ramas + servo aparte).
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# =============================================================================
# TIEMPOS DE CARRERA DE LA PLANTA (segundos por actuador)
# =============================================================================
TRAVEL: dict[str, float | dict[str, float]] = {
    "Y1": 0.4,
    "Y5": 0.4,
    "Y6": 0.4,
    "Y7": 0.4,
    "Y8": 0.4,
    "Y10": 0.4,
    "Y11": 0.3,
    "Y12": 0.4,
    "Y14": 0.4,
    "Y15": {"fwd": 2.6, "home": 0.3},
    "Y16": 0.1,
    "Y17": 0.4,
    "Y18": 0.2,
    "Y24": 0.4,
    "Y25": 0.4,
}

PLANT: dict[str, dict[str, dict[str, bool]]] = {
    "Y1":  {"fwd": {"S9": True},   "home": {"S9": False}},
    "Y5":  {"fwd": {}, "home": {}},
    "Y6":  {"fwd": {"S11": False}, "home": {"S11": True}},
    "Y7":  {"fwd": {"S12": True,  "S13": False}, "home": {"S12": False, "S13": True}},
    "Y8":  {"fwd": {}, "home": {}},
    "Y10": {"fwd": {}, "home": {}},
    "Y11": {"fwd": {"S15": False}, "home": {"S15": True}},
    "Y12": {"fwd": {"S17": True},  "home": {"S17": False}},
    "Y14": {"fwd": {}, "home": {}},
    "Y15": {"fwd": {"S18": True, "S19": False, "S21": True},
            "home": {"S18": False, "S19": True, "S21": False}},
    "Y16": {"fwd": {"S20": True},  "home": {"S20": False}},
    "Y17": {"fwd": {}, "home": {}},
    "Y18": {"fwd": {"S22": True},  "home": {"S22": False}},
    "Y24": {"fwd": {}, "home": {}},
    "Y25": {"fwd": {}, "home": {}},
    "M1":  {"fwd": {}, "home": {}},
    "M2":  {"fwd": {}, "home": {}},
    "M3":  {"fwd": {}, "home": {}},
}

Y9_UP_MID: float = 0.5
Y9_UP_END: float = 1.0
Y9_DOWN_MID: float = 2.2
Y9_DOWN_END: float = 2.8

ST_TIMERS: dict[str, tuple[float, object]] = {
    "T_2T5": (2.5, lambda a, p: a == 10),
    "T_1T3": (1.5, lambda a, p: p == 10),
    "T_2T4": (2.0, lambda a, p: p == 30),
    "T_1T1": (3.0, lambda a, p: p == 40),
    "T_1T5": (1.5, lambda a, p: a == 70),
    "T_2T7": (2.0, lambda a, p: p == 70),
    "T_2T6": (1.5, lambda a, p: p == 80),
}

# Servo simulado
SERVO_RATE = 20000  # pulsos/s


def _load_tags(profile_name: str) -> dict:
    path = PROJECT_ROOT / "config" / "plc_profiles" / f"{profile_name}.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("tags", {})


class SimulatedPLC:
    """Planta fisica + rutina + servo simulado."""

    def __init__(self, tags: dict):
        self.tags = tags
        self._lock = threading.RLock()

        self._sensor_addrs: dict[str, int] = {}
        self._coil_addrs: dict[str, int] = {}
        self._hr_addrs: dict[str, int] = {}
        for tag, info in tags.items():
            t = info.get("type")
            a = info["address"]
            if t == "discrete_input":
                self._sensor_addrs[tag] = a
            elif t == "coil":
                self._coil_addrs[tag] = a
            elif t == "holding_register":
                self._hr_addrs[tag] = a

        # Salidas fisicas = coils Y*/M* (excluye servo y lamparas)
        self._phys_names: list[str] = [
            t for t in self._coil_addrs if re.fullmatch(r"(?:Y|M)\d+", t)
        ]
        self._cmd_addr: dict[str, int] = {}
        for name in self._phys_names:
            cmd = f"CMD_{name}"
            if cmd in self._hr_addrs:
                self._cmd_addr[name] = self._hr_addrs[cmd]

        # Estado de la planta
        self._discrete: dict[int, bool] = {}
        self._active_timers: dict[str, float] = {}
        self._act_pos: dict[str, str] = {}
        self._y9_position: int = 0
        self._y9_busy: bool = False
        self._alarm_h3_override: bool | None = None
        self._alarm_h8_override: bool | None = None

        # Estado del HMI (escrituras recibidas por Modbus)
        self._coil_written: dict[int, bool] = {}
        self._coil_values: dict[int, bool] = {}
        self._reg_written: dict[int, int] = {}
        self._reg_values: dict[int, int] = {}

        # Estado de la rutina PLC
        self._paso_alambre: int = 0
        self._paso_pinza: int = 0
        self._auto: dict[str, bool] = {}
        self._phys: dict[str, bool] = {}
        self._ton: dict[str, float] = {}
        self._btn_mem: bool = False
        self._start_mem: bool = False
        self._stop_mem: bool = False
        self._reset_mem: bool = False
        self._ack_mem: bool = False
        self._start_latch: bool = False
        self._stop_req: bool = False
        self._alarm_latch: bool = False

        # Estado del servo
        self._servo_enabled: bool = False
        self._servo_homed: bool = False
        self._servo_pos: int = 0
        self._servo_target: int = 0
        self._servo_dir: bool = False
        self._servo_busy: bool = False
        self._servo_jog: int = 0  # -1 atras, 0 parado, +1 adelante

        self._init_defaults()
        self._timer_thread: threading.Thread | None = None
        self._running: bool = False

    # ------------------------------------------------------------------
    # Helpers de tags
    # ------------------------------------------------------------------
    def _addr(self, name: str) -> int | None:
        info = self.tags.get(name)
        return info["address"] if info else None

    def _cmd(self, name: str) -> bool:
        a = self._addr(name)
        return bool(self._reg_written.get(a, 0)) if a is not None else False

    def _cmd_int(self, name: str) -> int:
        a = self._addr(name)
        return int(self._reg_written.get(a, 0)) if a is not None else 0

    def _clear_cmd(self, name: str):
        a = self._addr(name)
        if a is not None:
            self._reg_written[a] = 0
            self._reg_values[a] = 0

    def _set_hr(self, name: str, value: int):
        a = self._addr(name)
        if a is not None:
            self._reg_values[a] = int(value) & 0xFFFF

    # ------------------------------------------------------------------
    # Inicializacion
    # ------------------------------------------------------------------
    def _init_defaults(self):
        for name in self._phys_names:
            self._act_pos[name] = "home"
            self._auto[name] = False
            self._phys[name] = False
        for name in ST_TIMERS:
            self._ton[name] = 0.0

        for sensor in ("S23",):
            a = self._sensor_addrs.get(sensor)
            if a is not None:
                self._discrete[a] = True
        # S8 (falta nylon) arranca en False: si estuviera ON, H3 pararia la
        # rutina nada mas arrancar. Se activa con el comando interactivo h3.
        self._set_sensor("S8", False)
        self._apply_pos_now("Y7", "home")
        self._apply_pos_now("Y6", "home")
        self._apply_pos_now("Y11", "home")
        self._apply_pos_now("Y15", "home")
        self._set_sensor("S14", True)
        self._set_sensor("S16", False)

        estop = self._sensor_addrs.get("S1_EMERGENCY_STOP")
        if estop is not None:
            self._discrete[estop] = True

        # Servo en reposo, sin referenciar
        self._set_sensor("IN_POSITION", False)
        self._set_sensor("HOME_SENSOR", True)
        self._coil_values[self._coil_addrs.get("SERVO_ENABLE", 3)] = False
        self._coil_values[self._coil_addrs.get("SERVO_DIR", 2)] = False

    def _apply_pos_now(self, actuator: str, pos: str):
        cfg = PLANT.get(actuator, {})
        for sensor, value in cfg.get(pos, {}).items():
            self._set_sensor(sensor, value)

    # ------------------------------------------------------------------
    # Sensores / coils
    # ------------------------------------------------------------------
    def _sensor(self, name: str) -> bool:
        a = self._sensor_addrs.get(name)
        return self._discrete.get(a, False) if a is not None else False

    def _set_sensor(self, name: str, value: bool):
        a = self._sensor_addrs.get(name)
        if a is not None:
            self._discrete[a] = value

    # ------------------------------------------------------------------
    # Hilo de simulacion
    # ------------------------------------------------------------------
    def start(self):
        self._running = True
        self._timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
        self._timer_thread.start()

    def stop(self):
        self._running = False
        if self._timer_thread:
            self._timer_thread.join(timeout=2.0)

    def _timer_loop(self):
        while self._running:
            time.sleep(0.1)
            self._tick(0.1)

    def _tick(self, dt: float):
        with self._lock:
            self._process_timers(dt)
            self._plc_scan(dt)
            self._servo_tick(dt)

    # ------------------------------------------------------------------
    # Planta fisica
    # ------------------------------------------------------------------
    def _process_timers(self, dt: float):
        expired = []
        for key, remaining in list(self._active_timers.items()):
            nxt = remaining - dt
            if nxt <= 0:
                expired.append(key)
                del self._active_timers[key]
            else:
                self._active_timers[key] = nxt
        for key in expired:
            self._on_timer_expired(key)

    def _on_timer_expired(self, key: str):
        if key == "Y9_up_mid":
            self._set_sensor("S10", True)
            self._y9_position = 1
            self._active_timers["Y9_up_end"] = Y9_UP_END - Y9_UP_MID
        elif key == "Y9_up_end":
            self._set_sensor("S10", False)
            self._set_sensor("S16", True)
            self._y9_position = 2
            self._y9_busy = False
        elif key == "Y9_down_mid":
            self._set_sensor("S10", True)
            self._y9_position = 1
            self._active_timers["Y9_down_end"] = Y9_DOWN_END - Y9_DOWN_MID
        elif key == "Y9_down_end":
            self._set_sensor("S10", False)
            self._set_sensor("S14", True)
            self._y9_position = 0
            self._y9_busy = False
        elif key.startswith("MOVE:"):
            _, actuator, sensor, value = key.split(":")
            self._set_sensor(sensor, value == "1")

    def _command_actuator(self, actuator: str, commanded: bool):
        if actuator == "Y9":
            if commanded:
                self._activate_y9()
            else:
                self._deactivate_y9()
            return
        target = "fwd" if commanded else "home"
        if self._act_pos.get(actuator) == target:
            return
        self._act_pos[actuator] = target

        for k in list(self._active_timers):
            if k.startswith(f"MOVE:{actuator}:"):
                del self._active_timers[k]

        travel = TRAVEL.get(actuator, 0.4)
        if isinstance(travel, (int, float)):
            travel = {"fwd": travel, "home": travel}
        delay = travel.get(target, 0.4)
        cfg = PLANT.get(actuator, {})
        for sensor, value in cfg.get(target, {}).items():
            self._active_timers[f"MOVE:{actuator}:{sensor}:{'1' if value else '0'}"] = delay

    def _activate_y9(self):
        if self._y9_busy or self._y9_position != 0:
            return False
        self._set_sensor("S14", False)
        self._set_sensor("S10", False)
        self._set_sensor("S16", False)
        self._active_timers["Y9_up_mid"] = Y9_UP_MID
        self._y9_busy = True
        return True

    def _deactivate_y9(self):
        if self._y9_busy or self._y9_position <= 0:
            return False
        self._set_sensor("S16", False)
        self._active_timers["Y9_down_mid"] = Y9_DOWN_MID
        self._y9_busy = True
        return True

    # ------------------------------------------------------------------
    # Rutina del PLC
    # ------------------------------------------------------------------
    def _plc_scan(self, dt: float):
        estop = self._sensor("S1_EMERGENCY_STOP")
        start = self._cmd("CMD_START")
        stop = self._cmd("CMD_CYCLE_STOP")
        reset = self._cmd("CMD_RESET")
        manual = self._cmd("MODE_MANUAL")
        step_mode = self._cmd("MODE_STEP")
        continuous = self._cmd("S4_CONTINUOUS")
        single = self._cmd("S2_SINGLE")
        btn = self._cmd("BTN_STEP")
        ack = self._cmd("ACK_ALARMS")

        trig = btn and not self._btn_mem
        self._btn_mem = btn
        start_trig = start and not self._start_mem
        self._start_mem = start
        stop_trig = stop and not self._stop_mem
        self._stop_mem = stop
        reset_trig = reset and not self._reset_mem
        self._reset_mem = reset
        ack_trig = ack and not self._ack_mem
        self._ack_mem = ack

        # Alarmas (cualquiera para la rutina)
        h3 = self._alarm_h3_override if self._alarm_h3_override is not None else self._sensor("S8")
        h8 = self._alarm_h8_override if self._alarm_h8_override is not None else not self._sensor("S23")
        alarm_active = bool(h3 or h8)
        if alarm_active:
            self._alarm_latch = True
        if reset_trig or ack_trig:
            self._alarm_latch = False
            self._clear_cmd("CMD_RESET")
            self._clear_cmd("ACK_ALARMS")

        # Reset general: E-stop / alarma / manual / reset
        if (not estop) or self._alarm_latch or manual or reset_trig:
            self._paso_alambre = 0
            self._paso_pinza = 0
            self._start_latch = False
            self._stop_req = False
            for name in self._auto:
                self._auto[name] = False

        # Arranque
        if start_trig:
            if estop and not self._alarm_latch and not manual and self._paso_alambre == 0 and self._paso_pinza == 0 and self._sensor("S14"):
                self._start_latch = True
                self._stop_req = False
            self._clear_cmd("CMD_START")

        if stop_trig:
            self._stop_req = True
            self._clear_cmd("CMD_CYCLE_STOP")

        # Subproceso orientador
        self._auto["Y1"] = self._sensor("S14") and not self._sensor("S9")

        if not manual and not self._alarm_latch and estop:
            pa = self._paso_alambre
            pp = self._paso_pinza
            gate = (not step_mode) or trig

            # ==================== RAMA ALAMBRE ====================
            if pa == 0:
                if self._start_latch and self._sensor("S14"):
                    self._paso_alambre = 10
            elif pa == 10:
                self._auto["Y15"] = True
                self._auto["Y14"] = True
                self._auto["Y9"] = True
                if self._sensor("S18") and gate:
                    self._paso_alambre = 20
            elif pa == 20:
                self._auto["Y17"] = True
                if self._sensor("S21") and gate:
                    self._paso_alambre = 30
            elif pa == 30:
                self._auto["Y17"] = False
                self._auto["Y15"] = False
                if self._sensor("S19") and gate:
                    self._paso_alambre = 40
            elif pa == 40:
                self._auto["Y18"] = True
                if self._sensor("S22") and gate:
                    self._paso_alambre = 50
            elif pa == 50:
                self._auto["Y16"] = True
                if self._sensor("S20") and self._sensor("S16") and gate:
                    self._paso_alambre = 60
            elif pa == 60:
                self._auto["Y18"] = False
                self._auto["Y12"] = True
                if self._sensor("S17") and gate:
                    self._paso_alambre = 70
            elif pa == 70:
                self._auto["Y14"] = False
                self._auto["Y10"] = True
                self._auto["Y16"] = False
                if self._ton["T_1T5"] >= ST_TIMERS["T_1T5"][0] and gate:
                    self._paso_alambre = 80
            elif pa == 80:
                self._auto["Y12"] = False
                self._auto["Y9"] = False
                self._paso_alambre = 0
                if continuous and not single and not self._stop_req:
                    self._start_latch = True

            # ==================== RAMA PINZA ====================
            if pp == 0:
                if self._paso_alambre >= 10 and self._ton["T_2T5"] >= ST_TIMERS["T_2T5"][0]:
                    self._paso_pinza = 10
            elif pp == 10:
                self._auto["Y3"] = True
                self._auto["Y10"] = False
                if self._ton["T_1T3"] >= ST_TIMERS["T_1T3"][0] and gate:
                    self._paso_pinza = 20
            elif pp == 20:
                self._auto["Y11"] = False
                self._auto["Y12"] = False
                if self._sensor("S15") and gate:
                    self._paso_pinza = 30
            elif pp == 30:
                self._auto["M1"] = True
                self._auto["Y9"] = False
                if self._ton["T_2T4"] >= ST_TIMERS["T_2T4"][0]:
                    self._auto["M1"] = False
                if self._sensor("S10") and gate:
                    self._paso_pinza = 40
            elif pp == 40:
                self._auto["M2"] = True
                self._auto["Y6"] = True
                self._auto["Y11"] = True
                self._auto["Y24"] = False
                if self._ton["T_1T1"] >= ST_TIMERS["T_1T1"][0] and gate:
                    self._paso_pinza = 50
            elif pp == 50:
                self._auto["M2"] = False
                self._auto["Y6"] = False
                if self._sensor("S11") and gate:
                    self._paso_pinza = 60
            elif pp == 60:
                self._auto["Y7"] = True
                if self._sensor("S12") and gate:
                    self._paso_pinza = 70
            elif pp == 70:
                self._auto["Y8"] = True
                if self._ton["T_2T7"] >= ST_TIMERS["T_2T7"][0] and gate:
                    self._paso_pinza = 80
            elif pp == 80:
                self._auto["Y8"] = False
                if self._ton["T_2T6"] >= ST_TIMERS["T_2T6"][0] and gate:
                    self._paso_pinza = 90
            elif pp == 90:
                self._auto["Y7"] = False
                self._auto["Y24"] = True
                if self._sensor("S13") and gate:
                    self._auto["Y3"] = False
                    self._auto["Y24"] = False
                    self._paso_pinza = 0

            # Fin de ciclo
            if self._paso_alambre == 0 and self._paso_pinza == 0 and self._start_latch:
                if self._stop_req or single or not continuous:
                    self._start_latch = False
                    self._stop_req = False

        # TON de la rutina
        for name, (pt, cond) in ST_TIMERS.items():
            if cond(self._paso_alambre, self._paso_pinza):
                self._ton[name] += dt
            else:
                self._ton[name] = 0.0

        # Multiplexor Auto/Manual (E-stop bloquea siempre; alarma no bloquea en manual)
        for name in self._phys_names:
            if not estop:
                value = False
            elif manual:
                addr = self._cmd_addr.get(name)
                value = bool(self._reg_written.get(addr, 0)) if addr is not None else False
            else:
                value = bool(self._auto.get(name, False))
            self._phys[name] = value
            self._command_actuator(name, value)

        # Salidas fisicas y estado
        self._coil_values = {}
        for name in self._phys_names:
            a = self._coil_addrs.get(name)
            if a is not None:
                self._coil_values[a] = bool(self._phys.get(name, False))
        self._coil_values[self._coil_addrs.get("H8_LAMP", 27)] = bool(h8)
        self._coil_values[self._coil_addrs.get("H3_LAMP", 28)] = bool(h3)
        self._coil_values[self._coil_addrs.get("SERVO_PULSE", 0)] = False

        # Regenerar registros de lectura
        for name, info in self.tags.items():
            if info.get("type") == "holding_register":
                a = info["address"]
                self._reg_values[a] = int(self._reg_written.get(a, 0)) & 0xFFFF

        self._set_hr("Paso_Alambre", self._paso_alambre)
        self._set_hr("Paso_Pinza", self._paso_pinza)
        self._set_hr("STEP_NUMBER", self._paso_pinza)
        if not estop:
            state = 5
        elif self._alarm_latch:
            state = 6
        elif manual:
            state = 4
        elif step_mode and self._start_latch:
            state = 3
        elif self._start_latch:
            state = 2
        else:
            state = 1
        self._set_hr("MACHINE_STATE", state)
        self._set_hr("H8", int(h8))
        self._set_hr("H3", int(h3))
        self._set_hr("SERVO_FAULT", 0)
        self._set_hr("SERVO_NOT_HOMED", 0 if self._servo_homed else 1)
        self._set_hr("STEP_TIMEOUT", 0)

    # ------------------------------------------------------------------
    # Servo simulado
    # ------------------------------------------------------------------
    def _servo_tick(self, dt: float):
        enable = self._cmd("CMD_ENABLE")
        if not enable:
            self._servo_enabled = False
            self._servo_busy = False
            self._servo_jog = 0
        else:
            self._servo_enabled = True

        if self._servo_enabled:
            if self._cmd("CMD_HOME"):
                self._servo_pos = 0
                self._servo_target = 0
                self._servo_homed = True
                self._servo_busy = False
                self._servo_jog = 0
                self._clear_cmd("CMD_HOME")
            if self._cmd("CMD_MOVE"):
                lo = self._cmd_int("SERVO_POS_LO")
                hi = self._cmd_int("SERVO_POS_HI")
                self._servo_target = (hi << 16) | lo
                self._servo_busy = True
                self._servo_jog = 0
                self._clear_cmd("CMD_MOVE")
            if self._cmd("CMD_STOP"):
                self._servo_busy = False
                self._servo_jog = 0
                self._clear_cmd("CMD_STOP")
            if self._cmd("CMD_JOG_FWD"):
                self._servo_jog = 1
            elif self._cmd("CMD_JOG_REV"):
                self._servo_jog = -1
            elif not self._servo_busy:
                self._servo_jog = 0

        step = SERVO_RATE * dt
        if self._servo_busy:
            delta = self._servo_target - self._servo_pos
            if abs(delta) <= step:
                self._servo_pos = self._servo_target
                self._servo_busy = False
            else:
                self._servo_pos += int(step) if delta > 0 else -int(step)
                self._servo_dir = delta < 0
        elif self._servo_jog:
            self._servo_pos += int(step) * self._servo_jog
            self._servo_dir = self._servo_jog < 0

        self._set_sensor("IN_POSITION", self._servo_enabled and not self._servo_busy and not self._servo_jog)
        self._set_sensor("HOME_SENSOR", self._servo_homed and self._servo_pos == 0)
        self._coil_values[self._coil_addrs.get("SERVO_ENABLE", 3)] = self._servo_enabled
        self._coil_values[self._coil_addrs.get("SERVO_DIR", 2)] = self._servo_dir
        self._set_hr("SERVO_POSACT_LO", self._servo_pos & 0xFFFF)
        self._set_hr("SERVO_POSACT_HI", (self._servo_pos >> 16) & 0xFFFF)
        if not self._servo_enabled:
            st = 0
        elif self._servo_busy:
            st = 3
        elif self._servo_jog:
            st = 4
        else:
            st = 1
        self._set_hr("SERVO_STATUS", st)

    # ------------------------------------------------------------------
    # Alarmas y estado
    # ------------------------------------------------------------------
    def toggle_h3(self):
        with self._lock:
            self._alarm_h3_override = not self._alarm_h3_override if self._alarm_h3_override else True

    def toggle_h8(self):
        with self._lock:
            self._alarm_h8_override = not self._alarm_h8_override if self._alarm_h8_override else True

    def toggle_estop(self):
        with self._lock:
            estop = self._sensor_addrs.get("S1_EMERGENCY_STOP")
            if estop is not None:
                self._discrete[estop] = not self._discrete.get(estop, True)

    def get_estop(self) -> bool:
        with self._lock:
            return self._sensor("S1_EMERGENCY_STOP")

    def get_status(self) -> str:
        with self._lock:
            activos = [k for k, v in self._phys.items() if v]
            sensores = ", ".join(
                f"{s}({a})" for s, a in sorted(self._sensor_addrs.items(), key=lambda x: x[1])
                if self._discrete.get(a)
            )
            return "\n".join([
                f"  Pasos: Alambre={self._paso_alambre} Pinza={self._paso_pinza}",
                f"  Modo: {'MANUAL' if self._cmd('MODE_MANUAL') else 'AUTO'}"
                f"{' + PASO' if self._cmd('MODE_STEP') else ''}"
                f"{' + CONTINUO' if self._cmd('S4_CONTINUOUS') else ''}",
                f"  E-Stop: {'LIBRE' if self._sensor('S1_EMERGENCY_STOP') else 'PULSADO'}",
                f"  Alarmas: H3={'ON' if self._alarm_h3_override else 'AUTO'} H8={'ON' if self._alarm_h8_override else 'AUTO'}",
                f"  Activos: {', '.join(activos) if activos else 'ninguno'}",
                f"  Servo: {'ON' if self._servo_enabled else 'OFF'} pos={self._servo_pos} homed={self._servo_homed}",
                f"  Sensores ON: {sensores or 'ninguno'}",
            ])

    # ------------------------------------------------------------------
    # Callback de Modbus
    # ------------------------------------------------------------------
    async def plc_action_callback(self, fc: int, start_addr: int, addr: int,
                                  count: int, registers: list, set_values):
        if fc == 2:
            with self._lock:
                self._update_di(start_addr, addr, count, registers)
        elif fc == 1:
            with self._lock:
                self._update_coils(start_addr, addr, count, registers)
        elif fc == 3:
            with self._lock:
                self._update_hr(start_addr, addr, count, registers)
        elif fc in (5, 15):
            with self._lock:
                if set_values is None:
                    return None
                values = set_values if isinstance(set_values, list) else [set_values]
                if fc == 5:
                    self._coil_written[addr] = bool(values[0])
                else:
                    for i, v in enumerate(values):
                        self._coil_written[addr + i] = bool(v)
        elif fc in (6, 16):
            with self._lock:
                if set_values is None:
                    return None
                values = set_values if isinstance(set_values, list) else [set_values]
                if fc == 6:
                    self._reg_written[addr] = int(values[0])
                else:
                    for i, v in enumerate(values):
                        self._reg_written[addr + i] = int(v)
        return None

    @staticmethod
    def _set_bit(registers: list, address: int, start_addr: int, value: bool):
        reg_idx = (address - start_addr) // 16
        bit_idx = address % 16
        if 0 <= reg_idx < len(registers):
            if value:
                registers[reg_idx] |= (1 << bit_idx)
            else:
                registers[reg_idx] &= ~(1 << bit_idx)

    def _update_di(self, start_addr: int, addr: int, count: int, registers: list):
        for sensor_addr, value in self._discrete.items():
            self._set_bit(registers, sensor_addr, start_addr, value)

    def _update_coils(self, start_addr: int, addr: int, count: int, registers: list):
        for coil_addr, value in self._coil_values.items():
            self._set_bit(registers, coil_addr, start_addr, value)

    def _update_hr(self, start_addr: int, addr: int, count: int, registers: list):
        range_end = addr + count
        for reg_addr, value in self._reg_values.items():
            if addr <= reg_addr < range_end:
                registers[reg_addr - start_addr] = value


def load_tags(profile_name: str) -> dict:
    return _load_tags(profile_name)


# =============================================================================
# Interfaz interactiva
# =============================================================================
def _stdin_loop(plc: SimulatedPLC):
    for line in sys.stdin:
        cmd = line.strip().lower()
        if cmd == "h3":
            plc.toggle_h3()
        elif cmd == "h8":
            plc.toggle_h8()
        elif cmd == "e":
            plc.toggle_estop()
            print(f"  E-Stop: {'LIBRE' if plc.get_estop() else 'PULSADO'}")
        elif cmd == "s":
            print(plc.get_status())
        elif cmd == "q":
            print("\nDeteniendo...")
            plc.stop()
            os._exit(0)


def main() -> int:
    ip = sys.argv[1] if len(sys.argv) > 1 else "0.0.0.0"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 5020
    profile_name = sys.argv[3] if len(sys.argv) > 3 else "generic_kinco"

    tags = load_tags(profile_name)
    if not tags:
        print(f"ERROR: No se pudo cargar el perfil '{profile_name}'")
        return 1

    print(f"Perfil cargado: {len(tags)} tags")

    plc = SimulatedPLC(tags)
    plc.start()

    from pymodbus.simulator import SimDevice, SimData, DataType
    from pymodbus.server import StartTcpServer

    device = SimDevice(
        id=1,
        simdata=(
            [SimData(address=0, count=2000, values=False, datatype=DataType.BITS)],
            [SimData(address=0, count=2000, values=False, datatype=DataType.BITS)],
            [SimData(address=0, count=2000, values=0, datatype=DataType.REGISTERS)],
            [SimData(address=0, count=2000, values=0, datatype=DataType.REGISTERS)],
        ),
        action=plc.plc_action_callback,
    )

    thread = threading.Thread(target=_stdin_loop, args=(plc,), daemon=True)
    thread.start()

    print(f"Servidor Modbus TCP simulado en {ip}:{port} (perfil: {profile_name})")
    print("Simula el programa completo de referencia (2 ramas + servo independiente).")
    print("Ejecuta el HMI en otra terminal. Presiona Ctrl+C o 'q' para detener.")
    print("Comandos: e=estop, h3=toggle H3, h8=toggle H8, s=status, q=quit")

    try:
        StartTcpServer(context=device, address=(ip, port))
    except KeyboardInterrupt:
        print("\nDeteniendo...")
    finally:
        plc.stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
