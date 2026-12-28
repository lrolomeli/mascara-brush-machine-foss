(* ============================================================================ *)
(* KINCO K615S-16DT - PROGRAMA DE TRABAJO POR ETAPAS - MAQUINA Ma1              *)
(* ---------------------------------------------------------------------------- *)
(* ETAPA 0 (esta version):                                                      *)
(*   - Servo independiente: ENABLE/HOME/MOVE/JOG/STOP/RESET_FAULT.              *)
(*   - Espejo de todas las entradas %I -> %M.                                  *)
(*   - Forzado manual de las salidas (CMD_* -> Q).                             *)
(*   - E-stop fisico + fallo de servo.                                         *)
(*   - Sin secuencia automatica, sin timers de produccion, sin H8/H3.          *)
(*                                                                              *)
(* E-STOP: el contacto NC corta la potencia por hardware (seguridad primaria); *)
(*   el contacto NO va a %I0.0 para que el PLC lo detecte (1 = pulsado).       *)
(*   NO hay bypass: %M9.1 ya no se usa.                                        *)
(*                                                                              *)
(* ETAPAS SIGUIENTES:                                                           *)
(*   - Anade las networks en el bloque "NETWORK 11-34: ETAPAS".                *)
(*   - Referencia completa (2 ramas + servo + alarmas):                         *)
(*     plc/referencia/ma1_completo/ma1_main_completo.il                          *)
(*   - Flujo completo: docs/ma1_flujo.md                                        *)
(*                                                                              *)
(* HMI: perfil generic_kinco. Pestanas: Sensores / Actuadores / Pasos / Servo.  *)
(* Mapa %V: docs/modbus_generic_map.md ; I/O: docs/IO-PLC.csv.                  *)
(* ---------------------------------------------------------------------------- *)
(* MAPA DE ENTRADAS (%I -> %M)                                                  *)
(*   S8..S15  = %I1.0..%I1.7 -> %M30.0..%M30.7 (legacy, no cableadas en banco) *)
(*   S16..S22 = %I2.0..%I2.6 -> %M31.0..%M31.6 (legacy, no cableadas en banco) *)
(*   S23      = %I0.3        -> %M31.7         (legacy)                        *)
(*   E_STOP (NO)       = %I0.0 -> %M32.0 (1 = pulsado)                          *)
(*   SERVO_HOME        = %I0.1 -> %M32.1                                        *)
(*   SERVO_IN_POSITION = %I0.2 -> %M32.2                                        *)
(*   B1..B4            = %I5.3..%I5.6 -> %M35.3..%M35.6                        *)
(*   B5                = %I5.2        -> %M35.2 (cuchilla dobladora termina)  *)
(* ---------------------------------------------------------------------------- *)
(* MAPA DE SALIDAS (%Q)                                                          *)
(*   Servo: Q0.0 pulso, Q0.2 direccion, Q0.3 enable                             *)
(*   V1=Q1.1 V2=Q1.2 V3=Q1.3 V4=Q1.4 V5=Q1.5 (Y3,Y6,Y7,Y8,Y9 en el perfil)      *)
(*   Resto de Q1..Q3: legacy (no cableado en banco)                             *)
(* ---------------------------------------------------------------------------- *)
(* MAPA %V (holding = 100 + VW/2)                                               *)
(*   VW0..VW22   comandos de maquina (holding 100..111)                         *)
(*   VW24..VW62  forzado manual CMD_Y*/CMD_M* (holding 112..131)                *)
(*   VW70..VW82  comandos del servo (holding 135..141)                          *)
(*   VW84..VW90  debug de pasos: prev/jump/target/sub (holding 142..145)        *)
(*   VW92        servo no instalado (holding 146; 1 = sin servo)               *)
(*   VW100..VW122 parametros y estado del servo (holding 150..161)              *)
(*   VW400/402/406 pasos Sub1/Sub2/Sub3 (holding 300/301/303)                    *)
(*   VW404       estado maquina (holding 302)                                   *)
(*   VW408       subrutina activa en debug (holding 304)                        *)
(*   VW420..428  alarmas (H8/H3/STEP_TIMEOUT a 0 hasta cablearlos)              *)
(* ---------------------------------------------------------------------------- *)
(* FLAGS INTERNOS PRINCIPALES                                                    *)
(*   %M0.0 START  %M0.1 STOP  %M0.2 RESET  %M0.3 ESTOP_OK                      *)
(*   %M9.2 SERVO_DISABLED (1 = sin servo: ignora alarmas y comandos)          *)
(*   %M0.5 MANUAL %M0.6 STEP  %M0.7 DEBUG                                      *)
(*   %M2.4 BTN_STEP %M3.0 ALARM_LATCH %M3.6 MANUAL_EFF                         *)
(*   %M3.1 H8 %M3.2 H3 %M3.3 SERVO_FAULT %M3.4 STEP_TIMEOUT %M3.5 NOT_HOMED    *)
(*   %M4.7 OUTPUT_ENABLE (E-stop AND (sin alarma OR manual))                     *)
(*   %M12..%M15 CMD_*  %M25.x CMD_M*  %M40..%M42 Auto_*  %M50..%M52 deseadas   *)
(*   %M70.0..%M70.6 Q de timers  %M22/%M23 estado interno del servo             *)
(*   %M90.0/1 PHOME DONE/ERR  .2/3 PABS  .4/5 PJOG  .6 PSTOP ERR                *)
(*   T30 timeout movimiento  T32 watchdog BUSY  T33 watchdog STOP              *)
(* ============================================================================ *)



(* NETWORK 1: Inicializacion (primer ciclo) *)
LD %SM0.1
MOVE 0, %VW400
LD %SM0.1
MOVE 0, %VW402
LD %SM0.1
MOVE 0, %VW406
LD %SM0.1
MOVE 0, %VW408
LD %SM0.1
MOVE 0, %VW92
LD %SM0.1
R %M9.2
LD %SM0.1
R %M3.7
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

(* Estado del servo: M es memoria retenida; limpiar bits al arrancar. *)
LD %SM0.1
R %M22.0
R %M22.2
R %M22.3
R %M22.4
R %M22.5
R %M23.0
R %M23.1
R %M23.2
R %M23.3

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
LD %I5.2
ST %M35.2
LD %I5.3
ST %M35.3
LD %I5.4
ST %M35.4
LD %I5.5
ST %M35.5
LD %I5.6
ST %M35.6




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
LD %V92.0
ST %M9.2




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




(* NETWORK 5: Seguridad - E-stop NO en I0.0 (1 = pulsado) y E-stop del HMI *)
(* El contacto NC corta la potencia por hardware; este NO es la logica PLC. *)
LDN %M32.0
ANDN %M20.0
ST %M0.3




(* NETWORK 6: Alarmas base - solo fallo de servo *)
LD %SM0.0
R %M3.1
R %M3.2
R %M3.4
LD %M22.7
ANDN %M9.2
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
R %M25.3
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

(* RESET manda PSTOP solo si el servo esta instalado *)
LD %M21.0
ANDN %M9.2
S %M23.3

LD %M20.2
R %M3.0
MOVE 0, %VW22




(* NETWORK 8: Reset de seguridad por E-stop / alarma / manual *)
LDN %M0.3
OR %M3.0
OR(
LD %M3.6
)
R %M25.3
MOVE 0, %VW400
MOVE 0, %VW402
MOVE 0, %VW406
MOVE 0, %VW408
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




(* NETWORK 9: Modos - se enganchan solo en RESET *)
LD %SM0.0
EQ %VW400, 0
AND(
LD %SM0.0
EQ %VW402, 0
)
AND(
LD %SM0.0
EQ %VW406, 0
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

(* STEP_EFF (M3.7) se enclava mientras no se salga de RESET: dentro de la
   secuencia los pasos ya no son 0 y M24.5 deja de ser cierto. *)
LD %M24.5
AND %M0.6
ANDN %M3.6
S %M3.7
LD %M24.5
ANDN %M0.6
R %M3.7
LD %M3.6
R %M3.7
LDN %M3.7
R %M25.3




(* NETWORK 10: Comandos de ciclo - base sin secuencia *)
(* START se consume; la secuencia se anadira en ETAPAS. *)
LD %M20.4
MOVE 0, %VW0

(* PARO: detiene el servo. *)
LD %M20.6
ANDN %M9.2
S %M23.3
MOVE 0, %VW2

(* PARO: detiene Sub1 y vuelve a reposo *)
LD %M20.6
MOVE 0, %VW400

(* BTN_STEP se consume; se usara en las etapas. *)
LD %M21.2
MOVE 0, %VW18




(* NETWORK 10b: Depuracion de pasos                                        *)
(* Solo en AUTOMATICO + PASO A PASO, sin MANUAL, CONTINUO ni alarmas.       *)
(* El HMI envia SUB_SELECT + STEP_TARGET y pulsa CMD_STEP_JUMP.             *)
(* El PLC valida subrutina y rango; el catalogo real vive en el HMI.         *)

(* Sub1: pasos 100..190 *)
LD %M3.7
ANDN %M3.6
ANDN %M1.0
ANDN %M3.0
AND %V86.0
AND(
LD %SM0.0
EQ %VW90, 1
)
AND(
LD %SM0.0
GE %VW88, 100
)
AND(
LD %SM0.0
LE %VW88, 190
)
MOVE %VW88, %VW400
MOVE %VW90, %VW408

(* Sub2: pasos 200..290 *)
LD %M3.7
ANDN %M3.6
ANDN %M1.0
ANDN %M3.0
AND %V86.0
AND(
LD %SM0.0
EQ %VW90, 2
)
AND(
LD %SM0.0
GE %VW88, 200
)
AND(
LD %SM0.0
LE %VW88, 290
)
MOVE %VW88, %VW402
MOVE %VW90, %VW408

(* Sub3: pasos 300..390 *)
LD %M3.7
ANDN %M3.6
ANDN %M1.0
ANDN %M3.0
AND %V86.0
AND(
LD %SM0.0
EQ %VW90, 3
)
AND(
LD %SM0.0
GE %VW88, 300
)
AND(
LD %SM0.0
LE %VW88, 390
)
MOVE %VW88, %VW406
MOVE %VW90, %VW408

(* Consumir pulsos aunque el destino no sea valido *)
LD %V84.0
MOVE 0, %VW84
LD %V86.0
MOVE 0, %VW86
R %M25.3

(* SUB_ID (%VW408) se fija al saltar y lo mantiene la subrutina activa.      *)
(* El encadenado automatico Sub1 -> Sub2 -> Sub3 debe escribir 2/3 aqui.     *)



(* ===================================================================== *)
(* NETWORK 11: SUBRUTINA 1 - Secuencia (Paso_Alambre = %VW400)            *)
(* Salidas Auto: V5=%M40.5 V2=%M40.2 V4=%M40.4 V3=%M40.3 (V1 no se toca)  *)
(* Condiciones: B3=%M35.5 B5=%M35.2 B4=%M35.6 B1=%M35.3 B2=%M35.4        *)
(* En AUTO se esperan sensores; en DEPURACION cada mini-rutina se arma    *)
(* con BTN_STEP (%M21.2) y espera sus sensores internos. M25.3 = armado.  *)
(* ===================================================================== *)

(* No ejecutar en manual, alarma o E-stop *)
LD %M3.6
OR %M3.0
OR(
LDN %M0.3
)
JMPC SUB1_END

(* Despacho por paso *)
LD %SM0.0
EQ %VW400, 0
JMPC SUB1_IDLE
LD %SM0.0
EQ %VW400, 100
JMPC SUB1_IDLE
LD %SM0.0
EQ %VW400, 110
JMPC SUB1_110
LD %SM0.0
EQ %VW400, 120
JMPC SUB1_120
LD %SM0.0
EQ %VW400, 130
JMPC SUB1_130
LD %SM0.0
EQ %VW400, 140
JMPC SUB1_140
LD %SM0.0
EQ %VW400, 150
JMPC SUB1_150
JMP SUB1_END


(* Reposo / Fin: salidas de Sub1 apagadas; START o BTN_STEP arrancan V2 *)
SUB1_IDLE:
LD %SM0.0
R %M40.2
R %M40.3
R %M40.4
R %M40.5
LD %M20.4
OR %M21.2
MOVE 110, %VW400
JMP SUB1_END

(* Paso 110: V2 ON; espera B3 (transicion interna de MR1) *)
SUB1_110:
LD %SM0.0
S %M40.2
R %M40.3
R %M40.4
R %M40.5
LD %M35.5
MOVE 120, %VW400
JMP SUB1_END

(* Paso 120: V2 + V4 ON; espera B5 (fin de MR1) *)
SUB1_120:
LD %SM0.0
S %M40.2
S %M40.4
R %M40.3
R %M40.5
LD %M35.2
MOVE 130, %VW400
JMP SUB1_END

(* Paso 130 (MR2): V2 y V4 OFF; en AUTO espera B4; en DEPURACION se arma *)
(* con BTN_STEP y espera B4. *)
SUB1_130:
LD %SM0.0
R %M40.2
R %M40.3
R %M40.4
R %M40.5
LD %M3.7
AND %M21.2
S %M25.3
LD %M35.6
AND(
LDN %M3.7
OR %M25.3
)
MOVE 140, %VW400
R %M25.3
JMP SUB1_END

(* Paso 140 (MR3): V5 ON; en AUTO espera B1; en DEPURACION se arma con *)
(* BTN_STEP y espera B1. *)
SUB1_140:
LD %SM0.0
S %M40.5
R %M40.2
R %M40.3
R %M40.4
LD %M3.7
AND %M21.2
S %M25.3
LD %M35.3
AND(
LDN %M3.7
OR %M25.3
)
MOVE 150, %VW400
R %M25.3
JMP SUB1_END

(* Paso 150 (MR4): V3 ON y V5 ON. En DEPURACION se arma con BTN_STEP y *)
(* espera B2 -> 100. En AUTO B2 -> 110 si CONTINUO, si no -> 100. *)
SUB1_150:
LD %SM0.0
S %M40.3
S %M40.5
R %M40.2
R %M40.4
LD %M3.7
AND %M21.2
S %M25.3
LD %M3.7
AND %M25.3
AND %M35.4
MOVE 100, %VW400
R %M25.3
LDN %M3.7
AND %M35.4
AND %M1.0
MOVE 110, %VW400
LDN %M3.7
AND %M35.4
ANDN %M1.0
MOVE 100, %VW400
JMP SUB1_END

SUB1_END:
ETAPAS_END:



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
(* Con SERVO_DISABLED (%M9.2) no se habilita, no se manda PSTOP y se apaga *)
LDN %M4.0
AND %M21.4
ANDN %M9.2
S %M23.3
LD %M4.0
ANDN %M21.4
AND %M0.3
ANDN %M22.7
ANDN %M9.2
S %M22.1
LD %M4.0
ST %M21.4

LDN %M0.3
OR %M22.7
OR %M9.2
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
ANDN %M9.2
S %M23.3
R %M23.2
R %M22.4
R %M90.4


(* NETWORK 39: Servo - STOP manual *)
LD %M4.5
ANDN %M21.7
ANDN %M9.2
S %M23.3
R %M90.6
LD %M4.5
ST %M21.7

LDN %M0.3
ANDN %M9.2
S %M23.3
LDN %M0.3
R %M22.1


(* NETWORK 40: Servo - fallo por ERR y reset de fallo *)
LD %M90.1
OR %M90.3
OR %M90.5
OR %M90.6
ANDN %M9.2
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
R %M22.5
R %M23.0
R %M23.1
R %M23.2
R %M23.3
R %M22.2
R %M22.3
R %M22.4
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


(* NETWORK 42: Servo - timeout de movimiento/stop y watchdog de BUSY *)
LD %M22.2
OR %M22.3
OR %M23.3
TON T30, 300
ST %M24.4
LD %M24.4
ANDN %M9.2
S %M22.7
S %M23.3
R %M22.5

LD %M22.5
ANDN %M22.2
ANDN %M22.3
ANDN %M22.4
ANDN %M23.3
TON T32, 30
ST %M24.0
LD %M24.0
ANDN %M9.2
S %M22.7
R %M22.5

LD %M23.3
TON T33, 30
ST %M24.1
LD %M24.1
R %M23.3
R %M22.5
ANDN %M9.2
S %M22.7

(* PSTOP no tiene DONE: el stop es un pulso de 2 ticks (flanco de subida). *)
LD %M23.3
TON T34, 2
ST %M24.2
LD %M24.2
R %M23.3
R %M22.5


(* Servo no instalado (%M9.2): sin comandos, sin fallos y sin PSTOP *)
LD %M9.2
R %M22.7
R %M23.3
R %M22.1
R %M23.0
R %M23.1
R %M23.2
R %M22.2
R %M22.3
R %M22.4
R %M22.5
R %M90.0
R %M90.1
R %M90.2
R %M90.3
R %M90.4
R %M90.5
R %M90.6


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


(* NETWORK 44b: Servo - codigo de error para diagnostico (VW122 = holding 161) *)
(* VB122 es el byte bajo de VW122 (Kinco: VB0 = byte bajo de VW0).            *)
LD %M4.6
MOVE 0, %VW122
LD %M24.4
MOVE 90, %VW122
LD %M24.0
MOVE 91, %VW122
LD %M24.1
MOVE 92, %VW122
LD %M90.1
MOVE %MB80, %VB122
LD %M90.3
MOVE %MB81, %VB122
LD %M90.5
MOVE %MB82, %VB122
LD %M90.6
MOVE %MB83, %VB122

(* Si el servo no esta instalado, estado y error a 0 *)
LD %M9.2
MOVE 0, %VW120
MOVE 0, %VW122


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
MOVE 2, %VW404
LD %M3.6
MOVE 4, %VW404
LDN %M0.3
MOVE 5, %VW404
LD %M3.0
MOVE 6, %VW404



(* NETWORK 50: Estado y alarmas a %V *)
(* Los pasos se inicializan en NETWORK 1 y se limpian en NETWORK 8. *)

(* H8/H3/STEP_TIMEOUT deshabilitadas hasta cablear esos sensores. *)
LD %SM0.0
MOVE 0, %VW420
MOVE 0, %VW422
MOVE 0, %VW428

LD %M3.3
MOVE 1, %VW424
LDN %M3.3
MOVE 0, %VW424

LD %M3.5
MOVE 1, %VW426
LDN %M3.5
MOVE 0, %VW426



(* ============================================================================ *)
(* VERIFICACION ANTES DE BAJAR AL PLC                                            *)
(* [ ] Compila en KincoBuilder con 0 errores                                     *)
(* [ ] El servo responde a ENABLE/HOME/MOVE/JOG/STOP                            *)
(* [ ] Las entradas se ven en la pestana Sensores                               *)
(* [ ] Las 20 salidas se fuerzan en Actuadores (comando + LED REAL)             *)
(* [ ] E-stop fisico y CMD_ESTOP bloquean las salidas                           *)
(* [ ] Un fallo de servo para la rutina y se ve en la barra de alarmas          *)
(* [ ] Las etapas nuevas se anaden en NETWORK 11-34 y se documentan             *)
(* ============================================================================ *)
