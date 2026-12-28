"""Servicio de mando: validacion de comandos, autoridad y estado.

Es la unica puerta de escritura al PLC para clientes externos (API web,
consola...). Aplica en el servidor las mismas reglas que el HMI Qt muestra
en pantalla, porque ocultar un boton no es una regla de seguridad:

- solo escribe quien tiene el mando (``LeaseManager``),
- el modo solo cambia con la maquina en RESET,
- el forzado de salidas exige MANUAL y un tag declarado en el modelo,
- el servo solo se mueve con la rutina parada y sin fallo,
- el arranque remoto esta deshabilitado por defecto.
"""

from __future__ import annotations

from dataclasses import dataclass

from hmi.core.events import (
    EVENT_COMMAND,
    EVENT_CONNECTION,
    EVENT_CONTROL,
    EVENT_DATA,
)
from hmi.core.lease import LeaseManager, TakeResult
from hmi.core.runtime import MachineRuntime
from hmi.core.state import MODE_AUTOMATIC, MODE_MANUAL, MachineState
from hmi.logic.commands import CommandRouter
from hmi.logic.machine import MachineModel
from hmi.logic.safety import output_block_reason


class CommandRejected(Exception):
    """El comando no es valido en el estado actual o para este cliente."""

    def __init__(self, reason: str, code: str = "rejected"):
        super().__init__(reason)
        self.reason = reason
        self.code = code


@dataclass(frozen=True)
class ControlPolicy:
    """Limites de seguridad configurables por maquina."""

    remote_start_enabled: bool = False
    servo_max_delta: int = 20000
    servo_min_speed: int = 5000
    servo_max_speed: int = 30000


# Acciones que se permiten sin tener el mando: siempre son seguras (parar o
# reconocer alarmas). Todo lo demas exige el lease.
PUBLIC_ACTIONS = frozenset({"stop", "ack_alarms"})


class MachineService:
    """Orquesta runtime, estado y comandos para clientes externos."""

    _ACTIONS = {
        "start": "_start",
        "stop": "_stop",
        "reset": "_reset",
        "step": "_step",
        "step_jump": "_step_jump",
        "step_prev": "_step_prev",
        "ack_alarms": "_ack_alarms",
        "set_mode": "_set_mode",
        "set_continuous": "_set_continuous",
        "set_step_mode": "_set_step_mode",
        "set_debug": "_set_debug",
        "force_output": "_force_output",
        "clear_outputs": "_clear_outputs",
        "servo_enable": "_servo_enable",
        "servo_home": "_servo_home",
        "servo_move": "_servo_move",
        "servo_move_relative": "_servo_move_relative",
        "servo_stop": "_servo_stop",
        "servo_reset_fault": "_servo_reset_fault",
    }

    def __init__(self, runtime: MachineRuntime, state: MachineState,
                 model: MachineModel, lease: LeaseManager | None = None,
                 policy: ControlPolicy | None = None):
        self._runtime = runtime
        self._state = state
        self._model = model
        self._lease = lease if lease is not None else LeaseManager()
        self._policy = policy if policy is not None else ControlPolicy()
        self._router = CommandRouter(runtime.write, model.output_commands)
        self._last_holder: str | None = None

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def bind(self) -> None:
        """Conecta el estado al bus del runtime (idempotente)."""
        self._runtime.subscribe(self._on_event)

    def _on_event(self, event: str, payload: object) -> None:
        if event == EVENT_DATA:
            self._state.update(payload)
        elif event == EVENT_CONNECTION:
            self._state.set_connected(bool(payload))

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------
    def status(self) -> dict:
        """Estado completo para la API: maquina + autoridad de mando."""
        lease = self._lease.status()
        return {
            "machine": self._state.snapshot.to_dict(),
            "control": {
                "holder": lease.holder,
                "holder_is_local": lease.holder_is_local,
                "pending": lease.pending,
                "pending_seconds": lease.pending_seconds,
                "expires_in": lease.expires_in,
            },
        }

    def snapshot(self):
        return self._state.snapshot

    @property
    def runtime(self) -> MachineRuntime:
        """Runtime compartido (lo usa la recoleccion de datos)."""
        return self._runtime

    @property
    def model(self):
        """Modelo de maquina activo."""
        return self._model

    def start(self) -> None:
        """Arranca el enlace con el PLC."""
        self._runtime.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Detiene el enlace con el PLC."""
        self._runtime.stop(timeout)

    def read_raw(self, requests: list[dict], timeout: float = 5.0) -> list[dict]:
        """Lectura directa de areas Modbus (pestana Diagnostico)."""
        return self._runtime.raw_read(requests).result(timeout=timeout)

    # ------------------------------------------------------------------
    # Autoridad de mando
    # ------------------------------------------------------------------
    def take_control(self, client_id: str, *, local: bool = False) -> TakeResult:
        result = self._lease.take(client_id, local=local)
        result = self._registrar_toma(result, client_id)
        self._emit(EVENT_CONTROL, {
            "event": result.value, "holder": client_id, "local": local})
        return result

    def claim_local(self, client_id: str = "panel") -> TakeResult:
        """El panel fisico reclama el mando al instante antes de escribir.

        No espera el aviso de preempcion: el operador que esta delante de la
        maquina manda ya, y la web pasa a ver el mando en el panel.
        """
        result = self._lease.take(client_id, local=True, force=True)
        result = self._registrar_toma(result, client_id)
        self._emit(EVENT_CONTROL, {
            "event": "claimed", "holder": client_id, "local": True})
        return result

    def renew_local(self, client_id: str = "panel") -> bool:
        """Renueva el mando del panel local si lo tiene.

        No toma el mando ni preempta a un remoto: si el titular no es el
        panel, devuelve False y no hace nada. Lo usa el latido periodico del
        HMI para que el mando local no caduque mientras la pantalla vive.
        """
        return self._lease.renew(client_id)

    def _registrar_toma(self, result: TakeResult,
                        client_id: str) -> TakeResult:
        if result != TakeResult.GRANTED:
            return result
        if self._last_holder is not None and self._last_holder != client_id:
            self._clear_level_commands()
        self._last_holder = client_id
        return result

    def release_control(self, client_id: str) -> bool:
        estado = self._lease.status()
        if not self._lease.release(client_id):
            return False
        self._last_holder = None
        self._clear_level_commands()
        self._emit(EVENT_CONTROL, {
            "event": "released", "holder": client_id,
            "local": estado.holder_is_local})
        return True

    def renew_control(self, client_id: str) -> bool:
        return self._lease.renew(client_id)

    def can_control(self, client_id: str) -> bool:
        return self._lease.can_control(client_id)

    def tick(self) -> None:
        """Comprueba caducidades. La API debe llamarlo periodicamente.

        Si el mando cambia de manos sin un ``release`` explicito (timeout,
        pestana cerrada, WiFi caido), se apagan los mandos de nivel para no
        dejar una salida forzada activa y sin operador.
        """
        holder = self._lease.status().holder
        if holder != self._last_holder:
            if self._last_holder is not None:
                self._clear_level_commands()
                self._emit(EVENT_CONTROL, {
                    "event": "expired", "holder": self._last_holder,
                    "local": False})
            self._last_holder = holder

    # ------------------------------------------------------------------
    # Comandos
    # ------------------------------------------------------------------
    def execute(self, client_id: str, action: str,
                params: dict | None = None) -> None:
        """Valida, audita y ejecuta una accion de mando.

        Todo intento (aceptado o rechazado) se publica como ``EVENT_COMMAND``
        para que la recoleccion pueda dejar traza.
        """
        params = params or {}
        try:
            handler_name = self._ACTIONS.get(action)
            if handler_name is None:
                raise CommandRejected(
                    f"accion desconocida: {action}", "unknown_action")
            if action not in PUBLIC_ACTIONS and not self._lease.can_control(client_id):
                raise CommandRejected(
                    "no tienes el mando de la maquina", "no_control")
            getattr(self, handler_name)(params)
        except CommandRejected as exc:
            self._audit(client_id, action, params, False, exc.code, exc.reason)
            raise
        except Exception as exc:  # noqa: BLE001 - se audita y se propaga
            self._audit(client_id, action, params, False,
                        "internal_error", str(exc))
            raise
        else:
            self._audit(client_id, action, params, True, "", "")

    def _audit(self, client_id: str, action: str, params: dict, ok: bool,
               code: str, reason: str) -> None:
        self._emit(EVENT_COMMAND, {
            "client_id": client_id,
            "action": action,
            "params": params,
            "ok": ok,
            "code": code,
            "reason": reason,
        })

    def _emit(self, event: str, payload: dict) -> None:
        bus = getattr(self._runtime, "bus", None)
        if bus is not None:
            bus.emit(event, payload)

    # --- Maquina ---
    def _start(self, _params: dict) -> None:
        snapshot = self._state.snapshot
        if snapshot.mode != MODE_AUTOMATIC:
            raise CommandRejected("el arranque exige modo AUTOMATICO", "wrong_mode")
        if not self._is_local_holder() and not self._policy.remote_start_enabled:
            raise CommandRejected(
                "el arranque remoto esta deshabilitado", "remote_start_disabled")
        self._router.start()

    def _stop(self, _params: dict) -> None:
        self._router.set_continuous(False)
        self._router.cycle_stop()

    def _reset(self, _params: dict) -> None:
        self._router.set_continuous(False)
        self._router.reset()

    def _step(self, _params: dict) -> None:
        if self._state.snapshot.mode != MODE_AUTOMATIC:
            raise CommandRejected("el paso a paso exige modo AUTOMATICO", "wrong_mode")
        self._router.step()

    def _step_jump(self, params: dict) -> None:
        self._require_step_debug()
        sub = self._int_param(params, "sub")
        step = self._int_param(params, "step")
        if not self._model.is_valid_target(sub, step):
            raise CommandRejected(
                f"paso {step} no existe en la subrutina {sub}", "bad_param")
        self._router.step_jump(sub, step)

    def _step_prev(self, params: dict) -> None:
        self._require_step_debug()
        snapshot = self._state.snapshot
        sub = params.get("sub", self._active_sub(snapshot))
        if isinstance(sub, bool) or not isinstance(sub, int):
            raise CommandRejected("'sub' debe ser entero", "bad_param")
        step = params.get("step", self._step_of(snapshot, sub))
        if isinstance(step, bool) or not isinstance(step, int):
            raise CommandRejected("'step' debe ser entero", "bad_param")
        target = self._model.previous_target(sub, step)
        if target is None:
            raise CommandRejected(
                f"no hay paso anterior a {sub}/{step}", "bad_param")
        self._router.step_jump(*target)

    def _ack_alarms(self, _params: dict) -> None:
        self._router.ack_alarms()

    def _set_mode(self, params: dict) -> None:
        mode = params.get("mode")
        if mode not in (MODE_MANUAL, MODE_AUTOMATIC):
            raise CommandRejected("mode debe ser MANUAL o AUTOMATIC", "bad_param")
        if not self._state.snapshot.in_reset:
            raise CommandRejected("solo se cambia de modo en RESET", "not_in_reset")
        self._router.set_mode(mode == MODE_MANUAL)

    def _set_continuous(self, params: dict) -> None:
        activo = self._bool_param(params, "active")
        if self._state.snapshot.mode != MODE_AUTOMATIC:
            raise CommandRejected("solo aplica en AUTOMATICO", "wrong_mode")
        self._router.set_continuous(activo)

    def _set_step_mode(self, params: dict) -> None:
        activo = self._bool_param(params, "active")
        if self._state.snapshot.mode != MODE_AUTOMATIC:
            raise CommandRejected("solo aplica en AUTOMATICO", "wrong_mode")
        self._router.set_step(activo)

    def _set_debug(self, params: dict) -> None:
        activo = self._bool_param(params, "active")
        snapshot = self._state.snapshot
        if snapshot.mode != MODE_MANUAL:
            raise CommandRejected("DEBUG solo aplica en MANUAL", "wrong_mode")
        if activo and snapshot.continuous:
            raise CommandRejected("DEBUG no se activa con CONTINUO", "wrong_mode")
        self._router.set_debug(activo)

    # --- Salidas forzadas ---
    def _force_output(self, params: dict) -> None:
        tag = params.get("tag")
        if tag not in self._model.output_commands:
            raise CommandRejected(f"salida no valida: {tag}", "bad_param")
        estado = self._state.snapshot
        if estado.mode != MODE_MANUAL:
            raise CommandRejected("el forzado exige modo MANUAL", "wrong_mode")
        activar = self._bool_param(params, "state")
        if activar:
            motivo = output_block_reason(self._model, estado.outputs, tag)
            if motivo:
                raise CommandRejected(motivo, "interlock")
        self._router.set_output(tag, activar)

    def _clear_outputs(self, _params: dict) -> None:
        if self._state.snapshot.mode != MODE_MANUAL:
            raise CommandRejected("el forzado exige modo MANUAL", "wrong_mode")
        self._router.clear_outputs()

    # --- Servo ---
    def _servo_enable(self, params: dict) -> None:
        self._require_servo_ready()
        self._router.servo_enable(self._bool_param(params, "active",
                                                   default=True))

    def _servo_home(self, _params: dict) -> None:
        self._require_servo_ready()
        self._router.servo_home()

    def _servo_move(self, _params: dict) -> None:
        self._require_servo_ready()
        self._router.servo_move()

    def _servo_move_relative(self, params: dict) -> None:
        self._require_servo_ready()
        delta = self._int_param(params, "delta")
        if delta == 0:
            raise CommandRejected("delta no puede ser 0", "bad_param")
        if abs(delta) > self._policy.servo_max_delta:
            raise CommandRejected(
                f"delta fuera de limite (+-{self._policy.servo_max_delta})",
                "bad_param")
        maxf = params.get("maxf")
        if maxf is not None:
            maxf = self._int_param(params, "maxf")
            if not (self._policy.servo_min_speed
                    <= maxf <= self._policy.servo_max_speed):
                raise CommandRejected(
                    f"maxf fuera de rango "
                    f"({self._policy.servo_min_speed}..{self._policy.servo_max_speed})",
                    "bad_param")
            self._router.set_servo_maxf(maxf)
        destino = self._state.snapshot.servo.position + delta
        self._router.servo_move_to(destino)

    def _servo_stop(self, _params: dict) -> None:
        self._router.servo_stop()

    def _servo_reset_fault(self, _params: dict) -> None:
        self._router.servo_reset_fault()

    # ------------------------------------------------------------------
    # Interno
    # ------------------------------------------------------------------
    def _require_servo_ready(self) -> None:
        snapshot = self._state.snapshot
        if not snapshot.in_reset:
            raise CommandRejected("el servo exige la rutina parada", "not_in_reset")
        if snapshot.servo_fault:
            raise CommandRejected("el servo esta en fallo", "servo_fault")

    def _require_step_debug(self) -> None:
        """Los saltos de paso solo existen en AUTOMATICO + PASO A PASO."""
        snapshot = self._state.snapshot
        if snapshot.mode != MODE_AUTOMATIC:
            raise CommandRejected(
                "la depuracion de pasos exige modo AUTOMATICO", "wrong_mode")
        if not snapshot.step_mode:
            raise CommandRejected(
                "activa PASO A PASO para saltar de paso", "wrong_mode")
        if snapshot.continuous:
            raise CommandRejected(
                "desactiva CONTINUO para saltar de paso", "wrong_mode")
        if snapshot.alarms:
            raise CommandRejected(
                "hay alarmas activas: resuelvelas antes de saltar", "alarm")
        if snapshot.servo_fault:
            raise CommandRejected(
                "el servo esta en fallo: resuelvelo antes de saltar",
                "servo_fault")

    @staticmethod
    def _active_sub(snapshot) -> int:
        if snapshot.sub_id:
            return int(snapshot.sub_id)
        for sub, paso in ((1, snapshot.step_wire),
                          (2, snapshot.step_grip),
                          (3, snapshot.step_sub3)):
            if paso:
                return sub
        return 1

    @staticmethod
    def _step_of(snapshot, sub: int) -> int:
        return {
            1: snapshot.step_wire,
            2: snapshot.step_grip,
            3: snapshot.step_sub3,
        }.get(sub, 0)

    def _is_local_holder(self) -> bool:
        status = self._lease.status()
        return bool(status.holder_is_local)

    def _clear_level_commands(self) -> None:
        snapshot = self._state.snapshot
        if snapshot.is_manual:
            self._router.clear_outputs()
            self._router.set_debug(False)

    @staticmethod
    def _bool_param(params: dict, name: str, default: bool | None = None) -> bool:
        if name not in params:
            if default is None:
                raise CommandRejected(f"falta el parametro '{name}'", "bad_param")
            return default
        value = params[name]
        if not isinstance(value, bool):
            raise CommandRejected(f"'{name}' debe ser booleano", "bad_param")
        return value

    @staticmethod
    def _int_param(params: dict, name: str) -> int:
        if name not in params:
            raise CommandRejected(f"falta el parametro '{name}'", "bad_param")
        value = params[name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise CommandRejected(f"'{name}' debe ser entero", "bad_param")
        return value
