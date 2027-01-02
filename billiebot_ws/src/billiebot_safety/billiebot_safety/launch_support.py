"""Resolve the configuration, then start one node of this package bound to that snapshot."""

from __future__ import annotations

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from billiebot_common.config.launch_support import INPUT_OPTIONS, parameter_files, resolve_for_launch_with_snapshot
from billiebot_common.runtime_identity.collector import DATA_SOURCES, HOST_RE, NON_PHYSICAL_ENV


def safety_launch(executable: str, arguments: tuple[str, ...] = ()) -> LaunchDescription:
    names = ("data_source", "host_id", *arguments)

    def setup(context):
        args = {n: LaunchConfiguration(n).perform(context) for n in names}
        if args["data_source"] not in DATA_SOURCES:
            raise RuntimeError(f"launch argument data_source must be given explicitly as one of {DATA_SOURCES}")
        if args["data_source"] == "PHYSICAL" and os.environ.get(NON_PHYSICAL_ENV):
            raise RuntimeError(f"data_source PHYSICAL refused under the non-physical execution contract ({NON_PHYSICAL_ENV})")
        if not HOST_RE.match(args["host_id"]):
            raise RuntimeError("launch argument host_id must be given explicitly (1-64 characters [A-Za-z0-9_.-])")
        if "state_dir" in args and not os.path.isabs(args["state_dir"]):
            raise RuntimeError("launch argument state_dir must be given explicitly as an absolute path: latched faults and the progress of a shutdown are kept there")
        effective, snapshot = resolve_for_launch_with_snapshot(**{n: LaunchConfiguration(n).perform(context) for n in INPUT_OPTIONS})
        return [Node(package="billiebot_safety", executable=executable, name=executable, output="screen",
                     parameters=parameter_files(effective, executable) + [{**args, "effective_dir": str(effective), "snapshot_identity": snapshot}],
                     on_exit=Shutdown(reason=f"{executable} exited"))]

    return LaunchDescription([DeclareLaunchArgument(n, default_value="") for n in (*INPUT_OPTIONS, *names)] + [OpaqueFunction(function=setup)])
