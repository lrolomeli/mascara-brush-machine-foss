"""Arranque del servicio web del nucleo Ma1 (sin interfaz grafica).

Uso::

    # Configurar el PIN de operario la primera vez (queda en app_config.local)
    python -m hmi.api --set-pin

    # Arrancar la API y la interfaz web
    python -m hmi.api

    # Forzar bind/puerto desde linea de comandos
    python -m hmi.api --bind 0.0.0.0 --port 8080
"""

from __future__ import annotations

import argparse
import getpass
import logging
import secrets
import sys

import uvicorn

from hmi.api.app import create_app
from hmi.api.auth import auth_from_config, hash_pin
from hmi.app_config import CONFIG_DIR, load_app_config, save_app_config
from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile
from hmi.core.instance_lock import InstanceLock
from hmi.core.lease import LeaseManager
from hmi.core.runtime import MachineRuntime
from hmi.core.service import ControlPolicy, MachineService
from hmi.core.state import MachineState
from hmi.db import build_telemetry
from hmi.diag_log import build_diagnostics_log
from hmi.logic.machine import MachineModel
from hmi.logic.tags import CRITICAL_TAGS


def construir_servicio(cfg: dict) -> MachineService:
    """Crea el runtime, el estado y el servicio a partir de la configuracion."""
    plc = cfg.get("plc", {})
    polling = cfg.get("polling", {})
    control = cfg.get("control", {})

    perfil_nombre = str(plc.get("profile", "generic_kinco"))
    if perfil_nombre.endswith(".json"):
        perfil_nombre = perfil_nombre[:-5]
    perfil_path = CONFIG_DIR / "plc_profiles" / f"{perfil_nombre}.json"
    maquina_path = CONFIG_DIR / "machines" / f"{cfg.get('machine', 'ma1')}.json"

    profile = PLCProfile.from_json(perfil_path)
    model = MachineModel.from_json(maquina_path)
    adapter = ModbusTCPAdapter(
        profile=profile,
        host=str(plc.get("ip", "127.0.0.1")),
        port=int(plc.get("port", 502)),
        unit_id=int(plc.get("unit_id", 1)),
        timeout=float(plc.get("timeout_ms", 3000)) / 1000.0,
    )
    runtime = MachineRuntime(
        adapter,
        poll_interval_ms=int(polling.get("interval_ms", 250)),
        reconnect_ms=int(plc.get("reconnect_ms", 5000)),
        display_interval_ms=int(polling.get("display_ms", 1000)),
        critical_tags=list(CRITICAL_TAGS),
        display_tags=[nombre for nombre in profile.tags
                      if nombre not in set(CRITICAL_TAGS)],
    )
    lease = LeaseManager(
        timeout_s=float(control.get("lease_timeout_s", 10)),
        preempt_s=float(control.get("lease_request_timeout_s", 30)),
    )
    policy = ControlPolicy(
        remote_start_enabled=bool(control.get("remote_start_enabled", False)),
        servo_max_delta=int(control.get("servo_max_delta", 20000)),
        servo_min_speed=int(control.get("servo_min_speed", 5000)),
        servo_max_speed=int(control.get("servo_max_speed", 30000)),
    )
    service = MachineService(
        runtime, MachineState(model), model, lease=lease, policy=policy)
    service.bind()
    return service


def configurar_pin() -> int:
    """Pide un PIN y lo guarda hasheado en app_config.local.json."""
    cfg = load_app_config()
    pin = getpass.getpass("PIN de operario (min. 4 digitos): ")
    if len(pin) < 4:
        print("PIN demasiado corto", file=sys.stderr)
        return 2
    if pin != getpass.getpass("Repite el PIN: "):
        print("Los PIN no coinciden", file=sys.stderr)
        return 2
    auth = cfg.setdefault("auth", {})
    auth["operator_pin_hash"] = hash_pin(pin)
    auth.setdefault("secret", secrets.token_hex(32))
    path = save_app_config(cfg)
    print(f"PIN guardado en {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m hmi.api",
        description="Servicio web del nucleo Ma1 (sin Qt).",
    )
    parser.add_argument("--bind", help="Interfaz de escucha (por defecto, config)")
    parser.add_argument("--port", type=int, help="Puerto (por defecto, config)")
    parser.add_argument("--set-pin", action="store_true",
                        help="Configurar el PIN de operario y salir")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.set_pin:
        return configurar_pin()

    cfg = load_app_config()
    web = cfg.get("web", {})
    bind = args.bind or str(web.get("bind", "0.0.0.0"))
    port = args.port or int(web.get("port", 8080))

    auth = auth_from_config(cfg)
    if not auth.operator_pin_hash:
        print("AVISO: no hay PIN configurado; la web sera solo de lectura.\n"
              "       Ejecuta: python -m hmi.api --set-pin", file=sys.stderr)
    if not auth.secret:
        print("AVISO: falta auth.secret; las sesiones caducan al reiniciar.\n"
              "       Configura el PIN para generarlo.", file=sys.stderr)

    lock = InstanceLock()
    if not lock.acquire():
        print("Ya hay otro proceso controlando el PLC de esta maquina "
              "(el HMI u otra instancia de la web).\n"
              "Cierra el otro antes de arrancar este.", file=sys.stderr)
        return 3

    try:
        servicio = construir_servicio(cfg)
        telemetria = build_telemetry(cfg, servicio.runtime, servicio.model,
                                     CONFIG_DIR.parent)
        diag_log = build_diagnostics_log(cfg, servicio.runtime, CONFIG_DIR.parent)
        app = create_app(
            servicio, auth=auth,
            telemetry=telemetria.store if telemetria is not None else None)
        servicio.start()
        print(f"Ma1 web escuchando en http://{bind}:{port} "
              f"(PLC {cfg.get('plc', {}).get('ip')}:{cfg.get('plc', {}).get('port')})")
        try:
            uvicorn.run(app, host=bind, port=port, log_level="info")
        finally:
            servicio.stop()
            if telemetria is not None:
                telemetria.stop()
            if diag_log is not None:
                diag_log.close()
    finally:
        lock.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
