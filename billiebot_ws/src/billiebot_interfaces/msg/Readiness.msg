# IF-ROS-25 /system/readiness: readiness per capability with blocking reasons (SW §11.4, §29.1).
# Producer: safety_supervisor. header.stamp = evaluation time.
std_msgs/Header header

CapabilityReadiness[] capabilities
