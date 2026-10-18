#!/usr/bin/env bash
# Desinstala lo creado por install.sh (no toca paquetes del sistema ni config/).
#
# Uso: ./uninstall.sh [--yes]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

VENV_DIR="$SCRIPT_DIR/.venv"
DESKTOP_FILE="$HOME/.local/share/applications/ma1-hmi.desktop"
AUTOSTART_FILE="$HOME/.config/autostart/ma1-hmi.desktop"

ASSUME_YES=0
for arg in "$@"; do
    case "$arg" in
        --yes|-y) ASSUME_YES=1 ;;
        -h|--help) sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Opcion desconocida: $arg" >&2; exit 1 ;;
    esac
done

confirm() {
    [ "$ASSUME_YES" -eq 1 ] && return 0
    local reply
    read -r -p "$1 [s/N] " reply
    case "$reply" in s|S|si|Si|y|Y) return 0 ;; *) return 1 ;; esac
}

removed=0
if [ -d "$VENV_DIR" ] && confirm "Eliminar $VENV_DIR?"; then
    rm -rf "$VENV_DIR"
    echo "[OK] Eliminado $VENV_DIR"
    removed=1
fi

for f in "$DESKTOP_FILE" "$AUTOSTART_FILE"; do
    if [ -f "$f" ] && confirm "Eliminar $f?"; then
        rm -f "$f"
        echo "[OK] Eliminado $f"
        removed=1
    fi
done

[ "$removed" -eq 0 ] && echo "Nada que eliminar."

echo
echo "Los paquetes del sistema no se tocan. Para quitarlos revisa:"
echo "  Debian/Ubuntu: sudo apt-get remove <paquetes instalados>"
echo "  Fedora:        sudo dnf remove <paquetes instalados>"
echo "  Arch:          sudo pacman -Rns <paquetes instalados>"
echo "La configuracion en config/ se conserva."
