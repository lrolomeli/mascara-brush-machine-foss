# Test de servo (banco)

Programa minimo para probar el servo AXIS 0 del K615S:

- `Q0.0` pulso, `Q0.2` direccion, `Q0.3` enable.
- `I0.0` in-position, `I0.1` home.
- Comandos y parametros en `%V` (holding).
- `PHOME`, `PABS`, `PJOG`, `PSTOP`.

- **Perfil HMI:** `test_kinco` (`config/plc_profiles/test_kinco.json`).
- **HMI:** pestana **Test Servo**.
- **Scripts:** `tests/test_servo_hardware.py`, `tests/test_servo_sweep.py`.
- **Estado:** validado en banco.
- **KincoBuilder:** IL, CRLF.

Limitaciones:

- No lee el E-stop fisico; el E-stop debe cortar el servo por hardware.
- Los comandos de flanco (`HOME`, `MOVE`, `STOP`) no los limpia el PLC. El HMI
  actual escribe solo `1`, asi que pueden funcionar solo la primera vez. Para
  repetirlos usa los scripts, que hacen pulso de 0,2 s y lo limpian.
