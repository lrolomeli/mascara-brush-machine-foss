"""CLI del simulador Modbus TCP."""
from __future__ import annotations

import os
import sys
import threading

from tests.simulator.plant import SimulatedPLC, load_tags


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

    from pymodbus.server import StartTcpServer
    from pymodbus.simulator import DataType, SimData, SimDevice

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

