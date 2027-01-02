"""The one classification of faults and conditions (SW §23.6; #90; OD-INC5-04). Data only; supervisor_core applies it.

What follows from the class is the same for every code of it (EFFECTS); what differs per code is in CODES. A code that is not here has no
class, no recovery rule and therefore no way to be cleared; a stop requested with one latches FLT-OP-STOP.

Where the design states two outcomes for one event, class A has priority and every cause is kept: loss of the Sensor Nano appears in SW §29.3
as DG-05 (CND-PWR-INVALID, class B) and in SW §23.6 as a role failure (class A); a foreign goal appears in SW §22.3 as a system failure and
in SW §23.6 as class A. The driver-local terminal faults (FAULT_COMM, FAULT_RESET, FAULT_ROLE) are independent: clearing a code here does not
end them."""

from __future__ import annotations

from dataclasses import dataclass

CLASS_A, CLASS_B, CLASS_C = 1, 2, 3                          # LatchedFault CLASS_*
CLASS_RELEASED = 3                                           # StopEvidence only: ended by request
OUTCOME_NONE, OUTCOME_CANCELED, OUTCOME_SAFETY, OUTCOME_SYSTEM = 0, 4, 6, 7                      # MissionOutcome
NOT_MARKED = "the power history is not marked as in use yet"      # PowerStatus reason: the start of the battery monitor, not a lost history; the supervisor waits for the next word
PHYSICAL_INTERVENTION = "software cannot remove motor power: physical intervention by the operator is required"


@dataclass(frozen=True)
class Effect:
    authority: str
    mode: str                                                # SafetyStatus mode afterwards; '': unchanged
    outcome: int                                             # what a mission that was active ends as
    persistent: bool                                         # held over a restart of the supervisor
    clearing: str


EFFECTS = {
    CLASS_A: Effect("revoked at once", "FAULT_LATCHED", OUTCOME_SAFETY, True,
                    "operator, per code, in the active session, only when `recovery` is shown; then a new request"),
    CLASS_B: Effect("revoked at once, no grace", "MONITORING", OUTCOME_SYSTEM, False, "none; the condition must hold again and motion be requested again"),
    CLASS_C: Effect("none", "", OUTCOME_NONE, False, "none; the mission manager owns the degraded-operation policy (SW §29.3)")}


@dataclass(frozen=True)
class Code:
    cls: int
    text: str                                                # what the operator reads; no claim about motor power
    trigger: str                                             # evidence, with its interface
    detection: str                                           # parameter or event
    recovery: str                                            # what must be shown before a clear is accepted
    event: bool = False                                      # an event, not a lasting state: a new event latches again


_CONDITION = "the condition holds again"
CODES = {
    "FLT-OP-STOP": Code(CLASS_A, "software stop requested", "RequestStop from any node (IF-ROS-18)", "immediate", "none: the request is over", True),
    "FLT-SUP-LOSS": Code(CLASS_A, "supervision lost while motion was authorized", "C1: heartbeat (IF-ROS-22) or session close, under a lease",
                         "P-HMI-01", "a session with a current heartbeat", True),
    "FLT-ROLE-MOTOR": Code(CLASS_A, "Motor Nano role not verified", "BaseStatus role or state (IF-ROS-06)", "at port open; C3 under a lease", "C3 holds"),
    "FLT-ROLE-SENSOR": Code(CLASS_A, "Sensor Nano role not verified", "SensorNanoStatus role (IF-ROS-12); link or status lost under a lease (C3)",
                            "at port open; C3 under a lease", "C3 holds"),
    "FLT-BASE-COMM": Code(CLASS_A, "communication with the motor driver or the Motor Nano failed", "BaseStatus FAULT_COMM; C4 lost under a lease",
                          "P-MOB-08", "C4 holds"),
    "FLT-BASE-RESTART": Code(CLASS_A, "the motor driver was restarted or the Motor Nano was reset",
                             "BaseStatus instance, reset count, FAULT_RESET", "0.5 s", "C4 holds", True),
    "FLT-BASE-NOMOTION": Code(CLASS_A, "motion commanded and acknowledged, none measured; motor power is not sensed, so absent motor power, a stall, "
                              "a broken encoder path and a dead band cannot be told apart", "BaseStatus event count (V2-SAF-005)", "P-MOB-18",
                              "the driver no longer reports it and the wheels are measured to stand", True),
    "FLT-BASE-TRACK": Code(CLASS_A, "measured wheel motion exceeds the target by more than the tracking bound, or opposes it",
                           "BaseStatus event count", "0.3 s", "the driver no longer reports it and the wheels are measured to stand", True),
    "FLT-BASE-UNCMD": Code(CLASS_A, "measured wheel motion while none is authorized or commanded, or motion that did not cease after a stop; an earlier "
                           f"target that still runs, coasting and an outside force look alike; {PHYSICAL_INTERVENTION}",
                           "BaseStatus event count; motion after a revocation", "0.3 s; P-SAF-06",
                           "the driver no longer reports it and the wheels are measured to stand", True),
    "FLT-ARB-PUBLISHER": Code(CLASS_A, "the authorized-command path does not have exactly its one publisher",
                              "graph sample, arbiter output and instance, both receivers' reports", "1.0 s", "C8 holds"),
    "FLT-SUP-RESTART": Code(CLASS_A, "the supervisor started while motion was authorized or a mission was executing",
                            "latch record; BaseStatus ACTIVE; mission status (IF-ROS-38)", "at start",
                            "the motor driver is inhibited, and a mission manager that has reported says that no mission is active", True),
    "FLT-PWR-CRITICAL": Code(CLASS_A, "battery state critical", "PowerStatus policy state or latch (IF-ROS-16)", "SW §15.6",
                             "C5 holds: a fresh, valid, calibrated measurement, an established policy and history, and a state below critical"),
    "FLT-NAV-FOREIGN": Code(CLASS_A, "a navigation goal that the mission manager did not send", "MissionStatusV2.foreign_goal (IF-ROS-38)", "on feedback",
                            "a later mission status states that no foreign goal is active"),
    "FLT-CFG": Code(CLASS_A, "configuration, interface version or latch record cannot be relied on", "snapshot, C7 identities, latch record", "at start",
                    "a valid configuration without an identity conflict, not expired, and a latch record that can be written"),
    "CND-PWR-INVALID": Code(CLASS_B, "battery state not valid, not fresh or not calibrated", "C5 (IF-ROS-16)", "P-PWR-09", _CONDITION),
    "CND-CFG-EXPIRED": Code(CLASS_B, "a motion-relevant temporary override has expired", "C7", "one cycle", "a restart with a new resolution"),
    "CND-LOC": Code(CLASS_B, "localization not valid", "C10", "2.0 s", _CONDITION),
    "CND-LIDAR": Code(CLASS_B, "lidar or navigation servers not available", "C11", "0.5 s", _CONDITION),
    "CND-DOG-AWARENESS": Code(CLASS_B, "dog awareness not available", "C12", "1.0 s", _CONDITION),
    "CND-PI-LINK": Code(CLASS_B, "link between the hosts lost", "C14", "3.0 s", _CONDITION),
    # Not named in SW §23.6. The design withdraws the source without a latch (C9: SW §23.7; C7: a statement that is missing, not a conflict).
    "CND-MISSION": Code(CLASS_B, "the mission manager does not report the authorized mission as active", "C9 (IF-ROS-38)", "3.0 s", _CONDITION),
    "CND-CFG-MISSING": Code(CLASS_B, "a required identity statement is missing", "C7", "one cycle", _CONDITION),
    "DEG-THERMAL": Code(CLASS_C, "thermal monitoring not available", "node status of thermal_camera (IF-ROS-23)", "3.0 s", _CONDITION),
    "DEG-ACOUSTIC": Code(CLASS_C, "acoustic monitoring not available", "node status of acoustic_monitor (IF-ROS-23)", "3.0 s", _CONDITION),
    "DEG-STORE": Code(CLASS_C, "record store not ready", "StoreStatus (IF-ROS-40)", "5 s", _CONDITION),
    "DEG-TIME": Code(CLASS_C, "clock offset between the hosts not within its bound", "HostStatus (IF-ROS-41)", "5 s; P-TIM-01", _CONDITION),
    "DEG-IMU": Code(CLASS_C, "IMU data not valid", "SensorNanoStatus (IF-ROS-12)", "3.0 s", _CONDITION)}
LATCHING = tuple(c for c, x in CODES.items() if x.cls == CLASS_A)
