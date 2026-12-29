# IF-ROS-28 (extension) /localization/context: the localization prerequisites of SW §16.8 that no standard
# message carries (OD-INC4-01, condition C10). Producer: localization integration and operator_gateway
# (INC-10, INC-11). Pose age, covariance, transform and EKF age are not repeated here: the supervisor
# evaluates them from /amcl_pose, /tf and /odometry/filtered.
std_msgs/Header header                # publication time

string host
string instance_id
bool map_loaded
string map_identity                   # identity of the loaded map; empty unless map_loaded
bool initial_pose_confirmed           # the operator supplied or confirmed the initial pose
string confirmed_session_id           # supervision session of that confirmation
