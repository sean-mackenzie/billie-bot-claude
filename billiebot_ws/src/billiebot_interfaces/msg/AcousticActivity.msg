# IF-ROS-34 /perception/audio/activity: one summary per analysis window (SW §11.4, §20).
# Producer: acoustic_monitor. header.stamp = window end.
std_msgs/Header header

builtin_interfaces/Time window_start
builtin_interfaces/Time window_end
bool valid                            # capture healthy and window analysed
float64 relative_level                # [dBFS] relative level; NaN when not valid
float64 class_set_score               # [1] dog-vocalization class-set score; NaN when not evaluated
float64 context_score                 # [1] NaN when not evaluated
bool clipped
bool overrun
bool gated                            # energy gate suppressed inference (scores NaN)
