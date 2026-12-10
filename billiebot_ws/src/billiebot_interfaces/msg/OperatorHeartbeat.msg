# IF-ROS-21 /operator/heartbeat: workstation connectivity only, not attention (SW §25.4).
# Producer: operator_gateway. header.stamp = gateway receipt time of the workstation heartbeat.
std_msgs/Header header

string session_id
uint64 heartbeat_sequence             # [seq]
float64 round_trip_time               # [s] measured workstation round trip; NaN when not measured
