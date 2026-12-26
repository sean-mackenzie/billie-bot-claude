"""safety_supervisor, bound to the configuration snapshot this launch resolves.

    ros2 launch billiebot_safety safety_supervisor.launch.py data_source:=MOCK host_id:=jetson peer_host_id:=pi state_dir:=<dir> ...

No default data source, host or state directory. With the repository configuration no motion can be authorized.
"""

from billiebot_safety.launch_support import safety_launch


def generate_launch_description():
    return safety_launch("safety_supervisor", ("peer_host_id", "state_dir"))
