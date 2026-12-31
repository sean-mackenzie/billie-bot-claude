# billiebot_safety

Safety supervisor and motion arbiter (SW §23; issues #88, #89, #73, #90), battery monitor and shutdown coordinator (SW §15; issues #44,
#43). Four processes, each of which can be restarted alone. **With the repository configuration no motion can be authorized**: there is no physical qualification record and no
accepted power calibration and no battery policy, and nothing here can create one.

| Module | Content | ROS |
|---|---|---|
| `supervisor_core.py` | State machine, conditions C1 to C14, latches, envelope selection, stop evidence | no |
| `arbiter_core.py` | Source selection and binding, freshness, limits (AN-03), acceleration | no |
| `hold.py` | Distance to the CAD footprint, proximity hold | no |
| `evidence.py` | Watchdogs: progress, age, receipt after a stall | no |
| `compatibility.py` | Interface and configuration identities of nodes and hosts (C7) | no |
| `faults.py` | Every code of SW §23.6 with class, reason, required action and rule of recovery | no |
| `latches.py` | Local record of latched faults, with a witness of its revision | no |
| `battery_core.py` | Conversion (AN-06), validity, filter and policy state | no |
| `power_history.py` | Local record of the battery's warning and critical latch | no |
| `power_record.py` | That record as the supervisor reads it; the names of a critical battery and of a shutdown | no |
| `shutdown_core.py` | Order, bounds and result of a software shutdown | no |
| `spaced.py` | A failed record write is not repeated at once | no |
| `eligibility.py` | Which modes the qualification record permits (C6) | no |
| `settings.py` | Values from the verified snapshot | no |
| `supervisor_node.py`, `arbiter_node.py`, `battery_node.py`, `shutdown_node.py` | The nodes | yes |

```bash
ros2 launch billiebot_safety safety_supervisor.launch.py data_source:=MOCK host_id:=jetson peer_host_id:=pi state_dir:=<directory>
ros2 launch billiebot_safety motion_arbiter.launch.py    data_source:=MOCK host_id:=jetson
ros2 launch billiebot_safety battery_monitor.launch.py   data_source:=MOCK host_id:=jetson state_dir:=<directory>
ros2 launch billiebot_safety shutdown_coordinator.launch.py data_source:=MOCK host_id:=jetson
```

No argument has a default. `PHYSICAL` is refused under the non-physical execution contract.

## The chain

```
request ─► safety_supervisor ─ lease, 10 Hz ─┬─► motion_arbiter ─ command, 30 Hz ─► motor_nano_driver ─► m
           (C1..C14, latches)                └───────────── lease ────────────────►  (own checks)
```

- The supervisor alone publishes `/safety/motion_authorization`. Every epoch begins with leases that authorize nothing. At
  least three of them precede every grant, because a receiver honours a grant only after it has seen one.
- Arbiter and driver check lease validity (0.30 s from receipt), epoch, sequence, interruption count and the
  number of publishers separately, with their own clocks. An equal or older sequence extends nothing.
- `interruption` increases when authority ends and when a hold begins or ends.
- Limits: the smaller of configured, qualified and issued ones. `NEAR_DOG` never raises a limit of `MANUAL`.

**A lease timed at receipt.** A lease that waited in a queue or a stalled process is valid for 0.30 s from the moment it is
taken. The queue holds one, so the residual delay is that of the newest one. Absolute expiry, replay protection and
cryptographic binding are deferred (DFR-01).

## Which command belongs to which authorization

`ManualCommand` names session, epoch and interruption count. A navigation command is a standard `Twist` without a stamp.
The arbiter takes both inputs itself once per cycle, together with the publication time DDS recorded, and accepts one only if it was
published after the current authorization interval began at the arbiter. A sample from before or during a hold is therefore refused
whenever it arrives.

That does not show what a navigation pipeline computed it *from*. Its producer must publish `NavigationCommandContext`: the
mission, epoch and interval its output belongs to, and the time from which that holds. **Nothing in the repository publishes it
yet** (INC-11, INC-12), so navigation commands are refused until something does. A held `Twist` belongs to the process instance and the
boundary it was taken under. When the context names another instance, or a boundary after that `Twist`, the arbiter drops it in the same
callback; only a new one moves again. A replaced instance does not come back. A context without a usable `instance_id` (one printable
word) vouches for nothing: it ends the one in use and is otherwise forgotten, so the next proper context is accepted. After every such end or
change only a `Twist` published later counts, for the one in use as well as for one that arrives: a context that expired and returned between two
outputs takes the held `Twist` with it, and the zero goes out with the return. The arbiter's reader queues ten contexts, so that one that is followed directly by the next is not
overwritten unseen; the topic's offered QoS is unchanged. More than ten during one hold-up of the process can still hide one.

**Age of an input.** A manual input is as old as its header stamp, the receipt of the operator's input at the gateway; publishing it
again or late makes it no younger, and that stamp is what `MotionCommand.input_stamp` carries. A `Twist` is as old as its publication.
From then on age is counted on the monotonic clock. A stamp that is zero, in the future or after the publication is refused and ends
what was held; so does a step of the system clock. The system times that are compared come from one host.

## Battery

`battery_monitor` is the only publisher of `/battery_state` (IF-ROS-15) and `/power/status` (IF-ROS-16) and takes counts from the Sensor Nano driver
alone. A status states two identities (OD-INC5-01): its own (instance, sequence, time) and that of its measurement (producer, stream, record, time of the
measurement). Repeating a status makes no measurement younger. `/battery_state` is withheld until the first valid measurement and carries a
voltage only while the state is `VALID`.

| | |
|---|---|
| Validity | `UNKNOWN`, `VALID`, `STALE` (1.0 s), `INVALID`, `UNAVAILABLE`, with reasons. A new stream or driver ends what came before |
| Policy | `NO_DATA`, `NORMAL`, `WARNING`, `CRITICAL`, `SHUTDOWN_REQUESTED`: median of 5 s, which needs its 25 records at 5 Hz (4.8 s between the first and the last by the clock of the device); every interval between two of them must be 0.1 to 0.3 s by that clock, so that one missing record empties the filter while the reading itself stays valid, and `NORMAL` needs 25 again and then 10 s (about 15 s); at or below the threshold for 10 s, 5 s, and 1 s unfiltered for a deep excursion. A gap is no evidence |
| Latches | Warning and critical outlast a rebound, a gap and a restart (`power_history.json`). Only a new power-cycle or battery-service boundary ends them, and **no function establishes one**: on a robot they stay |
| After a crash | The file is marked `open` while a monitor runs. Found open, it is not known what was latched last: the history is not established and no mode is eligible until a new boundary. A critical battery then counts as shutdown requested; the hold time runs from its first date and is not granted again. No protection waits for the disk |
| Shutdown duty | The supervisor keeps, beside its latch, since when the battery is critical (clock of the host's start), the name of the event and the request with its identity. It also reads `power_history.json` itself, about four times a second and without waiting for the disk: the last record of a monitor that died may never have become a message, and may appear long after a healthy one was read. The request comes in the first evaluation with any of: the monitor's own request, in a status or on its record, whatever an older record says of the time; a hold time that is over, counted from the earliest beginning on record; an event nobody can date, while no monitor counts it (another start of the host, a record without a time) (OD-INC5B3-02). A restart, a newer measurement, a healthy, older or missing file or a monitor that forgot moves nothing. It is published before anything is written. A request is never withdrawn on the same start of the host |
| One battery, one shutdown | The time between two verified services is one interval and can have one critical battery. `power_history.json` names the interval from its start (`interval`, format 4), and the event is named after it: in that file, in `PowerStatus.critical_event` and in the supervisor's record (format 5). `shutdown_request` follows from that name and the start of the host. So a supervisor whose record never reached the disk, and a monitor that finds the battery critical again, mean the same shutdown, and the coordinator does not begin again. After a service it is another event with another number. A file that is missing or not trusted begins an interval with a name that never existed |
| End of the duty | Only a verified service **after** the event: `power_history.json` names in `resolves` the event of the supervisor's record (`code@time`) that the service came after. An open, readable, healthy or newer file, another boundary, `NORMAL`, a rebound, a restart or a clock establish none. Until then C5 is false and the latch cannot be cleared; with it the operator clears, and motion needs a new request. The supervisor remembers which event is over, so that an old file of it that turns up again begins nothing. **No function writes such a service**: on a robot the latch stays (OD-INC4C-03) |
| Unknown history | A critical battery that reached neither record nor the supervisor before the monitor crashed leaves the same files as a crash of a healthy one. The history is reported as not known and motion stays inhibited; that alone requests no shutdown. If the battery measures critical again the request comes at once. If it has rebounded, the hosts go on draining it: an accepted residual risk (OD-INC5B3-01). If in the end neither the file of the monitor nor the supervisor's record of the event is left and both start again, nothing names the battery any more: found critical again, a shutdown that was already carried out for it is asked for once more under another number |
| Thresholds | `config/power_policy.yaml` states none. They need #68, #69, the cell data and the characterized hosts; the resolver checks the derivation AN-07. Until then the policy is unresolved and C5 is false |
| Diagnostic only | Nominal or overridden constants give a voltage and no policy state. Frozen values and odd steps are reported; their limits are unset |

An invalid or silent battery alone is class B (`CND-PWR-INVALID`): authority ends without grace and without a latch. A lost device or role is class A, also when the
battery went first. Causes that coincide (0.2 s, or what the later recognition of a silent role needs) are all kept, except a role that was healthy in a record measured after the end: it failed later. They are kept in the evidence of the stop in any order, and one of class A decides the outcome; a
later fault is another event. A critical battery is class A.

**Shutdown.** The battery policy or the operator's session requests it; the supervisor latches first. `shutdown_coordinator` then waits for the end of
motion, has the records flushed, writes the marker, tells the operator that the battery bus remains energized, and stops the Pi before the Jetson. Each step has a
bound, and anything refused, late or absent makes the result incomplete, never clean. It records each step in `shutdown_progress.json`
(the same `state_dir` as the supervisor) before it asks and after the answer, and waits for that disk only for a bound. Started again on the same start of the host it goes on where it was: a step
with a result is not asked again, one without is asked again under the same identity, three times at most. `shutdown_request` is an identity and no counter: equal for the same cause
on the same start of the host, also after the supervisor's record of it, or of the whole event, was lost, and another one for another shutdown. That a step has one effect needs the owner: it must know what it has done for a
`shutdown_request` and a step, and answer without doing it again (`ShutdownStep.srv`; #105). Without that, or if the supervisor crashes between a request by the operator and its record,
a step can be done twice; nothing here is a proof of exactly one physical effect. It asks services and has no effect of its own; **their production
owners do not exist yet** (INC-6, INC-7, INC-10), so nothing is shut down. The bounds are provisional.

## Faults and recovery

Class A faults latch in `safety_latches.json` in `state_dir` with code, time, reason and values, and survive a restart. A
missing, damaged, rolled-back or unwritable record inhibits (`FLT-CFG`); on a first start the operator clears that latch. A second file holds the latest
revision, so that an older record put back is recognized; both files put back together are not. A clear counts only when both files are written: until then the record names what was removed, and
the next start puts it back. A
grant is on record before the first lease exists, so a supervisor that died while authorizing latches `FLT-SUP-RESTART`. A latch is
cleared by the operator's session, after its cause is gone, and clearing leads to `MONITORING` only. A lost class B
condition withdraws authority without a latch and without grace. Nothing resumes by itself. A class C function is reported as degraded and moves no
authority. With a revocation the supervisor asks the mission manager to cancel; neither the revocation nor the zero waits for the answer, which is reported as confirmed,
refused or not confirmed. A stop is accepted from any caller, with any code, also by a supervisor without a valid configuration or with a disk that does not write.

**Session (C1).** Every operator callback first applies the time limits to the state as it is. A session whose heartbeat has expired while
motion was authorized is therefore a latched `FLT-SUP-LOSS` before another session can open; the new one inherits nothing. The limit is
judged at the present time. A message that may have waited in a queue is dated back to when the wait can have begun, which ages that
message and never moves the present: a heartbeat that waited past the limit does not save its session. An age of exactly 2.0 s is valid.

After a crash DDS keeps the dead process's endpoint for up to 10 s. Until then receivers count two publishers and
`FLT-ARB-PUBLISHER` cannot be cleared.

**Proximity hold (OD-INC4-03).** Known position at or inside 0.6 m of the footprint: zero for navigation and for manual driving,
no reversing, no rotation. It ends after 3 s of uninterrupted valid positions beyond 0.9 m, or when the operator confirms the
area is clear and no current position contradicts it; not with the mission, the session, a new request or a lost position. It is kept
in memory: after a restart motion needs an explicit request anyway. Manual driving needs no dog awareness.
Every valid position protects at once, also the first after an interruption, which restores no availability and counts for no
clearance. A position stays current for 1.0 s; the nearest current one of the two views (relative, map) counts, so for that time a
message without a position does not make room for a confirmation.

**Confirmed stop.** Two consecutive encoder measurements of one driver process, both taken after the revocation, valid, below 1
count/frame, and both at most 0.5 s old when the stop is confirmed. A measurement is identified by the driver's instance and the stamp of its
status. The status sequence identifies none; it shows whether a status is missing, and a missing one may have been the one that
reported motion. A missing or late status, a gap, a restart, a reset or a rejected sample therefore separates measurements, and two new
ones are needed. A status that arrives and says that its encoder poll failed does not: the next measurement covers that time as
well. It counts as that only if the age it states is one its stamp can have: at most 10 ms, the sampling error, more than the age of the stamp at
receipt. A smaller one is the transport of the message. Without current measurements the result is *unavailable*; without a confirmation after 3 s, continued motion latches.
Independently of that, `FLT-BASE-UNCMD` latches with the first status in which the driver reports motion without authority, also after a terminal fault
and after a stop that was confirmed (OD-INC4B6-01, OD-INC4B6-02). Its detail quotes the driver's evidence and states no target where none was sent.

## What is not claimed

- Less than one count per frame (about 3 mm/s) counts as standing.
- A software stop is a zero command. It does not remove motor power, motor power is not sensed, and an `OK` acknowledges parsing only.
  `StopEvidence` keeps revocation, zero issued, zero acknowledged, navigation cancellation (unknown until INC-12) and measured
  cessation apart. Measured cessation is the encoders' statement.
- The publisher count is polled every 0.1 s and depends on discovery. It can miss a short conflict and authenticates nobody.
- Callers of services are checked by name, a contract between nodes of one trusted graph.
- Battery thresholds, the owners of the shutdown steps, readiness (INC-7), the
  console (INC-10), localization and Nav2 (INC-11) and the mission manager (INC-12) do not exist here. A condition whose producer is absent is
  not satisfied.

Tests: `test/` (E1) and `billiebot_tests/e2/test_e2_{safety_chain,battery_chain,faults,qualification,inc5b_review,inc5b2_review,inc5b3_review,inc5b4_review}.py` (E2, all installed processes against the simulators).
