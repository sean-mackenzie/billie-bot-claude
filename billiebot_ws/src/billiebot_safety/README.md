# billiebot_safety

Safety supervisor and motion arbiter (SW §23; issues #88, #89, #73). Two processes, either of which can be restarted
alone. **With the repository configuration no motion can be authorized**: there is no physical qualification record and no
accepted power calibration, and nothing here can create one.

| Module | Content | ROS |
|---|---|---|
| `supervisor_core.py` | State machine, conditions C1 to C14, latches, envelope selection, stop evidence | no |
| `arbiter_core.py` | Source selection and binding, freshness, limits (AN-03), acceleration | no |
| `hold.py` | Distance to the CAD footprint, proximity hold | no |
| `evidence.py` | Watchdogs: progress, age, receipt after a stall | no |
| `compatibility.py` | Interface and configuration identities of nodes and hosts (C7) | no |
| `latches.py` | Local record of latched faults | no |
| `eligibility.py` | Which modes the qualification record permits (C6) | no |
| `settings.py` | Values from the verified snapshot | no |
| `supervisor_node.py`, `arbiter_node.py` | The nodes | yes |

```bash
ros2 launch billiebot_safety safety_supervisor.launch.py data_source:=MOCK host_id:=jetson peer_host_id:=pi state_dir:=<directory>
ros2 launch billiebot_safety motion_arbiter.launch.py    data_source:=MOCK host_id:=jetson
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

## Faults and recovery

Class A faults latch in `safety_latches.json` in `state_dir` with code, time, reason and values, and survive a restart. A
missing, damaged or unwritable record inhibits (`FLT-CFG`); on a first start the operator clears that latch. A
grant is on record before the first lease exists, so a supervisor that died while authorizing latches `FLT-SUP-RESTART`. A latch is
cleared by the operator's session, after its cause is gone, and clearing leads to `MONITORING` only. A lost class B
condition withdraws authority without a latch and without grace. Nothing resumes by itself.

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
- Battery conversion and policy (INC-5), complete PQR matching and the other fault codes (#90, #91), readiness (INC-7), the
  console (INC-10), localization and Nav2 (INC-11) and the mission manager (INC-12) do not exist here. A condition whose producer is absent is
  not satisfied.

Tests: `test/` (E1) and `billiebot_tests/e2/test_e2_safety_chain.py` (E2, all installed processes against the simulators).
