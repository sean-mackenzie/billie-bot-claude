# IF-ROS-01 /motion/nav_command_context: what the unstamped geometry_msgs/Twist on /motion/cmd_nav belongs to
# (OD-INC4-01). The Twist stays the standard Nav2 type; this companion message is the producer's statement
# that the velocity pipeline (controller, smoother, collision monitor) was quiet or restarted for the named
# mission and authorization interval, and that its output from output_valid_from on was computed inside it.
# Producer: the navigation integration (INC-11, INC-12). No producer exists yet, and without a current,
# matching context the arbiter uses no navigation command at all.
std_msgs/Header header                # publication time

string host                           # producing host; its clock is that of output_valid_from
string instance_id                    # producing process instance
string mission_id
uint64 lease_epoch                    # [seq] supervisor epoch
uint64 interruption                   # [seq] authorization interval of that epoch
bool output_bound                     # false: the pipeline's output belongs to no mission or interval
builtin_interfaces/Time output_valid_from   # earliest publication time of a Twist of this interval; meaningful only when output_bound
