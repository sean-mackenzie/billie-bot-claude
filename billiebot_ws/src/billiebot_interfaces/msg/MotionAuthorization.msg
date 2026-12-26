# IF-ROS-04 /safety/motion_authorization: time-limited motion lease (SW §11.4, §23.3).
# Producer: safety_supervisor. header.stamp = issue time; receivers time validity from their own
# monotonic receipt time and keep only the newest sequence of the current epoch.
std_msgs/Header header

uint64 epoch                          # [seq] changes at every supervisor start
uint64 sequence                       # [seq] strictly increasing within an epoch
# Authorization interval within the epoch. It increases whenever authority ended, a hold began or a hold ended,
# also when no message of that instant is delivered: every later message still shows it. A receiver that finds
# it changed discards every command and every earlier lease as a basis for commands (OD-INC4-01).
uint64 interruption                   # [seq] never decreases within an epoch
MotionSource source                   # selected source; NONE together with zero validity revokes
float64 validity_duration             # [s] validity from receipt; 0.0 is an explicit revocation (SW §23.3)
MotionEnvelope envelope               # active envelope; arbiter and driver clamp to it
string session_id                     # supervision session; empty only when no session applies (revocation)
string mission_id                     # mission the navigation source is granted for; empty for MANUAL and revocation
