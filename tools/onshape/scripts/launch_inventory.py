#!/usr/bin/env python3
"""List the ROS nodes a launch file WOULD start, without starting anything.

Walks the launch description the way `ros2 launch` does (includes, groups, argument
declarations, conditions) but records Node / ExecuteProcess actions instead of executing them.
Used by ros_verify_candidate.sh to prove that the current hardware profile does not launch NoIR
nodes by default and that `use_noir:=true` still does (legacy opt-in).

Usage (inside a sourced ROS 2 workspace):
    launch_inventory.py <package> <launch file> [name:=value ...]
Prints one `package/executable` per line.
"""

import sys

from launch import LaunchContext, LaunchDescription
from launch.actions import ExecuteProcess, IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.utilities import normalize_to_list_of_substitutions, perform_substitutions
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def _text(ctx, value):
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    return perform_substitutions(ctx, normalize_to_list_of_substitutions(value))


def walk(entity, ctx, out):
    condition = getattr(entity, 'condition', None)
    if condition is not None and not condition.evaluate(ctx):
        return
    if isinstance(entity, Node):
        out.append(f'{_text(ctx, entity.node_package)}/{_text(ctx, entity.node_executable)}')
        return
    if isinstance(entity, ExecuteProcess):
        out.append('process:' + ' '.join(_text(ctx, c) for c in entity.cmd))
        return
    if isinstance(entity, TimerAction):
        for action in entity.actions:
            walk(action, ctx, out)
        return
    try:
        sub = entity.visit(ctx)
    except Exception as exc:  # noqa: BLE001 - e.g. an included package that is not installed
        if isinstance(entity, IncludeLaunchDescription):
            out.append(f'unresolved-include:{type(exc).__name__}: {exc}')
            return
        raise
    for child in sub or []:
        walk(child, ctx, out)


def main():
    package, launch_file, *args = sys.argv[1:]
    ctx = LaunchContext()
    for arg in args:
        key, value = arg.split(':=', 1)
        ctx.launch_configurations[key] = value
    path = os.path.join(get_package_share_directory(package), 'launch', launch_file)
    include = IncludeLaunchDescription(PythonLaunchDescriptionSource(path))
    out = []
    walk(LaunchDescription([include]), ctx, out)
    for line in sorted(set(out)):
        print(line)


if __name__ == '__main__':
    main()
