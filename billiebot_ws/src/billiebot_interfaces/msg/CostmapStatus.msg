# IF-ROS-23 (extension) /navigation/costmap_status: whether both costmaps are current (OD-INC4-01, condition
# C11). A fresh scan or a live node says nothing about it. Producer: navigation integration (INC-11), from
# the costmaps' own state. Ages are those at header.stamp.
std_msgs/Header header                # publication time

string host
string instance_id
bool local_current                    # every layer of the local costmap is current
float64 local_update_age              # [s] age of the local costmap's last update; NaN when never updated
bool global_current
float64 global_update_age             # [s] NaN when never updated
