"""sensor_nano_driver, bound to the configuration snapshot this launch resolves.

Arguments and restrictions as in motor_nano_driver.launch.py. Receive only; publishes raw measurements
and status, no voltage and no policy.
"""

from billiebot_base.launch_support import driver_launch


def generate_launch_description():
    return driver_launch("sensor_nano_driver")
