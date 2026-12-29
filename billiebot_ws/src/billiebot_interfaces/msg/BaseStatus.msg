# IF-ROS-05 /base/status: Motor Nano driver state and measured motion (SW §11.4, §13.4, §13.9).
# Producer: motor_nano_driver. header.stamp = encoder sample time of the latest accepted sample.
# Wheel arrays are [left, right]. NaN marks a value that is not available; it is never zero.
std_msgs/Header header

string instance_id                    # driver process instance; a new one at every start
uint64 status_sequence                # [seq] increases with every status of an instance, whatever the encoders do

uint8 STATE_CLOSED=0
uint8 STATE_BOOT_WAIT=1
uint8 STATE_VERIFYING=2
uint8 STATE_INHIBITED=3
uint8 STATE_ACTIVE=4
uint8 STATE_FAULT_COMM=5
uint8 STATE_FAULT_RESET=6
uint8 STATE_FAULT_ROLE=7
uint8 driver_state                    # [enum] STATE_*
string[] reasons                      # why the driver is inhibited or faulted (for example missing PQR sign qualification)

RoleVerification role_verification

uint8 FIRMWARE_IDENTITY_NOT_ESTABLISHED=0
uint8 FIRMWARE_IDENTITY_ESTABLISHED=1
uint8 firmware_identity_status        # [enum] FIRMWARE_IDENTITY_*
string firmware_identity              # value when established (administrative, from the deployment record)

uint8 MOTOR_POWER_NOT_SENSED=0        # no motor-power feedback exists (HF-18); the only value
uint8 motor_power                     # [enum] MOTOR_POWER_*

bool lease_valid                      # a valid lease is held
uint64 lease_epoch                    # [seq] epoch of the held lease; meaningful only when lease_valid
uint64 lease_sequence                 # [seq] sequence of the held lease; meaningful only when lease_valid

bool command_accepted                 # a fresh authorized command passed the driver checks
bool command_sent                     # an m command was sent in the latest cycle
bool command_acknowledged             # firmware replied OK to the last m (parse acknowledgement only)
int32[2] target_cpf                   # [count/frame] wheel targets sent; meaningful only when command_sent
float64[2] target_wheel_speed         # [m/s] wheel targets sent; NaN when command_sent is false
bool below_min_effective              # a non-zero target was below the minimum effective target
bool scaled                           # targets were scaled to the wheel-speed limit

bool measured_valid                   # encoder-derived values below are valid
float64[2] measured_cpf               # [count/frame] measured encoder deltas; NaN when not valid
float64[2] measured_wheel_speed       # [m/s] measured wheel speeds; NaN when not valid (never reported as zero)
float64[2] tracking_error             # [m/s] filtered target minus measured; NaN when not valid

float64 last_ack_age                  # [s] age of the last firmware acknowledgement; NaN when none received
uint32 reply_timeouts                 # [count]
uint32 malformed_replies              # [count]
uint32 rejected_samples               # [count] encoder samples rejected as implausible
uint32 resets_detected                # [count] Motor Nano resets detected

bool no_motion_suspected              # commanded and acknowledged, no measured motion (P-MOB-18)
bool motion_while_inhibited           # measured motion with zero target (P-MOB-18)
bool odometry_discontinuity           # odometry continuity broken (reset or rejected samples)

# Motion-consistency faults per wheel [left, right] (P-MOB-18, P-SAF-04). The driver inhibits itself on each of
# them. The counters show an event that began and ended between two received messages.
bool[2] no_motion                     # FLT-BASE-NOMOTION
bool[2] tracking_fault                # FLT-BASE-TRACK
bool[2] uncommanded_motion            # FLT-BASE-UNCMD
uint32 no_motion_events               # [count] since the process started
uint32 tracking_events                # [count]
uint32 uncommanded_events             # [count]
uint32 publisher_conflicts            # [count] a second publisher seen on IF-ROS-03 or IF-ROS-04

uint8 ZERO_NOT_ISSUED=0
uint8 ZERO_ISSUED=1                   # written in full; no usable reply
uint8 ZERO_EXECUTED=2                 # a reply proves that some zero was executed after every other command
uint8 ZERO_ACKNOWLEDGED=3             # an `OK` attributable to this zero
uint8 zero_command                    # [enum] ZERO_* the zero due since authority was last lost
float64 measurement_age               # [s] age of the latest accepted encoder sample; NaN before the first
