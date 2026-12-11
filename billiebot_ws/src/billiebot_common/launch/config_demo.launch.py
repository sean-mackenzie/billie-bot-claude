"""Demonstration of launch-time configuration resolution (INC-1; SW §26.4). Starts only the
harmless config_probe node, and only after the resolver has succeeded. It touches no device.

    ros2 launch billiebot_common config_demo.launch.py config_root:=/repo output_dir:=/tmp/bb-config

Every resolver input of the command line is a launch argument of the same name (config_root,
output_dir, host_role, accepted, override, site, pqr, firmware_identity). An empty argument means
"not given": the documented environment default or default file applies, exactly as for
`resolve_config`; `none` states that an optional input is absent.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from billiebot_common.config.launch_support import INPUT_OPTIONS, parameter_files, resolve_for_launch


def _setup(context):
    effective = resolve_for_launch(**{n: LaunchConfiguration(n).perform(context) for n in INPUT_OPTIONS})
    nominal = Path(get_package_share_directory("billiebot_common")) / "config" / "config_probe.yaml"
    params = parameter_files(effective, "config_probe", [nominal])
    report = LaunchConfiguration("report_file").perform(context)
    if report:
        params.append({"report_file": report})
    return [Node(package="billiebot_common", executable="config_probe", name="config_probe",
                 output="screen", parameters=params)]


def generate_launch_description():
    return LaunchDescription(
        [DeclareLaunchArgument(n, default_value="") for n in INPUT_OPTIONS]
        + [DeclareLaunchArgument("report_file", default_value=""), OpaqueFunction(function=_setup)])
