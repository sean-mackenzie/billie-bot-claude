"""Shared launch pieces for the four Sensor Nano bench launch files.

The launch files keep their arguments and recorded-topic contracts, which the analyzers and the test plan
rely on, but refuse to run until acquisition is rebuilt on sensor_nano_driver (acquisition_retired_action).

No rclpy here: this module is imported at launch-description construction time, alongside
`launch`/`launch_ros`, exactly like the launch files themselves.
"""

from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

ACQUISITION_RETIRED = (
    'this bench launch no longer acquires data: sensor_nano_bridge was retired in INC-3 and the Sensor Nano '
    'belongs to billiebot_base sensor_nano_driver; acquisition launches return with the commissioning '
    'profile (INC-6). Nothing was started and no port was opened.')

#: Launch arguments every Sensor Nano bench launch file accepts, on top of
#: `declare_common_bench_args()`. Empty defaults mean "take it from the config file".
SENSOR_NANO_ARGS = (
    ('sensor_port', '', 'serial device for the Sensor Nano; prefer a stable '
                         '/dev/serial/by-path/... entry over /dev/ttyUSB0 (BLK-09)'),
    ('baudrate', '', 'Sensor Nano serial baud rate (firmware default 115200)'),
    ('battery_divider_ratio', '', 'V_BAT / V_A0 of the installed divider; measure it, do '
                                   'not tune it to make a run pass'),
    ('adc_reference_voltage', '', 'measured Nano 5 V / AVcc rail, in volts'),
    ('orientation_frame_convention', '', "'bno055_native' (default) or 'nwu_to_enu'"),
    ('imu_frame_id', '', 'frame_id stamped on /imu/data'),
    ('publish_battery', 'true', 'publish /battery_state and /bench/battery/adc'),
    ('publish_magnetometer', 'true', 'publish /imu/mag when the firmware sends M records'),
)


def declare_sensor_nano_args() -> list:
    return [
        DeclareLaunchArgument(name, default_value=default, description=description)
        for name, default, description in SENSOR_NANO_ARGS
    ]


def acquisition_retired_action() -> OpaqueFunction:
    """Refuses the launch before it starts anything. The bench bridge that owned the Sensor Nano's port was
    retired in INC-3: sensor_nano_driver is the device's only owner (V2-MOB-006, V2-DEP-010), and it
    opens a physical port only under a physical deployment profile. The characterization launches that
    record its topics are INC-6 work (SW §14.8); the analyzers still read existing recordings."""

    def _refuse(context, *args, **kwargs):
        raise RuntimeError(ACQUISITION_RETIRED)

    return OpaqueFunction(function=_refuse)


def ground_truth_marker_action() -> Node:
    """Operator segment marking, reused verbatim from the existing bench suite. The IMU
    tests depend on it: without `mark <label>` lines the commanded-rotation gate has no
    evidence to score and fails."""
    from launch.substitutions import PathJoinSubstitution

    return Node(
        package='billiebot_sensor_tests',
        executable='ground_truth_marker_node',
        name='ground_truth_marker_node',
        parameters=[{
            'output_csv': PathJoinSubstitution(
                [LaunchConfiguration('results_dir'), 'exports', 'ground_truth_segments.csv']
            ),
        }],
        output='screen',
    )
