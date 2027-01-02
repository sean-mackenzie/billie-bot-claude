"""battery_monitor, bound to the configuration snapshot this launch resolves.

    ros2 launch billiebot_safety battery_monitor.launch.py data_source:=MOCK host_id:=jetson state_dir:=<dir> ...

No default data source, host or state directory. With the repository configuration the conversion is nominal and the policy is
unresolved: voltage and validity are reported, protection and operational motion are not available.
"""

from billiebot_safety.launch_support import safety_launch


def generate_launch_description():
    return safety_launch("battery_monitor", ("state_dir",))
