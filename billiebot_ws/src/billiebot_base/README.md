# billiebot_base

The two Nano drivers (SW §13, §14; issues #71, #43, #72) and the arithmetic they share.

| Module | Content | ROS |
|---|---|---|
| `diff_drive.py` | Kinematics, curvature-preserving limits, per-cycle bound, integer targets (AN-01 to AN-03) | no |
| `encoder.py` | Encoder plausibility, reset and gap handling, wheel odometry with covariance (AN-05) | no |
| `motor_protocol.py`, `sensor_protocol.py` | The serial protocols of the Motor Nano and the Sensor Nano | no |
| `authorization.py` | The driver's own check of the motion lease and the authorized command | no |
| `motor_driver_core.py`, `sensor_stream.py` | Driver state machines | no |
| `driver_config.py` | Verified configuration snapshot, qualification prerequisites for motion | no |
| `serial_port.py` | The only place a device is opened | no |
| `motor_nano_driver.py`, `sensor_nano_driver.py` | The nodes | yes |

## Starting a driver

```bash
ros2 launch billiebot_base motor_nano_driver.launch.py  data_source:=MOCK port:=<pty> endpoint_dir:=<simulator run dir>
ros2 launch billiebot_base sensor_nano_driver.launch.py data_source:=MOCK port:=<pty> endpoint_dir:=<simulator run dir>
```

The launch resolves the configuration first and binds the node to that snapshot; `data_source` has no
default. **No physical device can be opened**: with `data_source:=PHYSICAL` the driver runs, opens
nothing and reports that no physical deployment profile is established (#97, INC-6). A simulator
endpoint is accepted only under the non-physical execution contract (`BILLIEBOT_NON_PHYSICAL`), and only
if it is the live simulator's own pseudoterminal.

With the repository's configuration the Motor Nano driver verifies the device, polls the encoders and
stays `INHIBITED`: the signs are unverified, no safety timing or envelope is established, and no
physical qualification record exists. `/base/status` and `/system/node_status` list each reason.

## What permits a non-zero wheel target

All of these, evaluated again immediately before each `m` request: verified role; established limits;
accepted motor and encoder signs; a valid qualification record with both wheels' direction evidence that
matches the firmware, the motion-relevant configuration and the calibration record; a valid lease; a fresh
command issued under it; one publisher on each topic. When any of them ends, `m 0 0` is the next request.

**Contract for the supervisor (INC-4).** A lease with motion authority is honoured only in an epoch in which
this driver has already received a lease *without* it (source `NONE` or validity 0). The supervisor starts
each epoch that way and leaves it only on an operator request, so a driver that restarts, or sees a new
supervisor, never resumes on a grant that was already running. Equal or lower lease sequences never
extend validity, and any loss of authority discards the held command.

## Values

r, b, N, signs, firmware constants, safety timing and envelopes come from the resolver
(`billiebot_common/config/parameter_registry.yaml`). `config/base_driver.yaml` is a CAD-protected copy of
the nominal geometry and the owner of the four frame and joint names; the launch reads only the names.
Driver settings (cycle, boot wait, reply deadline, monitors, covariance coefficients) are named constants in the
modules, provisional as SW §26.7 marks them.

## What the drivers do not do

- An encoder sample that is implausible, torn or taken across a reset is not integrated; the next consistent
  sample is a new baseline and the discontinuity stays flagged. Motion between the two is missing from `/odom`.
  Without an established wheel-speed limit no sample can be judged, and neither `/odom` nor `/joint_states` is
  published.
- Host signs map direction only. The firmware loop closes on its own counts, so a motor sign that differs from
  the encoder sign of the same wheel describes a loop with positive feedback: such a record blocks motion.
- The Sensor Nano driver publishes raw counts. Voltage, plausible rates and frozen values are for the battery
  monitor (INC-5). A Sensor Nano whose IMU failed at power-up sends only `B`, `P` and `S`, which is one type
  short of role verification (SW §14.3): it is reported as `FLT-ROLE-SENSOR`, without battery data.
- `no_motion_suspected` and `motion_while_inhibited` are indications; latching a fault is INC-4 (#73).

Tests: `test/` (E1, no device) and `billiebot_tests/e2/test_e2_{motor,sensor}_nano_driver.py` (E2, installed nodes
against the simulators).
