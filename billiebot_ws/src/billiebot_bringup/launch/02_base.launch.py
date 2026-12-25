"""Rung 02 (legacy ladder): robot_state_publisher. NO base driver is started here.

The V1 base_bridge that this file used to start, with its `mock` serial and its TF broadcaster, was
retired in INC-3 (issue #71). Its replacement, motor_nano_driver, is not started from the legacy
launch chain: it needs a resolved configuration and an explicit data source, and executes only the
command authorized under a lease of the safety supervisor (INC-4). Start it on its own:

    ros2 launch billiebot_base motor_nano_driver.launch.py ...

So /odom, /joint_states, /battery_state and /e_stop are absent below this launch file, with `mock`
or without, and nothing it starts can move the robot. `mock` and `publish_tf` are still declared
because the including launch files (some of them CAD-protected) pass them; they have no effect.
"""

import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

NOTICE = ('02_base: no base driver is started (base_bridge was retired in INC-3). /odom and /joint_states come '
          'from billiebot_base motor_nano_driver.launch.py, which must be started explicitly.')


def generate_launch_description():
    desc_launch = os.path.join(
        get_package_share_directory('billiebot_description'), 'launch', 'description.launch.py'
    )
    return LaunchDescription([
        DeclareLaunchArgument('mock', default_value='false', description='no effect (see above)'),
        DeclareLaunchArgument('publish_tf', default_value='false', description='no effect (see above)'),
        LogInfo(msg=NOTICE),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(desc_launch)),
    ])
