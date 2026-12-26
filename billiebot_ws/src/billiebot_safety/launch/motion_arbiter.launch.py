"""motion_arbiter, bound to the configuration snapshot this launch resolves; no default data source or host.

    ros2 launch billiebot_safety motion_arbiter.launch.py data_source:=MOCK host_id:=jetson ...
"""

from billiebot_safety.launch_support import safety_launch


def generate_launch_description():
    return safety_launch("motion_arbiter")
