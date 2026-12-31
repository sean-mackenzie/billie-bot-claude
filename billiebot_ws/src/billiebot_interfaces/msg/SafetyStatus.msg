# IF-ROS-17 /safety/status: system mode, faults and authorization inputs (SW §11.4, §23.4-§23.7).
# Producer: safety_supervisor. header.stamp = evaluation time. Software stop only: nothing here
# represents motor-power isolation or an emergency stop.
std_msgs/Header header

uint8 MODE_STARTING=0
uint8 MODE_MONITORING=1
uint8 MODE_MANUAL=2
uint8 MODE_MISSION=3
uint8 MODE_FAULT_LATCHED=4
uint8 MODE_SHUTTING_DOWN=5
uint8 system_mode                     # [enum] MODE_*

LatchedFault[] latched_faults
AuthorizationCondition[] conditions   # C1..C14 for the active or requested source
QualificationStatus qualification     # PQR identity and the modes or activities it authorizes
MotionChainStatus motion_status       # the six motion-status items

MotionSource active_source
MotionEnvelope active_envelope
bool proximity_hold_active            # C13 hold state
uint64 epoch                          # [seq] supervisor epoch
uint64 interruption                   # [seq] authorization interval (MotionAuthorization); a producer binds its commands to it
string session_id                     # active supervision session; empty when none
string mission_id                     # mission the active authorization is granted for; empty otherwise
string instance_id                    # supervisor process instance
StopEvidence stop_evidence            # latest loss of authority
string[] degraded_functions           # DEG-*: reason; class C, without effect on motion authority
bool latch_record_current             # the local latch record holds what this message states; false: storage_problem says why
string storage_problem
uint64 shutdown_request               # [1] 0: none; else the identity of the shutdown, equal for the same one and compared for equality only; ending the supervisor process is not a request to shut the hosts down
string shutdown_reason
