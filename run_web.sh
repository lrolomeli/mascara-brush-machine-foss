#!/usr/bin/env bash
# Arranca el servicio web headless del nucleo (sin Qt).
#
# Usa la misma configuracion que el HMI: config/app_config.json + local.
# No puede convivir con el HMI: solo un proceso puede ser dueno del PLC.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    echo "No existe .venv. Ejecuta primero: ./install.sh" >&2
    echo "  (o crea el entorno manualmente: python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt)"
    exit 1
fi
exec .venv/bin/python -m hmi.api "$@"
