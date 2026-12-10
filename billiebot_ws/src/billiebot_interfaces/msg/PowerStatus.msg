# IF-ROS-16 /power/status: battery validity, calibration basis and policy (SW §11.4, §15.5, §15.7).
# Producer: battery_monitor. header.stamp = measurement time of the value reported.
std_msgs/Header header

uint8 VALIDITY_UNKNOWN=0
uint8 VALIDITY_VALID=1
uint8 VALIDITY_STALE=2
uint8 VALIDITY_INVALID=3
uint8 VALIDITY_UNAVAILABLE=4
uint8 validity                        # [enum] VALIDITY_*

uint8 CALIBRATION_BASIS_NOMINAL=0     # nominal constants: not calibrated (V2-PWR-003)
uint8 CALIBRATION_BASIS_ACCEPTED=1
uint8 CALIBRATION_BASIS_TEMPORARY_OVERRIDE=2
uint8 calibration_basis               # [enum] CALIBRATION_BASIS_*
bool calibrated                       # basis is ACCEPTED or a valid TEMPORARY_OVERRIDE
bool policy_established               # policy thresholds accepted (P-PWR-05..08)

uint8 POLICY_NO_DATA=0
uint8 POLICY_NORMAL=1
uint8 POLICY_WARNING=2
uint8 POLICY_CRITICAL=3
uint8 POLICY_SHUTDOWN_REQUESTED=4
uint8 policy_state                    # [enum] POLICY_*
bool warning_latched
bool critical_latched

float64 filtered_voltage              # [V] pack voltage; NaN unless validity is VALID
float64 voltage_uncertainty           # [V] standard uncertainty; NaN when not established
float64 measurement_age               # [s] age of the last valid record; NaN when none
string[] reasons
