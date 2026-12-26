# IF-ROS-23 /system/node_status: per-node state and the configuration it loaded (SW §11.4).
# Producer: every operational node. header.stamp = publication time.
std_msgs/Header header

string node_name
string host                           # host identifier, equal to RuntimeIdentity.host; empty: not given
string instance_id                    # process instance; a new one at every start
uint8 STATE_STARTING=0
uint8 STATE_READY=1
uint8 STATE_DEGRADED=2
uint8 STATE_FAULT=3
uint8 STATE_UNAVAILABLE=4
uint8 state                           # [enum] STATE_*
string[] reasons

bool configuration_loaded             # false: identities below are not meaningful
string configuration_identity         # identity of the effective configuration loaded (V2-CFG-004)
string motion_configuration_identity  # motion-relevant identity loaded
DataSource data_source
string software_version
