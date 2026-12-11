"""Demonstration of launch-time configuration resolution (INC-1; SW §26.4). Starts only the
harmless config_probe node, and only after the resolver has succeeded.

    ros2 launch billiebot_common config_demo.launch.py config_root:=/repo output_dir:=/tmp/bb-config
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node

from billiebot_common.config.launch_support import parameter_files, resolve_for_launch


def _setup(context):
    arg = lambda name: LaunchConfiguration(name).perform(context) or None  # noqa: E731
    effective = resolve_for_launch(config_root=arg("config_root"), output_dir=arg("output_dir"),
                                   host_role=arg("host_role") or "development", site=arg("site"))
    nominal = Path(get_package_share_directory("billiebot_common")) / "config" / "config_probe.yaml"
    params = parameter_files(effective, "config_probe", [nominal])
    if arg("report_file"):
        params.append({"report_file": arg("report_file")})
    return [Node(package="billiebot_common", executable="config_probe", name="config_probe",
                 output="screen", parameters=params)]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("config_root", default_value=EnvironmentVariable("BILLIEBOT_CONFIG_ROOT", default_value="")),
        DeclareLaunchArgument("output_dir", default_value=EnvironmentVariable("BILLIEBOT_RUNTIME_DIR", default_value="")),
        DeclareLaunchArgument("host_role", default_value="development"),
        DeclareLaunchArgument("site", default_value=EnvironmentVariable("BILLIEBOT_SITE_CONFIG", default_value="")),
        DeclareLaunchArgument("report_file", default_value=""),
        OpaqueFunction(function=_setup),
    ])
