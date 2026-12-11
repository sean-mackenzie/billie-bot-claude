# The six distinct motion-status items (SW §23.5; V2-SAF-011). Supporting type, no header.
# They are kept apart and never merged. None of them measures braking or physical cessation.
uint8 ACCEPTANCE_UNKNOWN=0
uint8 ACCEPTANCE_ACCEPTED=1
uint8 ACCEPTANCE_NOT_ACCEPTED=2
uint8 command_acceptance              # [enum] ACCEPTANCE_*

uint8 MISSION_AUTH_NONE=0
uint8 MISSION_AUTH_AUTHORIZED=1
uint8 mission_authorization           # [enum] MISSION_AUTH_*

uint8 MOTION_AUTH_NOT_AUTHORIZED=0
uint8 MOTION_AUTH_AUTHORIZED=1
uint8 MOTION_AUTH_REVOKED=2
uint8 software_motion_authorization   # [enum] MOTION_AUTH_*

uint8 MOTOR_POWER_NOT_SENSED=0        # constant: no motor-power feedback exists
uint8 motor_power_availability        # [enum] MOTOR_POWER_*

uint8 ACK_UNKNOWN=0
uint8 ACK_ZERO_COMMAND_ISSUED=1
uint8 ACK_ZERO_COMMAND_ACKNOWLEDGED=2
uint8 ACK_COMMAND_ACKNOWLEDGED=3
uint8 ACK_NOT_ACKNOWLEDGED=4
uint8 execution_acknowledgement       # [enum] ACK_*

uint8 MEASURED_UNAVAILABLE=0          # encoder data missing: never reported as zero speed
uint8 MEASURED_MOVING=1
uint8 MEASURED_CESSATION_CONFIRMED=2
uint8 measured_motion                 # [enum] MEASURED_*
