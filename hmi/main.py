"""HMI Industrial - Punto de entrada.

Inicializa QApplication con tema oscuro industrial, carga la configuracion y
el modelo de maquina, y arranca el worker Modbus + la MainWindow.
Ejecutar con: python -m hmi.main
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from hmi.app_config import CONFIG_DIR, load_app_config
from hmi.ui.theme import apply_theme


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _error_dialog(title: str, message: str) -> None:
    QMessageBox.critical(None, title, message)


def _crear_servicio(config: dict, runtime, machine):
    """Crea el servicio de mando compartido por el panel y la web."""
    from hmi.core.lease import LeaseManager
    from hmi.core.service import ControlPolicy, MachineService
    from hmi.core.state import MachineState

    control = config.get("control", {})
    service = MachineService(
        runtime,
        MachineState(machine),
        machine,
        lease=LeaseManager(
            timeout_s=float(control.get("lease_timeout_s", 10)),
            preempt_s=float(control.get("lease_request_timeout_s", 30)),
        ),
        policy=ControlPolicy(
            remote_start_enabled=bool(
                control.get("remote_start_enabled", False)),
            servo_max_delta=int(control.get("servo_max_delta", 20000)),
            servo_min_speed=int(control.get("servo_min_speed", 5000)),
            servo_max_speed=int(control.get("servo_max_speed", 30000)),
        ),
    )
    service.bind()
    return service


def _crear_telemetria(config: dict, runtime, machine, logger):
    """Arranca la recoleccion de datos si esta habilitada."""
    try:
        from hmi.db import build_telemetry
        return build_telemetry(config, runtime, machine, CONFIG_DIR.parent)
    except Exception:  # noqa: BLE001 - la maquina arranca igual
        logger.exception("No se pudo iniciar la recoleccion de datos")
        return None


def _crear_diag_log(config: dict, runtime, logger):
    """Arranca el log de texto del diagnostico si esta habilitado."""
    try:
        from hmi.diag_log import build_diagnostics_log
        return build_diagnostics_log(config, runtime, CONFIG_DIR.parent)
    except Exception:  # noqa: BLE001 - la maquina arranca igual
        logger.exception("No se pudo iniciar el log de diagnostico")
        return None


def _arrancar_web(config: dict, service, logger):
    """Expone la API web en un hilo sobre el servicio ya creado.

    Si FastAPI no esta instalado o el puerto falla, el HMI sigue
    funcionando: la web es un extra, nunca un requisito.
    """
    web_cfg = config.get("web", {})
    if not web_cfg.get("enabled", True):
        return None
    try:
        from hmi.api.app import create_app
        from hmi.api.auth import auth_from_config
        from hmi.api.server import EmbeddedServer

        auth = auth_from_config(config)
        if not auth.operator_pin_hash:
            logger.warning(
                "Web sin PIN configurado: solo lectura. "
                "Ejecuta 'python -m hmi.api --set-pin'.")

        host = str(web_cfg.get("bind", "0.0.0.0"))
        port = int(web_cfg.get("port", 8080))
        servidor = EmbeddedServer(create_app(service, auth=auth), host, port)
        servidor.start()
        logger.info("Web disponible en http://%s:%d", host, port)
        return servidor
    except Exception:  # noqa: BLE001 - el HMI no debe caerse por la web
        logger.exception("No se pudo arrancar la web embebida")
        return None


def main() -> int:
    setup_logging()
    logger = logging.getLogger(__name__)

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    apply_theme(app)

    from hmi.comms.modbus_worker import ModbusWorker
    from hmi.comms.plc_adapter import PLCProfile, ProfileError
    from hmi.logic.machine import MachineError, MachineModel
    from hmi.ui.main_window import MainWindow

    config = load_app_config()
    plc_cfg = config.get("plc", {})
    poll_cfg = config.get("polling", {})

    machine_name = str(config.get("machine", "ma1"))
    machine_path = CONFIG_DIR / "machines" / f"{machine_name}.json"
    try:
        machine = MachineModel.from_json(machine_path)
    except (OSError, MachineError) as exc:
        message = f"No se pudo cargar la maquina '{machine_name}':\n{exc}"
        logger.error(message)
        _error_dialog("Configuracion de maquina invalida", message)
        return 2

    profile_name = str(plc_cfg.get("profile") or machine.plc_profile
                       or "generic_kinco")
    if profile_name.endswith(".json"):
        profile_name = profile_name[:-5]

    candidate = CONFIG_DIR / "plc_profiles" / f"{profile_name}.json"
    try:
        profile = PLCProfile.from_json(candidate)
    except (OSError, ProfileError) as exc:
        message = (f"No se pudo cargar el perfil PLC '{profile_name}' "
                   f"desde {candidate}:\n{exc}")
        logger.error(message)
        _error_dialog("Perfil PLC invalido", message)
        return 2

    problems = machine.validate(profile)
    if problems:
        message = ("La maquina y el perfil PLC no coinciden:\n\n- "
                   + "\n- ".join(problems))
        logger.error(message)
        _error_dialog("Configuracion inconsistente", message)
        return 2

    logger.info("Maquina: %s (%s)", machine.name, machine.id)
    logger.info("Perfil activo: %s (%s)", profile.name, candidate.name)

    from hmi.comms.plc_adapter import ModbusTCPAdapter
    from hmi.core.instance_lock import InstanceLock
    from hmi.core.runtime import MachineRuntime
    from hmi.logic.tags import CRITICAL_TAGS

    lock = InstanceLock()
    if not lock.acquire():
        message = ("Ya hay otro proceso controlando el PLC de esta maquina "
                   "(el HMI o el servicio web).\n\nCierra el otro antes de "
                   "arrancar este.")
        logger.error(message)
        _error_dialog("Ma1 ya en marcha", message)
        return 3

    web_server = None
    adapter = None
    worker = None
    try:
        ip = plc_cfg.get("ip", "192.168.0.252")
        port = plc_cfg.get("port", 502)
        unit_id = plc_cfg.get("unit_id", 1)

        adapter = ModbusTCPAdapter(
            profile=profile,
            host=ip,
            port=port,
            unit_id=unit_id,
            timeout=plc_cfg.get("timeout_ms", 3000) / 1000.0,
        )

        # Las E/S de la maquina van en el grupo critico (250 ms): los botones,
        # LEDs y sensores del HMI deben responder sin esperar al grupo lento.
        fast_tags = list(CRITICAL_TAGS)
        for output in machine.outputs:
            fast_tags.append(output.command)
            if output.feedback:
                fast_tags.append(output.feedback)
        for sensor in machine.sensors:
            fast_tags.append(sensor.tag)
        fast_tags = list(dict.fromkeys(fast_tags))
        fast_set = set(fast_tags)

        runtime = MachineRuntime(
            adapter,
            poll_interval_ms=poll_cfg.get("interval_ms", 250),
            reconnect_ms=plc_cfg.get("reconnect_ms", 5000),
            display_interval_ms=poll_cfg.get("display_ms", 1000),
            critical_tags=fast_tags,
            display_tags=[nombre for nombre in profile.tags
                          if nombre not in fast_set],
        )
        service = _crear_servicio(config, runtime, machine)
        worker = ModbusWorker(runtime=runtime,
                              before_write=service.claim_local)
        telemetria = _crear_telemetria(config, runtime, machine, logger)
        diag_log = _crear_diag_log(config, runtime, logger)
        web_server = _arrancar_web(config, service, logger)

        window = MainWindow(
            worker,
            ip=ip,
            port=port,
            profile_name=profile_name,
            machine=machine,
        )
        hmi_cfg = config.get("hmi", {})
        if hmi_cfg.get("fullscreen", True):
            window.showFullScreen()
        else:
            window.resize(hmi_cfg.get("screen_width", 1920),
                          hmi_cfg.get("screen_height", 1080))
            window.show()

        # Latido del mando local: evita que el lease caduque a los 10 s y el
        # servicio limpie los forzados mientras el HMI sigue abierto.
        heartbeat = QTimer(window)
        heartbeat.setInterval(3000)
        heartbeat.timeout.connect(service.renew_local)
        heartbeat.start()

        worker.start()

        exit_code = app.exec()

        if web_server is not None:
            web_server.stop()
        worker.stop()
        if telemetria is not None:
            telemetria.stop()
        if diag_log is not None:
            diag_log.close()
        adapter.disconnect()
        return exit_code
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
