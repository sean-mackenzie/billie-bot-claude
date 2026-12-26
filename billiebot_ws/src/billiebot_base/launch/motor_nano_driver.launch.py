"""motor_nano_driver, bound to the configuration snapshot this launch resolves.

    ros2 launch billiebot_base motor_nano_driver.launch.py data_source:=MOCK port:=<pty> endpoint_dir:=<run dir> ...

data_source has no default. Only a simulator endpoint can be opened today (billiebot_base/serial_port.py):
with data_source PHYSICAL the driver starts, opens nothing and reports why. Every resolver input
(config_root, output_dir, host_role, accepted, override, site, pqr, firmware_identity) is an argument.
"""

from billiebot_base.launch_support import driver_launch


def generate_launch_description():
    return driver_launch("motor_nano_driver", frames=True)
