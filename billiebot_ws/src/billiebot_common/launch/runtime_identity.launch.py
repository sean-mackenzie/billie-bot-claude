"""Runtime identity publication (IF-ROS-26; SW §30.5; issue #98).

Resolves the configuration first (resolve_for_launch_with_snapshot, the common input contract) and then
starts host_monitor bound to exactly that snapshot: the effective directory, the configuration
identity overlay of the same resolution, and the identity of the complete snapshot (status included)
computed from this launch's in-memory resolution and passed inline. If resolution fails, no node
starts.

Under the non-physical execution contract (environment variable BILLIEBOT_NON_PHYSICAL set, as the E2
harness does) data_source PHYSICAL is refused before anything is resolved.

    ros2 launch billiebot_common runtime_identity.launch.py host_id:=jetson data_source:=PHYSICAL ...

host_id and data_source have no default and must be given. Every resolver input (config_root,
output_dir, host_role, accepted, override, site, pqr, firmware_identity) is a launch argument as in
config_demo.launch.py. This launch file starts no device driver and opens no device.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

import os

from billiebot_common.config.launch_support import INPUT_OPTIONS, parameter_files, resolve_for_launch_with_snapshot
from billiebot_common.runtime_identity.collector import DATA_SOURCES, HOST_RE, NON_PHYSICAL_ENV

NODE_ARGS = ("host_id", "data_source", "deployment_profile", "detector_model_file", "acoustic_model_file",
             "acoustic_class_map_file", "artifact_file")


def _setup(context):
    args = {n: LaunchConfiguration(n).perform(context) for n in NODE_ARGS}
    if not HOST_RE.match(args["host_id"]):
        raise RuntimeError("launch argument host_id must be given explicitly (1-64 characters [A-Za-z0-9_.-])")
    if args["data_source"] not in DATA_SOURCES:
        raise RuntimeError(f"launch argument data_source must be given explicitly as one of {DATA_SOURCES}")
    if args["data_source"] == "PHYSICAL" and os.environ.get(NON_PHYSICAL_ENV):
        raise RuntimeError(f"data_source PHYSICAL refused under the non-physical execution contract ({NON_PHYSICAL_ENV})")
    effective, snapshot = resolve_for_launch_with_snapshot(
        **{n: LaunchConfiguration(n).perform(context) for n in INPUT_OPTIONS})
    params = parameter_files(effective, "host_monitor") + [
        {**args, "effective_dir": str(effective), "snapshot_identity": snapshot}]
    return [Node(package="billiebot_common", executable="host_monitor", name="host_monitor", output="screen",
                 parameters=params, on_exit=Shutdown(reason="host_monitor exited"))]


def generate_launch_description():
    return LaunchDescription(
        [DeclareLaunchArgument(n, default_value="") for n in INPUT_OPTIONS + NODE_ARGS]
        + [OpaqueFunction(function=_setup)])
