"""Shared by the two driver launch files: resolve first, then start one driver bound to that snapshot."""

from __future__ import annotations

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from billiebot_common.config.launch_support import INPUT_OPTIONS, parameter_files, resolve_for_launch_with_snapshot
from billiebot_common.runtime_identity.collector import DATA_SOURCES, NON_PHYSICAL_ENV

from .driver_config import protected_frame_names

NODE_ARGS = ("data_source", "port", "endpoint_dir", "host_id")


def driver_launch(executable: str, frames: bool = False) -> LaunchDescription:
    def setup(context):
        args = {n: LaunchConfiguration(n).perform(context) for n in NODE_ARGS}
        if args["data_source"] not in DATA_SOURCES:
            raise RuntimeError(f"launch argument data_source must be given explicitly as one of {DATA_SOURCES}")
        if args["data_source"] == "PHYSICAL" and os.environ.get(NON_PHYSICAL_ENV):
            raise RuntimeError(f"data_source PHYSICAL refused under the non-physical execution contract ({NON_PHYSICAL_ENV})")
        if frames:
            share = Path(get_package_share_directory("billiebot_base"))
            args.update(protected_frame_names(share / "config" / "base_driver.yaml"))
        effective, snapshot = resolve_for_launch_with_snapshot(
            **{n: LaunchConfiguration(n).perform(context) for n in INPUT_OPTIONS})
        return [Node(package="billiebot_base", executable=executable, name=executable, output="screen",
                     parameters=parameter_files(effective, executable)
                     + [{**args, "effective_dir": str(effective), "snapshot_identity": snapshot}],
                     on_exit=Shutdown(reason=f"{executable} exited"))]

    return LaunchDescription([DeclareLaunchArgument(n, default_value="") for n in INPUT_OPTIONS + NODE_ARGS]
                             + [OpaqueFunction(function=setup)])
