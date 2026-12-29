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
stays `INHIBITED`: the signs are unverified and no physical qualification record exists. Wheel motion is measured
and published all the same (`/odom`, `/joint_states`). `/base/status` and `/system/node_status` list each reason.

## What permits a non-zero wheel target

All of these: verified role; established limits;
accepted motor and encoder signs; a valid qualification record with both wheels' direction evidence that
matches the firmware, the motion-relevant configuration and the calibration record; a valid lease; a fresh
command issued under it; no second publisher on either topic. The gate is evaluated again immediately before each
`m` request; when it no longer permits motion, `m 0 0` is the next request.

The number of publishers is not looked up at that moment: the node samples the ROS graph every 0.1 s and the gate uses
the last sample. A second publisher is therefore acted on after DDS discovery and up to one sample period; until
then its messages are judged by their content like any other.

**Proximity hold.** The `ZERO` envelope keeps the lease and gives zero at once. Commands from before or during the
hold never become effective again: its release moves nothing until a new command arrives that names a lease received
after the release. Between other envelopes a renewal does not interrupt motion; a held command is limited by the newest
lease and by the lease it was issued under.

**Incomplete `m` writes.** The Motor Nano executes whatever is in its line buffer at the next CR and has no other way
to empty it. If the host accepted only the beginning of a line and that beginning could move a wheel, the driver goes to
`FAULT_COMM` and writes nothing more, not even a zero: `m 0 0` would first execute the fragment. `/base/status` then
says that no zero was issued and none is acknowledged. The firmware's auto-stop, more than 500 ms after the last
executed `m`, is what ends the previous target; the host cannot confirm it. Recovery needs a restart of the process, and
relies on the reset of the Nano at port open (SW §12.3) to empty the buffer. Limits: bytes lost after the host
has written a complete line are not visible to the driver, and the next request can execute the merged line once.

**What an `OK` proves.** The Motor Nano answers every `m` with the same `OK`, without a number. It answers in order and at
most once, so a reply can be late or lost but cannot overtake another one (SW §12.3, RevB). The driver credits a reply
to the current request only if no earlier request can have caused it. Time, a quiet line or a repeated request do
not end a doubt; the reply to a later request does. `/base/status` therefore separates:

| Statement | Established by |
|---|---|
| `command_acknowledged`, `last_ack_age` | an `OK` that only this `m` can have caused |
| the reason "the zero command is not acknowledged" ends | an `OK` that only a zero sent after the last target can have caused; which of several zeros is open |
| wheels at rest | neither: only `measured_wheel_speed`, and no message says that motor power is present |

Consequences: after a lost encoder reply the next poll waits until an `m` has been answered, and an inhibited driver
sends one further `m 0 0` for that purpose. After up to three lost replies in a row the link recovers. Four or more can
leave five unusable replies of one type, which is `FAULT_COMM`; after that fault no `m` is sent and a doubt stays until
the process is restarted. Limits: a device that answered one line twice, or a corrupted line that forms another
valid one, could not be recognized; the protocol has neither numbers nor checksums.

**Reset of the Motor Nano (OD-INC4B4-01).** A reset is recognized by the encoder counts. If it destroyed the reply to an `e`, the driver first
sees a lost reply, and the authorized target of that cycle reaches the restarted controller, which would run it until its auto-stop
(INC4B4-F01). On entry to `FAULT_RESET` the driver is inhibited and then, in the same cycle and before any other byte, attempts one `m 0 0`.

- One attempt. It is not repeated after a failure, in later cycles, for further resets or at shutdown, and a reset that is recognized in
  `FAULT_COMM` gets none, because that fault has had its own. Then only `e`; a new process is the only way out.
- Only with a verified role and a safe line. A part of the zero that the host accepted cannot move a wheel. If it is longer than the letter, the
  CR before the next `e` executes it: the same single zero. If the accepted length is unknown nothing more is written (OD-INC3B-01);
  the state stays `FAULT_RESET` and a second reason says so.
- What may be concluded about the target from that CR (INC4B5-F01) is less than an acknowledged command and more than nothing. RevB answers the
  part with one `OK`. If only this CR can have caused it, at once or late, the part was executed after every earlier target: the target
  is zero. A lone letter, a refused or lost CR, a missing, damaged or surplus reply prove nothing. `zero_command` keeps its definition: no `m 0 0`
  was written in full. The alarm for moving wheels does not depend on any of this (see below).
- Nothing from before the recognition confirms it (OD-INC3B2-01):

| Outcome | `zero_command` | Node log (`reset zero …`) |
|---|---|---|
| Role not verified, line not safe | `NOT_ISSUED` | `suppressed` |
| Refused, or accepted in part | `NOT_ISSUED` | `not written`, `incomplete`; then `CR after the incomplete …` if one follows, and `completed by the CR` if its `OK` proves it |
| Written in full, no reply or one that may be another's | `ISSUED` | `written, not acknowledged` |
| An `OK` that only a zero can have caused, for example a late one | `EXECUTED` | – |
| Its own `OK` | `ACKNOWLEDGED` | `acknowledged` |

  Below `EXECUTED` the reason "the zero command is not acknowledged" stays. No row says that the wheels stand: that is `measured_cpf`.
- What was commanded before the reset is no longer compared with what is measured after it, so wheels that the reset or the zero stopped are not
  reported as `FLT-BASE-NOMOTION`. A fault that is active stays active. Wheels that turn after the recognition are `FLT-BASE-UNCMD`, also
  if the zero could not be written and the controller may still run a target from before: that may be the reason and is no permission. Only what is
  said of the target waits for the time at which such a target must have ended by the auto-stop (0.53 s after the first recognition).
- The status that reports the reset follows the attempt: at most one write and one reply deadline (40 ms) later, usually 1 to 3 ms. A cycle of the
  supervisor in between sees the status of the missed poll and also latches `FLT-BASE-COMM` ("no valid wheel measurement").

SW §13.4 (Revision 2.2) says `e` only for `FAULT_RESET`. **Proposed reconciliation, for its next controlled revision** (the design is unchanged here):

> | `FAULT_RESET` | Device reset detected (counts returned to near zero, or silence then recovery) | One attempt of `m 0 0` on entry, in the detecting cycle, if the role is verified and no fragment that may move a wheel or of unknown length can be in the device's line buffer; then `e` only. No further attempt. After a write of unknown length nothing. | Process restart only; odometry discontinuity flagged |

A reset that is recognized while the driver is already in `FAULT_COMM` changes neither the state nor the commands issued in it.

**Contract with the supervisor (`billiebot_safety`).** A lease with motion authority is honoured only in an epoch in which
this driver has already received a lease *without* it (source `NONE` or validity 0). The supervisor starts
each epoch that way and leaves it only on an operator request, so a driver that restarts, or sees a new
supervisor, never resumes on a grant that was already running. Equal or lower lease sequences never
extend validity, and any loss of authority discards the held command. `interruption` counts the ends of authority and
the beginnings and ends of holds: a lease with another count drops the held command and every earlier lease, so a
revocation or hold whose own message was never received still takes effect.

**Integer targets (OD-INC4-02).** Limits hold for what is sent, not for the command before rounding. `realize` takes the
nearest integer pair (AN-02) when its body speeds and both wheel speeds are within every limit in force; otherwise the
feasible pair within three counts below it that deviates least, a deviation across the path counting four times one along it. Ties:
smaller |left| + |right|, then smaller |left|. Only magnitudes enter, so the rule is sign-symmetric. Straight 0.20 m/s gives
61 counts per frame (0.1974 m/s); the nearest, 62, would be 0.2007 m/s. These are calculated targets, not measured speeds.

**Motion against command (SW §23.6).** Every accepted encoder interval is compared per wheel with the targets in force
during it. The driver inhibits itself and the fault needs a new authorization; the supervisor latches it.

| Fault | Condition per wheel | For |
|---|---|---|
| `FLT-BASE-NOMOTION` | acknowledged target ≥ 6, measured < 1 count/frame | 1.0 s |
| `FLT-BASE-TRACK` | measured > 1.5 × target + 6 counts/frame, or opposite sign | 0.3 s |
| `FLT-BASE-UNCMD` | motion authority withdrawn, or target zero; measured ≥ 3 counts/frame | 0.3 s |

The time is that of uninterrupted evidence. An interval that is longer than 2.5 driver cycles, follows an unanswered request or spans
targets with different verdicts is unknown: evidence begins again after it, and a fault that is active stays active. That includes the
interval in which the authority ended: motion from before is not charged to the stop. Opposite sign has no
dead band: one count backwards per frame is enough. Slower opposite motion leaves intervals without a count, which have no
sign, and is not detected as opposite. Nine cycles of 1/30 s are 0.300 s, so jitter decides whether 0.3 s of evidence takes nine or ten.

**Motion without authority (OD-INC4B6-01 Option B, OD-INC4B6-02; INC4B6-F01).** In every state but `ACTIVE`, `FAULT_COMM` and `FAULT_RESET`
included, no movement of the wheels is authorized, whatever the controller was last told and whatever the supervisor goes on sending. Three
counts per frame for 0.3 s are then `FLT-BASE-UNCMD`. The alarm needs neither the target nor the zero, an acknowledgement, the auto-stop or a
standstill in between. In a terminal fault the driver goes on measuring for as long as the encoders answer, so a new movement after the wheels
have stood is a new event. The reason states what is known and no cause, for example "left wheel at [9.9, 0.0] counts/frame, motion
authority withdrawn, target of the controller not known": a target that still runs, wheels that run out and a push look alike. In `FAULT_COMM` a target that
is not known stays so; that affects this text and `tracking_error` only. Limits:

- An alarm stops nothing. The one zero was attempted before, no command is added, and motor power is out of reach of software.
- Without valid encoder samples there is neither an alarm nor a statement that the wheels stand. After a write that forbids every further byte
  (OD-INC3B-01) that is so until the process is restarted.
- A coast that stays above the limit for 0.3 s is reported too. With the wheel model it is about 0.2 s; the real one is not known (SC-03).
- Movement of less than 0.3 s, or below 3 counts per frame, is not reported here. The supervisor's own 3 s after a stop are independent (P-SAF-06).

**Proposed reconciliation, for the next controlled revision** (design and interfaces are unchanged here). SW §13.9 and the comment in
`BaseStatus.motion_while_inhibited` say "with zero target" where SW §23.6 and P-MOB-18 (§26.7) say "while inhibited":

> SW §13.9, `motion_while_inhibited`: |measured| ≥ 3 counts per frame for 0.3 s while motion authority is withdrawn (every driver state but
> `ACTIVE`), or with zero target. Cannot establish: whether it was pushed by hand, rolled, or driven, also by a target the controller retained.
>
> SW §23.6, `FLT-BASE-UNCMD`: … "Measured motion while inhibited" includes `FAULT_COMM` and `FAULT_RESET`, and a target of the controller that is not known.
>
> SW §26.7, P-MOB-18: … ≥ 3 counts/frame for 0.3 s while motion authority is withdrawn, whether or not the controller's target is known.
>
> `BaseStatus.motion_while_inhibited`: measured motion while motion authority is withdrawn, or with zero target (P-MOB-18). `target_cpf` stays "sent in this cycle", which
> without a command is not a statement about the controller.

Every accepted measurement has its own stamp in `BaseStatus`, also after a fault; a status that repeats a measurement repeats its stamp.

Wheels are still measured after a driver fault while the encoder replies can be attributed. No feedback means *unavailable*, never
zero speed.

**When the driver decided.** The stamp of `BaseStatus` is the time of an encoder sample. The instants of a detection, of the inhibition,
of a written zero and of a restart zero are in the node's log, one JSON line each with its monotonic clock. `status_sequence` is the
number of the driver's cycle: a missing number is a report that nobody received.

**Restart (OD-INC4B-01).** RevB updates the encoder reference of its PID only while a non-zero target is in force. After a stop the first
frame of a new target takes every count since the last reset for speed: reverse, then far above the target, already after normal
coasting (`billiebot_sim/test/test_motor_nano_restart.py`). `m 0 0` sets the reference. The driver therefore sends one immediately before the
first non-zero target after a start, a stop, a hold, a target that rounds to zero, a failed or doubtful transaction, or 0.25 s without
an acknowledged `m`; also when a zero was sent on stopping, because the wheels may have turned since. One wheel at zero while the other
moves is no stop and gets no reset.

- The target follows only after the `OK` that this zero alone can have caused, and at most 33 ms (one PID frame) after the driver
  began to write the zero. The first frame then holds what the wheels turn now, not what they turned since the stop.
- The zero authorizes nothing. Lease, command, limits and faults are judged again after it and the target is computed anew.
  If anything ended or is in doubt, no target follows; the driver is `INHIBITED` and begins again with a zero.
- Cost: one more transaction in the cycle of a start, none in continuous motion.
- Not covered: a process that the system suspends between the last check and the write. How the installed motors respond is not known.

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
- The Sensor Nano driver publishes raw counts. Voltage, plausible rates and frozen values are for
  `battery_monitor` (`billiebot_safety`). A Sensor Nano whose IMU failed at power-up sends only `B`, `P` and `S`, which is one type
  short of role verification (SW §14.3): it is reported as `FLT-ROLE-SENSOR`, without battery data.
- Faults are latched, kept across restarts and cleared by the supervisor (`billiebot_safety`), not here.

## Diagnostics of withdrawals

The motor driver logs a bounded record, as one JSON line, for each withdrawal of authority, each zero with its cause and acknowledgement, and each start: which input arrived last, epoch,
sequence and age of lease and command, and what is needed to move again (`lease`, `command`, `new command`, `authorization`, `process`). A thread of its own writes them; a full queue loses
records and counts them, never time. A lease and a command that arrive together may be processed in either order: the command alone waits, and the record says so.

Tests: `test/` (E1, no device) and `billiebot_tests/e2/test_e2_{motor,sensor}_nano_driver.py` (E2, installed nodes
against the simulators).
