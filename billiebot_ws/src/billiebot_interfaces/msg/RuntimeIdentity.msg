# IF-ROS-26 /system/runtime_identity: identity record of one host (SW §30.5; V2-DEP-004, -005).
# Producer: host_monitor, one per host, latched. header.stamp = start-up time.
std_msgs/Header header

string host
DataSource data_source
InterfaceVersion interface_version    # interface version compiled into this host

IdentityElement repository_commit
IdentityElement repository_tag
IdentityElement source_tree_state     # clean or modified
IdentityElement deployment_profile
IdentityElement cad_baseline
IdentityElement motor_nano_firmware
IdentityElement sensor_nano_firmware
IdentityElement configuration_identity          # full effective configuration identity
IdentityElement shared_configuration_identity   # cross-host shared part
IdentityElement motion_configuration_identity   # motion-relevant part named by the PQR
IdentityElement calibration_identity
IdentityElement override_status       # value: none, or active with author, reason and expiry
IdentityElement detector_model
IdentityElement acoustic_model
IdentityElement acoustic_class_map
IdentityElement map_identity
IdentityElement host_software         # operating system, ROS distribution, key library versions
IdentityElement system_time

QualificationStatus qualification     # PQR identifier, version and match
