"""Consola minima del nucleo: ejecuta el enlace PLC sin interfaz grafica.

Sirve para comprobar que la maquina se puede leer (y pronto mandar) sin el
HMI de Qt, y para depurar en campo por SSH.

Ejemplos::

    # Resumen continuo (Ctrl+C para salir)
    python -m hmi.core --host 192.168.0.252

    # Un solo ciclo, util para scripts
    python -m hmi.core --host 127.0.0.1 --port 5020 --once
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from pathlib import Path

from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile
from hmi.core.events import EVENT_CONNECTION, EVENT_DATA, EVENT_ERROR
from hmi.core.runtime import MachineRuntime
from hmi.core.state import MachineSnapshot, MachineState
from hmi.logic.machine import MachineModel

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = PROJECT_ROOT / "config" / "plc_profiles" / "generic_kinco.json"
DEFAULT_MACHINE = PROJECT_ROOT / "config" / "machines" / "ma1.json"


def build_parser() -> argparse.ArgumentParser:
    """Argumentos de la consola del nucleo."""
    parser = argparse.ArgumentParser(
        prog="python -m hmi.core",
        description="Nucleo del HMI Ma1 sin interfaz grafica.",
    )
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE),
                        help="Ruta al perfil PLC (JSON)")
    parser.add_argument("--machine", default=str(DEFAULT_MACHINE),
                        help="Ruta al modelo de maquina (JSON)")
    parser.add_argument("--host", default="192.168.0.252")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--unit-id", type=int, default=1)
    parser.add_argument("--timeout-ms", type=int, default=3000)
    parser.add_argument("--poll-ms", type=int, default=100)
    parser.add_argument("--reconnect-ms", type=int, default=5000)
    parser.add_argument("--once", action="store_true",
                        help="Imprime un ciclo y termina")
    parser.add_argument("--every", type=float, default=1.0,
                        help="Segundos entre resumenes en modo continuo")
    return parser


def _resumen(snapshot: MachineSnapshot) -> str:
    return (
        f"modo={snapshot.mode} "
        f"reset={'si' if snapshot.in_reset else 'no'} "
        f"pasos={snapshot.step_wire}/{snapshot.step_grip} "
        f"servo={snapshot.servo.position} "
        f"alarmas={len(snapshot.alarms)}"
    )


def _crear_runtime(args: argparse.Namespace) -> MachineRuntime:
    profile = PLCProfile.from_json(args.profile)
    adapter = ModbusTCPAdapter(
        profile=profile,
        host=args.host,
        port=args.port,
        unit_id=args.unit_id,
        timeout=args.timeout_ms / 1000.0,
    )
    return MachineRuntime(adapter, poll_interval_ms=args.poll_ms,
                          reconnect_ms=args.reconnect_ms)


def _ejecutar_una_vez(runtime: MachineRuntime, state: MachineState,
                      timeout_s: float) -> int:
    listo = threading.Event()

    def esperar(event: str, payload: object) -> None:
        if event == EVENT_DATA:
            state.update(payload)
            listo.set()

    runtime.subscribe(esperar)
    runtime.start()
    try:
        if not listo.wait(timeout_s):
            print("Sin datos del PLC (revisa IP, cable o perfil)", file=sys.stderr)
            return 1
        print(_resumen(state.snapshot))
        return 0
    finally:
        runtime.stop()


def _ejecutar_continuo(runtime: MachineRuntime, state: MachineState,
                       cada_s: float) -> int:
    ultimo = 0.0

    def escuchar(event: str, payload: object) -> None:
        nonlocal ultimo
        if event == EVENT_CONNECTION:
            print(f"[PLC] {'conectado' if payload else 'sin conexion'}")
        elif event == EVENT_ERROR:
            print(f"[error] {payload}")
        elif event == EVENT_DATA:
            ahora = time.monotonic()
            if ahora - ultimo >= cada_s:
                ultimo = ahora
                print(_resumen(state.update(payload)))

    runtime.subscribe(escuchar)
    runtime.start()
    print(f"Leyendo {_describir_destino(runtime)} (Ctrl+C para salir)")
    try:
        while runtime.is_running():
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nParando...")
    finally:
        runtime.stop()
    return 0


def _describir_destino(runtime: MachineRuntime) -> str:
    """Descripcion corta del destino, para el mensaje de arranque."""
    adapter = runtime.adapter
    host = getattr(adapter, "_host", "?")
    port = getattr(adapter, "_port", "?")
    perfil = getattr(getattr(adapter, "profile", None), "name", "?")
    return f"{host}:{port} (perfil {perfil})"


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        model = MachineModel.from_json(args.machine)
        state = MachineState(model)
        runtime = _crear_runtime(args)
    except Exception as exc:  # noqa: BLE001 - error de configuracion
        print(f"Configuracion invalida: {exc}", file=sys.stderr)
        return 2

    if args.once:
        return _ejecutar_una_vez(runtime, state, args.timeout_ms / 1000.0)
    return _ejecutar_continuo(runtime, state, args.every)


if __name__ == "__main__":
    sys.exit(main())
