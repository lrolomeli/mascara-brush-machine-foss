#!/usr/bin/env bash
# Arranca el HMI industrial con el venv local.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    echo "No existe .venv. Ejecuta primero: ./install.sh" >&2
    echo "  (o crea el entorno manualmente: python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt)"
    exit 1
fi
exec .venv/bin/python -m hmi.main "$@"
