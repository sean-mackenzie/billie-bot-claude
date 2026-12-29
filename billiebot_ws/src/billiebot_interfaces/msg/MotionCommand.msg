# IF-ROS-03 /motion/cmd_authorized: the only command the motor driver executes (SW §11.4, §23.3).
# Producer: motion_arbiter (sole publisher). header.stamp = arbiter output time; frame base_link.
std_msgs/Header header

float64 linear_velocity               # [m/s] body linear velocity after envelope clamping
float64 angular_velocity              # [rad/s] body angular velocity after envelope clamping
MotionSource source                   # source of the lease the command was issued under, also for a zero; NONE without a lease

bool lease_present                    # false: no valid lease; command is zero; lease fields are not meaningful
uint64 lease_epoch                    # [seq] supervisor epoch of the lease the command was issued under
uint64 lease_sequence                 # [seq] lease sequence the command was issued under
MotionEnvelope envelope_applied       # envelope used for clamping
bool scaled                           # true when the wheel-speed limit scaled (v, w) together (AN-03)

bool input_present                    # false: no source input (zero output); input_stamp and input_age are not meaningful
builtin_interfaces/Time input_stamp   # stamp of the originating input
float64 input_age                     # [s] age of the originating input at output time; NaN when input_present is false
