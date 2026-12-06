#!/usr/bin/env bash
# Instalador nativo del HMI Ma1 para Linux.
#
# Detecta la distribucion (Debian/Ubuntu, Fedora, Arch), instala las
# dependencias del sistema, crea el entorno virtual e instala la app.
# Admite extras opcionales (desktop, autostart, kiosk, offline).
#
# Uso: ./install.sh [opciones]
#   --dry-run            Muestra los comandos sin ejecutarlos.
#   --no-system          No instala paquetes del sistema.
#   --offline <dir>      Instala dependencias desde un wheelhouse local.
#   --with-desktop       Crea un lanzador .desktop.
#   --autostart          Arranca el HMI al iniciar sesion.
#   --kiosk              Autostart + pantalla completa sin blanking.
#   (sin flag)           Ofrece fijar la IP de la HMI y la del PLC.
#   --yes                No pide confirmacion (usa valores por defecto).
#   -h, --help           Muestra esta ayuda.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

SETUP_VENV="$SCRIPT_DIR/.venv"
DESKTOP_DIR="$HOME/.local/share/applications"
DESKTOP_FILE="$DESKTOP_DIR/ma1-hmi.desktop"
AUTOSTART_DIR="$HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/ma1-hmi.desktop"

DRY_RUN=0
NO_SYSTEM=0
OFFLINE_DIR=""
WITH_DESKTOP=0
AUTOSTART=0
KIOSK=0
ASSUME_YES=0

# --- Salida con color (solo si hay terminal) ---
if [ -t 1 ]; then
    C_RED="\033[31m"; C_GREEN="\033[32m"; C_YELLOW="\033[33m"
    C_BLUE="\033[34m"; C_RESET="\033[0m"
else
    C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""; C_RESET=""
fi

info() { printf "${C_BLUE}[INFO]${C_RESET} %s\n" "$*"; }
ok()   { printf "${C_GREEN}[ OK ]${C_RESET} %s\n" "$*"; }
warn() { printf "${C_YELLOW}[WARN]${C_RESET} %s\n" "$*"; }
die()  { printf "${C_RED}[ERROR]${C_RESET} %s\n" "$*" >&2; exit 1; }

usage() {
    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
}

run() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf "  would run: %s\n" "$*"
        return 0
    fi
    "$@"
}

confirm() {
    [ "$ASSUME_YES" -eq 1 ] && return 0
    local reply
    read -r -p "$1 [s/N] " reply
    case "$reply" in
        s|S|si|Si|y|Y) return 0 ;;
        *) return 1 ;;
    esac
}

# ------------------------------------------------------------------
# Argumentos
# ------------------------------------------------------------------
while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --no-system) NO_SYSTEM=1 ;;
        --offline) shift; OFFLINE_DIR="${1:-}"; [ -n "$OFFLINE_DIR" ] || die "--offline requiere un directorio" ;;
        --with-desktop) WITH_DESKTOP=1 ;;
        --autostart) AUTOSTART=1 ;;
        --kiosk) KIOSK=1; AUTOSTART=1 ;;
        --yes|-y) ASSUME_YES=1 ;;
        -h|--help) usage; exit 0 ;;
        *) die "Opcion desconocida: $1 (usa --help)" ;;
    esac
    shift
done

# ------------------------------------------------------------------
# Deteccion de distribucion
# ------------------------------------------------------------------
pm=""
distro=""
pkg_system=()

detect_distro() {
    local id=""
    if [ -r /etc/os-release ]; then
        # shellcheck disable=SC1091
        id="$(. /etc/os-release && printf '%s %s' "${ID:-}" "${ID_LIKE:-}")"
    fi
    id="$(printf '%s' "$id" | tr '[:upper:]' '[:lower:]')"

    if command -v apt-get >/dev/null 2>&1; then
        pm="apt"; distro="Debian/Ubuntu"
        pkg_system=(python3 python3-venv python3-pip
            libgl1 libegl1 libglib2.0-0 libdbus-1-3
            libxkbcommon0 libxkbcommon-x11-0 libfontconfig1 libfreetype6
            fonts-noto-core fonts-dejavu-core
            libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1
            libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0
            libxcb-xkb1 libxcb-xfixes0 libxcb-util1
            libx11-6 libxext6 libxrender1 libxi6 libxtst6 libsm6 libice6
            xauth x11-utils)
    elif command -v dnf >/dev/null 2>&1; then
        pm="dnf"; distro="Fedora/RHEL"
        pkg_system=(python3 python3-pip
            mesa-libGL mesa-libEGL glib2 dbus-libs
            libxkbcommon libxkbcommon-x11 fontconfig freetype
            google-noto-sans-fonts dejavu-sans-fonts
            xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil
            xcb-util-wm libxcb libX11 libXext libXrender libXi libXtst
            libSM libICE xauth xorg-x11-utils)
    elif command -v pacman >/dev/null 2>&1; then
        pm="pacman"; distro="Arch"
        pkg_system=(python python-pip
            mesa libglvnd libxkbcommon libxkbcommon-x11 fontconfig freetype2
            noto-fonts ttf-dejavu
            xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil
            xcb-util-wm libxcb libx11 libxext libxrender libxi libxtst
            libsm libice xorg-xauth xorg-xwininfo)
    else
        die "Distribucion no soportada. Instala con Docker (ver docs/docker.md)."
    fi

    # Wayland: libs adicionales (opcional)
    if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
        case "$pm" in
            apt) pkg_system+=(libwayland-client0) ;;
            dnf) pkg_system+=(libwayland-client) ;;
            pacman) pkg_system+=(wayland) ;;
        esac
    fi
}

sudo_cmd() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        die "Se requiere sudo (o ejecutar como root) para instalar paquetes."
    fi
}

install_system_packages() {
    info "Distribucion detectada: $distro (gestor: $pm)"
    if ! confirm "Instalar dependencias del sistema con $pm?"; then
        warn "Omitiendo paquetes del sistema."
        return 0
    fi
    case "$pm" in
        apt)
            run sudo_cmd apt-get update
            run sudo_cmd apt-get install -y "${pkg_system[@]}"
            ;;
        dnf)
            run sudo_cmd dnf install -y "${pkg_system[@]}"
            ;;
        pacman)
            run sudo_cmd pacman -S --needed --noconfirm "${pkg_system[@]}"
            ;;
    esac
}

# ------------------------------------------------------------------
# Python y entorno virtual
# ------------------------------------------------------------------
check_python() {
    command -v python3 >/dev/null 2>&1 || die "python3 no encontrado."
    python3 - <<'PY' || die "Se requiere Python >= 3.10"
import sys
raise SystemExit(0 if sys.version_info >= (3, 10) else 1)
PY
    ok "Python $(python3 -c 'import platform; print(platform.python_version())')"
}

setup_venv() {
    if [ ! -d "$SETUP_VENV" ]; then
        info "Creando entorno virtual en .venv"
        run python3 -m venv "$SETUP_VENV"
    else
        info "Reutilizando .venv existente"
    fi

    run "$SETUP_VENV/bin/python" -m pip install --upgrade pip
    if [ -n "$OFFLINE_DIR" ]; then
        [ -d "$OFFLINE_DIR" ] || die "Wheelhouse no existe: $OFFLINE_DIR"
        run "$SETUP_VENV/bin/python" -m pip install \
            --no-index --find-links "$OFFLINE_DIR" -r requirements.txt
    else
        run "$SETUP_VENV/bin/python" -m pip install -r requirements.txt
    fi
    ok "Dependencias Python instaladas"
}

smoke_test() {
    info "Verificando instalacion (modo offscreen)"
    run env QT_QPA_PLATFORM=offscreen "$SETUP_VENV/bin/python" -m compileall -q hmi tests
    run env QT_QPA_PLATFORM=offscreen "$SETUP_VENV/bin/python" tests/test_presenters.py
    ok "Smoke test correcto"
}

# ------------------------------------------------------------------
# Extras
# ------------------------------------------------------------------
install_desktop() {
    local exec_cmd="$SCRIPT_DIR/run_hmi.sh"
    if [ "$KIOSK" -eq 1 ]; then
        exec_cmd="bash -lc \"xset s off -dpms; '$SCRIPT_DIR/run_hmi.sh'\""
    fi
    info "Creando lanzador de escritorio"
    run mkdir -p "$DESKTOP_DIR"
    if [ "$DRY_RUN" -eq 0 ]; then
        cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=HMI Ma1
Comment=HMI industrial Maquina Ma1
Exec=$exec_cmd
Terminal=false
Categories=Utility;Industrial;
EOF
        chmod +x "$DESKTOP_FILE" 2>/dev/null || true
    fi
    ok "Lanzador en $DESKTOP_FILE"
}

install_autostart() {
    info "Creando autostart"
    run mkdir -p "$AUTOSTART_DIR"
    if [ "$DRY_RUN" -eq 0 ]; then
        exec_cmd="bash -lc \"xset s off -dpms; '$SCRIPT_DIR/run_hmi.sh'\""
        cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=HMI Ma1
Comment=HMI industrial Maquina Ma1
Exec=$exec_cmd
Terminal=false
X-GNOME-Autostart-enabled=true
Categories=Utility;Industrial;
EOF
        chmod +x "$AUTOSTART_FILE" 2>/dev/null || true
    fi
    ok "Autostart en $AUTOSTART_FILE"
}

# ------------------------------------------------------------------
# Red del PLC (setup interactivo de una maquina nueva)
# ------------------------------------------------------------------
net_backend() {
    if command -v nmcli >/dev/null 2>&1; then
        echo "nmcli"
    elif [ -f /etc/dhcpcd.conf ]; then
        echo "dhcpcd"
    else
        echo "none"
    fi
}

wired_connection() {
    local name=""
    name="$(nmcli -t -f NAME,TYPE,DEVICE connection show 2>/dev/null \
        | awk -F: '$2 == "802-3-ethernet" && $3 != "" { print $1; exit }')" || true
    if [ -z "$name" ]; then
        name="$(nmcli -t -f NAME,TYPE connection show 2>/dev/null \
            | awk -F: '$2 == "802-3-ethernet" { print $1; exit }')" || true
    fi
    printf '%s\n' "$name"
}

wired_device() {
    nmcli -t -f DEVICE,TYPE device status 2>/dev/null \
        | awk -F: '$2 == "ethernet" { print $1; exit }' || true
}

wired_device_fallback() {
    local dev
    for dev in eth0 end0; do
        [ -e "/sys/class/net/$dev" ] && { printf '%s\n' "$dev"; return 0; }
    done
    return 1
}

default_plc_ip() {
    local ip=""
    ip="$(python3 -c 'import json; print(json.load(open("config/app_config.json"))["plc"]["ip"])' 2>/dev/null || true)"
    printf '%s\n' "${ip:-192.168.0.252}"
}

write_local_plc_ip() {
    local plc_ip="$1"
    if [ "$DRY_RUN" -eq 1 ]; then
        printf "  would write: config/app_config.local.json (plc.ip=%s)\n" "$plc_ip"
        return 0
    fi
    python3 - "$plc_ip" <<'PY'
import json
import sys
from pathlib import Path

path = Path("config/app_config.local.json")
data = {}
if path.exists():
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
data.setdefault("plc", {})["ip"] = sys.argv[1]
path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")
PY
    ok "IP del PLC guardada en config/app_config.local.json"
}

apply_nmcli() {
    local conn="$1" addr="$2"
    run sudo_cmd nmcli connection modify "$conn" \
        ipv4.method manual \
        ipv4.addresses "$addr" \
        ipv4.gateway "" \
        ipv4.dns "" \
        ipv4.never-default yes
    run sudo_cmd nmcli connection up "$conn"
}

apply_dhcpcd() {
    local dev="$1" addr="$2"
    if sudo_cmd grep -q "static ip_address=$addr" /etc/dhcpcd.conf 2>/dev/null; then
        info "dhcpcd ya tiene $addr; sin cambios"
        return 0
    fi
    run sudo_cmd tee -a /etc/dhcpcd.conf >/dev/null <<EOF

# >>> ma1-hmi
interface $dev
static ip_address=$addr
static routers=
static domain_name_servers=
# <<< ma1-hmi
EOF
    run sudo_cmd systemctl restart dhcpcd
}

verify_plc() {
    local dev="$1" plc_ip="$2"
    if [ -n "$dev" ] && ip -4 addr show dev "$dev" 2>/dev/null | grep -q "inet "; then
        ok "Interfaz $dev:"
        ip -4 addr show dev "$dev" | grep "inet " | sed 's/^ */  /'
    fi
    if ping -c 2 -W 1 "$plc_ip" >/dev/null 2>&1; then
        ok "El PLC responde en $plc_ip"
    else
        warn "El PLC no responde en $plc_ip (revisa cable, IP del PLC o firewall)"
    fi
}

print_network_revert() {
    local conn="$1"
    info "Para volver a DHCP:"
    echo "  sudo nmcli connection modify \"$conn\" ipv4.method auto && sudo nmcli connection up \"$conn\""
}

setup_plc_network() {
    local backend conn dev hmi_ip plc_ip hmi_addr
    backend="$(net_backend)"

    if [ "$backend" = "none" ]; then
        warn "No se detecto NetworkManager ni dhcpcd; se omite la red."
        return 0
    fi

    if [ "$DRY_RUN" -eq 1 ]; then
        info "Dry-run: se preguntaria por la IP fija de la HMI y la IP del PLC."
        if [ "$backend" = "nmcli" ]; then
            conn="$(wired_connection)"
            printf '  would run: sudo nmcli connection modify "%s" ipv4.method manual ipv4.addresses 192.168.0.20/24 ipv4.gateway "" ipv4.dns "" ipv4.never-default yes\n' "${conn:-<cableada>}"
            printf '  would run: sudo nmcli connection up "%s"\n' "${conn:-<cableada>}"
        fi
        printf '  would write: config/app_config.local.json (plc.ip=%s)\n' "$(default_plc_ip)"
        return 0
    fi

    if [ "$ASSUME_YES" -eq 0 ]; then
        if [ ! -t 0 ]; then
            info "Sin terminal interactiva: se omite la red (usa --yes para valores por defecto)."
            return 0
        fi
        confirm "Configurar IP fija para la red del PLC?" || {
            info "Red sin cambios."
            return 0
        }
        read -r -p "IP de la HMI [192.168.0.20/24]: " hmi_ip
        hmi_ip="${hmi_ip:-192.168.0.20/24}"
        read -r -p "IP del PLC [$(default_plc_ip)]: " plc_ip
        plc_ip="${plc_ip:-$(default_plc_ip)}"
    else
        hmi_ip="192.168.0.20/24"
        plc_ip="$(default_plc_ip)"
    fi

    case "$hmi_ip" in
        */*) ;;
        *) hmi_ip="$hmi_ip/24" ;;
    esac

    if ! [[ "$hmi_ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}(/[0-9]{1,2})?$ ]]; then
        warn "IP de la HMI no valida: $hmi_ip. Se omite la red."
        return 0
    fi
    hmi_addr="${hmi_ip%%/*}"
    if [ "$hmi_addr" = "$plc_ip" ]; then
        warn "La IP de la HMI coincide con la del PLC ($plc_ip). Se omite la red."
        return 0
    fi

    if [ -n "${SSH_CONNECTION:-}" ] && [ "$ASSUME_YES" -eq 0 ]; then
        warn "Sesion SSH detectada: si esta interfaz es la del SSH, la conexion se cortara."
        confirm "Continuar igualmente?" || {
            info "Red sin cambios."
            return 0
        }
    fi

    case "$backend" in
        nmcli)
            conn="$(wired_connection)"
            dev="$(wired_device)"
            if [ -z "$conn" ]; then
                warn "No hay conexion cableada en NetworkManager; se omite la red."
                return 0
            fi
            info "Configurando '$conn' (dispositivo ${dev:-?}) como $hmi_ip"
            apply_nmcli "$conn" "$hmi_ip"
            ;;
        dhcpcd)
            if ! dev="$(wired_device_fallback)"; then
                warn "No se encontro interfaz cableada; se omite la red."
                return 0
            fi
            info "Configurando $dev como $hmi_ip (dhcpcd)"
            apply_dhcpcd "$dev" "$hmi_ip"
            ;;
    esac

    write_local_plc_ip "$plc_ip"
    verify_plc "${dev:-}" "$plc_ip"
    if [ "$backend" = "nmcli" ] && [ -n "${conn:-}" ]; then
        print_network_revert "$conn"
    fi
}

# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------
main() {
    info "Instalador HMI Ma1"
    detect_distro

    if [ "$NO_SYSTEM" -eq 0 ]; then
        install_system_packages
    else
        warn "Modo --no-system: no se tocan paquetes del sistema."
    fi

    check_python
    setup_venv
    smoke_test

    [ "$WITH_DESKTOP" -eq 1 ] && install_desktop
    [ "$AUTOSTART" -eq 1 ] && install_autostart

    setup_plc_network

    echo
    ok "Instalacion completada."
    info "Arranca el HMI con: ./run_hmi.sh"
    info "Configura perfil/IP en la pestana Configuracion del HMI."
    if [ "$KIOSK" -eq 1 ]; then
        info "Modo kiosk: el HMI arrancara al iniciar sesion sin blanking."
    fi
}

main "$@"
