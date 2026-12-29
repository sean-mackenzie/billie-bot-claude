# billiebot_sim — device simulators (test equipment)

Simulators of the two microcontroller serial interfaces, for the E1 (offline) and E2 (mocked
integration) environments of SW §31.2 (#102, ICP INC-2, ID-INC2-01 to -03). This package is **test
equipment**: it is not deployed to the robot, it publishes no ROS topic, and nothing in it is a
measurement, a calibration or a qualification. Every output it produces carries data source
**MOCK** (SW Figure SW-36). Results obtained with it never establish physical behaviour (SW §31.2,
§32.8).

| Module | Purpose |
|---|---|
| `motor_nano/firmware.py` | Faithful model of the committed RevB `ROSArduinoBridge` firmware: parser, commands, PID, auto-stop |
| `motor_nano/wheel.py` | Synthetic deterministic wheel response that closes the PID loop (not a motor model) |
| `motor_nano/device.py` | Motor Nano device: boot and reset, line pacing, faults, controller-output and encoder views |
| `sensor_nano/framing.py` | CRC-16/CCITT-FALSE, record framing, `dtostrf` formatting |
| `sensor_nano/sources.py` | Synthetic measurement sources (raw register values and ADC counts) |
| `sensor_nano/firmware.py` | Faithful model of `sensor_nano.ino`: `setup()`, the `loop()` scheduler, record formation, re-initialization |
| `sensor_nano/device.py` | Sensor Nano device: boot and reset, faults that separate transport loss from sample failure |
| `device.py`, `clock.py` | Shared device lifecycle on a controllable simulation clock (E1) |
| `faults.py`, `events.py`, `scenario.py` | Fault scheduling, event history, scenario definition and identity |
| `transport/pty.py`, `serve.py` | Linux PTY transport and the `device_simulator` process (E2) |
| `isolation.py` | Fail-closed validation of simulator endpoints (the implementation is `billiebot_common.serial_endpoint`, shared with the drivers) |
| `observation.py` | Boundary for later synthetic observation sources (minimal) |

## Behaviour reproduced, and what is not

The authority is the committed firmware (`firmware/motor_nano/RevB/ROSArduinoBridge/`,
`firmware/sensor_nano/sensor_nano.ino`) and SW §12.3, §12.4 and §13.6. The module docstrings list
exactly what is reproduced; the main points:

- **Motor Nano.** 57600 baud; commands are terminated by CR only (LF becomes the next command
  letter); `b`, `e`, `r`, `m`, `o`, `u` with their exact replies; `Invalid Command` for unknown
  letters, `s`/`t` and an empty line; extra fields appended to `argv2`; 16-bit `atoi`; signed 32-bit
  counts; the 33 ms PID frame (first frame at millis 34) with default gains 20/12/0/50, C truncating
  division (so a −2 count error gives no output), integer widths, saturation with integral freeze;
  auto-stop after more than 500 ms without `m`/`o`, which zeroes the drive but keeps the targets and
  PID state (unlike `m 0 0`); the auto-stop window of 0–499 ms after a reset; the 64-byte receive
  buffer; `p` blocking the loop.
- **Sensor Nano.** 115200 baud, device to host only; records I 50 Hz, M 10 Hz, B 5 Hz, P 2 Hz,
  S 1 Hz; one shared uint32 sequence counter and uint32 microsecond time stamps; the boot `S` record
  with sequence 0; the unframed CRC self-check line; sample failures that consume no sequence
  number; the bounded re-initialization (25 failures, 5 s cool-down, 20 attempts) that blocks every
  record; the `read8()` bug that reports fusion mode 61 when the BNO055 does not answer.
- **Undefined behaviour** in the firmware (argument overflow, `atoi` overflow, a short `u`, Ko = 0,
  signed overflow) is reproduced as the documented model choice and recorded as an
  `UNDEFINED_BEHAVIOUR` event, never silently.
- **Generic pin commands** `a`, `d`, `c`, `w`, `x`, `p` reply as the firmware does but have **no
  simulated physical side effect** (on the robot `x`/`w` on D3/D9/D10/D11 drive the L298N, HF-01).
  Each is recorded as an `UNMODELED_SIDE_EFFECT` event (`MotorNanoDevice.unmodeled_commands`) so a
  test can assert that a host never sends one. No identity command is invented: the firmware has
  none (SW §12.3, HF-18).
- **Synthetic, unmeasured values.** Boot silence after a reset (default 1000 ms; the installed
  Nano's value is SC-02, #45, not measured), the wheel model, the Sensor Nano `setup()` duration
  and loop period, and every measurement value. They are labelled `SYNTHETIC` where they are defined.

## Faults

Faults are declared in a scenario and scheduled by an explicit trigger (`at_us`, `at_command`,
`at_frame`, `at_record`) with an optional clear (`count`, `duration_us`). Each activation,
application and clear is recorded with the simulation time. A device accepts only the triggers it
counts (Motor Nano: `at_us`, `at_command`, `at_frame`, `at_moving_frame`, `after_reset_us`, `after_no_reply_us`; Sensor Nano: `at_us`, `at_record`; both: `at_signal`, the n-th SIGUSR1 to the simulator process, for E2) and only the
clears that a fault supports; anything else is refused when the scenario loads, never ignored.
`count` clears faults applied per event (replies, frames, records); a state fault clears only by
`duration_us`. `wrong_role` is a persistent device substitution (another device answers on the
port) and has no clear. Fault time is the simulation clock, also for records stamped ahead of it.
A reset fault's boot duration is the one of the specification applied at that reset; with `params: {request: "e"}` it waits, once
triggered, for the next command of that text, and cuts off the reply to it, which takes longer than the 1 ms in between if the counts have three digits. `after_reset_us` counts from the latest reset by a fault, for what
is to happen at a known time after a reset whose own time is not known in advance; `after_no_reply_us` likewise from the latest reply that
`no_reply` kept back, which is when a driver begins to give the controller up. Random choices (which byte to corrupt)
use the scenario seed only, so a scenario replays identically. `no_reply` can be limited to one command text
(`params: {request: "m 0 0"}`). Every Motor Nano reply event names the command that caused it (`command`, `request`): the
simulator's record, which is not on the wire. With `trace_frames` a served Motor Nano writes every PID frame (time, targets, outputs,
speed input, counts) to `frames.jsonl` at its exit.

| Device | Faults |
|---|---|
| Motor Nano | `no_reply`, `late_reply`, `corrupted_reply`, `torn_encoder_count`, `reset`, `wrong_role`, `reversed_feedback_sign`, `wheel_stall`, `external_motion` |
| Sensor Nano | `crc_error`, `sequence_gap`, `reset`, `reinit_pause`, `imu_read_failure`, `rate_change`, `crc_self_check_failure`, `adc_out_of_range`, `adc_level`, `truncated`, `interleaved`, `frozen_value`, `wrong_role` |

A **transport loss** (`sequence_gap`, `crc_error`, `truncated`, `interleaved`) consumes a sequence number; a **firmware sample
failure** (`imu_read_failure`, `reinit_pause`) does not, so the host sees a rate deficit and no gap.

## Transport (E2) and its limits

`device_simulator --run-dir DIR (--device motor_nano|sensor_nano | --scenario FILE)` serves one
device on a fresh Linux PTY and writes `endpoint.json` (path, device number, pid, scenario identity)
into DIR, and `events.jsonl` and `summary.json` when it stops (SIGTERM). It never opens another
device, never searches for serial ports and never deletes anything. `isolation.validate_endpoint`
accepts a path only if it is the recorded PTY of a live simulator of this run (see its docstring).

A PTY has **no** USB, CH340, DTR line, electrical behaviour or baud-rate timing. The device model
therefore represents the reset on open (`reset_on_open: always | never | hupcl`), line-rate pacing
in simulation time, and a client baud mismatch (read from the PTY termios) as noise. Wall-clock
scheduling jitter of the host applies. Drivers must not contain a mock branch: the simulator is
reached only through a serial path supplied by configuration.

## Running the tests

E1 (this package; Linux container, no ROS graph, no device):

```bash
docker run --rm --network none -v "$PWD":/repo -w /repo/billiebot_ws/src/billiebot_sim \
  -e BILLIEBOT_CONFIG_ROOT=/repo -e PYTHONDONTWRITEBYTECODE=1 billiebot-dev:latest \
  python3 -m pytest -p no:anyio -p no:cacheprovider test
```

or, in the full workspace, `colcon test --packages-select billiebot_sim`. The E2 tier that uses
these simulators through PTYs and a ROS graph is in `billiebot_tests/e2` (see that README).
