"""Tests del servicio de mando: reglas de seguridad y lease."""

from __future__ import annotations

from pathlib import Path

import pytest
from hmi.core.events import EVENT_COMMAND, EVENT_DATA, EventBus
from hmi.core.lease import LeaseManager, TakeResult
from hmi.core.service import CommandRejected, ControlPolicy, MachineService
from hmi.core.state import MachineState
from hmi.logic import tags
from hmi.logic.machine import MachineModel

MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


class FakeRuntime:
    """Runtime sin PLC: solo captura escrituras y suscriptores."""

    def __init__(self) -> None:
        self.writes: list[tuple[str, object]] = []
        self.listeners: list = []
        self.bus = EventBus()

    def subscribe(self, listener) -> None:
        self.listeners.append(listener)

    def write(self, tag: str, value: object) -> None:
        self.writes.append((tag, value))

    def emit(self, event: str, payload: object) -> None:
        for listener in list(self.listeners):
            listener(event, payload)


class FakeClock:
    def __init__(self, start: float = 100.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def crear(policy: ControlPolicy | None = None,
          lease: LeaseManager | None = None):
    estado = MachineState(MODELO)
    runtime = FakeRuntime()
    servicio = MachineService(runtime, estado, MODELO,
                              lease=lease, policy=policy)
    servicio.bind()
    return servicio, runtime, estado


def tomar_local(servicio: MachineService) -> None:
    assert servicio.take_control("panel", local=True) == TakeResult.GRANTED


def test_bind_actualiza_el_estado():
    servicio, runtime, _estado = crear()

    runtime.emit(EVENT_DATA, {tags.PASO_ALAMBRE: 7})

    assert servicio.snapshot().step_wire == 7


def test_sin_mando_no_se_puede_arrancar():
    servicio, _runtime, estado = crear()
    estado.update({tags.MODE_MANUAL: 0})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("intruso", "start")

    assert error.value.code == "no_control"


def test_panel_local_arranca_en_automatico():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 0})

    servicio.execute("panel", "start")

    assert (tags.CMD_START, True) in runtime.writes


def test_arranque_remoto_deshabilitado_por_defecto():
    servicio, _runtime, estado = crear()
    servicio.take_control("movil")
    estado.update({tags.MODE_MANUAL: 0})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("movil", "start")

    assert error.value.code == "remote_start_disabled"


def test_arranque_remoto_se_puede_habilitar():
    servicio, runtime, estado = crear(
        policy=ControlPolicy(remote_start_enabled=True))
    servicio.take_control("movil")
    estado.update({tags.MODE_MANUAL: 0})

    servicio.execute("movil", "start")

    assert (tags.CMD_START, True) in runtime.writes


def test_arranque_exige_modo_automatico():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 1})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "start")

    assert error.value.code == "wrong_mode"


def test_modo_solo_se_cambia_en_reset():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.PASO_ALAMBRE: 4})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "set_mode", {"mode": "AUTOMATIC"})

    assert error.value.code == "not_in_reset"


def test_forzado_exige_manual_y_tag_del_modelo():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 0})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "force_output",
                         {"tag": "CMD_Y3", "state": True})
    assert error.value.code == "wrong_mode"

    estado.update({tags.MODE_MANUAL: 1})
    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "force_output",
                         {"tag": "CMD_INVENTADO", "state": True})
    assert error.value.code == "bad_param"

    servicio.execute("panel", "force_output", {"tag": "CMD_Y3", "state": True})
    assert ("CMD_Y3", True) in runtime.writes


def test_stop_es_publico_y_no_exige_mando():
    servicio, runtime, _estado = crear()

    servicio.execute("cualquiera", "stop")

    assert (tags.CMD_CYCLE_STOP, True) in runtime.writes


def test_debug_solo_en_manual():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 0})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "set_debug", {"active": True})

    assert error.value.code == "wrong_mode"


def test_servo_mueve_relativo_desde_la_posicion_real():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.SERVO_POS_ACTUAL: 1000})

    servicio.execute("panel", "servo_move_relative", {"delta": 500})

    assert (tags.SERVO_POS_LO, 1500) in runtime.writes
    assert (tags.SERVO_POS_HI, 0) in runtime.writes
    assert (tags.CMD_MOVE, True) in runtime.writes


def test_servo_respeta_el_limite_de_delta():
    servicio, _runtime, estado = crear(
        policy=ControlPolicy(servo_max_delta=1000))
    tomar_local(servicio)
    estado.update({tags.SERVO_POS_ACTUAL: 0})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "servo_move_relative", {"delta": 1001})

    assert error.value.code == "bad_param"


def test_servo_maxf_respeta_el_rango():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.SERVO_POS_ACTUAL: 0})

    for maxf in (4000, 30001):
        with pytest.raises(CommandRejected) as error:
            servicio.execute("panel", "servo_move_relative",
                             {"delta": 100, "maxf": maxf})
        assert error.value.code == "bad_param"

    servicio.execute("panel", "servo_move_relative",
                     {"delta": 100, "maxf": 10000})


def test_servo_exige_rutina_parada():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.PASO_PINZA: 2})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "servo_move", {})

    assert error.value.code == "not_in_reset"


def test_servo_en_fallo_no_se_mueve():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.SERVO_FAULT: True})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "servo_move", {})

    assert error.value.code == "servo_fault"


def test_pierde_el_mando_y_apaga_forzados():
    reloj = FakeClock()
    lease = LeaseManager(timeout_s=5, preempt_s=1, clock=reloj)
    servicio, runtime, estado = crear(lease=lease)
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 1})
    servicio.execute("panel", "force_output", {"tag": "CMD_Y3", "state": True})

    reloj.advance(10)
    servicio.tick()

    assert ("CMD_Y3", False) in runtime.writes
    assert (tags.MODE_DEBUG, False) in runtime.writes
    assert servicio.status()["control"]["holder"] is None


def test_accion_desconocida():
    servicio, _runtime, _estado = crear()

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "autodestruccion")

    assert error.value.code == "unknown_action"


def test_status_incluye_maquina_y_control():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.PASO_ALAMBRE: 9})

    datos = servicio.status()

    assert datos["machine"]["steps"]["wire"] == 9
    assert datos["control"]["holder"] == "panel"
    assert datos["control"]["holder_is_local"] is True


def test_claim_local_preempta_al_remoto_y_apaga_forzados():
    servicio, runtime, estado = crear()
    servicio.take_control("movil")
    estado.update({tags.MODE_MANUAL: 1})
    servicio.execute("movil", "force_output", {"tag": "CMD_Y3", "state": True})

    servicio.claim_local()

    assert servicio.can_control("panel") is True
    assert servicio.can_control("movil") is False
    assert ("CMD_Y3", False) in runtime.writes


def test_execute_audita_en_el_bus():
    servicio, runtime, estado = crear()
    eventos: list[tuple[str, object]] = []
    runtime.bus.subscribe(lambda nombre, payload: eventos.append((nombre, payload)))

    with pytest.raises(CommandRejected):
        servicio.execute("intruso", "start")

    assert eventos[0][0] == EVENT_COMMAND
    assert eventos[0][1]["action"] == "start"
    assert eventos[0][1]["ok"] is False
    assert eventos[0][1]["code"] == "no_control"

    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 0})
    eventos.clear()
    servicio.execute("panel", "start")

    assert eventos[0][1]["ok"] is True
    assert eventos[0][1]["reason"] == ""


def _en_paso_a_paso(estado) -> None:
    estado.update({
        tags.MODE_MANUAL: 0,
        tags.MODE_STEP: 1,
        tags.S4_CONTINUOUS: 0,
    })


def test_step_jump_exige_automatico_y_paso_a_paso():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    estado.update({tags.MODE_MANUAL: 1})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "step_jump", {"sub": 1, "step": 100})
    assert error.value.code == "wrong_mode"

    estado.update({tags.MODE_MANUAL: 0})
    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "step_jump", {"sub": 1, "step": 100})
    assert error.value.code == "wrong_mode"

    _en_paso_a_paso(estado)
    servicio.execute("panel", "step_jump", {"sub": 1, "step": 100})
    assert (tags.SUB_SELECT, 1) in runtime.writes
    assert (tags.STEP_TARGET, 100) in runtime.writes
    assert (tags.CMD_STEP_JUMP, True) in runtime.writes


def test_step_jump_rechaza_paso_inexistente_y_continuo():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    _en_paso_a_paso(estado)

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "step_jump", {"sub": 1, "step": 200})
    assert error.value.code == "bad_param"

    estado.update({tags.MODE_MANUAL: 0, tags.MODE_STEP: 1,
                   tags.S4_CONTINUOUS: 1})
    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "step_jump", {"sub": 1, "step": 100})
    assert error.value.code == "wrong_mode"


def test_step_prev_calcula_el_paso_anterior():
    servicio, runtime, estado = crear()
    tomar_local(servicio)
    _en_paso_a_paso(estado)
    estado.update({
        tags.MODE_MANUAL: 0,
        tags.MODE_STEP: 1,
        tags.PASO_PINZA: 200,
        tags.SUB_ID: 2,
    })

    servicio.execute("panel", "step_prev", {})

    assert (tags.SUB_SELECT, 1) in runtime.writes
    assert (tags.STEP_TARGET, 150) in runtime.writes
    assert (tags.CMD_STEP_JUMP, True) in runtime.writes


def test_step_prev_rechaza_el_primero():
    servicio, _runtime, estado = crear()
    tomar_local(servicio)
    _en_paso_a_paso(estado)

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "step_prev", {"sub": 1, "step": 100})
    assert error.value.code == "bad_param"


def test_renew_local_mantiene_el_mando_sin_caducar():
    clock = FakeClock()
    lease = LeaseManager(timeout_s=10, clock=clock)
    servicio, runtime, _estado = crear(lease=lease)
    servicio.claim_local()

    clock.advance(6)
    assert servicio.renew_local() is True
    clock.advance(6)
    assert servicio.status()["control"]["holder"] == "panel"
    servicio.tick()
    assert not any(tag == "CMD_Y3" and value is False
                   for tag, value in runtime.writes)

    clock.advance(11)
    servicio.tick()
    assert servicio.status()["control"]["holder"] is None
    assert ("CMD_Y3", False) in runtime.writes


def test_renew_local_no_roba_el_mando_a_un_remoto():
    servicio, _runtime, _estado = crear()
    servicio.take_control("movil")

    assert servicio.renew_local() is False
    assert servicio.status()["control"]["holder"] == "movil"
