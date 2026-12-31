# IF-ROS-16 /power/status: battery validity, calibration basis and policy (SW §11.4, §15.5, §15.7).
# Producer: battery_monitor, from its start. Status and measurement have separate identities (OD-INC5-01):
#   status        instance_id, status_sequence, status_stamp: advance with every message
#   measurement   header.stamp (its original time), measurement_instance, measurement_generation,
#                 measurement_sequence: of the latest valid record; repeating a status never renews them
# header.stamp is zero while measurement_known is false.
std_msgs/Header header

string instance_id                    # process instance of battery_monitor; a new one at every start
uint64 status_sequence                # [seq] from 1; increases with every message of the instance
builtin_interfaces/Time status_stamp  # publication time
bool measurement_known                # a valid record exists since the start; false: no measurement field is meaningful
string measurement_instance           # BatteryRaw.instance_id of that record
uint32 measurement_generation         # [seq] BatteryRaw.stream_generation of that record
uint32 measurement_sequence           # [seq] BatteryRaw.device_sequence of that record
uint64 validity_losses                # [count] times validity ended in this instance: shows a loss that was brief or never received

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
bool policy_established               # every policy parameter has a value with its AN-07 derivation (P-PWR-05..08)
bool history_established              # the latched history since the last verified power-cycle or battery-service boundary is known (OD-INC5-03)

uint8 POLICY_NO_DATA=0
uint8 POLICY_NORMAL=1
uint8 POLICY_WARNING=2
uint8 POLICY_CRITICAL=3
uint8 POLICY_SHUTDOWN_REQUESTED=4
uint8 policy_state                    # [enum] POLICY_*
bool warning_latched
bool critical_latched
string critical_event                 # name of the critical battery, the same in the monitor's record; empty while critical_latched is false.
                                      # One per interval between two verified services, through every restart and repeated finding

float64 filtered_voltage              # [V] pack voltage; NaN unless validity is VALID
float64 voltage_uncertainty           # [V] bound in force (AN-06); NaN when not established, never zero for unknown
float64 measurement_age               # [s] age of the latest valid record at status_stamp; NaN when none
string[] reasons
