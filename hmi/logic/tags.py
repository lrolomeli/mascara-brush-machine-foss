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
PASO_SUB3 = "Paso_Sub3"
SUB_ID = "SUB_ID"
MACHINE_STATE = "MACHINE_STATE"

# --- Depuracion de subrutinas ---
CMD_STEP_PREV = "CMD_STEP_PREV"
CMD_STEP_JUMP = "CMD_STEP_JUMP"
STEP_TARGET = "STEP_TARGET"
SUB_SELECT = "SUB_SELECT"
SERVO_DISABLED = "SERVO_DISABLED"

# --- Alarmas ---
H3 = "H3"
H8 = "H8"
SERVO_FAULT = "SERVO_FAULT"
SERVO_NOT_HOMED = "SERVO_NOT_HOMED"
STEP_TIMEOUT = "STEP_TIMEOUT"
SERVO_STATUS = "SERVO_STATUS"
SERVO_ERRID = "SERVO_ERRID"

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

# Las listas de sensores/salidas/alarmas visibles viven en
# ``config/machines/<maquina>.json`` para no obligar a tocar codigo al
# cambiar la composicion de la maquina.

# Bucle critico: alarmas, estado de la maquina y servo. El resto de tags
# (sensores, salidas, feedback) se leen en el bucle de visualizacion.
CRITICAL_TAGS = [
    H3,
    H8,
    SERVO_FAULT,
    SERVO_NOT_HOMED,
    STEP_TIMEOUT,
    MACHINE_STATE,
    PASO_ALAMBRE,
    PASO_PINZA,
    PASO_SUB3,
    SUB_ID,
    SERVO_STATUS,
    SERVO_ERRID,
    SERVO_POSACT_LO,
    SERVO_POSACT_HI,
    SERVO_ENABLE,
    SERVO_DIR,
    IN_POSITION,
    HOME_SENSOR,
    MODE_MANUAL,
    S4_CONTINUOUS,
    MODE_STEP,
    MODE_DEBUG,
    SERVO_DISABLED,
]
