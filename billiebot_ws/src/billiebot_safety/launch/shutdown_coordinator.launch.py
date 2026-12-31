"""shutdown_coordinator, bound to the configuration snapshot this launch resolves.

    ros2 launch billiebot_safety shutdown_coordinator.launch.py data_source:=MOCK host_id:=jetson state_dir:=<dir> ...

No default state directory: how far a shutdown has come is kept there. It acts only on a shutdown request of the supervisor and only through the services of the step owners; it stops no host itself.
"""

from billiebot_safety.launch_support import safety_launch


def generate_launch_description():
    return safety_launch("shutdown_coordinator", ("state_dir",))
