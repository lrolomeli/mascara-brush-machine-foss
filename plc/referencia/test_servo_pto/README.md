# Test de tren de pulsos PWM (standalone)

Programa minimo para probar el tren de pulsos del servo sin HMI:

- `%Q0.0` = PWM0 continuo, base 1 us.
- `%Q0.3` = servo ON.
- Barrido triangular de frecuencia (~1 kHz a ~10 kHz).
- `%VW100` = ciclo en us; `%VW102` = ancho de pulso.
- `%M0.0` = sentido del barrido; `%M0.4` = base de 100 ms.

- **HMI:** no usa HMI.
- **Perfil:** no aplica.
- **Estado:** banco.
- **KincoBuilder:** IL, CRLF.

Se conserva como referencia para comprobar el hardware de pulsos sin depender
de comandos Modbus. El barrido por Modbus ya se hace con
`tests/test_servo_sweep.py` sobre `test_servo.il`.
