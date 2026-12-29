# IF-ROS-02 /motion/cmd_manual: one manual velocity command, bound to the authorization it was formed
# under (OD-INC4-01; SW §23.3, §25.3). Replaces geometry_msgs/TwistStamped, which names neither a session
# nor an authorization interval. Producer: operator_gateway (INC-10). header.stamp = the time the operator's
# input reached the producer; frame base_link.
#
# (session_id, lease_epoch, interruption) are copied from the SafetyStatus the operator's input was formed
# under, never filled in at publication from a newer one. The arbiter refuses a command whose interval is not
# the one in force, whenever it arrives.
std_msgs/Header header

string session_id
uint64 lease_epoch                    # [seq] supervisor epoch
uint64 interruption                   # [seq] authorization interval of that epoch (MotionAuthorization)
float64 linear_velocity               # [m/s]
float64 angular_velocity              # [rad/s]
