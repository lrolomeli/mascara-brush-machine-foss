# Test minimo de I/O (banco)

Programa minimo para comprobar comunicacion HMI <-> PLC <-> I/O fisica:

- Coil 0 -> `%Q0.0` (boton virtual HMI).
- Coil 1 <- `%Q0.1` (espejo del boton virtual).
- Coil 2 <- `%Q0.2` (espejo de una entrada fisica).
- Discrete 0 <- `%I0.0` (boton fisico).

- **HMI:** no usa el HMI de maquina; usar el script.
- **Script:** `tests/test_io_hardware.py` (`--scan`, `--hmi-to-plc`,
  `--plc-to-hmi`).
- **Estado:** validado en banco.
- **KincoBuilder:** IL, CRLF.

No hay perfil de HMI especifico para este programa; el script usa su propio
mapeo minimo.
