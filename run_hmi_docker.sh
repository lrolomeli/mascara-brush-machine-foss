#!/usr/bin/env bash
# Arranca el HMI Ma1 en Docker compartiendo el display del host.
#
# Uso: ./run_hmi_docker.sh [sim]
#   sim   arranca tambien el simulador Modbus (perfil docker-compose "sim").

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v docker >/dev/null 2>&1; then
    echo "[ERROR] Docker no esta instalado." >&2
    exit 1
fi

if [ -z "${DISPLAY:-}" ]; then
    echo "[ERROR] DISPLAY no definido. Exporta DISPLAY o usa un entorno con X11/Wayland." >&2
    exit 1
fi

if ! command -v xhost >/dev/null 2>&1; then
    echo "[ERROR] Falta 'xhost' (paquete x11-xserver-utils/xorg-xhost)." >&2
    exit 1
fi

XAUTH="${XAUTHORITY:-$HOME/.Xauthority}"
if [ ! -f "$XAUTH" ]; then
    echo "[ERROR] No existe $XAUTH. Arranca una sesion grafica o exporta XAUTHORITY." >&2
    exit 1
fi

echo "[INFO] Autorizando acceso X11 al usuario local ($USER)"
xhost +si:localuser:"$USER" >/dev/null

profile_args=()
if [ "${1:-}" = "sim" ]; then
    profile_args=(--profile sim)
    echo "[INFO] Arrancando HMI + simulador Modbus"
else
    echo "[INFO] Arrancando HMI"
fi

cleanup() {
    echo "[INFO] Revocando acceso X11"
    xhost -si:localuser:"$USER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker compose "${profile_args[@]}" up --build
