(* ============================================================================ *)
(* KINCO K615S-16DT + K621/K622 - PROGRAMA COMPLETO MAQUINA Ma1                  *)
(* Cepilladora / Brush Mask - 2 ramas paralelas + servo aislado                  *)
(* ---------------------------------------------------------------------------- *)
(* FUENTE CANONICA DEL PLC. Version legible: docs/ma1_flujo.md                   *)
(* Comentarios de una sola linea. Archivo en CRLF para KincoBuilder.             *)
(* ---------------------------------------------------------------------------- *)
(* ARQUITECTURA                                                                  *)
(*   %I  entradas fisicas (sensores, servo, E-stop)                              *)
(*   %Q  salidas fisicas (servo en CPU; valvulas/motores en modulos de rele)     *)
(*   %V  interfaz HMI (comandos, parametros, estado)                             *)
(*   %M  logica interna (NO expuesta por Modbus TCP en el K615S)                 *)
(*   %SM bits de sistema (init, posicion)                                        *)
(* ---------------------------------------------------------------------------- *)
(* MAPA DE ENTRADAS (%I -> %M espejo)                                            *)
(*   S8..S15  = %I1.0..%I1.7 -> %M30.0..%M30.7                                  *)
(*   S16..S22 = %I2.0..%I2.6 -> %M31.0..%M31.6                                  *)
(*   S23      = %I0.3        -> %M31.7                                          *)
(*   SERVO_IN_POSITION = %I0.0 -> %M32.0                                        *)
(*   SERVO_HOME        = %I0.1 -> %M32.1                                        *)
(*   E_STOP (NC)       = %I0.2 -> %M32.2                                        *)
(* ---------------------------------------------------------------------------- *)
(* MAPA DE SALIDAS (%Q)                                                          *)
(*   Servo: Q0.0 pulso, Q0.2 direccion, Q0.3 enable                             *)
(*   Y1=Q1.0 Y3=Q1.1 Y6=Q1.2 Y7=Q1.3 Y8=Q1.4 Y9=Q1.5 Y10=Q1.6 Y11=Q1.7          *)
(*   Y12=Q2.0 Y14=Q2.1 Y15=Q2.2 Y16=Q2.3 Y17=Q2.4 Y18=Q2.5 Y24=Q2.6 Y25=Q2.7   *)
(*   M1=Q3.0 M2=Q3.1 M3=Q3.2 Y5=Q3.5 H8=Q3.3 H3=Q3.4                            *)
(* ---------------------------------------------------------------------------- *)
(* MAPA %V (holding = 100 + VW/2)                                               *)
(*   VW0..VW22   comandos de maquina (holding 100..111)                         *)
(*   VW24..VW62  forzado manual CMD_Y*/CMD_M* (holding 112..131)                *)
(*   VW70..VW82  comandos del servo (holding 135..141)                          *)
(*   VW100..VW122 parametros y estado del servo (holding 150..161)              *)
(*   VW400/402   pasos Alambre/Pinza (holding 300/301)                          *)
(*   VW404       estado maquina (holding 302)                                   *)
(*   VW420..428  alarmas (holding 310..314)                                     *)
(* ---------------------------------------------------------------------------- *)
(* FLAGS INTERNOS PRINCIPALES                                                    *)
(*   %M0.0 START  %M0.1 STOP  %M0.2 RESET  %M0.3 ESTOP_OK                      *)
(*   %M0.5 MANUAL %M0.6 STEP  %M0.7 DEBUG                                      *)
(*   %M2.4 BTN_STEP %M2.5 CYCLE_ACTIVE %M2.6 CYCLE_STOP_REQ %M2.7 ALARM_ACTIVE  *)
(*   %M3.0 ALARM_LATCH %M3.1 H8 %M3.2 H3 %M3.3 SERVO_FAULT %M3.4 STEP_TIMEOUT   *)
(*   %M3.5 SERVO_NOT_HOMED %M3.6 MANUAL_EFF %M3.7 STEP_EFF                     *)
(*   %M12..%M15 CMD_*  %M25.x CMD_M*  %M40..%M42 Auto_*  %M50..%M52 deseadas   *)
(*   %M4.7 OUTPUT_ENABLE (E-stop AND (sin alarma OR manual))                     *)
(*   %M70.0..%M70.6 Q de timers  %M22/%M23 estado interno del servo             *)
(* ============================================================================ *)


(* NETWORK 1: Inicializacion (primer ciclo) *)
LD %SM0.1
MOVE 0, %VW400
LD %SM0.1
MOVE 0, %VW402
LD %SM0.1
MOVE 0, %VW404
LD %SM0.1
MOVE 0, %VW120
LD %SM0.1
MOVE 0, %VW122
LD %SM0.1
MOVE 0, %VW140
LD %SM0.1
MOVE 0, %VW142
LD %SM0.1
MOVE 0, %VW144
LD %SM0.1
MOVE 0, %VW146
LD %SM0.1
MOVE W#500, %VW100
LD %SM0.1
MOVE W#200, %VW102
LD %SM0.1
MOVE DW#5000, %VD104
LD %SM0.1
MOVE DW#0, %VD108
LD %SM0.1
MOVE W#0, %VW112
LD %SM0.1
MOVE W#1, %VW114
LD %SM0.1
MOVE 0, %VW130
LD %SM0.1
MOVE 0, %VW132
LD %SM0.1
R %M22.1
LD %SM0.1
R %M22.6
LD %SM0.1
R %M22.7
LD %SM0.1
R %M9.0
LD %SM0.1
S %M3.6


(* NETWORK 2: Espejo de entradas fisicas %I -> %M *)
LD %I1.0
ST %M30.0
LD %I1.1
ST %M30.1
LD %I1.2
ST %M30.2
LD %I1.3
ST %M30.3
LD %I1.4
ST %M30.4
LD %I1.5
ST %M30.5
LD %I1.6
ST %M30.6
LD %I1.7
ST %M30.7
LD %I2.0
ST %M31.0
LD %I2.1
ST %M31.1
LD %I2.2
ST %M31.2
LD %I2.3
ST %M31.3
LD %I2.4
ST %M31.4
LD %I2.5
ST %M31.5
LD %I2.6
ST %M31.6
LD %I0.3
ST %M31.7
LD %I0.0
ST %M32.0
LD %I0.1
ST %M32.1
LD %I0.2
ST %M32.2
LD %I2.7
ST %M32.3


(* NETWORK 3: Lectura de comandos del HMI (%V) *)
LD %V0.0
ST %M0.0
LD %V2.0
ST %M0.1
LD %V4.0
ST %M0.2
LD %V6.0
ST %M0.4
LD %V8.0
ST %M0.5
LD %V10.0
ST %M0.6
LD %V12.0
ST %M0.7
LD %V14.0
ST %M1.0
LD %V16.0
ST %M1.1
LD %V18.0
ST %M2.4
LD %V20.0
ST %M20.0
LD %V22.0
ST %M20.1

(* Forzado manual: CMD_Y* y CMD_M* *)
LD %V24.0
ST %M12.4
LD %V26.0
ST %M12.6
LD %V28.0
ST %M15.5
LD %V30.0
ST %M13.1
LD %V32.0
ST %M13.2
LD %V34.0
ST %M13.3
LD %V36.0
ST %M13.4
LD %V38.0
ST %M13.5
LD %V40.0
ST %M13.6
LD %V42.0
ST %M13.7
LD %V44.0
ST %M14.1
LD %V46.0
ST %M14.2
LD %V48.0
ST %M14.3
LD %V50.0
ST %M14.4
LD %V52.0
ST %M14.5
LD %V54.0
ST %M15.3
LD %V56.0
ST %M15.4
LD %V58.0
ST %M25.0
LD %V60.0
ST %M25.1
LD %V62.0
ST %M25.2

(* Comandos del servo *)
LD %V70.0
ST %M4.0
LD %V72.0
ST %M4.1
LD %V74.0
ST %M4.2
LD %V76.0
ST %M4.3
LD %V78.0
ST %M4.4
LD %V80.0
ST %M4.5
LD %V82.0
ST %M4.6


(* NETWORK 4: Deteccion de flancos *)
LD %M0.0
ANDN %M20.5
ST %M20.4
LD %M0.0
ST %M20.5

LD %M0.1
ANDN %M20.7
ST %M20.6
LD %M0.1
ST %M20.7

LD %M0.2
ANDN %M21.1
ST %M21.0
LD %M0.2
ST %M21.1

LD %M2.4
ANDN %M21.3
ST %M21.2
LD %M2.4
ST %M21.3

LD %M20.1
ANDN %M20.3
ST %M20.2
LD %M20.1
ST %M20.3


(* NETWORK 5: Seguridad - E-stop fisico (NC) y E-stop del HMI *)
LD %M32.2
ANDN %M20.0
ST %M0.3


(* NETWORK 6: Alarmas *)
LDN %M31.7
ST %M3.1
LD %M30.0
ST %M3.2
LD %M22.7
ST %M3.3
LDN %M22.6
ST %M3.5

LD %M3.1
OR %M3.2
OR %M3.3
OR %M3.4
ST %M2.7
LD %M2.7
S %M3.0


(* NETWORK 7: Reset / ACK de alarmas *)
LD %M21.0
R %M2.5
R %M2.6
R %M3.0
R %M3.4
S %M23.3
R %M22.5
R %M23.0
R %M23.1
R %M23.2
R %M22.2
R %M22.3
R %M22.4
R %M90.0
R %M90.2
R %M90.4
R %M90.6
MOVE 0, %VW400
MOVE 0, %VW402
R %M40.0
R %M40.1
R %M40.2
R %M40.3
R %M40.4
R %M40.5
R %M40.6
R %M40.7
R %M41.0
R %M41.1
R %M41.2
R %M41.3
R %M41.4
R %M41.5
R %M41.6
R %M41.7
R %M42.0
R %M42.1
R %M42.2
R %M42.3
MOVE 0, %VW4

LD %M20.2
R %M3.0
MOVE 0, %VW22


(* NETWORK 8: Reset de seguridad por E-stop / alarma / manual *)
LDN %M0.3
OR %M3.0
OR(
LD %M3.6
)
MOVE 0, %VW400
MOVE 0, %VW402
R %M2.5
R %M2.6
R %M40.0
R %M40.1
R %M40.2
R %M40.3
R %M40.4
R %M40.5
R %M40.6
R %M40.7
R %M41.0
R %M41.1
R %M41.2
R %M41.3
R %M41.4
R %M41.5
R %M41.6
R %M41.7
R %M42.0
R %M42.1
R %M42.2
R %M42.3


(* NETWORK 8b: Subproceso orientador (Y1 / S9) *)
LD %M30.6
S %M40.0
LD %M30.1
R %M40.0


(* NETWORK 9: Modos - se enganchan solo en RESET *)
LD %SM0.0
EQ %VW400, 0
AND(
LD %SM0.0
EQ %VW402, 0
)
ST %M24.5

LD %M24.5
AND(
LD %M0.5
OR(
LDN %M0.4
ANDN %M0.5
)
)
ST %M3.6

LD %M24.5
AND %M0.6
ANDN %M3.6
ST %M3.7


(* NETWORK 10: Arranque / paro / ciclo *)
LD %M20.4
AND %M0.3
ANDN %M2.7
ANDN %M3.0
ANDN %M3.6
AND %M24.5
AND %M30.6
S %M2.5
R %M2.6
MOVE 0, %VW0

LD %M20.6
S %M2.6
MOVE 0, %VW2

LD %M21.2
MOVE 0, %VW18


(* NETWORK 11: Secuencia - salto si manual / alarma / sin ciclo *)
LD %M3.6
OR %M3.0
OR(
LDN %M2.5
)
JMPC PZ_END


(* NETWORK 12: Despacho CASE Paso_Alambre *)
LD %SM0.0
EQ %VW400, 0
JMPC AL_0
LD %SM0.0
EQ %VW400, 10
JMPC AL_10
LD %SM0.0
EQ %VW400, 20
JMPC AL_20
LD %SM0.0
EQ %VW400, 30
JMPC AL_30
LD %SM0.0
EQ %VW400, 40
JMPC AL_40
LD %SM0.0
EQ %VW400, 50
JMPC AL_50
LD %SM0.0
EQ %VW400, 60
JMPC AL_60
LD %SM0.0
EQ %VW400, 70
JMPC AL_70
LD %SM0.0
EQ %VW400, 80
JMPC AL_80
JMP AL_END


(* NETWORK 13: Rama Alambre - Paso 0: espera S14 (pinza abajo) *)
AL_0:
LD %M30.6
MOVE 10, %VW400
JMP AL_END


(* NETWORK 14: Paso 10 - Y15/Y14/Y9 ON ; espera S18 *)
AL_10:
LD %SM0.0
S %M41.2
S %M41.1
S %M40.5
LDN %M3.7
OR %M21.2
AND %M31.2
MOVE 20, %VW400
JMP AL_END


(* NETWORK 15: Paso 20 - Y17 ON ; espera S21 *)
AL_20:
LD %SM0.0
S %M41.4
LDN %M3.7
OR %M21.2
AND %M31.5
MOVE 30, %VW400
JMP AL_END


(* NETWORK 16: Paso 30 - Y17 OFF, Y15 OFF ; espera S19 *)
AL_30:
LD %SM0.0
R %M41.4
R %M41.2
LDN %M3.7
OR %M21.2
AND %M31.3
MOVE 40, %VW400
JMP AL_END


(* NETWORK 17: Paso 40 - Y18 ON ; espera S22 *)
AL_40:
LD %SM0.0
S %M41.5
LDN %M3.7
OR %M21.2
AND %M31.6
MOVE 50, %VW400
JMP AL_END


(* NETWORK 18: Paso 50 - Y16 ON ; sincronizacion S20 y S16 *)
AL_50:
LD %SM0.0
S %M41.3
LDN %M3.7
OR %M21.2
AND %M31.4
AND %M31.0
MOVE 60, %VW400
JMP AL_END


(* NETWORK 19: Paso 60 - Y18 OFF, Y12 ON ; espera S17 *)
AL_60:
LD %SM0.0
R %M41.5
S %M41.0
LDN %M3.7
OR %M21.2
AND %M31.1
MOVE 70, %VW400
JMP AL_END


(* NETWORK 20: Paso 70 - Y14 OFF, Y10 ON, Y16 OFF ; espera T_1T5 *)
AL_70:
LD %SM0.0
R %M41.1
S %M40.6
R %M41.3
LDN %M3.7
OR %M21.2
AND %M70.4
MOVE 80, %VW400
JMP AL_END


(* NETWORK 21: Paso 80 - fin de ciclo Alambre *)
AL_80:
LD %SM0.0
R %M41.0
MOVE 0, %VW400
JMP AL_END


(* NETWORK 22: Despacho CASE Paso_Pinza *)
AL_END:
LD %SM0.0
EQ %VW402, 0
JMPC PZ_0
LD %SM0.0
EQ %VW402, 10
JMPC PZ_10
LD %SM0.0
EQ %VW402, 20
JMPC PZ_20
LD %SM0.0
EQ %VW402, 30
JMPC PZ_30
LD %SM0.0
EQ %VW402, 40
JMPC PZ_40
LD %SM0.0
EQ %VW402, 50
JMPC PZ_50
LD %SM0.0
EQ %VW402, 60
JMPC PZ_60
LD %SM0.0
EQ %VW402, 70
JMPC PZ_70
LD %SM0.0
EQ %VW402, 80
JMPC PZ_80
LD %SM0.0
EQ %VW402, 90
JMPC PZ_90
JMP PZ_END


(* NETWORK 23: Rama Pinza - Paso 0: espera Alambre >= 10 y T_2T5 *)
PZ_0:
LD %SM0.0
GE %VW400, 10
AND %M70.0
MOVE 10, %VW402
JMP PZ_END


(* NETWORK 24: Paso 10 - Y3 ON, Y10 OFF ; espera T_1T3 *)
PZ_10:
LD %SM0.0
S %M40.1
R %M40.6
LDN %M3.7
OR %M21.2
AND %M70.1
MOVE 20, %VW402
JMP PZ_END


(* NETWORK 25: Paso 20 - Y11 OFF, Y12 OFF ; espera S15 *)
PZ_20:
LD %SM0.0
R %M40.7
R %M41.0
LDN %M3.7
OR %M21.2
AND %M30.7
MOVE 30, %VW402
JMP PZ_END


(* NETWORK 26: Paso 30 - M1 ON, Y9 OFF ; espera S10 *)
PZ_30:
LD %SM0.0
S %M41.7
R %M40.5
LD %M70.2
R %M41.7
LDN %M3.7
OR %M21.2
AND %M30.2
MOVE 40, %VW402
JMP PZ_END


(* NETWORK 27: Paso 40 - M2/Y6/Y11 ON, Y24 OFF ; espera T_1T1 *)
PZ_40:
LD %SM0.0
S %M42.0
S %M40.2
S %M40.7
R %M41.6
LDN %M3.7
OR %M21.2
AND %M70.3
MOVE 50, %VW402
JMP PZ_END


(* NETWORK 28: Paso 50 - M2 OFF, Y6 OFF ; espera S11 *)
PZ_50:
LD %SM0.0
R %M42.0
R %M40.2
LDN %M3.7
OR %M21.2
AND %M30.3
MOVE 60, %VW402
JMP PZ_END


(* NETWORK 29: Paso 60 - Y7 ON ; espera S12 *)
PZ_60:
LD %SM0.0
S %M40.3
LDN %M3.7
OR %M21.2
AND %M30.4
MOVE 70, %VW402
JMP PZ_END


(* NETWORK 30: Paso 70 - Y8 ON ; espera T_2T7 *)
PZ_70:
LD %SM0.0
S %M40.4
LDN %M3.7
OR %M21.2
AND %M70.5
MOVE 80, %VW402
JMP PZ_END


(* NETWORK 31: Paso 80 - Y8 OFF ; espera T_2T6 *)
PZ_80:
LD %SM0.0
R %M40.4
LDN %M3.7
OR %M21.2
AND %M70.6
MOVE 90, %VW402
JMP PZ_END


(* NETWORK 32: Paso 90 - Y7 OFF, Y24 ON ; cierra con S13 *)
PZ_90:
LD %SM0.0
R %M40.3
S %M41.6
LDN %M3.7
OR %M21.2
AND %M30.5
JMPC PZ_FIN
JMP PZ_END

PZ_FIN:
LD %SM0.0
R %M40.1
R %M41.6
MOVE 0, %VW402
JMP PZ_END


(* NETWORK 33: Temporizadores de la secuencia (base 100 ms) *)
PZ_END:
LD %SM0.0
EQ %VW400, 10
TON T20, 25
ST %M70.0

LD %SM0.0
EQ %VW402, 10
TON T21, 15
ST %M70.1

LD %SM0.0
EQ %VW402, 30
TON T22, 20
ST %M70.2

LD %SM0.0
EQ %VW402, 40
TON T23, 30
ST %M70.3

LD %SM0.0
EQ %VW400, 70
TON T24, 15
ST %M70.4

LD %SM0.0
EQ %VW402, 70
TON T25, 20
ST %M70.5

LD %SM0.0
EQ %VW402, 80
TON T26, 15
ST %M70.6


(* NETWORK 34: Fin de ciclo y timeout de paso *)
LD %SM0.0
EQ %VW400, 0
AND(
LD %SM0.0
EQ %VW402, 0
)
ST %M24.6

LD %SM0.0
EQ %VW400, %VW142
AND(
LD %SM0.0
EQ %VW402, %VW144
)
ST %M24.2
MOVE %VW400, %VW142
MOVE %VW402, %VW144

LD %M2.5
ANDN %M24.6
AND %M24.2
ANDN %M3.7
TON T31, 100
ST %M24.3
LD %M24.3
S %M3.4

LD %M24.6
AND %M2.5
AND(
LDN %M1.0
OR %M2.6
OR %M1.1
)
R %M2.5
R %M2.6


(* NETWORK 35: Gestor del servo - limpieza de comandos en flanco *)
(* Se limpian aunque la peticion no se acepte, para evitar comandos stale. *)
LD %M4.1
ANDN %M21.5
MOVE 0, %VW72

LD %M4.2
ANDN %M21.6
MOVE 0, %VW74

LD %M4.5
ANDN %M21.7
MOVE 0, %VW80

LD %M4.6
ANDN %M22.0
MOVE 0, %VW82


(* NETWORK 35b: Servo - flanco de enable *)
LDN %M4.0
AND %M21.4
S %M23.3
LD %M4.0
ANDN %M21.4
AND %M0.3
ANDN %M22.7
S %M22.1
LD %M4.0
ST %M21.4

LDN %M0.3
OR %M22.7
OR(
LDN %M4.0
)
ST %M24.7
LD %M24.7
R %M22.1

LD %M22.1
AND %M0.3
ANDN %M22.7
ST %Q0.3
LD %M22.1
AND %M0.3
ANDN %M22.7
ST %M23.6


(* NETWORK 36: Servo - HOME *)
LD %M4.1
ANDN %M21.5
AND %M23.6
ANDN %M22.5
ANDN %M22.7
ANDN %M23.3
S %M23.0
S %M22.5
S %M22.2
R %M22.3
R %M22.4
R %M90.0
R %M90.1
LD %M4.1
ST %M21.5


(* NETWORK 37: Servo - MOVE absoluto *)
LD %M4.2
ANDN %M21.6
AND %M23.6
ANDN %M22.5
ANDN %M22.7
ANDN %M23.3
S %M23.1
S %M22.5
S %M22.3
R %M22.2
R %M22.4
R %M90.2
R %M90.3
LD %M4.2
ST %M21.6


(* NETWORK 38: Servo - JOG *)
LD %M4.3
OR %M4.4
AND %M23.6
ANDN %M22.5
ANDN %M22.7
ANDN %M23.3
S %M23.2
S %M22.5
S %M22.4
R %M22.2
R %M22.3
R %M90.4
R %M90.5

LD %M4.3
MOVE 0, %VW146
LD %M4.4
MOVE 1, %VW146

LDN %M4.3
ANDN %M4.4
AND %M22.4
S %M23.3
R %M23.2
R %M22.4
R %M90.4


(* NETWORK 39: Servo - STOP manual *)
LD %M4.5
ANDN %M21.7
S %M23.3
R %M90.6
LD %M4.5
ST %M21.7

LDN %M0.3
S %M23.3
R %M22.1


(* NETWORK 40: Servo - fallo por ERR y reset de fallo *)
LD %M90.1
OR %M90.3
OR %M90.5
S %M22.7
R %M22.1
R %M22.6
R %M23.0
R %M23.1
R %M23.2
R %M22.2
R %M22.3
R %M22.4
R %M22.5

LD %M4.6
ANDN %M22.0
AND %M0.3
R %M22.7
R %M90.0
R %M90.1
R %M90.2
R %M90.3
R %M90.4
R %M90.5
R %M90.6
LD %M4.6
ST %M22.0


(* NETWORK 41: Servo - DONE separados por instruccion *)
LD %M90.0
S %M22.6
R %M23.0
R %M22.2
R %M22.5

LD %M90.2
R %M23.1
R %M22.3
R %M22.5

LD %M90.4
R %M23.2
R %M22.4
R %M22.5

LD %M90.6
R %M23.3
R %M22.5


(* NETWORK 42: Servo - timeout de movimiento/stop y watchdog de BUSY *)
LD %M22.2
OR %M22.3
OR %M23.3
TON T30, 300
ST %M24.4
LD %M24.4
S %M22.7
S %M23.3

LD %M22.5
ANDN %M22.2
ANDN %M22.3
ANDN %M22.4
ANDN %M23.3
TON T32, 30
ST %M24.0
LD %M24.0
S %M22.7
R %M22.5

LD %M23.3
TON T33, 30
ST %M24.1
LD %M24.1
R %M23.3
S %M22.7


(* NETWORK 43: Servo - instrucciones de posicion *)
LD %SM0.0
PHOME 0, %M23.0, %I0.1, %M9.0, %VW114, %VW112, %VW100, %VD104, %VW102, %M90.0, %M90.1, %MB80

LD %SM0.0
PABS 0, %M23.1, %VW100, %VD104, %VW102, %VD108, %M90.2, %M90.3, %MB81

LD %SM0.0
PJOG 0, %M23.2, %VD104, %VW146, %M90.4, %M90.5, %MB82

LD %SM0.0
PSTOP 0, %M23.3, %M90.6, %MB83

LD %SM0.0
MOVE %SMD212, %VD116


(* NETWORK 44: Servo - estado para diagnostico *)
LD %SM0.0
MOVE 0, %VW120
LD %M23.6
MOVE 1, %VW120
LD %M22.2
MOVE 2, %VW120
LD %M22.3
MOVE 3, %VW120
LD %M22.4
MOVE 4, %VW120
LD %M23.3
MOVE 5, %VW120
LD %M22.7
MOVE 9, %VW120


(* NETWORK 45: Multiplexor Auto/Manual - valvulas *)
LD %M3.6
AND %M12.4
OR(
LDN %M3.6
AND %M40.0
)
ST %M50.0

LD %M3.6
AND %M12.6
OR(
LDN %M3.6
AND %M40.1
)
ST %M50.1

LD %M3.6
AND %M13.1
OR(
LDN %M3.6
AND %M40.2
)
ST %M50.2

LD %M3.6
AND %M13.2
OR(
LDN %M3.6
AND %M40.3
)
ST %M50.3

LD %M3.6
AND %M13.3
OR(
LDN %M3.6
AND %M40.4
)
ST %M50.4

LD %M3.6
AND %M13.4
OR(
LDN %M3.6
AND %M40.5
)
ST %M50.5

LD %M3.6
AND %M13.5
OR(
LDN %M3.6
AND %M40.6
)
ST %M50.6

LD %M3.6
AND %M13.6
OR(
LDN %M3.6
AND %M40.7
)
ST %M50.7

LD %M3.6
AND %M13.7
OR(
LDN %M3.6
AND %M41.0
)
ST %M51.0

LD %M3.6
AND %M14.1
OR(
LDN %M3.6
AND %M41.1
)
ST %M51.1

LD %M3.6
AND %M14.2
OR(
LDN %M3.6
AND %M41.2
)
ST %M51.2

LD %M3.6
AND %M14.3
OR(
LDN %M3.6
AND %M41.3
)
ST %M51.3

LD %M3.6
AND %M14.4
OR(
LDN %M3.6
AND %M41.4
)
ST %M51.4

LD %M3.6
AND %M14.5
OR(
LDN %M3.6
AND %M41.5
)
ST %M51.5

LD %M3.6
AND %M15.3
OR(
LDN %M3.6
AND %M41.6
)
ST %M51.6

LD %M3.6
AND %M15.4
OR(
LDN %M3.6
AND %M42.3
)
ST %M51.7

LD %M3.6
AND %M15.5
OR(
LDN %M3.6
AND %M42.2
)
ST %M52.3


(* NETWORK 46: Multiplexor Auto/Manual - motores *)
LD %M3.6
AND %M25.0
OR(
LDN %M3.6
AND %M41.7
)
ST %M52.0

LD %M3.6
AND %M25.1
OR(
LDN %M3.6
AND %M42.0
)
ST %M52.1

LD %M3.6
AND %M25.2
OR(
LDN %M3.6
AND %M42.1
)
ST %M52.2


(* NETWORK 47: Lamparas de alarma *)
LD %M3.1
ST %M52.4
LD %M3.2
ST %M52.5


(* OUTPUT_ENABLE: E-stop siempre bloquea; en manual se permite forzar con alarma *)
LD %M0.3
AND(
LDN %M3.0
OR %M3.6
)
ST %M4.7


(* NETWORK 48: Copia a %Q con enclavamiento de seguridad *)
LD %M50.0
AND %M4.7
ST %Q1.0

LD %M50.1
AND %M4.7
ST %Q1.1

LD %M50.2
AND %M4.7
ST %Q1.2

LD %M50.3
AND %M4.7
ST %Q1.3

LD %M50.4
AND %M4.7
ST %Q1.4

LD %M50.5
AND %M4.7
ST %Q1.5

LD %M50.6
AND %M4.7
ST %Q1.6

LD %M50.7
AND %M4.7
ST %Q1.7

LD %M51.0
AND %M4.7
ST %Q2.0

LD %M51.1
AND %M4.7
ST %Q2.1

LD %M51.2
AND %M4.7
ST %Q2.2

LD %M51.3
AND %M4.7
ST %Q2.3

LD %M51.4
AND %M4.7
ST %Q2.4

LD %M51.5
AND %M4.7
ST %Q2.5

LD %M51.6
AND %M4.7
ST %Q2.6

LD %M51.7
AND %M4.7
ST %Q2.7

LD %M52.0
AND %M4.7
ST %Q3.0

LD %M52.1
AND %M4.7
ST %Q3.1

LD %M52.2
AND %M4.7
ST %Q3.2

LD %M52.3
AND %M4.7
ST %Q3.5

(* Lamparas de alarma: no enclavadas por alarma *)
LD %M52.4
ST %Q3.3
LD %M52.5
ST %Q3.4


(* NETWORK 49: Estado de maquina para el HMI *)
LD %SM0.0
MOVE 1, %VW404
LD %M2.5
MOVE 2, %VW404
LD %M3.7
AND %M2.5
MOVE 3, %VW404
LD %M3.6
MOVE 4, %VW404
LDN %M0.3
MOVE 5, %VW404
LD %M3.0
MOVE 6, %VW404


(* NETWORK 50: Alarmas y estado a %V *)
LD %M3.1
MOVE 1, %VW420
LDN %M3.1
MOVE 0, %VW420

LD %M3.2
MOVE 1, %VW422
LDN %M3.2
MOVE 0, %VW422

LD %M3.3
MOVE 1, %VW424
LDN %M3.3
MOVE 0, %VW424

LD %M3.5
MOVE 1, %VW426
LDN %M3.5
MOVE 0, %VW426

LD %M3.4
MOVE 1, %VW428
LDN %M3.4
MOVE 0, %VW428


(* ============================================================================ *)
(* VERIFICACION ANTES DE BAJAR AL PLC                                            *)
(* [ ] Compila en KincoBuilder con 0 errores                                     *)
(* [ ] %Q0.0/%Q0.2 son las salidas de pulso/direccion del AXIS 0                *)
(* [ ] El servo responde a ENABLE/HOME/MOVE/JOG/STOP con la rutina parada       *)
(* [ ] E-stop fisico (%I0.2=0) apaga valvulas/motores y deshabilita el servo    *)
(* [ ] H8/H3/timeout paran la rutina y enclavan hasta RESET                     *)
(* [ ] Ciclo AUTO completo: Alambre 0..80 y Pinza 0..90                          *)
(* [ ] Sincronizacion AL_50 (S20+S16) y cierre PZ_90 (S13)                      *)
(* [ ] Modo paso a paso y forzado manual                                        *)
(* ============================================================================ *)
