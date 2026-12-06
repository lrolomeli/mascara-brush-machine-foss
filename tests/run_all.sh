#!/usr/bin/env bash
# Ejecuta la bateria de pruebas offline (sin PLC fisico).
#
# Las pruebas de hardware viven en tests/test_io_hardware.py,
# tests/test_servo_hardware.py y tests/test_servo_sweep.py y se excluyen.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ -x .venv/bin/python ]; then
    PY=.venv/bin/python
else
    PY=python3
fi

echo "== pytest (smoke tests) =="
"$PY" -m pytest -q

echo "== pruebas de script (offline) =="
for test in \
    test_adapter \
    test_alarms \
    test_app_config \
    test_app_config_local \
    test_commands \
    test_diagnostics \
    test_io_map_consistency \
    test_machine_mode \
    test_presenters \
    test_servo_sweep_controller \
    test_sim_server \
    test_tags_profile \
    test_worker_raw
do
    echo "-- $test"
    "$PY" "tests/$test.py"
done

echo
echo "TODAS LAS PRUEBAS OFFLINE PASARON"
