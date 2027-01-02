# billiebot_interfaces

Message, service and action definitions for BillieBot: the **V2 interfaces** of the System and
Software Design (SW §11.4 interface register, Appendix A) beside the **legacy** (pre-V2)
definitions, which stay until their last consumer is removed (ICP §6.5; issue #94).

[`interface_register.yaml`](interface_register.yaml) is the authoritative mapping of every
definition file to its register identifier (`IF-ROS-…`, `IF-FILE-03`) or to its legacy
disposition. `test/test_v2_interfaces.py` checks that every file is listed exactly once.

## Naming

Appendix A names are kept. Two collide with legacy files that still have consumers and are
named with a permanent `V2` suffix: `DogStateV2` (IF-ROS-35) and `MissionStatusV2` (IF-ROS-38).
Deleting the legacy files later does not rename them. V2 definitions never use a legacy type.

## Conventions of the V2 definitions (V2-IF-002, V2-IF-003)

- Published types carry `std_msgs/Header`; the comment states what the stamp means (acquisition,
  evidence, evaluation or publication time) and the frame. Element types have no header.
- Every numeric field states its unit in brackets (`[m/s]`, `[s]`, `[count]`, `[enum]`, `[1]`).
- Invalid or unavailable values are expressed by a status field or flag, with `NaN` where a number
  is unavoidable. Zero and other in-range values are never used as "invalid". Fields have no
  default values.
- Enumerations are named constants. The zero value of every enumeration is non-asserting
  (`UNKNOWN`, `NONE`, `NOT_ESTABLISHED`, …), so a default-constructed message claims nothing.
- Records and statuses carry their data source (`DataSource`: physical, simulated, mock, replay).

## Interface version (V2-IF-005)

`msg/InterfaceVersion.msg` is the single source: `VERSION` (semantic version) and
`DEFINITIONS_SHA256` (canonical digest of the V2 definitions; see
[`scripts/interface_digest.py`](scripts/interface_digest.py)). Consumers read the constants
(`billiebot_interfaces.msg.InterfaceVersion.VERSION`, or the C++ equivalent) and report them in
`RuntimeIdentity.interface_version`. `safety_supervisor` (`billiebot_safety`) compares version and
digest between hosts; a difference makes the affected mode ineligible.

### 3.0.0 (INC-4, OD-INC4-01)

Incompatible with 2.0.0: fields were added to five types and `/motion/cmd_manual` changed its type.

| Definition | Why the existing fields were not enough |
|---|---|
| `MotionAuthorization.interruption` | with a queue of one message, a hold or revocation can be overwritten before a receiver takes it; the count shows it in every later lease |
| `ManualCommand` (new, replaces `TwistStamped` on `/motion/cmd_manual`) | binds a manual command to its session, epoch and authorization interval |
| `NavigationCommandContext` (new) | binds the unstamped `Twist` on `/motion/cmd_nav` to a mission and interval without changing the Nav2 interface; its producer is a later increment |
| `LocalizationContext`, `CostmapStatus` (new) | operator-confirmed pose and map identity; costmap currency, which neither the scan nor node liveliness shows. Producers are later increments |
| `StopEvidence` (new), in `SafetyStatus` | keeps revocation, zero issued, zero acknowledged, navigation cancellation and measured cessation apart |
| `BaseStatus` | process instance and sequence, wheel faults per wheel with event counts, publisher conflicts, age of the measurement |
| `NodeStatus.host`, `.instance_id` | associates evidence with its host and process |
| `ConfirmAreaClear.srv` (new) | explicit, session-bound release of a proximity hold |

### 4.0.0 (INC-5, OD-INC5-01)

Incompatible with 3.0.0. A consumer of another version or digest is not connected by DDS or is refused by its identity check.

| Definition | Why the existing fields were not enough |
|---|---|
| `PowerStatus` | the identity and time of the measurement are separate from those of the status: a status that goes on while its measurement is old, a validity change without a new measurement, and a restarted producer can each be recognized. Validity is explicit, with the reasons; no usable voltage unless it is valid. The policy states carry whether their history is established |
| `BatteryRaw`, `SensorNanoStatus` | producer instance, stream generation and status sequence; a reopened port or restarted driver does not look like a continuation |
| `QualificationStatus` | stage, mission scope, supersession, hardware match, restrictions, maps, and what stands against each mode |
| `SafetyStatus` | whether the latch record is current and why not; degraded functions; the shutdown request |
| `StopEvidence`, `MissionStatusV2` | cancellation requested, answered, refused or not confirmed; the identity of a goal that is not the mission's |
| `ShutdownStatus`, `RequestShutdown.srv`, `ShutdownStep.srv` (new) | the ordered shutdown (SW §29): what was asked, what each owner confirmed, what failed. They have no IF-ROS number in the design's register |

### 5.0.0 (INC-5, INC5-F04-F)

Incompatible with 4.0.0 in the same way.

| Definition | Why the existing fields were not enough |
|---|---|
| `PowerStatus.critical_event` | the name of the critical battery, as in the monitor's record. While a disk stands still the supervisor can neither read that record nor save its own; the status is then the only thing that tells which battery its shutdown is for. Without the name a supervisor that starts after that would ask for a second shutdown of the same one |

A change to any V2 definition changes the digest, and the tests fail until the version changes:

1. Edit the definition(s); raise `VERSION` in `InterfaceVersion.msg` and `interface_version` in
   the register.
2. `python3 scripts/interface_digest.py` and write the result into `DEFINITIONS_SHA256` and a new
   `version_history` entry. Comment-only edits do not change the digest.

## Tests

`colcon test --packages-select billiebot_interfaces` runs `test_v2_interfaces` (register and
definition inspection; generation, construction and serialization of every type in Python) and
`test_v2_interfaces_cpp` (C++ generation and the version constant). Both are E1.
