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

as_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    else
        sudo "$@"
    fi
}

revert_network() {
    local conn=""
    if command -v nmcli >/dev/null 2>&1; then
        conn="$(nmcli -t -f NAME,TYPE,DEVICE connection show 2>/dev/null \
            | awk -F: '$2 == "802-3-ethernet" && $3 != "" { print $1; exit }')"
        if [ -z "$conn" ]; then
            conn="$(nmcli -t -f NAME,TYPE connection show 2>/dev/null \
                | awk -F: '$2 == "802-3-ethernet" { print $1; exit }')"
        fi
        if [ -n "$conn" ] && confirm "Devolver '$conn' a DHCP?"; then
            as_root nmcli connection modify "$conn" ipv4.method auto
            as_root nmcli connection up "$conn"
            echo "[OK] $conn vuelve a DHCP"
        fi
    elif [ -f /etc/dhcpcd.conf ] && as_root grep -q "# >>> ma1-hmi" /etc/dhcpcd.conf; then
        if confirm "Quitar la IP fija de /etc/dhcpcd.conf?"; then
            as_root sed -i '/^# >>> ma1-hmi$/,/^# <<< ma1-hmi$/d' /etc/dhcpcd.conf
            as_root systemctl restart dhcpcd
            echo "[OK] dhcpcd vuelve a DHCP"
        fi
    fi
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
revert_network

echo
echo "Los paquetes del sistema no se tocan. Para quitarlos revisa:"
echo "  Debian/Ubuntu: sudo apt-get remove <paquetes instalados>"
echo "  Fedora:        sudo dnf remove <paquetes instalados>"
echo "  Arch:          sudo pacman -Rns <paquetes instalados>"
echo "La configuracion en config/ se conserva."
