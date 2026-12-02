"""Nombres simbolicos de los tags del PLC.

Unica fuente de verdad para los nombres que usan controladores y
presentadores. Las vistas no deberian referenciar tags directamente.
"""

from __future__ import annotations

# --- Comandos de maquina ---
CMD_START = "CMD_START"
CMD_CYCLE_STOP = "CMD_CYCLE_STOP"
CMD_PAUSE = "CMD_PAUSE"
ACK_ALARMS = "ACK_ALARMS"
BTN_STEP = "BTN_STEP"

MODE_AUTO = "MODE_AUTO"
MODE_MANUAL = "MODE_MANUAL"
MODE_STEP = "MODE_STEP"
MODE_DEBUG = "MODE_DEBUG"
S4_CONTINUOUS = "S4_CONTINUOUS"

PASO_ALAMBRE = "Paso_Alambre"
PASO_PINZA = "Paso_Pinza"
MACHINE_STATE = "MACHINE_STATE"

# --- Alarmas ---
H3 = "H3"
H8 = "H8"
SERVO_FAULT = "SERVO_FAULT"
SERVO_NOT_HOMED = "SERVO_NOT_HOMED"
STEP_TIMEOUT = "STEP_TIMEOUT"
SERVO_STATUS = "SERVO_STATUS"

# --- Servo (general) ---
SERVO_POSACT_LO = "SERVO_POSACT_LO"
SERVO_POSACT_HI = "SERVO_POSACT_HI"
SERVO_POS_ACTUAL = "SERVO_POS_ACTUAL"
SERVO_POS_LO = "SERVO_POS_LO"
SERVO_POS_HI = "SERVO_POS_HI"
SERVO_POS_TARGET = "SERVO_POS_TARGET"
SERVO_ACTUAL_SPEED = "SERVO_ACTUAL_SPEED"
SERVO_TORQUE = "SERVO_TORQUE"
SERVO_JOG_FWD = "SERVO_JOG_FWD"
SERVO_JOG_REV = "SERVO_JOG_REV"
SERVO_SPEED = "SERVO_SPEED"

# --- Servo test (pulsos/dir/enable) ---
CMD_ENABLE = "CMD_ENABLE"
CMD_HOME = "CMD_HOME"
CMD_MOVE = "CMD_MOVE"
CMD_JOG_FWD = "CMD_JOG_FWD"
CMD_JOG_REV = "CMD_JOG_REV"
CMD_STOP = "CMD_STOP"
CMD_RESET_FAULT = "CMD_RESET_FAULT"
IN_POSITION = "IN_POSITION"
HOME_SENSOR = "HOME_SENSOR"
SERVO_DIR = "SERVO_DIR"
SERVO_ENABLE = "SERVO_ENABLE"
SERVO_MINF = "SERVO_MINF"
SERVO_MAXF_LO = "SERVO_MAXF_LO"
SERVO_MAXF_HI = "SERVO_MAXF_HI"
SERVO_TIME = "SERVO_TIME"
SERVO_DIRC = "SERVO_DIRC"
SERVO_MODE = "SERVO_MODE"

# --- Listas de E/S con etiqueta para las vistas ---
SENSORS = [
    ("S8", "FALTA CERDA"),
    ("S9", "ORIENTADOR LISTO"),
    ("S10", "CAMINO LIBRE RASURADORA"),
    ("S11", "RASURADORA BAJANDO"),
    ("S12", "TIJERA ARRIBA LISTO"),
    ("S13", "CEPILLO CORTADO FIN DE CICLO"),
    ("S14", "PINZA ABAJO"),
    ("S15", "CENTRADO DE PINZA"),
    ("S16", "PINZA ARRIBA"),
    ("S17", "PINZA ADELANTE"),
    ("S18", "ENTRA CIZALLA"),
    ("S19", "REGRESA CUCHILLA DOBLADORA"),
    ("S20", "ALAMBRE EN POS. FINAL LENGÜETA"),
    ("S21", "PEINE CARGADO DE NYLON"),
    ("S22", "ALAMBRE EN POS. INICIAL LENGÜETA"),
    ("S23", "PRESION NEUMATICA DE MAQUINA"),
]

OUTPUTS = [
    ("CMD_Y1", "Y1 Orientadores"),
    ("CMD_Y3", "Y3 Chucks"),
    ("CMD_Y5", "Y5 Sale Pinza"),
    ("CMD_Y6", "Y6 Sube Pinza"),
    ("CMD_Y7", "Y7 Sube Tijera"),
    ("CMD_Y8", "Y8 Cierra Tijera"),
    ("CMD_Y9", "Y9 Pinza"),
    ("CMD_Y10", "Y10 Abre Pinza"),
    ("CMD_Y11", "Y11 Orienta"),
    ("CMD_Y12", "Y12 Cachador"),
    ("CMD_Y14", "Y14 Baja Pinza"),
    ("CMD_Y15", "Y15 P/Dobladora"),
    ("CMD_Y16", "Y16 Lengueta"),
    ("CMD_Y17", "Y17 Cizalla"),
    ("CMD_Y18", "Y18 Empuja Alambre"),
    ("CMD_Y24", "Y24 Cachador"),
    ("CMD_Y25", "Y25 Cachador Atras"),
    ("CMD_M1", "M1 Retorcido"),
    ("CMD_M2", "M2 Rasurado"),
    ("CMD_M3", "M3 Aspirado"),
]

# Alarmas por defecto (tag, nombre visible)
ALARMS = [
    (H3, "Falta Nylon Alarma"),
    (H8, "Alarma Presion Baja"),
    (SERVO_FAULT, "Fallo Servomotor"),
    (STEP_TIMEOUT, "Timeout de Paso"),
]
