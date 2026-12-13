# BillieBot V2 — System and Software Design

**Status: Revision 2 — Approved System and Software Design** (owner approval, 2026-12-06; PR #62), with **Revision 2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline** (accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113), and **Revision 2.2 — Accepted IF-ROS-26 subscriber QoS clarification** (OD-INC2-01; prepared in INC-2B; accepted by the owner on 2026-12-12 in INC-2C, PR #118). Approved as the V2 engineering design baseline; **not implemented, not verified, not qualified, not deployed, not commissioned**

> **Revision 2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline**
> (prepared in EBR Prompt 5; accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113). It records the documentation
> cleanup: references to removed or relocated documents, the freeze of the implementation gap register
> (§35) and the historical status of the §35.4 issue cross-reference (§1.8). No requirement, decision,
> verification objective, deferred refinement or design content is changed.

> This document is the **approved** BillieBot V2 system and software design (Revision 2). It is a
> **design and documentation deliverable only**. Approval establishes the documented software design
> baseline for implementation planning. Nothing in it has been implemented, built, deployed, tested
> on hardware or qualified as an integrated operational system; approval establishes no deployment
> qualification and no commissioning readiness, and nothing in it authorizes implementation, firmware
> changes, deployment, energizing hardware, commissioning or physical operation. The approved
> [V2 Hardware and Electrical Design](BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md) (Revision 2)
> remains the authoritative physical and electrical interface contract, design decision **DD-01**
> and every physical safety prerequisite remain binding, and the **Motor power isolation rule** in
> [`firmware/README.md`](../../firmware/README.md#motor-power-isolation-rule) remains in force.
>
> Throughout, four views are kept apart: **AS IMPLEMENTED** (what the repository contains at the
> inspected commit), **AS DESIGNED** (what this document proposes), **IMPLEMENTATION GAP** (the
> difference) and **VERIFICATION STATUS** (what evidence exists). Existing code is never presented
> as satisfying a V2 requirement unless evidence shows that it does.

---

## Contents

- **[Part I — System definition](#part-i--system-definition)**
  - [1. Document control and revision history](#1-document-control-and-revision-history)
  - [2. Purpose, scope, assumptions and exclusions](#2-purpose-scope-assumptions-and-exclusions)
  - [3. Owner decision register and governing engineering decisions](#3-owner-decision-register-and-governing-engineering-decisions)
  - [4. System context and system boundaries](#4-system-context-and-system-boundaries)
  - [5. Concept of operations](#5-concept-of-operations)
  - [6. Functional decomposition and use cases](#6-functional-decomposition-and-use-cases)
  - [7. System and software requirements](#7-system-and-software-requirements)
- **[Part II — Architecture](#part-ii--architecture)**
  - [8. Logical software architecture](#8-logical-software-architecture)
  - [9. Physical deployment architecture](#9-physical-deployment-architecture)
  - [10. ROS package architecture](#10-ros-package-architecture)
  - [11. ROS runtime architecture](#11-ros-runtime-architecture)
  - [12. Hardware–software interface architecture](#12-hardwaresoftware-interface-architecture)
- **[Part III — Detailed subsystem designs](#part-iii--detailed-subsystem-designs)**
  - [13. Mobility and motor control](#13-mobility-and-motor-control)
  - [14. Sensor Nano integration](#14-sensor-nano-integration)
  - [15. Battery measurement and power-management policy](#15-battery-measurement-and-power-management-policy)
  - [16. Robot state estimation and TF architecture](#16-robot-state-estimation-and-tf-architecture)
  - [17. Mapping and navigation](#17-mapping-and-navigation)
  - [18. RGB-D perception](#18-rgb-d-perception)
  - [19. Thermal perception](#19-thermal-perception)
  - [20. Acoustic perception](#20-acoustic-perception)
  - [21. Cognition and multimodal fusion](#21-cognition-and-multimodal-fusion)
  - [22. Mission management](#22-mission-management)
  - [23. Safety supervision and motion authorization](#23-safety-supervision-and-motion-authorization)
  - [24. Structured persistence and reporting](#24-structured-persistence-and-reporting)
  - [25. Operator interface](#25-operator-interface)
- **[Part IV — Cross-cutting engineering design](#part-iv--cross-cutting-engineering-design)**
  - [26. Configuration and calibration architecture](#26-configuration-and-calibration-architecture)
  - [27. Timing, synchronization and communications](#27-timing-synchronization-and-communications)
  - [28. Computing resource and performance budgets](#28-computing-resource-and-performance-budgets)
  - [29. Start-up, shutdown and degraded operation](#29-start-up-shutdown-and-degraded-operation)
  - [30. Deployment and runtime identity](#30-deployment-and-runtime-identity)
  - [31. Simulation, development and verification infrastructure](#31-simulation-development-and-verification-infrastructure)
- **[Part V — Verification and transition](#part-v--verification-and-transition)**
  - [32. Verification and validation strategy](#32-verification-and-validation-strategy)
  - [33. Hardware–software traceability](#33-hardwaresoftware-traceability)
  - [34. Existing-to-target implementation disposition](#34-existing-to-target-implementation-disposition)
  - [35. Implementation gap register](#35-implementation-gap-register)
  - [36. Open decisions, provisional parameters and verification obligations](#36-open-decisions-provisional-parameters-and-verification-obligations)
  - [37. References and evidence index](#37-references-and-evidence-index)
  - [Appendix A — Interface definition sketches](#appendix-a--interface-definition-sketches)
  - [Appendix B — Figure index](#appendix-b--figure-index)
  - [Appendix C — Derivations and numerical checks](#appendix-c--derivations-and-numerical-checks)
  - [Appendix D — Where the assignment's required content is addressed](#appendix-d--where-the-assignments-required-content-is-addressed)

---

# Part I — System definition

## 1. Document control and revision history

### 1.1 Identification

| Field | Value |
|---|---|
| Document | `docs/design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md` |
| Revision | **2 — Approved System and Software Design**; **2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline** (accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113); **2.2 — Accepted IF-ROS-26 subscriber QoS clarification** (owner decision OD-INC2-01; prepared in INC-2B; accepted by the owner on 2026-12-12 in INC-2C, PR #118) |
| Date | 2026-12-06 (Revision 2 approved; Revision 2.1 administrative amendment accepted; Revision 1: 2026-12-06; Revision 0: 2026-12-05; Revision 2.2 accepted: 2026-12-12) |
| Assignment | Engineering Baseline Refresh (EBR) Prompt 3; revised under Prompt 3B (owner dispositions of the independent review, §3.4); finalized and approved under Prompt 3C |
| Revision baseline | Revision 0 draft commit `044ff641687d90dcaed87c49a8e91d31f161668a` on branch `ebr/v2-system-software-design` (draft PR #62). Revision 1 (`675bac8`) is a targeted revision of that draft, not a regeneration; Revision 2 applies the final review corrections (SRB-01) and the reconciliation with hardware Revision 2 |
| Source-inspection commit | `d85090dff6fcf5b85a97d888ebbfbef2354b5efe` (`main`, identical to `origin/main`, clean working tree when inspected). All "AS IMPLEMENTED" statements and all file/line citations refer to this commit |
| Hardware baseline | [`BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md`](BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md), **Revision 2 — Approved** (limited errata revision ERR-HW-01, ERR-HW-02, SRB-02, approved 2026-12-06 and merged with this document through PR #62; Revision 1 approval commit `5b1fc48`, merged by PR #61 at `d85090d`). Section numbering is unchanged between hardware Revisions 1 and 2. Cited here as **HW §n** |
| CAD-to-ROS baseline | tag `billiebot-cad-ros-baseline-v1.0.0` → `96348de`; guard mode `ebr-strict`; 18 protected operational files (§16.6) |
| Firmware inspected | Motor Nano **RevB** source `firmware/motor_nano/RevB/ROSArduinoBridge/`; Sensor Nano `firmware/sensor_nano/sensor_nano.ino`. The firmware build installed on the Motor Nano is **not established** (VO-01) |
| Figures | Inline Mermaid; SVG figures and their editable source in [`figures/software_v2/`](figures/software_v2/) |
| Supersedes | Nothing. The V1 documents under `docs/md/` and the Pre-Hardware Integration Plan Rev 2 remain historical reference inputs; they are neither modified nor archived by this work. *Revision 2.1:* EBR Prompt 5 later removed the superseded V1 documents and the Rev 2 plan from the active repository and relocated the bench records to `docs/historical_bench_testing/`; references to removed documents are historical references at commit `30073c4` |
| Approval | **Approved by the owner on 2026-12-06** (Prompt 3C), after independent engineering review of Revision 1 accepted the architecture subject to targeted final corrections (SRB-01, SRB-02, ERR-HW-01, ERR-HW-02), all of which are applied; merged through PR #62. Revision 2.1: administrative amendment accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113, after independent review; it is not a substantive revision. These are the owner's document approvals, not independent GitHub reviewer approvals. Revision 2.2: interface clarification of IF-ROS-26 (Table 11-2) accepted by the owner on 2026-12-12 in INC-2C (PR #118, OD-INC2C-05) after independent review; the Q-LATCHED profile, message definitions, interface version 2.0.0 and all other interfaces are unchanged |
| Approval scope | The V2 system and software design baseline and the input to implementation planning (Prompt 4). **Not** implementation, verification, qualification of the integrated system, deployment qualification, commissioning readiness or authorization of physical operation. The physical qualification obligations, DD-01 prerequisites and verification objectives remain open and binding |

### 1.2 What this revision is and is not

| It is | It is not |
|---|---|
| A proposed V2 requirements baseline, architecture, interface contracts, subsystem designs, analyses and verification objectives | An implemented, verified or qualified design (it is an approved *design*, Revision 2) |
| A source-backed assessment of the existing software against that design | A claim that existing software satisfies V2 |
| The input to the Prompt 4 backlog refresh (§35 gap register) | A work-package sequence, an Integration Plan or a commissioning procedure |
| A record of what must be verified and under which preconditions | Authorization to perform any verification |

### 1.3 Authority hierarchy

When sources conflict, the higher entry governs. A conflict is never resolved silently by weakening
an approved decision; it is recorded as a gap (§35) or an open item (§36).

1. The approved Hardware and Electrical Design — the physical and electrical interface contract.
2. Explicitly accepted owner decisions — mission scope, operational behaviour, architectural direction (§3.1).
3. Previously accepted EBR decisions, with their original conditions (§3.2).
4. The approved CAD-to-ROS baseline — nominal geometry and protected operational configuration.
5. Source code — what is implemented, not what is required or correct.
6. Historical test evidence — only what was demonstrated under its documented configuration.
7. Historical V1 documents — reference only.
8. Proposals and calculations in this document — identified as such.

### 1.4 Evidence and status classification

Every material statement carries, explicitly or by the heading it sits under, one of the evidence
classes below. Design status and verification status are separate fields; a proposal can be
well-evidenced and still unverified.

| Tag | Class | Meaning |
|---|---|---|
| **[APP]** | Approved | Established by the approved hardware design, the approved CAD baseline or an accepted owner decision |
| **[IMP]** | As implemented | Present in source or committed configuration at the inspection commit. Says nothing about correctness or about what runs on the robot |
| **[HIS]** | Historically demonstrated | Shown by a recorded test, valid only for the tested hardware and software configuration |
| **[OWN]** | Owner-reported | A measurement or observation reported by the owner whose primary record (raw data, manifest, report) is not in the repository. Used as stated, with its provenance; never upgraded to [HIS] |
| **[DER]** | Analytically derived | Computed in this document from stated inputs; not a measurement |
| **[PRO]** | Proposed | Design defined by this document (approved as a design in Revision 2); not implemented, not verified |
| **[PRV]** | Provisional | A value placed to make the design concrete. Not an acceptance value; needs characterization before use |
| **[UNV]** | Unverified | Documented, configured or assumed, but not confirmed on the V2 hardware or target environment |
| **[N/P]** | Not provided | Information the design needs that no available source supplies |
| **[DEF]** | Deferred | Deliberately left to a later, separately authorized activity |
| **[EXC]** | Excluded | Outside the approved V2 scope |

**Requirement status fields** (§7, §32):

| Field | Code | Meaning |
|---|---|---|
| Implementation | **NI** | Not implemented |
| | **PI** | Partially implemented, or implemented in a form that does not meet the requirement |
| | **CF** | A conflicting implementation exists (the code does the opposite of the requirement) |
| | **IU** | Implemented in substance; unqualified for V2 |
| Verification | **NV** | No verification evidence |
| | **AN** | Analysis in this document only |
| | **HD** | Historically demonstrated in part, under a configuration that differs from V2 |

No requirement in this revision has the status "verified".

Source citations take the form `path` L*a*–*b*, always at the inspection commit. ROS packages live
under `billiebot_ws/src/`; that prefix is omitted in running text after first use in a section.

### 1.5 Identifier scheme

| Prefix | Meaning | Defined in |
|---|---|---|
| `V2D-MD/AD/PD/SA/ED-nn` | The 30 owner decisions of Prompt 3. Namespace-qualified (`V2D-`) so that `V2D-AD-01` cannot be confused with the historical Integration Plan AD identifiers | §3.1 |
| `EBR-F01…F10` | Accepted EBR findings and dispositions | §3.2 |
| `HF-nn`, `VO-nn`, `DD-01`, `SH-nn`, `DX-nn`, `CP-nn` | Identifiers of the approved hardware design, used unchanged | HW §24, App. A, §19, §22, §20 |
| `V2-<AREA>-nnn` | V2 requirements. Areas: SYS, MOB, PWR, NAV, PER, COG, MSN, SAF, DAT, IF, CFG, DEP, HMI, OPS (operations: start-up, shutdown, timing, health), SIM (simulation and development) | §7 |
| `SVO-<AREA>-nnn` | Software verification objective for the requirement with the same suffix | §32 |
| `IF-ROS-nn`, `IF-SER-MN`, `IF-SER-SN`, `IF-HTTP-nn`, `IF-FILE-nn` | Interface contracts | §11, §12 |
| `AN-nn` | Engineering analyses | §1.6 |
| `TS-nn` | Trade studies | §8.5 |
| `P-<AREA>-nn` | Engineering parameters | §26.7 |
| `FLT-…` | Software fault conditions | §23.6 |
| `DG-nn` | Degraded-operation cases | §29.3 |
| `IG-nnn` | Implementation gaps (temporary, for Prompt 4) | §35 |
| `TD-nn`, `PC-nn`, `OQ-nn`, `DB-nn`, `ERR-HW-01`, `ERR-HW-02` | Technical decisions resolved here; proposed design choices and their dispositions; owner questions and their resolutions; design blockers; hardware-document errata (Figure 18; battery evidence) | §36 |
| `SR-nn`, `SRB-nn` | Findings of the independent reviews of Revision 0 (SR) and Revision 1 (SRB), with the owner's dispositions | §3.4 |
| `DFR-nn` | Deferred engineering refinements (not initial V2 requirements) | §36.9 |
| `PQR` | Physical qualification record (the versioned record that connects physical qualification to motion authorization) | §23.9 |
| `SC-nn`, `MV-01` | Characterization needs created by this design; the end-to-end mission validation scenario | §36.5, §32.6 |
| `Figure SW-nn` | Figures of this document | Appendix B |

V1 requirement identifiers (`SYS-PLT-…`, `SYS-FND-…`, `GAP-nn`) and V1 issue numbers are **not**
migrated (EBR-F08). Where an existing GitHub issue is relevant it is cited by number in §35 only.

### 1.6 Analysis index

| ID | Analysis | Section |
|---|---|---|
| AN-01 | Differential-drive kinematics | §13.5 |
| AN-02 | Motor command conversion, quantization and saturation | §13.6 |
| AN-03 | Combined linear/angular velocity limits | §13.7 |
| AN-04 | Encoder calibration sensitivity | §13.8 |
| AN-05 | Wheel odometry integration and uncertainty | §16.5 |
| AN-06 | Battery ADC conversion and uncertainty | §15.4 |
| AN-07 | Battery policy: thresholds, sag, converter-input constraints | §15.6 |
| AN-08 | Command timing: watchdogs, authorization expiry, firmware timing | §23.8 |
| AN-09 | Sensor timing: rates, latency, freshness | §27.3 |
| AN-10 | TF geometry and time-consistent transformation | §16.7 |
| AN-11 | Small-animal obstacle coverage: sensor geometry, blind regions, swept volume | §17.7 |
| AN-12 | Observation poses: standoff, visibility, feasibility | §22.8 |
| AN-13 | RGB-D localization: depth validity and spatial uncertainty | §18.6 |
| AN-14 | Thermal sensing: spatial sampling and association limits | §19.5 |
| AN-15 | Acoustic processing: window overlap, aggregation, relative amplitude | §20.5 |
| AN-16 | Motion classification: position noise, filtering, ego-motion | §21.6 |
| AN-17 | Computing resources: CPU, GPU, memory, network | §28 |
| AN-18 | Data persistence: record generation and storage | §24.8 |
| AN-19 | Reporting: validity-aware interval aggregation and coverage | §24.9 |

Each analysis follows the same ten-point structure: objective; governing equations; variables and
units; input sources; parameter status; assumptions; numerical examples; uncertainty and
limitations; design consequences; outstanding characterization.

### 1.7 Conventions

- Coordinates follow REP-103 and REP-105: `base_link` x forward, y left, z up; angles in radians
  unless marked; SI units.
- "Shall" marks a requirement (only inside §7). "Proposed" marks a design choice of this document.
- "Dog", "the dog" and "Billie" are used as follows: the software detects *a dog* (generic class);
  the operating assumption is that the one dog in the home is Billie (V2D-MD-03). No software
  function identifies an individual animal.
- "Software stop" always means a commanded, software-executed stop. It is never called an
  emergency stop (HF-20).
- Private data is excluded: no network addresses, credentials, account names, personal paths,
  residential map content or private engineering records (EBR-F07). Where the repository itself
  contains such data, the fact is recorded without reproducing the data (§35, IG-070 to IG-072).

### 1.8 Revision history

| Rev | Date | Change |
|---|---|---|
| 0 | 2026-12-05 | First draft for independent engineering review and owner review (commit `044ff64`) |
| 1 | 2026-12-06 | (Draft, `675bac8`.) Prompt 3B targeted revision. Battery evidence reconciled (measured historical error ≈ +0.19 V / +1.7 % distinguished from the hypothetical +15.1 % nominal-configuration bias; ERR-HW-02 proposed). Owner dispositions of SR-01 to SR-12, PC-01 to PC-11 and OQ-01 to OQ-06 incorporated (§3.4): physical qualification record and activity-specific commissioning permissions; battery calibration as a motion precondition and removal of the 10 s invalid-data allowance; relaxed connectivity-based supervision; lease limitations stated; timing estimates classified; Billie's approximate dimensions; observation-pose consistency corrections; mission cancellation revokes motion authority first; override expiry during operation; dependency closures recomputed; `STATIONARY` redefined; conservative degraded-operation policy. Deferred refinements registered (§36.9). Full-document consistency review |
| 2 | 2026-12-06 | **Approved** (Prompt 3C; PR #62). SRB-01: proximity-hold condition C13 polarity made explicit (C13 is satisfied when the hold is inactive; an active hold selects the `ZERO` envelope and is never by itself an authorization to move); the hold is owned by the supervisor, outlives the mission that set it, and is released only by valid clearance or by the operator's area-clear confirmation when no current valid observation contradicts it (§22.4, §22.6, §23.4, R-4; V2-MSN-010, V2-SAF-016; new verification objective). Reconciled with hardware design Revision 2: ERR-HW-01 and ERR-HW-02 applied there and closed here (§3.3, §36.6). No new requirement, architecture or owner decision |
| 2.1 | 2026-12-06 | **Accepted administrative amendment to approved Revision 2 engineering baseline** (prepared in EBR Prompt 5; accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113). The substantive Revision 2 design is unchanged. Frozen-register notice added to §35; §35.4 marked historical; references to documents removed from the active repository made historical references at commit `30073c4` (§1.1, §25.2, §34.2); bench-record paths updated to `docs/historical_bench_testing/` (§15.2, §37.3). No requirement, decision, verification objective, DFR or design content changed |
| 2.2 | 2026-12-12 | **Accepted interface clarification** under owner decision OD-INC2-01 (prepared in INC-2B; accepted by the owner on 2026-12-12 in INC-2C, PR #118, decision OD-INC2C-05). Table 11-2, IF-ROS-26 only: the publisher keeps Q-LATCHED; subscribers use reliable, transient local, keep last 10, because each host publishes its own latched identity on the one topic and a keep-last-1 subscriber can keep only one of them; consumers keep each host's identity separately. The Q-LATCHED profile (§11.3), the message, the interface version and every other interface are unchanged. No requirement, verification objective or DFR changed |

---

## 2. Purpose, scope, assumptions and exclusions

### 2.1 Purpose

BillieBot V2 is an **autonomous observation and monitoring robot**, not an autonomous behavioural
intervention robot [APP, V2D-MD-01]. Its mission is to execute operator-initiated autonomous
missions inside an indoor residence to locate Billie, observe and classify her basic observable
activity, reposition selectively when justified, record structured observations and events, and
generate daily activity summaries, while representing uncertainty explicitly and minimizing
disturbance.

This document defines the system and software that would do so: requirements (§7), architecture
(§8–§12), subsystem designs (§13–§25), cross-cutting design (§26–§31), verification objectives
(§32–§33) and the transition from the existing software (§34–§36).

### 2.2 Scope of the V2 design

| In scope [APP, Prompt 3 §8] | Where |
|---|---|
| Indoor mapping and map reuse; localization in a known map | §17 |
| Differential-drive mobility | §13 |
| Autonomous waypoint navigation, obstacle avoidance, bounded recovery | §17 |
| Operator-initiated patrol and sequential waypoint search | §22 |
| Bounded observation interruptions during patrol, and patrol resumption | §22 |
| Generic RGB dog detection; stereo-depth localization when valid | §18 |
| Thermal candidate detection and corroboration | §19, §21 |
| Barking-episode and loud-noise detection | §20 |
| Deterministic multimodal observation fusion; basic motion classification | §21 |
| Selective observation-pose selection and repositioning; passive stationary monitoring | §22 |
| Connectivity-based operator supervision with the owner nearby; mission cancellation; explicit mission outcomes | §22, §25 |
| Independent software safety supervision | §23 |
| Structured persistence and automated daily reporting | §24 |
| Health monitoring and diagnostics | §29 |
| Controlled configuration and calibration | §26 |
| Target-specific deployment | §30 |
| Offline, simulated and physical verification architectures | §31, §32 |

### 2.3 Exclusions

Excluded, deferred or not required for the V2 MVP [EXC unless marked]. No required function may
depend on any of them (V2-SYS-010, V2-SYS-015).

| Excluded capability | Consequence for existing software |
|---|---|
| Individual recognition or re-identification of Billie | None exists; identity is an assumption field only (§21) |
| Continuous dog following or pursuit | `ApproachDog` action and server are excluded (§22.2) |
| Scheduled, sensor-triggered or inactivity-triggered mission initiation | No such trigger is designed; start-up never starts a mission (V2-SYS-002) |
| Dynamic waypoint prioritization (last-known location, acoustic, thermal, probabilistic, information gain) | The `ReorderPatrol` concept in the historical behaviour tree is excluded |
| Thermal-only confirmation of presence or identity | The thermal-only "RESTING" rule is removed (§21.2) |
| Definitive acoustic source identification; individual bark counting | Episodes with attribution uncertainty only (§20) |
| Sleeping, eating, playing; emotion and stress inference | `SLEEPING`, `RESTING`, `EATING`, `stress_proxy` are removed (§21.2) |
| Behavioural intervention, speech, audio playback, treat dispensing | `Speak`, `DispenseTreat`, `speaker_node`, `Retreat` are excluded (§10.4) |
| Behaviour AI, reinforcement learning, custom multimodal models | No placeholders are designed (§8.6) |
| Operational retention of raw audio, video, thermal frames or image snapshots | Snapshot path removed; engineering capture is a separate controlled mode (§24.10) |
| Unattended or unsupervised missions | A supervision session with a live connection to the operator workstation is a motion precondition (§23, §25.4) |
| Docking, charging, mandatory return-to-home | Not designed |
| Comprehensive web dashboards; cloud control; external AI services | The operator console is a single local page (§25) |
| Excluded hardware: Pi Camera Module 3 NoIR, speaker, amplifier, treat dispenser | `noir_cam_node`, `speaker_node`, `speak_server`, `dispense_treat_server` are not part of any operational profile |

### 2.4 Assumptions

| ID | Assumption | Status | If false |
|---|---|---|---|
| AS-01 | One dog lives in the operating environment | [APP] V2D-MD-03 | Multiple-detection handling flags ambiguity (§21.5); reports are marked |
| AS-02 | Missions run only while the owner is physically nearby and supervising, by direct observation of the robot, telemetry (Foxglove, the console) or both. The software does not verify presence or attention; it verifies only the connection to the operator workstation (§25.4) | [APP] V2D-AD-05 as clarified by OQ-02 (§3.4) | Operation without a nearby supervisor is outside the operating concept and not permitted |
| AS-03 | Jetson and Pi communicate over the external Wi-Fi router only; there is no wired link | [APP] HW §16 | — |
| AS-04 | The Jetson runs Ubuntu 22.04 (JetPack 6) with native ROS 2 Humble; the Pi 5 runs ROS 2 Humble inside an Ubuntu 22.04 container | [UNV] documented in `docs/md/INSTALLATION_AND_SETUP.md`; installed state not established | §28.2, §30 |
| AS-05 | The operating environment is a single-level indoor residence with a 2-D occupancy map | [UNV] | Navigation design assumes planar motion |
| AS-06 | The operator workstation is the owner's MacBook Pro, the sole intended workstation, with a current web browser on the robot's local network | [APP] OQ-03 (§3.4) | Console delivery changes (§25.3) |
| AS-07 | Billie's approximate dimensions are the owner's measurements: standing height to back ≈ 254 mm (10 in), lying height ≈ 127 mm (5 in), body length ≈ 406 mm (16 in), body width ≈ 152 mm (6 in), nose-to-tail ≈ 610 mm (24 in) (P-ENV-01 to P-ENV-05) | [OWN] OQ-01 (§3.4); approximate, not qualified maximum dimensions | Coverage and standoff analyses remain parametric (§17.7, §22.8); more accurate measurements may replace these |
| AS-08 | The local network is a controlled private home network whose participants are trusted, and the owner's MacBook Pro is the only operator workstation; DDS traffic and the console are not exposed beyond it | [UNV] operating assumption (SR-09, §3.4) | Message authentication and transport encryption, which V2 does not provide, would become necessary (§23.10, §25.3); additional hardening is a deferred refinement (DFR-05) |

### 2.5 Constraints inherited from the hardware design

The complete disposition of HF-01 to HF-22, HF-10a, HF-10b, VO-01 to VO-29 and DD-01 is in §33. The
constraints that shape the architecture most are:

- **Peripheral allocation is fixed** [APP]: Motor Nano, Sensor Nano, RPLidar A1 and OAK-D Lite on
  the Jetson; MLX90640 and ReSpeaker XVF3800 on the Pi 5.
- **The software stop is the only motor-specific stop** [APP, HF-20]. There is no independent
  motor-power isolation, no defined start-up/reset state of the L298N inputs, no qualified emergency
  stop and no motor-power-present feedback (HF-18). Nothing in this design substitutes for them.
- **Closed-loop motor commands are blocked** until wheel identity, direction and encoder sign are
  verified with the corrected J4 harness [APP, HF-03, VO-06].
- **The Sensor Nano is the sole battery measurement source** and measures pack voltage only
  [APP, HF-08, HF-09, HF-11]. Its historical bench characterization showed an over-reading of
  ≈ +0.19 V (≈ +1.7 %) with the characterized divider ratio; the often-quoted ≈ +15.1 % is a
  **predicted** bias that the nominal constants would produce, not a measured error (§15.4). No
  V2 battery calibration is accepted yet.
- **Physical qualification is a record, not an inference** (§23.9): motor direction, encoder sign,
  installed firmware, start-up behaviour and electrical prerequisites are established by physical
  activities and recorded; successful software start-up establishes none of them.
- **Opening a serial port resets a Nano** [APP, HF-06]; both Nanos use CH340 bridges that may be
  indistinguishable by USB identity (HF-07, VO-11).
- **Nominal geometry**: wheel radius 0.034 m, wheel separation 0.310 m [APP]; 2000 counts per wheel
  revolution is a historical V1 value, not a V2 calibration (HF-05).

---

## 3. Owner decision register and governing engineering decisions

### 3.1 The 30 owner decisions (binding)

These decisions were approved by the owner in preparation for Prompt 3. They are inputs, not
proposals; this document does not reopen them. "Kind" distinguishes a mandatory requirement (M), an
architectural preference (P: follow unless a trade study justifies a departure flagged for owner
review), a permission (X) and a conditional capability (C).

| ID | Opt. | Approved decision | Kind | Realization in this design | Requirements |
|---|---|---|---|---|---|
| V2D-MD-01 | A | Autonomous observation, classification, logging and daily reporting | M | §21, §24 | V2-SYS-003, -004; V2-DAT-011 |
| V2D-MD-02 | B | Find, observe and selectively reposition | M | §22.6–§22.8 | V2-SYS-003, -007; V2-MSN-006…010 |
| V2D-MD-03 | A | Generic dog detection with an explicit single-dog operating assumption | M | §18.4, §21.5 | V2-SYS-005; V2-PER-001; V2-COG-011 |
| V2D-MD-04 | A | Basic observable states and events: moving, stationary, barking | M | §21.4 | V2-COG-002, -008, -009 |
| V2D-MD-05 | A | Operator-initiated patrol and search missions only | M | §22.4, §25 | V2-SYS-001, -002; V2-MSN-001 |
| V2D-MD-06 | A | Structured event and observation records only | M | §24 | V2-SYS-008; V2-DAT-002, -018; V2-PER-014, -015 |
| V2D-AD-01 | B | Pause patrol for bounded observation on detection, then resume | M | §22.5 | V2-MSN-004, -019 |
| V2D-AD-02 | A | Fixed sequential waypoint search | M | §22.5 | V2-MSN-005, -018 |
| V2D-AD-03 | B | Select suitable observation poses; reposition only when justified | M | §22.7, §22.8 | V2-MSN-007, -008, -009 |
| V2D-AD-04 | B | Passive stationary sensing, classification and structured logging | M | §22.6, §29.4 | V2-MSN-006; V2-OPS-005 |
| V2D-AD-05 | A | Active operator supervision for initial V2 acceptance | M | Realized as the connectivity-based supervision contract with the owner nearby (OQ-02 resolution, §3.4): §23.5, §25.4 | V2-SYS-009; V2-SAF-006, -009; V2-HMI-002 |
| V2D-AD-06 | A | Stop at a suitable permitted location and return to idle after normal termination | M | §22.9 | V2-MSN-015, -016 |
| V2D-PD-01 | A | Valid RGB dog detection is primary; thermal and audio are supporting evidence | M | §21.3 | V2-COG-003, -004 |
| V2D-PD-02 | B | Thermal candidate detection plus spatial and temporal corroboration of RGB detections | M | §19, §21.3 | V2-PER-011, -012; V2-COG-005 |
| V2D-PD-03 | A | Consolidated barking episodes and loud-noise events | M | §20.4 | V2-PER-017, -018 |
| V2D-PD-04 | A | Bark events with explicit attribution uncertainty | M | §20.4, §21.3 | V2-PER-020; V2-DAT-014 |
| V2D-PD-05 | A | Reliable moving/stationary classification while the robot is stationary; moving-robot classification conditional on validated ego-motion compensation | M / C | §21.4, AN-16 | V2-COG-008 |
| V2D-PD-06 | A | Independent sensor processing with deterministic observation-level fusion, tracking and validity rules | M | §21 | V2-SYS-014; V2-COG-001, -014 |
| V2D-SA-01 | B | Selective restructuring with justified reuse, refactoring and redesign | X | §34 dispositions | — |
| V2D-SA-02 | B | Prefer Jetson for authoritative dog state and mission; Pi for auxiliary sensing, storage and reporting | P | **Followed** (TS-01, TS-05) | V2-COG-001; V2-DAT-001 |
| V2D-SA-03 | B | Justified package splits, additions and consolidations permitted | X | §10.3 | V2-DEP-002 |
| V2D-SA-04 | B | Clean V2 interface contracts with coordinated migration | M | §11, §11.6 | V2-IF-001…009 |
| V2D-SA-05 | A | Prefer a hierarchical finite-state machine for mission logic; Nav2 keeps its behaviour trees | P | **Followed** (TS-02) | V2-MSN-003 |
| V2D-SA-06 | B | Lightweight local operator console plus RViz for engineering | M | §25 (TS-09) | V2-HMI-001…010 |
| V2D-ED-01 | B | Comprehensive, implementation-oriented design with risk-proportional detail | M | This document | — |
| V2D-ED-02 | B | Clean, uniquely identified V2 requirements baseline with traceability | M | §7, §32 | — |
| V2D-ED-03 | B | SysML-style views in Markdown and version-controlled figures | M | Appendix B | — |
| V2D-ED-04 | B | Detailed interface contracts, quantitative analyses, parameter provenance, explicit unknowns | M | §11, §12, §1.6, §26.7 | — |
| V2D-ED-05 | B | Requirements-level verification matrix, environments, proposed criteria, hardware-obligation traceability | M | §32, §33 | — |
| V2D-ED-06 | B | One authoritative design document; GitHub Issues becomes the backlog in Prompt 4 | M | No separate registers are created; §35 is temporary | — |

**Compliance statement.** Neither architectural preference is departed from. V2D-SA-02 and V2D-SA-05
were each evaluated by trade study (§8.5, TS-01 and TS-02) and are followed. No owner decision is
weakened, extended or reinterpreted. The Prompt 3B owner dispositions (§3.4) clarify how some of
these decisions are realized — notably V2D-AD-05 — and do not replace any of them.

**Interpretations fixed by the owner and preserved here:**

- Operator initiation authorizes a *bounded mission*, not each navigation action inside it.
- The robot never starts a navigation mission from a detection, a schedule or inactivity.
- Nav2 may replan the path to an authorized waypoint; the waypoint *order* is fixed.
- Selective repositioning never becomes pursuit or continuously regulated following.
- The "stop at a suitable location" objective of normal termination never justifies continued
  motion after a safety-critical fault.
- The non-equivalences of §21.1 hold: detection is not localization; detection is not motion; a
  warm region is not a dog; apparent temperature is not a behavioural or emotional state; a bark
  class is not attribution to Billie; no detection is not absence; a past location is not a current
  location; a model score is not a calibrated probability.

### 3.2 Accepted EBR findings (binding, with their conditions)

**Recovery of original conditions.** The dispositions below were recovered from the Prompt 3
assignment, the local EBR-00 baseline refresh plan (Rev 1) and the local Corrective Actions Report
(Prompt 1/1B). The original independent-review record that numbered these findings and its
"Sections 11, 12 and 14" **was not located** among the available local records. The owner supplied
additional recovered context for Findings #6, #9 and #10 with the Prompt 3B assignment; it is
incorporated in the rows for EBR-F06, EBR-F09 and EBR-F10 and marked as such. A further focused
search of the repository and the local EBR record folders (2026-12-06, §37.3) found no verbatim
review conditions; it found only the Corrective Actions Report's carry-forward lists for these
three findings, which are follow-on work items rather than conditions and are already reflected
(Finding #6 items belong to the Integration Plan; Finding #9 items in §10, §30 and TS-15; Finding
#10 items in §13.6–§13.8 and VO-07). The dispositions below are therefore the known dispositions;
no additional conditions have been invented, and the verbatim historical conditions remain an
acknowledged evidence limitation. These decisions are not reopened.

| ID | Finding and accepted disposition | Conditions preserved | Effect on this design |
|---|---|---|---|
| EBR-F01 | Motor firmware documentation. RevB is the applicable family for PCB RevA | RevA firmware is never a fallback for PCB RevA | §12.3, §13; V2-MOB-017 |
| EBR-F02 | The repository is the comprehensive source of truth for hardware artifacts and configuration authority | Imported hardware artifacts are not altered | No KiCad, PCB, wiring or manufacturing file is touched; the design cites them |
| EBR-F03 | **Option C+** geometry and calibration architecture: `temporary_override > accepted_calibration > nominal` | Overrides are local, traceable and expiring; accepted calibration is approved and versioned; overrides cannot silently modify nominal geometry or bypass safety; effective values are consistent across consumers; conflicting, invalid, stale or incompatible calibration has defined handling; no historical candidate is promoted without approval; runtime realization is documented, not implemented | §26; V2-CFG-001…011 |
| EBR-F04 | Duplicate engineering artifacts: dispositions and quarantine preserved | Not reopened | No duplicate or quarantined artifact is used as evidence |
| EBR-F05 | Build and test-discovery corrective actions preserved | They do not qualify V2 | The recorded regression (11/11 packages, 502/502 tests, development container) is cited as [HIS] only (§32.5) |
| EBR-F06 | Integration Plan disposition, Option C: a new V2 Integration Plan is written later; the Rev 2 plan is not revised | Recovered context (Prompt 3B): the Rev 2 plan is preserved as a historical reference; overlapping pre-hardware preparatory work may be absorbed into the EBR; applicable analyses and requirements are preserved; the reconciled V2 Integration Plan dispositions the original activities, obligations and acceptance criteria; completed work is not repeated unnecessarily. Verbatim "Section 11" text not recovered | No sequence, work package or commissioning step is defined here (§32.1); §32.5 and §36.5 identify completed work the Integration Plan can credit |
| EBR-F07 | Lean, public, single repository | No credentials, private engineering records or non-redistributable vendor material. **Owner decision OQ-04 (Revision 1):** residential maps, site network configuration and personal filesystem paths are accepted in the public repository; no removal and no history rewrite is required for them. Secrets (credentials, passphrases, tokens, private keys) are never published | §1.7; §26.6; IG-070 and IG-071 closed by the decision; IG-072 retained as a portability gap |
| EBR-F08 | Clean V2 baseline | V1 documents are not revised in place; V1 requirement and issue identifiers are not migrated | §7 uses new identifiers only |
| EBR-F09 | Selective deployment, Option C: six profiles — Jetson operational, Pi operational, Jetson commissioning, Pi commissioning, development, CI/simulation | A closure calculation is not qualification; clean-environment install, build, test and launch evidence is required. Recovered context (Prompt 3B): preserve the correction of the deployment dependency architecture; validate the intended closures; defer substantive bringup restructuring and deployment implementation to the authorized implementation phase. Verbatim "Section 14" text not recovered | §30 (closures recomputed in Revision 1, §30.2); V2-DEP-001…011 |
| EBR-F10 | Parameter-dependent motion limits, Option C | Limits derive from geometry, firmware timing, calibrated encoder resolution, motor capability and physical constraints; existing Nav2, approach and firmware limits are not automatically qualified. Recovered context (Prompt 3B): preserve the parameter-dependent motion-limit architecture and its calibration and verification requirements; motion limits are never qualified solely from historical configuration. Verbatim "Section 12" text not recovered | §13.6–§13.8; V2-MOB-002…005, -019; V2-NAV-016 |

### 3.3 Hardware decisions and the Figure 18 erratum

**DD-01 (Option A)** [APP]: retain the as-built hardware, defer the design of motor-safety
improvements to integration planning, preserve every prerequisite. This document does not design or
select a cut-off, isolation device, pull-down, emergency stop, battery protection or power
redistribution. A software watchdog, service, timeout, zero-speed command or navigation
cancellation is **not** a substitute for independent electrical safety (V2-SYS-013, §23.9).

**Connector handling** [APP, HW §19.1 rule 5, §19.2]: J5, J6 and the battery connectors are handled
only with the circuit de-energized and its safe state established. They are never an operator
control, never a means of stopping motion and never a response to a hazard. The master switch
removes all battery-derived power and is not a qualified emergency stop.

**ERR-HW-01 — Figure 18 (applied in hardware Revision 2; closed).** Hardware Revision 1, HW §19.3
Figure 18, retained wording that presented disconnecting the battery as a response to a hazard. Hardware
Revision 2 corrects the figure, its caption and the associated HW §9.8 and §19.2 wording: the
software stop, the required but unavailable independent physical response, the de-energized safe
state and connector handling are distinct states, and no connector or the master switch is
presented as a hazard response or emergency stop. This design never propagated the original wording
(§33.3).

**ERR-HW-02 — battery evidence and ADC reference provenance (applied in hardware Revision 2;
closed).** Hardware Revision 2, together with the review correction SRB-02, distinguishes the
measured rail (≈ 4.650 V), the inferred effective reference (≈ 4.573 V, a conversion parameter and
not a supply voltage or bound), the measured historical error (≈ + 0.19 V, + 1.7 %) and the
hypothetical nominal-configuration bias (≈ + 15.1 %), consistently with §15.2.

### 3.4 Owner dispositions of the independent reviews (Prompts 3B and 3C)

The independent review of Revision 0 raised findings SR-01 to SR-12. The owner dispositioned them,
the degraded-operation choice PC-08, the owner questions OQ-01 to OQ-06 and the proposed design
choices PC-01 to PC-11 in the Prompt 3B assignment [APP]. The independent review of Revision 1
accepted the architecture subject to targeted final corrections SRB-01 and SRB-02 and the two
hardware errata; the owner accepted them in the Prompt 3C assignment [APP] (last rows). They are
recorded once, here; other sections refer to this table. None reopens the 30 decisions of §3.1.

| Item | Owner disposition | Where realized |
|---|---|---|
| SR-01 | Accepted. A lightweight, versioned physical qualification record, associated with configuration and checked for readiness; activity-specific commissioning permissions; qualification never inferred from software initialization; no new hardware feedback; DD-01 unchanged | §23.9, §23.10; V2-SAF-022, -023; V2-MOB-016; IF-FILE-04; IG-116 |
| SR-02 | Accepted, with corrected battery evidence. Calibration, valid fresh data, established policy and power qualification are preconditions of all operational motion, manual included; the 10 s grace is removed; a conservative response; thresholds still by AN-07 | §15.2, §15.5–§15.7; V2-PWR-003, -009, -013; PC-07 |
| SR-03 / OQ-02 | Relaxed, connectivity-based supervision: owner nearby; heartbeat 0.5 s and time-out 2.0 s provisional; no mandatory attention confirmation; no autonomous hold-to-enable; optional non-blocking reminder ≈ 300 s; browser throttling not relied on; connectivity loss inhibits and latches; restoration resumes nothing; separate link indicators | §5.3, §25.4, §23.5; V2-SYS-009, V2-SAF-009, V2-HMI-002; PC-02 |
| SR-04 | Retain the first-pass ≈ 300 ms lease; acknowledge the limits of receipt-based timing; no elaborate epoch, replay or cryptographic mechanisms | §23.3; DFR-01 |
| SR-05 | Timing results are conditional analytical estimates, not worst-case bounds or stopping times; detailed refinement deferred | §23.8; DFR-02 |
| SR-06 / OQ-01 | Billie's approximate dimensions incorporated; lidar-plane intersection not inferred; refinements deferred | AS-07; §17.7 (AN-11), §18.6, §22.8; `P-ENV-01` to `-05`; DFR-03 |
| SR-07 | Retain deterministic observation-pose selection with five consistency corrections (target occupancy versus intervening obstacles; one selection policy; no feasible candidate means no motion; safety cancellation regardless of goal state; keep-out lifecycle) | §22.7, §22.8, §17.6; DFR-04 |
| SR-08 | Accepted. Cancellation revokes motion authority first, then cancels Nav2, then evaluates stop confirmation, then records the outcome | §22.10; Figure SW-20; V2-MSN-012 |
| SR-09 | Retain the lightweight command and session architecture; distinguish logical ownership from enforcement; no secrets in the repository; hardening deferred | §23.10, §25.3; AS-08; DFR-05 |
| SR-10 | Accepted. Override expiry during operation ends motion without changing values; precedence unchanged; dependency closures recomputed for all six profiles | §26.5, §10.3, §30.2; V2-CFG-012; TS-15 |
| SR-11 | `STATIONARY` means no motion above the characterized threshold over a valid interval; reporting refinements deferred | §21.4, §21.6; V2-COG-008; DFR-06 to -08 |
| SR-12 | A genuine end-to-end consistency review | Revision 1 as a whole; §7.18 |
| PC-08 | Conservative degraded-operation policy (table in §29.3) | §29.3; V2-SAF-021 |
| OQ-03 | The owner's MacBook Pro is the sole operator workstation; console, Foxglove and RViz may be used | AS-06; §25.3 |
| OQ-04 | Residential maps, site network configuration and personal paths accepted in the public repository; no removal or history rewrite; secrets never published | §3.2 (EBR-F07), §26.6; IG-070, -071 closed |
| OQ-05 | Hybrid governance: no protected-file change during the EBR; later, prefer new files and overlays where practical, change protected files only with explicit authorization and the required checks, keep the historical tag | §33.4; §36.7 |
| OQ-06 / PC-09 | Approximately 180 days of structured record retention, provisional, with a size cap | §24.6; `P-DAT-01` |
| PC-01 to PC-11 | Dispositions recorded in §36.3 | §36.3 |
| SRB-01 (review of Revision 1) | Accepted. Correct the proximity-hold polarity (C13) and keep an unresolved hold across mission boundaries, using the existing hold mechanism | §22.4, §22.6, §23.4, §17.7 R-4; V2-MSN-010, V2-SAF-016 (Revision 2) |
| SRB-02 (review of Revision 1) | Accepted. The inferred 4.573 V reference is not a supply voltage or bound; logic-supply calculations are illustrative | Hardware Revision 2 (§36.6) |
| ERR-HW-01, ERR-HW-02 | Accepted and authorized; applied in hardware Revision 2 | §3.3, §36.6 |

---

## 4. System context and system boundaries

### 4.1 Context

**Figure SW-01 — System context (AS DESIGNED).** The system of interest is the software on the
Jetson and the Pi together with the two Nano firmwares as they exist. The operator workstation
(the owner's MacBook Pro, OQ-03) hosts the console in a browser, Foxglove for telemetry viewing and,
for engineering, RViz. The owner supervises from nearby by direct observation, telemetry or both
(§25.4). Requirements: V2-SYS-001, -009, -011, -012.

```mermaid
flowchart LR
  OP["Owner / operator<br/>(physically nearby, supervising)"]
  DOG["Billie<br/>(observed, never commanded)"]
  ENV["Indoor residence<br/>floors, furniture, people"]
  subgraph WS["Operator workstation: owner's MacBook Pro"]
    BR["Browser: operator console page"]
    FG["Foxglove: telemetry viewing"]
    VZ["RViz, engineering only"]
  end
  subgraph ROBOT["BillieBot V2"]
    subgraph SOI["System of interest: software"]
      JET["Jetson software<br/>mobility, navigation, RGB-D,<br/>dog state, mission, safety supervision"]
      PI["Pi software<br/>thermal, acoustic,<br/>event store, daily report"]
    end
    MN["Motor Nano RevB<br/>firmware as committed"]
    SN["Sensor Nano<br/>firmware as committed"]
    HW["Sensors and actuators<br/>per approved hardware design"]
  end
  RT["External Wi-Fi router<br/>local network only"]
  OP -->|"mission request, supervision,<br/>cancel, software stop, fault clearing"| BR
  BR <-->|"HTTP and WebSocket"| JET
  VZ -.->|"read-only ROS topics"| JET
  FG -.->|"read-only telemetry"| JET
  JET <-->|"ROS 2 over CycloneDDS"| PI
  JET <-->|"USB serial 57600"| MN
  SN -->|"USB serial 115200, one-way"| JET
  MN --> HW
  HW --> SN
  HW -->|"lidar, OAK-D"| JET
  HW -->|"MLX90640, XVF3800"| PI
  HW -.->|"senses"| DOG
  HW -.->|"senses, moves in"| ENV
  PI -->|"daily report, read-only HTTP"| BR
  JET -.- RT
  PI -.- RT
  WS -.- RT
```

### 4.2 External entities

| Entity | Role | Interface | Notes |
|---|---|---|---|
| Operator | The owner. Starts, supervises and cancels missions; requests software stop; clears faults; reads reports | Operator console (§25) on the owner's MacBook Pro; Foxglove and RViz for viewing | Remains physically nearby whenever the robot may move (AS-02). The software verifies only the workstation connection (§25.4) |
| Billie | Observed | Sensors only | The robot has no means of, and no function for, influencing her |
| Residence | Operating environment | Lidar, cameras, wheels | The map is private data and is not part of the public repository (EBR-F07) |
| Router | Local network between Jetson, Pi and workstation | Wi-Fi | External infrastructure; no Internet dependence (V2-SYS-011) |
| Motor Nano, Sensor Nano | Embedded devices with committed firmware | Serial contracts (§12) | Firmware is not changed by this design; desirable firmware changes are listed as future proposals (§12.5) |

### 4.3 Boundaries

| Boundary | Inside the V2 software design | Outside (not designed here) |
|---|---|---|
| Electrical safety | Software stop, software motion authorization, software watchdogs | Motor-power isolation, defined start-up states, emergency stop, fuse and conductor suitability (DD-01; integration planning) |
| Firmware | Host-side contracts for the firmware as committed | Firmware changes (proposed only, §12.5) |
| Geometry | Use of approved nominal geometry; runtime realization of Option C+ | Changing `geometry.yaml` or any protected file |
| Commissioning | Verification objectives, prerequisites and environments | Procedures, sequence, authorization |
| Backlog | Gap register as input | GitHub Issues changes (Prompt 4) |

---

## 5. Concept of operations

### 5.1 Operating modes

The system has one authoritative **system mode**, owned by the safety supervisor (§23), and one
**mission state**, owned by the mission manager (§22). They are separate state machines.

| System mode | Meaning | Motion |
|---|---|---|
| `STARTING` | Nodes initializing; readiness not yet established | Inhibited |
| `MONITORING` | Passive sensing, dog-state estimation, logging and reporting; no mission | Inhibited |
| `MANUAL` | Operator drives the robot from the console (mapping, placing the robot) | Authorized for the manual source only, within the manual envelope |
| `MISSION` | An operator-authorized patrol or search is executing | Authorized for the navigation source only |
| `FAULT_LATCHED` | A safety fault is latched | Inhibited until the operator clears the fault and re-authorizes |
| `SHUTTING_DOWN` | Orderly shutdown in progress | Inhibited |

`MONITORING` is the default after start-up. Start-up never authorizes motion and never starts a
mission (V2-OPS-001).

### 5.2 Operational scenarios

| # | Scenario | Summary | Sections |
|---|---|---|---|
| OS-1 | Mapping (operator-supervised) | The operator opens a supervision session, enters `MANUAL`, drives the robot while SLAM Toolbox builds a map, saves the map with an identity. Routes and waypoints are then defined against that map | §17.4 |
| OS-2 | Localization setup | The operator selects a map; the robot localizes; the operator confirms the initial pose. No pose is assumed | §17.5 |
| OS-3 | Patrol | The operator requests a patrol of a named route. The robot visits the waypoints in order. If a dog is detected it stops, observes for a bounded time, optionally repositions once or twice if justified, then resumes the route. At the end it stops at the last waypoint and returns to `MONITORING` | §22.5 |
| OS-4 | Search | The operator requests a search of a named route. The robot visits the waypoints in the configured order, scanning at each. A confirmed detection ends the search part and starts a bounded observation; the mission then ends as *found*. If the route is exhausted the mission ends as *not found on this route* — which is not a statement that Billie is absent | §22.5 |
| OS-5 | Passive monitoring | With the robot stationary and no mission, sensing, dog-state estimation, acoustic episodes and logging continue wherever the sensors are valid | §29.4 |
| OS-6 | Cancellation and software stop | The operator cancels a mission (the mission's motion authority is revoked at once, navigation is cancelled, the stop is evaluated and the outcome recorded; not latched) or requests a software stop (immediate inhibit, latched) | §22.10, §23.5 |
| OS-7 | Daily report | Once per day, and on demand, a deterministic report is generated from the structured records and can be read from the console | §24.9 |
| OS-8 | Fault and re-authorization | After a latched fault the robot stays stopped. The operator reads the fault, resolves the cause, clears the latch and explicitly re-authorizes | §23.7, §25.5 |
| OS-9 | Shutdown | The operator requests shutdown; motion is inhibited, records are flushed, hosts shut down in order. The battery bus stays energized until the master switch is opened; that physical step and its sequencing are outside the software (§29.5) | §29.5 |

### 5.3 Operator role and supervision

BillieBot operates only while the owner is physically nearby; it is never operated unattended
(V2D-AD-05 as clarified by OQ-02, §3.4). The owner may watch the robot directly, view telemetry in
Foxglove or the console, or step away from the workstation while staying nearby. The software does
**not** verify the owner's presence or attention. What it requires is a **supervision session with a
live connection to the operator workstation**: an explicit operator action opens the session, the
console sends a heartbeat, and loss of that connection inhibits motion and ends or faults the active
mission (§25.4). No periodic attention confirmation and no continuous hold-to-enable are required for
autonomous missions; manual driving keeps its hold-to-run command freshness. An open SSH connection,
an RViz window or a Foxglove session does not establish supervision. The supervision session is a
software precondition for motion. It is not a hardware safety device, it does not make the software
stop an emergency stop and it does not replace the DD-01 physical prerequisites. The operator's
physical responsibilities during powered operation are an Integration Plan matter and are not
defined here.

### 5.4 What the robot does not do

It does not approach Billie to interact, follow her, reverse automatically because she approaches,
vocalize, play audio, dispense anything, start missions on its own, or draw behavioural or
emotional conclusions. When it cannot observe adequately it either repositions once within a
budget or stops observing and records why.

---

## 6. Functional decomposition and use cases

### 6.1 Use cases

**Figure SW-02 — Use cases (AS DESIGNED).** Requirements: V2-SYS-001…009, V2-HMI-001.

```mermaid
flowchart LR
  OP(["Operator"])
  TM(["Time of day"])
  subgraph UC["BillieBot V2 use cases"]
    U1(["UC-01 Map the environment"])
    U2(["UC-02 Localize in a known map"])
    U3(["UC-03 Run a patrol"])
    U4(["UC-04 Run a sequential search"])
    U5(["UC-05 Observe the dog, bounded"])
    U6(["UC-06 Reposition selectively"])
    U7(["UC-07 Cancel the mission"])
    U8(["UC-08 Request a software stop"])
    U9(["UC-09 Supervise: session and heartbeat"])
    U10(["UC-10 Review and clear a fault, re-authorize"])
    U11(["UC-11 Monitor passively while stationary"])
    U12(["UC-12 Read the daily report"])
    U13(["UC-13 Check readiness and health"])
    U14(["UC-14 Drive manually"])
    U15(["UC-15 Shut down"])
    U16(["UC-16 Generate the daily report"])
  end
  OP --- U1 & U2 & U3 & U4 & U7 & U8 & U9 & U10 & U12 & U13 & U14 & U15
  TM --- U16
  U3 -.->|"includes"| U5
  U4 -.->|"includes"| U5
  U5 -.->|"extended by"| U6
  U1 -.->|"includes"| U14
  U3 -.->|"requires"| U9
  U4 -.->|"requires"| U9
  U14 -.->|"requires"| U9
  U3 -.->|"requires"| U2
  U4 -.->|"requires"| U2
```

| Use case | Trigger | Preconditions | Main result | Requirements |
|---|---|---|---|---|
| UC-01 | Operator | Supervision session; physical qualification record authorizing `MANUAL`; `MANUAL` granted | A saved, identified map | V2-NAV-001, -002 |
| UC-02 | Operator | Map selected | Localization valid; pose confirmed by the operator | V2-NAV-003, -004 |
| UC-03 | Operator | Readiness, including a physical qualification record and accepted battery calibration for operational motion (§23.9); supervision; localization; route bound to the map | Route visited in order; outcome recorded | V2-MSN-001…004, -019 |
| UC-04 | Operator | As UC-03 | Found and observed, or route exhausted | V2-MSN-005 |
| UC-05 | Confirmed detection inside UC-03/04 | Valid RGB detection | Bounded stationary observation; records | V2-MSN-006; V2-COG-008 |
| UC-06 | Observation inadequate | Valid, fresh map position; budget left | At most a bounded number of repositionings | V2-MSN-007…010 |
| UC-07 | Operator | Mission active | Mission motion authority revoked at once; navigation cancelled; stop confirmation evaluated; outcome `CANCELED` | V2-MSN-012 |
| UC-08 | Operator | Any | Motion inhibited and latched | V2-SAF-008 |
| UC-09 | Operator | Console connected from the operator workstation | Session active while the workstation connection (heartbeat) continues; no attention confirmation is required | V2-HMI-002; V2-SAF-009 |
| UC-10 | Operator | Fault latched | Latch cleared only if the cause is gone; motion only after explicit re-authorization | V2-SAF-007; V2-HMI-005 |
| UC-11 | None (default) | Sensors valid | Dog state, acoustic episodes, coverage records | V2-OPS-005 |
| UC-12 | Operator | Report exists | Report displayed | V2-DAT-017; V2-HMI-009 |
| UC-13 | Operator | — | Readiness and health by capability | V2-HMI-004; V2-OPS-002 |
| UC-14 | Operator | Supervision; physical qualification record authorizing `MANUAL`; `MANUAL` granted | Robot moves under operator command inside the manual envelope | V2-SAF-003 |
| UC-15 | Operator | — | Orderly software shutdown | V2-OPS-008 |
| UC-16 | Schedule or operator | Event store readable | Deterministic report file | V2-DAT-011, -016 |

UC-16 is the only time-triggered use case. It involves no motion and is not a mission (V2-SYS-002).

### 6.2 Functional decomposition

**Figure SW-03 — Functional decomposition (AS DESIGNED).**

```mermaid
flowchart TB
  F0["F0 Observe and report on Billie"]
  F0 --> F1["F1 Move the robot"]
  F0 --> F2["F2 Know the robot state"]
  F0 --> F3["F3 Navigate"]
  F0 --> F4["F4 Perceive"]
  F0 --> F5["F5 Estimate dog state"]
  F0 --> F6["F6 Execute missions"]
  F0 --> F7["F7 Supervise safety"]
  F0 --> F8["F8 Record and report"]
  F0 --> F9["F9 Interact with the operator"]
  F0 --> F10["F10 Platform services"]
  F1 --> F11["F1.1 Convert and limit commands"]
  F1 --> F12["F1.2 Command Motor Nano"]
  F1 --> F13["F1.3 Read encoders, compute odometry"]
  F2 --> F21["F2.1 Acquire Sensor Nano records"]
  F2 --> F22["F2.2 Evaluate battery state and power policy"]
  F2 --> F23["F2.3 Fuse odometry, publish TF"]
  F3 --> F31["F3.1 Map"]
  F3 --> F32["F3.2 Localize"]
  F3 --> F33["F3.3 Plan and control to a goal"]
  F3 --> F34["F3.4 Bounded recovery"]
  F4 --> F41["F4.1 RGB-D dog detection"]
  F4 --> F42["F4.2 Thermal candidates"]
  F4 --> F43["F4.3 Acoustic episodes and loud noise"]
  F5 --> F51["F5.1 Validate and associate observations"]
  F5 --> F52["F5.2 Track and classify motion"]
  F5 --> F53["F5.3 Generate events"]
  F6 --> F61["F6.1 Validate and authorize a mission"]
  F6 --> F62["F6.2 Patrol and search"]
  F6 --> F63["F6.3 Observe and reposition"]
  F6 --> F64["F6.4 Terminate with an outcome"]
  F7 --> F71["F7.1 Arbitrate command sources"]
  F7 --> F72["F7.2 Grant and expire motion authorization"]
  F7 --> F73["F7.3 Detect, classify and latch faults"]
  F8 --> F81["F8.1 Store records"]
  F8 --> F82["F8.2 Generate the daily report"]
  F9 --> F91["F9.1 Console and supervision session"]
  F10 --> F101["F10.1 Resolve configuration"]
  F10 --> F102["F10.2 Report health and identity"]
  F10 --> F103["F10.3 Keep time"]
```

### 6.3 Allocation of functions

| Function | Subsystem (section) | Host | Requirement areas |
|---|---|---|---|
| F1 | Mobility and motor control (§13) | Jetson | V2-MOB |
| F2.1, F2.2 | Sensor Nano integration (§14); battery and power policy (§15) | Jetson | V2-PWR |
| F2.3 | State estimation and TF (§16) | Jetson | V2-NAV |
| F3 | Mapping and navigation (§17) | Jetson | V2-NAV |
| F4.1 | RGB-D perception (§18) | Jetson | V2-PER |
| F4.2, F4.3 | Thermal (§19), acoustic (§20) | Pi | V2-PER |
| F5 | Cognition and fusion (§21) | Jetson | V2-COG |
| F6 | Mission management (§22) | Jetson | V2-MSN |
| F7 | Safety supervision (§23) | Jetson | V2-SAF |
| F8 | Persistence and reporting (§24) | Pi (store, report); Jetson and Pi (producers) | V2-DAT |
| F9 | Operator interface (§25) | Jetson (gateway); workstation (browser) | V2-HMI |
| F10 | Configuration (§26), timing (§27), start-up and health (§29), deployment (§30) | Both | V2-CFG, V2-OPS, V2-DEP |

---

## 7. System and software requirements

### 7.1 How to read the baseline

This is a clean V2 baseline. No V1 requirement was migrated mechanically (EBR-F08); where a V1 idea
survives it does so because a V2 decision or constraint requires it.

**Traceability chain.** `owner decision or governing constraint → system requirement (V2-SYS) →
subsystem requirement → design allocation → verification objective (SVO, §32)`. Figure SW-37 (§32.7)
shows one chain end to end.

| Column | Content |
|---|---|
| **Source** | The decision, finding, hardware fact or analysis the requirement comes from |
| **T** | **A** = directly approved (the statement restates an owner decision or an approved hardware constraint). **D** = derived by this document. A derived requirement is a proposal; it is not owner-approved until this document is |
| **Allocation** | The component responsible (node, module or configuration item; §10, §11) |
| **M** | Verification method: **I** inspection, **A** analysis, **T** test, **D** demonstration, **M** integrated mission validation |
| **C** | Acceptance criterion in §32: **B** binary or inspection criterion; **Q** quantitative criterion proposed; **U** criterion depends on an unresolved parameter, named in §32 and §26.7 |
| **Impl** / **Ver** | Status codes of §1.4, assessed against the code at the inspection commit |

Every requirement has one verification objective with the same suffix (`V2-MOB-002` ↔ `SVO-MOB-002`).

### 7.2 System requirements (V2-SYS)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-SYS-001 | The system shall execute patrol and search missions only on an explicit operator request received through the operator interface | V2D-MD-05 | A | mission_manager; operator_gateway | T, D | B | NI | NV |
| V2-SYS-002 | The system shall not initiate a navigation mission or any motion from a sensor detection, a schedule, inactivity, start-up or restart | V2D-MD-05; Prompt 3 §7.2 | A | mission_manager; safety_supervisor | T, I | B | PI | NV |
| V2-SYS-003 | The system shall locate a dog, observe it, classify its basic observable activity, reposition selectively, record structured observations and events, and produce a daily summary | V2D-MD-01, -02 | A | System | M | U | PI | NV |
| V2-SYS-004 | The system shall provide no function intended to influence the dog's behaviour (speech, audio playback, dispensing, approach for interaction) | V2D-MD-01; §8 exclusions | A | All profiles | I | B | CF | NV |
| V2-SYS-005 | The system shall treat dog detection as generic, shall record the single-dog operating assumption with every dog-related record, and shall not claim identification of an individual animal | V2D-MD-03 | A | dog_state_estimator; event_store | I, T | B | NI | NV |
| V2-SYS-006 | Every reported observation and state shall carry validity, age (or acquisition time) and source; information that is unknown, unobserved, invalid, stale, ambiguous or unavailable shall be reported as such and never replaced by a default value | Prompt 3 §7.1, §12.9 | A | All producers (§11) | I, T | B | CF | NV |
| V2-SYS-007 | The robot shall remain stationary while adequate observation is possible and shall move near the dog only for a bounded, justified repositioning | V2D-MD-02; V2D-AD-03, -04 | A | mission_manager | T, M | U | NI | NV |
| V2-SYS-008 | Operational profiles shall persist structured records only; raw audio, video, thermal frames and image snapshots shall not be persisted | V2D-MD-06 | A | All producers; event_store | I, T | B | CF | NV |
| V2-SYS-009 | Motion shall be possible only while a supervision session exists with a live connection to the designated operator workstation; the software shall not be required to verify the operator's presence or attention, which the operating concept assigns to the owner (AS-02) | V2D-AD-05; OQ-02 | A | safety_supervisor; operator_gateway | T, D | Q | NI | NV |
| V2-SYS-010 | No required function shall depend on the NoIR camera, a speaker, an amplifier or a treat dispenser | HW §3; HF-16, HF-17 | A | All profiles | I | B | CF | NV |
| V2-SYS-011 | All required functions shall operate on the local network without Internet access or any external service | Prompt 3 §8 | A | All | I, T | B | IU | NV |
| V2-SYS-012 | The software shall conform to the approved hardware design and shall not assume any hardware function that the design states is not provided | Authority hierarchy; HF-01…HF-22 | A | All | I, A | B | CF | NV |
| V2-SYS-013 | No software function, interface name, status value or operator text shall represent software inhibition as motor-power isolation, as a defined electrical start-up state or as an emergency stop | DD-01; HF-18, HF-20 | A | safety_supervisor; operator_gateway; interfaces | I | B | CF | NV |
| V2-SYS-014 | Mission orchestration and observation fusion shall be deterministic and rule-based; no learned policy and no generative model shall determine behaviour, state or report content | V2D-PD-06; V2D-SA-05 | A | mission_manager; dog_state_estimator; daily_report | I, T | B | PI | NV |
| V2-SYS-015 | Optional capabilities (direction of arrival, IMU fusion, magnetometer, barometer, depth-derived obstacle source, moving-robot motion classification) shall be individually disableable and shall not be prerequisites of any required function; where a validated optional capability would relax an operating restriction (for example a depth-derived low-obstacle source and the AN-11 restrictions, V2-NAV-013), the restriction shall apply whenever the capability is disabled, unvalidated or unavailable | Prompt 3 §8; AN-11 | D | Configuration; all consumers | I, T | B | PI | NV |

### 7.3 Mobility and motor control (V2-MOB)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-MOB-001 | Exactly one process shall own the Motor Nano serial port, and it shall accept motion commands only from the authorized motion command interface (IF-ROS-03) | Prompt 3 §12.11; HF-18 | A | motor_nano_driver | I, T | B | CF | NV |
| V2-MOB-002 | Wheel speed shall be converted to firmware counts per PID frame using the firmware frame period (33 ms for committed RevB), not a host rate parameter | HF-02; EBR-F10; AN-02 | D | motor_nano_driver; diff_drive library | A, T | Q | CF | AN |
| V2-MOB-003 | Wheel radius, wheel separation and encoder counts per revolution shall be taken from the resolved Option C+ configuration, and the provenance of each effective value shall be reported | EBR-F03; HF-05 | A | config resolver; motor_nano_driver | I, T | B | NI | NV |
| V2-MOB-004 | When a commanded body velocity would exceed the per-wheel speed limit, both wheel speeds shall be scaled by one factor so that path curvature is preserved | EBR-F10; HF-21; AN-03 | D | motion_arbiter; motor_nano_driver | A, T | Q | NI | AN |
| V2-MOB-005 | The driver shall report, and shall not represent as executed, any non-zero wheel target that quantizes to zero or falls below the firmware's minimum effective target | AN-02 | D | motor_nano_driver | T | Q | NI | AN |
| V2-MOB-006 | The Motor Nano port shall be opened once per driver lifetime; after every open the driver shall remain inhibited until the boot wait and role verification complete | HF-06 | A | motor_nano_driver | T, I | U | CF | NV |
| V2-MOB-007 | The driver shall verify by protocol that the opened device behaves as the Motor Nano before issuing any motor command, and shall raise a role fault otherwise | HF-07; VO-11 | D | motor_nano_driver; serial_roles | T | B | NI | NV |
| V2-MOB-008 | In operational profiles the host shall issue only the commands `m`, `e`, `r` and `b`. No V2 software, in any profile, shall issue the generic pin commands `a`, `c`, `d`, `p`, `w` or `x`. `o` and `u` shall be available only to the Motor Nano commissioning tool in the Jetson commissioning profile, under an activity authorization (V2-SAF-023) | HF-01 | A | motor_nano_driver | I, T | B | CF | NV |
| V2-MOB-009 | While motion is not authorized the driver shall issue no motor command other than `m 0 0` | Prompt 3 §12.11 | D | motor_nano_driver | T | B | NI | NV |
| V2-MOB-010 | The driver shall command zero when the authorized command is older than the command-freshness limit or the authorization lease has expired, using its own monotonic clock | Prompt 3 §12.11; AN-08 | D | motor_nano_driver | T | Q | PI | AN |
| V2-MOB-011 | Serial transactions shall be strictly sequential under one owner, each with a response timeout; malformed, unexpected or missing responses shall be counted, and a bounded number of consecutive failures shall raise a communication fault | Prompt 3 §12.1 | D | motor_nano_driver | T | U | PI | NV |
| V2-MOB-012 | Encoder deltas shall be computed with 32-bit wrap handling; physically impossible deltas and counter resets shall be rejected, flagged and not integrated | Prompt 3 §12.1; AN-02 | D | motor_nano_driver | T | Q | NI | NV |
| V2-MOB-013 | Wheel odometry shall be published with a non-zero, model-based covariance and shall never publish the `odom → base_link` transform itself | Prompt 3 §12.4; AN-05 | D | motor_nano_driver | T, I | U | PI | NV |
| V2-MOB-014 | The driver shall publish commanded wheel targets, measured wheel speeds and their difference, and shall detect commanded-but-no-motion and motion-while-inhibited conditions within stated detection limits | HF-18; Prompt 3 §12.11 | A | motor_nano_driver | T | U | NI | NV |
| V2-MOB-015 | Acceleration shall be limited before the driver; the driver shall additionally bound the per-cycle change of wheel targets, and a transition to zero shall never be delayed by any limiter | Prompt 3 §12.1 | D | velocity smoother; motor_nano_driver | T | U | NI | NV |
| V2-MOB-016 | The driver shall refuse non-zero `m` commands unless the physical qualification record in effect records accepted motor-direction and encoder-sign qualification for the installed harness and firmware (V2-SAF-022) | HF-03; VO-06; DD-01 | A | motor_nano_driver; config resolver | T, I | B | NI | NV |
| V2-MOB-017 | Motor Nano firmware identity shall be reported as *not established* unless an accepted record establishes it; RevA firmware shall never be treated as acceptable for PCB RevA | HF-01; VO-01; EBR-F01 | A | runtime identity; motor_nano_driver | I | B | NI | NV |
| V2-MOB-018 | The motor driver shall not read, compute or publish any battery quantity | HF-08 | A | motor_nano_driver | I, T | B | CF | NV |
| V2-MOB-019 | Every velocity, acceleration and wheel-speed limit shall be a named parameter with recorded derivation and status; no limit shall be treated as qualified because it exists in configuration | EBR-F10; HF-21 | A | Parameter register; Nav2 configuration | I, A | B | CF | AN |

### 7.4 Power and battery (V2-PWR)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-PWR-001 | Battery voltage shall be derived exclusively from Sensor Nano `B` records | HF-09 | A | sensor_nano_driver; battery_monitor | I, T | B | CF | NV |
| V2-PWR-002 | `/battery_state` shall have exactly one publisher, on the Jetson | HF-09 | A | battery_monitor | I, T | B | CF | NV |
| V2-PWR-003 | Conversion shall use the effective divider ratio and ADC reference from the resolved configuration; while either is nominal or unaccepted, the battery state shall be marked uncalibrated, shall not be relied on for protection and shall not satisfy the battery condition for operational motion (V2-PWR-013) | HF-10; VO-23; EBR-F03 | A | battery_monitor; config resolver | T, I | B | CF | NV |
| V2-PWR-004 | Battery validity shall be explicit: unknown before the first valid record, then valid, stale, invalid or unavailable; no plausible value shall be published before a measurement exists | Prompt 3 §6.3 | A | battery_monitor | T | B | CF | NV |
| V2-PWR-005 | No per-cell voltage shall be published or stored, and no state of charge shall be published without a validated basis | HF-11 | A | battery_monitor | I, T | B | CF | NV |
| V2-PWR-006 | The battery function shall detect missing records, framing and CRC errors, stale data, out-of-range counts and implausible values or rates, and shall claim detection of no other measurement fault | HF-10a | A | sensor_nano_driver; battery_monitor | T, I | U | PI | NV |
| V2-PWR-007 | Power-policy state (normal, warning, critical, shutdown requested) shall be derived only from valid measurements, with persistence timers; thresholds shall be parameters established by the methodology of AN-07 and not inherited from existing configuration | HF-10, HF-19; Prompt 3 §12.3 | A | battery_monitor | A, T | U | CF | AN |
| V2-PWR-008 | A warning shall notify the operator and block new missions; a critical state shall inhibit motion, abort the mission and latch; neither shall clear automatically when the voltage rebounds | AN-07 | D | battery_monitor; safety_supervisor; mission_manager | T | B | PI | NV |
| V2-PWR-009 | If the battery state required for the active mode is not valid (unknown, stale, invalid, unavailable or uncalibrated), new motion authorization shall be refused; if validity is lost during operational motion, the motion lease shall not be renewed, so that motion is inhibited within the validity-loss response bound (P-PWR-09) with no grace allowance; an active mission shall end (`ABORTED_SYSTEM_FAILURE`), and motion shall not resume until the battery state is valid again and the operator makes a new explicit request | Prompt 3 §12.11, §12.16; SR-02 | D | safety_supervisor; battery_monitor | T | U | CF | NV |
| V2-PWR-010 | Measurements received within the settling time after a Sensor Nano connection or reset shall be invalid, and no software function shall be described as protecting the ADC input in partial-power conditions | HF-10b, HF-22; VO-24 | A | sensor_nano_driver; battery_monitor | T, I | U | PI | NV |
| V2-PWR-011 | A software shutdown shall stop motion first, flush records, then shut the hosts down in a defined order, and shall inform the operator that the battery bus remains energized | Prompt 3 §12.3, §12.16 | D | safety_supervisor; host services | T, D | B | NI | NV |
| V2-PWR-012 | Threshold evaluation shall be robust to load-dependent sag: it shall use a filtered voltage and persistence, and shall include a fast path for deep excursions | HF-19; AN-07 | D | battery_monitor | A, T | U | NI | AN |
| V2-PWR-013 | Normal battery-powered operational motion (`MANUAL` and `MISSION`) shall require all of: an accepted battery measurement calibration for the installed Sensor Nano path; valid and fresh battery measurements; an established battery operating policy (accepted thresholds, P-PWR-05 to P-PWR-08); and the applicable power-system qualification recorded in the physical qualification record. A separately authorized commissioning activity may instead rely on the independent monitoring or operating restrictions named in its activity authorization (V2-SAF-023) | HF-10; VO-23; SR-02 | A | safety_supervisor; battery_monitor; config resolver | T, I | B | NI | NV |

### 7.5 State estimation, mapping and navigation (V2-NAV)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-NAV-001 | Mapping shall be performed only under operator supervision with the manual command source | Prompt 3 §12.5 | A | safety_supervisor; SLAM Toolbox | D | B | NI | NV |
| V2-NAV-002 | Every map shall carry an identifier and a content hash; routes and waypoints shall be bound to a map identity, and a mission whose route does not match the loaded map shall be rejected | Prompt 3 §12.5, §12.17 | D | map tooling; mission_manager | T, I | B | NI | NV |
| V2-NAV-003 | The initial pose shall be supplied or confirmed by the operator; no initial pose shall be assumed | AN-10; source finding | D | localization launch; operator_gateway | T, I | B | CF | NV |
| V2-NAV-004 | Localization validity shall be evaluated continuously from pose covariance and transform freshness and shall be a motion-authorization input for the navigation source | Prompt 3 §12.4, §12.11 | D | localization_monitor (safety_supervisor input) | T | U | NI | NV |
| V2-NAV-005 | Nav2 velocity output shall reach the motor driver only through the arbitration and authorization chain | Prompt 3 §12.11 | A | Nav2 launch configuration | I, T | B | CF | NV |
| V2-NAV-006 | Each transform shall have exactly one publisher: `map → odom` from the localization or the mapping node (never both), `odom → base_link` from the state estimator, and `base_link →` sensor frames from the robot description | Prompt 3 §12.4 | A | Launch configuration | I, T | B | IU | HD |
| V2-NAV-007 | The state estimator shall fuse wheel-odometry velocity; it shall fuse IMU data only after the IMU orientation is verified and accepted | HF-13; VO-25 | A | EKF configuration | I, T | B | PI | NV |
| V2-NAV-008 | The navigation footprint shall be the approved CAD footprint; no second footprint or robot radius shall exist in any configuration | CAD baseline; `ebr-strict` policy | A | Nav2 configuration | I | B | IU | HD |
| V2-NAV-009 | Navigation recovery shall be bounded in number and time per goal; autonomous reversing shall be disabled, and in-place rotation shall be subject to the dog-proximity inhibit | AN-11; Prompt 3 §12.5 | D | Nav2 behaviour-tree selection; safety_supervisor | T, I | U | CF | NV |
| V2-NAV-010 | Navigation goals shall be expressed in the `map` frame of an identified map, with explicit position and yaw tolerances | Prompt 3 §12.5 | D | mission_manager | I, T | B | NI | NV |
| V2-NAV-011 | A navigation goal shall count as reached only if the action result is success **and** the measured pose is within tolerance; abort, cancel and timeout shall be distinct outcomes | Prompt 3 §12.5; source finding | D | mission_manager | T | Q | CF | NV |
| V2-NAV-012 | Autonomous motion shall require fresh lidar data and current costmaps; loss of either shall inhibit the navigation source | Prompt 3 §12.5, §12.11 | D | safety_supervisor | T | U | NI | NV |
| V2-NAV-013 | The system shall not claim obstacle protection for objects that do not intersect the lidar scan plane, and shall enforce the operating restrictions of AN-11 while no validated low-obstacle source exists | AN-11; Prompt 3 §12.5 | D | safety_supervisor; Nav2 configuration; documentation | A, I, T | U | NI | AN |
| V2-NAV-014 | Routes shall be validated when loaded: every waypoint in known free space with the required clearance, on the identified map | Prompt 3 §12.5 | D | mission_manager; route tooling | T | U | NI | NV |
| V2-NAV-015 | An unreachable waypoint shall be skipped after a bounded number of attempts, recorded, and reflected in the mission outcome | Prompt 3 §12.5 | D | mission_manager | T | Q | NI | NV |
| V2-NAV-016 | Navigation velocity and acceleration limits shall be generated from, and never exceed, the active motion envelope | EBR-F10; HF-21 | D | config resolver; Nav2 configuration; motion_arbiter | I, T | B | CF | NV |
| V2-NAV-017 | A lidar-based stop and slow-down layer shall act on the navigation velocity before arbitration; it shall be described as a software layer, not as collision protection | TS-14 | D | collision monitor configuration | T, I | U | NI | NV |

### 7.6 Perception (V2-PER)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-PER-001 | The RGB-D function shall detect the generic class *dog* and shall report the detector model identity (name, file hash, input size, class map) | V2D-MD-03; Prompt 3 §12.6 | A | oakd_detector | T, I | U | PI | HD |
| V2-PER-002 | Each detection shall carry the image acquisition time; processing and publication times shall be reported separately and shall never replace it | Prompt 3 §12.6 | A | oakd_detector | T | Q | CF | NV |
| V2-PER-003 | Each detection shall carry a position-validity flag and reason; an invalid depth shall never be published as coordinates | Prompt 3 §12.6 | A | oakd_detector | T | B | CF | NV |
| V2-PER-004 | A valid RGB detection without a valid position shall still be reported as a detection | Prompt 3 §12.6 | A | oakd_detector | T | B | PI | NV |
| V2-PER-005 | Each valid position shall carry an uncertainty derived from range according to a stated model | AN-13 | D | oakd_detector | A, T | U | NI | AN |
| V2-PER-006 | All detections of a frame shall be published together; the detector shall not select among them | V2D-MD-03; Prompt 3 §12.6 | D | oakd_detector | T | B | PI | NV |
| V2-PER-007 | Positions shall be expressed in the REP-103 optical frame of the colour camera, with the conversion from the device convention implemented explicitly and verified | Source finding; AN-13 | D | oakd_detector | T | Q | PI | NV |
| V2-PER-008 | The detector shall report its health (frame rate, device state, dropped frames, effective field of view); device loss shall produce an explicit unavailable status and never mock data | Prompt 3 §12.6, §12.18 | A | oakd_detector | T | B | PI | NV |
| V2-PER-009 | No perception node shall publish a dog-presence conclusion; presence is decided only by the dog-state estimator | Source finding; V2D-PD-06 | D | oakd_detector; thermal_camera | I | B | CF | NV |
| V2-PER-010 | The thermal function shall acquire 32 × 24 frames with per-frame validity (acquisition error, bad-pixel mask, complete sub-pages) | Prompt 3 §12.7 | A | thermal_camera | T | B | PI | HD |
| V2-PER-011 | Thermal candidates shall be segmented as connected regions of background-relative contrast, each reported with centroid, bearing, area, contrast and apparent temperatures; several candidates per frame shall be possible | V2D-PD-02; Prompt 3 §12.7 | A | thermal_camera | T | U | CF | NV |
| V2-PER-012 | A thermal candidate shall never be labelled as a dog, and no behavioural, emotional or medical meaning shall be derived from apparent temperature | V2D-PD-02; Prompt 3 §7.3 | A | thermal_camera; dog_state_estimator | I, T | B | CF | NV |
| V2-PER-013 | Failure to initialize or read the thermal sensor shall produce an explicit unavailable status | Source finding; Prompt 3 §12.18 | D | thermal_camera | T | B | CF | NV |
| V2-PER-014 | Thermal frames shall be neither published nor stored in operational profiles | V2D-MD-06 | A | thermal_camera | I, T | B | CF | NV |
| V2-PER-015 | Audio shall be captured continuously in memory only; raw audio shall be neither stored nor published in operational profiles | V2D-MD-06; Prompt 3 §12.8 | A | acoustic_monitor | I, T | B | IU | NV |
| V2-PER-016 | Dog-vocalization evidence shall be computed per analysis window from the scores of a defined class set (not from the top-ranked class alone), and the model and class-map identity shall be reported | Source finding; AN-15 | D | acoustic_monitor | T | U | CF | HD |
| V2-PER-017 | Loud-noise detection shall be based on relative signal level, independent of semantic class; levels shall be reported as relative digital levels and never as sound pressure level | V2D-PD-03; Prompt 3 §12.8 | A | acoustic_monitor | T, I | U | CF | NV |
| V2-PER-018 | Positive windows shall be consolidated into barking episodes with start, end and duration; an episode shall be counted once regardless of window overlap; positive-window counts shall never be reported as bark counts | V2D-PD-03; AN-15 | A | acoustic_monitor | A, T | Q | CF | AN |
| V2-PER-019 | Acoustic events shall carry the acquisition time bounds of the audio they describe | Prompt 3 §12.8 | D | acoustic_monitor | T | Q | CF | NV |
| V2-PER-020 | Every barking episode shall carry an attribution field whose values never assert that Billie produced the sound | V2D-PD-04 | A | dog_state_estimator; acoustic_monitor | I, T | B | NI | NV |
| V2-PER-021 | Direction of arrival shall be optional metadata with its own validity flag and shall not influence navigation, waypoint order or mission decisions | Prompt 3 §12.8; V2D-AD-02 | A | acoustic_monitor; mission_manager | I, T | B | PI | NV |
| V2-PER-022 | The approved microphone power policy shall be applied and verified at start-up | HW §15; Prompt 3 §12.8 | A | acoustic_monitor | T | B | IU | HD |
| V2-PER-023 | Acoustic health (overruns, clipping fraction, device presence, processing lag) shall be reported, and windows affected by clipping or overrun shall be flagged | Source finding (historical clipping failure) | D | acoustic_monitor | T | U | PI | NV |

### 7.7 Cognition and fusion (V2-COG)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-COG-001 | Exactly one node shall be the sole authority for dog state. Its allocation to the Jetson follows the owner's architectural preference V2D-SA-02 as evaluated in TS-01; the allocation is a design choice, the single authority is the requirement | V2D-PD-06; V2D-SA-02 (preference) | A | dog_state_estimator (Jetson) | I, T | B | CF | NV |
| V2-COG-002 | Dog state shall be reported as independent dimensions (observation availability, presence, identity assumption, relative-position validity, map-position validity, last known position, motion state, thermal corroboration, acoustic activity, acoustic attribution), not as one mutually exclusive enumeration | Prompt 3 §12.9 | A | dog_state_estimator; `DogState` message | I, T | B | CF | NV |
| V2-COG-003 | Presence shall be asserted only on valid RGB detections that satisfy the confirmation rule | V2D-PD-01 | A | dog_state_estimator | T | U | CF | NV |
| V2-COG-004 | Thermal and acoustic evidence alone shall never assert presence | V2D-PD-01, -02 | A | dog_state_estimator | T | B | CF | NV |
| V2-COG-005 | Thermal corroboration shall require temporal **and** bearing consistency with an RGB detection, shall be one of corroborated, not corroborated or not evaluable, and shall not be required for presence | V2D-PD-02; Prompt 3 §12.9 | A | dog_state_estimator | T | U | CF | NV |
| V2-COG-006 | The absence of a detection shall be reported as *not detected* (sensor valid) or *unknown* (sensor not valid), never as *absent* | Prompt 3 §7.3 | A | dog_state_estimator | T, I | B | CF | NV |
| V2-COG-007 | Presence and position shall expire with age; a last known position shall be kept only as a labelled, time-stamped historical value and shall never be reported as a current position | Prompt 3 §7.3 | A | dog_state_estimator | T | Q | CF | NV |
| V2-COG-008 | Motion state shall be moving, stationary or unknown; *stationary* shall mean that no motion above the characterized detection threshold was established over a valid observation interval, and shall never be presented as proof that the dog is motionless; it shall be evaluated while the robot is stationary, and shall be unknown while the robot moves unless validated ego-motion compensation is enabled | V2D-PD-05; V2D-MD-04; SR-11 | A | dog_state_estimator | A, T | U | CF | AN |
| V2-COG-009 | No sleeping, resting, eating, playing, stress or emotional state shall be produced | V2D-MD-04; Prompt 3 §8 | A | dog_state_estimator; interfaces | I, T | B | CF | NV |
| V2-COG-010 | Model scores shall be reported per source as raw scores; they shall not be summed across sources and shall not be presented as probabilities | Prompt 3 §7.3, §12.9 | A | dog_state_estimator; daily_report | I, T | B | CF | NV |
| V2-COG-011 | Simultaneous detections that cannot be one animal shall set an ambiguity flag; track continuation shall follow a deterministic rule | V2D-MD-03 | D | dog_state_estimator | T | B | NI | NV |
| V2-COG-012 | Fusion shall use acquisition times, shall reject stale, future and out-of-order inputs, and shall mark cross-host evidence not evaluable when the clock offset bound is not met | Prompt 3 §12.9, §12.15 | D | dog_state_estimator | T | U | CF | NV |
| V2-COG-013 | State changes shall generate events (detected, lost, motion change, barking episode with attribution, loud noise) addressed to the event store | V2D-MD-01, -06 | D | dog_state_estimator | T | B | PI | NV |
| V2-COG-014 | Given the same ordered inputs and configuration, the estimator shall produce the same outputs | V2D-PD-06 | A | dog_state_estimator | T | B | PI | NV |
| V2-COG-015 | Loss of the Pi link shall make thermal and acoustic dimensions unavailable without affecting RGB-based dimensions | Prompt 3 §12.16 | D | dog_state_estimator | T | B | NI | NV |
| V2-COG-016 | A map position shall be valid only with valid depth, a transform valid at the acquisition time, valid localization and a robot angular rate below the stated limit | AN-10, AN-13 | D | dog_state_estimator | T | U | CF | AN |

### 7.8 Mission management (V2-MSN)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-MSN-001 | The mission types shall be patrol and search, each on a named route; at most one mission shall execute at a time | V2D-MD-05 | A | mission_manager | T | B | NI | NV |
| V2-MSN-002 | A mission request shall be validated (session, readiness, map and route identity, budgets, power state) and rejected with a reason if any check fails | Prompt 3 §12.10 | D | mission_manager | T | B | NI | NV |
| V2-MSN-003 | One hierarchical finite-state machine shall be the only mission orchestration authority; Nav2 keeps its internal behaviour trees | V2D-SA-05 | A | mission_manager | I, T | B | CF | NV |
| V2-MSN-004 | During patrol, a confirmed detection shall stop the robot for a bounded observation, after which the patrol shall resume towards the waypoint that was active | V2D-AD-01 | A | mission_manager | T, M | U | NI | NV |
| V2-MSN-005 | Search shall visit waypoints in the configured order; a confirmed detection shall end the search part and start a bounded observation; exhausting the route shall end the mission as *not found on route* | V2D-AD-02 | A | mission_manager | T, M | B | NI | NV |
| V2-MSN-006 | During observation the robot shall hold position while the observation is adequate, for no longer than the observation budget | V2D-AD-04; V2D-MD-02 | A | mission_manager | T | U | NI | NV |
| V2-MSN-007 | An observation pose shall be selected only from a valid, fresh map position, and shall satisfy standoff, clearance, line-of-sight and reachability checks | V2D-AD-03; Prompt 3 §12.10 | A | mission_manager (pose selector) | A, T | U | CF | AN |
| V2-MSN-008 | Repositioning shall occur only when the observation has been inadequate for the stated time, at most the budgeted number of times per observation, with a minimum interval, and never as a continuously updated goal | V2D-AD-03; Prompt 3 §7.2 | A | mission_manager | T | U | CF | NV |
| V2-MSN-009 | The dog's estimated position shall never be a navigation goal, and no goal shall be closer to it than the minimum standoff | Prompt 3 §12.10 | A | mission_manager | T, I | U | CF | NV |
| V2-MSN-010 | When the dog is within the proximity radius the robot shall hold position with zero commanded motion; it shall not reverse or rotate away automatically. The proximity hold shall be released only by the release rule of §22.6 (valid observations beyond the release distance, or the operator's area-clear confirmation while no current valid observation places the dog inside the proximity radius); it shall not be released by the end of a mission, by a new mission request, by the dog being lost from view or by expiry of her last position | Prompt 3 §12.10; AN-11; SRB-01 | A | mission_manager; safety_supervisor | T | U | NI | NV |
| V2-MSN-011 | Mission duration, per-leg navigation time, recovery count, observation duration, repositioning count and reacquisition time shall each be bounded by a configured budget | Prompt 3 §12.10 | A | mission_manager | T | U | PI | NV |
| V2-MSN-012 | An operator cancellation in any mission state shall first revoke the mission's motion authority, without waiting for any navigation result; it shall then request cancellation of the active navigation action, evaluate stop confirmation and action termination, and end the mission as *canceled*. A navigation-cancellation time-out shall never extend the mission's authority to move, and missing encoder data shall be reported as *stop not confirmed*, never as measured zero speed | V2D-AD-05; Prompt 3 §8; SR-08 | A | mission_manager; safety_supervisor | T, D | Q | NI | NV |
| V2-MSN-013 | Action results shall be matched to the goal that produced them; results of superseded or canceled goals shall be ignored and logged | Prompt 3 §12.10 | D | mission_manager | T | B | NI | NV |
| V2-MSN-014 | Every mission shall end with exactly one outcome from a closed set, recorded with its reason | Prompt 3 §8 | A | mission_manager | T | B | NI | NV |
| V2-MSN-015 | On normal termination the robot shall stop at a permitted location and the system shall return to monitoring; no return-to-home shall be required | V2D-AD-06 | A | mission_manager | T, M | B | NI | NV |
| V2-MSN-016 | On withdrawal of motion authorization or a latched safety fault the mission shall stop issuing goals, cancel navigation and end without attempting to reach any location: as `ABORTED_SAFETY` for a latched fault, software stop or supervision loss, and as `ABORTED_SYSTEM_FAILURE`, with the lost condition as reason, when authorization was withdrawn because an authorization condition ceased to hold | V2D-AD-06 condition | A | mission_manager | T | Q | NI | NV |
| V2-MSN-017 | The mission manager shall not clear safety faults and shall not authorize motion; it shall request authorization from the safety supervisor | Prompt 3 §12.11 | A | mission_manager; safety_supervisor | I, T | B | CF | NV |
| V2-MSN-018 | Waypoint order shall not be changed by acoustic, thermal, last-known-location or any other runtime evidence | V2D-AD-02 | A | mission_manager | I, T | B | PI | NV |
| V2-MSN-019 | The patrol context (route, lap, active waypoint, budgets consumed) shall be preserved across an observation interruption | V2D-AD-01 | A | mission_manager | T | B | NI | NV |
| V2-MSN-020 | Mission state shall be published continuously, and mission start, step results, observation episodes and the outcome shall be recorded | V2D-MD-06; Prompt 3 §12.12 | D | mission_manager | T | B | PI | NV |
| V2-MSN-021 | After a restart the mission manager shall start idle; an interrupted mission shall be recorded as aborted and shall not resume | V2-SYS-002 | D | mission_manager | T | B | NI | NV |

### 7.9 Safety supervision (V2-SAF)

"Safety" here means software supervision of motion. None of these requirements creates an
electrical safety function (V2-SYS-013).

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-SAF-001 | Motion supervision shall run in a process separate from mission management, with its own state machine | Prompt 3 §12.11 | A | safety_supervisor | I | B | NI | NV |
| V2-SAF-002 | The authorized motion command interface shall have exactly one publisher; a second publisher shall be detected and shall raise a latched fault | Prompt 3 §12.11 | D | motion_arbiter; safety_supervisor | T | B | NI | NV |
| V2-SAF-003 | Exactly one command source (none, navigation, manual) shall be selected at any time, by the supervisor; commands from a source that is not selected shall be discarded | Prompt 3 §12.11 | A | motion_arbiter | T | B | NI | NV |
| V2-SAF-004 | Motion authorization shall be a time-limited lease renewed only while all authorization conditions hold; arbiter and driver shall each enforce expiry with their own monotonic clocks | Prompt 3 §12.11; AN-08 | A | safety_supervisor; motion_arbiter; motor_nano_driver | T | Q | NI | AN |
| V2-SAF-005 | Absence, expiry or malformation of the lease, and any restart of supervisor, arbiter or driver, shall result in zero commanded motion | Prompt 3 §12.11 | A | motion_arbiter; motor_nano_driver | T | Q | NI | NV |
| V2-SAF-006 | Authorization shall require all of: an active supervision session; no latched fault; verified device roles; healthy base communication; a physical qualification record that authorizes the requested mode or commissioning activity and matches the running firmware and configuration identity (V2-SAF-022); a valid effective configuration with no expired motion-relevant override (V2-CFG-012); for operational modes, a calibrated, valid and fresh battery state above critical (V2-PWR-013); and, for the navigation source, an authorized mission, valid localization, fresh lidar data and a valid dog-awareness input | V2D-AD-05; HF-03, HF-07; Prompt 3 §12.11; SR-01, SR-02 | A | safety_supervisor | T | B | NI | NV |
| V2-SAF-007 | Safety faults shall latch; a latch shall be cleared only by an explicit operator action through the supervisor, and only when its cause is no longer present | Prompt 3 §12.11 | A | safety_supervisor | T | B | CF | NV |
| V2-SAF-008 | A software stop request from the operator shall inhibit motion immediately and latch; any node may request a stop, only the operator may clear it | Prompt 3 §12.13 | A | safety_supervisor | T, D | Q | CF | NV |
| V2-SAF-009 | Loss of the supervision connection (no heartbeat from the operator workstation within the connectivity time-out, P-HMI-01) shall inhibit motion, end an active mission and latch; restoration of the connection shall not by itself resume or start motion or a mission | V2D-AD-05; OQ-02; Prompt 3 §12.13 | A | safety_supervisor | T | U | NI | NV |
| V2-SAF-010 | The supervisor shall start with motion inhibited and shall require an explicit operator authorization after every start | Prompt 3 §12.16 | A | safety_supervisor | T | B | NI | NV |
| V2-SAF-011 | Status interfaces shall report separately: command acceptance, mission authorization, software motion authorization, electrical motor-power availability (reported as *not sensed*), command execution acknowledgement, and measured wheel motion | HF-18; Prompt 3 §12.11 | A | safety_supervisor; motor_nano_driver | I, T | B | NI | NV |
| V2-SAF-012 | Measured wheel motion while motion is inhibited shall raise a latched fault and an operator alert; the fault text shall state that software cannot remove motor power | HF-18, HF-20 | D | safety_supervisor | T | U | NI | NV |
| V2-SAF-013 | Interfaces and operator texts shall use "software stop"; the terms "emergency stop" and "e-stop" shall not be used for any software function | HF-20 | A | interfaces; operator_gateway | I | B | CF | NV |
| V2-SAF-014 | On inhibit, the stop means shall be a zero command to the firmware and cancellation of navigation; the design shall state that this is not removal of power | HF-04, HF-20 | A | motor_nano_driver; safety_supervisor | T, I | B | PI | NV |
| V2-SAF-015 | Each authorization input shall have a freshness timeout; an input that is late shall be treated as failed | Prompt 3 §12.11 | D | safety_supervisor | T | U | NI | NV |
| V2-SAF-016 | The supervisor shall select the active motion envelope (normal, near-dog, manual, or zero while the proximity hold is active), and the arbiter shall clamp commands to it. The supervisor shall own the proximity-hold state independently of any mission, so that the hold outlives the mission during which it was set | AN-03, AN-11; SRB-01 | D | safety_supervisor; motion_arbiter | T | U | NI | NV |
| V2-SAF-017 | In operational profiles no node other than the arbiter shall be able to command the driver, and the legacy `/cmd_vel`, `/e_stop` and `/set_mode` interfaces shall not exist | Prompt 3 §12.11 | A | Launch configuration; interfaces | I, T | B | CF | NV |
| V2-SAF-018 | Raw-PWM and gain commands shall be reachable only in the Jetson commissioning profile, which shall be mutually exclusive with the operational profile for the Motor Nano port | HF-01; Prompt 3 §12.11 | A | Deployment profiles | I, T | B | NI | NV |
| V2-SAF-019 | Prevention of indefinitely valid motion commands shall not depend on the supervisor alone: driver-side expiry and the firmware auto-stop shall each bound motion if the layer above stops functioning | Prompt 3 §12.11 | A | motor_nano_driver; firmware (as committed) | A, T | Q | PI | AN |
| V2-SAF-020 | Loss of the lidar or of the RGB-D detector during a mission shall inhibit the navigation source and end the mission | Prompt 3 §12.11, §12.16 | D | safety_supervisor; mission_manager | T | U | NI | NV |
| V2-SAF-021 | Loss of the Jetson–Pi link shall terminate an active autonomous mission in an orderly manner (outcome `ABORTED_SYSTEM_FAILURE`, reason Pi link lost), shall block the start of a new mission, and shall not by itself latch a safety fault; passive sensing unaffected by the link shall continue | Prompt 3 §12.13, §12.16; PC-08 owner disposition | D | safety_supervisor; mission_manager | T | B | NI | NV |
| V2-SAF-022 | Operational motion (`MANUAL`, `MISSION`) shall be authorized only under a valid, versioned physical qualification record (PQR) that records installed firmware identity and applicability, motor-direction and encoder-sign qualification, required calibration status, established start-up and reset behaviour, the applicable electrical safety prerequisites, the qualified operating envelope and environmental restrictions, the configuration identity, and explicit authorization of the operating mode; physical qualification shall never be inferred from successful software initialization | SR-01; DD-01; HF-03; VO-01, VO-06 | A | safety_supervisor; config resolver | T, I | B | NI | NV |
| V2-SAF-023 | A commissioning activity shall be permitted only under an activity authorization that names the activity, its permitted command set and envelope, its monitoring and restrictions and its configuration identity; it shall not require the operational qualification that the activity exists to establish, and it shall grant no operational mode | SR-01; HF-01; V2-SAF-018 | A | safety_supervisor; commissioning tooling | I, T | B | NI | NV |

### 7.10 Persistence and reporting (V2-DAT)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-DAT-001 | There shall be one authoritative event store with exactly one writer process | Prompt 3 §12.12; V2D-SA-02 | A | event_store (Pi) | I, T | B | PI | NV |
| V2-DAT-002 | Records shall be typed: dog state sample, spatial observation, activity interval, acoustic episode, loud-noise event, thermal candidate summary, coverage interval, mission record, health event, runtime identity, lost-record account | Prompt 3 §12.12 | A | Record schemas | I | B | CF | NV |
| V2-DAT-003 | Every record shall carry a unique identifier, class, source, acquisition time bounds, validity, schema version and configuration identity | Prompt 3 §12.12 | A | Record builder | I, T | B | CF | NV |
| V2-DAT-004 | Ingestion shall be idempotent on the record identifier; duplicates shall be ignored and counted | Prompt 3 §12.12 | D | event_store | T | B | NI | NV |
| V2-DAT-005 | Each ingestion batch shall be one atomic, durable transaction | Prompt 3 §12.12 | D | event_store | T | B | PI | NV |
| V2-DAT-006 | At start-up the store shall check database integrity; a damaged database shall be quarantined, a new one started and the gap recorded | Prompt 3 §12.12 | D | event_store | T | B | NI | NV |
| V2-DAT-007 | Producers shall buffer records in a bounded persistent spool while the store is unreachable; overflow shall discard by a stated priority and shall be accounted for in lost-record records | Prompt 3 §12.12 | A | Record forwarder | T | U | NI | NV |
| V2-DAT-008 | Retention shall be bounded by age and by size; pruning shall be recorded | Prompt 3 §12.12 | D | event_store | T | U | NI | NV |
| V2-DAT-009 | The database shall carry its schema version; migrations shall be forward-only and recorded; readers shall refuse an incompatible version | Prompt 3 §12.12 | D | event_store; daily_report | T | B | NI | NV |
| V2-DAT-010 | Coverage intervals shall record when each sensing capability was valid, so that observed, unknown and unavailable time can be distinguished | Prompt 3 §12.12 | A | dog_state_estimator; producers | T | B | NI | NV |
| V2-DAT-011 | The daily report shall be generated deterministically from stored records and shall be reproducible from the same database and configuration | V2D-MD-01; Prompt 3 §12.12 | A | daily_report | T | B | PI | NV |
| V2-DAT-012 | The report shall state monitoring duration, valid observation coverage, observed moving and stationary durations, unknown and unobserved intervals, observed locations where valid, barking-episode counts, loud-noise events, attribution limitations, mission outcomes, data gaps and system availability | Prompt 3 §12.12 | A | daily_report | T, I | B | CF | NV |
| V2-DAT-013 | Durations shall be accumulated only over intervals supported by records; no state shall be extended across an interval without valid coverage | Prompt 3 §12.12; AN-19 | A | daily_report | A, T | Q | CF | AN |
| V2-DAT-014 | Barking shall be reported as episodes with total episode duration, never as a number of barks, and always with the attribution limitation | V2D-PD-03, -04 | A | daily_report | T, I | B | CF | NV |
| V2-DAT-015 | No generative model shall be used to produce or interpret report content | Prompt 3 §12.12 | A | daily_report | I | B | IU | NV |
| V2-DAT-016 | Reports shall be generated daily, on demand, and retroactively for missed days; report generation shall involve no motion | V2D-MD-01; V2-SYS-002 | D | daily_report; host scheduler | T | B | PI | NV |
| V2-DAT-017 | Report access shall be read-only, bound to the local network interface, and shall expose no control function | V2D-SA-06; EBR-F07 | D | report_access | I, T | B | PI | NV |
| V2-DAT-018 | Engineering capture of raw sensor data shall exist only as an explicitly enabled mode of the commissioning profiles, with its own storage location | V2D-MD-06; Prompt 3 §12.12 | A | Commissioning profiles | I | B | NI | NV |
| V2-DAT-019 | Record times shall be UTC with the source's monotonic sequence; local time shall be used only for presentation, with the time zone recorded | Prompt 3 §12.12 | D | Record builder; daily_report | T | B | CF | NV |
| V2-DAT-020 | Location labels shall come from an operator-defined site configuration bound to a map identity, never from placeholder data in code or package configuration. The site configuration, including residential maps, may be tracked in the public repository (owner decision OQ-04); credentials, passphrases, tokens and keys shall never be tracked | EBR-F07; OQ-04 | A | Site configuration; repository policy | I | B | CF | NV |

### 7.11 Interfaces (V2-IF)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-IF-001 | Every operational interface shall have exactly one authoritative producer, as listed in the interface register; the shared interfaces (`/tf`, `/tf_static`, `/diagnostics`, node status) shall have one producer per frame or node | V2D-SA-04; Prompt 3 §10 | A | Interface register (§11.4) | I, T | B | CF | NV |
| V2-IF-002 | Sensor-derived messages shall carry the acquisition time in their header; a node that transforms or republishes shall preserve it | Prompt 3 §12.6 | A | All producers | I, T | B | CF | NV |
| V2-IF-003 | Invalid or unavailable values shall be expressed by status fields (and NaN where a number is unavoidable), never by zeros or other in-range sentinels | V2-SYS-006 | D | Interface definitions | I, T | B | CF | NV |
| V2-IF-004 | QoS, rate, freshness limit and timeout behaviour of each interface shall be as stated in the register | Prompt 3 §14 | D | All nodes | I, T | U | NI | NV |
| V2-IF-005 | The interface package shall carry a version, and a version mismatch between hosts shall be detected at readiness evaluation | Prompt 3 §12.17 | D | `billiebot_interfaces`; safety_supervisor | T | B | NI | NV |
| V2-IF-006 | Operational nodes shall publish no bench or commissioning topics | Source finding | D | All operational nodes | I, T | B | CF | NV |
| V2-IF-007 | Each retired interface shall be removed together with its producers, consumers, launch entries and tests in one coordinated change | V2D-SA-04 | A | Migration plan (§11.6) | I | B | NI | NV |
| V2-IF-008 | Host software shall use only the firmware behaviour documented in the serial contracts and shall tolerate every documented failure mode | Prompt 3 §12.2, §14 | A | motor_nano_driver; sensor_nano_driver | I, T | B | PI | NV |
| V2-IF-009 | Each consumer shall enforce the maximum age stated for the data it consumes | Prompt 3 §14 | D | All consumers | T | U | CF | NV |

### 7.12 Configuration and calibration (V2-CFG)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-CFG-001 | Effective calibration values shall be resolved at run time with precedence `temporary_override > accepted_calibration > nominal` | EBR-F03 | A | config resolver | T | B | NI | NV |
| V2-CFG-002 | Every parameter shall have exactly one nominal owner; the register in this document is descriptive and shall not be read at run time | EBR-F03; Prompt 3 §12.14 | A | config resolver; documentation | I | B | PI | NV |
| V2-CFG-003 | Resolution shall happen at launch and shall inject effective values as parameter overrides; protected files shall not be rewritten | EBR-F03; CAD policy | A | config resolver; bringup | I, T | B | NI | NV |
| V2-CFG-004 | All consumers of a physical parameter shall receive the same effective value, and each node shall report the identity of the configuration it loaded | EBR-F03 | A | config resolver; all nodes | T | B | NI | NV |
| V2-CFG-005 | Invalid, expired, stale-baseline or incompatible calibration shall make resolution fail; motion-capable functions shall not start on a failed resolution | EBR-F03 | A | config resolver; bringup; safety_supervisor | T | B | NI | NV |
| V2-CFG-006 | A temporary override shall be local, untracked, attributed and expiring; it shall be visible in the runtime identity and in every record produced while active, and shall not be able to change safety timing or authorization conditions | EBR-F03 | A | config resolver | T, I | B | NI | NV |
| V2-CFG-007 | No historical or candidate value shall become accepted calibration without a recorded owner acceptance | EBR-F03 | A | Calibration workflow | I | B | IU | NV |
| V2-CFG-008 | Each parameter shall be classified as runtime-adjustable, restart-required, requalification-required or engineering-authorized | Prompt 3 §12.14 | D | Parameter register | I | B | NI | NV |
| V2-CFG-009 | Configuration files shall be validated against schemas at launch; unknown keys shall be errors | Prompt 3 §12.14; source finding | D | config resolver | T | B | NI | NV |
| V2-CFG-010 | Mission configuration (routes, waypoints, budgets, zones, degraded-monitoring policy) shall be validated, bound to a map identity and kept in the site configuration, which may be tracked (OQ-04) | Prompt 3 §12.14; EBR-F07; OQ-04; PC-08 | D | mission_manager; site configuration | T, I | B | CF | NV |
| V2-CFG-011 | The in-file calibration slots of `geometry.yaml` shall remain null | Owner decision of 2026-12-01 | A | Repository policy | I | B | IU | HD |
| V2-CFG-012 | A temporary override shall not remain effective because a mission began before its expiry: when a motion-relevant override expires during operation, the supervisor shall stop renewing the motion lease, the active mission shall end as `ABORTED_SYSTEM_FAILURE` with the reason *configuration expired*, and motion shall stay inhibited until the configuration is resolved again at a restart and motion is explicitly re-authorized; no geometry, calibration or control value shall change while the robot moves | EBR-F03; SR-10 | A | config resolver; safety_supervisor; mission_manager | T | B | NI | NV |

### 7.13 Deployment and runtime identity (V2-DEP)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-DEP-001 | The six deployment profiles shall be preserved, each with defined package roots and launch entry points | EBR-F09 | A | Deployment tooling | I | B | PI | NV |
| V2-DEP-002 | Each operational profile shall contain only the packages its host needs | EBR-F09; V2D-SA-03 | A | Package structure | A, I | Q | CF | AN |
| V2-DEP-003 | Each profile shall have a manifest of external dependencies, model files and runtime assets with versions and hashes | EBR-F09; Prompt 3 §12.17 | A | Deployment tooling | I, T | B | PI | NV |
| V2-DEP-004 | Each host shall publish and record a runtime identity at start-up: repository commit, profile, CAD baseline, firmware identities, effective configuration and calibration identity, model identities, map identity, interface version | Prompt 3 §12.17 | A | Runtime identity publisher | T, I | B | NI | NV |
| V2-DEP-005 | An identity element that cannot be established shall be reported as not established; none shall be fabricated | Prompt 3 §12.17 | A | Runtime identity publisher | I, T | B | NI | NV |
| V2-DEP-006 | A profile shall be called qualified only on clean-environment install, build, test and launch evidence for its target | EBR-F09 | A | Verification process | I | B | NI | NV |
| V2-DEP-007 | Deployments shall be built from a tagged commit; an untagged or modified source tree shall be flagged in the runtime identity | Prompt 3 §12.17 | D | Deployment tooling | T | B | NI | NV |
| V2-DEP-008 | Operational and commissioning profiles shall not own the same device concurrently | HF-06; V2-SAF-018 | D | Launch configuration; device locking | T | B | NI | NV |
| V2-DEP-009 | Excluded functions shall not be installed as launchable entry points in operational profiles | V2-SYS-010 | A | Package structure | I | B | CF | NV |
| V2-DEP-010 | Device naming and permissions shall be deterministic and defined per profile | HF-07; VO-11 | A | udev rules; profiles | I, T | B | CF | NV |
| V2-DEP-011 | ROS 2 Humble and CycloneDDS shall be retained; the compatibility of each host's operating system, Python, model runtimes and hardware-access libraries shall be evidenced, not assumed | Prompt 3 §12.15 | A | Platform baseline | I, T | B | PI | NV |

### 7.14 Operator interface (V2-HMI)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-HMI-001 | The console shall provide: supervision session control; readiness; device and system health; motion-authorization status; battery and link status; map selection and initial-pose entry or confirmation; patrol request, search request, mission status and mission cancellation; hold-to-run manual drive; dog-state display including the proximity-hold release; software stop; fault information and the re-authorization workflow; and the orderly shutdown request | V2D-SA-06; Prompt 3 §12.13 | A | operator_gateway; console page | D, T | B | NI | NV |
| V2-HMI-002 | Supervision shall be established only by an explicit operator action from the designated operator workstation and maintained only while that workstation's connection remains live; an SSH session, an RViz window or a Foxglove session shall not establish it; no periodic attention confirmation and no continuous hold-to-enable shall be required for autonomous missions. (The proposed mechanism — the console's WebSocket heartbeat — is a design choice of §25.4, not part of this requirement) | V2D-AD-05; OQ-02; Prompt 3 §12.13 | A | operator_gateway; safety_supervisor | T | U | NI | NV |
| V2-HMI-003 | The software stop control shall be available in every console state and shall be labelled as a software stop that is not an emergency stop | HF-20 | A | Console page | D, I | B | NI | NV |
| V2-HMI-004 | The console shall show the six motion-status distinctions, battery state with validity, and link states, without merging them | V2-SAF-011 | D | Console page | D, I | B | NI | NV |
| V2-HMI-005 | Re-authorization shall be an explicit sequence: view faults, clear, request authorization | Prompt 3 §12.13 | A | operator_gateway; safety_supervisor | T, D | B | NI | NV |
| V2-HMI-006 | Mission requests, fault clearing and authorization requests shall be accepted only from the operator gateway with a valid session identifier | V2-SYS-001; source finding | D | safety_supervisor; mission_manager | T | B | CF | NV |
| V2-HMI-007 | RViz shall be an engineering visualization tool; in operational profiles it shall have no path to command navigation or motion | V2D-SA-06 | D | Nav2 launch configuration; RViz configuration | I, T | B | CF | NV |
| V2-HMI-008 | Loss of the operator connection and loss of the Jetson–Pi link shall be detected, displayed and handled as different conditions | Prompt 3 §12.13 | A | operator_gateway; safety_supervisor | T | B | NI | NV |
| V2-HMI-009 | The console should give access to daily reports | Prompt 3 §12.13 (desirable) | A | Console page; report_access | D | B | PI | NV |
| V2-HMI-010 | The console shall remain a single-purpose local page whose functions are exactly those of V2-HMI-001 and V2-HMI-009 (the function table of §25.3); no map editor, video, tuning panel, history browser or comprehensive dashboard shall be added to it for V2 | V2D-SA-06; Prompt 3 §8 | A | Console page | I | B | NI | NV |

### 7.15 Operations: start-up, shutdown, timing, health (V2-OPS)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-OPS-001 | Start-up shall neither initiate a mission nor authorize motion | Prompt 3 §12.16 | A | bringup; safety_supervisor; mission_manager | T | B | PI | NV |
| V2-OPS-002 | Every operational node shall publish a status (state, reasons, configuration identity, data source); readiness shall be evaluated per capability from these statuses | Prompt 3 §12.16 | A | All nodes; safety_supervisor | T | B | NI | NV |
| V2-OPS-003 | The system shall behave as specified in the degraded-operation table for each listed failure | Prompt 3 §12.16 | A | §29.3 | T | B | NI | NV |
| V2-OPS-004 | Motion shall not resume automatically after a latched fault, a restart or a power interruption | Prompt 3 §12.16 | A | safety_supervisor; mission_manager | T | B | NI | NV |
| V2-OPS-005 | Passive sensing, dog-state estimation and logging shall continue while motion is inhibited, wherever their inputs are valid | V2D-AD-04; Prompt 3 §12.16 | A | Perception; cognition; persistence | T | B | PI | NV |
| V2-OPS-006 | Host clocks shall be synchronized on the local network; the measured offset shall be reported, and cross-host fusion shall be marked not evaluable when the offset bound is exceeded | Prompt 3 §12.15 | D | Host time service; host_monitor; dog_state_estimator | T | U | NI | NV |
| V2-OPS-007 | Timeouts and watchdogs shall use monotonic clocks; records shall use UTC | Prompt 3 §12.15 | D | All nodes | I, T | B | PI | NV |
| V2-OPS-008 | Shutdown shall be orderly (inhibit, end mission, flush, stop) and shall make no claim about physical power state | Prompt 3 §12.16 | A | safety_supervisor; host services | T | B | NI | NV |
| V2-OPS-009 | Motion-chain processes that restart shall return in the inhibited state; passive processes may be restarted automatically | Prompt 3 §12.16 | D | Launch configuration | T | B | NI | NV |
| V2-OPS-010 | DDS peers shall be configured statically with multicast disabled; network addresses shall live in the site configuration, which may be tracked (OQ-04); no credential or key shall be tracked | HW §16; EBR-F07; OQ-04 | D | bringup; site configuration | I | B | PI | NV |
| V2-OPS-011 | CPU, memory, storage, latency and bandwidth shall be measured on the targets against stated budgets before qualification; estimates shall be labelled as estimates | Prompt 3 §12.15 | A | host_monitor; verification process | T | U | NI | NV |
| V2-OPS-012 | After an unexpected power loss the system shall recover its database, record the interruption and start inhibited | Prompt 3 §12.16 | D | event_store; safety_supervisor | T | B | NI | NV |
| V2-OPS-013 | Health changes shall be recorded as events, with periodic low-rate snapshots | Prompt 3 §12.12 | D | host_monitor; record forwarder | T | B | NI | NV |

### 7.16 Simulation and development (V2-SIM)

| ID | Requirement | Source | T | Allocation | M | C | Impl | Ver |
|---|---|---|---|---|---|---|---|---|
| V2-SIM-001 | Simulated, mocked and replayed data shall be identified as such in node status, runtime identity and every record derived from them | Prompt 3 §12.18 | A | All nodes; record builder | T, I | B | NI | NV |
| V2-SIM-002 | Operational launch files shall have no mock option; a failed physical sensor shall never be replaced by mock data | Prompt 3 §12.18 | A | bringup packages; simulation package | I, T | B | CF | NV |
| V2-SIM-003 | Simulation, replay and offline test environments shall not contain or start any node that opens a physical actuator port | Prompt 3 §12.18 | A | Profiles; motor_nano_driver | I, T | B | PI | NV |
| V2-SIM-004 | The verification environments (offline, mocked ROS, Gazebo, replay, physical characterization, integrated physical, end-to-end mission) shall be distinct, and evidence shall be labelled with its environment | Prompt 3 §12.18, §17 | A | Verification process | I | B | PI | NV |
| V2-SIM-005 | Device simulators for both serial protocols shall reproduce the documented firmware behaviour, including its timing limits and fault modes | Prompt 3 §12.18 | D | Simulation package | T | B | PI | NV |
| V2-SIM-006 | Records produced outside the physical environments shall be written to a separate database and never to the operational store | V2-SIM-001 | D | event_store; profiles | T, I | B | NI | NV |

### 7.17 Baseline summary

| Area | Count | Directly approved (A) | Derived (D) |
|---|---|---|---|
| V2-SYS | 15 | 14 | 1 |
| V2-MOB | 19 | 9 | 10 |
| V2-PWR | 13 | 9 | 4 |
| V2-NAV | 17 | 5 | 12 |
| V2-PER | 23 | 15 | 8 |
| V2-COG | 16 | 11 | 5 |
| V2-MSN | 21 | 17 | 4 |
| V2-SAF | 23 | 17 | 6 |
| V2-DAT | 20 | 12 | 8 |
| V2-IF | 9 | 4 | 5 |
| V2-CFG | 12 | 9 | 3 |
| V2-DEP | 11 | 9 | 2 |
| V2-HMI | 10 | 7 | 3 |
| V2-OPS | 13 | 7 | 6 |
| V2-SIM | 6 | 4 | 2 |
| **Total** | **228** | **149** | **79** |

"Directly approved" means that the statement restates an owner decision, an explicit instruction of
the Prompt 3 assignment or an approved hardware constraint. The *wording*, the *allocation* and the
*acceptance criteria* are proposals of this document in every case. Implementation status across the
baseline, counted from the tables above: 101 not implemented (NI), 75 with a conflicting
implementation (CF), 44 partly implemented (PI) and 8 implemented in substance but unqualified (IU).
Verification status: 204 with no evidence (NV), 17 with analysis only (AN) and 7 historically demonstrated in
part under a different configuration (HD). No requirement is assessed as met and qualified. The
differences are the subject of §34 and §35.

### 7.18 Requirement change record (Revision 1)

Revision 1 adds four requirements and revises nineteen; none is deleted and no identifier is reused.
Every change implements an owner disposition of §3.4 or a consistency correction found in the
end-to-end review (SR-12). Classifications (A or D) are unchanged for revised requirements.

| Requirement | Change | Reason |
|---|---|---|
| V2-SYS-009 | Supervision is a connectivity contract with the owner nearby, not an attention check | SR-03, OQ-02 |
| V2-SYS-015 | A validated optional capability relaxes an operating restriction only through a revised PQR | SR-01, SR-06 |
| V2-MOB-008 | Pin commands are never issued in any profile; `o` and `u` only under a commissioning activity authorization | SR-01; consistency with §23.10 |
| V2-MOB-016 | Direction and sign evidence is held in the PQR | SR-01 |
| V2-PWR-003 | Accepted calibration, not nominal constants, for any operational use | SR-02 |
| V2-PWR-009 | Invalid battery state refuses and ends operational motion for all sources, without grace | SR-02, PC-07 |
| **V2-PWR-013 (new)** | Operational motion needs accepted calibration, valid fresh data, an established policy and PQR power qualification | SR-02 |
| V2-COG-001 | Single authority is the requirement; Jetson allocation is the design choice under V2D-SA-02 | SR-12 |
| V2-COG-008 | `STATIONARY` defined as no motion above threshold over a valid interval | SR-11 |
| V2-MSN-012 | Cancellation order: revoke, cancel Nav2, confirm stop, record | SR-08 |
| V2-MSN-016 | Outcome chosen by cause (`ABORTED_SAFETY` or `ABORTED_SYSTEM_FAILURE`) | SR-08, PC-08 |
| V2-SAF-006 | Authorization conditions include the PQR, valid effective configuration and the Pi link for navigation | SR-01, SR-10, PC-08 |
| V2-SAF-009 | Supervision loss criterion is connectivity time-out only | SR-03 |
| V2-SAF-021 | Pi link loss ends an active mission in an orderly way | PC-08 |
| **V2-SAF-022 (new)** | Operational motion only under a valid, matching PQR | SR-01 |
| **V2-SAF-023 (new)** | Commissioning activities only under an activity authorization | SR-01 |
| V2-DAT-020 | Site data may be tracked; secrets never | OQ-04 |
| V2-CFG-010 | Site configuration layer may be tracked; secrets in an untracked file | OQ-04 |
| **V2-CFG-012 (new)** | Expiry of an override during operation ends motion without changing the effective values | SR-10 |
| V2-HMI-001 | Console function list aligned with the §25.3 function table (battery and link status, map and initial pose, hold-to-run, dog state) | SR-03, SR-12 |
| V2-HMI-002 | Heartbeat and link indicators; no attention confirmation | SR-03 |
| V2-HMI-010 | Console scope stated as exactly the §25.3 function table | SR-12 |
| V2-OPS-010 | Public-repository rule restated per OQ-04 | OQ-04 |

---

# Part II — Architecture

## 8. Logical software architecture

### 8.1 Design principles and how they are applied

| Principle | Application in this design |
|---|---|
| Requirements-driven architecture | Every component exists because requirements are allocated to it (§7 "Allocation"); components with no V2 requirement are excluded (§10.4) |
| Justified software reuse | Each existing subsystem has a disposition with source-backed rationale (§34). No clean-sheet rewrite is proposed: serial parsing, audio capture, the XVF3800 control code, the Nav2/SLAM/EKF configuration base and the CAD-derived description are retained or refactored |
| Separation of concerns | Sensing, state estimation, mission intent, safety authority, persistence and operator interaction are separate components with one-way dependencies (Figure SW-04) |
| Single authoritative ownership | One producer per interface (§11.4); one serial owner per device; one dog-state authority; one event-store writer; one TF publisher per transform |
| Hardware abstraction | Device drivers publish measurements with validity; policy lives above them (battery_monitor above sensor_nano_driver; estimator above detectors) |
| Deterministic orchestration and fusion | Explicit state machines and rule tables with stated parameters; no learned policy (V2-SYS-014) |
| Fault containment | Motion-chain processes are separate and fail to the inhibited state; Pi failures cannot authorize or command motion; passive functions continue when motion is inhibited |
| Controlled configuration | Option C+ resolution at launch; one nominal owner per parameter; configuration identity reported by every node (§26) |
| Explicit measurement validity | Validity, acquisition time and source travel with every measurement; sentinels are forbidden (V2-IF-003) |
| Verification by design | Algorithms are pure library modules testable offline; device simulators reproduce the serial contracts; every requirement has a verification objective (§32) |
| Minimal target-specific deployment | Host-specific bring-up packages; perception split by host dependency (§10.3) |
| Local-first operation | No Internet or cloud dependence (V2-SYS-011) |
| Controlled extensibility | Stable typed observation and record interfaces; no placeholder learning or intervention components (§8.6) |

### 8.2 Logical blocks

**Figure SW-04 — Logical block architecture (AS DESIGNED).** Arrows show the direction of data
or authority. The safety supervisor has authority over motion; the mission manager has intent only.
Requirements: V2-SAF-001…004, V2-COG-001, V2-DAT-001, V2-MSN-017.

```mermaid
flowchart TB
  subgraph OPR["Operator interaction"]
    CON["Console page"] <--> GW["Operator gateway"]
  end
  subgraph MSN["Mission intent"]
    MM["Mission manager<br/>hierarchical state machine"]
  end
  subgraph SAF["Safety authority, software only"]
    SUP["Safety supervisor<br/>authorization lease, fault latch, readiness"]
    ARB["Motion arbiter<br/>source selection, envelope clamp"]
  end
  subgraph NAV["Navigation"]
    N2["Nav2: planner, controller, bounded recovery"]
    LOC["Localization or mapping"]
    EKF["State estimator, TF"]
  end
  subgraph MOB["Mobility"]
    DRV["Motor Nano driver<br/>conversion, limits, odometry"]
  end
  subgraph PWR["Robot state sensing"]
    SND["Sensor Nano driver"] --> BAT["Battery monitor<br/>validity and power policy"]
  end
  subgraph PER["Perception, independent per sensor"]
    RGB["RGB-D dog detector"]
    THM["Thermal candidate detector"]
    ACU["Acoustic monitor<br/>episodes, loud noise"]
  end
  subgraph COG["Dog state"]
    EST["Dog state estimator<br/>validity, association, tracking"]
  end
  subgraph DAT["Persistence and reporting"]
    FWD["Record forwarders"] --> STO["Event store, single writer"] --> REP["Daily report"]
  end
  GW -->|"mission request, cancel"| MM
  GW -->|"session, heartbeat, stop, clear"| SUP
  MM -->|"authorization request"| SUP
  MM -->|"goals"| N2
  N2 -->|"velocity"| ARB
  GW -->|"manual velocity"| ARB
  SUP -->|"lease, source, envelope"| ARB
  SUP -->|"lease"| DRV
  ARB -->|"authorized command"| DRV
  DRV -->|"odometry, base status"| EKF
  DRV -->|"base status"| SUP
  EKF --> LOC --> N2
  BAT -->|"power status"| SUP
  RGB --> EST
  THM --> EST
  ACU --> EST
  EST -->|"dog state"| MM
  EST -->|"dog state"| SUP
  EST -->|"keep-out"| N2
  MM --> FWD
  EST --> FWD
  SUP --> FWD
  ACU --> FWD
  REP --> GW
```

### 8.3 Ownership of critical decisions

| Decision | Sole owner | Others may |
|---|---|---|
| Whether motion is authorized | Safety supervisor | Request it (mission manager, gateway on behalf of the operator); request a stop (any node) |
| Which command source is selected | Safety supervisor (enforced by the arbiter) | — |
| What the robot should do next in a mission | Mission manager | — |
| What velocity is sent to the Motor Nano | Motor Nano driver, from the arbiter's authorized command, after its own checks | — |
| Whether a dog is present, where, and whether it is moving | Dog state estimator | Supply observations (perception nodes) |
| Whether the battery measurement is valid, and the power-policy state | Battery monitor | — |
| Whether a fault latch is cleared | Operator, through the supervisor | Never the mission manager (V2-MSN-017) |
| What is stored | Event store (single writer) | Submit records (forwarders) |
| Effective configuration values | Configuration resolver at launch | — |

### 8.4 Life of an observation

1. **Acquisition.** A sensor node captures data and assigns the acquisition time (§27.2).
2. **Per-sensor processing.** The node produces an observation with validity fields. It draws no
   conclusion about the dog's presence (V2-PER-009).
3. **Validation.** The estimator checks age, order, validity and, for Pi-origin data, the clock
   offset bound (V2-COG-012).
4. **Association and tracking.** RGB detections drive the track; thermal candidates are tested for
   bearing and time consistency; acoustic episodes are tested for temporal co-occurrence (§21).
5. **State.** The estimator publishes the multi-dimensional dog state with ages and flags.
6. **Use.** The mission manager consumes the state for its transitions; the supervisor consumes it
   for the near-dog envelope and proximity inhibit; Nav2 consumes the keep-out.
7. **Record.** The estimator and the acoustic monitor emit typed records; forwarders deliver them to
   the store; the daily report aggregates them with coverage (§24).

### 8.5 Trade studies

Each study states the options considered, the criteria that decided it and the result. Results are
**proposed** [PRO] unless they follow an owner decision.

| TS | Question | Options | Deciding considerations | Result |
|---|---|---|---|---|
| TS-01 | Host of the authoritative dog state | (a) Jetson; (b) Pi, as implemented (`state_fusion` is launched by `pi.launch.py`) | The primary evidence (RGB-D) and the consumers that need low latency (mission, keep-out, near-dog envelope) are on the Jetson. With (b), every mission decision and every motion restriction near the dog would depend on two Wi-Fi hops and on the Pi being alive. Load: the estimator is a 5 Hz rule-based filter, negligible beside Nav2 | **(a) Jetson.** V2D-SA-02 followed |
| TS-02 | Mission orchestration | (a) hierarchical state machine; (b) BehaviorTree.CPP, as historically designed; (c) keep the flat Python mode switch | The V2 mission is a small set of modes with strict guards, priorities, budgets and explicit outcomes; a state machine expresses these directly and is testable transition by transition. (b) exists only as an XML tree whose node types are mostly unimplemented and that is never executed; its content (acoustic reordering, stress proxy, approach, speech) is excluded. (c) has no hierarchy, no guards and no navigation | **(a)**, implemented as an explicit transition table in Python without a new framework dependency. V2D-SA-05 followed. Nav2 keeps its behaviour trees |
| TS-03 | Motion gating topology | (a) multiplexer with lock topics; (b) arbiter plus a time-limited lease enforced again inside the driver; (c) lidar collision monitor alone | (a) fails open if the lock publisher dies with the lock released; (c) addresses obstacles, not authority. (b) makes absence of authority the default and lets the driver bound motion without the supervisor (V2-SAF-019) | **(b)**, with (c) added as an upstream layer (TS-14) |
| TS-04 | Where battery validity and policy live | (a) inside the Sensor Nano driver; (b) a separate battery monitor | The driver should know the protocol, not the policy. (b) keeps one publisher of `/battery_state`, one place for calibration and thresholds, and allows offline tests of the policy against recorded raw data | **(b)**, as a separate node in the safety package |
| TS-05 | Persistence | (a) one SQLite store on the Pi, single writer; (b) store on the Jetson; (c) rosbag; (d) replicated or cloud store | SQLite is already used, needs no server and suits the write rate (§24.8). The Pi is preferred for storage (V2D-SA-02) and its storage load is independent of navigation. (c) stores messages, not typed records, and tends towards raw data retention. (d) has no requirement behind it | **(a)** with bounded spools on the producers. V2D-SA-02 followed |
| TS-06 | Record transport between hosts | (a) reliable topic; (b) acknowledged batch service with idempotent keys; (c) file synchronization | A topic gives no delivery confirmation across a Wi-Fi outage; (c) adds a second mechanism and latency. (b) gives at-least-once delivery with duplicate suppression and exact loss accounting | **(b)** |
| TS-07 | Thermal-to-RGB association | (a) bearing-level association; (b) full projection and registration with depth | The two sensors are 28 mm apart vertically; parallax is 1.6° at 1 m and 0.8° at 2 m, against a thermal pixel of 1.72° × 1.46° (AN-14). Registration finer than a pixel adds nothing | **(a)**, with a measured boresight offset and an evaluability test |
| TS-08 | Deployment mechanism | (a) tag-pinned selective source build per profile; (b) release bundles; (c) Debian packages; (d) containers on both hosts | Two targets and one developer do not justify a packaging pipeline. (a) builds on the existing profile groundwork. The Pi already needs a 22.04 container to run Humble at all (§28.2), which is an environment, not a new deployment platform | **(a)**; the Pi container is retained as the Humble environment |
| TS-09 | Operator console | (a) native ROS console on the workstation; (b) single local web page served by a gateway on the Jetson; (c) terminal interface over SSH | (a) needs ROS 2 and a working DDS path on the workstation; the workstation (the owner's MacBook Pro, OQ-03) runs ROS in a container, whose DDS reachability from the robot network is unverified. (c) produces its heartbeat on the Jetson, so it cannot show that the operator's link is alive. (b) needs only a browser, and its heartbeat shows that the workstation, the link and the gateway are communicating | **(b)**. RViz remains the engineering tool (V2D-SA-06); Foxglove is an approved telemetry viewer |
| TS-10 | Low obstacles | (a) operating restrictions only; (b) add a dog keep-out from valid dog positions; (c) add a depth-derived obstacle source | The lidar plane is 0.252 m above the floor (AN-11). (b) is cheap and uses data the system already has, but exists only while the dog is seen. (c) could cover a forward corridor from about 0.32 m beyond the bumper, but needs depth frames on the host, characterization and processing budget | **(a) + (b)** as the baseline; **(c)** as a conditional capability pending characterization |
| TS-11 | Option C+ at run time | (a) resolver at launch generating parameter overrides; (b) each node reads the layers; (c) a parameter server node | (b) duplicates precedence logic in every node and allows inconsistency. (c) adds a runtime single point of failure and allows mid-run change. (a) resolves once, fails closed, and records one identity | **(a)** |
| TS-12 | Where acoustic windows become episodes | (a) on the Pi, in the acoustic monitor; (b) on the Jetson | Episode timing is defined in the audio sample domain; aggregating at the source avoids sending every window over Wi-Fi and keeps the result independent of the link | **(a)**; attribution, which needs visual state, stays in the estimator |
| TS-13 | Bring-up packaging | (a) one bring-up package; (b) one per host | (a) makes the Pi closure 9 of 11 packages (`tools/deployment` groundwork); (b) removes the cross-host dependency edge | **(b)** |
| TS-14 | Nav2 velocity chain | (a) controller output direct, as implemented; (b) add velocity smoother and collision monitor before arbitration | (b) bounds acceleration in one place and adds a lidar stop/slow-down layer, using standard Nav2 components. Their availability in the installed Humble binaries is to be confirmed in the clean-environment build (SVO-DEP-011) | **(b)** |
| TS-15 | Commissioning-tool packaging (Revision 1, SR-10) | (a) one `sensor_tests` package depending on both hosts' device packages, as in Revision 0; (b) one package whose tools depend on no device package; (c) split by host | (a) puts DepthAI on the Pi and Blinka, the MLX90640 library and the audio runtime on the Jetson, and makes the commissioning closures 18 and 9. (b) is not possible: the Motor Nano commissioning tool and the device benches genuinely use the device libraries. (c) mirrors the bring-up split (TS-13) at the cost of one package | **(c)**: `sensor_tests_jetson` and `sensor_tests_pi` |

### 8.6 Extensibility toward future Behaviour AI

The design keeps three seams and builds nothing behind them:

1. **Typed observation and state interfaces** (IF-ROS-31 to -36) that a future consumer can read
   without changes to perception.
2. **Typed, versioned records** (§24.5) that could later serve as a dataset. V2 stores no reward,
   action or outcome fields; the `action` and `outcome` columns of the existing logger are removed.
3. **The mission manager's closed set of mission types**: a future mission type would be a new
   sub-machine behind the same request, authorization and outcome contract.

No policy plug-in, context vector, stress proxy, intervention action or actuator placeholder is
part of V2 (V2-SYS-004, V2-COG-009).

---

## 9. Physical deployment architecture

### 9.1 Hosts and peripherals

**Figure SW-05 — Physical deployment (AS DESIGNED).** Peripheral allocation is the approved one
[APP]; software allocation is proposed [PRO]. Requirements: V2-DEP-002, V2-COG-001, V2-DAT-001.

```mermaid
flowchart LR
  subgraph JET["Jetson Orin Nano: authoritative robot and dog state, motion"]
    direction TB
    J1["motor_nano_driver"]
    J2["sensor_nano_driver, battery_monitor"]
    J3["safety_supervisor, motion_arbiter"]
    J4["robot_state_publisher, EKF"]
    J5["rplidar, AMCL or SLAM Toolbox, Nav2 chain"]
    J6["oakd_detector"]
    J7["dog_state_estimator, dog_keepout_source"]
    J8["mission_manager"]
    J9["operator_gateway"]
    J10["record_forwarder, host_monitor"]
  end
  subgraph PI["Raspberry Pi 5: auxiliary sensing, storage, reporting"]
    direction TB
    P1["thermal_camera"]
    P2["acoustic_monitor"]
    P3["event_store"]
    P4["daily_report, report_access"]
    P5["record_forwarder, host_monitor"]
  end
  subgraph WSN["Operator workstation: owner's MacBook Pro"]
    W1["Browser: console"]
    W2["RViz, engineering"]
    W3["Foxglove, telemetry viewing"]
  end
  MN["Motor Nano"] --- J1
  SN["Sensor Nano"] --- J2
  LID["RPLidar A1"] --- J5
  OAK["OAK-D Lite"] --- J6
  MLX["MLX90640"] --- P1
  MIC["ReSpeaker XVF3800"] --- P2
  JET <-->|"Wi-Fi: DDS topics, record service"| PI
  W1 <-->|"Wi-Fi: HTTP, WebSocket"| J9
  W1 -->|"Wi-Fi: HTTP read-only"| P4
  W2 -.->|"Wi-Fi: DDS, unverified path"| JET
  W3 -.->|"Wi-Fi: read-only telemetry, path to be confirmed"| JET
```

### 9.2 Allocation analysis

The owner's preferred allocation (Prompt 3 §10.1) is adopted without change. The analysis below
shows why it holds.

| Criterion | Finding | Status |
|---|---|---|
| **Peripheral binding** | Drivers must run where the device is attached; this fixes the motor, Sensor Nano, lidar and OAK-D software on the Jetson and the thermal and acoustic software on the Pi | [APP] |
| **Latency** | The motion chain (Nav2 → arbiter → driver → Motor Nano) and its authorization inputs (lease, base status, battery, lidar freshness, dog state) are all on one host, so no motion decision waits on Wi-Fi. The only Wi-Fi input to motion authority is the operator heartbeat, whose loss is fail-inhibited by design. The Jetson–Pi link is a condition for the navigation source only (C14, §23.4): its loss ends an autonomous mission in an orderly way (V2-SAF-021) but does not affect manual driving and latches nothing | [DER] |
| **Dependency** | The Jetson needs DepthAI, Nav2, SLAM Toolbox, robot_localization and pyserial; the Pi needs Blinka, the MLX90640 library, PortAudio, a TFLite runtime, pyusb and SQLite. No library is needed on both hosts except the common and interface packages | [DER] from `tools/deployment` and package inspection |
| **Fault containment** | A Pi failure removes thermal and acoustic evidence, the store and reports. It cannot authorize or command motion and does not affect the RGB-based dog state; records spool on the Jetson (bounded). Under the owner's conservative degraded-operation policy (PC-08, §29.3) it ends an active autonomous mission rather than letting the mission continue degraded. A Jetson failure removes all authorized motion and the dog state; the Pi can continue acoustic episodes and coverage records locally | [DER]; [APP] PC-08 |
| **Resources** | The detector network runs on the OAK-D, not on the Jetson. Jetson load is dominated by Nav2, AMCL and SLAM (mapping only). Pi load is one audio model at 2 windows per second, a 4 Hz thermal frame and a low-rate database. Nothing measured on the targets is available; see §28 | [UNV] |
| **Storage** | The store grows on the Pi (estimate 1–7 MB per day, §24.8), away from the host whose disk also carries maps and logs | [DER] |

**Splitting the existing cognition package** (Prompt 3 §10.1). It is split. The authoritative state
estimation moves to the Jetson (new content in `billiebot_cognition`); persistence and reporting
become `billiebot_reporting` on the Pi. The two parts have different hosts, dependencies, failure
consequences and test needs, and today they are coupled only by accident of packaging.

### 9.3 Processes

A node is a ROS entity; a process is an operating-system unit of failure. Process boundaries are
chosen for fault containment, not for electrical independence: **two processes on the same computer
do not constitute an independent safety channel.**

| Host | Process | Nodes | Restart policy | Why its own process |
|---|---|---|---|---|
| Jetson | `motor_nano_driver` | motor_nano_driver | No automatic restart; returns inhibited | Serial owner; last software stage before the firmware |
| Jetson | `motion_arbiter` | motion_arbiter | No automatic restart; returns inhibited | Independent enforcement of source selection and envelope |
| Jetson | `safety_supervisor` | safety_supervisor | No automatic restart; returns `FAULT_LATCHED` | Must not share fate with the mission manager (V2-SAF-001) |
| Jetson | `sensor_nano_driver` | sensor_nano_driver | Automatic, with settle time | Serial owner |
| Jetson | `battery_monitor` | battery_monitor | Automatic; state restarts `UNKNOWN` | Policy separable from the driver (TS-04) |
| Jetson | `robot_state` | robot_state_publisher, ekf_filter_node | Automatic | Standard components |
| Jetson | `lidar` | rplidar_node | Automatic | Device driver |
| Jetson | `nav2_container` | map_server, amcl, planner, controller, behaviours, bt_navigator, velocity smoother, collision monitor, lifecycle manager (composed) | Manual; lifecycle-managed | One DDS participant instead of about ten (§9.4) |
| Jetson | `slam` | slam_toolbox (mapping mode only) | Manual | Never concurrent with AMCL |
| Jetson | `oakd_detector` | oakd_detector | Automatic | Device driver with a blocking SDK |
| Jetson | `dog_state` | dog_state_estimator, dog_keepout_source | Automatic; state restarts unknown | Authoritative state |
| Jetson | `mission_manager` | mission_manager | No automatic restart; returns idle | Mission intent |
| Jetson | `operator_gateway` | operator_gateway (ROS node plus HTTP/WebSocket server) | Automatic; sessions are lost on restart, which is fail-inhibited | Network-facing |
| Jetson, Pi | `record_forwarder` | record_forwarder | Automatic; spool persists | Decouples producers from the store |
| Jetson, Pi | `host_monitor` | host_monitor | Automatic | Host metrics, clock offset, runtime identity |
| Pi | `thermal_camera` | thermal_camera | Automatic | Device driver |
| Pi | `acoustic_monitor` | acoustic_monitor | Automatic | Device driver and model runtime |
| Pi | `event_store` | event_store | Automatic, after integrity check | Single writer |
| Pi | `daily_report` | — (command-line program, no ROS) | Run by the host scheduler | Needs only read access to the database |
| Pi | `report_access` | — (static HTTP file server, no ROS) | Automatic | Read-only |

### 9.4 Network and DDS

| Item | AS IMPLEMENTED | AS DESIGNED |
|---|---|---|
| Middleware | CycloneDDS, static unicast peers, multicast disabled, `MaxAutoParticipantIndex` 32 (`billiebot_bringup/config/cyclonedds.xml`) | Retained [PRO]. No evidence justifies a change |
| Peers | Two literal network addresses committed in the public file; no workstation peer | Addresses are kept in the site configuration layer, separate from robot-generic configuration (V2-OPS-010). The owner accepts site-specific network configuration in the public repository (OQ-04), so this is a configuration-structure choice, not a privacy removal. A workstation peer is added only for engineering visualization |
| Domain | Not fixed in the repository | A fixed `ROS_DOMAIN_ID` in site configuration |
| Participant budget | Each process is one participant; the participant-index limit allows 33 per host | Target Jetson count ≈ 17 with Nav2 composed (≈ 27 if not), leaving room for command-line tools, each of which also consumes an index [DER] |
| Cross-host traffic | Detections, thermal blobs and images, audio events, dog state, across Wi-Fi in both directions | Thermal candidates, acoustic events and activity, record batches, node status, clock monitoring: a few kB/s (§28.4) |
| Loss detection | None | Liveliness and deadline QoS on cross-host topics; host_monitor measures round-trip time; the supervisor exposes link state (V2-HMI-008) |

---

## 10. ROS package architecture

### 10.1 Existing packages (AS IMPLEMENTED)

Eleven packages under `billiebot_ws/src/`.

**Figure SW-06 — Existing package dependencies (AS IMPLEMENTED).** Edges are `package.xml`
dependencies at the inspection commit; dashed edges are run-time Python imports that are **not
declared**.

```mermaid
flowchart TB
  BR["billiebot_bringup"] --> DE["billiebot_description"]
  BR --> BA["billiebot_base"]
  BR --> NA["billiebot_navigation"]
  BR --> PE["billiebot_perception<br/>Jetson and Pi nodes together"]
  BR --> AU["billiebot_audio"]
  BR --> CO["billiebot_cognition<br/>fusion, logger, report, web server"]
  BR --> MI["billiebot_mission"]
  BA --> IN["billiebot_interfaces"]
  PE --> IN
  AU --> IN
  CO --> IN
  MI --> IN
  ST["billiebot_sensor_tests<br/>bench suite, holds the only Sensor Nano bridge"] --> MI
  ST --> PE
  ST --> AU
  TE["billiebot_tests"] --> IN
  PE -.-> X1["depthai, MLX90640 and Blinka,<br/>picamera2, numpy"]
  AU -.-> X2["sounddevice, TFLite runtime,<br/>pyusb, numpy"]
  CO -.-> X3["PyYAML, FastAPI, uvicorn,<br/>Jinja2, markdown, matplotlib"]
```

| Package | Contents (operationally reachable unless noted) | Evidence |
|---|---|---|
| `billiebot_interfaces` | 6 messages, 3 services, 5 actions; several serve excluded functions | `msg/`, `srv/`, `action/` |
| `billiebot_description` | CAD-derived URDF/xacro, `geometry.yaml`; 10 Tier 1 and 3 Tier 2 protected files | `tools/validation/` policy |
| `billiebot_base` | `base_bridge` (motor serial, odometry, battery from the Motor Nano, `/e_stop`), `mock_scan` | `base_bridge.py` |
| `billiebot_navigation` | Nav2, AMCL, SLAM Toolbox and EKF configuration and launch; a tracked residential map | `config/`, `maps/` |
| `billiebot_perception` | `oakd_dog_detector`, `dog_locator` (Jetson); `thermal_node`, `noir_cam_node` (Pi) | `setup.py` L25–30 |
| `billiebot_audio` | `audio_classifier`, ring buffer, XVF3800 control; `speaker_node` (excluded hardware) | `launch/audio.launch.py` L18–32 |
| `billiebot_cognition` | `state_fusion`, `dog_logger`, `daily_report`, `report_server`; no tests | package contents |
| `billiebot_mission` | `mission_controller`, `approach_dog_server`, `retreat_server`, `speak_server`, `dispense_treat_server`; a C++ behaviour-tree node library that nothing loads; no tests | `launch/mission.launch.py` L18–55; `CMakeLists.txt` |
| `billiebot_bringup` | Numbered launch ladder, `jetson.launch.py`, `pi.launch.py`, DDS configuration, udev rule | `package.xml` L12–22 |
| `billiebot_sensor_tests` | Bench suite; contains `sensor_nano_bridge` and the protocol parser | `sensor_nano/` |
| `billiebot_tests` | Interface tests and a mock-stack script | `test/`, `scripts/` |

### 10.2 Structural problems

| # | Problem | Evidence | Consequence |
|---|---|---|---|
| 1 | The bring-up package depends on every subsystem package | `billiebot_bringup/package.xml` L12–22 | The Pi profile closure is 9 of 11 packages; it would be 4 without bring-up (`tools/deployment` groundwork) |
| 2 | One perception package holds Jetson and Pi nodes with disjoint device libraries | `billiebot_perception/setup.py` L25–30 | Either host must carry the other's dependencies, or imports fail at run time |
| 3 | The only Sensor Nano host software lives in the bench suite, which depends on mission, perception, audio and visualization packages | `billiebot_sensor_tests/package.xml` | No production path to the authoritative battery measurement (HF-09) |
| 4 | Cognition, persistence, reporting and a web server share a package and a host | `billiebot_cognition` | State authority on the wrong host (TS-01); undeclared dependencies |
| 5 | Excluded functions are built, installed and launched | `mission.launch.py`, `audio.launch.py`, `pi.launch.py` | Violates V2-SYS-010, V2-DEP-009 |
| 6 | External Python dependencies and model files are not declared anywhere a build tool reads | Figure SW-06 dashed edges; `tools/deployment/README.md` | A clean target cannot be reproduced from package metadata |
| 7 | No package owns safety supervision | — | Motion authority is spread over `base_bridge` (`/e_stop`) and `mission_controller` (`SAFE` label) |
| 8 | Mock substitution is a launch argument of operational launch files | `01_lidar.launch.py`, `base.launch.py` (`mock`) | Violates V2-SIM-002 |

### 10.3 Proposed packages (AS DESIGNED)

Nineteen packages. V2D-SA-03 permits justified restructuring; each change below is justified by a
deployment, dependency or fault boundary. **No restructuring is performed by this document.**
Revision 1 recomputed every closure from the edges below (SR-10): Revision 0 had the commissioning
tools depend on both hosts' device packages and the integration tests depend on both bring-up
packages, which made the Jetson commissioning closure 18 of 18 packages and the Pi commissioning
closure 9, not "operational + 2" and "operational + 1" as stated. The commissioning tools are
therefore split by host (TS-15) and the integration tests no longer depend on the bring-up packages.

**Figure SW-07 — Proposed package dependencies (AS DESIGNED).** Colours of the original are
replaced by grouping: host-specific bring-up packages depend downward only; no package is needed on
both hosts except `billiebot_interfaces` and `billiebot_common`.

```mermaid
flowchart TB
  subgraph JETP["Jetson operational closure: 11 packages"]
    BJ["billiebot_bringup_jetson"]
    BA2["billiebot_base<br/>motor and Sensor Nano drivers"]
    SA2["billiebot_safety"]
    NA2["billiebot_navigation"]
    PR2["billiebot_perception_rgbd"]
    CO2["billiebot_cognition"]
    MI2["billiebot_mission"]
    OP2["billiebot_operator"]
    DE2["billiebot_description"]
  end
  subgraph PIP["Pi operational closure: 6 packages"]
    BP["billiebot_bringup_pi"]
    PT2["billiebot_perception_thermal"]
    AU2["billiebot_audio"]
    RE2["billiebot_reporting"]
  end
  subgraph SHR["On both hosts"]
    CM2["billiebot_common"]
    IN2["billiebot_interfaces"]
  end
  subgraph CMJ["Jetson commissioning only"]
    CTJ["billiebot_sensor_tests_jetson<br/>Jetson commissioning tools"]
  end
  subgraph CMP["Pi commissioning only"]
    CTP["billiebot_sensor_tests_pi<br/>Pi commissioning tools"]
  end
  subgraph DEV["Development and CI only"]
    SI2["billiebot_sim"]
    TE2["billiebot_tests"]
  end
  BJ --> BA2 & SA2 & NA2 & PR2 & CO2 & MI2 & OP2 & DE2
  BP --> PT2 & AU2 & RE2
  BA2 & SA2 & NA2 & PR2 & CO2 & MI2 & OP2 & PT2 & AU2 & RE2 --> CM2
  CM2 --> IN2
  SI2 --> BA2
  SI2 --> DE2
  CTJ --> BA2 & SA2 & PR2
  CTP --> PT2 & AU2
  TE2 --> SI2 & SA2 & MI2 & CO2 & OP2 & NA2 & RE2
```

| Package | Disposition | Contents | Host | Justification |
|---|---|---|---|---|
| `billiebot_interfaces` | Refactor | V2 messages, services, actions (Appendix A); excluded definitions removed; version constant | Both | V2D-SA-04; V2-IF-005 |
| `billiebot_common` | New | Configuration resolver; node-status helper; record builder and forwarder with spool; host_monitor; time utilities | Both | One implementation of cross-cutting contracts instead of one per node |
| `billiebot_description` | Retain | Unchanged (protected) | Jetson | CAD baseline |
| `billiebot_base` | Redesign | `motor_nano_driver`; `sensor_nano_driver`; serial role verification; both protocol libraries (the Sensor Nano parser moves here from the bench suite); differential-drive library (from `tools/kinematics`) | Jetson | Both serial devices are on the Jetson; HF-09 needs a production driver; one package for device access keeps the dependency set (pyserial) in one place. A separate package per Nano is not justified |
| `billiebot_safety` | New | `safety_supervisor`, `motion_arbiter`, `battery_monitor` | Jetson | A dedicated owner for motion authority and power policy; independent of mission code |
| `billiebot_navigation` | Refactor | Nav2, AMCL, SLAM and EKF configuration; velocity smoother and collision monitor configuration; `dog_keepout_source`; route tooling. Maps and routes leave the repository | Jetson | Retains a working base; adds the velocity chain (TS-14) |
| `billiebot_perception_rgbd` | Split | `oakd_detector` | Jetson | DepthAI dependency only on the Jetson |
| `billiebot_perception_thermal` | Split | `thermal_camera` | Pi | Blinka and MLX90640 dependency only on the Pi |
| `billiebot_audio` | Refactor | `acoustic_monitor` (capture, classification, level, episodes); XVF3800 control; `speaker_node` removed | Pi | Reuses tested capture and device control |
| `billiebot_cognition` | Redesign | `dog_state_estimator` | Jetson | TS-01 |
| `billiebot_mission` | Redesign | `mission_manager` (state machine, pose selector); all existing servers and the C++ library removed | Jetson | TS-02 |
| `billiebot_reporting` | New (from cognition) | `event_store`, record schemas and migrations, `daily_report`, `report_access` | Pi | TS-05; separates storage from state authority |
| `billiebot_operator` | New | `operator_gateway`, console page, RViz configuration | Jetson | TS-09 |
| `billiebot_bringup_jetson`, `billiebot_bringup_pi` | Split | Host launch files, device rules, DDS template | One each | TS-13 |
| `billiebot_sim` | New | Motor Nano and Sensor Nano protocol simulators, synthetic scan, Gazebo launch, replay launch | Development, CI | V2-SIM-002: mocks leave the operational packages |
| `billiebot_sensor_tests_jetson` | Split (from `billiebot_sensor_tests`) | Characterization tools for the Jetson devices (Motor Nano commissioning tool, Sensor Nano, battery and IMU, lidar, OAK-D); uses the production drivers and, for battery-to-inhibit propagation, the production `billiebot_safety` nodes; no dependency on mission | Jetson commissioning | Removes problem 3; one host's device libraries only (TS-15) |
| `billiebot_sensor_tests_pi` | Split (from `billiebot_sensor_tests`) | Characterization tools for the thermal sensor and microphone, with explicit capture | Pi commissioning | One host's device libraries only (TS-15) |
| `billiebot_tests` | Refactor | Cross-package integration tests against the device simulators and the mocked stack. Depends on the logic packages under test and on `billiebot_sim`, **not** on the bring-up packages or the device-SDK packages (`perception_rgbd`, `perception_thermal`, `audio`), whose library modules are unit-tested in their own packages | Development, CI | Keeps device SDKs out of the integration-test closure |

**What does not become a package.** The battery policy, the pose selector, the tracker, the episode
aggregator, the kinematics and the protocol parsers are **library modules** inside the packages
above, each testable without ROS. A new responsibility did not automatically produce a new package:
five new packages (`common`, `safety`, `reporting`, `operator`, `sim`) and three host splits
(perception, bring-up, sensor tests) are proposed, each for a host, dependency or authority boundary.

**Dependency edges and closures (Revision 1, recomputed).** Every edge in Figure SW-07 is listed
here with its reason; closures were computed recursively from these edges (Appendix C).

| From | To | Reason |
|---|---|---|
| Every package except `interfaces`, `common`, `description` | `common` | Resolver, node status, record builder |
| `common` | `interfaces` | Status and record messages |
| `bringup_jetson` | `base`, `safety`, `navigation`, `perception_rgbd`, `cognition`, `mission`, `operator`, `description` | Launches their nodes and files |
| `bringup_pi` | `perception_thermal`, `audio`, `reporting` | Launches their nodes |
| `sim` | `base`, `description` | Reuses the protocol libraries; robot description for Gazebo |
| `sensor_tests_jetson` | `base`, `safety`, `perception_rgbd` | Production drivers and battery-to-inhibit propagation under test |
| `sensor_tests_pi` | `perception_thermal`, `audio` | Production device nodes under test |
| `tests` | `sim`, `safety`, `mission`, `cognition`, `operator`, `navigation`, `reporting` | Mocked-stack integration tests |

An edge between two packages of the same host (for example a route library that `mission` might
import from `navigation`) does not change any closure. The resulting closures are those of
Table 30-1: Jetson operational 11, Pi operational 6, Jetson commissioning 12, Pi commissioning 7,
development 19, and an integration-test closure of 12 for CI. They are design values, to be confirmed
by the closure tool once the packages exist; a closure is not qualification (EBR-F09).

### 10.4 Excluded components

These exist in the repository and have no place in a V2 operational profile [EXC]. Their removal is
an implementation activity for the backlog (§35); nothing is removed now.

| Component | Evidence | Reason |
|---|---|---|
| `speaker_node`, `Speak` action, `speak_server` | `billiebot_audio/launch/audio.launch.py` L18–32; `billiebot_mission/speak_server.py` | No speaker or amplifier (HF-16) |
| `dispense_treat_server`, `DispenseTreat` action | `mission.launch.py`; stub that always aborts | No dispenser; intervention excluded |
| `approach_dog_server`, `ApproachDog` action | `approach_dog_server.py` L85–124 | Pursuit excluded; geometry deficient (§22.2) |
| `retreat_server`, `Retreat` action | `retreat_server.py` L20, L64 | Bypasses navigation and authority; automatic reversing excluded |
| `noir_cam_node`, its configuration and launch | `10_noir.launch.py`; `perception.yaml` L26–32 | Hardware excluded (HF-17) |
| Behaviour-tree library and `billiebot_main.xml` | `billiebot_mission/src/`, `behavior_trees/` | Never executed; content excluded (TS-02) |
| `GetDogState`, `SetMode`, `EStop` services; `BatteryStatus` message | `billiebot_interfaces` | Replaced by V2 contracts (§11.6) |

### 10.5 Deployment impact

| Aspect | Impact |
|---|---|
| Closures | Jetson operational 11 of 19 packages; Pi operational 6 of 19; Jetson commissioning 12; Pi commissioning 7 (existing: Pi 9 of 11). Recomputed in Revision 1 (§10.3). The calculation is not a qualification (EBR-F09) |
| Protected files | Three Tier 2 protected launch files live in packages that are split: `billiebot_bringup/launch/pi.launch.py`, `billiebot_bringup/launch/14_full_bringup.launch.py`, `billiebot_perception/launch/perception.launch.py`. Under `ebr-strict` they stay byte-identical. Under the owner's hybrid governance decision (OQ-05, §3.4) the split prefers new launch files in the new bring-up packages, with the protected files left in place as historical holders until a controlled process retires or supersedes them; changing a protected file itself requires explicit authorization under the CAD protection policy |
| Protected configuration | `base_driver.yaml` and `nav2_params.yaml` (Tier 2) carry values that V2 changes (rate parameter, battery keys, velocity limits, velocity topics). The same governance dependency applies; alternatively new overlay files leave them untouched (§26.4) |
| Build | `billiebot_mission` becomes pure Python (the C++ library and the BehaviorTree.CPP dependency go), which also removes the build fragility recorded in issue #55 |
| Tests | Packages that have no tests today (`billiebot_base`, `billiebot_cognition`, `billiebot_mission`) gain offline tests of their library modules (§31) |

### 10.6 Terms

| Term | Meaning here | Example |
|---|---|---|
| Module | A Python file or class with no ROS dependency | `diff_drive`, `battery_policy`, `episode_aggregator` |
| Library | A set of modules installed by a package and importable by others | Sensor Nano protocol parser |
| Node | A ROS entity with interfaces | `battery_monitor` |
| Process | An operating-system process; one or more nodes | `nav2_container` |
| Package | A build and deployment unit | `billiebot_safety` |
| Device | A computing or embedded device | Jetson, Pi, Motor Nano, Sensor Nano |

---

## 11. ROS runtime architecture

### 11.1 Runtime graph

**Figure SW-08 — Runtime nodes and principal interfaces (AS DESIGNED).** Interface numbers refer
to §11.4. The motion and authorization part is shown in detail in Figure SW-27. Requirements:
V2-IF-001, V2-SAF-017.

```mermaid
flowchart LR
  subgraph PIH["Pi"]
    TH["thermal_camera"]
    AC["acoustic_monitor"]
    ES["event_store"]
    FP["record_forwarder"]
  end
  subgraph JEH["Jetson"]
    OD["oakd_detector"]
    DS["dog_state_estimator"]
    KO["dog_keepout_source"]
    MM2["mission_manager"]
    NV["Nav2 chain"]
    AR["motion_arbiter"]
    SS["safety_supervisor"]
    MD["motor_nano_driver"]
    SD["sensor_nano_driver"]
    BM["battery_monitor"]
    EK["EKF"]
    AM["AMCL or SLAM"]
    RL["rplidar_node"]
    GW2["operator_gateway"]
    FJ["record_forwarder"]
  end
  OD -->|"31 detections"| DS
  TH -->|"32 thermal candidates"| DS
  AC -->|"33, 34 acoustic"| DS
  DS -->|"35 dog state"| MM2
  DS -->|"35"| SS
  DS -->|"35"| KO
  KO -->|"29 keep-out"| NV
  MM2 -->|"27 goals"| NV
  NV -->|"01 cmd_nav"| AR
  GW2 -->|"02 cmd_manual"| AR
  SS -->|"04 lease"| AR
  SS -->|"04 lease"| MD
  AR -->|"03 authorized"| MD
  MD -->|"06 odom"| EK
  MD -->|"05 base status"| SS
  SD -->|"11 battery raw"| BM
  SD -->|"13 imu, conditional"| EK
  BM -->|"16 power status"| SS
  RL -->|"10 scan"| AM
  RL -->|"10 scan"| NV
  EK -->|"08 filtered odometry, tf"| NV
  AM -->|"tf map to odom"| NV
  GW2 -->|"21 heartbeat, 18 to 20 services"| SS
  GW2 -->|"37 mission action"| MM2
  MM2 -->|"20 request motion"| SS
  DS -->|"36 events"| FJ
  MM2 -->|"records"| FJ
  FJ -->|"39 ingest"| ES
  AC -->|"records"| FP
  FP -->|"39 ingest"| ES
```

### 11.2 Node inventory

| Node | Package | Host | Rate | Purpose | Section |
|---|---|---|---|---|---|
| motor_nano_driver | base | Jetson | 30 Hz [PRV] | Serial owner; conversion; odometry; local enforcement | §13 |
| sensor_nano_driver | base | Jetson | Event-driven (record arrival) | Serial owner; parsing; validity | §14 |
| battery_monitor | safety | Jetson | 5 Hz | Conversion; validity; power policy | §15 |
| motion_arbiter | safety | Jetson | 20–30 Hz | Source selection; envelope clamp | §23 |
| safety_supervisor | safety | Jetson | 10 Hz | Lease; fault latch; readiness; system mode | §23 |
| robot_state_publisher, ekf_filter_node | description, navigation | Jetson | 30 Hz | Frames; `odom → base_link` | §16 |
| rplidar_node | (external) | Jetson | ≈ 5–10 Hz [UNV] | `/scan` | §17 |
| Nav2 chain, AMCL / SLAM Toolbox | navigation | Jetson | 20 Hz control | Planning, control, localization | §17 |
| oakd_detector | perception_rgbd | Jetson | 5 Hz [HIS] | Dog detections with depth validity | §18 |
| dog_state_estimator | cognition | Jetson | 5 Hz | Authoritative dog state | §21 |
| dog_keepout_source | navigation | Jetson | 2 Hz | Keep-out points for costmaps | §17.6 |
| mission_manager | mission | Jetson | 10 Hz | Mission state machine | §22 |
| operator_gateway | operator | Jetson | — | Console server; session; heartbeat | §25 |
| thermal_camera | perception_thermal | Pi | 4 Hz [HIS] | Thermal candidates | §19 |
| acoustic_monitor | audio | Pi | 2 windows/s | Episodes; loud noise | §20 |
| event_store | reporting | Pi | — | Single writer | §24 |
| record_forwarder, host_monitor | common | Both | 1 Hz | Record delivery; host status; identity | §24, §29 |

### 11.3 QoS profiles

| Profile | Reliability | History | Durability | Used for |
|---|---|---|---|---|
| Q-CMD | Reliable | Keep last 1 | Volatile | Commands and leases on one host. Deadline set to twice the nominal period so that a missed deadline is observable |
| Q-SENSOR | Best effort | Keep last 5 | Volatile | `/scan`, IMU |
| Q-STATE | Reliable | Keep last 10 | Volatile | State streams, detections, candidates |
| Q-LATCHED | Reliable | Keep last 1 | Transient local | Status, readiness, runtime identity, map |
| Q-EVENT | Reliable | Keep last 100 | Volatile | Event topics; durable delivery uses the record service, not topic history |

Cross-host topics use reliable delivery with bounded history, so that a Wi-Fi outage delays or
drops data visibly (age, deadline) instead of blocking publishers. All values are [PRO]; the
freshness limits in §11.4 are [PRV].

### 11.4 Interface register (target)

The register is in two tables with the same identifiers: definition, then behaviour. Message
definitions are sketched in Appendix A. `S` in the host column means same host (Jetson) for
producer and consumers; `X` means the interface crosses hosts.

**Table 11-1 — Interface definition.**

| ID | Name | Kind and type | Semantics | Producer → consumers | Host | Units; frame | Time stamp |
|---|---|---|---|---|---|---|---|
| IF-ROS-01 | `/motion/cmd_nav` | Topic, `geometry_msgs/Twist` | Body velocity requested by navigation, after smoothing and the lidar stop layer. Internal stages: `/nav/cmd_vel_raw` (controller, behaviours) → velocity smoother → `/nav/cmd_vel_smoothed` → collision monitor | Collision monitor → motion_arbiter | S | m/s, rad/s; `base_link` | None in the message (Nav2 in Humble publishes unstamped `Twist`); the arbiter stamps on receipt |
| IF-ROS-02 | `/motion/cmd_manual` | Topic, `geometry_msgs/TwistStamped` | Body velocity requested by the operator | operator_gateway → motion_arbiter | S | as above | Gateway receipt time of the operator input |
| IF-ROS-03 | `/motion/cmd_authorized` | Topic, `MotionCommand` | The only command the driver executes: velocity, source, lease sequence, envelope | motion_arbiter → motor_nano_driver | S | as above | Arbiter output time; carries the input's age |
| IF-ROS-04 | `/safety/motion_authorization` | Topic, `MotionAuthorization` | Time-limited lease: sequence, selected source, validity duration, envelope limits, session and mission identifiers | safety_supervisor → motion_arbiter, motor_nano_driver; read by mission_manager, operator_gateway | S | s; m/s; rad/s | Issue time; enforcement uses the receiver's monotonic receipt time |
| IF-ROS-05 | `/base/status` | Topic, `BaseStatus` | Driver state; commanded and measured wheel speeds; tracking error; acknowledgement and communication counters; flags (§13.9) | motor_nano_driver → safety_supervisor, operator_gateway, record_forwarder | S | m/s; counts | Encoder sample time |
| IF-ROS-06 | `/odom` | Topic, `nav_msgs/Odometry` | Wheel odometry with covariance | motor_nano_driver → EKF | S | m, rad, m/s, rad/s; `odom` → `base_link` | Encoder sample time |
| IF-ROS-07 | `/joint_states` | Topic, `sensor_msgs/JointState` | Wheel joint angles and rates | motor_nano_driver → robot_state_publisher | S | rad, rad/s | Encoder sample time |
| IF-ROS-08 | `/odometry/filtered` | Topic, `nav_msgs/Odometry` | Fused odometry | EKF → Nav2, dog_state_estimator, mission_manager, safety_supervisor | S | as IF-ROS-06 | Filter state time |
| IF-ROS-09 | `/tf`, `/tf_static` | Topic, `tf2_msgs/TFMessage` | Frame tree; one publisher per transform (§16.6) | AMCL or SLAM Toolbox; EKF; robot_state_publisher → all | S (X for visualization) | m, rad | Transform validity time |
| IF-ROS-10 | `/scan` | Topic, `sensor_msgs/LaserScan` | Planar scan 0.252 m above the floor | rplidar_node → AMCL/SLAM, costmaps, collision monitor, safety_supervisor (freshness) | S | m, rad; `laser_frame` | Driver scan time |
| IF-ROS-11 | `/sensor_nano/battery_raw` | Topic, `BatteryRaw` | Mean ADC count of a `B` record, device sequence and device time, stamp source | sensor_nano_driver → battery_monitor | S | counts | Estimated measurement time (§14.5) |
| IF-ROS-12 | `/sensor_nano/status` | Topic, `SensorNanoStatus` | Link state, role verification, per-type rates and ages, CRC/format/sequence counters, last `S` record content, reset count | sensor_nano_driver → safety_supervisor, operator_gateway | S | — | Publication time |
| IF-ROS-13 | `/imu/data` | Topic, `sensor_msgs/Imu` | Orientation, angular rate, acceleration with covariance and calibration status. Not fused until VO-25 is accepted | sensor_nano_driver → EKF (conditional) | S | rad/s, m/s²; `imu_link` | Estimated measurement time |
| IF-ROS-14 | `/imu/mag`, `/barometer/pressure`, `/barometer/temperature` | Topics, standard sensor types | Diagnostic only; no V2 consumer [DEF] | sensor_nano_driver → — | S | T, Pa, °C | as above |
| IF-ROS-15 | `/battery_state` | Topic, `sensor_msgs/BatteryState` | Pack voltage only. `cell_voltage` empty; current, charge, capacity, percentage NaN; `present` false unless valid | battery_monitor → operator_gateway, visualization | S | V | Measurement time |
| IF-ROS-16 | `/power/status` | Topic, `PowerStatus` | Validity state, calibration flag, policy state, filtered voltage, uncertainty, age, reasons | battery_monitor → safety_supervisor, mission_manager, operator_gateway, record_forwarder | S | V, s | Measurement time |
| IF-ROS-17 | `/safety/status` | Topic, `SafetyStatus` | System mode; latched faults with codes and times; per-condition authorization inputs; the six motion-status distinctions | safety_supervisor → all | S (X to Pi for records) | — | Evaluation time |
| IF-ROS-18 | `/safety/stop` | Service, `RequestStop` | Request a software stop with a reason; always accepted | Any node → safety_supervisor | S | — | — |
| IF-ROS-19 | `/safety/clear_fault` | Service, `ClearFault` | Clear named latches; refused if a cause persists or the session is invalid | operator_gateway → safety_supervisor | S | — | — |
| IF-ROS-20 | `/safety/request_motion`, `/safety/release_motion` | Services, `RequestMotion`, `ReleaseMotion` | Ask for, or give up, authorization for a source (navigation with a mission identifier; manual with a session identifier) | mission_manager, operator_gateway → safety_supervisor | S | — | — |
| IF-ROS-21 | `/operator/heartbeat` | Topic, `OperatorHeartbeat` | Session identifier, heartbeat sequence, measured workstation round-trip time. Shows workstation connectivity only, not attention | operator_gateway → safety_supervisor | S | s | Gateway receipt time of the workstation heartbeat |
| IF-ROS-22 | `/operator/open_session`, `/operator/close_session` | Services | Explicit start and end of supervision | operator_gateway → safety_supervisor | S | — | — |
| IF-ROS-23 | `/system/node_status` | Topic, `NodeStatus` | State (`STARTING`, `READY`, `DEGRADED`, `FAULT`, `UNAVAILABLE`), reasons, configuration identity, data source (`PHYSICAL`, `SIMULATED`, `MOCK`, `REPLAY`) | Every operational node → safety_supervisor, host_monitor | S and X | — | Publication time |
| IF-ROS-24 | `/diagnostics` | Topic, `diagnostic_msgs/DiagnosticArray` | Detailed diagnostics for engineering | Any → visualization | S and X | — | — |
| IF-ROS-25 | `/system/readiness` | Topic, `Readiness` | Readiness per capability (motion, navigation, RGB-D, thermal, acoustic, persistence, reporting) with blocking reasons | safety_supervisor → operator_gateway, mission_manager | S | — | Evaluation time |
| IF-ROS-26 | `/system/runtime_identity` | Topic, `RuntimeIdentity` | Identity record of §30.5 | host_monitor (one per host) → operator_gateway, record_forwarder | S and X | — | Start-up time |
| IF-ROS-27 | `navigate_to_pose`; `compute_path_to_pose` | Actions, `nav2_msgs` | Navigation to a pose; path feasibility query | mission_manager (only client) → bt_navigator; planner server | S | m, rad; `map` | Goal stamp = request time |
| IF-ROS-28 | `/map`, `/amcl_pose`, `/initialpose` | Topics, standard types | Map with identity; localization pose with covariance; operator-confirmed initial pose | map_server or SLAM Toolbox; AMCL; operator_gateway | S | m, rad; `map` | Standard |
| IF-ROS-29 | `/dog/keepout` | Topic; type fixed by the selected costmap mechanism (§17.6) | The keep-out disc around the valid, fresh dog map position, **including an explicit empty update** when the position becomes invalid or stale, so that the costmap content has a defined lifecycle | dog_keepout_source → costmaps | S | m; `map` | Dog position acquisition time |
| IF-ROS-30 | `/perception/depth/low_obstacles` | Topic, `sensor_msgs/PointCloud2` | Conditional (TS-10 c): depth-derived points below the lidar plane | oakd_detector → costmaps | S | m; camera frame | Depth frame acquisition time |
| IF-ROS-31 | `/perception/rgbd/detections` | Topic, `DogDetectionArray` | All dog detections of one frame: box, score, position with validity and uncertainty, truncation flags, frame sequence | oakd_detector → dog_state_estimator | S | px; m; colour optical frame | Image acquisition time |
| IF-ROS-32 | `/perception/thermal/candidates` | Topic, `ThermalCandidateArray` | All warm candidates of one frame: centroid, bearing, area, contrast, apparent temperatures; frame validity | thermal_camera → dog_state_estimator | X | px; rad; °C; `thermal_link` optical frame | Frame acquisition time |
| IF-ROS-33 | `/perception/audio/events` | Topic, `AcousticEvent` | Barking-episode open, update and close; loud-noise events; each with time bounds, scores, level, flags | acoustic_monitor → dog_state_estimator, record_forwarder (Pi) | X | s; dBFS (relative) | Audio acquisition bounds |
| IF-ROS-34 | `/perception/audio/activity` | Topic, `AcousticActivity` | One summary per analysis window: level, class-set score, validity flags | acoustic_monitor → dog_state_estimator | X | dBFS (relative) | Window bounds |
| IF-ROS-35 | `/dog/state` | Topic, `DogState` (V2) | The independent state dimensions of §21.4 with ages, validity and flags | dog_state_estimator → mission_manager, safety_supervisor, dog_keepout_source, operator_gateway | S | m; `map` and camera frames | Time of the newest evidence used; each dimension carries its own evidence time |
| IF-ROS-36 | `/dog/events` | Topic, `DogEvent` | Discrete state-change events | dog_state_estimator → record_forwarder, operator_gateway | S | — | Evidence time |
| IF-ROS-37 | `/mission/execute` | Action, `ExecuteMission` | Request, feedback and outcome of one mission | operator_gateway (only client) → mission_manager | S | — | — |
| IF-ROS-38 | `/mission/status` | Topic, `MissionStatus` (V2) | Mission identifier, type, route, state path, active waypoint, budgets used, last outcome | mission_manager → operator_gateway, safety_supervisor, record_forwarder | S | — | State time |
| IF-ROS-39 | `/records/ingest` | Service, `IngestRecords` | Batch of typed records; response lists accepted and duplicate identifiers | record_forwarder (both hosts) → event_store | X and Pi-local | — | Record times inside the records |
| IF-ROS-40 | `/records/store_status` | Topic, `StoreStatus` | Store state, schema version, size, last write, integrity result | event_store → safety_supervisor (readiness), operator_gateway | X | bytes | Publication time |
| IF-ROS-41 | `/system/host_status` | Topic, `HostStatus` | CPU, memory, storage, temperature, clock offset to the reference host, link round-trip time | host_monitor (one per host) → safety_supervisor, operator_gateway | S and X | %, bytes, °C, s | Sample time |

**Table 11-2 — Interface behaviour.** "Max age" is the freshness limit enforced by consumers
(V2-IF-009); all numeric values are [PRV]. "Restart" is what a consumer sees when the producer
restarts.

| ID | Rate | QoS | Valid when | Max age → timeout behaviour | Producer restart | Failure handling | Configuration authority | Requirements | Disposition | Verification |
|---|---|---|---|---|---|---|---|---|---|---|
| IF-ROS-01 | 20 Hz while navigating | Q-CMD | Finite values | 0.25 s → arbiter outputs zero | Zero until fresh | Non-finite → discard, count | Nav2 configuration; P-MOB envelope | V2-NAV-005; V2-SAF-003 | Replaces `/cmd_vel` | SVO-NAV-005 |
| IF-ROS-02 | 10 Hz while the operator holds a control | Q-CMD | Session valid; finite | 0.25 s → zero | Zero | as above | P-MOB manual envelope | V2-SAF-003 | New | SVO-SAF-003 |
| IF-ROS-03 | Driver rate | Q-CMD | Lease sequence matches a valid lease | 0.25 s → driver commands zero | Zero; publisher count checked | Second publisher → latched fault | — | V2-MOB-001, -010; V2-SAF-002 | New | SVO-MOB-001, -010 |
| IF-ROS-04 | 10 Hz | Q-CMD | Sequence increasing; validity > 0 | Validity 0.30 s from receipt → no motion | No lease → no motion; new sequence epoch requires operator re-authorization | Malformed → treated as absent | P-SAF timing (engineering-authorized) | V2-SAF-004, -005 | New | SVO-SAF-004, -005 |
| IF-ROS-05 | Driver rate | Q-STATE | — | 0.5 s → supervisor treats base as failed | Supervisor latches `FLT-BASE-RESTART` | — | — | V2-MOB-014; V2-SAF-011 | New | SVO-MOB-014 |
| IF-ROS-06 | Driver rate | Q-STATE | Sample accepted (no reset, no impossible delta) | EKF sensor timeout | Odometry discontinuity flagged in IF-ROS-05 | Rejected samples are not published | P-MOB covariance | V2-MOB-012, -013 | Retained name and type; semantics tightened | SVO-MOB-013 |
| IF-ROS-07 | Driver rate | Q-STATE | — | — | — | — | — | — | Retained | — |
| IF-ROS-08 | 30 Hz | Q-STATE | Filter converged | 0.2 s → navigation source not authorizable | — | — | `ekf.yaml` | V2-NAV-007 | Retained; EKF inputs changed | SVO-NAV-007 |
| IF-ROS-09 | As published | Standard TF | One publisher per transform | Per lookup (§16.7) | — | Lookup failure → dependent output invalid, counted | Description; EKF; AMCL | V2-NAV-006 | Retained | SVO-NAV-006 |
| IF-ROS-10 | Device rate [UNV] | Q-SENSOR | Driver healthy | 0.5 s → navigation source inhibited | — | — | `lidar.yaml` | V2-NAV-012 | Retained | SVO-NAV-012 |
| IF-ROS-11 | 5 Hz (device) | Q-STATE | CRC-valid `B` record after settle time | 1.0 s → battery `STALE` | Battery `UNKNOWN` until settle time elapses | CRC or format error → dropped, counted | — | V2-PWR-001, -006, -010 | New | SVO-PWR-001 |
| IF-ROS-12 | 1 Hz and on change | Q-LATCHED | — | 3 s → Sensor Nano treated as unavailable | — | — | — | V2-PWR-006 | New (replaces a bench diagnostics topic) | SVO-PWR-006 |
| IF-ROS-13 | 50 Hz (device) | Q-SENSOR | `bno_ok`; calibration status adequate; orientation accepted (VO-25) | EKF sensor timeout | — | Read failures drop records at the device | P-IMU covariances; `frames.imu_link.rpy` | V2-NAV-007 | Retained name; production producer new | SVO-NAV-007 |
| IF-ROS-14 | 10, 2 Hz | Q-SENSOR | — | — | — | — | — | V2-SYS-015 | Retained, diagnostic only | — |
| IF-ROS-15 | 5 Hz | Q-STATE | See IF-ROS-16 | as IF-ROS-16 | Voltage NaN, `present` false | — | Calibration via Option C+ | V2-PWR-002, -004, -005 | Retained name and type; **single publisher**; semantics changed | SVO-PWR-002, -005 |
| IF-ROS-16 | 5 Hz | Q-LATCHED | Validity field | 2.0 s → supervisor treats battery as invalid | State `UNKNOWN`; policy latches are restored from the supervisor's latch, not reset | — | P-PWR thresholds | V2-PWR-004, -007…009 | New | SVO-PWR-004, -007 |
| IF-ROS-17 | 10 Hz and on change | Q-LATCHED | — | 0.5 s → consumers treat motion as not authorized | Mode `FAULT_LATCHED` | — | — | V2-SAF-011 | New (replaces the `estopped` field and `SAFE` mode) | SVO-SAF-011 |
| IF-ROS-18 | On demand | Service | — | Client timeout 1 s; caller also stops its own activity | — | Unavailable service does not prevent the caller's own stop | — | V2-SAF-008 | Replaces `/e_stop` (engage) | SVO-SAF-008 |
| IF-ROS-19 | On demand | Service | Session valid; causes gone | — | — | Refusal with reasons | — | V2-SAF-007 | Replaces `/e_stop` (release) and `/set_mode` (leave `SAFE`) | SVO-SAF-007 |
| IF-ROS-20 | On demand | Service | Conditions of V2-SAF-006 | — | Authorization is not carried over a supervisor restart | Refusal with reasons | — | V2-SAF-006; V2-MSN-017 | New | SVO-SAF-006 |
| IF-ROS-21 | 2 Hz | Q-CMD | Session open | 2.0 s → supervision lost; latched if a lease is active | Session lost → latched if a lease is active | — | P-HMI-01 | V2-SAF-009; V2-HMI-002 | New | SVO-SAF-009 |
| IF-ROS-22 | On demand | Service | — | — | — | — | — | V2-HMI-002 | New | SVO-HMI-002 |
| IF-ROS-23 | 1 Hz and on change | Q-LATCHED | — | 3 s → node treated as unavailable | `STARTING` | — | — | V2-OPS-002 | New | SVO-OPS-002 |
| IF-ROS-24 | As published | Standard | — | — | — | — | — | — | Retained | — |
| IF-ROS-25 | 1 Hz and on change | Q-LATCHED | — | 3 s | — | — | — | V2-OPS-002 | New | SVO-OPS-002 |
| IF-ROS-26 | Once, latched | Q-LATCHED (publisher). *Revision 2.2:* subscribers use reliable, transient local, keep last 10, so that the latched identity of every host is kept (several hosts publish on this topic); a consumer keeps each host's identity separately (OD-INC2-01) | — | — | Republished | — | — | V2-DEP-004 | New | SVO-DEP-004 |
| IF-ROS-27 | On demand | Action | Goal accepted; identifiers matched | Per-leg budget → cancel | Server restart → goal lost → leg failed | Abort, cancel and timeout are distinct (V2-NAV-011) | Nav2 configuration | V2-NAV-010, -011; V2-MSN-013 | Retained; sole client changes | SVO-NAV-011 |
| IF-ROS-28 | Standard | Q-LATCHED for the map | Map identity matches the route | Pose age 2.0 s → localization invalid | — | — | Site configuration | V2-NAV-002…004 | Retained | SVO-NAV-003, -004 |
| IF-ROS-29 | 2 Hz | Q-STATE | Dog map position valid and fresh | Keep-out removed by the explicit empty update at expiry (P-NAV-05 persistence); expiry of a message alone is not assumed to remove retained costmap cells (§17.6) | Empty keep-out published on start | Empty when invalid | P-NAV keep-out | V2-NAV-013 | New | SVO-NAV-013 |
| IF-ROS-30 | 5 Hz | Q-SENSOR | Depth frame valid | Costmap persistence | — | — | P-NAV | V2-SYS-015 | Conditional | — |
| IF-ROS-31 | 5 Hz [HIS], every frame including empty frames | Q-STATE | Device healthy | 0.6 s → RGB-D not valid for presence | Estimator marks the visual dimension unknown | Device loss → node `UNAVAILABLE`, no messages | P-PER detector | V2-PER-001…009 | Replaces `/dog/detections_3d`, `/dog/found`, `/dog/pose_map` | SVO-PER-002, -003 |
| IF-ROS-32 | 4 Hz [HIS], every frame | Q-STATE | Frame valid | 1.0 s; clock offset bound → not evaluable | Thermal dimension unavailable | — | P-THM | V2-PER-010…013 | Replaces `/thermal/blob` | SVO-PER-011 |
| IF-ROS-33 | On event | Q-EVENT | Window flags | Episode still open after link loss is closed by the estimator as `UNKNOWN_END` | — | — | P-AUD | V2-PER-017…020 | Replaces `/audio/events` | SVO-PER-018 |
| IF-ROS-34 | 2 Hz | Q-STATE | Capture healthy | 2.0 s → acoustic dimension unavailable | — | — | P-AUD | V2-PER-023 | New | SVO-PER-023 |
| IF-ROS-35 | 5 Hz, at least 1 Hz | Q-STATE | Per-dimension validity | 1.0 s → consumers treat dog awareness as lost | All dimensions unknown | — | P-COG | V2-COG-001…016 | Replaces `/billie/state`, `/get_dog_state` | SVO-COG-002 |
| IF-ROS-36 | On event | Q-EVENT | — | — | — | — | — | V2-COG-013 | New | SVO-COG-013 |
| IF-ROS-37 | On demand | Action | Validation of V2-MSN-002 | — | Client loss does not cancel; supervision loss does | Rejection with reason | Site mission configuration | V2-MSN-001, -002, -012, -014 | Replaces `/set_mode` | SVO-MSN-002, -012 |
| IF-ROS-38 | 2 Hz and on change | Q-LATCHED | — | 3 s | State `IDLE`; interrupted mission recorded aborted | — | — | V2-MSN-020, -021 | Replaces `/billiebot/mission_status` | SVO-MSN-020 |
| IF-ROS-39 | Batches, ≤ 1 per second | Service | Schema-valid records | Client timeout 5 s → keep in spool, retry with back-off | Spool retained | Invalid record rejected individually and counted | Schema version | V2-DAT-003…007 | New | SVO-DAT-004, -007 |
| IF-ROS-40 | 1 Hz and on change | Q-LATCHED | — | 5 s → persistence not ready | — | — | — | V2-DAT-006 | New | SVO-DAT-006 |
| IF-ROS-41 | 1 Hz | Q-STATE | — | 5 s | — | — | P-TIM | V2-OPS-006, -011 | New | SVO-OPS-006 |

**Non-ROS interfaces.**

| ID | Interface | Producer → consumer | Contract |
|---|---|---|---|
| IF-SER-MN | Motor Nano serial | Jetson ↔ Motor Nano | §12.3 |
| IF-SER-SN | Sensor Nano serial | Sensor Nano → Jetson | §12.4 |
| IF-HTTP-01 | Operator console | Browser ↔ operator_gateway | Single page; WebSocket for status and heartbeat; requests carry the session identifier; local interface only (§25.3) |
| IF-HTTP-02 | Report access | Browser → report_access | Read-only static files (V2-DAT-017) |
| IF-FILE-01 | Effective configuration | config resolver → nodes | Generated parameter overrides and an identity file (§26.4) |
| IF-FILE-02 | Site configuration | Operator → resolver, mission_manager | Network peers, map, routes, zones (§26.6). May be tracked (owner decision OQ-04); secrets such as the console passphrase are kept in an untracked local file and never committed |
| IF-FILE-03 | Event database | event_store → daily_report | SQLite file; single writer; readers open read-only (§24.5) |
| IF-FILE-04 | Physical qualification record (PQR) | Owner (accepted record) → config resolver → safety_supervisor, motor_nano_driver | Versioned, owner-accepted record of physical qualification and of the authorized operating modes and commissioning activities, bound to firmware and configuration identity (§23.9) |

### 11.5 Existing interfaces (AS IMPLEMENTED) and their disposition

Names, types, producers and consumers below were verified in source at the inspection commit; the
illustrative names in the assignment were not assumed.

| Existing interface | Type | Producers (source) | Consumers (source) | Finding | Disposition |
|---|---|---|---|---|---|
| `/cmd_vel` | `geometry_msgs/Twist` | Nav2 controller and behaviour servers; `retreat_server.py` L20, L64 | `base_bridge.py` L154 | Several producers, no arbitration, no authority; consumed directly by the serial owner | **Retired** as a base input → IF-ROS-01, -02, -03 |
| `/odom` | `nav_msgs/Odometry` | `base_bridge.py` | EKF (`ekf.yaml`) | Covariance never set (all zeros); no reset handling | **Retained**, semantics tightened (IF-ROS-06) |
| `/joint_states` | `sensor_msgs/JointState` | `base_bridge.py` | robot_state_publisher | — | **Retained** |
| `/tf`, `/tf_static` | TF | EKF (`odom → base_link`), AMCL (`map → odom`), robot_state_publisher; `base_bridge` only if `publish_tf` (false) | All | Single ownership is achieved by configuration (issues #4 to #6 closed) | **Retained**; ownership made a requirement (V2-NAV-006) |
| `/scan` | `sensor_msgs/LaserScan` | rplidar_node, or `mock_scan` when `mock:=true` | AMCL, SLAM Toolbox, costmaps | Mock substitution inside the operational launch | **Retained**; mock moves to the simulation package |
| `/battery_state` | `sensor_msgs/BatteryState` | `base_bridge.py` L313–342 (Motor Nano A0, floating input, fabricated cell voltages); `sensor_nano_bridge.py` L342–375 (bench) | `mission_controller.py` | Two publishers with incompatible meaning (issue #44); the operational one measures nothing (HF-08) | **Retained name**, single new producer (IF-ROS-15); policy data in IF-ROS-16 |
| `/dog/found` | `std_msgs/Bool` | `oakd_dog_detector.py` L258–260 (true/false every cycle); `dog_locator.py` L61–63 (true only) | `mission_controller.py` L162–170 | Two publishers (issue #14); raw per-frame value drives mission mode; no expiry | **Retired** → presence in IF-ROS-35 |
| `/dog/detections_3d` | `DogDetection3D` | `oakd_dog_detector.py` | `dog_locator.py`, `state_fusion.py` | One message per detection; host time stamp; no depth validity | **Replaced** by IF-ROS-31 |
| `/dog/pose_map` | `geometry_msgs/PoseStamped` | `dog_locator.py` L55 (stamp replaced by current time) | `state_fusion.py`, `approach_dog_server.py` | Measurement age refreshed by republication; no validity | **Retired**; map position is a validity-qualified field of IF-ROS-35 |
| `/billie/state` | `DogState` | `state_fusion.py` (on the Pi) | `dog_logger.py`, `mission_controller.py` | Mutually exclusive enumeration with excluded states; stress proxy; unexpired position | **Replaced** by IF-ROS-35 (`/dog/state`, on the Jetson) |
| `/get_dog_state` | `GetDogState` | `state_fusion.py` L92–93 | None found | Unused | **Retired** |
| `/audio/events` | `AudioEvent` | `audio_classifier.py` | `state_fusion.py`, `mission_controller.py` L115–121 | One event per positive window; publication-time stamp; "dB" label | **Replaced** by IF-ROS-33, -34 |
| `/thermal/blob` | `ThermalBlob` | `thermal_node.py` | `state_fusion.py` | One global centroid; `is_dog_candidate` always true | **Replaced** by IF-ROS-32 |
| `/thermal/image` | `sensor_msgs/Image` (32FC1) | `thermal_node.py` | None operational | Raw frames across Wi-Fi in the operational launch | **Commissioning profile only** |
| `/e_stop` | `EStop` service | `base_bridge.py` L164, L295–309 | No client in operational code | Releasable by any caller; not latched; named as an emergency stop | **Retired** → IF-ROS-18, -19 |
| `/set_mode` | `SetMode` service | `mission_controller.py` L90–91, L123–139 | None in operational code | Any client can set any mode, including leaving `SAFE` | **Retired** → IF-ROS-37 |
| `/billiebot/mission_status` | `MissionStatus` | `mission_controller.py` | None operational | Modes do not correspond to behaviour; `estopped` never updated (issue #7) | **Replaced** by IF-ROS-38 |
| `navigate_to_pose` | `nav2_msgs/NavigateToPose` | bt_navigator (server) | `mission_controller.py` L95–97 (client created, **never used**); `approach_dog_server.py` L36 | No mission ever sends a goal (issues #8, #9) | **Retained**; mission_manager becomes the only client |
| `/approach_dog`, `/retreat`, `/speak`, `/mission/speak`, `/dispense_treat` | Actions | Servers started by `mission.launch.py` and `audio.launch.py` | None (the behaviour tree is not executed) | Excluded functions running in operational launches | **Excluded** |
| `/noir/image`, `/bench/noir/diagnostics` | Image; diagnostics | `noir_cam_node.py` | None (issues #48, #49) | Excluded hardware | **Excluded** |
| `/bench/audio_classifier/status`, `/bench/sensor_nano/diagnostics`, `/bench/battery/adc` | Diagnostics | Operational or bench nodes | Bench tools | Bench topics from production nodes | **Commissioning profile only** (V2-IF-006) |
| `/imu/data`, `/imu/mag`, `/barometer/*` | Standard | `sensor_nano_bridge.py` (bench only) | None operational (EKF block commented out) | Not produced in any operational launch (issue #43) | **Retained names**; production producer new |

### 11.6 Migration of incompatible interface changes

Each row is one coordinated change (V2-IF-007): producers, consumers, launch files, tests and
deployment move together. No sequence is implied, and nothing here is implemented.

| Change | Producers affected | Consumers affected | Launch and configuration affected | Tests affected | Deployment implication |
|---|---|---|---|---|---|
| `/cmd_vel` → IF-ROS-01/02/03 | Nav2 servers (remap); `retreat_server` (removed) | `base_bridge` → `motor_nano_driver` | `navigation.launch.py`; `nav2_params.yaml` (**Tier 2 protected**); new velocity smoother and collision monitor configuration | Mock-stack script topic checks; simulation smoke tests that drive `/cmd_vel` | Jetson only. Needs the CAD-policy governance action or an overlay (§26.4) |
| `/battery_state` single producer; IF-ROS-11, -16 | `base_bridge` battery path removed; bench bridge replaced by `sensor_nano_driver` + `battery_monitor` | `mission_controller` → supervisor and mission_manager | `jetson.launch.py`; `base_driver.yaml` battery keys (**Tier 2 protected**); calibration registry nominal owners (`tools/calibration/parameter_registry.yaml` points at the Motor Nano path) | Bench battery tests (`UT-BAT-02`, `-02B`) that drive the old mission controller | Jetson; Sensor Nano device rule |
| `/dog/found`, `/dog/detections_3d`, `/dog/pose_map` → IF-ROS-31, -35 | `oakd_dog_detector`; `dog_locator` (removed; its transformation moves into the estimator) | `state_fusion`, `mission_controller`, `approach_dog_server` | `07_oakd`, `08_dog_locator` launch files; `perception.yaml` | Detector tests; topic-contract tests in the bench suite | Jetson |
| `/billie/state` → `/dog/state` on the Jetson | `state_fusion` (removed) | `dog_logger`, `mission_controller` | `12_cognition`; `pi.launch.py` (**Tier 2 protected**); `cognition.yaml` | Interface tests for `DogState` | Estimator moves from the Pi profile to the Jetson profile |
| `/audio/events` → IF-ROS-33, -34 | `audio_classifier` → `acoustic_monitor` | `state_fusion`, `mission_controller` | `audio.launch.py` (speaker entry removed); `audio.yaml` | Audio classifier tests (window-level expectations change) | Pi |
| `/thermal/blob` → IF-ROS-32 | `thermal_node` → `thermal_camera` | `state_fusion` | `09_thermal`; `perception.launch.py` (**Tier 2 protected**) | — | Pi |
| `/e_stop`, `/set_mode` → IF-ROS-18…20, -37 | `base_bridge`, `mission_controller` | Bench tools that call them | `13_mission` | Bench safety tests | Jetson |
| Record path (direct SQLite writes in `dog_logger`) → IF-ROS-39 | `dog_logger` (removed) | `daily_report` | `cognition.yaml` | New | Pi; a database migration or a fresh database (the existing schema is not carried over) |
| Interface package | All of the above | All | — | `billiebot_tests/test/test_interfaces.py` | Both hosts must run the same interface version (V2-IF-005) |

---

## 12. Hardware–software interface architecture

### 12.1 Hardware abstraction

**Figure SW-09 — Hardware abstraction and serial architecture (AS DESIGNED).** Each device has
one owning process. Policy never talks to a device directly. Requirements: V2-MOB-001, -006, -007;
V2-PWR-001; V2-IF-008.

```mermaid
flowchart TB
  subgraph POL["Policy and state: no device access"]
    SUPV["safety_supervisor"]
    BATM["battery_monitor"]
    ESTM["dog_state_estimator"]
  end
  subgraph DRVL["Device drivers: one owner per device"]
    MND["motor_nano_driver"]
    SND2["sensor_nano_driver"]
    LD["rplidar_node"]
    OAKD["oakd_detector"]
    THD["thermal_camera"]
    ACD["acoustic_monitor"]
  end
  subgraph LIBS["Libraries: no ROS, testable offline"]
    L1["Motor Nano protocol"]
    L2["Sensor Nano protocol, CRC"]
    L3["diff_drive kinematics"]
    L4["serial role verification"]
  end
  subgraph DEVS["Devices"]
    D1["Motor Nano RevB<br/>57600, request and response"]
    D2["Sensor Nano<br/>115200, one-way stream"]
    D3["RPLidar A1, CP2102"]
    D4["OAK-D Lite, USB 3"]
    D5["MLX90640, I2C bus 1"]
    D6["XVF3800, USB audio and control"]
  end
  MND --> L1 & L3 & L4
  SND2 --> L2 & L4
  MND <-->|"/dev/billiebot/motor_nano"| D1
  D2 -->|"/dev/billiebot/sensor_nano"| SND2
  LD --- D3
  OAKD --- D4
  THD --- D5
  ACD --- D6
  SND2 --> BATM --> SUPV
  MND --> SUPV
  OAKD --> ESTM
  THD --> ESTM
  ACD --> ESTM
```

### 12.2 Deterministic device-role identification

**Problem** [APP, HF-07; VO-11]. Both Nanos use CH340 USB-serial bridges, which may present
identical identification strings. The existing configuration selects the Motor Nano by a generic
by-id name (`base_driver.yaml` `port`), and the only device rule in the repository covers the OAK-D
(`billiebot_bringup/udev/99-billiebot.rules`). With two CH340 devices, a by-id name does not
determine the role. Opening the wrong port is not harmless: **every open of the Motor Nano port
resets it** (HF-06) and leaves the L298N inputs undriven for the bootloader period (SH-02).

**Proposed design** [PRO], two independent layers:

1. **Topology binding.** Device rules create `/dev/billiebot/motor_nano` and
   `/dev/billiebot/sensor_nano` from the physical USB port path (`ID_PATH`). The port allocation
   must first be recorded (VO-11). The rule files belong to the Jetson bring-up package.
2. **Protocol verification after open**, before the device is used:

| Role | Procedure | Pass | Fail |
|---|---|---|---|
| Sensor Nano | Open at 115200; wait the settle time (2.5 s was used on the bench [HIS]); read only | At least one `S` record and CRC-valid records of at least three of the types `I`, `M`, `B`, `P` within the verification window, with a rising sequence number | `FLT-ROLE-SENSOR`; no battery data; motion not authorizable |
| Motor Nano | Open at 57600; wait the boot time; listen for 0.5 s; then send `b`, then `e` | Silence while listening (the Sensor Nano streams unsolicited; at the wrong baud rate it appears as noise); `b` returns `57600`; `e` returns two integers | `FLT-ROLE-MOTOR`; no further command is sent |

Writing to a Sensor Nano by mistake has no effect (its firmware reads no serial input). The
remaining hazard is the reset caused by opening the Motor Nano port, which no host-side measure
removes. The design consequences are: the port is opened once and kept open (V2-MOB-006); `HUPCL`
is cleared so that a driver crash and restart does not toggle DTR again [PRO; behaviour with the
CH340 driver UNV]; and role verification is treated as a start-up activity that falls under the
motor power isolation rule. When and under which electrical conditions the port may first be
opened is an Integration Plan matter (DD-01), not decided here.

**Verification status:** nothing verified. The bench README already recommends by-path names for
the Sensor Nano; no rule is committed.

### 12.3 Motor Nano serial contract (IF-SER-MN)

Authority: committed RevB source, `firmware/motor_nano/RevB/ROSArduinoBridge/` [IMP]. The build
installed on the robot is not established (VO-01), so this contract describes the *committed*
firmware; conformance of the installed build is a verification obligation.

| Item | Contract | Source |
|---|---|---|
| Link | USB, CH340, 57600 baud, 8N1. Asserting DTR on open resets the microcontroller | `ROSArduinoBridge.ino` L73; HF-06 |
| Host → device | One ASCII command letter, up to two space-separated arguments, terminated by carriage return (13) | L296–334 |
| Device → host | ASCII text terminated by CR LF. No checksum, no sequence number, no echo of the command | `Serial.println` throughout |
| Arguments | Parsed with `atoi` into 16-bit integers; each argument buffer is 16 bytes with **no bounds check** | L134–135, L158–159, L324–332 |
| Unknown command | Reply `Invalid Command` | L242–244 |
| Identity | **None.** No version, build or board identity command exists | `commands.h` |
| PID frame | `PID_INTERVAL = 1000 / 30` in integer arithmetic = **33 ms**, i.e. 30.303 Hz; frames are scheduled by accumulation, so the mean period is 33 ms | L107–110, L338–341 |
| Auto-stop | If more than 500 ms pass since the last `m` or `o`, the firmware sets both motor outputs to zero on every loop pass | L117, L344–347 |
| State after reset | Encoder counts zero; targets zero; gains at compiled defaults (Kp 20, Kd 12, Ki 0, Ko 50) | `diff_controller.h` L36–39 |
| First loop pass | `lastMotorCommand` is initialized to 500 and compared in unsigned arithmetic, so the auto-stop branch executes on the first pass and drives the input pins low. Before that, during reset and bootloader, the pins are undriven | L118, L344–347 [DER]; HF-06 |

| Cmd | Meaning (as committed) | Reply | V2 host policy |
|---|---|---|---|
| `b` | Report baud rate | `57600` | Operational: role verification only |
| `e` | Read encoder counts, left then right; signed 32-bit; the left count is negated inside the interrupt routine | `<left> <right>` | Operational: every cycle |
| `r` | Reset encoder counts and PID state | `OK` | Operational: once after role verification, never while moving |
| `m L R` | Set closed-loop targets in counts per PID frame; resets the auto-stop timer; `m 0 0` sets outputs to zero and resets the PID | `OK` | Operational: the only motion command. **Non-zero targets blocked until the PQR records the VO-06 direction and encoder-sign qualification** (V2-MOB-016) |
| `o L R` | Set raw PWM (−255…255), PID disabled; resets the auto-stop timer | `OK` | Commissioning profile only (V2-SAF-018) |
| `u Kp:Kd:Ki:Ko` | Set PID gains in RAM | `OK` | Commissioning profile only |
| `a`, `d` | Analog read, digital read of an arbitrary pin | value | **Never.** `a 0` is the invalid battery path (HF-08) |
| `c`, `w`, `x` | Pin mode, digital write, analog write on an arbitrary pin | `OK` | **Never.** Can drive the L298N input pins directly (HF-01) |
| `p` | Ultrasonic ping on an arbitrary pin: drives the pin as an output and blocks | value | **Never** |

**Meaning of `OK`.** The firmware replies `OK` after parsing the command and storing the targets.
It is a parse acknowledgement. It does not show that the motors received power, moved, or will
reach the target (HF-18). The driver reports it as *command acknowledged* and nothing more
(V2-SAF-011).

**Host obligations** (V2-IF-008):

| Obligation | Reason |
|---|---|
| Bound every argument to a few digits and to the configured count limit before sending | No bounds check in the firmware; 16-bit `atoi` |
| One request, then its reply, then the next request; reply timeout; discard and count anything unexpected | No sequence numbers; replies are matched only by order |
| Treat a corrupted line as possible: compare measured wheel speed with the target (§13.9) | No checksum; a bit error in an `m` argument is executed as received |
| Detect a device reset from the encoder counts returning to near zero, or from silence | No identity or boot message |
| Never rely on gains or targets surviving a reset | State is in RAM |
| Send `m` at least every 250 ms while motion is intended, and nothing but `m 0 0` otherwise | Keeps the 500 ms auto-stop as an independent bound (V2-SAF-019) |

**Known firmware limitations the host cannot remove** [IMP]: integer PID dead band (targets of 1
or 2 counts per frame never produce output from rest, §13.6); the 32-bit encoder count is read
without disabling interrupts, so a read can be torn (`encoder_driver.ino` L56–59); generic pin
commands remain compiled in; no identity; undefined pin state during reset.

### 12.4 Sensor Nano serial contract (IF-SER-SN)

Authority: `firmware/sensor_nano/sensor_nano.ino` and its README [IMP]; record rates [APP, HF-12].

| Item | Contract | Source |
|---|---|---|
| Link | USB, CH340, 115200 baud, 8N1; device → host only. The firmware reads no serial input: there is **no command channel** | firmware source |
| Frame | `<TYPE>,<seq>,<t_us>,<fields…>*<CRC>\n` — ASCII, comma-separated; CRC is four hexadecimal digits | `beginRecord`, L239–245 |
| CRC | CRC-16/CCITT-FALSE (polynomial 0x1021, initial value 0xFFFF) over the characters before `*` | firmware source |
| `seq` | One unsigned 32-bit counter **shared by all record types** | L154–156 |
| `t_us` | `micros()` at record formation; wraps after about 71.6 minutes; restarts at zero on reset | firmware source |
| Boot | A reset on port open; one `S` record at the end of set-up; if the CRC self-check fails, an unframed line `E,crc16_self_check_failed` | L612–614 |
| Load | About 55 % of the line rate at the nominal record rates | README |
| Identity | **None.** No firmware version or build identity in any record | firmware source |

| Type | Rate | Fields | Units | Notes |
|---|---|---|---|---|
| `I` | 50 Hz | `qw,qx,qy,qz, gx,gy,gz, ax,ay,az, cal_sys,cal_gyr,cal_acc,cal_mag` | quaternion; rad/s; m/s² (gravity included); calibration 0–3 | BNO055 in NDOF mode, default axis map. A failed read drops the whole record and consumes no sequence number; quaternion norm must be within 0.90–1.10 (L386–451) |
| `M` | 10 Hz | `mx,my,mz` | µT | L455–467 |
| `B` | 5 Hz | `adc_mean` | ADC counts (10-bit, reference AVcc), two decimals | Mean of every `analogRead(A0)` taken since the previous `B` record, i.e. over about 200 ms (L474–492) |
| `P` | 2 Hz | `pressure_pa, temperature_c` | Pa; °C | Plausibility limits applied in firmware (L494–523) |
| `S` | 1 Hz | `bno_ok, bmp_ok, fusion_mode, i2c_errors, imu_read_errors, bmp_errors, reinits, imu_records_dropped` | flags and counters | L525–541 |

**Device behaviour the host must tolerate:** IMU re-initialization after 25 consecutive read
failures, with a 5 s cool-down and at most 20 attempts; each attempt blocks for about 1 s, during
which **no record of any type is sent** (L124–126, L547–582). A gap of about 1 s in `B` records is
therefore not necessarily a link failure; the freshness limit for battery data (1.0 s, [PRV]) and
the `reinits` counter in `S` must be read together.

**Host obligations:** strict parsing with a maximum line length; CRC verification; type and field
count validation; rejection of non-finite numbers; sequence continuity tracking (gaps counted; a
decrease of `seq` or of `t_us` beyond wrap handling means a device reset); per-type freshness;
settle time after open and after a detected reset (V2-PWR-010). The existing pure-Python parser
(`billiebot_sensor_tests/sensor_nano/protocol.py`) already implements strict parsing, CRC, line
assembly with an overlong-line guard and sequence statistics, and has offline tests; it is
**retained and moved** to `billiebot_base`.

**What the protocol does not provide** (and the design does not invent): a per-sample acquisition
time for the ADC (only the record formation time); a device identity; a command to query or
configure anything; an indication that the divider is energized while the Nano was unpowered.

### 12.5 Proposed future firmware interface changes (not authorized)

Firmware is not modified under Prompt 3. The following would improve the contracts and are recorded
as proposals for a later, separately authorized activity. None is assumed by the V2 host design,
which works with the firmware as committed.

| # | Proposal | Benefit | Applies to |
|---|---|---|---|
| FW-1 | An identity command or boot record (firmware family, revision, build identifier) | Makes VO-01 checkable by protocol at every start; removes the passive role inference | Both |
| FW-2 | Remove or compile out `a`, `c`, `d`, `p`, `w`, `x` | Removes the generic pin hazard at its source (HF-01) | Motor Nano |
| FW-3 | Bounds-checked argument parsing | Removes a memory-safety defect | Motor Nano |
| FW-4 | Atomic encoder read | Removes torn reads | Motor Nano |
| FW-5 | A line checksum on `m` and `o` | Detects corrupted commands | Motor Nano |
| FW-6 | Report actual per-frame counts and PWM with the `e` reply | Direct observation of saturation and stall | Motor Nano |
| FW-7 | PID arithmetic without the integer dead band | Low-speed control | Motor Nano |

### 12.6 Other device interfaces

| Device | Host access | Identification | Contract notes | Status |
|---|---|---|---|---|
| RPLidar A1M8 | `rplidar_ros`, CP2102 adapter, 115200 | by-id name, unique while one CP2102 is present (HW §14.1) | Scan plane at `laser_frame` z 0.218 m (0.252 m above the floor); scan rate and range accuracy are recorded as undefined in `hardware/geometry/sensor_parameters.csv` | [IMP]; rate [N/P] |
| OAK-D Lite | DepthAI 2.32.0.0 (Python), USB 3 | USB vendor rule for 03e7 exists | On-camera network; host receives detections. Power: up to 1.5 A from a Jetson port that also feeds both Nanos (HF-14; VO-12) | [IMP]; cable and power [UNV] |
| MLX90640 | Adafruit library through Blinka, I²C bus 1, address 0x33 | Fixed address | The node declares bus and address parameters and ignores them (issue #47). Bus speed is a deployment parameter that bounds the achievable frame rate (§19.5) | [IMP]; bus speed [UNV] |
| ReSpeaker XVF3800 | Audio through PortAudio (`sounddevice`), 16 kHz, 2 channels; control through `pyusb` (vendor 0x2886, product 0x001A) | Name substring `XVF3800` | Power policy: LED ring and on-board amplifier off, read-before-write (HW §15). Channel content and gain control behaviour of the two output channels are not characterized (§20.5) | [IMP]; variant [UNV] VO-27 |

---

# Part III — Detailed subsystem designs

Each section keeps the four views apart under the headings **AS IMPLEMENTED**, **AS DESIGNED**,
**IMPLEMENTATION GAP** and **VERIFICATION STATUS**. Parameters named `P-…` are collected in §26.7.

## 13. Mobility and motor control

### 13.1 Purpose and requirements

Turn an authorized body-velocity command into Motor Nano commands, and turn encoder counts into
odometry, without ever being the reason that an unauthorized, stale or unrealizable command reaches
the motors. Requirements: V2-MOB-001 to -019; V2-SAF-005, -011, -014, -019.

The control chain [APP, Prompt 3 §12.1]:

`mission intent → Nav2 or authorized manual command → command arbitration → software motion authorization → base driver → Motor Nano RevB → L298N → motors → encoder feedback`

### 13.2 AS IMPLEMENTED

`billiebot_ws/src/billiebot_base/billiebot_base/base_bridge.py` (one node, 482 lines; no tests in
the package).

| Aspect | Finding | Evidence |
|---|---|---|
| Command input | Subscribes directly to `/cmd_vel`; any publisher moves the robot | L154 |
| Authority | A local `estopped` flag set and cleared by the `/e_stop` service; **any caller can release it**; no reason, no latch, no session | L295–309 |
| Conversion | Inverse kinematics without limits, saturation or acceleration bounds | L268–275 |
| Firmware timing | Counts per loop computed with `pid_rate_hz` 30.0, not with the 33 ms firmware frame | L277–280; `base_driver.yaml` |
| Geometry | Code default wheel separation 0.298 m; the configuration file sets 0.31 m | L101 |
| Serial open | Opened at start-up with no boot wait, no role or identity check, no reconnect; a missing device crashes the node | L207–214 |
| Command stream | `m` sent every cycle, zeros included; local command timeout 0.5 s equals the firmware auto-stop | L393, L400 |
| Serial transactions | Replies matched by shape; a lock per call, not per transaction; an encoder read can block for up to 0.5 s; a failed read skips the cycle silently | `update()`, `read_encoders` |
| Encoders | No wrap, reset or implausible-delta handling | L432–446 |
| Odometry | Midpoint integration; covariance never set, so all zeros | L432–446 |
| Battery | Reads Motor Nano analog pin 0 and publishes `/battery_state` with fabricated cell voltages | L313–342 |
| Mock | `MockSerial`, selected by a parameter of the operational node, fabricates a 12.6 V battery | L28–89 |
| Transform | `publish_tf` false in configuration; the EKF owns `odom → base_link` | `base_driver.yaml` |

**Classification:** implemented and operationally reachable (it is the base node of
`jetson.launch.py`); never demonstrated on the V2 hardware with the corrected J4 harness. The
historical motor test (2026-08-25) used earlier firmware and the previous harness [HIS].

### 13.3 AS DESIGNED — structure

**Figure SW-10 — Differential-drive control chain and encoder feedback (AS DESIGNED).**
Requirements: V2-MOB-001, -002, -004, -009, -010, -012…014.

```mermaid
flowchart LR
  A["motion_arbiter<br/>IF-ROS-03 authorized command"] --> G{"Lease valid and<br/>command fresh and<br/>driver ACTIVE?"}
  L["safety_supervisor<br/>IF-ROS-04 lease"] --> G
  G -->|"no"| Z["wheel targets = 0"]
  G -->|"yes"| K["Inverse kinematics<br/>v, w to wheel speeds"]
  K --> S["Curvature-preserving scale<br/>to wheel-speed limit"]
  S --> R["Per-cycle change bound<br/>never delays a stop"]
  R --> Q["Counts per 33 ms frame<br/>round, clamp, dead-band flag"]
  Z --> Q
  Q --> TX["Serial owner thread<br/>e then m, one transaction at a time"]
  TX <-->|"57600 baud"| MN["Motor Nano RevB<br/>PID per 33 ms, auto-stop 500 ms"]
  MN --> H["L298N, motors"]
  H --> E["Encoders"] --> MN
  TX --> P["Encoder processing<br/>wrap, reset, plausibility"]
  P --> O["Odometry with covariance<br/>IF-ROS-06, -07"]
  P --> M["Measured vs commanded<br/>IF-ROS-05 base status"]
  Q --> M
```

The node is built from library modules that have no ROS dependency: `diff_drive` (kinematics,
scaling, quantization; from the existing `tools/kinematics/diff_drive.py`), the Motor Nano protocol
(framing, bounds, reply parsing), encoder processing and the odometry model. The node itself owns
the port, the clocks and the ROS interfaces.

### 13.4 Driver states and the serial cycle

| State | Entered when | Commands issued | Leaves when |
|---|---|---|---|
| `CLOSED` | Process start | None | Configuration resolved and profile is a physical one (V2-SIM-003) |
| `BOOT_WAIT` | Port opened (this resets the Nano, HF-06) | None | Boot wait `P-MOB-09` elapsed |
| `VERIFYING` | After boot wait | `b`, `e` (§12.2) | Role verified → `INHIBITED`; otherwise `FAULT_ROLE` |
| `INHIBITED` | Verified; or lease absent or expired; or command stale | `e` every cycle; one `m 0 0` on entry, then none | Valid lease, fresh command and a PQR that records the direction and encoder-sign qualification (V2-MOB-016) → `ACTIVE` |
| `ACTIVE` | Lease valid and command fresh | `e` then `m L R` every cycle | Any condition lost → `INHIBITED` within one cycle |
| `FAULT_COMM` | Consecutive reply failures ≥ `P-MOB-08` | Attempts `m 0 0`; then `e` only | Process restart only (no automatic recovery) |
| `FAULT_RESET` | Device reset detected (counts returned to near zero, or silence then recovery) | `e` only | Process restart only; odometry discontinuity flagged |
| `FAULT_ROLE` | Verification failed | None | Process restart only |

In `INHIBITED` the driver sends `m 0 0` once and then stops sending `m` at all. The firmware's own
auto-stop then holds the outputs at zero after 500 ms, so a stale non-zero target cannot persist in
the firmware even if the host later misbehaves (V2-MOB-009, V2-SAF-019).

**Serial cycle.** One owner thread performs, per cycle: `e` → reply → `m` → reply. Worst-case line
content is 2 + 25 + 12 + 4 = 43 characters, i.e. 7.5 ms at 57600 baud (5760 characters per second)
[DER], inside a 33.3 ms cycle (`P-MOB-06`). Device loop time, USB bridge latency and host scheduling
add to this and are unmeasured on the Jetson [UNV]. A reply timeout (`P-MOB-08`) bounds each
transaction, replacing the existing behaviour in which a read can block for 0.5 s.

**Relationship of the timers** (analysis AN-08, §23.8): command freshness 0.25 s < lease validity
0.30 s < firmware auto-stop 0.50 s. The existing configuration sets the host timeout equal to the
firmware auto-stop (0.5 s), so the firmware layer adds nothing while the host is alive.

### 13.5 AN-01 — Differential-drive kinematics

1. **Objective.** Fix the conventions and equations used by every consumer.
2. **Equations.** With body velocity (v, ω) at `base_link`, the midpoint of the wheel axis:

   v<sub>R</sub> = v + ω·b/2  v<sub>L</sub> = v − ω·b/2  ω<sub>wheel</sub> = v<sub>wheel</sub> / r

   v = (v<sub>R</sub> + v<sub>L</sub>)/2  ω = (v<sub>R</sub> − v<sub>L</sub>)/b  κ = ω/v (path curvature)
3. **Variables.** v [m/s] forward along +x; ω [rad/s] positive counter-clockwise seen from above
   (REP-103); r wheel radius [m]; b wheel separation [m].
4. **Inputs.** r = 0.034 m, b = 0.310 m: `geometry.yaml` `drive_geometry` [APP, nominal].
5. **Status.** Nominal CAD values; no accepted calibration exists.
6. **Assumptions.** Rolling without slip; rigid wheels; planar floor; `base_link` on the wheel axis
   (true in the CAD frame tree).
7. **Example.** v = 0.20 m/s, ω = 0.30 rad/s → v<sub>R</sub> = 0.2465, v<sub>L</sub> = 0.1535 m/s;
   wheel rates 7.25 and 4.51 rad/s.
8. **Limitations.** Slip, caster drag and unequal wheel radii are not modelled (AN-04, AN-05).
9. **Consequences.** One library implements these equations for the driver, the arbiter, the
   envelope generation for Nav2 and the tests (V2-CFG-004).
10. **Outstanding.** Wheel identity and sign conventions on the real robot (VO-06).

### 13.6 AN-02 — Motor command conversion, quantization and embedded PID

1. **Objective.** Convert wheel speed to the firmware's integer target and state what the firmware
   then does with it.
2. **Equations.** Counts per frame c = round(v<sub>wheel</sub> · N · T<sub>f</sub> / (2πr)).
   Realized speed v<sub>real</sub> = c · 2πr / (N · T<sub>f</sub>).
3. **Variables.** N encoder counts per wheel revolution; T<sub>f</sub> firmware PID frame period [s].
4. **Inputs.** T<sub>f</sub> = 0.033 s [IMP, `ROSArduinoBridge.ino` L107–110; HF-02]; N = 2000
   [HIS, HF-05]; gains Kp 20, Kd 12, Ki 0, Ko 50 [IMP, `diff_controller.h` L36–39].
5. **Status.** T<sub>f</sub> and the gains are facts of the committed source; N is historical.
6. **Assumptions.** The installed firmware equals the committed RevB source (VO-01).
7. **Numbers.**

| Quantity | Value | Derivation |
|---|---|---|
| Distance per count | 0.1068 mm | 2π·0.034 / 2000 |
| One count per frame | **3.237 mm/s** | 0.1068 mm / 0.033 s |
| Counts per frame per m/s | 308.95 | 1 / 3.237 mm/s |
| Host error from using 30.0 Hz instead of 1/0.033 s | **+1.01 %** speed | (1/30) / 0.033 |
| Rounding error | ± 1.6 mm/s per wheel; up to ± 0.0104 rad/s in ω | ± 0.5 count on each wheel |
| 0.20 m/s | exact 61.79 → **62** → realized 0.2007 m/s | — |
| 0.455 m/s (existing Nav2 corner, AN-03) | exact 140.57 → 141; the existing host formula sends 142 | matches `tools/kinematics/README.md` |
| Labelled 130 rpm | 143 counts per frame | 0.463 / 0.003237 |

   **Embedded PID.** Each frame the firmware computes, in integer arithmetic,
   `output += (Kp·e − Kd·Δinput + ITerm) / Ko`, with e = target − counts in the frame, and clamps
   the output to ± 255 (`diff_controller.h` L68–103). With Ki = 0 this is an incremental
   controller: the PWM changes by trunc(0.4·e) per frame.

| Consequence | Value | Note |
|---|---|---|
| Dead band | \|e\| ≤ 2 counts per frame produces **no correction** | trunc(0.4 · 2) = 0 |
| Minimum effective target from rest | **3 counts per frame = 9.7 mm/s** per wheel | Targets of 1 or 2 never produce PWM |
| Minimum in-place rotation | 0.063 rad/s | 9.7 mm/s ÷ 0.155 m |
| Uncorrected steady-state error | up to ± 6.5 mm/s per wheel; up to 0.042 rad/s (2.4°/s) of uncommanded yaw rate | 2 counts per frame per wheel, opposite signs |
| PWM slew | trunc(0.4·e) per frame | Start-up delay depends on the target: reaching a PWM of P takes about P / trunc(0.4·c) frames. With an **illustrative** breakaway PWM of 100 (not provided): 3.3 s for c = 3; 0.28 s for c = 31 (0.10 m/s); 0.14 s for c = 62 (0.20 m/s) |
| Saturation | At ± 255 the wheel runs open loop at a battery-dependent speed while the other wheel still tracks | Distorts curvature; reason for the wheel-speed limit of AN-03 |

8. **Uncertainty.** Everything scales with N and r (AN-04). Breakaway PWM, achievable speed under
   load and the PID's behaviour on the real robot are not characterized [N/P].
9. **Consequences.** (a) The driver converts with T<sub>f</sub> (V2-MOB-002). (b) It clamps targets
   to the wheel-speed limit and never sends a target the motors cannot reach. (c) It flags targets
   of 1 or 2 counts as *below minimum effective* and reports that the command is not being executed
   (V2-MOB-005); the navigation configuration keeps its minimum commanded speeds above this floor.
   (d) Heading is corrected at the path level, by navigation acting on odometry, because the
   firmware does not correct small wheel-speed differences. (e) Arguments are bounded before
   sending (§12.3).
10. **Outstanding.** N for V2 (VO-07); breakaway PWM; tracking error versus speed; PID stability
    and gain suitability on the installed drive. No PID acceptance limit is set here.

### 13.7 AN-03 — Combined linear and angular velocity limits

1. **Objective.** Show why independent limits on v and ω are insufficient and define the limit
   that is consistent with the wheels.
2. **Equation.** The faster wheel runs at |v| + (b/2)·|ω|. The constraint is
   |v| + (b/2)·|ω| ≤ v<sub>w,max</sub>.
3. **Inputs.** b/2 = 0.155 m [APP]. Wheel-speed capability: labelled 130 rpm ⇒ 0.463 m/s rim speed,
   "not a verified maximum robot speed" [APP, HW §8.2]; with the L298 voltage drop the hardware
   design illustrates roughly 0.30–0.42 m/s unloaded for an 11.1–12.6 V pack, less at lower
   voltage [APP, illustration]. Existing limits: `max_vel_x` 0.3, `max_vel_theta` 1.0
   (`nav2_params.yaml`) [IMP].
4. **Status.** No measured wheel-speed capability exists.
5. **Numbers.**

| Case | Outer wheel demand | Against capability |
|---|---|---|
| Existing limits together (0.3 m/s, 1.0 rad/s) | 0.455 m/s | 98 % of the labelled no-load figure; **above** the 0.30–0.42 m/s illustration ⇒ saturation is expected at the corner of the existing envelope |
| In place at 1.0 rad/s | 0.155 m/s | — |
| Provisional envelope corner (0.20 m/s, 0.8 rad/s) | 0.324 m/s | Above the provisional wheel limit; scaling applies |
| With v<sub>w,max</sub> = 0.25 m/s: at ω = 0.8 rad/s | v ≤ 0.126 m/s | — |
| With v<sub>w,max</sub> = 0.25 m/s: at v = 0.20 m/s | ω ≤ 0.32 rad/s | — |

6. **Scaling rule.** s = min(1, v<sub>w,max</sub> / max(|v<sub>L</sub>|, |v<sub>R</sub>|)); the pair
   (v, ω) is multiplied by s. Curvature κ is unchanged, so the robot follows the commanded path
   more slowly instead of a different path (V2-MOB-004).
7. **Provisional envelope** [PRV]: wheel limit 0.25 m/s (`P-MOB-10`), about 54 % of the labelled
   figure and below the lower end of the unloaded illustration, chosen so that the PID is not
   expected to saturate across the pack-voltage range. Body limits 0.20 m/s and 0.8 rad/s
   (`P-MOB-11`); near-dog limits 0.10 m/s and 0.5 rad/s (`P-MOB-12`); acceleration 0.5 m/s² and
   1.5 rad/s² (`P-MOB-14`). **These are starting values for analysis and simulation. They are not
   operational limits, they are not qualified, and nothing in this document establishes them as
   safe.**
8. **Limitations.** Motor capability under load, braking distance and the effect of pack voltage
   are unknown. Low speed does not imply low motor current (HW §8.2).
9. **Consequences.** The arbiter and the driver both apply the scaling rule; the navigation limits
   are generated from the same envelope (V2-NAV-016) so that the controller does not plan motions
   that will be scaled; the lease carries the active envelope (V2-SAF-016).
10. **Outstanding.** Wheel-speed capability versus pack voltage and load; braking distance from
    each envelope speed; acceleration that the PID follows without saturating (EBR-F10).

### 13.8 AN-04 — Encoder calibration sensitivity

1. **Objective.** Quantify how errors in N, r, b and the signs affect commanded speed and odometry.
2. **Equations.** Distance d = n·2πr/N ⇒ δd/d = δr/r − δN/N. Heading θ = (d<sub>R</sub> −
   d<sub>L</sub>)/b ⇒ δθ/θ = −δb/b. Unequal wheel radii, ratio 1 + ε: heading drift ε/b per metre
   of straight travel, invisible to odometry that assumes equal radii.
3. **Variables.** n encoder counts; N counts per wheel revolution; r wheel radius [m]; b wheel
   separation [m]; d distance [m]; θ heading [rad]; ε relative difference of the two wheel radii;
   four signs in {+1, −1}: one per motor command and one per encoder.
4. **Inputs.** N = 2000 [HIS, V1]; a hand-turn observation near 1970 (HW §8.2) [HIS, a hint, not a
   calibration]; r = 0.034 m and b = 0.310 m [APP, nominal]; the 0.298 m code default of the
   existing driver [IMP]; all four signs +1 in `base_driver.yaml` [IMP].
5. **Status.** No V2 calibration of N, r or b exists. The signs are unverified for the rewired J4
   harness (VO-06). Every number below is a predicted sensitivity, not a measurement.
6. **Assumptions.** First-order (small) errors; errors constant during a run; rolling without slip.
7. **Example.**

| Error | Effect | Example |
|---|---|---|
| N: 2000 assumed, true value 1970 (the hand-turn hint, HW §8.2) | 1.5 % scale error in distance and speed | 15 mm per metre |
| r: ± 1 mm on 34 mm | ± 2.9 % scale error | 29 mm per metre |
| b: 0.298 (code default) instead of 0.310 | 4.0 % heading scale error | 14.5° over a 360° turn |
| Wheel radii unequal by 1 % | 0.032 rad/m (1.85° per metre) of unobserved heading drift | — |
| One sign wrong | Odometry: the robot appears to rotate when it translates. Control: with a motor sign opposite to its encoder sign, **positive feedback and runaway to full PWM** | Predicted for RevB with the corrected J4 harness unless verified otherwise (HW §8.3, SH-04) |

8. **Limitations.** The sensitivities are linear and ignore slip, tyre compression under load and
   wear. The runaway case is a prediction from the sign of the feedback loop; it has not been
   observed on V2 hardware and shall not be provoked. Which sign combination the installed harness
   has is unknown.
9. **Consequences.** (a) N, r and b come from the Option C+ resolver with provenance
   (V2-MOB-003). (b) **Signs are not tuning parameters**: the driver refuses closed-loop commands
   until the physical qualification record (PQR, §23.9) records an accepted direction and
   encoder-sign qualification for the installed harness and firmware (V2-MOB-016). The sign values
   themselves remain registered calibration parameters; the PQR records that they were qualified,
   with the tested firmware identity and harness revision. (c) Localization, not odometry, bounds
   accumulated error (§16).
10. **Outstanding.** VO-06 before any `m` command; VO-07 for N; a calibration procedure for r and b
    (Integration Plan).

### 13.9 Encoder processing and measured motion

| Step | Rule | Reason |
|---|---|---|
| Delta | Δn = (n<sub>k</sub> − n<sub>k−1</sub>) in 32-bit two's-complement arithmetic | Wrap after ± 2.1 × 10⁹ counts (about 229 km; a formality, but free) |
| Plausibility | Reject a sample if \|Δn\| exceeds `k · v_w,max · N · Δt / (2πr)` with margin k = 3 | A torn read of the 4-byte counter (§12.3) or a corrupted reply produces an impossible jump |
| Reset detection | Both counters near zero after having been large, or a reply gap followed by small counts | Motor Nano reset (USB brown-out, HF-14; DTR) |
| On rejection | Do not integrate; do not publish odometry for the sample; count; if repeated, `FAULT_COMM` | V2-MOB-012 |
| On reset | `FAULT_RESET`; odometry discontinuity flag; supervisor latches | A reset also means the L298N inputs were undriven for a time (HF-06) |

**Base status (IF-ROS-05)** reports, separately (V2-SAF-011, HF-18):

| Field | Meaning | What it does **not** show |
|---|---|---|
| `command_accepted` | A fresh authorized command passed the driver's checks | That anything was sent to the motors' supply |
| `command_acknowledged` | The firmware replied `OK` to the last `m` | That the motors turned |
| `target_cpf`, `below_min_effective`, `scaled` | What was actually sent | — |
| `measured_wheel_speed` | From encoder deltas | Robot motion over the floor (slip); motor-power presence when zero |
| `tracking_error` | Target minus measured, filtered | — |
| `no_motion_suspected` | Target ≥ 6 counts per frame and measured < 1 for 1.0 s (`P-MOB-18`) | The cause: stall, no motor power, broken encoder, dead band and wrong direction are indistinguishable here |
| `motion_while_inhibited` | \|measured\| ≥ 3 counts per frame for 0.3 s with zero target | Whether it was pushed by hand, rolled, or driven |
| `motor_power` | Constant `NOT_SENSED` | — |

### 13.10 Configuration ownership

| Parameter | Nominal owner | Class (§26.3) |
|---|---|---|
| r, b | `geometry.yaml` `drive_geometry` [APP]; the copies in `base_driver.yaml` are derived, not owners | Requalification |
| N | Calibration registry `drive.encoder_counts_per_wheel_rev` | Requalification |
| Signs | Calibration registry; their qualification is recorded in the PQR (IF-FILE-04) | Engineering-authorized |
| T<sub>f</sub>, auto-stop | Firmware source; mirrored as constants tied to the firmware identity, not as tunable parameters | Engineering-authorized |
| Envelopes, acceleration, wheel limit | Motion-envelope file in `billiebot_safety` (proposed) | Requalification |
| Port | Device rule (`/dev/billiebot/motor_nano`) | Restart |
| Timing (`P-MOB-06…09`) | Driver defaults | Engineering-authorized |

`base_driver.yaml` is Tier 2 protected. Under `ebr-strict` it cannot change; the design therefore
supplies its values through generated overrides (§26.4) while the file stays byte-identical, as the
owner's hybrid governance decision (OQ-05, §3.4) prefers; a change to the file itself would need
explicit authorization under the CAD protection policy.

### 13.11 Failure behaviour and physical limitations

| Condition | Driver behaviour | Limitation that software cannot remove |
|---|---|---|
| Lease absent or expired; command stale | Zero within one cycle | — |
| Driver process dies | Firmware auto-stop after ≤ 500 ms | The robot coasts or brakes for that time at the last target |
| Serial link lost | `FAULT_COMM`; firmware auto-stop after ≤ 500 ms | — |
| Motor Nano resets | `FAULT_RESET` on detection | **L298N inputs are undriven during the reset and bootloader period** (HF-06, SH-01). Software cannot prevent motion in that window |
| Jetson USB brown-out | As reset (HF-14) | As above |
| Sign mismatch | Refusal to command without the PQR direction and sign qualification | If the qualification is wrong, the firmware runs away to full PWM and the auto-stop does not act while commands arrive (SH-04). The driver's tracking-error check would command zero, which the firmware obeys; this is a mitigation, not a protection |
| Corrupted command line | Bounded arguments; measured-versus-commanded check | A corrupted target is executed for up to one cycle |
| Motor power absent | `no_motion_suspected` only | No motor-power sensing (HF-18) |

Zero speed is a **brake** (enables jumpered, inputs equal; HF-04). It is not isolation: the L298N
remains powered and the motors remain connected.

### 13.12 IMPLEMENTATION GAP

IG-001 to IG-012 (§35): direct `/cmd_vel` consumption; releasable `/e_stop`; host rate instead of
firmware frame; no limits or scaling; no dead-band handling; serial open without boot wait, role
check or single-open policy; generic commands not restricted (battery read uses `a`); timeouts not
layered; no encoder reset or plausibility handling; zero covariance; no measured-versus-commanded
reporting; mock inside the operational node; no tests.

### 13.13 VERIFICATION STATUS

| Evidence | What it establishes | What it does not |
|---|---|---|
| Source inspection (this document) | The AS IMPLEMENTED findings | Behaviour on hardware |
| `tools/kinematics` offline tests [HIS, EBR corrective actions] | The conversion and scaling utilities compute what they claim | They are not integrated in any node |
| 2026-08-25 open-loop test [HIS] | Bridge-to-wheel assignment; both encoders count | Direction with the corrected harness; closed-loop behaviour |

Nothing in this section is verified for V2. Objectives SVO-MOB-001 to -019 are in §32; all powered
objectives have VO-06 and the DD-01 prerequisites as preconditions.

---

## 14. Sensor Nano integration

### 14.1 Purpose and requirements

Provide the production acquisition path for the Sensor Nano on the Jetson: battery ADC records for
the battery monitor, IMU records for the state estimator when their use is accepted, and device
health. Requirements: V2-PWR-001, -006, -010; V2-NAV-007; V2-IF-008; V2-DEP-010.

### 14.2 AS IMPLEMENTED

There is **no production path**. The only host software is the bench bridge
`billiebot_ws/src/billiebot_sensor_tests/sensor_nano/sensor_nano_bridge.py` (584 lines) with the
parser `protocol.py`, inside the bench-suite package, which depends on mission, perception, audio
and visualization packages. `jetson.launch.py` starts no Sensor Nano node (issue #43).

| Aspect | Bench bridge behaviour | Evidence | Reusable for V2 |
|---|---|---|---|
| Port | Opened once; waits 2.5 s for the DTR reset; reader thread into a bounded queue with counted drops | L189–271 | Yes |
| Parsing | Strict; CRC; line-length guard; sequence statistics | `protocol.py`; offline tests | Yes — retained |
| Time stamp | Host time when the data chunk is received | L259 | Yes, with the refinements of §14.5 |
| Battery message | Voltage only; cell list empty; other fields NaN; health and status unknown | L342–375 | Yes — already correct with respect to HF-11 |
| Conversion constants | Committed defaults divider 6.0, reference 5.0 V. With the characterized Sensor Nano hardware these would produce a **predicted** over-reading of ≈ + 15.1 % (§15.4); the historical bench characterization supplied measured values at run time instead (§15.2) | L63–93; HF-10 | No |
| Staleness | None: if the Nano is silent, messages simply stop | — | No |
| Reconnect, reset handling | None beyond retrying the read on the same handle | — | No |
| Role or identity check | None beyond records parsing | — | No |
| Topics | Publishes `/battery_state` (second publisher, issue #44) and `/bench/…` topics | L132–145 | No |

**Classification:** implemented, bench only; exercised by the sensor bench campaign with the Motor
Nano disconnected [HIS].

### 14.3 AS DESIGNED

`sensor_nano_driver` (package `billiebot_base`) owns `/dev/billiebot/sensor_nano` and does four
things: verifies the role (§12.2), parses and validates records, assigns time stamps, and publishes
raw measurements with status. It applies **no** calibration and **no** policy: converting counts to
volts and deciding what a voltage means belong to `battery_monitor` (TS-04).

| State | Meaning | Outputs |
|---|---|---|
| `CLOSED` | Not opened | Status `UNAVAILABLE` |
| `SETTLING` | Port open; settle time `P-PWR-03` running (after open and after any detected reset) | Status `STARTING`; **no measurement published** (V2-PWR-010) |
| `VERIFYING` | Counting valid records for role verification | Status `STARTING` |
| `STREAMING` | Role verified; records flowing | Measurements; status `READY` or `DEGRADED` (per-type freshness, error rates, `bno_ok`) |
| `LOST` | No valid record of any type for the link timeout | Status `UNAVAILABLE`; the driver keeps the port and waits; it re-enters `SETTLING` when records return |
| `FAULT_ROLE` | Verification failed | Status `FAULT`; no measurement |

The driver keeps the port open across a loss of data and does not close and reopen it in a loop: a
reopen resets the device, and if device names were ever crossed it would reset the Motor Nano
(§12.2). If the device node disappears (USB re-enumeration), the driver waits for the same
topology-bound name to reappear and then performs one open.

### 14.4 Record handling

| Type | Use in V2 | Validation in addition to CRC and format | Freshness limit [PRV] | Output |
|---|---|---|---|---|
| `B` | **Required**: sole battery source | 0 ≤ `adc_mean` ≤ 1023; finite | 1.0 s | IF-ROS-11 |
| `S` | **Required**: device health | Flags are 0 or 1; counters do not decrease except after a reset | 3.0 s | Inside IF-ROS-12 |
| `I` | Conditional: yaw rate to the EKF after VO-25 | Quaternion norm; finite; calibration status in range | 0.1 s | IF-ROS-13 |
| `M` | Not consumed [DEF] | Finite | — | IF-ROS-14 |
| `P` | Not consumed [DEF] | Finite | — | IF-ROS-14 |

Units and scaling follow the firmware exactly (§12.4); the driver converts µT to T and leaves the
rest unchanged. Magnetometer, pressure and temperature are published for diagnostics only and no
required function reads them (V2-SYS-015).

### 14.5 Measurement time stamps

The protocol carries `t_us`, the device's microsecond counter at the moment the record was formed.
It is not synchronized to anything, wraps every 71.6 minutes and restarts at zero on reset. It is
not the sampling instant of the quantity: a `B` record is the mean of the ADC readings taken over
the preceding ≈ 200 ms.

Proposed rule [PRO]:

- The published stamp is the **host receipt time** of the line (taken in the reader thread, as the
  bench bridge does), minus half the averaging interval (100 ms) for `B` records. The error is
  bounded by serial and USB delivery latency and host scheduling, a few milliseconds expected and
  unmeasured on the Jetson [UNV].
- `t_us` is used for what it is good at: detecting gaps, resets and wrap; and checking delivery
  jitter by comparing host inter-arrival times with device inter-record times. When they disagree
  by more than a limit the stamp is flagged *degraded*.
- Messages carry `stamp_source` (`HOST_RECEIPT`), the device `seq` and `t_us`, so that a consumer
  or an analysis can see exactly what the stamp means.

A filter that maps device time to host time was considered and not adopted: the Nano's clock source
tolerance is not characterized, and the consumers (5 Hz battery policy; a 30 Hz filter using a
50 Hz rate signal) do not need better than a few milliseconds.

### 14.6 Missing, malformed and corrupted records; sequence, reset, reconnection

| Event | Detection | Handling |
|---|---|---|
| CRC mismatch, wrong field count, non-numeric field, overlong line | Parser | Record dropped; counter by cause; never repaired |
| Sequence gap | `seq` jumps by more than one | Counted. Because all types share one counter, a gap does not say which type was lost; per-type freshness decides whether it matters |
| Dropped `I` record after a failed IMU read | No gap (the firmware consumes no sequence number) | Visible only as a lower `I` rate and in the `S` counters |
| IMU re-initialization pause (≈ 1 s without any record) | All types stale together while `S` later shows `reinits` increased | Battery goes `STALE` if the pause exceeds 1.0 s; this is correct behaviour, not a fault to be masked |
| Device reset | `seq` or `t_us` decreases beyond wrap handling; or the boot `S` record | `SETTLING` again; reset counter; battery `UNKNOWN` until valid |
| CRC self-check failure line (`E,crc16_self_check_failed`) | Exact match of the unframed line | `FAULT`; the device's own framing cannot be trusted |
| USB disconnection | Read error or device node removed | `LOST`; wait for the bound name; one open |
| Host queue overflow | Bounded queue full | Drop oldest; count; status `DEGRADED` |

### 14.7 Partial-power behaviour

The divider is energized whenever `VBAT_SW` is on, independent of whether the Sensor Nano is
powered from the Jetson's USB port (HF-10b, HF-22). During start-up, shutdown, USB loss or port
power cycling the ADC input can be driven while the microcontroller is unpowered or under-powered.
What the software does and does not do about it:

| Software does | Software does not and cannot |
|---|---|
| Discards measurements during the settle time after every (re)connection and detected reset | Prevent the condition, protect the input, or sequence the power |
| Reports the reset count and the time since the last reset | Detect that a reading is biased by a partially powered device (HF-10a) |
| Records the condition as a power-sequencing input for integration planning | Justify relying on the circuit in these conditions (VO-24) |

An orderly software shutdown of the Jetson *creates* this condition (the USB port loses power while
the bus is still energized) unless the master switch is opened. This is recorded in §15.8 and §29.5.

### 14.8 Health, diagnostics, production versus bench

- **Production:** `sensor_nano_driver` publishes IF-ROS-11 to -14 and `/system/node_status`. It has
  no bench topics, no thresholds and no conversion constants (V2-IF-006).
- **Commissioning:** the characterization tools in `billiebot_sensor_tests_jetson` subscribe to the
  production topics and add their own recording and plotting. They start the production driver;
  they do not contain a second one. The commissioning profile may enable an additional raw-line
  capture for protocol analysis (V2-DAT-018).
- **Development:** the Sensor Nano simulator in `billiebot_sim` emits the framed stream with
  injectable CRC errors, gaps, resets, re-initialization pauses and rate changes (V2-SIM-005).

### 14.9 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Port | Device rule | Restart |
| Baud rate, record types, CRC | Firmware; constants tied to the firmware identity | Engineering-authorized |
| Settle time, freshness limits, link timeout | Driver defaults (`P-PWR-03`) | Requalification |
| IMU covariances | Proposed parameter file; the bench values (0.01, 0.01, 0.05; 0.005; 0.1) are provisional [HIS] | Requalification |

### 14.10 IMPLEMENTATION GAP

IG-013 to IG-017: no production driver; bench bridge packaged with unrelated dependencies; no
staleness, reset or reconnection handling; no role verification; no device rule for the two CH340
devices; nominal conversion constants in the bench configuration.

### 14.11 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| Offline tests of `protocol.py` [HIS, development container] | The parser's handling of valid, corrupted and overlong lines and of sequence statistics | Behaviour of a production driver |
| Sensor bench campaign records [HIS, OWN] | Records were received and decoded on the bench host with the Motor Nano disconnected; battery evidence in §15.2 | Operation on the Jetson port; coexistence with the Motor Nano; partial-power behaviour |

Objectives: SVO-PWR-001, -006, -010; SVO-MOB-007; SVO-IF-008.

---

## 15. Battery measurement and power-management policy

### 15.1 Purpose and requirements

Produce one authoritative battery state with explicit validity and a power-policy state that the
supervisor and the mission manager act on. Requirements: V2-PWR-001 to -013.

The battery is the approved OVONIC 3S 5000 mAh 120C pack: 12.6 V full, 11.1 V nominal, 55.5 Wh
nominal energy [APP, HW §6.2, §6.9].

### 15.2 AS IMPLEMENTED

| Location | Behaviour | Evidence | Assessment |
|---|---|---|---|
| `base_bridge.py` | Requests `a 0` from the **Motor Nano**, converts with ratio 6.0 and a literal 5.0 V, publishes `/battery_state` with `cell_voltage = [V/3]·3`, health from 10.5 / 9.9 V | L313–342 | Motor Nano A0 is unconnected (HF-08): the number is the reading of a floating input. Cell voltages are fabricated (HF-11) |
| `MockSerial` | Returns a count equivalent to 12.6 V | L66–70 | A plausible value with no measurement behind it |
| `mission_controller.py` | Initializes its battery voltage to 12.6 V; enters `SAFE` below `battery_safe_voltage` 10.5 V; `SAFE` is a label only | L65; `mission.yaml` | Plausible-but-unmeasured initial state; threshold historical; no effect on motion |
| `battery_guard_node.cpp` | Defaults 12.6 V and 10.5 V | — | Never executed |
| Bench bridge | Correct message shape, nominal constants | §14.2 | Bench only |
| `sensor_bench.yaml` | `safe_threshold_v` 10.5 | — | Historical |

**Historical characterization evidence (reconciled in Revision 1).** Revision 0 and hardware design
Revision 1 quoted a "+15.1 % over-read" in a way that could be read as a measured error. It is
not. The evidence is separated below into six kinds of quantity. Primary sources: issue #44 (read
only); `docs/historical_bench_testing/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md` (procedure, acceptance criteria and the
UT-BAT-02B result); the owner's recovered notes of the August 2026 characterization [OWN]. The test
result directories (manifests, rosbags, metrics, reports) were written on the bench host and are
**not in the repository**; they were not recovered (EBR-00 item MI-09).

| # | Kind of quantity | Value | Class and provenance |
|---|---|---|---|
| 1 | Physical divider | R1 = 46.73 kΩ, R2 = 9.94 kΩ ⇒ k = 5.7012. With 3.000 V applied, A0 measured 0.528 V against 0.5262 V calculated from the resistances: + 1.8 mV (+ 0.34 %) | Resistances: issue #44 and [OWN]; divider check: [OWN]. Shows that the divider behaves close to its measured resistances. Does not establish the accuracy of the integrated ADC measurement |
| 2 | Directly measured supply | Sensor Nano 5 V rail **4.650 V** (DMM, USB-powered, bench host) | [OWN] |
| 3 | Inferred effective ADC conversion reference | **≈ 4.573 V**, inferred from the measured A0 voltages and the corresponding ADC counts | [DER] from [OWN] data. **Not** a direct measurement of AVcc and not interchangeable with item 2. 4.650 / 4.573 − 1 = + 1.68 % |
| 4 | Historically observed accuracy (UT-BAT-01 points) | Five recovered points (table below): mean error **+ 0.187 V**, mean relative error **+ 1.71 %**, RMSE ≈ 0.188 V, maximum ≈ 0.223 V | [OWN]; statistics [DER] from the five points only, not from the full rosbag or a formal report |
| 5 | Hypothetical nominal-configuration bias | ≈ **+ 15.07 %** (1024-count convention) or + 15.18 % (1023): G = (6.0 × 5.0) / (5.7012 × 4.573) = 1.1507. A configured 10.5 V would then act at ≈ 9.13 V actual and 9.9 V at ≈ 8.60 V | [DER]. **Predicted configuration-induced conversion bias if the nominal software constants are used with the characterized Sensor Nano hardware.** Not a measured error, not the accuracy of the divider or of the characterized chain, not the UT-BAT-01 or UT-BAT-02 result, not an established error of the installed V2 system |
| 6 | Outstanding production calibration | No accepted calibration of k or V<sub>ref</sub>; AVcc on the Jetson port uncharacterized; residual accuracy after applying 4.573 V not established | VO-23, VO-22; P-PWR-01, P-PWR-02 |

**UT-BAT-01 recovered measurements** [OWN]:

| DMM voltage (V) | A0 voltage (V) | ROS battery voltage (V) | Error (V) | Error (%) |
|---:|---:|---:|---:|---:|
| 9.940 | 1.743 | 10.103 | + 0.163 | + 1.64 |
| 10.330 | 1.813 | 10.508 | + 0.178 | + 1.72 |
| 10.540 | 1.849 | 10.716 | + 0.176 | + 1.67 |
| 11.130 | 1.954 | 11.326 | + 0.196 | + 1.76 |
| 12.650 | 2.219 | 12.873 | + 0.223 | + 1.76 |

**Runtime parameters of UT-BAT-01.** The bench procedure (bench plan §16.3) sets the divider ratio to
the measured resistor ratio and the ADC reference to the measured Nano 5 V rail. The recovered data
are consistent with that: ROS voltage ÷ 5.7012 exceeds the measured A0 voltage by a nearly constant
factor of 1.0166–1.0176 at all five points, which is what a conversion with 4.650 V would give if the
effective reference were ≈ 4.574 V, and DMM ÷ A0 = 5.696–5.703 matches k. The apparent runtime
parameters were therefore **k = 5.7012 and V<sub>ref</sub> = 4.650 V** [DER, consistent with the
procedure; no manifest recovered]. Issue #44 states that ≈ 4.573 V was "used in later testing"; this
probably refers to runs after UT-BAT-01, but which runs used which reference is not established by
the recovered evidence. Committed defaults (6.0 / 5.0 V) do not say which values a historical run
used.

**Assessment of the historical accuracy.** The observed over-reading (≈ + 0.19 V, ≈ + 1.7 %) is
consistent with the ratio of the measured rail to the inferred effective reference (+ 1.68 %): the
residual is explained by using the directly measured rail as the conversion reference. Against the
bench plan's provisional UT-BAT-01 criteria, the five recovered points meet the criterion near
10.5 V (0.176 V ≤ 0.20 V) but not the maximum-error (0.223 V > 0.20 V) or RMSE (0.188 V > 0.15 V)
criteria; no formal UT-BAT-01 verdict was recovered. Because 4.573 V was inferred from the same
measurements, re-evaluating those points with 4.573 V would be circular; **the residual accuracy
after applying it is not established and is not assumed to be zero.** The recovered evidence gives
no reason to redesign the divider electrically.

**UT-BAT-02 and UT-BAT-02B are different tests and are not accuracy evidence.**

| Test | What it exercised | Result | Class |
|---|---|---|---|
| UT-BAT-01 | Divider acquisition and voltage accuracy against a DMM | Five points recovered (above); no formal verdict recovered | [OWN] |
| UT-BAT-02 | Propagation of a low Sensor Nano battery reading to the V1 mission controller's `SAFE` mode | **PASS** reported by the owner, with ≈ 52.55 ms propagation latency; issue #44 records that the propagation was demonstrated. Primary record not in the repository | [OWN]; issue #44 |
| UT-BAT-02B | Exact software threshold boundary: injected 10.5000 V on the existing mission controller (no hardware) | **FAIL** at exactly 10.5000 V (strict comparison; boundary defect BLK-05), passes at 10.5001 and 10.4999 V; executed 2026-08-14 | [HIS] bench plan §18.3 |

UT-BAT-02 shows logic propagation on the V1 code path; it shows nothing about measurement accuracy
or about the V2 design. Neither UT-BAT-02 nor UT-BAT-02B implies that UT-BAT-01 passed. The
completed divider characterization is credited and need not be repeated; what remains is
characterization of the reference on the Jetson port and acceptance of a calibration (VO-23).

### 15.3 AS DESIGNED — measurement chain

**Figure SW-13 — Battery measurement chain (AS DESIGNED).** Requirements: V2-PWR-001…006.

```mermaid
flowchart LR
  BUS["VBAT_SW<br/>after fuse and master switch"] --> DIV["Divider R1, R2<br/>k = 5.7012 from measured resistances<br/>(owner-reported), not accepted calibration"]
  DIV --> ADC["Sensor Nano A0<br/>10-bit ADC, reference AVcc<br/>from Jetson USB"]
  ADC --> FW["Firmware: mean over 200 ms<br/>B record, 5 Hz, CRC"]
  FW -->|"USB serial"| DRV["sensor_nano_driver<br/>CRC, format, range,<br/>settle time, stamp"]
  DRV -->|"IF-ROS-11 raw count"| CONV["battery_monitor: conversion<br/>V = N / 1024 x Vref x k<br/>effective k, Vref from Option C+"]
  CONV --> VAL["Validity<br/>UNKNOWN, VALID, STALE,<br/>INVALID, UNAVAILABLE<br/>+ calibrated flag"]
  VAL --> POL["Power policy<br/>filter, persistence, latch"]
  VAL -->|"IF-ROS-15"| BS["/battery_state<br/>pack voltage only"]
  POL -->|"IF-ROS-16"| PS["/power/status"]
  PS --> SUP["safety_supervisor"]
  PS --> MMG["mission_manager"]
  X["Motor Nano A0: unconnected"] -.->|"path removed"| CONV
```

### 15.4 AN-06 — Battery ADC conversion and uncertainty

1. **Objective.** Define the conversion and state how well the result can be known.
2. **Equation.** V<sub>bat</sub> = (N / 1024) · V<sub>ref</sub> · k, with k = (R1 + R2)/R2.
   The existing host code divides by 1023; the difference is 0.1 % and one convention (1024, the
   converter's transfer function) is proposed for all consumers.
3. **Variables.** N mean ADC count; V<sub>ref</sub> = AVcc of the Sensor Nano [V]; k divider ratio.
4. **Inputs.** k = 5.7012 from the measured resistances (§15.2 item 1); directly measured rail
   4.650 V on the bench host (item 2); inferred effective reference ≈ 4.573 V (item 3); one count
   ≈ 25.5 mV of battery voltage with the inferred reference [APP, HW §12.2]. These are bench-host
   values; the Jetson port is uncharacterized.
5. **Status.** k and V<sub>ref</sub> are **candidate evidence, not accepted calibration** (HW §20,
   CP-04, CP-05). The committed defaults are 6.0 and 5.0 V.
6. **Assumptions.** AVcc on the Jetson port equals neither 5.0 V nor necessarily 4.650 V or the
   inferred 4.573 V; the effective reference must be characterized in place (VO-23). The directly
   measured rail and the effective conversion reference are kept as separate quantities.
7. **Numbers.**

| Case | Result | Class |
|---|---|---|
| Historical UT-BAT-01, conversion with k = 5.7012 and V<sub>ref</sub> = 4.650 V (apparent runtime values) | Observed over-reading + 0.16 to + 0.22 V, mean + 0.187 V (+ 1.7 %) | [OWN] measured; §15.2 |
| Count N = 436.0 converted with k = 5.7012, V<sub>ref</sub> = 4.573 V | 11.10 V | [DER] |
| Same count converted with the committed defaults 6.0 and 5.0 V | 12.77 V: **predicted** + 15.1 % over-reading | [DER] hypothetical (§15.2 item 5) |
| A threshold configured as 10.5 V with the committed defaults on this hardware | Would act at ≈ 9.13 V actual | [DER] hypothetical; not an observed crossing |
| A threshold configured as 9.9 V with the committed defaults on this hardware | Would act at ≈ 8.60 V actual | [DER] hypothetical; not an observed crossing |

8. **Uncertainty** [APP, HW §12.5]: ratio ± ≈ 0.6 % (assumed meter accuracy); ADC absolute
   accuracy ± 2 counts (± 0.05 V); reference variation with USB supply; ground offsets unmeasured
   (VO-22). Combined: about **± 0.15 V** if the effective reference is characterized in place,
   **up to ± 0.5 V** if it is not. The historical + 0.19 V systematic error is of the same order
   as these terms and shows how much the choice of reference value matters. Averaging reduces
   quantization and ripple, not these terms.
9. **Consequences.** (a) k and V<sub>ref</sub> are calibration parameters resolved by Option C+
   (`power.battery_divider_ratio`, `power.adc_reference_voltage`); their nominal owners in the
   registry currently point at the Motor Nano path and must be re-homed (IG-025). (b) While either
   is nominal or unaccepted, the state carries `calibrated = false`, the uncertainty reported is
   the large one, the supervisor does not treat the battery as protected (V2-PWR-003), and normal
   operational motion is not authorized (V2-PWR-013). (c) The uncertainty in force is published with
   every value and enters the thresholds (AN-07). (d) The calibration record states which reference
   quantity it holds (effective conversion reference, not rail voltage) and how it was obtained.
10. **Outstanding.** VO-23 (effective reference on the Jetson port; calibration acceptance); VO-22
    (ground offsets); an acceptance procedure for the calibration record that evaluates residual
    accuracy on data independent of the data used to derive the calibration. The divider ratio
    itself need not be re-measured unless the hardware changes.

### 15.5 Validity and what can be detected

| Validity | Condition |
|---|---|
| `UNKNOWN` | No valid record since start, or settle time not elapsed. **Initial state.** No voltage is published (NaN) |
| `VALID` | Fresh CRC-valid record; count in range; voltage plausible; rate plausible |
| `STALE` | Last valid record older than 1.0 s |
| `INVALID` | Count at 0 or 1023; voltage outside the plausible range `P-PWR-04` (provisionally 7.5–13.2 V); or an implausible step that persists |
| `UNAVAILABLE` | Driver reports `LOST`, `FAULT` or `FAULT_ROLE` |

| Fault class (HW §12.5) | Detected by | Result |
|---|---|---|
| Missing records | Freshness | `STALE` → `UNAVAILABLE` |
| CRC or framing error | Parser | Dropped; rate counted; `STALE` if sustained |
| Out-of-range count | Range check | `INVALID` |
| Implausible value or rate | Plausibility window; rate limit beyond any sag the loads can cause | `INVALID` |
| R1 feed open (reads ≈ 0 V) | Range check: a pack below the plausible minimum could not be powering the Jetson that reads it | `INVALID` |
| **Floating A0 (midpoint open)** | **Not reliably detectable**: can settle at a plausible value | Possibly `VALID` and wrong |
| **AVcc drift, ground offset, resistor change, partial-power operation** | **Not reliably detectable** | `VALID` with unknown error |

The last two rows are the limit of what software can do with this hardware (HF-10a). No requirement
or status in this design claims otherwise (V2-PWR-006). A second, independent indication exists
only indirectly: the computers browning out.

**Response to loss of battery validity (Revision 1, SR-02).** Revision 0 allowed an active mission
to continue for a 10 s grace time on an invalid battery state. That allowance is **removed**. The
initial V2 response is conservative:

| Situation | Response |
|---|---|
| Battery state not `VALID`, or not calibrated, when motion is requested | Request refused with the reason (V2-PWR-009, V2-PWR-013) |
| Validity lost during operational motion (`STALE` after the 1.0 s freshness limit; `INVALID`; `UNAVAILABLE`) | `CND-PWR-INVALID` (§23.6): the supervisor stops renewing the lease for every operational source at its next evaluation (≤ 0.1 s), so motion is inhibited when the lease expires (0.30 s). An active mission ends `ABORTED_SYSTEM_FAILURE` |
| Validity restored | Nothing resumes. A new explicit operator request is required |

The resulting response bound, from the last valid record to lease expiry, is about 1.0 + 0.1 +
0.3 ≈ **1.4 s** [DER, provisional; P-PWR-09], and about 2.4 s if the power-status topic itself
stops (IF-ROS-16 maximum age 2.0 s). An IMU re-initialization pause in the Sensor Nano (≈ 1 s with
no records, §12.4) can exceed the 1.0 s freshness limit and stop a mission; this is accepted as a
conservative nuisance stop. The freshness limit and response bound are first-pass values to be
set from characterization (SC-17), not tuned to avoid such stops by re-introducing a grace time.

### 15.6 AN-07 — Battery policy: threshold methodology

1. **Objective.** Derive thresholds that protect the pack and keep both computers above their
   input minimum, without adopting 10.5 V and 9.9 V because they are in a file.
2. **Governing relations.** With V<sub>m</sub> the measured (filtered) pack voltage and U the
   measurement uncertainty in force:

   **Critical:** V<sub>crit</sub> ≥ max( V<sub>conv,min</sub> + ΔV<sub>dist</sub> + ΔV<sub>sag</sub> ,
   3·V<sub>cell,min</sub> ) + U + ΔV<sub>stop</sub>

   **Warning:** V<sub>warn</sub> = V<sub>crit</sub> + ΔV<sub>reserve</sub>

   **Shutdown request:** V<sub>shut</sub> between the converter bound and V<sub>crit</sub>, such
   that an orderly shutdown completes before either converter input reaches its minimum.
3. **Variables.**

| Symbol | Meaning | Source | Status |
|---|---|---|---|
| V<sub>conv,min</sub> | Minimum input voltage of the Jetson carrier and of the GeeekPi converter | 9 V reported for both (HW §6.8) | [UNV] VO-17, VO-18 |
| ΔV<sub>dist</sub> | Distribution drop from battery to converter input at the highest load | ≈ 0.15–0.19 V wire only; contacts, fuse, holder and switch unknown (HW §6.8) | [DER] + [N/P]; VO-16 |
| ΔV<sub>sag</sub> | Transient drop on a load step: ΔI · (R<sub>battery</sub> + R<sub>distribution</sub>) | R<sub>battery</sub> unknown | [N/P] |
| V<sub>cell,min</sub> | Manufacturer's minimum cell voltage under load | Not recorded in the approved hardware design | [N/P] |
| U | Measurement uncertainty | ± 0.15 V or up to ± 0.5 V (AN-06) | [APP] estimate |
| ΔV<sub>stop</sub> | Voltage lost while the robot stops and the mission ends | Seconds at the mission load; small | [N/P] |
| ΔV<sub>reserve</sub> | Voltage equivalent of the energy needed to end a mission in an orderly way | Needs the pack's discharge curve under representative load | [N/P]; VO-20, VO-21 |

4. **Illustration (not approved thresholds).** With V<sub>conv,min</sub> = 9.0 V, a distribution
   allowance of 0.35 V (wire 0.19 V plus an assumed 0.16 V for contacts) and a sag allowance of
   0.10 V: the converter bound is 9.45 V. Adding U gives **9.6 V** with in-place reference
   characterization and **9.95 V** without. A cell-protection bound depends on a manufacturer
   figure that is not available; for a generic 3.0 V per cell it is 9.0 V + U and is not the
   binding term. The illustration shows two things. First, the converter input, not the cell
   minimum, is likely to bind. Second, the historical numbers 10.5 V and 9.9 V are numerically
   near such a result **only if the measurement is calibrated**. If they were applied with the
   committed nominal constants on the characterized hardware, they are **predicted** to act at
   ≈ 9.13 V and ≈ 8.60 V actual, below the reported converter minimum (hypothetical, §15.2 item 5;
   not observed). With the historical bench parameters the observed error was ≈ + 0.19 V, which
   alone is comparable to the margin between such thresholds and the converter bound.
5. **Sag and transients.** A pack recovers when load is removed, so a threshold crossing must not
   be undone by the rebound that follows stopping the motors. Evaluation therefore uses: a median
   over 5 s (25 records); persistence of 10 s for warning and 5 s for critical; a fast path that
   declares critical at once if the unfiltered value stays more than a margin below
   V<sub>crit</sub> for 1 s; and **latching**: warning and critical do not clear on rebound within
   a power cycle (`P-PWR-08`). All values [PRV].
6. **Converter inputs.** Constant-power loads draw more current as the pack voltage falls (HW
   Table 6-3: up to ≈ 8.9 A in S4 and ≈ 11.0 A in S7 at the 9.0 V analysis point, against a 12 A
   fuse). A low pack therefore also raises distribution drop and fuse stress; this argues for a
   critical threshold with margin above the converter bound, not at it.
7. **Pack-only measurement.** Cell imbalance is invisible: one cell can be below its minimum while
   the pack reads above 3·V<sub>cell,min</sub> (HF-11). A pack-level threshold cannot bound this;
   only a margin and battery maintenance outside the software can. The design publishes no cell
   values and no state of charge (V2-PWR-005).
8. **Limitations.** Every numeric input above is unverified or missing. **No threshold is proposed
   as a value.** `P-PWR-05` (warning), `P-PWR-06` (critical) and `P-PWR-07` (shutdown) remain
   unresolved parameters with this methodology and the characterization list below.
9. **Consequences.** (a) The policy refuses to run "protected" on nominal or unaccepted
   calibration. (b) **Normal battery-powered operational motion, manual driving included, requires
   an accepted calibration, valid and fresh measurements, established thresholds and the applicable
   power-system qualification in the PQR (V2-PWR-013).** Until these exist, operational motion is not
   authorized. (c) A separately authorized commissioning activity — for example the calibration
   activity itself, or a bench activity on a current-limited supply — may instead use independently
   established monitoring (an external meter, a bench supply) or operating restrictions named in its
   activity authorization (§23.10); an uncalibrated production path is never its battery protection
   input. (d) The rationale is the evidence, not the hypothetical bias: the measured historical error
   (≈ + 0.19 V) is of the order of the threshold margins; the configuration used in historical runs is
   only partly recorded; and no V2 calibration exists on the Jetson port. (e) The architecture does
   not block document approval; operational qualification is blocked until the parameters exist.
   No exhaustive power-system fault analysis is required by this design.
10. **Outstanding characterization.** VO-17, VO-18 (converter input ranges and behaviour at the
    limit); VO-16 (drops under load); VO-23 (measurement); VO-20, VO-21 (consumption, endurance,
    discharge curve); the manufacturer's discharge limits; shutdown duration of both hosts.

### 15.7 Power-management state machine

**Figure SW-14 — Power-policy state machine (AS DESIGNED).** States are evaluated only from
`VALID` measurements. Downward transitions latch. Requirements: V2-PWR-007…009, -012.

```mermaid
stateDiagram-v2
  [*] --> NO_DATA
  NO_DATA --> NORMAL: valid and above warning for the persistence time
  NO_DATA --> WARNING: valid and below warning for the persistence time
  NO_DATA --> CRITICAL: valid and below critical for the persistence time
  NORMAL --> WARNING: filtered voltage below warning, persistent
  WARNING --> CRITICAL: filtered voltage below critical, persistent
  NORMAL --> CRITICAL: fast path, deep excursion
  WARNING --> CRITICAL: fast path, deep excursion
  CRITICAL --> SHUTDOWN_REQUESTED: below shutdown threshold, or critical for the hold time
  NORMAL --> NO_DATA: validity lost
  WARNING --> WARNING: validity lost, state held
  CRITICAL --> CRITICAL: validity lost, state held
  SHUTDOWN_REQUESTED --> [*]: hosts shut down in order
  note right of WARNING
    Latched until the next power cycle.
    Operator notified. New missions refused.
  end note
  note right of CRITICAL
    Latched. Motion inhibited, mission aborted.
    Not cleared by voltage rebound.
  end note
```

| Policy state | Supervisor | Mission manager | Operator console |
|---|---|---|---|
| `NO_DATA` (validity not `VALID`) | No new authorization; lease not renewed for any operational source (`CND-PWR-INVALID`), no grace time | Active mission aborted (`ABORTED_SYSTEM_FAILURE`) | "Battery state not valid" with the reason |
| `NORMAL` (calibrated) | Battery condition satisfied | — | Voltage with uncertainty |
| `NORMAL` (uncalibrated) | Battery condition **not** satisfied for any operational motion, manual or mission (V2-PWR-013) | Missions refused | "Battery measurement not calibrated: operational motion unavailable" |
| `WARNING` | Existing authorization continues | Current mission proceeds to its normal end; new missions refused | Warning; recommendation to end and recharge |
| `CRITICAL` | Latched fault `FLT-PWR-CRITICAL`; motion inhibited | Mission aborted for safety | Alarm; shutdown recommended |
| `SHUTDOWN_REQUESTED` | `SHUTTING_DOWN` | — | Shutdown notice (§15.8) |

### 15.8 Host shutdown coordination; software shutdown is not power removal

Sequence on `SHUTDOWN_REQUESTED` or an operator shutdown request (V2-PWR-011): (1) motion
inhibited, navigation canceled; (2) mission outcome and pending records flushed to the store, with
a bounded wait; (3) the Pi is asked to stop its nodes and shut down; (4) the Jetson stops its nodes
and shuts down; (5) the console shows, before the gateway stops, that **the battery bus is still
energized**.

What this does not do:

- It does not disconnect the battery. The converters, the divider and the L298N remain connected
  and continue to draw current; an unattended pack continues to discharge.
- It does not isolate the motors (HF-20).
- It leaves the Sensor Nano unpowered with the divider energized, the partial-power condition of
  HF-10b, until the master switch is opened.
- It says nothing about a safe physical power-down order. That order, and the arrangement required
  by VO-24, are integration-planning matters. No software step is to be read as establishing it
  (V2-OPS-008).

### 15.9 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| k, V<sub>ref</sub> | Calibration registry (re-homed to the Sensor Nano path) | Requalification; accepted calibration only |
| Thresholds `P-PWR-05…07` | Power-policy file in `billiebot_safety` (proposed) | Engineering-authorized |
| Filter, persistence, plausibility, validity-loss response bound | Same file | Requalification |
| Count convention (1024) | Code constant, documented | Engineering-authorized |

### 15.10 IMPLEMENTATION GAP

IG-018 to IG-025: battery from the Motor Nano; two publishers; fabricated cell voltages; nominal
constants committed as defaults (predicted to over-read the characterized hardware); no validity
states; plausible initial values in two places; historical thresholds without an established
methodology; `SAFE` without effect; no shutdown coordination; registry owners on the wrong path.

### 15.11 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| Issue #44 and owner-recovered notes [OWN] | Divider resistances; divider behaviour at 3.000 V; measured bench-host rail 4.650 V; inferred effective reference ≈ 4.573 V; UT-BAT-01 points with ≈ + 0.19 V (+ 1.7 %) error (§15.2) | Effective reference on the Jetson port; residual accuracy after recalibration; accuracy in the robot |
| UT-BAT-02 [OWN; #44] | Low-voltage propagation to the V1 `SAFE` label (≈ 52.55 ms reported) | Measurement accuracy; anything about the proposed design |
| UT-BAT-02B [HIS, bench plan §18.3] | Exact-boundary defect of the V1 comparison (fails at 10.5000 V) | Anything about the proposed design |

Objectives SVO-PWR-001 to -012. Every objective that relies on the battery circuit under battery
power has VO-14, VO-23 and VO-24 as prerequisites.

---

## 16. Robot state estimation and TF architecture

### 16.1 Purpose and requirements

Provide a time-consistent estimate of the robot's pose and velocity and a frame tree with one
owner per transform. Requirements: V2-NAV-003, -004, -006, -007, -008; V2-MOB-013; V2-COG-016.

### 16.2 AS IMPLEMENTED

| Aspect | Finding | Evidence |
|---|---|---|
| Filter | `robot_localization` EKF, 30 Hz, planar mode, publishes `odom → base_link` | `billiebot_navigation/config/ekf.yaml` |
| Inputs | `/odom` with x, y, yaw **and** vx, vy, vyaw enabled: absolute pose and velocity from the same wheel odometry | `ekf.yaml` `odom0_config` |
| Covariance | The odometry message carries all-zero covariance | `base_bridge.py` (never set) |
| IMU | Block commented out; `use_imu` false | `ekf.yaml`; `base_driver.yaml` |
| Frames | `base_link` root of the robot model; `base_footprint` a child leaf; sensor frames from CAD | `geometry.yaml`; `billiebot.urdf.xacro` |
| Transform ownership | One publisher per transform by configuration (`publish_tf` false in the base) | Issues #4 to #6, closed |
| Simulation | The Gazebo differential-drive plugin also publishes `odom → base_link` | `gazebo_sim.xacro` |
| Localization start | AMCL sets an initial pose of (0, 0, 0) by configuration | `amcl_params.yaml` |

### 16.3 AS DESIGNED — estimator

One EKF instance. Inputs [PRO]:

| Input | Fused states | Condition |
|---|---|---|
| `/odom` (IF-ROS-06) | v<sub>x</sub>, ω<sub>z</sub>; v<sub>y</sub> = 0 as a non-holonomic constraint | Always. **Velocity only**: the filter integrates it. The driver computes velocity from count deltas and the same stamps it publishes, so integration over stamps reproduces the counted displacement |
| `/imu/data` (IF-ROS-13) | ω<sub>z</sub> only | Only after the IMU orientation is verified and accepted (VO-25) and while the gyro calibration status is adequate |

Absolute pose from wheel odometry is not fused: it adds no information beyond its own velocity,
and with zero covariance it makes the filter ill-conditioned. Absolute heading from the BNO055 is
not fused either (§16.4).

The estimator's output (IF-ROS-08, `odom → base_link`) is dead reckoning with a growing covariance.
Bounding the accumulated error is the job of localization against the map.

### 16.4 IMU use and validity

| Item | Fact or proposal | Status |
|---|---|---|
| Operating mode | BNO055 NDOF (nine-axis fusion with magnetometer), default axis map P1; no axis remap in firmware | [APP] HF-13 |
| Mounting | CAD `imu_link` at (0.1615, −0.099, 0.0256) m, yaw −π/2; physical orientation unverified | [APP] nominal; [UNV] VO-25 |
| Absolute heading | Not used. NDOF heading depends on the magnetometer, which indoors and next to two DC motors is disturbed | [PRO] |
| Angular rate | z-axis rate is the only IMU quantity proposed for fusion. It needs the sensor z axis to be the robot z axis with a known sign | [PRO], conditional |
| Orientation parameter | `frames.imu_link.rpy` exists in the calibration registry; an accepted value different from CAD would be applied to the IMU frame by the resolver, never by editing the protected description | [PRO] |
| Validity gate | `bno_ok`; gyro calibration status at its maximum; record fresh; no re-initialization in progress | [PRV] |
| Linear acceleration, magnetometer, barometer | Not used | [DEF] |

Until VO-25 is closed the system runs on wheel odometry alone, which is a required-function
configuration, not a degraded one (V2-SYS-015).

### 16.5 AN-05 — Wheel odometry integration and uncertainty

1. **Objective.** State the integration and give the estimator a defensible covariance.
2. **Equations.** Per sample: Δs<sub>R,L</sub> = Δn<sub>R,L</sub>·2πr/N; Δs = (Δs<sub>R</sub> +
   Δs<sub>L</sub>)/2; Δθ = (Δs<sub>R</sub> − Δs<sub>L</sub>)/b; midpoint update x += Δs·cos(θ +
   Δθ/2), y += Δs·sin(θ + Δθ/2), θ += Δθ (as implemented). Velocity v = Δs/Δt, ω = Δθ/Δt with Δt
   the difference of the published stamps. Proposed noise model [PRO], per wheel and sample:
   σ²<sub>w</sub> = k<sub>w</sub>²·|Δs<sub>w</sub>| + σ<sub>q</sub>². Then var(v) =
   (σ²<sub>R</sub> + σ²<sub>L</sub>)/(4Δt²) + (v·σ<sub>t</sub>/Δt)² and var(ω) = (σ²<sub>R</sub> +
   σ²<sub>L</sub>)/(b²Δt²) + (ω·σ<sub>t</sub>/Δt)².
3. **Variables.** Δn counts in one sample; Δs distance [m]; Δθ heading change [rad]; Δt sample
   interval [s]; k<sub>w</sub> slip coefficient [m<sup>½</sup>]; σ<sub>q</sub> quantization floor
   [m]; σ<sub>t</sub> time-stamp jitter of the encoder sample [s]; r, b, N as in AN-01 and AN-04.
4. **Inputs.** Count size 2π·0.034 m / 2000 = 0.1068 mm [DER, from nominal r and historical N];
   sample interval 33 ms assumed for the example (the firmware control frame, HW §8); k<sub>w</sub> **not provided**
   (`P-MOB-17`); σ<sub>t</sub> unmeasured [UNV].
5. **Status.** The integration is as implemented [IMP]; the existing covariance is all zeros
   [IMP]. The noise model is proposed. No odometry accuracy has been measured on V2 hardware.
6. **Assumptions.** The two wheel errors are independent; slip variance grows in proportion to
   distance; the quantization error of a count difference is the difference of two uniform errors
   (σ = count size / √6); time-stamp jitter is independent of the motion.
7. **Example.**

| Quantity | Value | Derivation |
|---|---|---|
| Quantization floor of a count difference | 0.044 mm | 0.1068 mm / √6 |
| Velocity floor per wheel at a 33 ms sample | 1.3 mm/s | 0.044 mm / 0.033 s |
| Floor on v; on ω | 0.9 mm/s; 6.0 mrad/s | From the two-wheel formulas |
| Time-stamp jitter of 2 ms at 0.20 m/s | ± 12 mm/s instantaneous velocity noise | 0.20 · 0.002 / 0.033; averages out, does not accumulate in position |
| k<sub>w</sub> = 0.01 m<sup>½</sup> (illustrative) | σ = 10 mm per wheel after 1 m | k<sub>w</sub>·√1 m |

8. **Limitations.** **Systematic errors are not noise.** Scale errors in r, N and b and unequal
   wheel radii (AN-04) bias the estimate in a way no covariance describes: 1.5 % in N is 15 mm
   per metre; 1 % radius mismatch is 1.85° per metre. Slip on carpet edges and thresholds, the
   caster's side forces during turns and the firmware's uncorrected wheel-speed differences
   (AN-02) are unobserved by the wheels. The 2 ms jitter and the value of k<sub>w</sub> in the
   table are illustrations, not estimates.
9. **Consequences.** (a) The driver publishes non-zero covariance from this model (V2-MOB-013).
   (b) The provisional covariance must be conservative (large) until characterized, so that
   localization is trusted over odometry. (c) Odometry discontinuities (reset, rejected samples)
   are flagged and never integrated.
10. **Outstanding.** k<sub>w</sub> by characterization on the home's floor types (SC-04);
    σ<sub>t</sub>; closed-path error after calibration of r, b, N.

### 16.6 Frame tree and ownership

**Figure SW-12 — TF tree with owners (AS DESIGNED; frames from the approved CAD baseline).**
Requirement: V2-NAV-006.

```mermaid
flowchart TB
  MAP["map"] -->|"AMCL in localization mode,<br/>SLAM Toolbox in mapping mode,<br/>never both"| ODOM["odom"]
  ODOM -->|"EKF, 30 Hz<br/>in simulation: the Gazebo plugin instead"| BL["base_link<br/>on the wheel axis, 0.034 m above the floor"]
  BL -->|"robot_state_publisher, static"| BF["base_footprint<br/>z -0.034"]
  BL -->|"static"| LF["laser_frame<br/>0.134, 0, 0.218"]
  BL -->|"static"| OK["oakd_link<br/>0.264, 0, 0.120, pitch 5 deg down"]
  OK -->|"static"| OKO["OAK-D optical frames<br/>colour, left, right"]
  BL -->|"static"| TL["thermal_link<br/>0.262, 0, 0.148, pitch 5 deg down"]
  TL -->|"static"| TLO["thermal optical frame"]
  BL -->|"static"| IL["imu_link<br/>0.1615, -0.099, 0.0256, yaw -90 deg"]
  BL -->|"static"| ML["mic_link<br/>0.097, 0, 0.1665"]
  BL -->|"robot_state_publisher from joint states"| WH["left and right wheel links<br/>y +0.155, -0.155"]
  BL -->|"static"| CA["caster link<br/>0.24, 0, -0.022"]
```

| Transform | Owner | Rule |
|---|---|---|
| `map → odom` | AMCL, or SLAM Toolbox while mapping | The two modes are mutually exclusive system configurations (§16.8) |
| `odom → base_link` | EKF | The driver never publishes it. In simulation exactly one of plugin or EKF publishes it |
| `base_link →` fixed frames | robot_state_publisher from the CAD-derived description | No `static_transform_publisher` anywhere; a calibrated sensor orientation is applied through the resolver as a description argument, not a second publisher |
| Wheel joints | robot_state_publisher from IF-ROS-07 | — |

**Protected files.** Eighteen operational files are byte-protected against the tag
`billiebot-cad-ros-baseline-v1.0.0` under the enforced `ebr-strict` mode
(`tools/validation/`). This design changes none of them and identifies where V2 implementation
would touch them; under the owner's hybrid governance decision (OQ-05, §3.4, §36.7) implementation
prefers new files and overlays, and changes a protected file only with explicit authorization.

| Tier | Files (under `billiebot_ws/src/`) |
|---|---|
| 1 (geometry; 10) | `billiebot_description/config/geometry.yaml`; `urdf/cad_macros.xacro`, `gazebo_sim.xacro`, `robot_core.xacro`, `oakd_lite.xacro`, `thermal.xacro`, `mic_array.xacro`, `lidar.xacro`; `config/legacy/noir_camera.yaml`; `billiebot_description/CMakeLists.txt` |
| 2 (operational configuration; 8) | `billiebot_base/config/base_driver.yaml`; `billiebot_navigation/config/nav2_params.yaml`; `billiebot_description/urdf/billiebot.urdf.xacro`; `urdf/imu.xacro`; `billiebot_description/launch/description.launch.py`; `billiebot_bringup/launch/14_full_bringup.launch.py`; `billiebot_bringup/launch/pi.launch.py`; `billiebot_perception/launch/perception.launch.py` |

### 16.7 AN-10 — Time-consistent transformation

1. **Objective.** Bound the error made when an observation is transformed into the map frame.
2. **Equations.** A stamp error δt at yaw rate ω produces a bearing error δφ = ω·δt and, at range
   R, a lateral position error e<sub>lat</sub> = R·ω·δt; at speed v it produces e<sub>long</sub> =
   v·δt along the path.
3. **Variables.** δt difference between the stamp used for the lookup and the true acquisition
   time [s]; ω robot yaw rate [rad/s]; v robot speed [m/s]; R range to the observed object [m].
4. **Inputs.** Body limits 0.20 m/s and 0.8 rad/s (provisional envelope, AN-03) [PRV]; detector
   period 0.20 s (§18) [nominal, unmeasured on V2]; yaw-rate limit `P-COG-07` = 0.2 rad/s [PRV];
   R = 2 m, the nominal standoff (AN-12) [PRV].
5. **Status.** The existing `dog_locator` replaces the stamp with the current time
   (`dog_locator.py` L55) and logs lookup failures at debug level only (L65–66) [IMP]. No
   acquisition-time accuracy has been measured.
6. **Assumptions.** Constant yaw rate and speed during δt; small angles; the transform buffer
   covers the acquisition time. Localization error and camera extrinsic error are separate terms
   (§16.8, AN-13) and are not included.
7. **Example.**

| Yaw rate | Stamp error | Bearing error | Lateral error at 2 m |
|---|---|---|---|
| 0.8 rad/s | 0.20 s (one detector period: the error made by stamping at publication instead of capture) | 9.2° | 0.32 m |
| 0.8 rad/s | 0.05 s | 2.3° | 0.08 m |
| 0.2 rad/s | 0.05 s | 0.6° | 0.02 m |

8. **Limitations.** The bound covers the stamp error only. The `map → odom` correction is itself
   delayed and updated at a low rate while the robot moves, which adds an error this analysis
   does not quantify. The achievable δt on the Jetson is unknown.
9. **Consequences** [PRO]. (a) Every transformation uses the **acquisition time** of the
   observation and a lookup with interpolation; extrapolation into the future is not allowed.
   (b) A lookup that fails or times out makes the map position *invalid*; the camera-frame
   observation remains valid. (c) A map position is valid only if the yaw rate at acquisition was
   below `P-COG-07` (0.2 rad/s [PRV]); above it the observation is kept with `robot_turning` set
   (V2-COG-016). (d) The transformation is done once, in the estimator, from the original
   observation; no intermediate node republishes a transformed pose with a new stamp.
10. **Outstanding.** Accuracy of the detector's acquisition time on the Jetson (§18.5); AMCL update
    latency while moving.

### 16.8 Localization validity and authority transitions

| Configuration | `map → odom` owner | Motion sources allowed | Entered by |
|---|---|---|---|
| Mapping | SLAM Toolbox | Manual only | Operator, from `MONITORING`, with a supervision session (UC-01) |
| Localization | AMCL with an identified map | Manual; navigation when localization is valid | Operator selects a map (UC-02) |
| None | — (no `map` frame) | Manual only | Default after start-up |

Switching between configurations happens only with motion inhibited and no mission. It stops one
owner before starting the other, so the transform never has two publishers.

**Localization validity** (V2-NAV-004) is the conjunction of: a map with matching identity is
loaded; the operator has supplied or confirmed the initial pose in this session; the AMCL pose is
fresh (age ≤ 2.0 s) and its covariance is inside the bounds `P-NAV-03` (provisionally σ<sub>xy</sub>
≤ 0.15 m, σ<sub>yaw</sub> ≤ 0.15 rad); the transform chain `map → base_link` resolves at the current
time; the EKF output is fresh. Covariance from AMCL is an indicator, not a guarantee: a confidently
wrong pose is possible, which is one reason initial acceptance is supervised.

### 16.9 Failure behaviour

| Failure | Behaviour |
|---|---|
| Odometry stops or is flagged discontinuous | EKF input times out; navigation source not authorizable; latched if a mission was active |
| EKF stops | No `odom → base_link`; localization invalid; navigation source inhibited |
| AMCL covariance out of bounds or pose stale | Localization invalid → navigation source inhibited; mission aborted for system failure; manual source remains available under supervision |
| Transform unavailable at an observation's time | That observation has no valid map position; presence and camera-frame values are unaffected |
| IMU invalid (when fused) | EKF continues on wheel odometry; status `DEGRADED`; not a motion fault |

### 16.10 IMPLEMENTATION GAP

IG-026 to IG-030: pose and velocity both fused from one source; zero covariance; forced initial
pose; no localization validity signal; IMU path absent in production; simulation and real
configurations share a transform that two components can publish.

### 16.11 VERIFICATION STATUS

Single ownership of each transform is demonstrated only in the development container's mock stack
[HIS]. The CAD-derived frames are verified against the CAD export by the existing offline suite
[HIS]; their agreement with the **physical** robot is not verified (VO-25, VO-28; issue #52).
Objectives: SVO-NAV-003, -004, -006, -007; SVO-MOB-013; SVO-COG-016.

---

## 17. Mapping and navigation

### 17.1 Purpose and requirements

Take the robot to operator-authorized waypoints and observation poses in a known indoor map,
avoiding the obstacles its sensors can see, with bounded recovery and explicit results.
Requirements: V2-NAV-001 to -017.

### 17.2 AS IMPLEMENTED

| Aspect | Finding | Evidence |
|---|---|---|
| Stack | Nav2 (NavFn planner, DWB controller, behaviour server with spin, back-up, wait), AMCL, map server, SLAM Toolbox (asynchronous mapping) | `billiebot_navigation/config/`, `launch/` |
| Velocity output | Controller and behaviour servers publish `/cmd_vel` directly; no smoother, no collision monitor | `nav2_params.yaml`; `navigation.launch.py` |
| Limits | 0.3 m/s; 1.0 rad/s; acceleration 2.5 m/s² and 3.2 rad/s²; minimum speeds 0 | `nav2_params.yaml` L43–50 |
| Goal tolerance | 0.25 m and 0.25 rad; stopped-velocity threshold 0.25 m/s (close to the maximum speed) | L65 |
| Costmaps | Local 3 × 3 m at 0.05 m; obstacle layer from `/scan` only; inflation 0.55 m; CAD footprint polygon with 0.01 m padding | L123–173 |
| Behaviour tree | Not set; the Nav2 default for the installed distribution applies, with its spin and back-up recoveries | no `default_nav_to_pose_bt_xml` key |
| Planner | Tolerance 0.5 m; planning through unknown space allowed | `nav2_params.yaml` |
| Start | Lifecycle managers autostart | launch files |
| Localization | Initial pose forced to the map origin | `amcl_params.yaml` |
| Waypoints | A placeholder file that no node loads (issue #9) | `config/patrol_waypoints.yaml` |
| Map | A residential map is tracked in the public repository; the owner accepts this (OQ-04) | `maps/` |
| Use | No component ever sends a navigation goal in the operational launch (issue #8) | §22.2 |

**Classification:** configured and launchable; exercised in the mock stack and in Gazebo smoke
tests [HIS]; never demonstrated on the V2 robot. Footprint-aware behaviour is an open verification
item (issue #57).

### 17.3 AS DESIGNED — overview

The Nav2, SLAM Toolbox and AMCL foundations are **retained**. The changes are at the edges:

1. **Velocity chain** (TS-14): controller and behaviours → velocity smoother (acceleration limits
   `P-MOB-14`) → collision monitor (lidar stop and slow-down zones `P-NAV-08`) → IF-ROS-01 → arbiter.
   Nothing in Nav2 publishes to the driver.
2. **One client.** The mission manager is the only navigation action client. The `goal_pose`
   topic subscription of the navigator, through which a visualization tool can inject a goal, is
   remapped to an unused name in operational profiles (V2-HMI-007).
3. **Recovery** is bounded and contains no reversing (§17.8).
4. **Envelope.** Speed and acceleration limits are generated from the motion envelope
   (V2-NAV-016).
5. **Dog keep-out** is an additional costmap source (§17.6).
6. **Composition.** The Nav2 servers run in one container process (§9.4).
7. **No autostart into motion.** Lifecycle activation of the servers is not motion authorization;
   authorization is the supervisor's lease.

### 17.4 Mapping

Operator-supervised only (V2-NAV-001): supervision session open, system mode `MANUAL`, SLAM Toolbox
owning `map → odom`, the operator driving from the console inside the manual envelope. On saving,
the map tooling writes the map, a **map identity** (operator-chosen name, creation time, SHA-256 of
the image and metadata, the CAD baseline tag and the calibration identity in force) and nothing
else. Maps are site data and belong to the site configuration layer together with their identity
(V2-DAT-020). The owner accepts residential maps in the public repository (OQ-04); whether a given
map is committed is the owner's choice, not a design requirement.

Routes are defined against a map identity: an ordered list of named waypoints (pose, optional scan
pattern, optional *permitted stop* flag) and optional operator zone labels for reports. Loading a
route validates each waypoint (§17.8).

### 17.5 Localization in a known map

AMCL with the differential motion model is retained. Start-up sequence: the operator selects a map
by identity; the map server loads it and the identity is checked; the operator supplies the initial
pose on the console's map view (or confirms a proposed one); AMCL converges; localization validity
(§16.8) becomes true. No pose is assumed (V2-NAV-003). Re-localization after a validity loss
requires the operator.

### 17.6 Costmaps, footprint and obstacle sources

| Item | Design | Status |
|---|---|---|
| Footprint | The ten-point CAD polygon of `geometry.yaml` (x from −0.040 to 0.281 m, y ± 0.168 m; circumscribed radius 0.311 m about `base_link`); padding as approved. One owner (V2-NAV-008) | [APP] retained |
| Static layer | The identified map | Retained |
| Obstacle layer, lidar | `/scan`, marking and clearing | Retained. Sees only what intersects the plane 0.252 m above the floor |
| Dog keep-out | IF-ROS-29: a disc of radius `P-NAV-05` (0.5 m [PRV]) around the valid, fresh dog map position, in a costmap mechanism whose content is **replaced** on each update (see below) | [PRO] new |
| Obstacle layer, depth | IF-ROS-30, conditional (TS-10 c) | [PRO], not part of the baseline |
| Inflation | Retained value 0.55 m pending characterization | [IMP] → [PRV] |
| Planning through unknown space | Disabled for missions on a known map | [PRO] |

**Keep-out lifecycle (Revision 1, SR-07).** The keep-out exists only while the dog's position is
valid and fresh. `dog_keepout_source` publishes the disc at 2 Hz and, when the position becomes
invalid or older than the persistence time (`P-NAV-05`, 5 s [PRV]), publishes an **explicit empty
keep-out**; it also publishes an empty keep-out at start. The costmap mechanism must replace its
content with each update. A plain Nav2 obstacle layer fed with points does **not** do this by
itself: cells it marks remain until they are cleared by ray tracing or a costmap reset, so the
expiry of an input observation is not assumed to remove them. The proposed first-pass mechanism is
a layer that is rebuilt from the latest message — for example Nav2's keep-out costmap filter driven
by a small mask that `dog_keepout_source` republishes, or an equivalent layer — whose removal of the
keep-out at expiry is to be shown in simulation (SVO-NAV-013). When the dog is lost, the keep-out is
removed and the planner again knows nothing about her. It is a path-planning courtesy, not
protection.

### 17.7 AN-11 — Small-animal obstacle coverage

1. **Objective.** Establish, from the approved geometry, where the robot can and cannot sense an
   object lower than its lidar plane, such as a small or lying dog, and what follows for turning,
   reversing and recovery.
2. **Inputs** [APP, `geometry.yaml`; sensor fields of view from the description comments and
   `hardware/geometry/sensor_visibility.yaml`]:

| Quantity | Value |
|---|---|
| `base_link` height above the floor | 0.034 m |
| Lidar plane | `laser_frame` z 0.218 m ⇒ **0.252 m above the floor**; lidar at x = 0.134 m; minimum range 0.15 m |
| Robot extent | x −0.040…0.281 m; y ± 0.168 m; overall height 0.2605 m; circumscribed radius 0.311 m |
| OAK-D | x = 0.264 m; 0.154 m above the floor; pitched 5° down; stereo baseline 75 mm |
| Stereo field of view | 73° horizontal; 58° vertical for the full sensor. At the configured 400-line mode the vertical field is ≈ 49.6° [DER: 2·atan(400/480 · tan 29°)] |
| Detector field of view | ≈ 39° × 39° [DER, §18.6] |

3. **Geometry** [DER].

| Result | Value | Derivation |
|---|---|---|
| Lowest depth ray | 29.8° below horizontal | 5° + 49.6°/2 |
| Nearest floor point visible to depth | 0.269 m ahead of the camera = **0.25 m ahead of the bumper** | 0.154 / tan 29.8°; bumper at x = 0.281 |
| Minimum measurable depth | ≈ 0.34 m from the camera = **0.32 m ahead of the bumper** | f·B / 95 with f ≈ 432 px (640-px width, 73°) and B = 0.075 m; 95 is the default disparity search range, assumed since the source sets no extended-disparity option |
| Forward corridor width covered at the minimum depth | ± 0.25 m (robot half-width 0.168 m) | 0.34 · tan 36.5° |
| Lidar minimum-range circle | Inside the footprint except for ≈ 3 mm at the front | Circle of 0.15 m about x = 0.134 |

4. **Coverage by region** for an object lower than 0.252 m.

**Figure SW-22 — Sensor coverage and blind regions (AS DESIGNED analysis; geometry from the
approved CAD baseline).** Side view and plan view, to scale.

![Figure SW-22 — Sensor coverage and blind regions](figures/software_v2/sw22_sensor_coverage.svg)

| Region | Lidar | Stereo depth | Dog detector | Result |
|---|---|---|---|---|
| A. Ahead, beyond 0.32 m from the bumper, within ± 36.5° | No | Possible, as a **conditional** source that does not exist today | Class *dog* only, within ± 19.5°, when the detector fires | Not covered in the baseline design |
| B. Ahead, 0 to 0.32 m from the bumper | No | No (below minimum depth; floor not in view before 0.25 m) | Partly in view but too close for position | **Blind** |
| C. Both sides | No | No | No | **Blind** |
| D. Behind | No | No | No | **Blind** |
| E. Any object that reaches 0.252 m, all around | Yes (thin objects such as legs give few returns) | — | — | Covered by the costmaps |

5. **Swept volume.**

| Manoeuvre | Swept region not otherwise occupied | Sensing of low objects there |
|---|---|---|
| Straight ahead | The 0.336 m wide corridor | None in the baseline; region A if the conditional source existed; never region B |
| Rotation in place | A disc of radius 0.311 m about the wheel-axis centre: about 0.30 m² against a footprint of about 0.10 m², so roughly **0.2 m² swept by the front corners through regions B and C** | None |
| Arc | The outer front corner swings outward beyond the corridor | None |
| Reversing | The area behind the wheel axis (the body extends only 0.04 m behind it) | None; the lidar still sees objects of 0.252 m or more |
| Nav2 default recovery | Spin of about 90° and back-up of about 0.3 m | None |

6. **Billie's approximate dimensions** [OWN; OQ-01 resolved, §3.4; `P-ENV-01` to `-05`]. These are
   approximate owner measurements, not qualified maximum dimensions and not obstacle-detection
   evidence; more accurate values may replace them.

| Quantity | Owner measurement | SI | Relation to the sensing geometry [DER] |
|---|---|---|---|
| Standing height to back, H<sub>standing</sub> | 10 in | ≈ 254 mm | ≈ 2 mm above the nominal lidar plane (≈ 252 mm). The difference is insignificant against posture, measurement, floor and mounting variation: standing Billie **may or may not** intersect the plane, and the design assumes she does not. Her legs may give sparse returns |
| Lying height, H<sub>lying</sub> | ≈ 5 in | ≈ 127 mm | ≈ 125 mm below the plane: a lying Billie is **invisible to the lidar** everywhere. She is visible to depth and the detector only in region A |
| Body length, L<sub>body</sub> | 16 in | ≈ 406 mm | Longer than the robot's footprint length (0.321 m) |
| Body width, W<sub>body</sub> | ≈ 6 in | ≈ 152 mm | — |
| Nose-to-tail, L<sub>total</sub> | ≈ 24 in | ≈ 610 mm | Half-extent ≈ 0.305 m. The 0.5 m keep-out radius (`P-NAV-05`) about her estimated position leaves ≈ 0.2 m beyond half her length, before position uncertainty (AN-13); the 0.6 m proximity radius (`P-NAV-06`) is measured from the footprint. Neither is a qualified clearance |

   For a dog lying next to the robot, her plan-view area (≈ 0.41–0.61 m by ≈ 0.15 m) is larger than
   the ≈ 0.2 m² swept by the front corners during an in-place rotation, so a rotation can reach her
   from regions B and C, where nothing senses her.
7. **Conclusions.** (a) Neither the lidar, nor depth, nor semantic detection establishes collision
   protection for a small animal. (b) The robot must not be described or operated as if it did
   (V2-NAV-013).
8. **Operating restrictions carried into the design** (all [PRO]; none makes the hazard go away):

| # | Restriction | Realized by |
|---|---|---|
| R-1 | Supervised operation only, with the owner physically nearby | V2-SYS-009; AS-02 |
| R-2 | Low speed envelope; lower still near a valid dog position | `P-MOB-11`, `P-MOB-12`; V2-SAF-016 |
| R-3 | **No autonomous reversing**: the back-up behaviour is not loaded; the controller's minimum forward speed is zero, not negative | V2-NAV-009 |
| R-4 | **Dog-proximity inhibit**: zero commanded motion while a valid dog position is within `P-NAV-06` (0.6 m [PRV]) of the footprint; held after the dog is lost at close range, and across the end of a mission, until valid observations show her beyond the release distance or the operator confirms the area clear (§22.6) | V2-MSN-010; V2-SAF-016; §22.6 |
| R-5 | In-place scan rotations only at waypoints validated for clearance of at least the circumscribed radius plus margin (`P-NAV-07`), and never during a proximity inhibit | V2-NAV-014 |
| R-6 | Keep-out disc around a valid dog position | §17.6 |
| R-7 | **Billie is not exposed to an unqualified motion system**: initial powered navigation and characterization take place without her free in the operating area. The environmental restrictions of the physical qualification record (§23.9) state when operation with her present is permitted; this analysis does not establish that navigation around a freely moving small animal is qualified | V2-SAF-022; PQR |

9. **Residual risk.** A low object that was never detected, in regions B, C or D, can be contacted
   during any manoeuvre. The mitigations are low kinetic energy (2.6 kg at 0.2 m/s), supervision,
   and the software stop, none of which is a qualified protective measure.
10. **Outstanding verification.** Minimum obstacle height and range at which the lidar and the
    depth source respond, including whether standing Billie intersects the lidar plane; the actual
    minimum depth and vertical field of the configured stereo mode; contact forces at the envelope
    speeds; more accurate dimensions if the owner provides them. Whether the conditional depth
    source is needed is decided after this characterization (SVO-NAV-013). More sophisticated
    analysis — dynamic animal tracking, uncertainty-aware swept volumes, an expanded obstacle
    detection architecture — is deliberately deferred (DFR-03) and is not a precondition of the
    first-pass design; deferring it does not qualify navigation near a freely moving animal.

### 17.8 Goals, action lifecycle, recovery and failure detection

| Topic | Design |
|---|---|
| Goal semantics | Pose in `map` of an identified map; tolerances `P-NAV-01`; issued only by the mission manager, only while the supervisor has authorized the navigation source |
| Waypoint validation at load | In known free space; footprint cost below the inscribed threshold; clearance `P-NAV-07` when a rotation scan is configured; reachable from the previous waypoint by the planner on the static map |
| Lifecycle | Send → accepted or rejected → feedback (distance remaining, recoveries) → result. The mission manager stores the goal identifier and ignores results of other identifiers (V2-MSN-013) |
| Success | Result *succeeded* **and** measured pose within tolerance of the goal at result time (V2-NAV-011). The existing approach server ignores the result status and reports a distance computed from the goal, not measured |
| Cancellation | The mission's motion authority is revoked **first** (the navigation-source lease is released, §22.10); in parallel the goal is cancelled, the result or a time-out is awaited and stop confirmation is evaluated from IF-ROS-05. A cancel time-out never extends motion authority. Authorization loss acts independently of the mission manager: the arbiter stops passing the command at once |
| Replanning | Nav2 replans the path to the *same* goal; the mission manager never changes the waypoint order (V2-MSN-018) |
| Recovery | A BillieBot navigator tree derived from the Nav2 default, with: costmap clearing and wait retained; **back-up removed**; **spin removed** from recovery (rotation scans are a mission behaviour with their own guards); retries limited to `P-NAV-02` (2 [PRV]) |
| Per-leg budget | Time limit `P-MSN-06`; on expiry the goal is canceled and the leg fails |
| Inaccessible waypoint | After the bounded attempts the waypoint is **skipped**, recorded with the reason, and the mission continues; the outcome lists skipped waypoints (V2-NAV-015). Consecutive failures above a limit end the mission as *aborted, navigation* |
| Failure detection | Result status; no-progress (Nav2 progress checker); per-leg budget; goal preemption by a foreign goal (detected by identifier mismatch → mission aborted); loss of localization, lidar or authorization (from the supervisor) |
| Safe termination | Every termination path ends with a confirmed stop (§22.9) |

### 17.9 Speed and acceleration limits

The navigation limits are generated values, not hand-edited ones: controller maximum speeds and
accelerations equal the active envelope's body limits; the smoother's limits equal `P-MOB-14`; the
controller's minimum commanded speeds are set above the firmware's minimum effective target
(AN-02) so that the controller does not issue commands that cannot be executed. The arbiter still
clamps and scales, because the envelope can change (near-dog) faster than Nav2 is reconfigured.
The existing limits are **not qualified** (EBR-F10) and, at their corner, exceed the illustrated
wheel capability (AN-03).

### 17.10 Prerequisites and degraded behaviour

| Condition | Navigation source |
|---|---|
| Localization invalid | Not authorizable |
| `/scan` older than 0.5 s, or costmaps not current | Inhibited (V2-NAV-012) |
| Dog awareness lost (detector unavailable, or dog state older than 1.0 s) during a mission | Inhibited; mission ends (V2-SAF-020). The robot does not navigate without the one sensor that can see the dog |
| Pi link lost | Active mission ends in an orderly way (`CND-PI-LINK`, V2-SAF-021); no new mission until the link returns |
| Nav2 server failure | Goal lost → leg failed → mission aborted for system failure |

### 17.11 IMPLEMENTATION GAP

IG-031 to IG-040 and IG-070: velocity output direct to the base; no smoother or collision monitor; limits
unqualified and inconsistent with the wheels; default recovery with spin and back-up; forced
initial pose; no map identity; no route loader or validation; planning through unknown space;
visualization goal path open; autostart without readiness contract. (The tracked residential map,
IG-070, is accepted by the owner, OQ-04.)

### 17.12 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| Gazebo smoke tests `SIM-01…09` (`tools/onshape/sim/`) [HIS] | The description loads, the simulated robot moves and Nav2 starts in simulation | Navigation performance, real sensor behaviour, footprint-aware control on the robot (issue #57) |
| Mock-stack checks [HIS] | Topics and services are present | Behaviour |
| AN-11 (this document) | Blind regions by geometry | Actual detection performance |

Objectives SVO-NAV-001 to -017.

---

## 18. RGB-D perception

### 18.1 Purpose and requirements

Detect the generic class *dog* in the colour image and, when the stereo depth supports it, give the
detection a position with stated validity and uncertainty. The node reports observations; it does
not decide that a dog is present (V2-PER-009). Requirements: V2-PER-001 to -009; V2-IF-002, -003.

The existing OAK-D Lite and YOLOv8n implementation is used as the candidate foundation
[Prompt 3 §12.6]. The on-camera network, the pipeline structure and the fail-loud start-up are
retained; the output contract is replaced.

### 18.2 AS IMPLEMENTED

`billiebot_ws/src/billiebot_perception/billiebot_perception/oakd_dog_detector.py` and
`dog_locator.py`; configuration `billiebot_perception/config/perception.yaml`.

| Aspect | Finding | Evidence |
|---|---|---|
| Pipeline | Colour camera at 1080p with a 416 × 416 preview; two mono cameras at 400 lines; stereo depth with the high-density preset, aligned to the colour camera; on-camera `YoloSpatialDetectionNetwork` with 80 classes | `oakd_dog_detector.py` L118–170 |
| Preview geometry | No aspect-ratio option is set, so the square preview is a centre crop of the 16:9 image | L118–124 |
| Depth options | No explicit left-right check, sub-pixel, extended-disparity or median setting; depth limits 100–5000 mm; bounding-box scale factor 0.5 for the depth region | L127–170 |
| Class filter | Label 16 (COCO *dog*) and a confidence threshold of 0.5 | L236–241; `perception.yaml` |
| Output | One `DogDetection3D` message **per detection** on `/dog/detections_3d`; `/dog/found` (`Bool`) every cycle | L245–260 |
| Time stamp | The node's clock at publication, not the image capture time | L245 |
| Coordinates | The device's spatial coordinates divided by 1000 and copied to x, y, z with frame `oakd_link_optical`. The device convention has y upward and the ROS optical convention has y downward; no conversion is present [UNV: to be confirmed against the SDK and by test] | L251–253 |
| Depth validity | None. A detection with no valid depth is published with coordinates (0, 0, 0), i.e. as a position at the camera | L251–253 |
| Device read | A blocking queue read inside the timer callback | L223 |
| Start-up failure | The process exits with an error (earlier corrective action) | — |
| Mock | A parameter of the operational node fabricates detections at about 2 m in 70 % of cycles on the same topics | L312–337 |
| Model | Path is an absolute personal home path; the model file is not in the repository; no hash or identity is reported | `perception.yaml` L6 (IG-072) |
| Dependencies | `depthai` is imported and not declared in the package manifest | `package.xml` |
| Map transformation | `dog_locator` transforms to `map`, **replaces the stamp with the current time**, sets identity orientation, has no validity or covariance, logs transform failures at debug level only, and is a second publisher of `/dog/found` (true only) | `dog_locator.py` L50–66 |

**Classification:** implemented; exercised on the bench host with the camera off the robot [HIS].

### 18.3 AS DESIGNED — pipeline

**Figure SW-21 — RGB-D perception pipeline (AS DESIGNED).** Requirements: V2-PER-001…008.

```mermaid
flowchart LR
  subgraph CAM["OAK-D Lite, on camera"]
    RGB["Colour camera<br/>1080p, 416 x 416 centre crop"] --> NN["YOLOv8n<br/>80 classes"]
    ML["Left mono 400 lines"] --> ST["Stereo depth<br/>aligned to colour"]
    MR["Right mono 400 lines"] --> ST
    NN --> SP["Spatial stage<br/>depth statistics in the<br/>central box region"]
    ST --> SP
  end
  SP -->|"USB 3: detections, capture time,<br/>frame sequence"| RD["Reader thread<br/>blocking read with timeout"]
  RD --> CL["Class filter: dog<br/>score threshold"]
  CL --> DV{"Depth valid?<br/>pixel count, range,<br/>spread"}
  DV -->|"yes"| PV["Position in colour optical frame<br/>axis conversion, uncertainty from range"]
  DV -->|"no"| PN["Position invalid with reason<br/>detection kept"]
  PV --> AR["Frame message<br/>all detections, empty frames included"]
  PN --> AR
  AR -->|"IF-ROS-31, stamp = capture time"| EST["dog_state_estimator"]
  RD --> HL["Health: frame rate, gaps,<br/>latency, device state"]
  HL -->|"IF-ROS-23"| SUPV["safety_supervisor"]
```

The node is stateless from frame to frame: no tracking, no smoothing, no presence flag, no map
transformation. Tracking and transformation belong to the estimator (§21), which keeps one place
for validity and age and makes the detector replayable frame by frame. An on-camera tracker was
considered and not adopted, because its state would be invisible to replay tests and to the
validity rules.

### 18.4 Generic detection, model identity and message semantics

| Item | Design | Status |
|---|---|---|
| Detected class | COCO class index 16, *dog*. The detector does not distinguish individual animals; the single-dog assumption is applied downstream and recorded there (V2-SYS-005) | [APP] V2D-MD-03 |
| Model identity | Name, SHA-256 of the model file, input size, class-map identity, score threshold, SDK version and device firmware version, reported in node status and runtime identity. The model file is a deployment asset with a hash in the profile manifest (V2-DEP-003); no personal path | [PRO] |
| Message unit | One `DogDetectionArray` **per processed frame**, including frames with no detection, so that "no detection in a valid frame" is distinguishable from "no frame" | [PRO] V2-PER-006 |
| Selection | None. All detections above threshold are published; the detector does not choose "the" dog | [PRO] |
| Bounding box | Normalized corners in the network input image (the centre crop). Truncation flags are set when a box edge lies within 2 % of the image border. The effective field of view is reported so that consumers can convert to bearings | [PRO] |
| Score | The network's raw score, labelled as such. Not a probability (V2-COG-010) | [PRO] |
| Presence | Not published. `/dog/found` is retired | [PRO] V2-PER-009 |

A valid detection without a valid position is a valid detection (V2-PER-004): the estimator may
assert presence from it and will mark the position dimensions invalid.

### 18.5 Acquisition time and latency

| Time | Definition | Use |
|---|---|---|
| Acquisition time | The camera's capture time of the colour frame that the network processed, as delivered by the SDK synchronized to the host's monotonic clock, converted once to ROS time | Header stamp of IF-ROS-31; all age and transform computations |
| Receipt time | Host time when the reader thread obtained the result | Latency measurement only |
| Publication time | Host time of publication | Latency measurement only |

The message carries the acquisition time in its header and the measured pipeline latency (receipt
minus acquisition) as a separate field (V2-PER-002). Nothing downstream replaces the stamp
(V2-IF-002). The availability and accuracy of the synchronized capture time in the installed SDK
version, and the pipeline latency on the Jetson, are unmeasured [UNV]. The consequence of stamping
at publication instead of capture is quantified in AN-10: one detector period at 0.8 rad/s is a
9° bearing error.

Rate: 5 Hz [HIS: 4.97 Hz mean on the bench host, sensor bench report §3.3]. The staleness limit
for presence is 0.6 s, three frame periods (`P-COG-02`).

### 18.6 AN-13 — RGB-D localization: field of view, depth validity and spatial uncertainty

1. **Objective.** Establish where a dog can be seen whole, where its position can be measured, and
   with what uncertainty.
2. **Governing equations.**
   Depth from disparity: Z = f·B / d. Depth change per disparity step: ΔZ ≈ Z² / (f·B).
   Depth standard deviation: σ<sub>Z</sub> ≈ (Z² / (f·B)) · σ<sub>d</sub>.
   Lateral position: X = Z · tan β, with β the bearing of the box centre;
   σ<sub>X</sub>² ≈ (tan β · σ<sub>Z</sub>)² + (Z · σ<sub>β</sub>)².
   Whole-body visibility for a dog of height h and length L at ground distance D, camera height
   h<sub>c</sub>, upper and lower ray angles α<sub>u</sub>, α<sub>l</sub> relative to horizontal, and
   horizontal half-angle γ: D ≥ (h − h<sub>c</sub>) / tan α<sub>u</sub>; D ≥ h<sub>c</sub> / tan α<sub>l</sub>;
   D ≥ L / (2 tan γ) for a side-on view.
3. **Variables.** f focal length [px] at the depth resolution; B baseline [m]; d disparity [px];
   σ<sub>d</sub> disparity error [px]; σ<sub>β</sub> bearing error [rad].
4. **Inputs.**

| Input | Value | Source and status |
|---|---|---|
| Stereo field of view, baseline | 73° horizontal; 75 mm | Description data [APP nominal] |
| Depth image width | 640 px (400-line mode) | Source [IMP] |
| ⇒ f; f·B | 432 px; 32.4 px·m | [DER] |
| Colour camera full field | 69° × 54° | Description data [APP nominal] |
| ⇒ Field at 1080p | 64.2° × 38.9° | [DER], assuming the 1080p output is the scaled 16:9 centre region of the 4:3 sensor [UNV] |
| ⇒ Detector field (centre crop to 1:1) | **38.9° × 38.9°**; f<sub>nn</sub> ≈ 590 px at 416 px | [DER], same assumption |
| Camera height, pitch | 0.154 m above the floor; 5° down | CAD [APP nominal]; physical mounting [UNV] VO-28 |
| ⇒ Detector rays | α<sub>u</sub> = 14.4° above, α<sub>l</sub> = 24.4° below horizontal | [DER] |
| Disparity error σ<sub>d</sub> | **Not provided.** Integer-disparity quantization alone is 0.29 px; 0.5 px is used as an illustration | [N/P]; illustration [PRV] |
| Dog dimensions | Billie, approximate: standing height to back 0.254 m; lying height 0.127 m; body length 0.406 m; nose-to-tail 0.610 m (`P-ENV-01` to `-05`) | [OWN] OQ-01; not qualified maximum dimensions |

5. **Status of the disparity resolution.** The source enables no sub-pixel mode. Whether the preset
   enables it in the installed SDK version is unverified. Two historical records bear on it and
   point in different directions, for different pipelines: in the dog-detection smoke test the same
   depth value 1.793 m was reported for four of five listed detections, which is what a quantized
   depth level looks like (disparity 18 at f·B ≈ 32.3 px·m gives 1.79 m) [HIS, DT-OAK-01]; in the
   flat-target test, run through a separate bench acquisition pipeline at 1.49 m, the robust
   standard deviation was 0.012 m, finer than the 0.069 m integer step at that range [HIS,
   UT-OAK-02]. The design therefore treats the integer step as the conservative case for the
   detector pipeline and requires characterization.
6. **Assumptions.** Rectified pinhole model; target surface large enough to fill the depth region;
   the depth statistic is taken over target pixels (see contamination below).
7. **Representative numbers** [DER].

| Range Z | Integer step ΔZ | σ<sub>Z</sub> at σ<sub>d</sub> = 0.5 px | Box height of a 0.5 m tall target | Lateral error from a 5 px (0.5°) box-centre error |
|---|---|---|---|---|
| 1.0 m | 0.03 m | 0.02 m | 295 px (exceeds the view) | 0.01 m |
| 1.5 m | 0.07 m | 0.03 m | 197 px | 0.01 m |
| 2.0 m | 0.12 m | 0.06 m | 147 px | 0.02 m |
| 3.0 m | 0.28 m | 0.14 m | 98 px | 0.03 m |
| 4.0 m | 0.49 m | 0.25 m | 74 px | 0.03 m |
| 5.0 m | 0.77 m | 0.39 m | 59 px | 0.04 m |

   Position uncertainty is strongly anisotropic: beyond about 2 m the error along the line of sight
   dominates the error across it by a factor of five or more.

   Whole-body visibility (side-on view, detector field):

| Condition | Minimum ground distance |
|---|---|
| Floor contact points in view | 0.34 m |
| Top of a dog 0.35 m / 0.50 m / 0.60 m tall in view | 0.76 m / 1.35 m / 1.73 m |
| Body length 0.6 m / 0.8 m / 1.0 m inside the horizontal field | 0.85 m / 1.13 m / 1.42 m |
| **Billie (approximate)**: top of the back standing (0.254 m) in view; lying (0.127 m, below the camera) | **0.39 m**; floor-contact limit 0.34 m |
| **Billie (approximate)**: nose-to-tail 0.61 m / body 0.41 m inside the horizontal field, side-on | **0.86 m** / 0.58 m |

   Historical measurement [HIS, UT-OAK-02, bench acquisition pipeline, 1.49 m, flat target]: median
   bias −0.043 m, valid-pixel fraction 96.7 %. It does not characterize the detector pipeline, a
   furred target, or other ranges.
8. **Limitations.**
   - **Foreground and background contamination.** The depth statistic is computed over the central
     50 % of the box. For a standing dog seen from the side this region contains the body but also
     the gap under the belly and around the legs, where the depth is that of the floor or wall
     behind. For a small or distant dog the region holds few pixels. An average over the region is
     biased toward the background; a median is robust until background pixels exceed half the
     region. Which statistic the on-camera stage applies in the installed SDK version is
     unverified.
   - **Which point of the dog.** The reported position is the depth of the central box region at
     the bearing of the box centre. It is not the centre of mass, and it moves when the dog changes
     posture without moving (relevant to AN-16).
   - **Low texture and dark fur** reduce valid disparity; the effect on Billie is not characterized.
   - **Detector performance** (precision, recall, their dependence on range, pose, lighting and
     occlusion) is not characterized. The only record is a smoke test: detections in 79.3 % of
     cycles with the dog in view between about 1.6 and 2.1 m, explicitly not a recall measurement
     [HIS, DT-OAK-01].
9. **Consequences for the design.**
   (a) **Depth validity** (V2-PER-003) requires all of: a minimum number of valid depth pixels in
   the region (`P-PER-05`); the statistic within the configured range limits; a spread test (inter-
   quartile depth range below a fraction of Z) to reject mixed foreground and background; the box
   not truncated at the lower image edge when the range is short. If the on-camera stage does not
   expose these quantities per detection, the node evaluates them on the host from the aligned
   depth frame (about 0.5 MB per frame at 5 Hz over USB 3) [PRO; choice left to implementation
   after SDK confirmation].
   (b) **Invalid depth is reported as invalid** with a reason (`NO_DEPTH`, `TOO_FEW_PIXELS`,
   `OUT_OF_RANGE`, `MIXED_DEPTH`, `TRUNCATED`); coordinates are NaN, never zero (V2-IF-003).
   (c) **Uncertainty** (V2-PER-005) is published per position as σ along the line of sight from the
   model above with `P-PER-04`, and σ across it from the bearing term; both are labelled model
   values, not measurements.
   (d) **Maximum range for a valid metric position** `P-PER-07` = 3.0 m [PRV]: beyond it the
   integer step exceeds 0.28 m, comparable to the dog's own size. Detections beyond it remain valid
   detections.
   (e) **Adequate-observation band** for the mission design (AN-12): whole-body visibility sets a
   lower bound that depends on the dog's dimensions — about 0.9 m for Billie's approximate
   dimensions seen side-on nose to tail (1.1 to 1.7 m for the larger sizes tabulated); metric
   validity sets the upper bound at 3 m. The provisional observation geometry (2.0 m nominal, 1.5 m
   minimum standoff) lies inside this band.
   (f) **Axis convention** (V2-PER-007): the conversion from the device convention to the REP-103
   optical frame (x right, y down, z forward) is implemented explicitly in one function and
   verified with a target placed above and below the optical axis.
10. **Outstanding characterization.** Effective disparity resolution and depth statistic of the
    configured pipeline; depth bias and spread on a furred target versus range; valid-pixel
    fraction on Billie; detector precision and recall versus range, pose and lighting, with an
    empty-scene false-positive rate; actual detector field of view; capture-time accuracy and
    pipeline latency on the Jetson; camera mounting pose (VO-28). More accurate dimensions of
    Billie if the owner provides them.

### 18.7 Position reporting and map transformation

The detector reports positions only in the colour optical frame. The transformation to `map` is
done once, in the estimator, with the acquisition time, under the rules of AN-10 (§16.7): no
extrapolation, no stamp replacement, invalid on lookup failure or when the robot is turning faster
than `P-COG-07`. A position that is invalid or stale is never passed to the observation-pose
selector (V2-MSN-007).

### 18.8 Health, failure behaviour and physical limitations

| Condition | Node behaviour | Downstream effect |
|---|---|---|
| Device not found at start | Status `UNAVAILABLE` with reason; process exits non-zero and is restarted with back-off | RGB-D readiness false; presence `UNKNOWN`; navigation source not authorizable (V2-SAF-020) |
| No frame for 1.0 s | Status `FAULT`; pipeline restart attempted once, then `UNAVAILABLE` | as above |
| Frame rate below 3 Hz, or latency above 0.4 s | Status `DEGRADED` | Presence remains evaluable; flagged in coverage records |
| Depth stream invalid, detections valid | Detections published with invalid positions | Presence possible; no map position; no repositioning |
| USB brown-out or re-enumeration (HF-14) | Seen as device loss | as device loss |
| Mock or simulated source | Not available in this node (V2-SIM-002) | — |

Physical limitations that software does not remove: a field of view of about 39°, so that a dog
beside or behind the robot is not seen; no detection in darkness (no illuminated or infrared
camera is part of V2); the minimum depth of about 0.34 m; the limits of AN-11.

### 18.9 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Model file and identity `P-PER-02` | Profile manifest (asset with hash) | Requalification |
| Score threshold `P-PER-01` (0.5 [IMP], unqualified) | Detector parameter file | Requalification |
| Depth region scale, range limits `P-PER-03`; validity limits `P-PER-05`; uncertainty model `P-PER-04`; maximum metric range `P-PER-07` | Detector parameter file | Requalification |
| Frame rate `P-PER-06` | Detector parameter file | Restart |
| Camera pose | CAD description; a calibrated correction only through `frames.oakd_link` in the calibration registry | Requalification |

### 18.10 IMPLEMENTATION GAP

IG-041 publication-time stamps; IG-042 no depth validity, zero coordinates published as a
position, no uncertainty; IG-043 device-to-ROS axis convention not converted or verified; IG-044
one message per detection and a perception-level presence flag with two publishers; IG-045 map
transformation that refreshes the stamp and hides failures; IG-046 blocking device read, no node
status, model identity not reported, undeclared dependency; IG-047 mock detections inside the
operational node. IG-072 covers the hard-coded model path, which is a portability issue (the owner
accepts personal paths in the repository, OQ-04).

### 18.11 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| UT-OAK-01 [HIS] | Colour, depth and point-cloud streams were acquired on the bench host at about 5 Hz | Anything on the Jetson or on the robot |
| UT-OAK-02 [HIS], qualified pass | Flat-target depth at 1.49 m through the bench pipeline: bias −0.043 m | The required 2.0 m distance; the detector pipeline; furred targets |
| DT-OAK-01 [HIS], smoke only | The detection chain produced dog detections of Billie at about 1.6–2.1 m | Recall, precision, false-positive rate, range limits, depth error |
| Package unit tests [HIS] | Mocked message construction | Device behaviour |

Objectives SVO-PER-001 to -009.

---

## 19. Thermal perception

### 19.1 Purpose and requirements

Report warm regions seen by the MLX90640 as *candidates* that can corroborate a visual detection.
A thermal candidate is never a dog and never establishes that Billie has been located
(V2D-PD-02). Requirements: V2-PER-010 to -014.

### 19.2 AS IMPLEMENTED

`billiebot_ws/src/billiebot_perception/billiebot_perception/thermal_node.py`.

| Aspect | Finding | Evidence |
|---|---|---|
| Acquisition | Adafruit MLX90640 library through Blinka; device refresh 8 Hz; a blocking full-frame read in a 4 Hz timer | L53–58 |
| Parameters | `i2c_bus` and `i2c_address` are declared and never used | issue #47 |
| Start-up failure | The error is logged and the node stays alive with no timer: silent, permanent blindness | L63–68 |
| Output | `/thermal/image` (32 × 24, 32-bit float) and `/thermal/blob`, both across Wi-Fi in the operational launch | L38–39 |
| Detection | **All** pixels between 30 and 40 °C anywhere in the frame are pooled into **one** centroid; no connected regions; `is_dog_candidate` is true whenever a message is published | L112–136 |
| Thresholds | Absolute temperatures; no background model; no bad-pixel handling; no temporal filter | — |
| Time stamp | Node clock after the read | — |
| Mock | A parameter of the operational node fabricates a warm blob at the frame centre every cycle | L81–95 |
| Use | `state_fusion` infers `RESTING` from a thermal blob alone and `SLEEPING` from its mean temperature (§21.2) | `state_fusion.py` L150–171 |

**Classification:** implemented; bench-exercised off the robot [HIS].

### 19.3 AS DESIGNED — acquisition and candidate processing

**Figure SW-23 — Thermal candidate processing and association (AS DESIGNED).** The left part runs
in `thermal_camera` on the Pi; the right part is the association performed by the estimator on the
Jetson. Requirements: V2-PER-010…013; V2-COG-005.

```mermaid
flowchart LR
  subgraph PIH["thermal_camera, Pi"]
    RD["Read two sub-pages<br/>record both read times"] --> FV{"Frame valid?<br/>both sub-pages, finite values,<br/>read duration in bounds"}
    FV -->|"no"| INV["Frame invalid, reason<br/>no candidates derived"]
    FV -->|"yes"| BP["Bad-pixel mask<br/>masked pixels excluded"]
    BP --> BG["Background estimate<br/>robust frame statistic"]
    BG --> CT["Contrast image<br/>pixel minus background"]
    CT --> SEG["Threshold and<br/>connected regions"]
    SEG --> FL["Region filter<br/>area, border contact"]
    FL --> PER["Persistence over<br/>consecutive frames"]
    PER --> CA["Candidates: centroid, bearing,<br/>area, contrast, apparent temperatures"]
  end
  CA -->|"IF-ROS-32, stamp = frame mid-time"| AS
  INV -->|"IF-ROS-32, frame_valid false"| AS
  subgraph JEH["dog_state_estimator, Jetson"]
    AS{"Evaluable?<br/>clock offset, time gate,<br/>robot yaw rate, box inside<br/>thermal view, range"}
    AS -->|"no"| NE["NOT_EVALUABLE with reason"]
    AS -->|"yes"| GT{"Candidate bearing inside<br/>the detection's angular box<br/>plus margin?"}
    GT -->|"yes"| CO["CORROBORATED"]
    GT -->|"no"| NC["NOT_CORROBORATED"]
  end
```

| Stage | Design | Parameter |
|---|---|---|
| Acquisition | A full frame is two interleaved sub-pages. The node records the read time of each; the frame's acquisition time is their midpoint, with the half-spread reported as time uncertainty | `P-THM-01` |
| Frame validity | Both sub-pages read; no read error; all unmasked pixels finite and inside the sensor's plausible range; read duration inside bounds. An invalid frame is published as invalid with a reason, and no candidates are derived from it (V2-PER-010) | — |
| Bad pixels | A static mask from the device's own defect data and from characterization. Masked pixels are excluded from statistics and regions; they are not interpolated into candidates | `P-THM-07` |
| Background | A robust statistic of the unmasked frame (median). A slower per-pixel background is **not** used: the robot moves, so a per-pixel history is not a background | `P-THM-04` |
| Contrast and segmentation | Pixels whose contrast to the background exceeds a threshold; 4-connected regions; regions below a minimum area are dropped; border contact is flagged | `P-THM-02`, `-03` |
| Temporal filter | A candidate is reported as *persistent* when a region overlaps one in the previous valid frame. No smoothing of temperatures | — |
| Output | Zero or more candidates per frame, each with centroid (pixel and bearing in the thermal optical frame), area in pixels, mean and peak contrast, mean and peak apparent temperature, persistence and border flags (V2-PER-011) | — |
| Frames | Not published and not stored in operational profiles (V2-PER-014). The commissioning profile may publish them | — |

Apparent temperature is reported because it is what the sensor measures. It is the radiometric
temperature of a fur surface averaged over a pixel, under an assumed emissivity. It is not body
temperature, and no state, behaviour, emotion or medical meaning is derived from it anywhere in the
system (V2-PER-012).

### 19.4 Validity, start-up and failure behaviour

| Condition | Node behaviour |
|---|---|
| Sensor not found or initialization error | Status `UNAVAILABLE` with reason; process exits non-zero; restarted with back-off (V2-PER-013) |
| Read error or timeout | Frame published as invalid; counter; after consecutive failures status `FAULT` |
| Frame rate below bound | Status `DEGRADED` |
| Configured bus or address differs from the device found | Start-up error. The declared parameters are honoured (issue #47) |
| Mock | Not available in this node (V2-SIM-002) |

The thermal function is supporting evidence. Its loss makes the corroboration dimension
`NOT_EVALUABLE` and changes nothing else in the dog state (V2-COG-015). During a mission it is
reported as degraded monitoring, and the mission's degraded-monitoring policy decides whether the
mission continues; by default it ends (§29.3).

### 19.5 AN-14 — Thermal sensing: spatial sampling and association limits

1. **Objective.** Determine what the 32 × 24 array can resolve at the ranges of interest and how
   precisely a thermal candidate can be associated with a visual detection.
2. **Governing relations.** Pixel angular size IFOV = FOV / N. Footprint at range R: w = R · tan(IFOV).
   Pixels on a target of width W and height H: n ≈ (W / w<sub>h</sub>) · (H / w<sub>v</sub>).
   A pixel filled to a fraction φ by the target reads approximately T<sub>bg</sub> + φ · (T<sub>t</sub> −
   T<sub>bg</sub>) for small differences. Parallax between two sensors separated by s: θ<sub>p</sub> =
   atan(s / R). Image shift between sub-pages at yaw rate ω: ω · Δt<sub>sub</sub>.
3. **Inputs.**

| Input | Value | Source and status |
|---|---|---|
| Array; nominal field of view | 32 × 24; 55° × 35° | Description data [APP nominal]; the installed lens variant is not confirmed by a record [UNV] |
| ⇒ IFOV | 1.72° × 1.46° | [DER] |
| Device refresh; sub-page interval | 8 Hz; 0.125 s | [IMP] |
| Full-frame rate | 3.93 Hz | [HIS, UT-THM-01, bench host] |
| Temporal noise per pixel | ≈ 0.36–0.39 °C | [HIS, UT-THM-02] |
| Background spatial standard deviation | 0.44 °C | [HIS, UT-THM-02, one scene] |
| Vertical offset to the colour camera | 0.028 m (thermal above); 0.002 m in x; both pitched 5° down | CAD [APP nominal]; boresight not measured [UNV] |
| Dog surface temperature; dimensions | Surface temperature **not provided**; dimensions approximate (`P-ENV-01` to `-05`) | [N/P]; [OWN] |

4. **Status.** Geometry is nominal. Thermal behaviour of a furred animal in this home is not
   characterized. The only detection record used a kettle as the target [HIS, DT-THM-01].
5. **Assumptions.** A target of 0.5 m × 0.3 m is used to show scaling. Billie's approximate side-on
   extent (0.41–0.61 m long, about 0.25 m high standing, 0.13 m lying) is of the same order.
6. **Representative numbers** [DER].

| Range | Pixel footprint | Pixels on a 0.5 × 0.3 m target | Parallax to the colour camera |
|---|---|---|---|
| 1 m | 30 × 25 mm | ≈ 196 (17 × 12) | 1.6° |
| 2 m | 60 × 51 mm | ≈ 49 (8 × 6) | 0.8° |
| 3 m | 90 × 76 mm | ≈ 22 (6 × 4) | 0.5° |
| 4 m | 120 × 102 mm | ≈ 12 (4 × 3) | 0.4° |
| 5 m | 150 × 127 mm | ≈ 8 (3 × 2) | 0.3° |

   Sub-page shift while the robot turns: 0.7° (0.4 pixel) at 0.1 rad/s; 1.4° (0.8 pixel) at
   0.2 rad/s; 5.7° (3.3 pixels) at 0.8 rad/s. A frame taken while the robot turns at mission speed
   is two half-images displaced by several pixels.

   Vertical coverage: the thermal vertical field (35°) is narrower than the detector's (38.9°), so
   the top and bottom ≈ 2° of the detector image have no thermal coverage. Horizontal coverage is
   wider than the detector's.
7. **Uncertainty and false candidates.**
   - Contrast depends on the difference between fur surface temperature and the background, which
     shrinks in a warm room and on sunlit floors. A real dog can produce no candidate.
   - Warm objects that are not dogs produce candidates: people, radiators, electronics, sunlit
     surfaces, a kettle. With the existing absolute thresholds the empty-scene record shows
     candidates in 7.84 % of frames [HIS, DT-THM-01, failed].
   - Edge pixels are mixtures of target and background, so apparent size shrinks and apparent
     temperature falls with range.
   - Reference accuracy in the only temperature record was ± 1.5 °C, "characterization only"
     [HIS, UT-THM-02]; absolute accuracy is not established.
8. **Limitations.** The array cannot separate a dog from another warm body of similar angular
   size. Beyond about 3 to 4 m a dog-sized target is a handful of pixels and is not distinguishable
   from noise structure with any stated confidence.
9. **Consequences for the design.**
   (a) **Bearing-level association is sufficient** (TS-07): parallax (≤ 1.6° beyond 1 m) and the
   unmeasured boresight are of the order of one pixel; registration finer than a pixel adds
   nothing. Full projection through depth is not adopted.
   (b) **Association gate**: a candidate corroborates a detection when its centroid bearing lies
   inside the detection's angular box expanded by a margin m = one IFOV + boresight tolerance +
   parallax at the detection's range (or the worst case when the range is invalid) (`P-THM-06`),
   and the frame times differ by no more than 0.5 s.
   (c) **Evaluability** (V2-COG-005): the comparison is made only if the thermal frame is valid;
   the clock offset bound holds; the robot's yaw rate at both acquisition times is below
   0.1 rad/s; the detection's box lies inside the thermal field; and, when the range is known, it
   is no more than 3.0 m (`P-THM-05`). Otherwise the result is `NOT_EVALUABLE` with the reason.
   (d) **`NOT_CORROBORATED` is not evidence against a dog.** It never lowers presence
   (V2D-PD-01, V2-COG-005). It is recorded so that corroboration statistics can be studied.
   (e) **Background-relative contrast with connected regions** replaces absolute thresholds and
   the global centroid (V2-PER-011).
   (f) **Boresight** is a calibration parameter (`P-THM-05`, proposed registry entry
   `frames.thermal_link` already exists); until measured, the margin carries a tolerance of one
   pixel.
10. **Outstanding characterization.** Installed lens variant; boresight relative to the colour
    camera; contrast of Billie versus range and room temperature; false-candidate rate with the new
    segmentation in the home; achievable frame rate at the deployed I²C bus speed; corroboration
    rate on true detections and on visual false positives.

### 19.6 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Refresh rate, bus, address `P-THM-01`, `-08` | Thermal parameter file; bus speed is a host deployment item | Restart |
| Contrast threshold, minimum area `P-THM-02`, `-03`; background statistic `P-THM-04` | Thermal parameter file | Requalification |
| Bad-pixel mask `P-THM-07` | Per-device asset in site or calibration data | Engineering-authorized |
| Association gate and evaluability limits `P-THM-05`, `-06` | Estimator parameter file | Requalification |
| Sensor pose | CAD description; calibrated correction only through the registry | Requalification |

### 19.7 IMPLEMENTATION GAP

IG-048 global pooled centroid with absolute thresholds and an always-true candidate flag; IG-049
silent start-up failure and ignored bus parameters (issue #47); IG-050 raw frames published across
Wi-Fi in the operational launch, no frame validity, no bad-pixel handling, mock inside the
operational node; IG-051 no alignment data and no association geometry (co-occurrence only).

### 19.8 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| UT-THM-01 [HIS] | Continuous finite frames at 3.93 Hz on the bench host | The rate on the deployed Pi configuration |
| UT-THM-02 [HIS], characterization only | Temporal noise ≈ 0.4 °C; a large positive bias on a hot target with a ± 1.5 °C reference | Accuracy |
| DT-THM-01 [HIS], **failed** | The existing detector flagged 7.84 % of empty-scene frames; the positive target was a kettle | Anything about dogs or about the proposed segmentation |

Objectives SVO-PER-010 to -014; SVO-COG-005.

---

## 20. Acoustic perception

### 20.1 Purpose and requirements

Detect barking episodes and loud-noise events from the ReSpeaker XVF3800, with time bounds and
validity, without storing audio and without claiming who or what produced a sound. Requirements:
V2-PER-015 to -023.

### 20.2 AS IMPLEMENTED, and what is retained

`billiebot_ws/src/billiebot_audio/billiebot_audio/` (`audio_classifier.py`, `audio_ring_buffer.py`,
`audio_device.py`, `xvf3800_control.py`); configuration `billiebot_audio/config/audio.yaml`.

| Aspect | Finding | Evidence | Disposition |
|---|---|---|---|
| Capture | Continuous PortAudio input stream into a 3 s in-memory ring buffer; overruns counted | `audio_classifier.py` L310–341; `audio_ring_buffer.py` | **Retained** |
| Device selection | First device whose name contains a substring | `audio_device.py` | Retained, with a uniqueness check |
| Power policy | LED ring and on-board amplifier switched off, read-before-write, verified, strict at start-up | `xvf3800_control.py`; `audio.yaml` | **Retained** [APP, HW §15] |
| Model | YAMNet (TFLite), 16 kHz, 0.975 s input; class map file beside the model; no identity reported | `audio.yaml` | Retained as candidate; identity added |
| Windowing | A 2 Hz **timer** classifies the most recent 0.975 s: windows are placed by timer firing, not by sample count; overlap ≈ 48.7 % | L357–365 | **Replaced** by sample-indexed windows |
| Decision | Energy gate at −40 (relative level); then the **top-ranked class only**; event type = dog class if the top class is one of seven names, otherwise `LOUD_NOISE` | L404–449 | **Replaced** |
| Class mapping | The parents `Dog`, `Animal`, `Domestic animals, pets` are not mapped, so a bark whose top class is a parent becomes `LOUD_NOISE`; the human class `Whimper` is mapped to a dog whine | L37–45 | Replaced |
| "Loud noise" | Any non-dog top class with a score of 0.3 or more, **irrespective of level** | L449 | Replaced |
| Events | One event per positive window; stamp = publication time; no window bounds; no sequence | L455 | Replaced by episodes |
| Direction of arrival | Read over USB at publication time; reported as 0.0 on failure | L453, L562–565 | Optional, with validity |
| Status | A bench diagnostics topic published every cycle by default in production | L75, L197–200 | Commissioning only |
| Speaker | `audio.launch.py` also starts the speaker action server | `audio.launch.py` L18–32 | **Excluded** |
| Mock | Random `BARK` (15 %) and `WHINE` (5 %) per cycle from the operational node | — | Removed from the node |
| Dependencies | NumPy, sounddevice, a TFLite runtime and pyusb are imported and not declared | `package.xml` | Declared in the profile manifest |

**Classification:** implemented with a comparatively mature test suite for capture and device
control [HIS]; the classification semantics do not meet V2.

### 20.3 AS DESIGNED — processing chain

```mermaid
flowchart LR
  MIC["XVF3800<br/>16 kHz, selected channel"] --> RB["Ring buffer in memory<br/>sample counter, overrun flags"]
  RB --> WN["Window k: samples kH to kH + W<br/>W = 15600, H = 7800"]
  WN --> LV["Level: RMS and peak, relative to full scale<br/>clipping fraction"]
  WN --> CLS["YAMNet scores<br/>521 independent class scores"]
  CLS --> SC["Class-set score<br/>max over the dog-vocalization set"]
  LV --> AW["Window summary<br/>IF-ROS-34"]
  SC --> AW
  SC --> EP["Episode logic<br/>open, extend, close"]
  LV --> LN["Loud-noise logic<br/>level above rolling background"]
  EP -->|"IF-ROS-33"| OUT["dog_state_estimator, record_forwarder"]
  LN -->|"IF-ROS-33"| OUT
```

Semantic classification (what kind of sound) and loudness (how strong, relatively) are separate
branches that share only the window (V2-PER-017). Episodes are formed at the source (TS-12).

| Element | Design | Parameter |
|---|---|---|
| Window and hop | Fixed in the sample domain: window W = 15 600 samples (0.975 s, set by the model), hop H = 7 800 samples (0.4875 s), i.e. exactly 50 % overlap; 2.05 windows per second. Every sample belongs to exactly two windows | `P-AUD-01` |
| Sample time | Sample n was acquired at t₀ + n / f<sub>s</sub>, with t₀ anchored once to the host clock from the stream's capture time. Drift between the sample counter and the host clock is monitored; an overrun breaks the count, is flagged, and re-anchors t₀ | — |
| Class-set score | s<sub>voc</sub> = the maximum score over a configured set of dog-vocalization classes of the class map. YAMNet scores are independent per class, so the top-ranked class is not a decision variable. The broad parents (`Animal`, `Domestic animals, pets`) are reported as a separate context score and do not make a window positive on their own | `P-AUD-02` |
| Positive window | s<sub>voc</sub> ≥ θ<sub>on</sub>; a window that is flagged invalid (overrun) is never positive | `P-AUD-03` |
| Model identity | Model file hash, class-map file hash, class-set definition, runtime version: in node status and runtime identity | — |
| Channel | The configured channel of the two delivered. What processing each XVF3800 output channel carries (beam-formed, gain-controlled) is not characterized [UNV] | `P-AUD-08` |
| Raw audio | Held only in the ring buffer; never written to disk, never published (V2-PER-015). The commissioning profile has a separate, explicitly enabled capture mode (§24.10) | — |

### 20.4 Barking episodes and event semantics

**Figure SW-24 — Analysis windows, positive windows and episode consolidation (AS DESIGNED, with
the existing behaviour for comparison).** Requirements: V2-PER-018, -019.

![Figure SW-24 — Acoustic windows and episodes](figures/software_v2/sw24_acoustic_windows.svg)

| Rule | Definition |
|---|---|
| Open | The first positive window after no open episode. Episode start = start time of that window |
| Extend | Each further positive window while the episode is open |
| Close | No positive window for the gap time G (`P-AUD-04`, 2.0 s [PRV]). Episode end = end time of the last positive window |
| Split | An episode open longer than 60 s is emitted as consecutive parts with the same episode identifier and a part index, so that a long episode is recorded even if the process later dies |
| Count | One episode is one count, whatever the number of positive windows (V2-PER-018). The number of positive windows and of analysed windows is carried as data, never reported as a number of barks |
| Duration | End minus start. Because onset and offset are only known to lie inside the first and last positive windows, the duration has a resolution of about one window (≈ 1 s); this is stated wherever durations are reported |
| Validity | Flags per episode: contains clipped windows; contains an overrun gap; single-window episode; closed by link or process loss (`UNKNOWN_END`) |
| Attribution | Published by the acoustic monitor as `UNATTRIBUTED`. The estimator may add `CO_OCCURRENT_WITH_VISUAL_DOG` (§21.3). No value states that Billie produced the sound (V2-PER-020) |
| Events on IF-ROS-33 | `EPISODE_OPEN`, `EPISODE_UPDATE` (every 5 s), `EPISODE_CLOSE`, `LOUD_NOISE`; each carries the acquisition bounds of the audio it describes |

The V2 vocalization category is barking. Whining is not a V2 output [DEF]; the human `Whimper`
class is not part of the set.

### 20.5 AN-15 — Acoustic processing: window overlap, aggregation and relative amplitude

1. **Objective.** Show how overlapping windows relate to physical sounds, why window counts are
   not bark counts, and what a level computed from the digital signal means.
2. **Governing relations.** With window W and hop H, a sound of duration D ≤ W is *fully contained*
   in n<sub>f</sub> windows and *touched* by n<sub>t</sub> windows, where
   n<sub>f</sub> ∈ {⌊(W − D)/H⌋, ⌊(W − D)/H⌋ + 1} and n<sub>t</sub> ∈ {⌊(W + D)/H⌋, ⌊(W + D)/H⌋ + 1}.
   Relative level L = 20·log₁₀(x<sub>rms</sub> / x<sub>FS</sub>) in dB relative to digital full scale.
3. **Inputs.** W = 0.975 s (model); H = 0.5 s by timer as implemented, 0.4875 s by sample count as
   designed [IMP; PRO]; f<sub>s</sub> = 16 kHz [IMP]. Bark duration, inter-bark interval and
   Billie's vocal behaviour: **not provided** [N/P].
4. **Status.** No labelled acoustic data set exists; the formal classification test was not
   performed [HIS, DT-AUD-01 smoke only; DT-AUD-02 deferred].
5. **Assumptions.** A single bark is short compared with the window (D of a few tenths of a second
   is used only to illustrate).
6. **Representative numbers** [DER].

| Sound duration D | (W − D)/H ⇒ windows fully containing it | (W + D)/H ⇒ windows touching it |
|---|---|---|
| 0.1 s | 1.79 ⇒ 1 or 2 | 2.21 ⇒ 2 or 3 |
| 0.2 s | 1.59 ⇒ 1 or 2 | 2.41 ⇒ 2 or 3 |
| 0.3 s | 1.38 ⇒ 1 or 2 | 2.62 ⇒ 2 or 3 |
| 0.5 s | 0.97 ⇒ 0 or 1 | 3.03 ⇒ 3 or 4 |

   **A single short bark (D ≤ 0.3 s) touches two or three windows and lies wholly inside one or
   two of them. If it is detected at all, it therefore yields between one and about three positive
   windows**, depending on its position relative to the window grid and on the threshold; a bark
   can also yield none. With the sample-indexed design every sample lies in exactly two windows,
   so the overlap is exactly 50 %; the implemented timer gives ≈ 48.7 % only while the timer is on
   time. Historical confirmation: a single
   bark by Billie produced two positive windows about half a second apart, with top classes
   `Animal` (0.992) and then `Dog` (0.414) [HIS, DT-AUD-01]. Under the existing code both of those
   windows are typed `LOUD_NOISE`, because neither top class is in the dog map; and where two
   windows are typed as barks, the existing fusion rule "two bark events within 10 s" declares a
   barking state from a single bark (§21.2).

   Timer placement, as implemented: a late timer shifts the window; if consecutive firings are
   more than 0.975 s apart, the audio between them is never analysed and nothing records the gap.
7. **Uncertainty and limitations.**
   - A window count measures how the grid sampled the sound, not how many barks occurred. Two barks
     0.3 s apart and one bark can produce the same windows.
   - The score threshold has no evidential basis yet; 0.3 is the existing value [IMP → PRV].
   - Other dogs, recordings and television produce the same classes. The microphone cannot tell
     whose bark it is (V2D-PD-04).
   - **Level is relative to digital full scale after the device's own processing.** It is not
     sound pressure level: there is no acoustic calibration, and the XVF3800's gain control, if
     active on the selected channel, changes the relation between sound pressure and digital level
     over time [UNV]. The existing code labels this quantity "dB"; the design labels it "dBFS
     (relative)" everywhere and never "dB SPL" (V2-PER-017).
   - **Clipping** was observed on the bench: 0.785 % of samples in a speech recording and above the
     0.1 % criterion for impulses [HIS, UT-AUD-01, failed]. Clipped windows have distorted spectra
     and a level that is only a lower bound.
8. **Consequences for the design.**
   (a) Windows are indexed by sample count, so coverage is exact and gaps are known (V2-PER-019).
   (b) The reportable unit is the **episode** (§20.4); positive-window counts are internal data.
   (c) **Loud noise** is defined on level only (§20.6).
   (d) Each window carries the clipped-sample fraction; windows above 0.1 % are flagged, their
   level is marked as a lower bound, and episodes containing them are flagged (V2-PER-023).
   (e) Thresholds (`P-AUD-03`, `-04`, `-05`) are provisional parameters to be set from labelled
   recordings made under the commissioning capture mode.
9. **Duplicate-count prevention.** By construction, overlapping positive windows extend one
   episode. Downstream, records are keyed by the episode identifier, so a retransmitted update
   cannot create a second episode (V2-DAT-004).
10. **Outstanding characterization.** Channel content and gain-control behaviour of the installed
    XVF3800 variant (VO-27); whether gain control can be fixed; a clipping-free gain setting;
    episode detection and false-episode rates on labelled data from the home, including television
    and other dogs; a justified gap time from Billie's actual barking pattern; inference time on
    the Pi.

### 20.6 Loud-noise events and relative level

| Element | Design | Parameter |
|---|---|---|
| Background | Rolling median of window levels over the last 30 s, excluding windows already flagged loud | `P-AUD-05` |
| Loud window | Level exceeds the background by Δ (15 dB [PRV]), or the window is clipped | `P-AUD-05`, `-06` |
| Event | Contiguous loud windows (gap ≤ 1 s) form one event with start, end, peak relative level, level above background, clipping flag | — |
| Independence | Evaluated for every valid window, whatever its class scores. A loud bark is both part of a barking episode and a loud-noise event; the records reference each other by time overlap, not by merging | V2-PER-017 |
| Energy gate | The existing −40 gate that suppresses inference in quiet windows is retained as a processing economy only; it has no semantic role | `P-AUD-07` |

### 20.7 Direction of arrival

Optional metadata (V2-PER-021). When enabled, the direction reported by the device is read once per
window at the window's end, carried with a validity flag (read success, value in range, the
device's own speech-detected flag), and attached to events as *the device's estimate at that
time*. It is disabled by default in the operational profile until validated (the corresponding
bench test was deferred [HIS]). It has no path to the mission manager: waypoint order and
navigation never depend on it (V2-MSN-018).

### 20.8 Health and failure behaviour

| Condition | Behaviour |
|---|---|
| Device absent, or more than one matching device | Status `UNAVAILABLE` or start-up error; no events |
| Power policy cannot be applied or verified | Start-up failure in strict mode (retained) |
| Overrun | Affected windows invalid; open episode flagged; counter |
| Processing lag (window backlog above bound) | Status `DEGRADED`; oldest windows are still processed in order; if the backlog exceeds the ring buffer the loss is recorded as a coverage gap |
| Clipping above the limit for a sustained period | Status `DEGRADED` with reason |
| Model or class map missing or hash mismatch | Start-up failure; never a silent fallback |
| Pi–Jetson link loss | Episodes and loud-noise records continue to be produced and stored locally on the Pi; the estimator marks the acoustic dimension unavailable (V2-COG-015) |

### 20.9 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Model and class map (assets with hashes) | Profile manifest | Requalification |
| Class set `P-AUD-02`; thresholds `P-AUD-03`; gap `P-AUD-04`; loud-noise `P-AUD-05`, `-06` | Acoustic parameter file | Requalification |
| Window and hop `P-AUD-01` | Fixed by the model; hop in code | Engineering-authorized |
| Channel `P-AUD-08`; direction-of-arrival enable `P-AUD-09` | Acoustic parameter file | Restart |
| Power policy | Approved hardware design; retained configuration | Engineering-authorized |

### 20.10 IMPLEMENTATION GAP

IG-052 top-class decision and incomplete class mapping; IG-053 "loud noise" defined by class
instead of level, and an uncalibrated level labelled "dB"; IG-054 one event per positive window
with no episodes, so that overlap produces duplicates; IG-055 publication-time stamps, timer-placed
windows, direction read at publication with a zero default; IG-056 speaker server and bench topic
in the production launch, undeclared dependencies, mock in the operational node; IG-057 clipping
not detected at run time and channel and gain behaviour uncharacterized.

### 20.11 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| Package unit tests (ring buffer, device resolution, XVF3800 control, classifier logic) [HIS] | Capture infrastructure and the power-policy logic behave as coded, against mocks | Classification performance; V2 semantics |
| UT-AUD-01 [HIS], **failed** | Correct 16 kHz acquisition; clipping above the criterion for speech and impulses | A clipping-free configuration |
| DT-AUD-01 [HIS], smoke only | One bark produced dog-related classes in two consecutive windows | Recall, false-positive rate, latency |

Objectives SVO-PER-015 to -023.

---

## 21. Cognition and multimodal fusion

### 21.1 Purpose, requirements and governing non-equivalences

One node on the Jetson, `dog_state_estimator`, turns per-sensor observations into the
authoritative, multi-dimensional dog state (V2D-SA-02, V2D-PD-06). Requirements: V2-COG-001 to
-016; V2-SYS-005, -006, -014.

The following are never treated as equivalent, anywhere in the system [APP, Prompt 3 §7.3]:

| This | is not | Enforced by |
|---|---|---|
| A detection | a position | Position validity is a separate dimension (V2-PER-004) |
| A detection | motion | Motion state is separate and needs valid positions over time (V2-COG-008) |
| A warm region | a dog | Thermal never asserts presence (V2-COG-004) |
| Apparent temperature | sleep, rest, stress, emotion or a medical condition | No such state exists (V2-COG-009; V2-PER-012) |
| A bark-class score | Billie barking | Attribution values (V2-PER-020) |
| No detection | absence | `NOT_DETECTED` and `UNKNOWN`; no `ABSENT` value exists (V2-COG-006) |
| A past location | a current location | Expiry; *last known* is labelled historical (V2-COG-007) |
| A model score | a probability | Scores are reported raw, per source, never combined (V2-COG-010) |
| Co-occurrence in time | association | Thermal needs bearing consistency; acoustic attribution is named co-occurrence (V2-COG-005) |

### 21.2 AS IMPLEMENTED — and the rules that are removed

`billiebot_ws/src/billiebot_cognition/billiebot_cognition/state_fusion.py`, launched **on the Pi**
by `pi.launch.py`; configuration `billiebot_cognition/config/cognition.yaml`. The package has no
tests.

| Existing rule or behaviour | Evidence | Why it is removed | Violates |
|---|---|---|---|
| Two or more bark events within 10 s ⇒ `BARKING`, with confidence 0.5 + 0.1·n, whether or not a dog is seen | L143–145 | One bark yields two overlapping windows (AN-15); events are window counts; attribution is asserted implicitly | V2D-PD-03, -04 |
| Visual and thermal within the window, mean temperature below 33 °C and no audio ⇒ `SLEEPING`; below 36 °C ⇒ `RESTING`; otherwise `ACTIVE` | L150–164 | Infers behaviour from apparent temperature | V2D-MD-04; Prompt 3 §12.7 |
| Visual only ⇒ `ACTIVE` | L165–168 | Detection is not motion | V2D-PD-05 |
| **Thermal only ⇒ `RESTING`** (confidence 0.4) | L169–171 | A warm region alone asserts a dog and a behaviour | V2D-PD-01, -02 |
| Visual–thermal association by co-occurrence in a 10 s window | L150 | No spatial test | V2D-PD-02 |
| Confidence arithmetic across sources (averages plus constants) | L143–168 | Scores treated as combinable probabilities | Prompt 3 §12.9 |
| `stress_proxy` from bark rate; a context vector "for a future bandit" | L190–191 | Emotional inference; reward-learning scaffolding | V2D-MD-04; V2D-ED |
| One mutually exclusive enumeration (`NOT_FOUND`, `ACTIVE`, `RESTING`, `SLEEPING`, `BARKING`, `EATING`) | `DogState.msg` | A dog can be moving and barking; half the values are excluded states | Prompt 3 §12.9 |
| Evidence stamped with the local monotonic clock on **receipt**; message stamps ignored | L103–113 | Cross-host latency and staleness are invisible | V2-COG-012 |
| Last position stored on every pose and **never expired**; published with `NOT_FOUND` | L114, L213–214 | A past location presented as current | V2-COG-007 |
| Hysteresis measured from the last state change, not from how long the new candidate has persisted | L175–181 | After 3 s in one state, a single differing tick flips the state | — |
| `thermal_only_timeout_sec` declared and never read | `cognition.yaml`; L51 | Dead configuration | V2-CFG-009 |
| Authoritative state computed on the Pi from Jetson detections | `pi.launch.py` | Two Wi-Fi hops inside every mission decision (TS-01) | V2D-SA-02 |

**Classification:** implemented; exercised only in the mock stack [HIS]. None of the rules is
carried into V2.

### 21.3 AS DESIGNED — observation-level fusion

**Figure SW-25 — Multimodal observation fusion (AS DESIGNED).** Requirements: V2-COG-001…016.

```mermaid
flowchart TB
  R["IF-ROS-31 RGB-D frames<br/>Jetson clock"] --> V1["Validate: age, order,<br/>not in the future"]
  T["IF-ROS-32 thermal candidates<br/>Pi clock"] --> V2["Validate + clock offset bound"]
  A["IF-ROS-33, -34 acoustic<br/>Pi clock"] --> V3["Validate + clock offset bound"]
  O["IF-ROS-08 odometry, TF,<br/>localization validity"] --> EG["Robot motion state<br/>stationary, turning"]
  V1 --> TR["Single-target tracker<br/>TENTATIVE, CONFIRMED, COASTING, LOST"]
  TR --> PR["Presence<br/>DETECTED, NOT_DETECTED, UNKNOWN"]
  TR --> POS["Position validity<br/>camera frame, map frame"]
  EG --> POS
  POS --> MO["Motion state<br/>MOVING, STATIONARY, UNKNOWN"]
  EG --> MO
  V2 --> TC["Thermal corroboration<br/>bearing and time gate"]
  TR --> TC
  EG --> TC
  V3 --> AT["Acoustic activity<br/>and attribution"]
  PR --> AT
  PR --> ST["Dog state, IF-ROS-35<br/>independent dimensions,<br/>each with evidence time"]
  POS --> ST
  MO --> ST
  TC --> ST
  AT --> ST
  ST --> EV["Events IF-ROS-36,<br/>coverage intervals, records"]
```

The estimator is driven by RGB-D frames (5 Hz) and by a 1 Hz timer that performs expiry when no
frame arrives. Each update receives one time value ("now") and the inputs ordered by acquisition
time; no rule reads a clock. Given the same ordered inputs, time values and configuration, the
outputs are identical (V2-COG-014), which is what makes replay tests exact.

**Input validation (V2-COG-012).**

| Check | Rule | On failure |
|---|---|---|
| Age | Acquisition time no older than the source's limit (RGB-D 0.6 s; thermal 1.0 s; acoustic activity 2.0 s) | Input discarded; counted; the source's availability becomes `STALE` when nothing fresh remains |
| Future | Acquisition time no later than now + 0.1 s | Discarded; counted; repeated occurrences mark the source `TIME_INVALID` |
| Order | Acquisition time later than the last processed input of that source | Discarded; counted |
| Clock offset (Pi-origin data) | Measured Jetson–Pi offset within the bound `P-TIM-01` and the measurement itself fresh (§27) | Thermal corroboration and acoustic attribution become `NOT_EVALUABLE`; the raw Pi-side records are unaffected |
| Producer status | Node status `READY` or `DEGRADED`, data source `PHYSICAL` in physical profiles | Source `UNAVAILABLE` |

**Presence (V2-COG-003, -004, -006).** Only RGB detections feed the tracker.

| Track state | Entered when | Presence |
|---|---|---|
| none | No track | `NOT_DETECTED` if RGB-D is valid; `UNKNOWN` if it is not |
| `TENTATIVE` | A detection with no existing track | as above (not yet asserted) |
| `CONFIRMED` | Associated detections in at least 3 of the last 5 valid frames (`P-COG-01`) | `DETECTED` |
| `COASTING` | Confirmed track, no associated detection in the current frame, last detection no older than 2.0 s (`P-COG-03`) | `DETECTED`, with the age of the last detection |
| `LOST` | No associated detection for 2.0 s, or RGB-D becomes invalid for longer than that | `NOT_DETECTED` or `UNKNOWN` as above; a `DOG_LOST` event; the last valid map position becomes the *last known position* |

What the confirmation rule does and does not do [DER, illustrative]: with a per-frame detection
ratio of 0.79 (the smoke-test duty fraction, not a recall), three of five frames occur with
probability 0.93 under independence, so confirmation takes 0.4 to 1.0 s. For isolated false
detections at a per-frame rate q, three of five occur at about 10·q³ (0.1 % for q = 5 %). The rule
does **not** protect against a persistent false detection, such as an object that the network
consistently labels as a dog; those are correlated frame to frame and will be confirmed. That
limitation is carried into the residual risks and the verification objectives.

**Thermal corroboration (V2-COG-005).** Evaluated per confirmed track against the newest valid
thermal frame under the evaluability conditions and the gate of AN-14. Result:
`CORROBORATED`, `NOT_CORROBORATED` or `NOT_EVALUABLE`, with reason and evidence time. It is never an
input to presence.

**Acoustic activity and attribution (V2-PER-020).** Activity mirrors the acoustic monitor's
episode state (`NONE`, `EPISODE_ACTIVE`, `UNAVAILABLE`). When an episode closes, the estimator
emits an attribution annotation keyed by the episode identifier:

| Attribution | Condition |
|---|---|
| `UNATTRIBUTED` | Default; also whenever the comparison is not evaluable |
| `CO_OCCURRENT_WITH_VISUAL_DOG` | Presence was `DETECTED` at some time inside the episode's bounds extended by `P-COG-08` (2 s [PRV]) |
| `DIRECTION_CONSISTENT` | Reserved; not produced in V2 (needs validated direction of arrival) |

"Co-occurrent" states a fact about time. It does not say that the visible dog barked; another dog
out of view, or a television, would produce the same value. The acoustic monitor stores its
episode record on the Pi independently of this annotation, so episodes are kept when the Jetson or
the link is down.

### 21.4 State dimensions and semantics

`DogState` (IF-ROS-35; sketch in Appendix A). Each dimension has its own value, reason and
evidence time; none is derived from another dimension's absence.

| Dimension | Values | Basis |
|---|---|---|
| Observation availability | Per source (RGB-D, thermal, acoustic): `VALID`, `DEGRADED`, `STALE`, `TIME_INVALID`, `UNAVAILABLE`; plus `robot_stationary`, `robot_turning` | Producer status, input validation, odometry |
| Presence | `DETECTED`, `NOT_DETECTED`, `UNKNOWN` | Tracker; RGB-D availability |
| Identity assumption | Constant `ASSUMED_SINGLE_DOG`; flag `multiple_detections` (§21.5) | V2D-MD-03 |
| Relative position | Valid flag, reason, position in the colour optical frame, σ along and across the line of sight, evidence time | IF-ROS-31 validity |
| Map position | Valid flag, reason, position in `map`, uncertainty, evidence time | Relative position valid **and** transform at the acquisition time **and** localization valid **and** robot yaw rate below `P-COG-07` (V2-COG-016) |
| Last known position | Position in `map`, its evidence time, map identity; always labelled historical; cleared when the map changes | Last valid map position of a track |
| Motion state | `MOVING`, `STATIONARY`, `UNKNOWN`; reason; basis (`METRIC`, `IMAGE_PLANE`); time since. `STATIONARY` means *no motion above the detection threshold established over a valid observation interval*, not that the dog is motionless | AN-16 |
| Thermal corroboration | `CORROBORATED`, `NOT_CORROBORATED`, `NOT_EVALUABLE`; reason; evidence time | AN-14 |
| Acoustic activity | `NONE`, `EPISODE_ACTIVE`, `UNAVAILABLE`; `loud_noise_recent` | IF-ROS-33, -34 |
| Acoustic attribution (of the active or last episode) | `UNATTRIBUTED`, `CO_OCCURRENT_WITH_VISUAL_DOG` | §21.3 |
| Track | State, identifier, detections in window, last raw detector score | Tracker |
| Observation geometry | Range (if valid), bearing, truncation flags | For the mission manager's adequacy test (§22.6) |

A dog can be `DETECTED`, `MOVING`, thermally `NOT_EVALUABLE` and inside an active barking episode
at the same time. No value expresses sleeping, resting, eating, playing, stress or emotion
(V2-COG-009).

**Meaning of the non-informative values (V2-SYS-006).**

| Term | Meaning | Example |
|---|---|---|
| **Unknown** | The system cannot say; the capability exists but its conditions are not met | Motion state while the robot moves |
| **Not detected** | A valid sensor looked and found nothing. Not a statement that the dog is absent | Valid RGB-D frames with no dog in the 39° field |
| **Unobserved** | No valid sensing covered the interval; used for time intervals in records and reports | Robot powered off; camera unavailable |
| **Invalid** | A value was produced and failed a validity test; it is withheld | Depth with mixed foreground and background |
| **Stale** | The last valid value is older than its limit; it is no longer current | Detection older than 0.6 s |
| **Ambiguous** | Evidence is valid and admits more than one interpretation | Two simultaneous dog detections |
| **Unavailable** | The source is not operating or not reachable | Pi link down; thermal sensor absent |
| **Not evaluable** | A comparison between sources could not be made | Thermal corroboration while the robot turns |

### 21.5 Tracking, continuity and multiple detections

| Topic | Rule (deterministic; V2-COG-011) |
|---|---|
| Association | A detection continues the track if it is the nearest to the track's last position inside the gate `P-COG-04`: 1.0 m in metric position when both are valid, otherwise 15° in bearing [PRV]. No motion model is used at 5 Hz and these speeds |
| Initiation | With no track, the detection with the highest raw score starts a tentative track; ties are broken by the smaller absolute bearing |
| Multiple detections | Two or more detections in one frame whose boxes overlap by less than an intersection-over-union of 0.3 cannot be one animal. The frame sets `multiple_detections`; when this holds in 3 of 5 frames the state carries the flag, an event is emitted and records are marked. The track continues by the association rule. The mission is not altered; the operator sees the flag |
| Why not multi-target tracking | The operating assumption is one dog (AS-01). The design does not pretend to tell two dogs apart; it reports that the assumption appears violated |
| Continuity | Track identifiers increase monotonically and are never reused in a process lifetime. A new track after `LOST` is a new identifier: the estimator does not claim it is the same animal |
| Expiry | Detection age limit 0.6 s; coasting limit 2.0 s; map position age limit for repositioning decisions 2.0 s (`P-COG-02`, `-03`) |

### 21.6 AN-16 — Motion classification: position noise, filtering and ego-motion

1. **Objective.** Decide when the system can state that the dog is moving or stationary, and when
   it must say unknown.
2. **Governing relations.** Displacement over a window T: Δp = p̄(t) − p̄(t − T/2), with p̄ the
   median of the valid positions in each half-window, resolved into a radial component Δr (along
   the line of sight) and a tangential component Δt = Z·Δβ. Radial noise is governed by depth:
   σ<sub>r</sub> ≈ σ<sub>Z</sub>, with step ΔZ = Z²/(f·B) (AN-13). Tangential noise:
   σ<sub>t</sub> ≈ Z·σ<sub>β</sub>. Error injected by robot motion over the window: v·δ<sub>s</sub>·T
   along the path and Z·δθ across the line of sight, where δθ is the heading error accumulated
   over T.
3. **Inputs.** Detection rate 5 Hz [HIS]; f·B = 32.4 px·m [DER]; box-centre jitter, the dog's
   posture-induced box motion and the walking speeds of interest: **not provided** [N/P].
4. **Status.** No position time series of a dog exists in the records. All thresholds below are
   provisional.
5. **Assumptions.** Robot stationary (measured wheel speeds zero and a settling time elapsed);
   positions valid; track confirmed.
6. **Representative numbers** [DER].

| Range | Depth step ΔZ | Radial threshold θ<sub>r</sub> = max(0.15 m, 1.5·ΔZ) | Slowest radial speed detectable in T = 2 s | Tangential threshold θ<sub>t</sub> = max(0.10 m, Z · 3°) |
|---|---|---|---|---|
| 1.5 m | 0.07 m | 0.15 m | 0.15 m/s | 0.10 m |
| 2.0 m | 0.12 m | 0.19 m | 0.19 m/s | 0.10 m |
| 2.5 m | 0.19 m | 0.29 m | 0.29 m/s | 0.13 m |
| 3.0 m | 0.28 m | 0.42 m | 0.42 m/s | 0.16 m |

   (The speed column divides the threshold by T/2 = 1 s, the separation of the half-window
   medians.) With integer disparity the depth does not have Gaussian noise: near a level boundary
   it alternates between two levels one step apart. A half-window median can therefore differ by
   one full step with no motion at all, which is why the radial threshold is set above one step.

   Robot motion: at 2 m range, the firmware's uncorrected wheel-speed difference alone (AN-02,
   up to 0.042 rad/s) accumulates 0.084 rad over 2 s, a tangential error of 0.17 m, larger than
   the tangential threshold; a 50 ms stamp error at 0.8 rad/s adds 0.08 m (AN-10).
7. **Uncertainty and limitations.**
   - A dog that shifts posture, turns its head or wags moves the box centre without moving its
     body. The tangential threshold of 3° is a guess at a margin for this [PRV].
   - Slow radial movement at long range is below the threshold and is reported as stationary. The
     classification is "moving beyond the detectable threshold at this range" versus "not".
   - **Definition (Revision 1, SR-11).** `STATIONARY` means that **no motion above the applicable
     characterized detection threshold has been established over a valid observation interval**.
     It is not proof that Billie is physically motionless, and no record, report or console text
     presents it as such. `MOVING` means motion above the threshold was established; `UNKNOWN`
     means the conditions for either statement were not met.
   - Above 3 m no metric position is valid (AN-13), so no metric motion state exists.
8. **Classification rule** [PRO, thresholds PRV, `P-COG-05`].

| Output | Condition |
|---|---|
| `MOVING` | Robot stationary; track confirmed; \|Δr\| > θ<sub>r</sub> or \|Δt\| > θ<sub>t</sub> in three consecutive evaluations (0.6 s). With invalid range, a bearing change above 3° in the same way gives `MOVING` with basis `IMAGE_PLANE` |
| `STATIONARY` (no motion above threshold established) | Robot stationary; track confirmed; valid positions in at least half of the frames of the window; both components below half their thresholds continuously for 3.0 s |
| `UNKNOWN` | Anything else: robot moving or within 1.0 s of stopping; track not confirmed; too few valid positions; range beyond `P-PER-07`; between the two thresholds without a prior state |

   The two-threshold band with different persistence times is the hysteresis; the state changes
   only on persistence of the *new* condition, not on time since the last change (the defect of the
   existing rule).
9. **Consequences for the design.** (a) Motion state is produced only while the robot is
   stationary (V2-COG-008, V2D-PD-05). During navigation it is `UNKNOWN` with the reason
   `ROBOT_MOVING`. (b) Classification while moving is a conditional capability that is off by
   default (V2-SYS-015); enabling it requires validated ego-motion compensation, i.e. evidence
   that odometry and timing errors over the window are well below the thresholds. (c) Activity
   intervals in the store are built only from `MOVING` and `STATIONARY` spans; `UNKNOWN` spans are
   stored as such and reported as unknown (AN-19). (d) Observation at a standoff of about 1.5 to
   2.5 m gives the best motion sensitivity (AN-12).
10. **Outstanding characterization.** Position time series of Billie stationary (lying, sitting,
    standing, head movement) and walking, at several ranges, with the robot stationary:
    false-moving and missed-moving rates versus thresholds; the depth noise distribution of the
    detector pipeline; residual apparent motion immediately after the robot stops (settling time).

### 21.7 Validity lifecycle and expiry

**Figure SW-26 — Dog observation validity lifecycle (AS DESIGNED).** Requirements: V2-COG-003,
-006, -007.

```mermaid
stateDiagram-v2
  [*] --> NoTrack
  NoTrack --> Tentative: valid RGB detection
  Tentative --> Confirmed: 3 of last 5 valid frames
  Tentative --> NoTrack: confirmation window expired
  Confirmed --> Coasting: frame without associated detection
  Coasting --> Confirmed: associated detection
  Coasting --> Lost: no detection for 2.0 s
  Confirmed --> Lost: RGB-D invalid for 2.0 s
  Lost --> NoTrack: lost event emitted, last known position stored
  note right of NoTrack
    Presence NOT_DETECTED if RGB-D valid,
    UNKNOWN if RGB-D not valid.
    Last known position is historical only.
  end note
  note right of Confirmed
    Presence DETECTED.
    Position, motion and corroboration
    each carry their own validity.
  end note
  note right of Coasting
    Presence DETECTED with growing age.
    Map position not valid for
    repositioning after 2.0 s.
  end note
```

The last known position is retained with its evidence time for the operator and for records. It is
never published in the current-position fields, never used as a navigation goal, never used to
reorder waypoints (V2-MSN-018), and never refreshed by anything but a new valid observation.

### 21.8 Events, coverage and records

| Output | Trigger | Content |
|---|---|---|
| `DOG_DETECTED` | Track confirmed | Track identifier, evidence time, position validity, raw score |
| `DOG_LOST` | Track lost | Last evidence time, reason (no detections, sensor invalid) |
| `MOTION_CHANGED` | Motion state changes | Old and new state, basis, range |
| `MULTIPLE_DETECTIONS` | Flag set or cleared | Frame counts |
| Episode attribution | Acoustic episode closes | Episode identifier, attribution value |
| State samples | Periodically while `DETECTED` (`P-DAT-04`), and on change | The state dimensions |
| Spatial observations | Low-rate samples of valid map positions | Position, uncertainty, map identity |
| Activity intervals | Spans of constant motion state, at most 60 s each | State, start, end, basis |
| Coverage intervals | Spans of constant availability per source, and of `robot_stationary` | Source, state, start, end (V2-DAT-010) |

All are submitted through the record forwarder (§24); the estimator writes no database.

### 21.9 Failure and degraded behaviour

| Condition | Estimator behaviour |
|---|---|
| RGB-D unavailable or stale | Presence `UNKNOWN`; track lost after the limit; coverage interval closed; consumers treat dog awareness as lost (V2-SAF-020) |
| Pi link lost; thermal or acoustic node unavailable | Corresponding dimensions `UNAVAILABLE` / `NOT_EVALUABLE`; presence, position and motion unaffected (V2-COG-015) |
| Clock offset bound exceeded | Cross-host comparisons `NOT_EVALUABLE` |
| Localization invalid or transform missing | Map position invalid; relative position and presence unaffected |
| Estimator restart | All dimensions unknown, no track, no last known position; a restart event is recorded |
| Estimator stopped | IF-ROS-35 goes stale within 1.0 s; the supervisor inhibits the navigation source |

### 21.10 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Confirmation, ages, coasting `P-COG-01…03`; association gate `P-COG-04` | Estimator parameter file | Requalification |
| Motion thresholds and persistence `P-COG-05` | Estimator parameter file | Requalification |
| Robot-rate limits `P-COG-07`; co-occurrence margin `P-COG-08` | Estimator parameter file | Requalification |
| Thermal gate (shared with §19) | Estimator parameter file | Requalification |
| Clock offset bound `P-TIM-01` | Timing parameter file | Engineering-authorized |

### 21.11 IMPLEMENTATION GAP

IG-058 authoritative state on the Pi; IG-059 exclusive enumeration with excluded states, stress
proxy and context vector; IG-060 thermal-only and temperature-based behaviour rules, detection
treated as activity; IG-061 barking state from window counts; IG-062 receipt-time evidence with no
staleness, order or clock-offset handling; IG-063 unexpired position; IG-064 hysteresis on time
since change and dead configuration; IG-065 no tracking, no multiple-detection handling, no motion
classification, no tests.

### 21.12 VERIFICATION STATUS

No evidence exists for any element of the proposed estimator. The existing fusion node has no
tests and was exercised only against mock publishers [HIS]. Objectives SVO-COG-001 to -016; the
estimator's determinism makes most of them verifiable by replay of recorded or synthetic
observation sequences, with physical characterization needed for the thresholds.

---

## 22. Mission management

### 22.1 Purpose and requirements

Execute operator-requested patrol and search missions as bounded, deterministic sequences with one
recorded outcome each. The mission manager holds *mission intent*. It holds no safety authority: it
asks the supervisor for motion authorization and stops when authorization is withdrawn
(V2-MSN-017). Requirements: V2-MSN-001 to -021; V2-SYS-001, -002, -007.

Mission **types** are what the operator requests (`PATROL`, `SEARCH`). Execution **states** are
internal (Figure SW-15). The two are kept apart: no operator action sets an internal state.

### 22.2 AS IMPLEMENTED

`billiebot_ws/src/billiebot_mission/` (`mission_controller.py`, `approach_dog_server.py`,
`retreat_server.py`, `speak_server.py`, `dispense_treat_server.py`, C++ behaviour-tree nodes,
`behavior_trees/billiebot_main.xml`); configuration `config/mission.yaml`. The package has no tests.

| Component | Finding | Evidence |
|---|---|---|
| `mission_controller` modes | `IDLE`, `PATROL`, `INVESTIGATE`, `TRACK_OBSERVE`, `RETURN`, `SAFE`: a flat label with no hierarchy and no guards | L29–35 |
| Navigation | A `NavigateToPose` client is created and **never used**. No goal is ever sent; the waypoint index never advances; the failure counter never increments. `PATROL` performs no navigation | L95–97; issues #8, #9 |
| Mode changes | `/set_mode` lets any client set any mode, including leaving `SAFE`; no authority, no session, no mission identity | L123–139 |
| Detection handling | `PATROL` ↔ `TRACK_OBSERVE` follows the raw per-frame `/dog/found` flag, which has two publishers | L162–170; issue #14 |
| `SAFE` | A label. It cancels nothing and commands nothing. The `estopped` field is never updated | L64; issue #7 |
| Battery | Initialized to 12.6 V; `SAFE` below 10.5 V (historical threshold, over-reading measurement) | L65; `mission.yaml` |
| Acoustic | A bark logs "re-sort patrol towards DoA"; nothing is reordered | L115–121 |
| Behaviour tree | `billiebot_main.xml` is installed and **never loaded or ticked**. Most of its node types (`NavigateToWaypoint`, `DogDetected`, `ReorderPatrol`, `HoldPosition`, `StopMotors`, and others) have no implementation. The three C++ nodes that exist (`BatteryGuard`, `EStopGuard`, `PolicyDecision`) are built into a library that no executable loads. Its content includes acoustic patrol reordering, a stress-driven policy, approach, retreat and speech | `CMakeLists.txt`; XML |
| `approach_dog_server` | Goal = dog position minus the standoff along the **map x axis**, identity orientation, whatever the geometry; uses the latest dog pose with no age check; **ignores the navigation result status** and reports success; reports a "final distance" computed from the goal, not measured; the speed limit parameter is never applied; a cancel does not cancel the navigation goal | L85–117 |
| `retreat_server` | Publishes a timed reverse velocity directly on `/cmd_vel`, with no obstacle check and no authorization | L20, L64 |
| `speak_server`, `dispense_treat_server` | Started by `mission.launch.py` in the Jetson operational launch; excluded functions | `mission.launch.py` L18–55 |

**Evaluation** [Prompt 3 §12.10]. Neither existing mechanism is a usable foundation. The Python
controller is a mode label without navigation; the behaviour tree is an unexecuted description of
a mission that V2 excludes. One hierarchical state machine is proposed as the only orchestration
authority (TS-02; V2D-SA-05), written as an explicit transition table. Nav2 keeps its own
behaviour trees internally. The BehaviorTree.CPP dependency, the C++ nodes, the approach, retreat,
speech and dispenser servers are not part of the target (§10.4).

### 22.3 AS DESIGNED — hierarchical state machine

**Figure SW-15 — Mission state machine (AS DESIGNED).** Requirements: V2-MSN-001…021. The
`OBSERVING` state has the internal structure of Figure SW-18.

```mermaid
stateDiagram-v2
  [*] --> INITIALIZING
  INITIALIZING --> IDLE: configuration valid, interrupted mission recorded as aborted
  IDLE --> MISSION: operator request
  state MISSION {
    [*] --> VALIDATING
    VALIDATING --> AUTHORIZING: request valid
    VALIDATING --> RECORDING_OUTCOME: rejected with reason
    AUTHORIZING --> EXECUTING: supervisor grants the navigation source
    AUTHORIZING --> RECORDING_OUTCOME: refused or no answer in time
    state EXECUTING {
      [*] --> NAVIGATING
      NAVIGATING --> SCANNING: waypoint reached
      NAVIGATING --> ADVANCING: leg failed after bounded attempts, waypoint skipped
      NAVIGATING --> DETECTION_EVALUATION: detection, goal canceled, stop confirmed
      SCANNING --> DETECTION_EVALUATION: detection
      SCANNING --> ADVANCING: scan complete without detection
      DETECTION_EVALUATION --> OBSERVING: confirmed with the robot stationary
      DETECTION_EVALUATION --> NAVIGATING: not confirmed, same leg resumed
      OBSERVING --> NAVIGATING: patrol only, observation ended, context restored
      ADVANCING --> NAVIGATING: next waypoint in configured order
    }
    EXECUTING --> TERMINATING: route complete, search observation ended, budget, cancel or abort
    TERMINATING --> STOPPING: authority released first, then any active goal canceled
    STOPPING --> RECORDING_OUTCOME: zero measured motion confirmed, or stop timeout
  }
  MISSION --> IDLE: outcome recorded, authorization released
```

**Priorities.** When several events are pending in one evaluation cycle (10 Hz), the highest wins
and the others are logged:

| Priority | Event class | Resulting outcome |
|---|---|---|
| 1 | Safety: latched fault (class A, including supervision loss), software stop | `ABORTED_SAFETY` |
| 2 | Operator cancellation | `CANCELED_BY_OPERATOR` |
| 3 | System failure: authorization withdrawn because a condition ceased to hold (class B: battery validity, localization, lidar freshness, dog awareness, Pi link, configuration expiry); navigation server lost; estimator stale; foreign goal; degraded monitoring under the default policy; persistence lost (§29.3) | `ABORTED_SYSTEM_FAILURE`, with the condition as reason |
| 4 | Budget: mission duration exhausted | `TIMEOUT` |
| 5 | Mission behaviour: detection, waypoint reached, leg failed, observation ended | per the transition table |

**Transition table (normative for the design; all timing values [PRV]).**

| # | From | Event and guard | To | Action |
|---|---|---|---|---|
| T1 | `INITIALIZING` | Site mission configuration loaded and valid | `IDLE` | If the persisted mission journal shows a mission in progress: record it as `ABORTED_RESTART` (V2-MSN-021) |
| T2 | `IDLE` | `ExecuteMission` goal received | `VALIDATING` | Assign mission identifier |
| T3 | `IDLE` | A second goal while a mission exists | — | Rejected: one mission at a time (V2-MSN-001) |
| T4 | `VALIDATING` | All checks of §22.4 pass | `AUTHORIZING` | Request the navigation source (IF-ROS-20) |
| T5 | `VALIDATING` | Any check fails | `RECORDING_OUTCOME` | Outcome `REJECTED` with the failed checks |
| T6 | `AUTHORIZING` | Granted | `NAVIGATING` | Record mission start; first waypoint |
| T7 | `AUTHORIZING` | Refused, or no grant within 5 s | `RECORDING_OUTCOME` | Outcome `REJECTED` with the supervisor's reasons |
| T8 | `NAVIGATING` | Result *succeeded* for the current goal identifier **and** measured pose within tolerance | `SCANNING` | Record step result |
| T9 | `NAVIGATING` | Result *aborted*, or leg time budget expired (goal canceled), attempts left | `NAVIGATING` | Re-issue the same waypoint; count the attempt |
| T10 | `NAVIGATING` | As T9, attempts exhausted | `ADVANCING` | Record waypoint *skipped* with reason (V2-NAV-015); count consecutive failures |
| T11 | `NAVIGATING` | Consecutive skipped waypoints reach `P-NAV-10` | `TERMINATING` | Outcome `ABORTED_NAVIGATION` |
| T12 | `NAVIGATING`, `SCANNING` | Presence `DETECTED` (confirmed track), and — for patrol — no cooldown running | `DETECTION_EVALUATION` | Cancel the goal; wait for confirmed stop; save the context (V2-MSN-019). Authority is retained, so the stop is a mission behaviour, not a cancellation; if the stop is not confirmed within `P-SAF-06`, the mission ends `ABORTED_SYSTEM_FAILURE` by T21 |
| T13 | `DETECTION_EVALUATION` | Presence `DETECTED` continuously for 1.0 s with the robot stationary | `OBSERVING` | Open an observation episode record |
| T14 | `DETECTION_EVALUATION` | Not confirmed within 5 s | `NAVIGATING` | Resume the same leg; count; after 3 unconfirmed evaluations on one leg, detections do not interrupt that leg again |
| T15 | `SCANNING` | Scan pattern complete, no detection | `ADVANCING` | — |
| T16 | `ADVANCING` | More waypoints (or more laps, patrol) | `NAVIGATING` | Next waypoint **in configured order** (V2-MSN-018) |
| T17 | `ADVANCING` | Route complete, patrol | `TERMINATING` | Outcome `COMPLETED_PATROL` |
| T18 | `ADVANCING` | Route complete, search | `TERMINATING` | Outcome `COMPLETED_NOT_FOUND` (*not found on this route*) |
| T19 | `OBSERVING` | Observation ended (§22.6), patrol | `NAVIGATING` | Restore context; start the cooldown `P-MSN-03`; re-issue the waypoint that was active |
| T20 | `OBSERVING` | Observation ended, search | `TERMINATING` | Outcome `COMPLETED_FOUND` |
| T21 | any state in `EXECUTING` | Priority 1–4 event | `TERMINATING` | Outcome by priority. For priorities 1 to 3 the navigation source is released at once (IF-ROS-20), **before** any navigation cancellation is requested (§22.10) |
| T22 | `TERMINATING` | Normal outcome and a final leg is required and permitted (§22.9) | `TERMINATING` (final leg) | One bounded navigation leg to a permitted stop location |
| T23 | `TERMINATING` | Final leg finished or not required; or any outcome other than a final leg | `STOPPING` | Release the navigation source if still held (IF-ROS-20); **then** request cancellation of any active navigation goal by identifier. The cancellation result is recorded, never awaited as a condition for release |
| T24 | `STOPPING` | Measured wheel speed zero for 0.5 s (IF-ROS-05), or 3 s elapsed | `RECORDING_OUTCOME` | If the timeout expired, or encoder data were missing: flag *stop not confirmed* (never reported as measured zero) and request a software stop |
| T25 | `RECORDING_OUTCOME` | Mission record submitted to the forwarder | `IDLE` | Return the action result |

The machine is a pure function of (state, event, context): the transition logic lives in a module
without ROS, driven by a table, so that every row above is a unit test (TS-02).

### 22.4 Mission request, validation and authorization

`ExecuteMission` goal: mission type; route identifier; expected map identity; number of laps
(patrol, default 1); optional budgets that may only *tighten* the configured ones; session
identifier; request identifier.

| Validation check (V2-MSN-002) | Rejected when |
|---|---|
| Session | The session identifier is not the supervisor's active supervision session (V2-HMI-006) |
| Single mission | A mission is active |
| Readiness | The capabilities required for a mission are not all ready (IF-ROS-25): motion, navigation, RGB-D, persistence |
| Map and route | The route does not exist, is not bound to the loaded map identity, or fails route validation (§17.8) |
| Localization | Not valid (§16.8) |
| Power | Policy state is not `NORMAL`; or the battery state is not valid and fresh; or its calibration basis is nominal rather than an accepted calibration or a valid temporary override (§15.7; V2-PWR-013) |
| Physical qualification | The physical qualification record does not authorize `MISSION`, or does not match the running firmware and configuration identity (§23.9; V2-SAF-022) |
| Configuration | The effective configuration is not valid, or a motion-relevant temporary override has expired (V2-CFG-012). Remaining override validity is shown on the console; expiry during the mission ends it (§22.11) |
| Navigator | Nav2 is not idle, i.e. a goal from an earlier mission is still reported active (§22.10) |
| Budgets | Missing or outside the configured bounds |
| Faults | A latched fault exists |
| Proximity hold | The supervisor's proximity hold is active (§22.6; V2-MSN-010). It is released only by its release rule, never by ending or requesting a mission |
| Pi link | The Pi is unreachable (V2-SAF-021): a mission is not started when its records could only be spooled |
| Monitoring policy | The mission configuration's degraded-monitoring policy is missing; thermal or acoustic monitoring is degraded and the policy is `END_MISSION` (§29.3) |

These checks are made again by the supervisor as authorization conditions (§23.3); the mission
manager checks them first only so that a request is rejected with a readable reason before any
authorization is requested.

**Figure SW-19 — Mission authorization sequence (AS DESIGNED).** Requirements: V2-SYS-001;
V2-MSN-002, -017; V2-SAF-006; V2-HMI-006.

```mermaid
sequenceDiagram
  actor OP as Operator
  participant CON as Console page
  participant GW as operator_gateway
  participant MM as mission_manager
  participant SUP as safety_supervisor
  participant NAV as Nav2
  participant ARB as motion_arbiter
  participant DRV as motor_nano_driver
  OP->>CON: Open supervision session
  CON->>GW: open session
  GW->>SUP: open_session
  SUP-->>GW: session identifier
  loop every 0.5 s
    CON->>GW: heartbeat
    GW->>SUP: operator heartbeat
  end
  OP->>CON: Request patrol or search on a route
  CON->>GW: mission request with session identifier
  GW->>MM: ExecuteMission goal
  MM->>MM: validate request
  MM->>SUP: request_motion, navigation source, mission identifier
  SUP->>SUP: evaluate all authorization conditions
  SUP-->>MM: granted
  SUP->>ARB: lease, source navigation, envelope
  SUP->>DRV: lease
  MM->>NAV: NavigateToPose, first waypoint
  NAV->>ARB: velocity command
  ARB->>DRV: authorized command with lease sequence
  DRV->>DRV: lease valid, command fresh, then send m
  MM-->>GW: feedback
  GW-->>CON: mission status
```

Operator initiation authorizes the bounded mission, not each goal inside it (§3.1). The supervisor
grants the navigation source for a mission identifier; it does not see or approve individual
waypoints.

### 22.5 Patrol and search

Both follow a named route: an ordered waypoint list bound to a map identity (§17.4).

**Figure SW-16 — Patrol activity (AS DESIGNED).** Requirements: V2-MSN-004, -019.

```mermaid
flowchart TB
  S(["Patrol authorized"]) --> N["Navigate to the active waypoint"]
  N --> D1{"Confirmed detection<br/>and no cooldown?"}
  D1 -->|"yes"| ST["Cancel goal, confirm stop,<br/>save patrol context"]
  ST --> EV{"Confirmed while<br/>stationary?"}
  EV -->|"no"| N
  EV -->|"yes"| OB["Bounded observation<br/>Figure SW-18"]
  OB --> RC["Restore context,<br/>start cooldown"]
  RC --> N
  D1 -->|"no"| R{"Waypoint reached?"}
  R -->|"no, attempts left"| N
  R -->|"no, attempts exhausted"| SK["Record waypoint skipped"]
  R -->|"yes"| SC["Scan pattern at waypoint"]
  SC --> D2{"Confirmed detection<br/>and no cooldown?"}
  D2 -->|"yes"| EV
  D2 -->|"no"| AD{"More waypoints<br/>or laps?"}
  SK --> AD
  AD -->|"yes"| NX["Next waypoint in configured order"] --> N
  AD -->|"no"| E(["Terminate: COMPLETED_PATROL"])
```

**Figure SW-17 — Sequential search activity (AS DESIGNED).** Requirements: V2-MSN-005, -018.

```mermaid
flowchart TB
  S(["Search authorized"]) --> N["Navigate to waypoint i<br/>fixed configured order"]
  N --> D1{"Confirmed detection?"}
  D1 -->|"yes"| ST["Cancel goal, confirm stop"]
  ST --> EV{"Confirmed while<br/>stationary?"}
  EV -->|"no"| N
  EV -->|"yes"| OB["Bounded observation<br/>Figure SW-18"]
  OB --> F(["Terminate: COMPLETED_FOUND"])
  D1 -->|"no"| R{"Waypoint reached?"}
  R -->|"no, attempts left"| N
  R -->|"no, attempts exhausted"| SK["Record waypoint skipped"]
  R -->|"yes"| SC["Scan pattern at waypoint"]
  SC --> D2{"Confirmed detection?"}
  D2 -->|"yes"| EV
  D2 -->|"no"| AD{"More waypoints?"}
  SK --> AD
  AD -->|"yes"| NX["i + 1"] --> N
  AD -->|"no"| NF(["Terminate: COMPLETED_NOT_FOUND<br/>not found on this route"])
```

| Aspect | Patrol | Search |
|---|---|---|
| Purpose | Visit the route; observe the dog if she is seen | Find the dog along the route |
| On confirmed detection | Stop; observe for at most `P-MSN-02` (60 s); **resume the route** at the waypoint that was active | Stop; observe for at most `P-MSN-04` (300 s); **the mission ends** as found |
| Cooldown | After an observation, detections do not interrupt navigation for `P-MSN-03` (120 s), so the same dog does not stop the patrol repeatedly. Keep-out, the near-dog envelope and the proximity hold stay active | None |
| Completion | Route (and laps) completed, including skipped waypoints | Found; or route exhausted ⇒ *not found on this route*, which is not a statement of absence (V2-COG-006) |
| Waypoint order | Fixed (V2-MSN-018). Acoustic events, thermal candidates and the last known position do not reorder it | Fixed |

**Scanning at a waypoint** (`P-MSN-13`), chosen per waypoint in the route file:

| Pattern | Behaviour | Guard |
|---|---|---|
| `NONE` | No pause | — |
| `DWELL` | Stand still at the waypoint yaw for the dwell time | — |
| `ROTATE_STEPS` | Yaw steps of 30° (the detector field is about 39°, so adjacent views overlap), each with a settling time and a dwell. Each step is an ordinary navigation goal at the waypoint position with a new yaw, through the same authorization chain; no separate spin behaviour is used | Only at waypoints validated for rotation clearance (R-5, §17.7); never during a proximity hold |

A detection is usable while the robot rotates; a map position is not (V2-COG-016). That is why
detection evaluation (T12–T14) first stops the robot and then confirms.

### 22.6 Observation, adequacy and the proximity hold

**Figure SW-18 — Observation and repositioning activity (AS DESIGNED).** Requirements:
V2-MSN-006…010; V2-SYS-007.

```mermaid
flowchart TB
  A(["Observation starts<br/>robot stationary"]) --> H["HOLDING<br/>zero motion, observe and record"]
  H --> B{"Observation budget<br/>exhausted?"}
  B -->|"yes"| X(["End observation: BUDGET"])
  B -->|"no"| P{"Dog within the<br/>proximity radius?"}
  P -->|"yes"| PH["DOG_PROXIMITY_HOLD<br/>zero motion, no reversing, no rotation"]
  PH -->|"released by the release rule:<br/>valid clearance, or area clear<br/>confirmed (§22.6)"| H
  P -->|"no"| L{"Presence lost?"}
  L -->|"yes"| RQ["REACQUIRING<br/>stationary, bounded time"]
  RQ -->|"seen again"| H
  RQ -->|"time expired"| X2(["End observation: LOST"])
  L -->|"no"| Q{"Observation adequate?"}
  Q -->|"yes"| H
  Q -->|"no, for the inadequacy time"| G{"Repositioning justified and allowed?<br/>budget left, interval elapsed,<br/>map position valid and fresh,<br/>dog not near"}
  G -->|"no"| H
  G -->|"yes"| SP["SELECTING_POSE<br/>candidates, filters, one policy"]
  SP -->|"no feasible pose:<br/>no motion"| H
  SP -->|"abandoned: dog near, presence lost,<br/>mission event; no goal issued"| H
  SP -->|"pose selected"| RP["REPOSITIONING<br/>one fixed goal, near-dog envelope"]
  RP -->|"arrived, failed or canceled"| ST["Stop confirmed"]
  RP -->|"dog within proximity radius"| PH
  ST --> RQ
```

**Adequacy** (`P-MSN-14`). The observation is *adequate* while all hold: presence `DETECTED` with a
detection younger than 0.6 s; the box is not truncated; the bearing is within ± 12° (inside the
± 19.5° field with margin); and the range is valid and inside the band 1.2 m to 3.0 m [PRV, from
AN-13; for Billie's approximate dimensions whole-body visibility needs only about 0.9 m side-on, so
the 1.2 m lower bound is a margin, not a visibility limit]. While it is adequate the robot does not
move (V2-SYS-007).

| Situation [Prompt 3 §12.10] | Behaviour |
|---|---|
| Observation adequate | Hold position; record |
| Inadequate: too far, at the edge of the view, or truncated | After `P-MSN-12` (10 s) of continuous inadequacy, consider one repositioning (§22.7) |
| Inadequate: **too close** (range below the band) and outside the proximity radius | Hold. No repositioning: moving near a close dog is what the design avoids, and a truncated close view is still an observation |
| **Dog within the proximity radius** `P-NAV-06` (0.6 m of the footprint) | `DOG_PROXIMITY_HOLD`: zero commanded motion; the supervisor selects the zero envelope. The robot does **not** reverse or rotate away (V2-MSN-010). The hold is a supervisor state (V2-SAF-016), not a mission state, and is released only by the **release rule**: (a) valid observations show the dog beyond the release distance (0.9 m) for 3 s; or (b) the operator confirms the area clear on the console, which the supervisor accepts only while no current valid observation places the dog inside the proximity radius. It is **not** released by the end of the mission, a new mission request, the dog being lost from view or expiry of her last position. If the mission ends while the hold is active (budget, cancellation, any abort), the hold stays in force and a new mission request is refused with the reason "proximity hold active" (§22.4). Release only removes the zero envelope: motion still needs every other condition of §23.4 |
| Dog moves into an inaccessible area | No feasible observation pose ⇒ hold while she is visible; otherwise reacquisition, then the observation ends as lost |
| Dog leaves the field of view | `REACQUIRING`: stationary for `P-MSN-11` (10 s). No search rotation is performed inside an observation |
| Dog cannot be reliably observed (intermittent detections, invalid depth) | Presence follows the tracker; without a valid, fresh map position no repositioning is possible; the observation runs to its budget or ends as lost |
| Dog walks away | Not followed. At most the budgeted repositionings, each to a fixed pose |

An observation ends with a reason (`BUDGET`, `LOST`, mission-level event) and produces an
observation-episode record: start, end, adequacy fraction, repositionings, motion-state spans.

### 22.7 Observation-pose selection and selective repositioning

The pose selector is a module of the mission manager, without ROS dependencies beyond the queries it
issues.

| Step | Rule | Requirement |
|---|---|---|
| Preconditions | Map position valid and no older than 2.0 s; repositioning count below `P-MSN-07` (2); at least `P-MSN-08` (20 s) since the previous one; dog farther than the near threshold; localization valid | V2-MSN-007, -008 |
| Candidates | 16 poses on a circle of radius = standoff `P-MSN-10` (2.0 m [PRV]) around the dog's position, each oriented toward it; plus the *rotate-in-place* candidate (current position, yaw toward the dog) when the current range is already inside the band | AN-12 |
| Filter 1: standoff | No candidate closer to the dog than the minimum standoff (1.5 m [PRV]); the dog's position itself is never a candidate | V2-MSN-009 |
| Filter 2: clearance | Candidate in known free space; footprint cost below the inscribed threshold in the global costmap; for the rotate-in-place candidate, rotation clearance `P-NAV-07` at the current position | AN-11 R-5 |
| Filter 3: line of sight | The straight segment from the candidate to the dog's position is tested on the static map and the lidar obstacle layer only — **not** on the keep-out, and not on the inflation. The segment is truncated at the *target exclusion radius* (the keep-out radius `P-NAV-05`, 0.5 m) around the dog's position: cells inside it are the target (the dog and any cells her own body marks), not obstacles to the view. Any occupied or unknown cell on the remaining segment rejects the candidate. This sees only obstacles that the lidar sees | AN-12 |
| Filter 4: reachability | `ComputePathToPose` returns a path; its length is at most `P-MSN-09` (5 m); the keep-out disc is in the planning costmap, so the path does not cross it (the candidates lie outside it by Filter 1) | V2-MSN-007 |
| Selection policy (single, deterministic) | (1) One snapshot of the dog's position, the robot pose and the costmaps is taken when `SELECTING_POSE` starts; every test uses it. (2) The rotate-in-place candidate, when present, is evaluated first: cost = 0.3 m/rad × \|turn\|, no planner query. (3) The ring candidates that pass Filters 1–3 are ordered by straight-line distance from the robot, ties by candidate index. (4) The planner is queried in that order until three feasible candidates are found or six queries have been made (`P-MSN-15`). (5) Among all feasible candidates (rotate-in-place included), the one with the minimum cost J = path length + 0.3 m/rad × \|turn at arrival\| is selected; ties go to the earlier position in the order of step 3. The same inputs always give the same pose | V2-SYS-014 |
| Execution | **One** `NavigateToPose` goal, issued only if the selection finished within 1.0 s of the snapshot (`P-MSN-15`); otherwise the selection is abandoned with no motion. It is not updated while the robot moves, wherever the dog goes. The near-dog envelope applies inside its radius | V2-MSN-008 |
| Afterwards | Stop confirmed; `REACQUIRING`; then adequacy is evaluated again from the new pose | — |
| No feasible candidate | **No motion of any kind**: no rotation, no partial move, no fallback goal. The reason is recorded, the observation continues from the current pose, and the minimum interval `P-MSN-08` restarts before the next selection | V2-MSN-007 |
| Safety and mission events | They take effect **whether or not a goal has been issued**. During `SELECTING_POSE` the selection is abandoned and no goal is issued. During `REPOSITIONING` the dog entering the proximity radius makes the supervisor select the zero envelope at once (it does not wait for the goal to be canceled), and the goal is then canceled; a mission-level event follows §22.10 (authority released first). Presence lost or an invalid map position also abandons a selection; an issued goal is allowed to finish under the near-dog envelope | V2-MSN-010; V2-SAF-012 |
| Keep-out | Its lifecycle is that of §17.6: present only while the dog's map position is valid and fresh, removed by an explicit empty update. The selector never uses a keep-out that it has not received in the current snapshot | V2-NAV-013 |

This replaces the existing approach server and its fixed map-axis offset (§22.2). It is not an
approach for interaction: the standoff is chosen for observation geometry, the pose is fixed, the
count is bounded, and the robot never closes below the minimum standoff by its own motion.

### 22.8 AN-12 — Observation poses: standoff, visibility, feasibility and path constraints

1. **Objective.** Derive the standoff band and show what the feasibility tests do and do not
   establish.
2. **Governing relations.** Visibility and metric-validity bounds from AN-13; motion sensitivity
   from AN-16; candidate spacing 2π·s / n; standoff error from the dog's position uncertainty
   σ<sub>Z</sub>; clearance from the footprint (circumscribed radius 0.311 m, AN-11).
3. **Inputs.** Detector field ≈ 38.9°; camera height 0.154 m, pitch 5°; f·B = 32.4 px·m; footprint
   and lidar plane from the CAD baseline [APP]; Billie's approximate dimensions (`P-ENV-01` to
   `-05`) [OWN].
4. **Status.** Geometry nominal; no observation-pose trial exists.
5. **Assumptions.** Flat floor; the dog's position is the measured one (it moves, and the
   measurement refers to the central box region, AN-13).

**Figure SW-38 — Observation-pose geometry (AS DESIGNED analysis).** Plan view, to scale:
standoff band, candidate ring, keep-out, proximity radius and the detector field.

![Figure SW-38 — Observation-pose geometry](figures/software_v2/sw38_observation_pose.svg)

6. **Representative numbers** [DER].

| Constraint on the standoff s | Bound | Source |
|---|---|---|
| Whole body in view, height 0.35 / 0.50 / 0.60 m | s ≥ 0.76 / 1.35 / 1.73 m | AN-13 |
| Whole body in view, length 0.6 / 0.8 / 1.0 m side-on | s ≥ 0.85 / 1.13 / 1.42 m | AN-13 |
| **Billie (approximate)**: standing height 0.254 m; nose-to-tail 0.61 m side-on | s ≥ 0.39 m; s ≥ 0.86 m | AN-13 [DER from OWN] |
| Valid metric position | s ≤ 3.0 m (depth step 0.28 m) | AN-13 |
| Useful motion sensitivity | Radial threshold 0.15 m at 1.5 m, 0.19 m at 2.0 m, 0.29 m at 2.5 m | AN-16 |
| Thermal corroboration evaluable | s ≤ 3.0 m (about 22 pixels on a 0.5 × 0.3 m target) | AN-14 |
| Proximity and keep-out | s well above 0.6 m and 0.5 m | AN-11 |
| ⇒ **Band** | **About 1.5 m to 2.5 m; nominal 2.0 m; minimum 1.5 m** | [PRV] |

   Candidate spacing on the ring at 2.0 m with 16 candidates: 0.79 m (22.5°). Position uncertainty
   of the dog at 2 m: σ ≈ 0.06 m along the line of sight for 0.5 px, one depth step 0.12 m; the
   realized standoff therefore differs from the nominal by this order plus however far the dog has
   moved since the measurement.
7. **Limitations.**
   - **Line of sight is tested in the lidar plane only.** Furniture lower than 0.252 m, a table
     top above it, or a glass surface can block or fail to block the view contrary to the test.
     The test removes poses behind walls; it does not guarantee a view.
   - **Reachability is tested on a costmap that does not contain low obstacles** (AN-11). A path
     can exist in the map and be blocked on the floor. Navigation failure is then handled as a
     failed leg, not retried indefinitely.
   - **The dog moves.** A pose computed for her position at selection time may be inadequate on
     arrival. This is accepted: the alternative, updating the goal, is pursuit (V2-MSN-008).
   - **The target exclusion radius is a simplification.** Excluding the 0.5 m disc around the
     estimated position from the line-of-sight test prevents the dog (and the keep-out) from
     blocking the view of herself. It also means that an obstacle within 0.5 m of her, between her
     and the candidate, is not detected by the test. Better target modelling is deferred (DFR-04).
   - **Open space is needed.** A ring of radius 2 m needs free space on at least part of its
     circumference; in a small room all candidates may fail, and then the robot does not move.
8. **Consequences for the design.** The filters and the cost of §22.7; the adequacy band of §22.6;
   the minimum standoff as a hard filter; a bounded count instead of a quality loop; the
   rotate-in-place candidate, which is preferred by the cost whenever the range is already inside
   the band and only the bearing is poor.
9. **Path constraints.** Path length at most 5 m; planner queries bounded by the selection policy
   of §22.7 (at most six per selection; stop after three feasible candidates); near-dog speed
   envelope within 2.0 m of the dog; no reversing; per-leg time budget. Because the minimum is
   taken only over the candidates queried, the selected pose is the best of a deterministic,
   bounded sample, not the global optimum; this is accepted (refinement deferred, DFR-04).
10. **Outstanding characterization.** More accurate dimensions of Billie if needed; detector
    performance versus range and aspect; observation trials in the home to confirm that a 2.0 m
    ring is usually feasible; rates of failed and useless repositionings.

### 22.9 Termination, outcomes and budgets

**Outcomes (closed set, V2-MSN-014).**

| Outcome | Meaning | Final leg |
|---|---|---|
| `COMPLETED_PATROL` | Route (and laps) completed; skipped waypoints listed | Not needed: the last waypoint is a permitted stop |
| `COMPLETED_FOUND` | Search: dog confirmed and observed | Allowed (below) |
| `COMPLETED_NOT_FOUND` | Search: route exhausted without a confirmed detection. Not a statement of absence | Not needed |
| `CANCELED_BY_OPERATOR` | Operator cancellation | No |
| `TIMEOUT` | Mission duration budget exhausted | No |
| `ABORTED_SAFETY` | A fault latched (class A, including supervision loss) or a software stop | **Never** (V2-MSN-016) |
| `ABORTED_SYSTEM_FAILURE` | A required function or authorization condition was lost (class B), with the reason: e.g. battery state invalid, localization invalid, dog awareness lost, Pi link lost, configuration expired, degraded monitoring, persistence lost, stop not confirmed after a detection | **Never** |
| `ABORTED_NAVIGATION` | Too many consecutive unreachable waypoints | No |
| `REJECTED` | Validation or authorization refused; no motion occurred | — |
| `ABORTED_RESTART` | Recorded at start-up for a mission interrupted by a restart | — |

**Stopping location (V2D-AD-06; V2-MSN-015).** A *permitted stop* is a waypoint so flagged by the
operator in the route; route validation requires the last waypoint to be one. On a normal outcome
the robot is either already there, or (search found, after an observation elsewhere) performs one
bounded final leg to the nearest permitted stop by planned path length. The final leg is skipped,
and the robot stops where it is with the flag `stopped_outside_permitted_location`, when the dog is
inside the near-dog radius, when no path exists, or when the leg fails. No return-to-home exists.
After any abnormal outcome the robot stops in place: the objective of stopping at a suitable
location never justifies motion after a fault.

**Budgets (V2-MSN-011; all [PRV]).**

| Budget | Parameter | Provisional value | On exhaustion |
|---|---|---|---|
| Mission duration | `P-MSN-01` | 30 min | `TIMEOUT` |
| Navigation leg time | `P-MSN-06` | 120 s | Cancel goal; attempt counted |
| Attempts per waypoint; Nav2 recovery retries per goal | `P-NAV-02` | 2; 2 | Waypoint skipped |
| Consecutive skipped waypoints | `P-NAV-10` | 3 | `ABORTED_NAVIGATION` |
| Detection evaluation | `P-MSN-05` | 5 s; 3 per leg | Resume leg |
| Observation, patrol / search | `P-MSN-02`, `-04` | 60 s / 300 s | Observation ends |
| Repositionings per observation; minimum interval; path length | `P-MSN-07…09` | 2; 20 s; 5 m | No further repositioning |
| Reacquisition | `P-MSN-11` | 10 s | Observation ends as lost |
| Stop confirmation | `P-SAF-06` | 3 s | Flag and software stop request |
| Temporary override validity (if an override is in effect) | `expires_at` of the override (§26.5) | Set at approval | `ABORTED_SYSTEM_FAILURE`, *configuration expired* (V2-CFG-012) |

### 22.10 Cancellation, races and stale results

**Figure SW-20 — Mission cancellation sequence (AS DESIGNED).** Requirements: V2-MSN-012, -013.

```mermaid
sequenceDiagram
  actor OP as Operator
  participant GW as operator_gateway
  participant MM as mission_manager
  participant NAV as Nav2
  participant SUP as safety_supervisor
  participant ARB as motion_arbiter
  participant DRV as motor_nano_driver
  OP->>GW: Cancel mission
  GW->>MM: cancel ExecuteMission
  MM->>MM: state TERMINATING, outcome CANCELED_BY_OPERATOR
  MM->>SUP: 1. release_motion (revoke first, no wait on Nav2)
  SUP->>ARB: lease withdrawn, renewal stopped
  SUP->>DRV: lease withdrawn
  ARB->>ARB: navigation commands no longer forwarded
  DRV->>DRV: send m 0 0 once, then poll encoders only
  MM->>NAV: 2. cancel goal by identifier
  alt Nav2 confirms within 2 s
    NAV-->>MM: result canceled
  else no confirmation
    MM->>MM: record NAV_CANCEL_UNCONFIRMED, authority stays revoked
  end
  DRV-->>MM: 3. base status, measured wheel speed
  alt zero measured for 0.5 s within 3 s
    MM->>MM: stop confirmed
  else time-out or encoder data missing
    MM->>MM: stop not confirmed, request software stop
  end
  MM->>MM: 4. record outcome
  MM-->>GW: result CANCELED_BY_OPERATOR
  Note over MM,NAV: A late result of the canceled goal is matched by identifier and ignored
  Note over SUP,DRV: If release_motion is lost, the unrenewed lease expires within 0.30 s
```

| Race or stale input | Handling |
|---|---|
| Navigation *succeeded* arrives after the cancel request | The goal identifier matches a goal that the machine has left; the result is logged and ignored (V2-MSN-013) |
| Result of an earlier, superseded goal | Ignored by identifier |
| Detection event during `TERMINATING` or `STOPPING` | Ignored for mission flow; the estimator still records it |
| Cancel during `VALIDATING` or `AUTHORIZING` | Mission ends as canceled; a grant that arrives afterwards is released at once |
| Cancel or safety event when no navigation goal is active (dwell, holding, detection evaluation, `SELECTING_POSE`) | Authority is revoked in the same way; there is nothing to cancel on Nav2 and no goal is issued afterwards; stop confirmation is still evaluated |
| Cancel after the outcome is decided | The action returns the outcome already decided; the cancel is acknowledged as too late |
| Repeated cancel | Idempotent |
| Safety abort while a cancel is in progress | If it occurs before the stop is confirmed the outcome becomes `ABORTED_SAFETY` (priority 1); afterwards the cancel outcome stands |
| Nav2 does not confirm the cancel within 2 s | Authority was already revoked in step 1; the arbiter forwards nothing from the navigation source whatever Nav2 does. The time-out is recorded (`NAV_CANCEL_UNCONFIRMED`) and never extends authority. A goal still reported active blocks the next mission (§22.4, navigator check) |
| Console connection lost | Not a cancel. Operator connectivity loss inhibits motion and latches `FLT-SUP-LOSS` (§23.5, §25.4); the mission ends as `ABORTED_SAFETY`; restoring the connection resumes nothing |
| A goal on the navigator that the mission manager did not send | Detected by identifier mismatch in feedback; mission aborted for system failure and a fault latched (`FLT-NAV-FOREIGN`) |

**Order of cancellation (Revision 1, SR-08).** Every mission termination that is not a normal
completion follows the same order: (1) revoke the mission's motion authority; (2) request
cancellation of any active navigation goal; (3) evaluate stop confirmation from measured wheel
speed; (4) record the outcome with the cancellation and stop-confirmation results. Revocation never
waits for Nav2, for a navigation result or for stop confirmation.

Cancellation is orderly and is not a fault: nothing latches, and the operator may start another
mission — unless the stop is not confirmed, in which case the requested software stop latches. A
*software stop* is different: it inhibits at once and latches (§23.5).

### 22.11 Mission context, restart and configuration

- **Context** (V2-MSN-019): mission and route identifiers, lap, active waypoint index, scan step,
  attempts, budgets consumed, cooldown expiry, observation count. Saved at T12 and restored at T19.
- **Journal**: the mission manager writes a small local journal entry at mission start and clears
  it at the outcome. At start-up an existing entry means a mission was interrupted; it is recorded
  as `ABORTED_RESTART` and nothing resumes (V2-MSN-021; V2-OPS-004).
- **Configuration** (V2-CFG-010): routes, waypoints, scan patterns, permitted stops, budgets and the
  degraded-monitoring policy are site configuration, validated against a schema and bound to a map
  identity. Budgets are requalification-class parameters; routes are operator data. The tracked
  placeholder waypoint file is not used.
- **Override expiry** (V2-CFG-012): the configuration identity, including any temporary override
  and its expiry time, is recorded at mission start. Nothing is re-resolved during the mission. If
  a motion-relevant override expires while the mission runs, the supervisor stops renewing the
  lease (`CND-CFG-EXPIRED`), the mission ends `ABORTED_SYSTEM_FAILURE` with the reason
  *configuration expired*, and motion stays inhibited until the configuration is resolved again at
  a restart and motion is explicitly re-authorized (§26.5).

### 22.12 IMPLEMENTATION GAP

IG-073 no navigation goal is ever sent; IG-074 open `/set_mode`; IG-075 mode switching on the raw
presence flag; IG-076 `SAFE` without effect and a never-updated stop field; IG-077 the approach
server's goal geometry, stale input, ignored result and unenforced speed; IG-078 the retreat
server's direct reverse command; IG-079 an unexecuted behaviour tree with unimplemented and
excluded content; IG-080 speech and dispenser servers in the operational launch; IG-081 no mission
identity, outcomes, budgets, bounded recovery or cancellation semantics, and a placeholder waypoint
file; IG-082 no tests, and an acoustic reordering intent that conflicts with the fixed order.

### 22.13 VERIFICATION STATUS

No element of the proposed mission manager exists, and the existing controller has never
navigated. Objectives SVO-MSN-001 to -021. The transition table is verifiable offline row by row;
action races by mocked ROS integration; patrol, search and observation behaviour in simulation and
then on the robot; V2-SYS-003 by the end-to-end validation scenario (§32).

---

## 23. Safety supervision and motion authorization

### 23.1 Purpose, requirements and meaning of "safety"

Provide one authorized path for motor commands and a supervisor, independent of mission
orchestration, that grants motion only while stated conditions hold and withdraws it otherwise.
Requirements: V2-SAF-001 to -021; V2-SYS-009, -013; V2-MOB-009, -010; V2-OPS-004, -009.

**"Safety" in this section means software supervision of commanded motion.** It is implemented by
ordinary processes on one computer, communicating over the same middleware, commanding one
microcontroller over one serial link. It is not a safety-rated function, it is not independent of
the hardware it supervises, and it cannot remove motor power. The physical prerequisites of DD-01
are untouched by it (§23.9).

### 23.2 AS IMPLEMENTED

| Aspect | Finding | Evidence |
|---|---|---|
| Supervisor | None | — |
| Command path | `/cmd_vel` is consumed directly by the serial owner. Nav2's controller and behaviour servers and the retreat server can all publish it; any participant on the DDS domain can | `base_bridge.py` L154; `retreat_server.py` L64 |
| Stop | A local flag in the base node set and **cleared** by the `/e_stop` service for any caller; not latched; no reason; no operational client; named as an emergency stop | `base_bridge.py` L295–309 |
| Mission view of the stop | `mission_controller` never learns of it | issue #7 |
| Timeouts | Host command timeout 0.5 s, equal to the firmware auto-stop; no authorization concept | `base_driver.yaml` |
| Faults | No classification, no latching, no re-authorization. `SAFE` mode is a label | §22.2 |
| Battery | Fails open: a missing or wrong measurement permits motion | §15.2 (code inspection); `UT-BAT-02B` separately failed at the exact 10.5 V boundary [HIS] |
| Measured motion | Not compared with commands. A firmware `OK` is the only acknowledgement | — |
| Commissioning commands | Raw PWM and pin commands are reachable by anything that opens the port; no profile separation | `base_bridge.py`; firmware |

### 23.3 AS DESIGNED — arbitration and authorization architecture

**Figure SW-27 — Command arbitration and motion authorization (AS DESIGNED).** Requirements:
V2-SAF-002…006, -017, -019; V2-MOB-001.

```mermaid
flowchart LR
  subgraph SRC["Command sources"]
    NAVC["Nav2 controller and behaviours<br/>then smoother, then collision monitor"]
    MAN["operator_gateway<br/>manual, hold-to-run"]
  end
  NAVC -->|"IF-ROS-01"| ARB
  MAN -->|"IF-ROS-02"| ARB
  subgraph AUTH["Authority"]
    SUP["safety_supervisor<br/>conditions, faults, system mode"]
  end
  IN["Authorization inputs<br/>session heartbeat, base status,<br/>power status, localization, scan age,<br/>dog state, node status"] --> SUP
  REQ["Requests<br/>mission_manager: navigation source<br/>operator_gateway: manual source, stop, clear"] --> SUP
  SUP -->|"IF-ROS-04 lease 10 Hz<br/>source, envelope, validity 0.30 s"| ARB
  SUP -->|"IF-ROS-04 lease"| DRV
  ARB["motion_arbiter<br/>selected source only,<br/>freshness 0.25 s, envelope clamp,<br/>zero without a valid lease"]
  ARB -->|"IF-ROS-03 only publisher"| DRV["motor_nano_driver<br/>own lease check, own freshness check,<br/>sign record, limits"]
  DRV <-->|"m, e"| FW["Motor Nano firmware<br/>auto-stop 0.5 s"]
  FW --> BR["L298N, motors<br/>power not switched by software"]
  DRV -->|"IF-ROS-05 measured motion"| SUP
  X1["Any other publisher<br/>to the driver"] -.->|"no interface exists;<br/>second publisher detected"| DRV
```

Three independent enforcement points bound a command's validity, each with its own clock and each
able to stop motion if the one above it stops working (V2-SAF-019):

| Layer | Enforces | Clock | Acts without the layer above? |
|---|---|---|---|
| Arbiter | Selected source; command freshness 0.25 s; envelope; lease validity | Its own monotonic clock | Yes: no lease ⇒ zero |
| Driver | Lease validity 0.30 s; command freshness 0.25 s; lease sequence in the command; sign record; wheel limits | Its own monotonic clock | Yes: no lease or stale command ⇒ `m 0 0` |
| Firmware | Auto-stop 0.5 s after the last `m` | Microcontroller | Yes, while the firmware runs |

They are not independent of the computer, the serial link, the microcontroller or the motor bridge,
and none acts when the firmware is not running.

**The lease** (IF-ROS-04): supervisor epoch (new at every supervisor start), increasing sequence,
selected source (`NONE`, `NAVIGATION`, `MANUAL`), active envelope, validity duration, session and
mission identifiers. Receivers time validity from *their own receipt*, so no clock comparison is
involved. An explicit zero-validity lease revokes at once; silence revokes by expiry. The epoch is
a simple restart identifier: a lease from a new epoch is not honoured for motion until the operator
has re-authorized (V2-SAF-010). Receivers keep only the latest lease (highest sequence of the
current epoch) and discard older ones.

**What the lease does not provide (Revision 1, SR-04).** The lease is a first-pass mechanism
retained deliberately. Because validity is timed from receipt, a lease message that is delayed in
transit (for example by host scheduling or DDS queueing on the Jetson) receives its full 0.30 s
from the moment it arrives, so authority can outlast the supervisor's decision by the delay. The
sequence check rejects an *older* lease that arrives after a newer one, but nothing bounds the age
of the newest lease, detects a lease that was delayed rather than reordered, or prevents a
participant on the network from publishing one (§23.10). The design therefore claims bounded
validity after receipt, latest-message semantics, fail-inhibited behaviour when renewal stops, and
local command freshness — **not** guaranteed end-to-end freshness, replay protection or
authentication. All lease traffic is local to the Jetson, where delays are expected to be small
compared with 0.30 s; this is to be measured in integration (SC-01). More elaborate freshness,
replay and binding mechanisms are deferred refinements (DFR-01) and are not initial V2
requirements.

**The arbiter** forwards only the selected source's command, clamps it to the envelope with the
curvature-preserving scale (AN-03), stamps it with the lease sequence, and outputs zero otherwise.
It never synthesizes motion.

### 23.4 Supervisor state machine and authorization conditions

**Figure SW-28 — Software safety state machine: system mode (AS DESIGNED).** Requirements:
V2-SAF-001, -007, -010; V2-OPS-001, -004.

```mermaid
stateDiagram-v2
  [*] --> STARTING
  STARTING --> MONITORING: readiness evaluated, motion inhibited
  STARTING --> FAULT_LATCHED: start-up fault
  MONITORING --> MANUAL: operator requests manual, conditions hold
  MONITORING --> MISSION: mission manager requests navigation, conditions hold
  MANUAL --> MONITORING: operator releases, or session closed while stationary
  MISSION --> MONITORING: mission manager releases
  MISSION --> MONITORING: class B condition lost, lease withdrawn
  MANUAL --> MONITORING: class B condition lost, lease withdrawn
  MANUAL --> FAULT_LATCHED: latching fault
  MISSION --> FAULT_LATCHED: latching fault
  MONITORING --> FAULT_LATCHED: latching fault
  FAULT_LATCHED --> MONITORING: operator clears all latches, causes gone
  MONITORING --> SHUTTING_DOWN: shutdown request
  FAULT_LATCHED --> SHUTTING_DOWN: shutdown request
  SHUTTING_DOWN --> [*]
  note right of MONITORING
    Default state. No lease is issued.
    Passive sensing and logging continue.
  end note
  note right of FAULT_LATCHED
    No lease. Leaving requires an explicit clear.
    Motion requires a further explicit request.
  end note
```

A lease is issued only in `MANUAL` and `MISSION`. Every transition into a motion-capable mode is
caused by an explicit request that carries a valid session identifier; none is caused by time,
sensor data or start-up. Each such transition also requires the physical qualification record to
authorize that mode (C6, §23.9). Commissioning activities do not run under this state machine:
they run in the commissioning profile, under an activity authorization (§23.10), and grant no
operational mode.

**Authorization conditions (V2-SAF-006) and their freshness (V2-SAF-015).** All numeric limits
[PRV] (`P-SAF-03`). A late input counts as failed.

| # | Condition | Evidence | Max age | Manual | Navigation | Loss while moving |
|---|---|---|---|---|---|---|
| C1 | Supervision session active: heartbeat from the operator workstation current (connectivity only; no attention check, §25.4) | IF-ROS-21 | 2.0 s | ✔ | ✔ | **Latch** `FLT-SUP-LOSS` |
| C2 | No latched fault | Supervisor | — | ✔ | ✔ | — |
| C3 | Both device roles verified | IF-ROS-05, -12 | 0.5 s; 3 s | ✔ | ✔ | Latch |
| C4 | Driver alive, communication healthy, no reset or discontinuity | IF-ROS-05 | 0.5 s | ✔ | ✔ | Latch |
| C5 | Battery state valid and fresh; calibration basis an accepted calibration or a valid temporary override (not nominal); battery policy established; not critical (V2-PWR-013) | IF-ROS-16 | 2.0 s | ✔ (and policy `NORMAL` or `WARNING`) | ✔ (and policy `NORMAL` at the request) | Critical: latch `FLT-PWR-CRITICAL`. Invalid, stale or uncalibrated: withdraw at once, no grace (`CND-PWR-INVALID`, §15.5) |
| C6 | Physical qualification record valid; it authorizes the requested mode; its firmware applicability and configuration identity match the running system; it records the VO-06 direction and encoder-sign qualification and the power-system qualification (§23.9, V2-SAF-022) | Runtime identity; IF-FILE-04 | At start and at each request | ✔ (`MANUAL` authorized) | ✔ (`MISSION` authorized) | — (static while running) |
| C7 | Configuration resolved and valid; interface versions match on both hosts; no motion-relevant temporary override has expired (V2-CFG-012) | Runtime identity | At start; expiry every cycle | ✔ | ✔ | Override expiry: withdraw (`CND-CFG-EXPIRED`) |
| C8 | No measured motion while inhibited; one publisher on IF-ROS-03 | IF-ROS-05; graph check | 0.5 s | ✔ | ✔ | Latch |
| C9 | A mission is authorized: the request came from the mission manager for a mission accepted from the active session | IF-ROS-20, -38 | 3 s | — | ✔ | Withdraw |
| C10 | Localization valid (§16.8) | Localization monitor | 2.0 s | — | ✔ | Withdraw (`CND-LOC`); mission `ABORTED_SYSTEM_FAILURE` |
| C11 | Lidar scan fresh; costmaps current; navigation servers active | IF-ROS-10; node status | 0.5 s; 3 s | — | ✔ | Withdraw (`CND-LIDAR`); mission `ABORTED_SYSTEM_FAILURE` |
| C12 | Dog awareness valid: detector available and dog state fresh | IF-ROS-23, -35 | 1.0 s | — | ✔ | Withdraw (`CND-DOG-AWARENESS`); mission `ABORTED_SYSTEM_FAILURE` |
| C13 | Proximity hold **not active** (§22.6). The hold becomes active when a valid dog position is within `P-NAV-06` of the footprint and stays active until its release rule is met; a stale or missing dog position does not release it | IF-ROS-35; supervisor hold state | 1.0 s | — | While the hold is active, the navigation envelope is `ZERO` | Hold becomes active: `ZERO` envelope at once (not a fault); an active mission continues in `DOG_PROXIMITY_HOLD` |
| C14 | Jetson–Pi link up: Pi node status live | IF-ROS-23 (Pi nodes) | 3.0 s [PRV] | — | ✔ | Withdraw (`CND-PI-LINK`); mission `ABORTED_SYSTEM_FAILURE`; no latch (V2-SAF-021) |

**Polarity of C13.** C13 is satisfied when the proximity hold is *inactive*. Its failure (hold active)
does not withdraw the lease; it selects the `ZERO` envelope. Its satisfaction is not, by itself, an
authorization to move: every other condition still applies. The hold state belongs to the
supervisor and survives the end of a mission (V2-SAF-016). It is held in memory only; a
supervisor restart is covered by the existing start-up inhibition (no lease after start,
`FLT-SUP-RESTART` if motion was in progress, §23.7) and by the explicit operator request required
before any motion, at which the operator judges the area clear (AS-02).

The Pi link is a condition for the navigation source only (C14): its loss ends an autonomous
mission in an orderly way and blocks new missions, but does not affect manual driving and latches
nothing; Pi-side sensing continues (PC-08). The degraded-monitoring and persistence-loss policies
are applied by the mission manager, not by the supervisor (§29.3). The localization monitor is a
module of the supervisor that evaluates §16.8 from the pose covariance, pose age and transform
availability.

**Envelopes (V2-SAF-016).** The supervisor selects one: `NORMAL`, `NEAR_DOG` (a valid dog position
within 2.0 m), `MANUAL`, or `ZERO` (while the proximity hold is active, C13). The lease carries its limits; the arbiter and
the driver clamp to them. No envelope exceeds the qualified operating envelope recorded in the
physical qualification record: the supervisor uses the smaller of the configured and the qualified
limits.

**No operational motion with an uncalibrated battery measurement (Revision 1, SR-02; PC-07
revised).** With a nominal or unaccepted battery calibration, condition C5 fails for every
operational source, manual included. The Revision 0 allowance of manual driving with a warning is
withdrawn. The battery calibration itself needs no motion (it compares the published voltage with
a reference meter at the Sensor Nano input, §15.4); placing the robot is done by hand. A
characterization that does need powered motion before the calibration is accepted is a
commissioning activity, with its own monitoring and restrictions named in its activity
authorization (§23.10).

### 23.5 Supervision, the software stop and the stop means

| Topic | Design |
|---|---|
| Supervision | The supervision session (§25.4) is condition C1: connectivity with the operator workstation, not a check of the operator's presence or attention. Its loss while a lease is active **latches** (`FLT-SUP-LOSS`): the operator's ability to intervene through the console is the premise of V2D-AD-05, so its loss is treated as a fault and not as a pause. Restoration resumes nothing |
| Software stop (V2-SAF-008) | `RequestStop` is always accepted, from any node, with a reason. The supervisor revokes the lease at once (zero-validity lease), latches `FLT-OP-STOP` (or the requester's code), and the mission ends as `ABORTED_SAFETY`. Only the operator can clear it. The caller also stops its own activity without waiting for the reply |
| Stop means (V2-SAF-014) | (1) Lease revoked ⇒ arbiter outputs zero ⇒ driver sends `m 0 0`. (2) Navigation goal canceled by the mission manager. (3) If the driver is not functioning, the firmware auto-stop. A zero command makes the bridge **brake** (HF-04) |
| What the stop means are not | They do not remove motor power, do not isolate the L298N, do not act when the firmware is not running, and are not an emergency stop. The interface names, status values and console texts say "software stop" and nothing else (V2-SAF-013) |
| Stop confirmation | After revocation the supervisor expects measured wheel speed to reach zero within `P-SAF-06`. If it does not, `FLT-BASE-UNCMD` is latched and the console states that software cannot remove motor power and that physical intervention by the operator is required (V2-SAF-012) |
| Operator cancellation | A mission-level, orderly end without a latch: authority revoked first, then navigation canceled, then stop confirmation evaluated (§22.10) |

**Distinct states reported after any stop (V2-SAF-011; SR-08).** The status and records keep these
apart and never merge them: *motion authorization revoked* (lease withdrawn); *zero command issued*
(driver sent `m 0 0`); *zero command acknowledged* (firmware `OK`, a parse acknowledgement only);
*navigation action canceled* (Nav2 result); *measured wheel cessation confirmed* (encoders);
*stop confirmation unavailable* (encoder data missing — never reported as zero speed). Braking and
physical cessation of the robot are not measured by any of them (§23.8).

### 23.6 Fault classification

| Class | Meaning | Effect | Clearing |
|---|---|---|---|
| **A — latching** | The supervisor can no longer vouch for the motion chain or for supervision | Lease revoked; mode `FAULT_LATCHED`; mission `ABORTED_SAFETY` | Explicit operator clear, accepted only when the cause is gone (V2-SAF-007) |
| **B — condition lost** | An authorization condition for the active source is not met, with no indication that the motion chain is unsound | Lease withdrawn at once (no grace); mode `MONITORING`; mission `ABORTED_SYSTEM_FAILURE` with the condition as reason | None needed. Motion needs the condition to hold again **and** a new explicit operator request; nothing resumes by itself |
| **C — degraded** | A supporting function is lost | No direct motion effect; status, records, console. The mission manager applies the degraded-monitoring and persistence-loss policies (§29.3), which may end a mission | — |

| Code | Class | Trigger | Detection limit [PRV] |
|---|---|---|---|
| `FLT-OP-STOP` | A | Software stop requested | Immediate |
| `FLT-SUP-LOSS` | A | No valid heartbeat from the operator workstation within the connectivity time-out, or session closed, while a lease is active | 2.0 s (`P-HMI-01`) |
| `FLT-ROLE-MOTOR`, `FLT-ROLE-SENSOR` | A | Device role verification failed (§12.2) | At port open |
| `FLT-BASE-COMM` | A | Motor Nano communication fault (driver `FAULT_COMM`) | `P-MOB-08` |
| `FLT-BASE-RESTART` | A | Driver process restarted, or Motor Nano reset detected (`FAULT_RESET`) | 0.5 s |
| `FLT-BASE-NOMOTION` | A | Commanded and acknowledged, no measured motion | 1.0 s (`P-MOB-18`) |
| `FLT-BASE-TRACK` | A | Measured wheel speed exceeds the commanded target by more than the tracking bound, or has the opposite sign | 0.3 s |
| `FLT-BASE-UNCMD` | A | Measured motion while inhibited, or motion not ceasing after a stop | 0.3 s; `P-SAF-06` |
| `FLT-ARB-PUBLISHER` | A | More than one publisher on IF-ROS-03, or an arbiter restart during motion | 1.0 s |
| `FLT-SUP-RESTART` | A | The supervisor starts and finds the driver active or a mission executing | At start |
| `FLT-PWR-CRITICAL` | A | Power policy `CRITICAL` | §15.6 |
| `FLT-NAV-FOREIGN` | A | A navigation goal that the mission manager did not send | On feedback |
| `FLT-CFG` | A (start-up) | Configuration resolution failed, expired or incompatible; interface version mismatch | At start |
| `CND-PWR-INVALID` | B (all operational sources) | Battery state not valid, not fresh or not calibrated (C5) | One supervisor cycle after the power status reports it; lease ends within its 0.30 s validity. Response bound from loss of the underlying measurement ≈ 1.4 s [PRV] (`P-PWR-09`, §15.5). **No grace allowance** |
| `CND-CFG-EXPIRED` | B (all operational sources) | A motion-relevant temporary override expired (C7; V2-CFG-012) | One supervisor cycle |
| `CND-LOC` | B (navigation) | Localization invalid | 2.0 s |
| `CND-LIDAR` | B (navigation) | Scan stale or navigation servers not active | 0.5 s |
| `CND-DOG-AWARENESS` | B (navigation) | Detector unavailable or dog state stale | 1.0 s |
| `CND-PI-LINK` | B (navigation) | Jetson–Pi link lost (C14; V2-SAF-021) | 3.0 s [PRV] |
| `DEG-THERMAL`, `DEG-ACOUSTIC` | C | A supporting sensor unavailable. Mission manager: degraded-monitoring policy (default end the mission) | per interface |
| `DEG-STORE` | C | Store not ready; records spooling. Mission manager: persistence-loss policy (§29.3) | per interface |
| `DEG-TIME`, `DEG-IMU` | C | Clock offset bound exceeded; IMU invalid | per interface |

Several class A faults share one physical ambiguity: with no motor-power feedback (HF-18),
`FLT-BASE-NOMOTION` cannot distinguish absent motor power from a stall, a broken encoder path or a
dead band. The fault text says so.

### 23.7 Latching, clearing, restart and re-authorization

**Figure SW-29 — Start-up and reset sequence (AS DESIGNED).** Requirements: V2-OPS-001, -009;
V2-MOB-006, -007; V2-SAF-010.

```mermaid
sequenceDiagram
  participant H as Host services
  participant CFG as Config resolver
  participant DRV as motor_nano_driver
  participant MN as Motor Nano
  participant SND as sensor_nano_driver
  participant SUP as safety_supervisor
  participant GW as operator_gateway
  actor OP as Operator
  H->>CFG: resolve configuration for the profile
  CFG-->>H: effective values and identity, or failure
  H->>SUP: start, mode STARTING, no lease
  H->>SND: start, open port once, settle time
  SND-->>SUP: role verified from valid records
  H->>DRV: start, open port once
  Note over DRV,MN: Opening the port resets the Nano. Bridge inputs are undriven until the firmware runs.
  DRV->>DRV: boot wait, no command
  DRV->>MN: b, then e
  MN-->>DRV: 57600, two integers
  DRV-->>SUP: role verified, state INHIBITED
  SUP->>SUP: evaluate readiness per capability
  SUP-->>GW: mode MONITORING, motion inhibited
  OP->>GW: open supervision session
  GW->>SUP: open_session
  OP->>GW: explicit request, manual or mission
  GW->>SUP: request reaches the supervisor
  SUP->>DRV: first lease, only if every condition holds
```

| Event | Behaviour |
|---|---|
| System start | `STARTING` → `MONITORING`. No lease. Nothing moves until an operator request (V2-OPS-001) |
| Supervisor restart | New epoch; `STARTING`; receivers see no valid lease and command zero. If the driver reports `ACTIVE` or a mission is executing, `FLT-SUP-RESTART` latches |
| Arbiter restart | Driver's command freshness expires ⇒ zero; the supervisor latches on the publisher change |
| Driver restart | The port is reopened once, which resets the Motor Nano; `FLT-BASE-RESTART` latches |
| Motor Nano reset (brown-out, DTR) | Detected from the counters (§13.9); `FLT-BASE-RESTART` |
| Mission manager restart | It returns idle; the supervisor withdraws the navigation source when the mission status goes stale (C9); no latch |
| Latch | Stored in the supervisor with code, time, reason and the values that triggered it; persisted locally so that a supervisor restart does not erase it |
| Clear (IF-ROS-19) | Accepted only from the gateway with the active session identifier, per fault code, and only if that fault's cause is no longer present. A refused clear returns the reasons |
| Re-authorization | Clearing returns the system to `MONITORING` only. Motion needs a further explicit request (manual or a new mission). No mission resumes (V2-OPS-004) |

### 23.8 AN-08 — Command timing: watchdogs, authorization expiry and firmware timing

1. **Objective.** Show that the time-outs are ordered so that each layer acts before the one below
   it, and estimate the time from a failure to a zero command at the firmware.
2. **Governing relations.** For a failure detected by time-out τ at a layer, the latency to the
   zero command is at most τ + (processing cycles between that layer and the firmware) + serial
   time. Distance travelled before the zero command: d = v · t. Ordering constraints:
   command freshness < lease validity < firmware auto-stop; lease renewal period ≤ validity / 3;
   driver command period ≪ firmware auto-stop.
3. **Inputs.**

| Quantity | Value | Status |
|---|---|---|
| Firmware auto-stop; PID frame | 0.500 s; 0.033 s | [APP], committed RevB source |
| Driver cycle; serial transaction | 0.033 s; ≈ 0.008 s | [PRV]; [DER, §13.4] |
| Arbiter cycle | 0.033 s | [PRV] |
| Command freshness | 0.25 s | [PRV] `P-MOB-07` |
| Lease renewal; validity | 0.10 s; 0.30 s | [PRV] `P-SAF-01`, `-02` |
| Supervisor cycle | 0.10 s | [PRV] |
| Heartbeat period; time-out | 0.5 s; 2.0 s | [PRV] `P-HMI-01` |
| Wi-Fi and browser latency; Jetson scheduling jitter | Not measured | [UNV] |
| Braking distance after a zero command | Not provided | [N/P] |

4. **Status.** All host-side values are provisional; none is measured on the Jetson.
   **Classification of the results (Revision 1, SR-05).** The response times below are
   **conditional analytical estimates** under the stated assumptions. They are not experimentally
   established worst-case bounds, and they are not qualified stopping times or stopping distances.
   They describe the time to *zero command transmission* only. The chain after it has further
   stages that are not estimated here and must not be merged with it: firmware acknowledgement
   (`OK`, a parse acknowledgement); application of braking by the bridge; *measured* wheel
   cessation (encoders); and *physical* cessation of the robot. Serial blocking, host scheduling
   jitter, communication latency and braking can each lengthen the real response. Detailed timing
   characterization and optimization are deferred to implementation and testing (DFR-02, SC-01,
   SC-03); no scheduling infrastructure or real-time architecture is added in response.
5. **Assumptions.** The firmware is running (the committed RevB). Scheduling delays are small
   compared with the time-outs; this is the thing to be measured.

**Figure SW-11 — Layered command time-outs and estimated response (AS DESIGNED analysis;
conditional estimates, not qualified bounds).**

![Figure SW-11 — Command timing and watchdog layering](figures/software_v2/sw11_command_timing.svg)

6. **Representative numbers** [DER, conditional estimates]. Time from the event to `m 0 0` at the
   firmware, and distance at the normal envelope speed (0.20 m/s) and the near-dog speed
   (0.10 m/s) travelled **before the zero command**, **excluding braking distance**. These are not
   stopping distances.

| Event | Acting layer | Estimated latency to zero command (sum of nominal periods) | Distance before the zero command at 0.20 / 0.10 m/s |
|---|---|---|---|
| Software stop pressed (after the request reaches the Jetson) | Supervisor revokes ⇒ arbiter ⇒ driver | 0.10 + 0.033 + 0.033 + 0.008 ≈ **0.17 s**, plus Wi-Fi and browser latency [UNV] | 0.03 / 0.02 m |
| Navigation stops publishing; lease still valid | Arbiter command freshness | 0.25 + 0.033 + 0.033 + 0.008 ≈ **0.32 s** | 0.06 / 0.03 m |
| Arbiter process dies | Driver command freshness | 0.25 + 0.033 + 0.008 ≈ **0.29 s** | 0.06 / 0.03 m |
| Supervisor process dies | Lease expiry in arbiter and driver | 0.30 + 0.033 + 0.008 ≈ **0.34 s** | 0.07 / 0.03 m |
| Driver process dies or hangs; serial link lost | Firmware auto-stop | **0.50 s** + one firmware loop | 0.10 / 0.05 m |
| Lidar data stops | Supervisor condition C11 | 0.5 + 0.10 + 0.07 ≈ **0.67 s** | 0.13 / 0.07 m |
| Dog state stale | Supervisor condition C12 | 1.0 + 0.10 + 0.07 ≈ **1.17 s** | 0.23 / 0.12 m |
| Battery measurement becomes invalid (records stop) | Supervisor condition C5 | ≈ **1.4 s** (§15.5) | 0.28 / 0.14 m |
| Console connection lost | Supervisor condition C1 | 2.0 + 0.10 + 0.07 ≈ **2.17 s** | **0.43 / 0.22 m** |
| Jetson loses power, or the Motor Nano resets | **None** | Firmware not running; bridge inputs undriven (HF-06) | Not bounded by software |

7. **Uncertainty and limitations.**
   - The supervision time-out dominates. At 2.0 s the robot can travel 0.43 m after the operator's
     link is lost. Shortening it trades distance against nuisance latches from Wi-Fi jitter; the
     value must come from measured heartbeat jitter on the real network.
   - Braking distance and time after a zero command are unknown; with the bridge braking they are
     expected to be short at these speeds, which is an expectation, not data.
   - A closed-loop runaway (wrong sign) is not bounded by the auto-stop while commands arrive
     (SH-04). It is bounded only by the driver's tracking check (`FLT-BASE-TRACK`, 0.3 s) followed
     by a zero command that the firmware must obey.
   - All host layers share one computer. A kernel stall stops all three host-side timers at once;
     only the firmware auto-stop remains, at 0.5 s.
   - The sums use nominal cycle periods. A blocking serial transaction, a late process cycle or a
     delayed lease or heartbeat message adds directly to them; receipt-timed leases (§23.3) can
     extend authority by the delivery delay.
8. **Consequences for the design.** (a) The ordering 0.25 < 0.30 < 0.50 s is fixed as a constraint
   on the parameters, checked by the configuration resolver; a configuration that violates it fails
   to load. (b) Time-outs are engineering-authorized parameters and cannot be changed by a
   temporary override (V2-CFG-006). (c) Every receiver times from its own receipt with a monotonic
   clock (V2-OPS-007). (d) The driver sends `m` every cycle while active (15 commands per auto-stop
   interval), so that one or two late cycles do not trip the firmware auto-stop. (e) While
   inhibited the driver sends no `m` at all, so the firmware's own time-out keeps the target at
   zero (§13.4). (f) The near-dog envelope halves every distance in the table.
9. **What the existing configuration does.** Host time-out 0.5 s = firmware auto-stop 0.5 s; no
   lease; no freshness check beyond that; `m` sent every cycle including zeros, so the firmware
   auto-stop never becomes the acting layer while the host is alive.
10. **Outstanding characterization.** Scheduling jitter of the three processes on the Jetson under
    full load; heartbeat jitter over the home Wi-Fi; serial transaction time distribution; stopping
    distance and time from each envelope speed on each floor type; time for the driver to detect a
    reversed sign from a small test command (part of VO-06 planning, not defined here).

### 23.9 Physical qualification record and relationship to DD-01

**Physical qualification record (Revision 1, SR-01; V2-SAF-022; IF-FILE-04).** Physical
qualification is established by people, with evidence, outside the software. The software learns of
it from one small, versioned, owner-accepted record and never infers it from its own successful
start-up, from device replies or from the absence of faults. The record is deliberately simple: a
schema-validated YAML file kept beside the accepted calibration records (proposed path
`hardware/calibration/physical_qualification.yaml`), changed only by a new version accepted by the
owner, with no database and no workflow beyond review of the change. It contains no secrets.

| Field | Content | Used for |
|---|---|---|
| Identity | Record version (monotonically increasing), date, accepted by, the version it supersedes, short change summary | Runtime identity; records |
| Firmware applicability | The Motor Nano and Sensor Nano firmware identities to which the record applies (source commit and build as recorded when flashed, VO-01). The RevB firmware has no identity command (§12.2), so the match is against the deployment record of what was flashed: an administrative match, stated as such | C6 |
| Motor direction and encoder sign | Qualified or not, per wheel, with the harness identity (J4 as rewired) and the VO-06 evidence reference | C6; driver gate on non-zero `m` (V2-MOB-016) |
| Calibration status | The identities of the accepted calibration records that the qualification relied on (wheel geometry, signs, battery divider and reference, IMU orientation, boresights) and, per parameter, whether a temporary override is permitted | C6; resolver |
| Start-up and reset behaviour | Whether the defined start-up and reset behaviour of the bridge inputs has been established for the authorized modes, with the evidence reference (DD-01; HF-06) | C6 |
| Electrical safety prerequisites | Per applicable prerequisite of HW §19.2 (isolation method, defined start-up states, independent stop): satisfied or not, with the evidence reference. Unsatisfied prerequisites restrict the modes that may be authorized | C6 |
| Power-system qualification | Whether the battery measurement calibration and the battery policy thresholds (`P-PWR-05` to `-08`) are accepted for operational motion (V2-PWR-013) | C5, C6 |
| Qualified operating envelope | Maximum linear and angular speed and acceleration for which motion has been qualified | Envelope clamp (§23.4) |
| Environmental restrictions | Where and under what conditions operation is permitted: map or rooms, floor types, and whether Billie may be free in the operating area (R-7, §17.7) | Console display; route validation; operator responsibility |
| Configuration identity | The identity of the motion-relevant effective configuration (calibration, geometry, envelopes, timing) to which the qualification applies | C6; V2-CFG-012 |
| Authorized operating modes | `MANUAL`: yes or no; `MISSION`: yes or no | C6 |
| Authorized commissioning activities | The activity authorizations of §23.10 that are in force | Commissioning tools |

| Rule | Design |
|---|---|
| Readiness check | At start the configuration resolver validates the record against its schema and compares its firmware applicability and configuration identity with the running system. The supervisor reports per mode whether the record authorizes it, and why not (IF-ROS-25). The check is repeated at each motion request |
| Configuration association | A change of any motion-relevant parameter changes the configuration identity, so the record no longer matches and operational modes become unavailable until a new record version names the new identity. A temporary override of a parameter that the record marks as override-permitted does not break the match; any other override does |
| Default | With no record, an invalid record or a mismatch, **no operational mode is authorized**. The initial record (version 0) authorizes no operational mode and lists only the commissioning activities needed to establish qualification |
| Operational versus commissioning | Operational modes require the record's mode authorization and all conditions of §23.4. A commissioning activity requires only its own activity authorization (§23.10), so that the activity that establishes a qualification does not first require that qualification (V2-SAF-023) |
| What is not inferred | Software never sets or upgrades a field of the record. Successful role verification, a running Motor Nano, plausible encoder counts or a battery voltage in range are not qualification |
| Hardware | No new hardware feedback is implied. DD-01 and its prerequisites are unchanged; the record states their status, it does not satisfy them |

**Relationship to DD-01.** DD-01 (Option A) retains the as-built hardware and defers motor-safety
improvements to integration planning [APP]. This design selects none, designs none and assumes
none.

| Function (HW §19.2) | As-built hardware | What this software design provides | What remains open (DD-01; VO-29) |
|---|---|---|---|
| Independent motor-power isolation | Not provided | Nothing. Status `motor_power = NOT_SENSED` | A suitable method before applicable powered motor commissioning |
| Defined start-up and reset states of the bridge inputs | Not provided | Open-once port policy and boot wait reduce how often resets happen; they do not define the input state during a reset | Establish before applicable powered motor operation |
| Qualified independent emergency stop | Not provided | A software stop, named as such | Establish before unrestricted autonomous operation |
| Firmware-commanded stop and 500 ms auto-stop | Present in RevB | Used as the lowest software layer (AN-08) | Installed firmware identity (VO-01) |
| Direction and encoder-sign verification | Not verified with the corrected harness | The driver refuses non-zero closed-loop commands unless the PQR records the qualification (V2-MOB-016) | VO-06 before any closed-loop `m` command |
| Main fuse; master switch | Overcurrent only; removes all power, not a qualified emergency stop | Neither is represented as a stop function anywhere in the software | VO-14, VO-15 |
| Battery measurement in partial-power conditions | Unprotected | Settle-time invalidation only (§14.7) | VO-24 |

Consequences stated once, and binding on every other section:

- **Supervised operation with this software does not satisfy any DD-01 prerequisite.**
  Connectivity with the operator workstation, together with the owner's nearby supervision, is a
  software precondition for motion (V2D-AD-05); it does not substitute for the independent
  electrical safety prerequisites, and the PQR only records their status.
- J5, J6 and the battery connectors are never an operator response to a hazard, and no software
  text suggests disconnecting them. They are handled only de-energized, with the safe state
  established (HW §19.2).
- The master switch is not presented as an emergency stop. Where the console must tell the
  operator that software cannot stop the robot (`FLT-BASE-UNCMD`), it says exactly that and refers
  to the operator's commissioning procedure; the content of that procedure is an integration
  planning matter.
- If integration planning later adds a motor-power feedback signal, an enable line or an isolation
  device, the design has defined places for them: the `motor_power` status field, the driver state
  machine and the supervisor's conditions. Nothing is built for them now.

### 23.10 Bypass prevention and commissioning restrictions

| Bypass path | Prevention |
|---|---|
| Another node publishes velocity to the driver | The driver subscribes only to IF-ROS-03, whose message carries the lease sequence; a command without a matching valid lease is discarded. The supervisor checks the publisher count on IF-ROS-03 |
| A node publishes on `/cmd_vel` | Nothing subscribes to it in operational profiles (V2-SAF-017) |
| A visualization tool sends a navigation goal | The navigator's goal topic is remapped to an unused name; a foreign action goal is detected by identifier (`FLT-NAV-FOREIGN`); in any case Nav2 output passes the arbiter only while a mission holds the lease (V2-HMI-007) |
| A second process opens the Motor Nano port | An advisory lock on the device held by the driver; the operational and commissioning profiles are mutually exclusive for that port (V2-DEP-008) |
| Raw PWM (`o`) and gain (`u`) commands | Not in the operational driver's whitelist (V2-MOB-008); available only to the Motor Nano commissioning tool of the Jetson commissioning profile (V2-SAF-018), and only for an activity whose authorization lists them |
| Generic pin commands (`a`, `c`, `d`, `p`, `w`, `x`) | Issued by **no** V2 software in any profile, commissioning included (V2-MOB-008; HF-01): `c`, `w` and `x` can drive the bridge inputs directly. The commissioning tool has no code path for them. A future need would be a new engineering decision, not an activity authorization |
| A participant on the network forges a lease | Not prevented by cryptographic means. The lease topic is local to the Jetson by design, but DDS does not enforce that. The exposure is a controlled home network (AS-08); DDS security is not proposed for V2 and the residual risk is recorded (§36; DFR-05) |

**Logical ownership is not enforcement (Revision 1, SR-09).** Topic remapping, the single
subscription of the driver, the publisher-count check, node names, the session identifier, the
console passphrase and the advisory device lock establish *logical command ownership* and guard
against accidental misuse by the system's own components and by the operator. They are not access
control: none of them is cryptographically enforced, and a participant on the network that
deliberately imitates a component is not prevented. This limitation is accepted for the initial V2
operating assumption (a controlled local network and one designated workstation, AS-08) and is not
an implementation blocker; hardening is a deferred refinement (DFR-05).

**Commissioning activity authorizations (V2-SAF-023).** Each commissioning activity that commands
a device is permitted by an entry in the PQR's list of authorized commissioning activities. The
entry is short:

| Field | Content |
|---|---|
| Activity | Name and purpose (for example: VO-06 direction and encoder-sign check with the wheels off the floor; low-speed tracking characterization on blocks; Sensor Nano battery calibration) |
| Profile and tool | The commissioning profile and the tool that performs it |
| Permitted commands | The firmware commands the tool may issue for this activity (a subset of `m`, `e`, `r`, `b`, `o`, `u`); generic pin commands are never listed |
| Envelope | Maximum command magnitude and duration (for example PWM limit and burst length) |
| Monitoring and restrictions | The independent monitoring and physical restrictions under which the activity is done (for example: wheels off the floor, bench supply with current limit, independent meter for the battery voltage, Billie not in the room, operator at the master switch) |
| Configuration identity | The firmware and configuration identity it applies to |
| Validity | Date range or "until superseded" |

The commissioning tool refuses to start unless an authorization for the named activity is in
force and matches the running identity; it logs every command it issues. An activity
authorization grants no operational mode and is not required to satisfy the operational
qualification that the activity exists to establish. It does not satisfy any DD-01 prerequisite:
the prerequisites that apply to a powered activity are stated in its restrictions and remain the
operator's responsibility to establish before the activity (VO-29).

### 23.11 Representative responses

**Figure SW-30 — Supervision-loss response (AS DESIGNED).** Requirements: V2-SAF-009; V2-HMI-008.

```mermaid
sequenceDiagram
  participant CON as Console page
  participant GW as operator_gateway
  participant SUP as safety_supervisor
  participant ARB as motion_arbiter
  participant DRV as motor_nano_driver
  participant MM as mission_manager
  CON-xGW: heartbeat stops, workstation link lost
  GW->>SUP: heartbeat topic stops advancing
  Note over SUP: 2.0 s without a valid heartbeat (connectivity, not attention)
  SUP->>SUP: latch FLT-SUP-LOSS, mode FAULT_LATCHED
  SUP->>ARB: lease revoked
  SUP->>DRV: lease revoked
  ARB->>DRV: zero
  DRV->>DRV: m 0 0 once, then encoder polling only
  SUP->>MM: safety status, authorization withdrawn
  MM->>MM: cancel navigation, outcome ABORTED_SAFETY, no final leg
  DRV-->>SUP: measured speed zero
  Note over SUP,MM: Passive sensing and logging continue
  CON->>GW: reconnect
  GW-->>CON: fault shown, session must be reopened, latch must be cleared
  Note over CON,SUP: Restoration resumes nothing. Motion needs clear plus a new explicit request
```

**Figure SW-31 — Critical fault response: Motor Nano serial link lost during navigation
(AS DESIGNED).** Requirements: V2-SAF-005, -019; V2-MOB-011.

```mermaid
sequenceDiagram
  participant MN as Motor Nano firmware
  participant DRV as motor_nano_driver
  participant SUP as safety_supervisor
  participant ARB as motion_arbiter
  participant MM as mission_manager
  participant GW as operator_gateway
  DRV-xMN: e and m receive no reply
  Note over MN: No m command for 0.5 s, firmware auto-stop sets both targets to zero
  DRV->>DRV: reply time-outs reach the limit, state FAULT_COMM
  DRV-->>SUP: base status FAULT_COMM, odometry discontinuity
  SUP->>SUP: latch FLT-BASE-COMM, mode FAULT_LATCHED
  SUP->>ARB: lease revoked
  SUP->>DRV: lease revoked
  SUP-->>MM: authorization withdrawn
  MM->>MM: cancel navigation, outcome ABORTED_SAFETY
  SUP-->>GW: fault with code, time and the note that measured motion is unavailable
  Note over DRV,SUP: Without encoder replies the stop cannot be confirmed by measurement, and the console says so
```

### 23.12 Residual limitations

| Limitation | Why software cannot remove it |
|---|---|
| Motion during a Motor Nano reset, bootloader period or power-up | Firmware not running; bridge inputs undefined (HF-06; SH-01) |
| Motion caused by a hardware fault in the bridge or wiring | No software element is in the motor current path |
| A wrong direction and sign record | Positive feedback at full PWM until the tracking check acts and the firmware obeys a zero command |
| Common-mode failure of the Jetson | All host layers stop together; 0.5 s firmware auto-stop remains |
| Contact with a low obstacle or the dog | Not sensed (AN-11) |
| A forged, delayed or replayed message on the network | No message authentication; receipt-timed lease validity (§23.3); deferred refinements DFR-01, DFR-05 |

### 23.13 Configuration ownership

Safety timing (`P-SAF-01…03`, `-06`; `P-MOB-07`; `P-HMI-01`; `P-PWR-09`), the authorization
conditions and the fault classes are **engineering-authorized**: they are not site configuration, are not
changeable by a temporary override, and are identified in the runtime identity. Envelopes are
requalification-class parameters (§26.3), clamped by the qualified envelope of the PQR. The PQR
itself is owner-accepted and is changed only by a new version (§23.9). The optional attention
reminder interval (`P-HMI-02`) is a console preference, not safety timing.

### 23.14 IMPLEMENTATION GAP

IG-083 no supervisor and no arbitration; IG-084 a releasable, unlatched, misnamed stop service
with no client; IG-085 no lease or expiry and no layering of time-outs; IG-086 no fault
classification, latching or re-authorization, and a fail-open battery condition; IG-087 no measured
motion verification and no separation of the six status distinctions; IG-088 commissioning
commands not restricted by profile and no device lock; IG-116 no physical qualification record,
readiness check or commissioning activity authorization (Revision 1).

### 23.15 VERIFICATION STATUS

No element exists. The only related record is negative: `UT-BAT-02B` failed with the existing
controller at the exact 10.5000 V boundary (strict comparison, BLK-05) [HIS]; the fail-open handling
of a missing or wrong measurement is established by code inspection (§15.2), not by that test. Objectives SVO-SAF-001 to -021. Timing and gating are verifiable offline
and in mocked integration with the device simulators, including process-kill tests; nothing in
those environments establishes behaviour of the motors. Powered verification has VO-01, VO-06 and
the DD-01 prerequisites as preconditions, is performed under commissioning activity authorizations
(§23.10), and is defined by the future Integration Plan; its results are what a PQR version
records.

---

## 24. Structured persistence and reporting

### 24.1 Purpose and requirements

Keep structured records of what was observed, when sensing was valid, what missions did and how
the system behaved, in one local store; and derive from them a deterministic daily report that
separates observed activity from unknown and unobserved time. Requirements: V2-DAT-001 to -020;
V2-SYS-008.

### 24.2 AS IMPLEMENTED

`billiebot_ws/src/billiebot_cognition/billiebot_cognition/` (`dog_logger.py`, `daily_report.py`,
`report_server.py`), on the Pi; configuration `cognition.yaml`, `rooms.yaml`. No tests.

| Aspect | Finding | Evidence |
|---|---|---|
| Store | SQLite in WAL mode; one table `dog_events` (time, state, confidence, x, y, room, image path, context, `action`, `outcome`, stress proxy) | `dog_logger.py` L33–53 |
| Write rule | One row on a state transition or every 60 s, committed synchronously inside the subscription callback | L125–130 |
| Position | `x`, `y` are always written: (0, 0) when the dog was never seen; the room is then computed from (0, 0) | L125–163 |
| Time | Local, time-zone-naive wall clock of the Pi at receipt; no source time | L153–163 |
| Identity | No record identifier beyond the row number, no source, no mission, no schema version, no configuration identity, no duplicate key | — |
| Snapshots | `enable_snapshots: true`: a zero-byte `.jpg` placeholder is created per transition | L187–200; `cognition.yaml` L15 |
| Rooms | Five overlapping axis-aligned rectangles marked as placeholders, in tracked configuration; first match wins | `rooms.yaml` |
| Learning scaffold | `action` and `outcome` columns "for a future bandit" | L33–53 |
| Report trigger | A 60 s timer that generates only when the local time is exactly 23:55; a missed minute means no report; no catch-up | `daily_report.py` L77–86 |
| Durations | Each row's state is credited with the time to the **next row, capped at 300 s**; `NOT_FOUND` counts as observation time; the sum is reported as "total observation time" | L121–131 |
| Bark count | The number of rows whose state is `BARKING` | L133–138 |
| Locations | "Rooms visited" from the placeholder rectangles | — |
| Report content | No coverage, data-quality, mission, fault or version information; a hard-coded version footer | — |
| Report server | FastAPI and uvicorn in a ROS node, bound to all interfaces on port 8080, no access restriction; undeclared dependencies | `report_server.py`; `cognition.yaml` L27–28 |
| Link loss, recovery, retention | None | — |

### 24.3 AS DESIGNED — pipeline

**Figure SW-33 — Event persistence and reporting pipeline (AS DESIGNED).** Requirements:
V2-DAT-001, -004…007, -011, -017.

```mermaid
flowchart LR
  subgraph JET["Jetson"]
    P1["Producers: dog_state_estimator,<br/>mission_manager, safety_supervisor,<br/>battery_monitor, host_monitor"]
    P1 --> RB1["Record builder<br/>identifier, times, validity,<br/>schema version, config identity"]
    RB1 --> SP1["Persistent bounded spool<br/>priority discard, loss accounting"]
    SP1 --> F1["record_forwarder"]
  end
  subgraph PI["Raspberry Pi"]
    P2["Producers: acoustic_monitor,<br/>thermal_camera, host_monitor"]
    P2 --> RB2["Record builder"] --> SP2["Persistent bounded spool"] --> F2["record_forwarder"]
    F2 -->|"IF-ROS-39 batch"| ES["event_store<br/>single writer<br/>validate, de-duplicate,<br/>one transaction per batch"]
    ES --> DB[("SQLite database<br/>IF-FILE-03")]
    DB -->|"read-only"| DR["daily_report<br/>command-line program, no ROS"]
    DR --> RF["Report files<br/>HTML and JSON"]
    RF --> RA["report_access<br/>read-only static server,<br/>local interface"]
  end
  F1 -->|"IF-ROS-39 batch over Wi-Fi,<br/>acknowledged by identifier"| ES
  ES -->|"IF-ROS-40 store status"| SUPX["safety_supervisor readiness,<br/>operator_gateway"]
  RA -->|"IF-HTTP-02"| BR["Browser"]
```

SQLite is retained as the foundation (TS-05): it needs no server, is already used, and the write
rate is small (AN-18). There is one store, on the Pi, with one writer process. No replication and
no cloud storage are introduced. Raw sensor media are never stored (V2-SYS-008): the snapshot
feature and its placeholder files are removed.

### 24.4 Record classes

| Class (V2-DAT-002) | Producer | Content | Rate |
|---|---|---|---|
| Dog state sample | Estimator | The state dimensions of §21.4 at a time | Every `P-DAT-04` (5 s) while detected, 60 s otherwise, and on change |
| Spatial observation | Estimator | Valid map position, uncertainty, frame, map identity, range, basis | Low-rate samples while valid |
| Activity interval | Estimator | A span of constant presence or motion state: dimension, value, basis, start, end | On change; split at 60 s (`P-DAT-05`) |
| Acoustic episode | Acoustic monitor (episode parts); estimator (attribution annotation by episode identifier) | Bounds, window counts, peak class-set score, relative level, flags; attribution | On close; parts every 60 s |
| Loud-noise event | Acoustic monitor | Bounds, peak relative level, level above background, clipping flag | On event |
| Thermal candidate summary | Thermal camera | Per interval: frames valid, candidates, largest area, peak contrast | Per minute while candidates exist |
| Coverage interval | Estimator, sensor nodes, host monitors | A span during which a capability was in one availability state | On change; split at 5 min |
| Mission record | Mission manager | Request, authorization, step results, observation episodes, outcome with reason, budgets used | On event |
| Health event | Supervisor, battery monitor, host monitors, store | Faults, latches and clears, power-policy changes, restarts, link changes, pruning, periodic snapshot | On change; snapshot every `P-DAT-07` (60 s) |
| Runtime identity | Host monitors | §30.5 | At start |
| Lost-record account | Forwarders, store | Class, count, time span, cause of records known to be lost | On loss |

Intervals are written when they close or split, never open-ended. After a crash at most one split
length of state is missing, and nothing is invented to fill it.

### 24.5 Schema and data model

**Figure SW-32 — Structured data model (AS DESIGNED).** Requirements: V2-DAT-002, -003, -009.

```mermaid
erDiagram
  RECORD {
    text record_id PK "UUID, assigned once by the producer"
    text record_class "one of the classes of 24.4"
    int schema_version "version of the payload schema"
    text source_host
    text source_node
    text boot_id "identifier of the producer process start"
    int source_seq "monotonic per node and boot"
    text t_start_utc "acquisition start, UTC"
    text t_end_utc "acquisition end, UTC"
    text validity "VALID, DEGRADED, or a class-specific value"
    text data_source "PHYSICAL, SIMULATED, MOCK, REPLAY"
    text config_identity_id FK
    text mission_id "optional"
    text payload "JSON, validated against the class schema"
    text ingested_utc
    text batch_id FK
  }
  CONFIG_IDENTITY {
    text config_identity_id PK "hash of the identity content"
    text repo_commit
    text profile
    text cad_baseline
    text calibration_identity
    text model_identities
    text map_identity
    text interface_version
    int override_active
  }
  INGEST_BATCH {
    text batch_id PK
    text forwarder
    text received_utc
    int accepted
    int duplicates
    int rejected
  }
  META {
    text key PK
    text value "schema version, creation time, clean-shutdown marker"
  }
  MIGRATION {
    int version PK
    text applied_utc
    text description
  }
  CONFIG_IDENTITY ||--o{ RECORD : "in force when produced"
  INGEST_BATCH ||--o{ RECORD : "delivered"
```

| Topic | Design | Requirement |
|---|---|---|
| Envelope and payload | Fixed envelope columns for everything that selection and aggregation need; a class-specific JSON payload validated against a versioned schema file at ingestion. Reports parse payloads in the program, so no database JSON extension is required | V2-DAT-003 |
| Identifier | A UUID created once when the record is built and stored in the spool; retransmissions carry the same identifier | V2-DAT-004 |
| Provenance | Host, node, process-start identifier and a per-process sequence number. Gaps in the sequence reveal records lost before they reached a spool | V2-DAT-007 |
| Time | Acquisition start and end in UTC, ISO 8601 with fractional seconds; local time appears only in presentation, with the zone recorded in the report | V2-DAT-019 |
| Validity and uncertainty | Envelope validity; payload carries per-value validity, uncertainty, coordinate frame and map identity where applicable | V2-SYS-006 |
| Scores | Raw, per source, named as scores | V2-COG-010 |
| Configuration identity | Reference to an identity row; includes whether a temporary override was active | V2-CFG-006 |
| Data source | `PHYSICAL` in the operational store. Simulated, mock and replay records go to a separate database file and are refused by the operational store | V2-SIM-006 |
| Association | Records of one mission share `mission_id`; episode parts and attribution share the episode identifier in the payload; observation episodes reference the track identifier | — |
| Single-dog assumption | Every dog-related payload carries the identity-assumption field and the multiple-detections flag | V2-SYS-005 |
| Schema version | Stored in `META`; migrations forward-only and listed in `MIGRATION`; the report program refuses a version it does not support | V2-DAT-009 |
| Existing database | Not migrated. V2 starts a new database file; the old `dog_events` data has no acquisition times, validity or coverage and cannot be converted into V2 records. Whether an old file on the Pi is kept is an operational matter outside this document | — |

### 24.6 Ingestion, transactions, recovery and retention

| Topic | Design | Requirement |
|---|---|---|
| Writer | `event_store` is the only process that opens the database for writing; the report program opens it read-only | V2-DAT-001 |
| Batch | A forwarder sends up to 200 records per call, at most once per second, normally every 5 s (`P-DAT-03`), immediately for mission and fault records | — |
| Transaction | One batch is one transaction: insert-or-ignore on `record_id`, batch row, commit; WAL journal with full synchronous commits. The response lists accepted and duplicate identifiers and is sent only after the commit | V2-DAT-004, -005 |
| Invalid record | Rejected individually with a reason; counted; the rest of the batch is committed | — |
| Interrupted write | An uncommitted transaction is rolled back by SQLite at the next open; the forwarder never received an acknowledgement and resends | V2-DAT-005 |
| Start-up | Integrity check; schema version check; clean-shutdown marker examined. If the marker is missing a health event records the interruption | V2-DAT-006; V2-OPS-012 |
| Damaged database | The file is renamed into a quarantine directory, a new database is created, and a health event and a lost-record account state the affected period as unknown | V2-DAT-006 |
| Retention | Records older than `P-DAT-01` (180 days, provisionally accepted by the owner, OQ-06 and PC-09) and, if the size cap is reached, the oldest records are deleted once a day; the pruning is itself recorded. Report files, spools and quarantined files are kept independently; their retention limits are a deferred refinement (DFR-08) | V2-DAT-008 |
| Storage medium | The durability of a commit depends on the Pi's storage device honouring flushes, which is not characterized for the installed medium [UNV] | — |

### 24.7 Inter-host loss, buffering and lost-record accounting

| Topic | Design |
|---|---|
| Spool | One per host: a small local SQLite file owned by the forwarder, bounded in records and bytes (`P-DAT-02`). Producers hand records to the forwarder on the same host; a record is in the spool before the producer continues |
| Delivery | At-least-once: the forwarder deletes a record from the spool only after the store acknowledges its identifier. Retries use back-off. Duplicates are suppressed by the store |
| Overflow | When the spool is full the forwarder discards in a fixed order, lowest value first: periodic state samples, thermal summaries, spatial samples, health snapshots; then closed intervals; never, until last, mission records, faults and lost-record accounts. Every discard updates a lost-record account (class, count, time span) that is itself delivered with the highest priority |
| Pi unreachable from the Jetson | Jetson records spool; the Pi's own producers continue into the store. The console shows the spool level. An active mission ends and a new mission is not started (V2-SAF-021, C14) |
| Store down on the Pi | Both spools fill; behaviour as above |
| Persistence-loss policy during a mission (PC-08) | A mission continues while its records can be held reliably: the store acknowledges, or the Jetson spool is below its high-water mark (80 % of `P-DAT-02`). When the spool reaches the high-water mark, or the spool itself fails, the mission ends `ABORTED_SYSTEM_FAILURE` with the reason *persistence lost*, so that mission and fault records are not discarded. Stationary sensing and spooling continue |
| What cannot be accounted | A producer or host that dies before a record is built. The per-process sequence and the coverage intervals expose the resulting gap as unobserved time, never as observed inactivity. More detailed data-loss accounting is a deferred refinement (DFR-07) |

### 24.8 AN-18 — Data persistence: record generation and storage

1. **Objective.** Estimate record counts, storage growth and write load, to confirm that a single
   SQLite store on the Pi is adequate and to size retention and spools.
2. **Governing relation.** Records per day = Σ<sub>classes</sub> (rate × active time). Storage per
   day = records × mean stored size.
3. **Inputs.** Record rates of §24.4 [PRO]; mean stored size 0.6–1.0 kB per record including
   indices [estimate, not measured]; daily operating pattern: **not provided** [N/P].
4. **Status.** An estimate from design rates and assumed duty; nothing is measured.
5. **Assumptions.** Three illustrative days, chosen only to bracket the result.
6. **Representative numbers** [DER].

| Class | Light day (4 h powered, dog seen 0.5 h) | Typical day (12 h powered, dog seen 2 h) | Bound (24 h powered, dog seen continuously) |
|---|---|---|---|
| Dog state samples | 570 | 2 040 | 17 280 |
| Spatial observations (one per 10 s while valid) | 180 | 720 | 8 640 |
| Activity intervals | 60 | 300 | 1 440 |
| Coverage intervals | 230 | 680 | 1 300 |
| Acoustic episodes and loud-noise events | 80 | 300 | 1 000 |
| Thermal summaries | 240 | 720 | 1 440 |
| Mission records | 60 | 150 | 300 |
| Health events and snapshots | 500 | 1 490 | 2 900 |
| **Records per day** | **≈ 1 900** | **≈ 6 400** | **≈ 34 000** |
| **Storage per day** | 1–2 MB | 4–7 MB | 20–34 MB |

   Retention of 180 days: about 0.2–1.2 GB for light to typical use; up to about 6 GB at the
   bound. Average write rate: below 0.1 records per second typical, 0.4 at the bound; with 5 s
   batching, at most one committed transaction per forwarder every 5 s in normal operation.
   A Jetson spool of 20 000 records holds about three typical days, or about 14 hours at the bound.
7. **Limitations.** Sizes are estimates. The capacity and endurance of the Pi's storage medium are
   not recorded [N/P]. The operating pattern is the owner's.
8. **Consequences for the design.** One SQLite store is adequate by a wide margin; no server
   database is justified. Sampling periods are parameters, so storage can be traded against
   resolution. Retention by age needs a size cap as a second bound. The spool bound is expressed
   in records and bytes, with accounting on overflow.
9. **Comparison with raw media.** One hour of 16 kHz mono audio alone is about 115 MB; the
   structured-records decision (V2D-MD-06) is what keeps the store at megabytes per day.
10. **Outstanding.** Measured record sizes and counts from simulation and from operation; the
    storage medium and its free capacity; commit latency on the Pi.

### 24.9 AN-19 — Reporting: validity-aware interval aggregation and observation coverage

1. **Objective.** Define the report's quantities so that every reported duration is supported by
   records, and unknown time is reported as unknown.
2. **Definitions.** For a local day D = [t₀, t₁):

| Quantity | Definition |
|---|---|
| Monitoring time M | Union of coverage intervals in which the estimator was running, clipped to D |
| Visual coverage C<sub>v</sub> | Union of coverage intervals with RGB-D `VALID`, clipped to D |
| Detected time T<sub>det</sub> | Union of presence activity intervals with value `DETECTED` |
| Not detected while sensing was valid | C<sub>v</sub> − T<sub>det</sub> |
| Visually unobserved time | \|D\| − C<sub>v</sub> |
| Moving, stationary, motion-unknown | Unions of motion activity intervals by value, inside T<sub>det</sub>; T<sub>det</sub> = T<sub>mov</sub> + T<sub>sta</sub> + T<sub>unk</sub> |
| Acoustic coverage C<sub>a</sub> | Union of coverage intervals with acoustic `VALID` |
| Barking episodes | Number of distinct episode identifiers whose start lies in D; total episode duration; split by attribution value. An episode that crosses midnight is counted, with its whole duration, on the day of its start; finer allocation across days is a deferred refinement (DFR-06) |
| Loud-noise events | Number and list |
| Locations | Share of valid spatial-observation samples per operator-defined zone; "no zone" for samples outside all zones |

3. **Aggregation rule.** Intervals are clipped to the day, merged by a sweep over their sorted end
   points, and summed. **No interval is extended beyond its recorded end**, no state is carried
   across a gap, and overlapping intervals of one dimension are an error that is reported in the
   data-quality section.
4. **Inputs.** Records only. Zones from site configuration, which may be tracked in the repository
   (owner decision OQ-04; V2-DAT-020).
5. **Status.** Proposed; the existing report does the opposite (§24.2).
6. **Assumption.** Producers close and split intervals as specified (§24.4).
7. **Representative example** [illustrative data].

| Records of the day | Result |
|---|---|
| RGB-D valid 09:00–12:00 and 14:00–15:30 | Visual coverage 4 h 30 min; visually unobserved 19 h 30 min |
| Presence detected 09:10–09:50 and 14:20–14:45 | Detected 1 h 05 min; not detected while sensing was valid 3 h 25 min |
| Motion inside detected time: moving 12 min, stationary 38 min, unknown 15 min | Reported as three separate figures; 15 min are not assigned to either state |
| Three episode identifiers, 34 s in total, one co-occurrent | "3 barking episodes (total about 34 s, resolution about 1 s); 1 while a dog was in view, 2 unattributed. The source of a bark cannot be identified" |

   The existing method, applied to the same day, would credit up to 300 s to whatever state was
   last logged before each gap, count `NOT_FOUND` rows as observation, and report the number of
   `BARKING` rows as a bark count.
8. **Limitations.** Coverage states that a sensor was valid, not that the dog was within its field
   of view: "not detected while sensing was valid" includes all the time she was simply elsewhere.
   The report says this in words. Location shares are shares of *samples where she was seen with a
   valid position*, not of her day.
9. **Consequences for the design.** Report sections (V2-DAT-012): identification (date, time zone,
   configuration and schema identity, generation time); monitoring and coverage; observed presence;
   observed motion; unknown and unobserved time; locations; barking episodes with the attribution
   statement; loud-noise events; missions and outcomes; faults and availability; data gaps and
   lost-record accounts; limitations. Barking is never given as a count of barks (V2-DAT-014).
   No generative model is involved (V2-DAT-015). The program is deterministic: fixed ordering,
   fixed formatting, no clock reads other than the generation stamp, so that the same database and
   configuration give byte-identical content apart from that stamp (V2-DAT-011).
10. **Scheduling.** A host timer runs the program after local midnight for the previous day; at
    each run it also generates any missing day inside the retention window; the operator can
    request any day on demand (V2-DAT-016). Report generation reads the database and commands
    nothing.
    **Outstanding:** agreement of report figures with independently logged ground truth in the
    end-to-end validation (§32).

### 24.10 Engineering characterization capture

Raw data capture (audio clips, images, thermal frames, depth, serial lines) is needed to set the
provisional thresholds of §18 to §21. It is not an operational function (V2-DAT-018):

| Property | Rule |
|---|---|
| Availability | Only in the two commissioning profiles, only when explicitly enabled per session |
| Storage | A separate directory tree, never the operational database; not served by report access |
| Identification | Each capture session has a manifest: purpose, time, configuration identity, sensors, operator |
| Privacy | Captures are private working data and are never committed to the public repository (EBR-F07) |
| Operational profiles | Contain no capture code path |

### 24.11 Report access

A static, read-only file server on the Pi, bound to the local network interface, serving the
report directory only (V2-DAT-017). It has no control function and no write path. The console links
to it (V2-HMI-009). The existing FastAPI server inside a ROS node, bound to all interfaces, is not
retained.

### 24.12 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Schema files and version | `billiebot_reporting` | Engineering-authorized |
| Sampling periods, split lengths `P-DAT-04`, `-05`, `-07` | Producer parameter files | Restart |
| Retention, size cap `P-DAT-01`; spool bounds `P-DAT-02`; batching `P-DAT-03` | Reporting and common parameter files | Restart |
| Report time, time zone `P-DAT-06` | Site configuration | Runtime |
| Zones | Site configuration, bound to a map identity | Operator data |

### 24.13 IMPLEMENTATION GAP

IG-089 direct database writes from a subscription callback with no ingestion contract; IG-090 a
single state-row table with naive local times and no typed records, coverage, mission or health
data; IG-091 snapshot placeholders enabled; IG-092 fabricated positions and placeholder rooms in
tracked configuration; IG-093 durations extrapolated across gaps; IG-094 bark count from state
rows; IG-095 single-minute report trigger, ROS dependency and missing report content; IG-096 no
buffering, loss accounting, recovery, retention or tests. IG-069 covers the report server.

### 24.14 VERIFICATION STATUS

No evidence exists; the existing logger and report have no tests. Objectives SVO-DAT-001 to -020.
Almost all are verifiable offline against synthetic record sets (aggregation, idempotency,
recovery from an interrupted write, quarantine, retention), with link-loss behaviour in mocked
integration and report accuracy in the end-to-end validation.

---

## 25. Operator interface

### 25.1 Purpose and requirements

Give the operator one small local console for requesting and cancelling missions, supervising,
seeing status and faults, requesting a software stop and re-authorizing; with RViz as the
engineering visualization tool and Foxglove as an approved means of viewing telemetry. The
workstation is the owner's MacBook Pro (OQ-03). Requirements: V2-HMI-001 to -010; V2-SAF-008, -009.

### 25.2 AS IMPLEMENTED

There is no operator console. Interaction is through ROS command-line tools and visualization
tools: `/set_mode` and `/e_stop` are open services; RViz and the visualization guide in
`docs/md/` (historical reference: `docs/md/FOXGLOVE_GUIDE.md` at commit `30073c4`, removed in EBR
Prompt 5) are engineering aids; the report server is the only web element (§24.2). Nothing
represents an operator session, operator presence or supervision.

### 25.3 AS DESIGNED — console implementation

Result of TS-09: a single local web page served by `operator_gateway` on the Jetson.

| Aspect | Design |
|---|---|
| Structure | One process on the Jetson: a ROS node plus a small HTTP and WebSocket server. One static page with no external resources, so that it works without Internet access (V2-SYS-011) |
| Workstation | The owner's MacBook Pro, the sole intended operator workstation (OQ-03, [APP]), with a current browser on the local network; no ROS installation is needed for the console. Tablet, phone and other workstations are not acceptance targets |
| Transport | HTTP for the page; one WebSocket for status push, heartbeat and requests |
| Binding | The local network interface only; the port and address are site configuration |
| Sessions | One **controlling** session at a time, created by an explicit operator action, identified by a random session identifier issued by the supervisor through the gateway. Additional connections are view-only |
| Access control | A passphrase from untracked site configuration is required to open a controlling session [PRO]. This establishes **logical command ownership** and protects against accidental control on a controlled home network (AS-08). It is not complete access-control enforcement and not a security boundary: the passphrase travels without transport encryption, and any participant on the network that can reach the DDS domain could publish to ROS interfaces directly (§23.10). Further hardening is deferred (DFR-05). No passphrase or credential is stored in the repository |
| Scope | Exactly the functions in the table below, which are those of V2-HMI-001 and -009. No map editor, no video, no tuning panels, no history browser, no comprehensive dashboard (V2-HMI-010). The initial-pose and route-selection steps use a simple map view because localization requires them. Telemetry viewing beyond the console is done in Foxglove or RViz, which need no new dashboard |
| Failure | If the gateway stops, sessions end; the supervisor sees the heartbeat stop and applies the supervision-loss response. The gateway restarts automatically and comes back with no session |

**Console functions (V2-HMI-001).**

| Function | Element | Backing interface |
|---|---|---|
| Supervision | Open and close the session; connection state and heartbeat round-trip time; optional non-blocking attention reminder (§25.4) | IF-ROS-21, -22 |
| Readiness | Per capability (motion, navigation, RGB-D, thermal, acoustic, persistence, reporting), each with blocking reasons | IF-ROS-25 |
| Motion status | The six distinctions shown side by side, never merged (V2-HMI-004): command accepted; mission authorized; software motion authorization and active source and envelope; motor power — **not sensed**; command acknowledged by firmware; measured wheel motion | IF-ROS-05, -17 |
| Battery | Voltage with uncertainty, validity, calibrated or not, policy state | IF-ROS-16 |
| Links | Console–Jetson link and Jetson–Pi link as two separate indicators (V2-HMI-008) | Heartbeat round trip; IF-ROS-41 |
| Localization | Map selection by identity; initial pose entry or confirmation; validity | IF-ROS-28 |
| Mission | Request patrol or search on a route; status, active waypoint, budgets; cancel | IF-ROS-37, -38 |
| Manual drive | Hold-to-run controls that send commands only while held (10 Hz) | IF-ROS-02, -20 |
| Software stop | Always visible, in every state, labelled "Software stop — not an emergency stop" (V2-HMI-003) | IF-ROS-18 |
| Faults | Latched faults with code, time, cause text and what the operator must check | IF-ROS-17 |
| Re-authorization | §25.5 | IF-ROS-19, -20 |
| Dog state | The state dimensions as text, with ages; the multiple-detections flag; proximity hold with the "area clear" confirmation | IF-ROS-35 |
| Reports | Link to report access (V2-HMI-009) | IF-HTTP-02 |
| Shutdown | Request an orderly software shutdown; the notice that the battery bus stays energized | §15.8 |

### 25.4 Supervision contract

**Operating concept** [APP, OQ-02 resolution, §3.4]. BillieBot operates only while the owner is
physically nearby. The owner may watch the robot directly, view telemetry in Foxglove or on the
console, or move away from the MacBook Pro while staying nearby. The owner does not operate the robot
unattended. The software is **not** required to verify the owner's presence or attention. The
software supervision condition is that the robot keeps communicating with the designated operator
workstation; loss of that communication inhibits motion and ends or faults the active mission. This
is a **connectivity-based supervision contract supported by the owner's operating assumption of
nearby human supervision**. It is not a hardware safety device.

| Element | Definition | Status |
|---|---|---|
| Establishment | Only by the operator opening a controlling session on the console from the MacBook Pro. An SSH connection, an RViz window, a Foxglove session, a view-only page or a ROS command-line tool does not establish supervision (V2-HMI-002) | [APP] V2D-AD-05, OQ-02 |
| Heartbeat | Every 0.5 s an application-level heartbeat travels on the console's WebSocket; the gateway forwards it as IF-ROS-21. It shows that the path workstation → network → gateway → supervisor is alive. It does **not** show human attention, physical presence, obstacle clearance, an electrical stopping capability or that any DD-01 prerequisite is met | `P-HMI-01` [PRV] first-pass |
| Connectivity time-out | No valid heartbeat for 2.0 s, or the controlling session closed, while a lease is active ⇒ `FLT-SUP-LOSS`: motion inhibited, active mission ended, fault latched (§23.5, §23.7). With no lease active the session simply ends | `P-HMI-01` [PRV] first-pass |
| Attention | No attention confirmation is required. No continuous hold-to-enable is required for autonomous patrol or search. The operator need not stay seated at the MacBook Pro or keep the console in the foreground. An optional **non-blocking** reminder (about every 300 s while motion is authorized) may be shown; ignoring it has no effect on authorization | [APP] OQ-02; `P-HMI-02` [PRV], optional |
| Manual driving | Unchanged: hold-to-run controls send commands only while held, and the arbiter discards manual commands older than the command-freshness limit. This is command freshness for manual motion, not an attention check | [PRO] §23.3 |
| Console in the background | The initial approach is the page heartbeat. Browsers may throttle timers in hidden or background pages, and that behaviour is browser- and version-dependent and not guaranteed. If, on the MacBook Pro, the heartbeat stays within the time-out while Foxglove or another application is in the foreground, the page heartbeat is the V2 mechanism. If it does not, implementation may evaluate a simple alternative — for example generating the heartbeat in a worker, a server-initiated ping answered by the page, or a small workstation-side heartbeat process — without adding a substantial application or networking subsystem. Throttling is never relied on as a means of proving or enforcing attention. A late heartbeat causes a nuisance supervision fault (an availability problem), never continued motion | [PRO]; characterization SC-16 |
| Round-trip time | Measured on the heartbeat and displayed; a degraded link is shown before it fails | [PRO] |
| Restoration | Restoration of the connection does not resume motion or a mission and does not clear the latch. The operator reviews and clears the fault and makes a new explicit request (§25.5) | [APP] |
| Operator responsibilities assumed by the software design | To remain physically nearby whenever motion may occur, able to observe the robot; to request a software stop or cancel when needed; to judge the area clear before confirming the release of a proximity hold (the confirmation is refused while a current valid observation places the dog inside the proximity radius). The operator's physical actions around powered hardware are defined by the Integration Plan, not here | [APP] operating assumption (AS-02) |
| What supervision is not | It is not a safety device, does not make the software stop an emergency stop, and does not satisfy any DD-01 prerequisite (§23.9) | [APP] |

Loss of the **operator connection** and loss of the **Jetson–Pi link** are different conditions
(V2-HMI-008), detected by different means and shown by different indicators. The first is a
class A fault when motion is authorized (latched). The second ends an active autonomous mission in an
orderly way and blocks new missions without latching a safety fault (V2-SAF-021, §29.3).

### 25.5 Re-authorization workflow

After any latched fault (V2-HMI-005):

1. **View.** The console lists each latched fault with its code, time, cause text and the condition
   that must hold before it can be cleared.
2. **Resolve.** The operator deals with the cause. The console shows, per fault, whether the cause
   is still present.
3. **Clear.** The operator clears each fault explicitly. The supervisor refuses a clear whose cause
   persists and says why. A session must be open.
4. **Request.** With all latches clear the system is in `MONITORING`. Motion requires a new explicit
   request: manual drive, or a new mission. An aborted mission is never resumed.

The mission manager has no part in steps 3 and 4 other than receiving a new request (V2-MSN-017).

### 25.6 RViz and other engineering tools

RViz remains the engineering visualization tool (V2D-SA-06): map, scan, costmaps, transforms,
paths, the dog position and keep-out. An RViz configuration without goal or pose tools is provided
for operational profiles, and the navigator's goal topic is remapped so that a tool cannot inject a
goal (V2-HMI-007). Whether RViz on the documented workstation can reach the robot's DDS domain is
unverified; nothing in the operator workflow depends on it. Initial-pose entry is done on the
console, not in RViz.

### 25.7 Configuration ownership

| Parameter | Owner | Class |
|---|---|---|
| Heartbeat and connectivity time-out `P-HMI-01`; optional reminder `P-HMI-02` | Safety parameter file | Engineering-authorized |
| Manual command rate `P-HMI-03` | Gateway parameter file | Restart |
| Bind address, port, passphrase | Untracked site configuration | Operator data |

### 25.8 IMPLEMENTATION GAP

IG-066 no operator console, with mission and stop control through open services; IG-067 no
supervision session or workstation-connectivity heartbeat; IG-068 visualization tools able to inject
navigation goals and velocity commands; IG-069 a report server bound to all interfaces without
access restriction, inside a ROS node.

### 25.9 VERIFICATION STATUS

No element exists. Objectives SVO-HMI-001 to -010: demonstration of each console function against
the mocked stack; supervision-loss timing by test with a controlled link interruption; a check on
the MacBook Pro that the heartbeat stays within the time-out with the console window in the
background (SC-16); inspection of texts for the terms required and forbidden by V2-SAF-013.

---

# Part IV — Cross-cutting engineering design

## 26. Configuration and calibration architecture

### 26.1 Purpose and requirements

Translate the accepted Option C+ groundwork (EBR-F03) into a runtime architecture in which every
parameter has one owner, every consumer receives the same effective value, and the identity of the
configuration in force is known and recorded. Requirements: V2-CFG-001 to -012; V2-MOB-003;
V2-PWR-003; V2-SAF-022 (association with the physical qualification record).

### 26.2 AS IMPLEMENTED

| Aspect | Finding | Evidence |
|---|---|---|
| Calibration layers | `tools/calibration/` implements the precedence `temporary_override > accepted_calibration > nominal` as an offline library with a parameter registry, validation rules and tests. **No runtime integration exists**: no node or launch file calls it | `calibration_layers.py`; `parameter_registry.yaml` |
| Registry content | Six parameters: wheel radius, wheel separation, encoder counts per revolution, battery divider ratio, ADC reference voltage, IMU orientation | `parameter_registry.yaml` |
| Registry owners | The battery parameters name the Motor Nano path as nominal owner (`base_driver.yaml` ratio 6.0; a literal 5.0 V in `base_bridge.py`), which contradicts the Sensor Nano being the sole source | same; IG-025 |
| Accepted calibration | The file `hardware/calibration/accepted_calibration.yaml` is defined by the groundwork and **does not exist**. No value is accepted | — |
| Overrides | An environment variable or `*.calibration-override.yaml` (ignored by Git), with mandatory reason, author, creation and expiry | `.gitignore` L235–236 |
| In-file calibration slots | `geometry.yaml` has calibration slots that are null and stay null by owner decision of 2026-12-01 | `geometry.yaml` |
| Operational configuration | Package YAML files read as ROS parameters. Duplicated physical values with different defaults (wheel separation 0.298 in code, 0.31 in the file); a declared and unused parameter; a personal absolute path; unknown keys are silently ignored by the parameter mechanism | §13.2, §18.2, §21.2 |
| Protected files | Five operational configuration and launch files that V2 must change are byte-protected under `ebr-strict` (§16.6) | `tools/validation/` |
| Site data in the repository | Network peer addresses, a residential map and placeholder room rectangles are tracked. The owner accepts residential maps, site network configuration and personal paths in the public repository (OQ-04); only the placeholders are a defect | IG-070, IG-071 (closed by OQ-04); IG-092 |
| Configuration identity | None | — |

### 26.3 Ownership model and change classes

**Authorities.**

| Kind of parameter | Nominal authority (one owner) | Accepted calibration authority | Temporary override |
|---|---|---|---|
| Geometry and frames | `billiebot_description/config/geometry.yaml` [APP, CAD baseline] | Accepted calibration file, per registry entry | Allowed, registry parameters only |
| Drive and measurement calibration (N, k, V<sub>ref</sub>, signs record, boresights) | Registry nominal values, re-homed to their V2 owners | Accepted calibration file | Allowed, registry parameters only |
| Firmware constants (frame period, auto-stop, baud rates, record rates) | Firmware source; mirrored in the host as constants bound to a firmware identity | — | Not allowed |
| Safety timing and authorization conditions | Safety parameter file in `billiebot_safety` | — | **Not allowed** (V2-CFG-006) |
| Motion envelopes | Envelope file in `billiebot_safety` | — | Not allowed |
| Software tuning (thresholds, filters, rates) | The parameter file of the owning package | — | Not allowed through the calibration mechanism; changed by a tracked commit |
| Mission configuration (routes, waypoints, budgets within bounds, zones, degraded-monitoring policy) | Site configuration (§26.6); may be tracked (OQ-04) | — | — |
| Site and network data | Site configuration; may be tracked (OQ-04) except secrets, which are never tracked | — | — |
| Physical qualification | The PQR (§23.9; IF-FILE-04), owner-accepted, versioned | — | Not overridable; it states which registry parameters may be overridden |
| Models | Profile manifest (asset and hash) | — | — |

**Change classes (V2-CFG-008).**

| Class | Code | Meaning | Examples |
|---|---|---|---|
| Runtime-adjustable | RT | May change while running, by the operator, with a record | Report time zone; console display options |
| Restart-required | RS | Takes effect at the next start; no requalification | Sampling periods; device names; channel selection |
| Requalification-required | RQ | A change invalidates verification evidence that depends on it | Envelopes; detection, fusion and acoustic thresholds; geometry; calibration; budgets |
| Engineering-authorized | EA | Changed only by a reviewed change to tracked files; never by site configuration or override | Safety timing; authorization conditions; firmware-bound constants; schemas |

No parameter that affects motion is runtime-adjustable.

### 26.4 Runtime resolution

**Figure SW-34 — Option C+ configuration resolution at launch (AS DESIGNED).** Requirements:
V2-CFG-001…006, -009.

```mermaid
flowchart TB
  N["Nominal layer<br/>geometry.yaml, registry nominal values,<br/>package parameter files"] --> R
  A["Accepted calibration layer<br/>hardware/calibration/accepted_calibration.yaml<br/>owner-accepted, bound to a CAD baseline tag"] --> R
  O["Temporary override layer<br/>local, untracked, attributed, expiring,<br/>registry parameters only"] --> R
  S["Site configuration<br/>network, map, routes, zones; may be tracked;<br/>secrets in an untracked local file"] --> R
  Q["Physical qualification record<br/>owner-accepted, versioned"] --> R
  R{"Resolver, at launch<br/>schema validation, unknown keys are errors,<br/>precedence override > accepted > nominal,<br/>cross-parameter constraints"}
  R -->|"any error"| F["Resolution fails<br/>motion-capable nodes do not start,<br/>status FLT-CFG"]
  R -->|"success"| E["Effective parameter set<br/>generated override files, not tracked,<br/>protected files untouched"]
  R -->|"success"| I["Configuration identity<br/>hash, layer provenance per value,<br/>override active or not"]
  E --> ND["Nodes on this host<br/>nominal file, then generated file"]
  E --> NV["Nav2 parameters<br/>limits generated from the envelope"]
  E --> XD["Robot description arguments<br/>calibrated frames, if accepted"]
  I --> RI["Runtime identity IF-ROS-26<br/>and every record"]
  I --> QM["PQR match: firmware applicability,<br/>configuration identity, permitted overrides<br/>(readiness only; never a start-up failure)"]
  ND --> CK["Each node reports the identity it loaded<br/>the supervisor compares them"]
```

| Topic | Design | Requirement |
|---|---|---|
| Where it runs | A resolver program run by each host's bring-up before any node starts (TS-11). It reuses the existing layer library | V2-CFG-003 |
| Output | A set of generated parameter files in an untracked runtime directory, passed to each node **after** its nominal file so that later values win; arguments for the description; a generated Nav2 parameter overlay; and an identity file (IF-FILE-01) | V2-CFG-003 |
| Protected files | Never rewritten. A calibrated value reaches a node through the generated file. Structural changes that an overlay cannot express (launch composition, new nodes) are made in new files where practical; a protected file changes only with explicit authorization (OQ-05 hybrid governance) | CAD policy |
| Consistency | r, b, N, k, V<sub>ref</sub>, envelopes and frames each appear once in the effective set; every consumer is given that value. No node carries a private default for a physical parameter: a missing value is a start-up error, not a fallback | V2-CFG-004 |
| Cross-parameter constraints | Checked by the resolver: time-out ordering of AN-08; body envelopes consistent with the wheel limit (AN-03); navigation limits equal to the envelope; minimum commanded speed above the firmware's minimum effective target; near-dog envelope not above the normal one; budgets inside their bounds | V2-NAV-016; V2-MOB-019 |
| Schema validation | Every tracked and site configuration file has a schema; unknown keys, wrong units, non-finite or out-of-range values are errors | V2-CFG-009 |
| Provenance | For each effective value the identity file states the layer it came from and, for accepted calibration, the record (procedure, evidence, acceptance) | V2-MOB-003 |
| Identity | A hash over the effective set, the layer files, the schema versions and the site configuration identifiers (not the content of the secrets file). Published by each host, compared by the supervisor (interface and configuration compatibility between hosts), stamped on every record. A separate *motion-relevant* identity (calibration, geometry, envelopes, timing) is what the PQR names | V2-DEP-004; V2-SAF-022 |
| PQR association | The resolver loads and validates the PQR and reports whether it matches the running firmware applicability and motion-relevant configuration identity. A mismatch makes the operational modes unavailable (C6, §23.4); it is not a resolution failure, so that the system can still start, sense and run commissioning activities | V2-SAF-022 |
| Both hosts | Each host resolves from the same tagged source and the same accepted-calibration file; a mismatch between the two identities' shared part blocks mission readiness | V2-IF-005 |

### 26.5 Invalid, stale and temporary values; allowed change conditions

| Situation | Handling | Requirement |
|---|---|---|
| Accepted calibration bound to a different CAD baseline tag (stale) | Resolution error | V2-CFG-005 |
| Accepted calibration record incomplete, non-finite, wrong unit, outside its plausible range, or for an unknown parameter | Resolution error | V2-CFG-005 |
| No accepted value for a parameter | Nominal value is used and the identity marks it *nominal*. Functions that require an accepted value refuse to run: non-zero closed-loop motor commands without the PQR sign qualification (V2-MOB-016); **all operational motion, manual included,** without battery calibration (V2-PWR-003, -013); IMU fusion without the orientation record (V2-NAV-007) | — |
| Temporary override present and valid | Applied; identity carries `override_active` with author, reason and expiry; every record produced carries the flag; the console shows it with the remaining validity. The precedence `temporary_override > accepted_calibration > nominal` is unchanged | V2-CFG-006 |
| Override expired at launch | Ignored with a warning (existing groundwork behaviour); the value falls back to the next layer, which changes the configuration identity | — |
| **Override expires during operation** (Revision 1, SR-10) | The effective values are **not** changed while the robot runs: no geometry, calibration or control value is swapped during motion. Instead, if the override is motion-relevant, the supervisor stops renewing the lease at expiry (`CND-CFG-EXPIRED`, class B, all operational sources): manual motion stops, an active mission ends `ABORTED_SYSTEM_FAILURE` with the reason *configuration expired*, and no motion is authorized until the configuration is resolved again at a restart (with the override renewed by its author, or with the next layer) and the operator makes a new explicit request. An expiring override of a parameter that is not motion-relevant is only flagged | V2-CFG-012 |
| Override names a parameter outside the registry, or a safety, envelope or firmware-bound parameter | Resolution error | V2-CFG-006 |
| A historical or candidate value (for example k = 5.7012, V<sub>ref</sub> = 4.573 V, N = 1970) | Remains evidence. It enters the accepted layer only through a recorded owner acceptance; this document accepts none | V2-CFG-007 |
| Change to an RQ or EA parameter | By a tracked commit; the verification objectives that depend on the parameter (§32) return to *not verified* | V2-CFG-008 |

### 26.6 Site configuration

A site-configuration layer on each host holding: DDS peer addresses and domain; console bind
address and port; time zone; maps with their identity files; routes, waypoints, scan patterns,
permitted stops and the degraded-monitoring policy per map identity; report zones; the bad-pixel
mask and other per-unit assets. **Owner decision OQ-04 (Revision 1):** residential maps, site
network configuration and personal filesystem paths are accepted in the public repository, so this
layer **may be tracked**; the existing tracked site files stay where they are, and no removal or
history rewrite is planned. **Secrets are never tracked:** the console passphrase and any other
credential, token or key live in a separate untracked local file referenced by the site
configuration (V2-DAT-020; V2-OPS-010). Site configuration cannot contain RQ or EA parameters other
than mission budgets inside tracked bounds.

### 26.7 Consolidated engineering parameter register

This register is **descriptive**. It is not read by any software and is not a second configuration
source (V2-CFG-002); the owner named in each row is the authority. "Existing" is the value in
source or configuration at the inspection commit [IMP] or a historical value [HIS]. "Proposed" is
[PRV] unless marked. Class codes as in §26.3. "Open" states what is still needed. Last column:
**Q** = the unresolved value blocks operational qualification only; **—** = no blocking effect.
**No parameter in this register blocks approval of the design**: for each, the architecture, the
validity conditions and the verification approach are defined.

**Mobility (owner: motion-envelope and driver parameter files; calibration registry).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-MOB-01 | Wheel radius r; scales speed and odometry | 0.034 m [APP nominal] | 0.034 m nominal | RQ | Calibration procedure and acceptance | Q |
| P-MOB-02 | Wheel separation b; scales rotation | 0.310 m [APP nominal]; 0.298 code default | 0.310 m nominal; code default removed | RQ | as above | Q |
| P-MOB-03 | Encoder counts per wheel revolution N | 2000 [HIS, V1] | **TBD** by calibration; 2000 as nominal | RQ | VO-07 | Q |
| P-MOB-04 | Motor and encoder signs with the verification record | All +1 [IMP], unverified | **TBD**; record required | EA | VO-06 | Q |
| P-MOB-05 | Firmware frame period; auto-stop | 0.033 s; 0.5 s [IMP firmware] | Bound to firmware identity | EA | VO-01 | Q |
| P-MOB-06 | Driver cycle | 30 Hz | 30 Hz | EA | Jitter on the Jetson | — |
| P-MOB-07 | Command freshness limit | 0.5 s | 0.25 s | EA | Scheduling jitter | Q |
| P-MOB-08 | Serial reply time-out; consecutive-failure limit | Up to 0.5 s blocking; none | 20 ms; 5 | EA | Transaction time distribution | — |
| P-MOB-09 | Boot wait after opening the Motor Nano port | None | 2.5 s | EA | Reset and bootloader duration of the installed Nano | Q |
| P-MOB-10 | Wheel-speed limit v<sub>w,max</sub> | None | 0.25 m/s | RQ | Wheel-speed capability versus voltage and load | Q |
| P-MOB-11 | Normal envelope (v, ω) | 0.3 m/s; 1.0 rad/s (Nav2) | 0.20 m/s; 0.8 rad/s | RQ | Stopping distance; controller behaviour | Q |
| P-MOB-12 | Near-dog envelope and radius | None | 0.10 m/s; 0.5 rad/s; 2.0 m | RQ | Operating experience; Billie's dimensions now approximate (OQ-01 resolved), detailed characterization deferred (DFR-03) | Q |
| P-MOB-13 | Manual envelope | None | 0.15 m/s; 0.6 rad/s | RQ | — | Q |
| P-MOB-14 | Linear and angular acceleration limits | 2.5 m/s²; 3.2 rad/s² (Nav2) | 0.5 m/s²; 1.5 rad/s² | RQ | Accelerations the PID follows without saturating | Q |
| P-MOB-15 | Driver per-cycle bound on wheel-target change | None | Twice the smoother's limit per cycle | RQ | — | — |
| P-MOB-16 | Minimum effective wheel target | Not handled | 3 counts per frame [DER, firmware]; navigation minimum speed set above it | EA | Breakaway behaviour | — |
| P-MOB-17 | Odometry noise coefficient k<sub>w</sub> | Zero covariance | **TBD**; conservative placeholder | RQ | Characterization on floor types | Q |
| P-MOB-18 | No-motion and uncommanded-motion detection | None | ≥ 6 counts/frame commanded and < 1 measured for 1.0 s; ≥ 3 counts/frame for 0.3 s while inhibited | EA | False-alarm rate | Q |

**Power (owner: power-policy file; calibration registry).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-PWR-01 | Divider ratio k | 6.0 nominal [IMP]; 5.7012 from the owner's resistor measurements (issue #44) [OWN, HIS], consistent with the bench DMM/A0 ratios 5.696–5.703 (§15.2) | **TBD** by accepted calibration | RQ | VO-23 | Q |
| P-PWR-02 | ADC reference V<sub>ref</sub> | 5.0 V nominal [IMP]. Historical: Nano 5 V rail **measured** ≈ 4.650 V and apparently used at run time in UT-BAT-01 [HIS, inferred from the recorded points]; ≈ 4.573 V is an **inferred effective reference** consistent with the recorded points, not a direct measurement (§15.2) | **TBD**, on the Jetson port | RQ | VO-23, VO-22 | Q |
| P-PWR-03 | Settle time; record freshness; link time-out | 2.5 s wait (bench); none | 3.0 s; `B` 1.0 s, `S` 3.0 s, `I` 0.1 s; 3.0 s | RQ | Partial-power behaviour (VO-24) | Q |
| P-PWR-04 | Plausible voltage range | None | 7.5–13.2 V | RQ | — | — |
| P-PWR-05 | Warning threshold | 10.5 V [HIS]. *Hypothetical:* with the nominal constants on the characterized hardware it would act at ≈ 9.13 V actual [DER] | **TBD** by AN-07 | EA | VO-16, -17, -18, -20, -21, -23; battery limits | Q |
| P-PWR-06 | Critical threshold | 9.9 V [HIS]. *Hypothetical:* ≈ 8.60 V actual with the nominal constants [DER] | **TBD** by AN-07 | EA | as above | Q |
| P-PWR-07 | Shutdown-request threshold and hold time | None | **TBD** by AN-07 | EA | Host shutdown durations | Q |
| P-PWR-08 | Filter and persistence | None | Median 5 s; 10 s warning; 5 s critical; fast path 1 s; latching | RQ | Sag under load steps | Q |
| P-PWR-09 | Response bound to loss of battery validity while moving (Revision 1: **no grace allowance**; the Revision 0 10 s grace is withdrawn) | None | ≈ 1.4 s from the last valid record to the end of the lease (record freshness 1.0 s + supervisor cycle + lease validity 0.30 s), §15.5 | EA | `B`-record gap distribution, IMU re-initialization pauses (SC-17) | Q |

**Navigation (owner: navigation parameter files; generated overlay).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-NAV-01 | Goal tolerances | 0.25 m; 0.25 rad | Retained provisionally | RQ | Localization accuracy | Q |
| P-NAV-02 | Recovery retries per goal; attempts per waypoint | Nav2 default tree | 2; 2 | RQ | — | — |
| P-NAV-03 | Localization validity bounds | None | σ<sub>xy</sub> ≤ 0.15 m; σ<sub>yaw</sub> ≤ 0.15 rad; pose age ≤ 2.0 s | RQ | AMCL covariance behaviour in the home | Q |
| P-NAV-04 | Scan freshness | None | 0.5 s | EA | Lidar rate (not recorded) | Q |
| P-NAV-05 | Dog keep-out radius (also the line-of-sight target exclusion radius, §22.7); persistence before the explicit empty update | None | 0.5 m; 5 s | RQ | Checked against Billie's approximate half-length 0.305 m (AN-11); detailed characterization deferred (DFR-03) | Q |
| P-NAV-06 | Proximity-hold radius; release distance and time | None | 0.6 m; 0.9 m for 3 s | RQ | as above | Q |
| P-NAV-07 | Rotation-scan clearance | None | Circumscribed radius 0.311 m + 0.15 m | RQ | — | — |
| P-NAV-08 | Collision-monitor stop and slow-down zones | None | Stop: footprint + 0.10 m ahead; slow-down: + 0.40 m | RQ | Lidar response; stopping distance | Q |
| P-NAV-09 | Inflation radius | 0.55 m | Retained provisionally | RQ | — | — |
| P-NAV-10 | Consecutive skipped waypoints ending the mission | None | 3 | RQ | — | — |

**Mission (owner: mission parameter bounds in `billiebot_mission`; values in site configuration).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-MSN-01 | Mission duration budget | None | 30 min | RQ | Endurance (VO-21) | Q |
| P-MSN-02 | Patrol observation budget | None | 60 s | RQ | Owner preference | — |
| P-MSN-03 | Patrol detection cooldown | None | 120 s | RQ | — | — |
| P-MSN-04 | Search observation budget | None | 300 s | RQ | Owner preference | — |
| P-MSN-05 | Detection evaluation time; maximum per leg | None | 5 s (confirmed for 1.0 s); 3 | RQ | Detector behaviour | — |
| P-MSN-06 | Navigation leg time budget | None | 120 s | RQ | Route lengths | — |
| P-MSN-07 | Repositionings per observation | None | 2 | RQ | — | — |
| P-MSN-08 | Minimum interval between repositionings | None | 20 s | RQ | — | — |
| P-MSN-09 | Maximum repositioning path length | None | 5 m | RQ | — | — |
| P-MSN-10 | Observation standoff; minimum standoff; candidates | 1.0–1.5 m approach standoff | 2.0 m; 1.5 m; 16 | RQ | AN-12 trials (provisional observation geometry, not a qualified clearance) | Q |
| P-MSN-11 | Reacquisition time | None | 10 s | RQ | — | — |
| P-MSN-12 | Inadequacy time before repositioning | None | 10 s | RQ | — | — |
| P-MSN-13 | Scan pattern: step, yaw rate, settle, dwell | None | 30°; ≤ 0.4 rad/s; 1.0 s; 1.5 s | RQ | Detector field of view | — |
| P-MSN-14 | Adequacy band: range, bearing | None | 1.2–3.0 m; ± 12° | RQ | AN-13 (Billie side-on needs ≈ 0.9 m) | Q |
| P-MSN-15 | Pose-selection bounds: feasible candidates sought; maximum planner queries; snapshot validity | None | 3; 6; 1.0 s | RQ | Planner load on the Jetson | — |

**Safety supervision and operator interface (owner: safety parameter file; engineering-authorized).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-SAF-01 | Lease renewal period | None | 0.10 s | EA | Jitter | — |
| P-SAF-02 | Lease validity | None | 0.30 s | EA | Jitter | Q |
| P-SAF-03 | Freshness limits of authorization inputs (§23.4) | None | As tabulated | EA | Input rates on the targets | Q |
| P-SAF-04 | Tracking bound for `FLT-BASE-TRACK` | None | Measured exceeds target by 50 % + 6 counts/frame, or opposite sign, for 0.3 s | EA | PID tracking characterization | Q |
| P-SAF-05 | Publisher check period on IF-ROS-03 | None | 1.0 s | EA | — | — |
| P-SAF-06 | Stop-confirmation time | None | 3 s | EA | Stopping time | Q |
| P-HMI-01 | Heartbeat period; connectivity time-out (first-pass values retained by the owner, OQ-02) | None | 0.5 s; 2.0 s | EA | Heartbeat delivery with the console in the background (SC-16); jitter over the home network (SC-12) | Q |
| P-HMI-02 | Optional non-blocking attention reminder interval (Revision 1: the mandatory 120 s confirmation is withdrawn) | None | ≈ 300 s, or disabled; never an authorization condition | RT | Owner preference | — |
| P-HMI-03 | Manual command rate | None | 10 Hz, hold-to-run | RS | — | — |

**Perception (owner: detector, thermal and acoustic parameter files; profile manifest for models).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-PER-01 | Detector score threshold | 0.5 | Retained provisionally | RQ | Precision and recall | Q |
| P-PER-02 | Detector model identity | Unreported; personal path | Asset with hash | RQ | Asset management | Q |
| P-PER-03 | Depth region scale; depth limits | 0.5; 0.1–5.0 m | 0.5; 0.35–5.0 m | RQ | Minimum depth of the configured mode | — |
| P-PER-04 | Depth uncertainty model (σ<sub>d</sub>) | None | 0.5 px | RQ | Depth noise on a furred target | Q |
| P-PER-05 | Depth validity limits (pixel count, spread) | None | **TBD** by characterization | RQ | as above | Q |
| P-PER-06 | Detector frame rate | 5 Hz | 5 Hz | RS | Latency on the Jetson | — |
| P-PER-07 | Maximum range for a valid metric position | 5.0 m (depth limit) | 3.0 m | RQ | Disparity resolution | Q |
| P-THM-01 | Sensor refresh; frame rate | 8 Hz; 4 Hz | Retained | RS | Bus speed on the deployed Pi | — |
| P-THM-02 | Contrast threshold | Absolute 30–40 °C | 3.0 °C above background | RQ | Contrast of Billie; false candidates | Q |
| P-THM-03 | Minimum region area | 8 pixels (pooled) | 4 connected pixels | RQ | as above | Q |
| P-THM-04 | Background statistic | None | Frame median | RQ | — | — |
| P-THM-05 | Boresight to the colour camera; evaluability range | None | CAD nominal ± one pixel; 3.0 m | RQ | Boresight measurement | Q |
| P-THM-06 | Association gate | Co-occurrence in 10 s | Box + (IFOV + tolerance + parallax); 0.5 s; yaw rate < 0.1 rad/s | RQ | Corroboration rates | Q |
| P-THM-07 | Bad-pixel mask | None | Per device | EA | Device data | — |
| P-THM-08 | Bus, address, bus speed | Declared, unused | Honoured; speed in deployment | RS | VO-26 | — |
| P-AUD-01 | Window; hop | 0.975 s; 0.5 s by timer | 15 600; 7 800 samples | EA | — | — |
| P-AUD-02 | Dog-vocalization class set | Seven top-class names | Set over the class map, excluding broad parents and human classes | RQ | Labelled data | Q |
| P-AUD-03 | Positive-window thresholds | 0.3 (top class) | 0.3 on; 0.2 off | RQ | Labelled data | Q |
| P-AUD-04 | Episode gap; split length | None | 2.0 s; 60 s | RQ | Billie's barking pattern | Q |
| P-AUD-05 | Loud-noise margin; background window | None | 15 dB; 30 s | RQ | Gain-control behaviour | Q |
| P-AUD-06 | Clipping flag threshold | None (0.1 % bench criterion) | 0.1 % of samples | RQ | Clipping-free gain | Q |
| P-AUD-07 | Processing energy gate | −40 (relative) | Retained, no semantic role | RS | — | — |
| P-AUD-08 | Channel selection | Channel 1 of 2 | Retained provisionally | RS | Channel content (VO-27) | Q |
| P-AUD-09 | Direction-of-arrival enable | Always read | Off by default | RS | Validation | — |
| P-IMU-01 | IMU covariances | Bench values [HIS] | Retained provisionally; unused until VO-25 | RQ | VO-25 | — |

**Cognition, data and timing (owner: estimator, reporting and timing parameter files).**

| ID | Parameter and significance | Existing | Proposed | Class | Open | Blocks |
|---|---|---|---|---|---|---|
| P-COG-01 | Confirmation rule | Per-frame flag | 3 of 5 valid frames | RQ | Detector false-positive behaviour | Q |
| P-COG-02 | Detection age limit; map-position age for repositioning | None | 0.6 s; 2.0 s | RQ | — | — |
| P-COG-03 | Coasting and loss time | None | 2.0 s | RQ | Detection continuity | Q |
| P-COG-04 | Association gate | None | 1.0 m; 15° | RQ | — | — |
| P-COG-05 | Motion thresholds, window, persistence, settle time | None | AN-16 values | RQ | Position time series of Billie | Q |
| P-COG-06 | Multiple-detection overlap limit | None | Intersection over union 0.3; 3 of 5 frames | RQ | — | — |
| P-COG-07 | Robot yaw-rate limit for a valid map position; stationary definition | None | 0.2 rad/s; measured wheel speed zero | RQ | Timing accuracy (AN-10) | Q |
| P-COG-08 | Acoustic co-occurrence margin | None | 2 s | RQ | — | — |
| P-DAT-01 | Retention by age; size cap | None | 180 days (provisionally accepted, OQ-06 / PC-09); cap from the storage medium | RS | Storage capacity | — |
| P-DAT-02 | Spool bounds and discard order | None | 20 000 records or 50 MB per host; order of §24.7 | RS | — | — |
| P-DAT-03 | Batch size and period | Per-row commit | ≤ 200 records; 5 s nominal | RS | Commit latency | — |
| P-DAT-04 | State sample period | 60 s or on transition | 5 s detected; 60 s otherwise | RS | — | — |
| P-DAT-05 | Interval split length | None | 60 s; coverage 5 min | RS | — | — |
| P-DAT-06 | Report generation time; time zone | 23:55, exact minute | After local midnight, with catch-up; zone in site configuration | RT | — | — |
| P-DAT-07 | Health snapshot period | None | 60 s | RS | — | — |
| P-TIM-01 | Cross-host clock offset bound | None | 20 ms | EA | Achievable offset over the home Wi-Fi | Q |
| P-TIM-02 | Offset measurement period and maximum age | None | 10 s; 60 s | EA | — | — |
| P-TIM-03 | Host resource budgets (§28.3) | None | Allocations of §28.3 | RQ | Measurement on the targets | Q |

**Environment: Billie's approximate dimensions (owner: this register; source: owner measurements,
OQ-01; Revision 1).** These are approximate owner measurements [OWN]. They are inputs to analysis,
not qualified maximum animal dimensions and not obstacle-detection evidence; the owner may supply
more accurate values later.

| ID | Quantity | Owner measurement | SI value | Used in | Class | Blocks |
|---|---|---|---|---|---|---|
| P-ENV-01 | Standing height to back, H<sub>standing</sub> | 10 in | 254 mm | AN-11 (lidar plane 252 mm: not assumed to intersect); AN-13 | RQ | — |
| P-ENV-02 | Lying height, H<sub>lying</sub> | ≈ 5 in | ≈ 127 mm | AN-11 (below the plane) | RQ | — |
| P-ENV-03 | Body length, L<sub>body</sub> | 16 in | 406.4 mm | AN-12, AN-13 | RQ | — |
| P-ENV-04 | Body width, W<sub>body</sub> | ≈ 6 in | ≈ 152.4 mm | AN-11; SW-38 | RQ | — |
| P-ENV-05 | Nose-to-tail extent, L<sub>total</sub> | ≈ 24 in | ≈ 609.6 mm | AN-11 (keep-out margin); AN-12, AN-13 | RQ | — |

### 26.8 IMPLEMENTATION GAP

IG-097 no runtime integration of the calibration layers; IG-098 no accepted-calibration file and no
acceptance procedure for the V2 parameters (signs record, battery constants, boresights); IG-099
duplicated physical defaults, dead and unvalidated keys, no schemas; IG-100 no configuration
identity and no cross-consumer consistency check; IG-101 mission placeholders in tracked files and
no site-configuration mechanism (tracked site data itself is accepted, OQ-04). IG-025 covers the
registry owners; IG-116 the physical qualification record.

### 26.9 VERIFICATION STATUS

| Evidence | Establishes | Does not establish |
|---|---|---|
| Offline tests of `tools/calibration` [HIS; development container and CI] | Precedence, validation rules, ownership checks of the library | Any runtime behaviour |
| CAD baseline guard and its mutation tests [HIS; CI] | The 18 protected files equal the tagged baseline; the guard detects changes | Correctness of the values on the robot |

Objectives SVO-CFG-001 to -012.

---

## 27. Timing, synchronization and communications

### 27.1 Purpose and AS IMPLEMENTED

Give every observation a meaningful age, keep the two hosts' clocks comparable, and define what
happens when messages are late or missing. Requirements: V2-OPS-006, -007; V2-IF-002, -004, -009;
V2-COG-012.

| Aspect | AS IMPLEMENTED | Evidence |
|---|---|---|
| Sensor stamps | Publication or post-read time in the detector, thermal and audio nodes | §18.2, §19.2, §20.2 |
| Republication | `dog_locator` replaces the stamp with the current time | `dog_locator.py` L55 |
| Fusion | Local monotonic receipt time; message stamps ignored | `state_fusion.py` L103–113 |
| Records | Naive local wall time of the Pi at receipt | `dog_logger.py` |
| Clock synchronization | Nothing in the repository configures or checks it | — |
| Freshness | No consumer enforces a maximum age, except the base command time-out | — |
| Link loss | Not detected by any node | — |

### 27.2 Acquisition time per source

| Source | Acquisition time (AS DESIGNED) | Clock | Principal error | Status |
|---|---|---|---|---|
| Wheel encoders | Host time at the midpoint of the `e` transaction | Jetson | Serial and scheduling jitter, a few ms expected | [UNV] |
| Sensor Nano `B` | Host receipt time minus half the 200 ms averaging interval (§14.5) | Jetson | Delivery latency | [UNV] |
| Sensor Nano `I` | Host receipt time | Jetson | Delivery latency at 50 Hz | [UNV] |
| Lidar | Driver scan time | Jetson | One scan duration; rate not recorded | [N/P] |
| RGB-D detections | Camera capture time synchronized to the host by the SDK (§18.5) | Jetson | Synchronization accuracy of the installed SDK | [UNV] |
| Thermal frame | Midpoint of the two sub-page reads; half-spread ≈ 0.06–0.13 s reported | Pi | Sub-page interval | [DER] |
| Audio window | t₀ + sample index / f<sub>s</sub>; bounds exact in the sample domain | Pi | Anchor t₀; clock drift between the audio device and the host | [UNV] |
| Dog state | Time of the newest evidence used; each dimension carries its own | Jetson | — | [PRO] |

Processing and publication times are measured and reported separately as latency. No node
replaces an acquisition time (V2-IF-002).

### 27.3 AN-09 — Sensor timing: acquisition rates, latency and freshness

1. **Objective.** Bound the age of information at the point where it is used, and set freshness
   limits that are consistent with source rates.
2. **Governing relation.** Age at use = (acquisition-to-publication latency) + (transport) +
   (wait for the consumer's cycle) + (hold time inside the consumer's validity window). A freshness
   limit must exceed the source period with margin for jitter, and should be at least two source
   periods so that one lost message does not invalidate the stream.
3. **Inputs.** Rates [HIS or IMP]: detector 5 Hz; thermal 3.93 Hz; acoustic windows 2.05 /s;
   battery records 5 Hz; IMU 50 Hz; odometry 30 Hz; lidar rate not recorded. Latencies on the
   targets: **not measured** [UNV].
4. **Status.** Limits are provisional; latencies are placeholders to be replaced by measurement.
5. **Assumptions.** Same-host transport below 5 ms; Wi-Fi transport below 50 ms in normal
   conditions [assumption, UNV].
6. **Budget** [DER from the provisional limits].

| Chain | Source period | Freshness limit (periods) | Consumer cycle | Worst-case age when used | Used for |
|---|---|---|---|---|---|
| Detection → presence | 0.20 s | 0.6 s (3) | Event-driven | ≈ 0.6 s + latency | Mission transitions; proximity hold |
| Detection → dog state → supervisor (dog awareness) | 0.20 s | 1.0 s on IF-ROS-35 | 0.1 s | ≈ 1.1 s | Condition C12 |
| Valid map position → keep-out | 0.20 s | 2.0 s, then 5 s costmap persistence | 0.5 s | up to ≈ 7 s in the costmap | Path planning courtesy only |
| Valid map position → repositioning decision | 0.20 s | 2.0 s | 0.1 s | ≈ 2.1 s | Pose selection |
| Thermal candidates → corroboration | 0.25 s | 1.0 s (4); time gate 0.5 s to the detection | Per detection | ≈ 1.0 s + Wi-Fi | Corroboration only |
| Acoustic window → activity | 0.49 s | 2.0 s (4) | Per window | ≈ 2.0 s + Wi-Fi | Activity dimension; records |
| Battery record → power status → supervisor | 0.20 s | 1.0 s (5); 2.0 s on IF-ROS-16 | 0.1 s | ≈ 2.1 s; policy filter 5 s | Condition C5 |
| Scan → supervisor | Not recorded | 0.5 s | 0.1 s | ≈ 0.6 s | Condition C11 |
| Odometry → EKF → transforms | 0.033 s | EKF sensor time-out 0.1 s | 0.033 s | ≈ 0.07 s | Transforms |
| Operator heartbeat → supervisor | 0.5 s | 2.0 s (4) | 0.1 s | ≈ 2.1 s | Condition C1 |

7. **Uncertainty.** If the lidar's scan period is 0.2 s (a common figure for this class of device,
   not recorded for this unit), a 0.5 s limit is 2.5 periods and may be too tight; the limit is
   set after the rate is measured. Wi-Fi latency has a long tail that the assumption ignores.
8. **Consequences for the design.** (a) Every consumer enforces its limit (V2-IF-009) and reports
   the age it saw. (b) The proximity hold works with information up to about 0.6 s old: at the
   near-dog speed of 0.10 m/s the robot moves 0.06 m in that time, which is part of the reason the
   radius is not smaller. (c) The keep-out is a planning aid with multi-second staleness and is
   never described as protection. (d) Cross-host chains are used only for supporting evidence;
   no motion decision waits on Wi-Fi (§9.2).
9. **End-to-end observation age** is recorded: each dog-state sample carries the evidence times,
   so age at storage and at report time can be reconstructed.
10. **Outstanding.** Capture-to-publication latency of the detector on the Jetson; lidar rate;
    Wi-Fi latency distribution between the hosts; audio device clock drift; thermal read duration
    at the deployed bus speed.

### 27.4 Clock synchronization

| Topic | Design | Status |
|---|---|---|
| Reference | The Jetson is the time reference of the robot. The Pi disciplines its clock to the Jetson over the local network with a standard time-synchronization service. No Internet time source is required (V2-SYS-011) | [PRO] |
| Absolute time | Records are in UTC. Without Internet access the Jetson's own clock must be set and kept by its real-time clock; whether the installed unit keeps time across power cycles is not established. If the clock is implausible at start-up, the runtime identity carries `time_not_established`, records are flagged, and reporting readiness is false | [UNV] |
| Offset monitoring | `host_monitor` measures the Jetson–Pi offset and round-trip time every 10 s and publishes them (IF-ROS-41). The estimator uses cross-host evidence only when the measured offset is inside `P-TIM-01` and the measurement is fresh | [PRO] V2-OPS-006 |
| Bound | 20 ms [PRV]. The cross-host gates in this design are 0.5 s or wider, so the bound is conservative; it is set by what the network can achieve, to be measured | [PRV] |
| Time-outs | All time-outs and watchdogs use monotonic clocks and receipt times; none compares stamps from two hosts (V2-OPS-007) | [PRO] |
| Clock steps | A step of the wall clock does not affect time-outs; the estimator treats a jump in stamps as `TIME_INVALID` for the affected source | [PRO] |

### 27.5 Missing, delayed and queued messages; link-loss detection

| Topic | Design |
|---|---|
| QoS | As §11.3. Cross-host topics are reliable with bounded history, so an outage produces visible age and deadline misses, not unbounded queues |
| Delayed message | Accepted if inside the freshness limit, otherwise discarded and counted; never applied late |
| Out-of-order message | Discarded and counted (V2-COG-012) |
| Producer restart | Consumers see the documented restart behaviour of Table 11-2; nothing assumes continuity across a restart |
| Jetson–Pi link | Detected by liveliness of the Pi's node status (3.0 s [PRV]), the offset measurement's age and the record service's time-outs; shown as its own indicator, separate from the operator link; class B for the navigation source (`CND-PI-LINK`, C14): an active mission ends, nothing latches |
| Operator link | Detected by the heartbeat; class A when a lease is active |
| Domain | Fixed domain identifier and static peers from site configuration; multicast disabled (V2-OPS-010) |

### 27.6 Command latency

Covered by AN-08 (§23.8): 0.17 s for a software stop after the request reaches the Jetson, up to
0.5 s for the firmware layer, about 2.2 s for loss of the operator link.

---

## 28. Computing resource and performance budgets

### 28.1 Evidence position

**No CPU, GPU, memory, storage, latency or bandwidth measurement on the Jetson or the Pi is
available.** Everything in this section is an allocation, an estimate derived from design rates,
or a statement of what must be measured (V2-OPS-011). No benchmark figure is invented.

### 28.2 Platform compatibility

| Item | What is documented | Evidence | Assessment |
|---|---|---|---|
| ROS distribution | Humble on both hosts | `docs/md/INSTALLATION_AND_SETUP.md` | **Retained** (V2-DEP-011). No evidence supports a change |
| Jetson operating system | JetPack 6, Ubuntu 22.04, Humble installed natively | Same document; installed state not recorded | [UNV]. Ubuntu 22.04 is Humble's reference platform, so a native install is plausible; to be evidenced by a clean install |
| Pi 5 operating system | Humble "in a container" on the Pi | Same document | [UNV]. Ubuntu 22.04, Humble's platform, does not support the Pi 5 board natively; a 22.04 container on a newer host system is therefore the route to Humble on this hardware. The host system, container runtime and image are not recorded as a baseline |
| Mixed distributions (Humble on the Jetson, a newer distribution natively on the Pi) | — | — | **Not proposed.** It would avoid the container but would put two message-definition and middleware versions on one DDS domain; nothing justifies that risk |
| Hardware access from the Pi container | I²C for the thermal sensor through Blinka; USB audio through PortAudio; USB control through pyusb | Bench campaign ran the thermal and audio nodes [HIS]; the configuration used is not a recorded deployment baseline | [UNV]. Device pass-through, board detection inside a container and group permissions must be shown on the target |
| Python | 3.10 (Ubuntu 22.04) on both | Development container | [HIS] for the container; targets [UNV] |
| DepthAI | 2.32.0.0 pinned | Installs and imports in the arm64 development container [HIS] | On the Jetson: [UNV]. Device firmware and bootloader compatibility: [UNV] |
| NumPy | 1.26.4 pinned for binary compatibility with DepthAI and the TFLite runtime | Installation guide | Retained as a manifest constraint |
| TFLite runtime | A wheel for Python 3.10 on arm64 is claimed | Installation guide | [UNV] on the Pi container |
| Nav2 components | Velocity smoother and collision monitor are used by the design | Not in the existing launch files | Availability in the installed Humble binaries to be confirmed (TS-14) |
| BehaviorTree.CPP | 4.11.1 in the development image after a corrective rebuild (issue #55) | Development container | Needed only by Nav2 itself; the BillieBot behaviour-tree library is removed |
| CycloneDDS | Static peers, multicast disabled | `cyclonedds.xml` | **Retained** |
| Operator workstation | A Mac running ROS in a container is the documented development host | Installation guide | Console needs only a browser; DDS from that environment to the robot is [UNV] |

Compatibility is established only by clean-environment install, build, test and launch on each
target (V2-DEP-006). Being mentioned in a document does not count.

### 28.3 AN-17 — Computing resources: CPU, GPU, memory, storage and network

1. **Objective.** State where load is expected, allocate budgets against which measurements can be
   judged, and identify the measurements needed.
2. **Method.** Qualitative load classes from the design's rates and algorithms; allocations as
   fractions of each host; no absolute performance figures.
3. **Inputs.** Process inventory (§9.3); rates (§11); host capacities: memory and storage sizes of
   the installed units are **not recorded** [N/P].
4. **Status.** Estimate and allocation only.
5. **Assumptions.** The detector network runs on the camera's processor, not on the Jetson. No
   V2 function needs the Jetson's GPU. The acoustic model runs on the Pi's CPU at about two
   inferences per second.
6. **Allocation** [PRV; to be confirmed or revised by measurement].

| Host | Process group | Expected load class | Basis | Budget allocation (share of host CPU, sustained) |
|---|---|---|---|---|
| Jetson | Navigation container (planner, controller at 20 Hz, costmaps, AMCL, smoother, collision monitor) | **Highest** | Costmap updates and controller sampling | ≤ 40 % |
| Jetson | SLAM Toolbox (mapping mode only; replaces AMCL) | High, mapping sessions only | Scan matching, loop closure | inside the navigation allocation |
| Jetson | Detector host node | Low to medium | Receives results at 5 Hz; medium if depth frames are evaluated on the host | ≤ 10 % |
| Jetson | Motion chain (driver 30 Hz, arbiter, supervisor) | Low | Small messages, serial I/O | ≤ 5 %, with scheduling priority considered |
| Jetson | EKF, state publisher, lidar driver | Low | — | ≤ 10 % |
| Jetson | Estimator, keep-out, mission manager, gateway, forwarder, monitors | Low | 1–10 Hz rule evaluation | ≤ 10 % |
| Jetson | **Reserve** | — | Headroom for jitter of the motion chain | ≥ 25 % |
| Jetson | GPU | **None required** | No V2 workload | — |
| Pi | Acoustic monitor | Medium | Two model inferences per second | ≤ 30 % |
| Pi | Thermal camera | Low | I²C reads at 4 Hz | ≤ 10 % |
| Pi | Event store, forwarder, monitors | Low | Well under one transaction per second | ≤ 10 % |
| Pi | Daily report | Burst, once a day | Reads a day of records | Unconstrained; not time-critical |
| Pi | **Reserve** | — | — | ≥ 40 % |

   **Memory.** No leak-prone structure is unbounded by design: queues, spools, ring buffer and
   costmaps have fixed sizes. Budgets in bytes are not set until the installed memory sizes and
   baseline usage are measured.
   **Storage.** Event store 1–7 MB per day, at most about 34 MB per day (AN-18); logs and
   commissioning captures are separate and must be bounded by their own retention.
   **Participants.** About 17 DDS participants on the Jetson with navigation composed, against a
   configured limit of 33 (§9.4).
7. **Limitations.** Load classes are engineering judgement. The interaction of the navigation
   container with the 30 Hz motion chain under load is the main unknown, because AN-08 depends on
   scheduling jitter.
8. **Consequences for the design.** Navigation servers are composed to reduce participants and
   context switches; the motion chain is three small processes that can be given scheduling
   priority if measurement shows the need; SLAM and AMCL never run together; the detector rate
   stays at 5 Hz; no GPU workload is introduced; host monitors publish CPU, memory, storage,
   temperature and jitter so that budgets are checked continuously (IF-ROS-41).
9. **Electrical power implication.** Compute load is a battery load: the hardware design's planning
   envelopes are 23–41 W with sensors active and the robot stationary and 28–55 W in representative
   motion, of which the Jetson branch is 17–32 W [APP, HW §6.7, estimates]. Software choices that
   affect this are the Jetson's power mode, whether SLAM runs, and the detector rate. The design
   needs no high-power mode; the mode actually required is determined by measurement. A constant-
   power load draws more current as the pack voltage falls (AN-07).
10. **Outstanding.** Measured CPU and memory per process on both targets under the end-to-end
    scenario; controller and driver cycle jitter; detector latency; acoustic inference time;
    thermal read time; storage capacities; battery-side power per scenario (VO-20).

### 28.4 Network bandwidth

Estimates from message sizes and rates [DER; sizes approximate].

| Traffic | Direction | Estimate |
|---|---|---|
| Thermal candidates, 4 Hz | Pi → Jetson | ≈ 1–2 kB/s |
| Acoustic activity 2 Hz and events | Pi → Jetson | < 1 kB/s |
| Node and host status | Both | ≈ 2–3 kB/s |
| Safety status, if subscribed on the Pi | Jetson → Pi | ≈ 4 kB/s |
| Record batches | Jetson → Pi | ≈ 0.1 kB/s average; bursts of about 160 kB after an outage |
| Discovery and middleware overhead | Both | a few kB/s |
| **Operational cross-host total** | | **≈ 10–20 kB/s** (about 0.1–0.2 Mbit/s) |
| Console WebSocket | Jetson ↔ workstation | ≈ 5–10 kB/s |
| RViz, engineering sessions only (scan, costmaps, transforms) | Jetson → workstation | Order of 50–100 kB/s or more |
| For comparison: existing thermal image topic | Pi → Jetson | ≈ 12 kB/s, removed from operational profiles |

The operational load is small compared with any Wi-Fi link. The design's network risk is latency
and outage, not throughput (§27.3).

### 28.5 IMPLEMENTATION GAP and VERIFICATION STATUS

No resource measurement or budget exists (IG-108). Objective SVO-OPS-011; evidence comes only from
measurement on the targets.

---

## 29. Start-up, shutdown and degraded operation

### 29.1 Readiness contracts

Every operational node publishes `NodeStatus` (IF-ROS-23): state (`STARTING`, `READY`, `DEGRADED`,
`FAULT`, `UNAVAILABLE`), reasons, the configuration identity it loaded and its data source. The
supervisor derives readiness per capability and publishes it (IF-ROS-25). Readiness is information;
it authorizes nothing (V2-OPS-001, -002).

| Capability | Ready when |
|---|---|
| Motion (manual) | Both device roles verified; driver `INHIBITED` or `ACTIVE`; arbiter and supervisor ready; battery valid, fresh, calibrated, policy established and not critical; configuration resolved with no expired motion-relevant override; PQR valid, matching, recording the direction and sign qualification and authorizing `MANUAL` (§23.9) |
| Navigation | Motion ready; lidar ready with fresh scans; EKF and navigation servers active; map loaded with identity; localization valid |
| RGB-D | Detector ready, frames fresh |
| Dog awareness | RGB-D ready; estimator ready |
| Thermal; acoustic | The respective node ready on the Pi; link up; clock offset inside the bound |
| Persistence | Event store ready (integrity passed, schema compatible); Jetson forwarder connected; spool below its warning level |
| Reporting | Persistence ready; system time established; last scheduled report present or explained |
| Mission | Navigation, dog awareness and persistence ready; battery calibrated and `NORMAL`; PQR authorizing `MISSION`; Jetson–Pi link up; thermal and acoustic ready, or the mission's degraded-monitoring policy permits their absence; navigator idle; no latched fault |
| Commissioning activity | Not a readiness capability of the operational system: the commissioning tool checks its own activity authorization (§23.10) |

### 29.2 Start-up

The sequence is Figure SW-29 (§23.7). Per host, the bring-up package starts: the resolver; then the
drivers and platform nodes; then the supervisor; then the functional nodes. Properties:

- Nothing in start-up requests motion authorization or a mission. The supervisor's first mode after
  `STARTING` is `MONITORING` with no lease (V2-OPS-001).
- Lifecycle activation of navigation servers is not authorization (§17.3).
- Operational launch files have no mock argument (V2-SIM-002).
- The two hosts start independently and in any order; each capability becomes ready when its
  conditions hold.
- Passive processes may restart automatically; motion-chain processes return inhibited and, where
  §23.7 says so, latch (V2-OPS-009).

### 29.3 Degraded-operation table

**Owner-approved degraded-operation policy (PC-08, Revision 1). This table is the authoritative
statement of the policy; DG rows below and the other sections refer to it.** The owner favours
conservative termination over mission continuity. No automatic failover or self-healing is
introduced, unaffected stationary sensing continues where it can, and nothing resumes motion after
a latched fault.

| Failure | Initial V2 policy | Mechanism |
|---|---|---|
| Operator workstation connectivity lost | Inhibit motion; latch | `FLT-SUP-LOSS` (class A); mission `ABORTED_SAFETY` |
| Jetson failure | No authorized physical motion | All host layers stop; firmware auto-stop only (DG-03) |
| Motor Nano communication lost | Inhibit motion; latch | `FLT-BASE-COMM` / `FLT-BASE-RESTART` (class A) |
| Required battery measurement invalid | Inhibit operational motion; no grace | `CND-PWR-INVALID` (class B, all operational sources; §15.5) |
| Lidar unavailable | Abort the autonomous mission | `CND-LIDAR` (class B); `ABORTED_SYSTEM_FAILURE` |
| RGB-D unavailable | Abort the autonomous mission | `CND-DOG-AWARENESS` (class B); `ABORTED_SYSTEM_FAILURE` |
| Localization unavailable | Abort the autonomous mission | `CND-LOC` (class B); `ABORTED_SYSTEM_FAILURE` |
| Jetson–Pi communication lost | Terminate the active autonomous mission in an orderly way; continue unaffected passive sensing | `CND-PI-LINK` (class B, navigation source; no latch); `ABORTED_SYSTEM_FAILURE` |
| Thermal or acoustic subsystem failed | Report degraded monitoring; continue motion only under an explicitly established degraded-mission policy | `DEG-THERMAL`, `DEG-ACOUSTIC` (class C); mission policy `degraded_monitoring` = `END_MISSION` (default) or `CONTINUE_DEGRADED` (only if set in the validated mission configuration) |
| Database unavailable | Persistence-loss policy: end the mission if reliable recording cannot be maintained | `DEG-STORE` (class C); mission ends when the Jetson spool reaches its high-water mark or fails (§24.7) |
| Report generator unavailable | Continue structured observation collection | Health event only (DG-13) |

"Available" is what still functions. "Authorized" is what the supervisor still permits. The two are
different columns on purpose (V2-OPS-003).

| # | Failure | Detection | Immediate response | Remains available | Remains authorized | Recovery |
|---|---|---|---|---|---|---|
| DG-01 | Operator workstation connection lost | Heartbeat time-out 2.0 s | If a lease is active: `FLT-SUP-LOSS` latched, motion stopped, mission `ABORTED_SAFETY`. Otherwise the session ends | Sensing, dog state, logging, reporting | No motion | Reconnect, open session, clear latch, new request. Restoration alone resumes nothing |
| DG-02 | Pi communication lost | Status liveliness (3.0 s); offset measurement age; record service time-outs | `CND-PI-LINK`: navigation source withdrawn, active mission ends `ABORTED_SYSTEM_FAILURE` (authority revoked first, §22.10); thermal and acoustic dimensions unavailable; Jetson records spool; separate console indicator | Manual drive; RGB-based dog state; on the Pi: acoustic episodes, thermal summaries and storage continue locally | Manual source only; no mission (V2-SAF-021) | Link returns: spool drains, losses accounted; a new mission needs a new request |
| DG-03 | Jetson failure (crash, hang, power) | Pi sees Jetson statuses stop; operator sees the console stop | Motor Nano: firmware auto-stop after 0.5 s if still powered and running. If the Jetson's USB power drops, the Nano loses power and the bridge inputs are undriven (HF-06). Pi continues | Acoustic episodes, thermal summaries, storage, reports of stored data | Nothing motion-related | Restart; system returns `MONITORING`; interrupted mission recorded `ABORTED_RESTART` |
| DG-04 | Motor Nano reset or communication loss | Counter discontinuity; reply time-outs (`P-MOB-08`) | `FLT-BASE-RESTART` or `FLT-BASE-COMM` latched; odometry discontinuity flagged; localization must be re-validated | All sensing and logging | No motion. During a reset software controls nothing | Operator checks, clears, re-authorizes |
| DG-05 | Sensor Nano reset or loss | Sequence or time counter restart; no valid records | Battery state `UNKNOWN`/`UNAVAILABLE` after the settle and freshness times; IMU invalid; `CND-PWR-INVALID`: the lease is not renewed for any operational source, **no grace** (≈ 1.4 s, `P-PWR-09`); mission `ABORTED_SYSTEM_FAILURE` | Everything except battery state and IMU | No operational motion | Valid records return; then a new explicit request |
| DG-06 | OAK-D failure | No frames 1.0 s; device error | Presence `UNKNOWN`; `CND-DOG-AWARENESS`; navigation source withdrawn; mission `ABORTED_SYSTEM_FAILURE` | Lidar, localization, manual drive, thermal candidates (not evaluable), acoustic | Manual source only | Node restarts with back-off; new mission on request |
| DG-07 | Lidar failure | Scan stale 0.5 s | `CND-LIDAR`; navigation source withdrawn; mission `ABORTED_SYSTEM_FAILURE`; localization becomes invalid | Dog-state estimation, acoustic, thermal, logging | Manual source only, under supervision | Driver restart; re-localization by the operator |
| DG-08 | Thermal sensor failure | Node `UNAVAILABLE` or invalid frames | Corroboration `NOT_EVALUABLE`; coverage record; degraded monitoring reported. Mission per its degraded-monitoring policy: by default it ends `ABORTED_SYSTEM_FAILURE` (reason *degraded monitoring*); it continues, with records marked degraded, only under an explicit `CONTINUE_DEGRADED` setting | Everything else | Manual unchanged; missions per the policy | Node restart; a new mission needs a new request |
| DG-09 | Microphone failure | Device absent; overruns; node `UNAVAILABLE` | Acoustic dimension unavailable; coverage record; degraded monitoring reported; mission as DG-08 | Everything else | Manual unchanged; missions per the policy | Node restart; a new mission needs a new request |
| DG-10 | Invalid battery data (stale, out of range, implausible) | Validity logic (§15.5) | As DG-05. If the policy state was already `WARNING` or `CRITICAL`, that state is held | Everything else | As DG-05; `CRITICAL` stays latched | Valid data; operator for latched states |
| DG-11 | Localization loss | Covariance bounds, pose age, transform availability | `CND-LOC`; navigation source withdrawn; mission `ABORTED_SYSTEM_FAILURE`; map positions invalid | Presence, relative position, acoustic, thermal, logging | Manual source only | Operator re-localizes |
| DG-12 | Database failure | Integrity check; write error; disk full | Store `FAULT`; quarantine and new database where possible; persistence not ready; spools hold records. Persistence-loss policy: an active mission continues only while the Jetson spool is below its high-water mark, then ends `ABORTED_SYSTEM_FAILURE` (*persistence lost*) | All sensing; manual motion | Manual source; no new mission | Automatic after quarantine; otherwise operator; losses accounted |
| DG-13 | Report-generator failure | Non-zero exit; missing report file | Health event; console shows the report as missing; structured collection continues | Everything else | Unchanged | Retried at the next run; missed days regenerated |
| DG-14 | Software process restart | Node status `STARTING`; epoch or sequence change | Per §23.7: motion-chain processes latch or return inhibited; mission manager returns idle; passive nodes resume with unknown state | The rest of the system | No automatic resumption of motion or mission (V2-OPS-004) | Per process class |
| DG-15 | Power interruption | Clean-shutdown marker absent at next start | At restart: database recovery; interruption recorded; unknown interval in coverage; supervisor starts inhibited | — | Nothing until an operator request | Normal start-up. What the hardware did during the interruption is outside software knowledge |
| DG-16 | Motion-relevant temporary override expires | Override expiry time reached (one supervisor cycle) | `CND-CFG-EXPIRED`: lease not renewed for any operational source; mission `ABORTED_SYSTEM_FAILURE` (*configuration expired*); no value changed while moving | All sensing and logging | No operational motion until restart and re-resolution | Restart with a renewed override or the next layer; new explicit request (V2-CFG-012) |

### 29.4 Passive monitoring

With motion inhibited for any reason, including a latched fault, the system continues to sense,
estimate and record wherever inputs are valid (V2-OPS-005; V2D-AD-04). This is the `MONITORING`
mode and the normal resting condition of the robot. In it the detector observes its 39° field from
wherever the robot stands; motion state is evaluable (the robot is stationary); acoustic episodes
are recorded; coverage intervals say what was and was not observed. Nothing in `MONITORING`
initiates motion.

### 29.5 Shutdown and power interruption

Orderly shutdown (V2-OPS-008; V2-PWR-011): inhibit motion and end any mission; flush spools to the
store with a bounded wait; write the clean-shutdown marker; stop nodes; shut the Pi down, then the
Jetson (§15.8).

**Stopping software establishes nothing about physical power.** After a software shutdown the
battery bus is still energized unless the master switch is open: the converters, the divider and
the motor bridge remain connected. Shutting the Jetson down removes USB power from both Nanos, so
the Motor Nano's outputs become undriven with the bridge still powered (HF-06), and the Sensor
Nano is unpowered with its input driven (HF-10b). The order in which software stops is therefore
not a safe power-down sequence, and none is to be inferred from it. A justified physical sequence
is an integration-planning matter (VO-24; DD-01). The console's shutdown notice states that the
robot is still energized.

### 29.6 IMPLEMENTATION GAP and VERIFICATION STATUS

The existing launch files autostart navigation with no readiness contract and accept a mock
argument (IG-040, IG-109); no node publishes a status; no degraded behaviour is defined; no
shutdown coordination exists (IG-024). Objectives SVO-OPS-001 to -013: fault injection in mocked
integration for each row of §29.3, with the device simulators; physical confirmation only under
the Integration Plan.

---

## 30. Deployment and runtime identity

### 30.1 AS IMPLEMENTED

`tools/deployment/` records six profiles with root packages, launch entry points and external
dependencies, and computes dependency closures from the package manifests. It is explicitly
groundwork: not a deployment mechanism and not a qualification. Findings: the Pi profile's closure
is 9 of 11 packages because the single bring-up package depends on every package; several external
dependencies are imported and undeclared (§18.2, §20.2, §24.2); model files are not in the
repository and have no recorded hashes; the device rule file predates the second Nano and defines
no role names; there is no installation manifest, no runtime identity and no record of what is
installed on either host. Continuous integration runs offline checks only; there is no ROS build
in it.

### 30.2 Profiles

**Figure SW-35 — Deployment-profile architecture (AS DESIGNED).** Requirements: V2-DEP-001…003,
-008.

```mermaid
flowchart TB
  SRC["Tagged repository commit"] --> SEL["Selective checkout and build<br/>per profile, from the profile manifest"]
  MAN["Profile manifest<br/>package roots, external dependencies with versions,<br/>model assets with hashes, device rules, entry points"] --> SEL
  SEL --> JO["Jetson operational<br/>11 of 19 packages"]
  SEL --> PO["Pi operational<br/>6 of 19 packages"]
  SEL --> JC["Jetson commissioning<br/>12: operational + sensor_tests_jetson"]
  SEL --> PC["Pi commissioning<br/>7: operational + sensor_tests_pi"]
  SEL --> DV["Development<br/>all 19 packages, container"]
  SEL --> CI["CI and simulation<br/>no physical device access"]
  JO -.->|"mutually exclusive on the<br/>Motor Nano and Sensor Nano ports"| JC
  PO -.->|"mutually exclusive on the<br/>thermal and audio devices"| PC
  SITE["Site configuration per host<br/>(secrets kept untracked)"] --> JO
  SITE --> PO
  ACC["Accepted calibration and PQR<br/>tracked, owner-accepted"] --> JO
  ACC --> PO
  ACC --> JC
  JO --> RID["Runtime identity<br/>published and recorded at start"]
  PO --> RID
```

**Table 30-1 — Profile definition.** Package names without the `billiebot_` prefix.

| Profile | Target and environment | Package roots | Closure | Launch entry points | Configuration |
|---|---|---|---|---|---|
| Jetson operational | Jetson Orin Nano; Ubuntu 22.04; Humble native [UNV] | `bringup_jetson` | 11: interfaces, common, description, base, safety, navigation, perception_rgbd, cognition, mission, operator, bringup_jetson | `jetson_operational.launch.py` (localization mode); mapping mode as a launch argument that swaps AMCL for SLAM Toolbox | Tracked nominal; accepted calibration; site |
| Pi operational | Raspberry Pi 5; Ubuntu 22.04 container with Humble [UNV] | `bringup_pi` | 6: interfaces, common, perception_thermal, audio, reporting, bringup_pi | `pi_operational.launch.py`; host timer for `daily_report`; `report_access` service | Tracked nominal; site |
| Jetson commissioning | As Jetson operational | Operational roots + `sensor_tests_jetson` | 12: operational + `sensor_tests_jetson` (its edges to `base`, `safety`, `perception_rgbd` are inside the operational closure) | Per-device characterization launch files; the Motor Nano commissioning tool, each under an activity authorization (§23.10). **Never together with the operational entry point** | As operational, plus capture settings |
| Pi commissioning | As Pi operational | Operational roots + `sensor_tests_pi` | 7: operational + `sensor_tests_pi` | Thermal and audio characterization launch files with explicit capture | As operational |
| Development | Developer host, container `billiebot-dev` (Humble, arm64 or amd64) | All | 19 | Any, with `sim` | Synthetic site examples |
| CI and simulation | Hosted runner (offline checks today) and the simulation image | `tests` for mocked integration (closure 12: `tests`, `sim`, `safety`, `mission`, `cognition`, `operator`, `navigation`, `reporting`, `base`, `description`, `common`, `interfaces`); otherwise the package under test | By job | Offline tests; mocked-integration launch; Gazebo launch | Synthetic only |

**Table 30-2 — Profile dependencies and qualification.**

| Profile | External software (versions pinned in the manifest) | Models and runtime assets | Device permissions | Environment | Test dependencies | Qualification requires |
|---|---|---|---|---|---|---|
| Jetson operational | Nav2, SLAM Toolbox, robot_localization, rplidar driver, CycloneDDS; DepthAI 2.32.0.0; NumPy 1.26.4; pyserial; a small HTTP/WebSocket library | Detector model with hash; console page; RViz configuration | Role-named serial devices; lidar; camera USB rule; user in the serial group | DDS configuration path, domain, middleware selection — from site configuration | None installed | Clean install, build, unit tests, launch to `MONITORING` on the Jetson with the device simulators, then with devices; identity complete |
| Pi operational | CycloneDDS; Blinka and the MLX90640 library; PortAudio; a TFLite runtime; pyusb; SQLite; a templating library | YAMNet model and class map with hashes; report template; schemas; bad-pixel mask (site) | I²C and audio groups; USB rule for the microphone control interface; container device pass-through | As above | None installed | Clean install in the container image, build, unit tests, launch with devices; store integrity; report generated |
| Commissioning (both) | Operational + plotting and analysis libraries | Capture manifests | As operational | Capture directory | Test frameworks | As operational, plus the mutual-exclusion check (V2-DEP-008) |
| Development | Full development image | Synthetic assets | None physical | — | All | Build and full test suite |
| CI and simulation | Offline: Python tooling. Simulation: Gazebo image | Synthetic | **None** (V2-SIM-003) | — | All | Jobs pass; no job has device access |

The closure figures follow from the edge table of §10.3, recomputed recursively in Revision 1, and
are to be confirmed by the closure tool once the packages exist. Unit tests of the device-SDK
packages (`perception_rgbd`, `perception_thermal`, `audio`) run in the development profile or in a
CI job that installs that package's own dependencies; they are not pulled into the integration-test
closure. A closure calculation is not qualification (EBR-F09); clean-environment qualification of
each target profile remains required (V2-DEP-006).

### 30.3 Deployment mechanism

| Alternative | For | Against | Result |
|---|---|---|---|
| **(a) Tag-pinned selective source build per profile** | Builds on the existing groundwork; one repository; exact provenance from the tag; no packaging infrastructure | Build time on the targets; build tools on the targets | **Selected** (TS-08) |
| (b) Release bundles built off-target | Faster installs | A cross-build pipeline for two architectures-in-effect (native Jetson, Pi container) that one developer must maintain | Not justified now |
| (c) Debian packages | Standard, clean removal | Packaging and a repository to host; highest overhead | Not justified |
| (d) Containers on both hosts | Reproducible environment | On the Jetson it adds device and GPU-runtime pass-through for no benefit to V2; a platform change | Not adopted for the Jetson. On the Pi the container is retained because it is how Humble runs there at all (§28.2) |

Deployments are built from a tagged commit; an untagged or modified tree is flagged in the runtime
identity (V2-DEP-007). This document deploys nothing and qualifies nothing.

### 30.4 Device naming and permissions

| Device | Design | Status |
|---|---|---|
| Motor Nano, Sensor Nano | Role names (`/dev/billiebot/motor_nano`, `/dev/billiebot/sensor_nano`) created by device rules that match the **physical USB port path** on the Jetson, since two CH340 adapters may expose identical identifiers. The rule is necessary and not sufficient: a swapped cable defeats it, so each driver verifies the role by protocol before use (§12.2) | [PRO]; VO-11 |
| Lidar | The existing by-id name, unique while one adapter of that type is present | [IMP] retained |
| OAK-D | Existing vendor rule | [IMP] retained |
| Thermal sensor | I²C bus and address from configuration, honoured | [PRO] |
| Microphone | Audio device by name with a uniqueness check; a USB rule for the control interface so that no elevated privileges are needed | [PRO] |
| Exclusivity | An advisory lock on each serial device; operational and commissioning entry points refuse to start if the lock is held | V2-DEP-008 |

Port paths are properties of how the robot is cabled. They are site data, recorded in the site
configuration (which may be tracked, OQ-04) with a tracked template.

### 30.5 Runtime identity

Published once per host at start (IF-ROS-26) and stored as a record (V2-DEP-004, -005).

| Element | Source | Can it be established today? |
|---|---|---|
| Repository commit and tag; tree clean or modified | Build-time stamp from the checkout | **Mechanism: no** (not implemented). The information exists in Git |
| Deployment profile | Profile manifest used for the build | No (no manifest) |
| CAD baseline | Tag recorded in the protected baseline policy | **Yes**: `billiebot-cad-ros-baseline-v1.0.0` is verifiable offline by the existing guard |
| Motor Nano firmware identity | An accepted record of what was installed | **No.** The installed build is unrecorded and unverified (VO-01). The firmware has no version command. Reported as *not established*; the protocol check shows only RevB-like behaviour (§12.2). Never fabricated |
| Sensor Nano firmware identity | As above | **No.** No version field in the protocol; *not established* |
| Effective configuration identity | Resolver | No (no resolver) |
| Physical qualification record version and match | PQR (§23.9) and resolver | **No**: no record exists; reported as *no operational mode authorized*, never inferred |
| Calibration identity | Accepted-calibration file and override state | **Partly**: the layer library can report that no accepted calibration exists |
| Detector model identity | Hash of the deployed model file | No: the file is outside the repository, with no recorded hash |
| Acoustic model and class-map identity | Hashes of the deployed files | No: same |
| Map identity | Identity file written by the map tooling | No: the tracked map has no identity record |
| Interface compatibility | Interface package version | No: no version is defined |
| Host software (operating system, ROS distribution, key library versions) | Read at start | Mechanism: no. Values are obtainable on the hosts |
| System time established | Clock plausibility check | No |

A proposed firmware change that would make firmware identity establishable (a version reply or
record) is listed in §12.5; it is not authorized here.

### 30.6 IMPLEMENTATION GAP and VERIFICATION STATUS

IG-102 single bring-up package couples the hosts; IG-103 undeclared external dependencies and no
manifests; IG-104 model assets without hashes or controlled location; IG-105 no role-named devices
and no exclusivity; IG-106 no runtime identity; IG-107 no clean-environment qualification of any
target profile, and platform compatibility unevidenced; IG-108 no resource measurement. The
commissioning-tool split of TS-15 is part of IG-102 and IG-111.

| Evidence | Establishes | Does not establish |
|---|---|---|
| `tools/deployment` tests [HIS] | The closure tool computes closures from manifests | Deployability |
| Development-container regression [HIS, EBR corrective actions]: 11 of 11 packages built, 502 of 502 tests passed | The existing workspace builds and its tests pass in that container | Anything on the Jetson or the Pi; anything about V2 behaviour |

Objectives SVO-DEP-001 to -011.

---

## 31. Simulation, development and verification infrastructure

### 31.1 AS IMPLEMENTED

| Foundation | Finding | Disposition |
|---|---|---|
| Development container (`docker/Dockerfile`) | ROS Humble with the project dependencies; used for the recorded regression | **Retained** |
| Mock modes inside operational nodes | `MockSerial` in the base node; fabricated detections, thermal blobs and audio events in the perception and audio nodes; `mock_scan` selected by a `mock` argument of the operational launch files | **Removed from operational nodes**; equivalents move to the simulation package (V2-SIM-002) |
| Gazebo simulation (`tools/onshape/sim/`) | A simulation image and smoke tests that load the CAD-derived description and run Nav2 in simulation | **Retained** as environment E3 |
| Bench suite (`billiebot_sensor_tests`) | Characterization launches, scoring tools and a test registry for the sensors; depends on mission, perception, audio and visualization packages | **Refactored and split by host** into `billiebot_sensor_tests_jetson` and `billiebot_sensor_tests_pi`, commissioning tools that use the production drivers (TS-15) |
| Integration test package (`billiebot_tests`) | Interface and topic-contract tests | **Refactored** to the V2 interfaces; no dependency on the bring-up or device-SDK packages (§10.3) |
| Continuous integration | One workflow with offline checks (CAD guard and its mutation tests, calibration, deployment, kinematics, CAD suite); no ROS build | Retained; extension is a proposal, not made here |
| Offline engineering tools | Kinematics, calibration layers, deployment closure, CAD guard, each with tests | **Retained**; the first two become library code used at run time |

### 31.2 Verification environments and their boundaries

| Env. | Name | Contains | Can establish | Cannot establish |
|---|---|---|---|---|
| E1 | Offline algorithm and configuration | Pure functions and tools: kinematics, protocol parsers, state machines, estimator rules, aggregation, resolver, schemas. No ROS | Logic, arithmetic, table-driven transitions, configuration validity | Timing, integration, device behaviour |
| E2 | Mocked ROS integration | The real nodes with the device simulators and synthetic observation sources, in the development container | Interfaces, gating, time-outs, fault responses, process-kill behaviour, record flow | Physical behaviour of any device |
| E3 | Gazebo simulation | Simulated robot, lidar and world with the navigation stack and mission manager | Navigation logic, mission sequencing, costmap configuration | Real sensing, real motor response, low-obstacle behaviour |
| E4 | Recorded-data replay | Recorded observation streams, or raw data from commissioning captures, fed to perception back-ends and the estimator | Perception thresholds, fusion rules, episode logic, report accuracy against labelled data | Behaviour in conditions not recorded |
| E5 | Physical subsystem characterization | One device or subsystem on the bench or on the robot, under the commissioning profile | Device parameters, calibration, noise, rates, limits | System behaviour |
| E6 | Integrated physical verification | The assembled robot under the operational profile, in controlled conditions | Integrated behaviour, timing on the targets, resource use | Mission-level performance over time |
| E7 | End-to-end mission validation | The approved mission in the home | That the system does what V2 requires | — |

E5 to E7 need hardware and are governed by the future Integration Plan and its prerequisites. This
document defines them and authorizes none (V2-SIM-004).

### 31.3 Identification and isolation rules

| Rule | Realization | Requirement |
|---|---|---|
| Data source is explicit | Every node status and every record carries `PHYSICAL`, `SIMULATED`, `MOCK` or `REPLAY` | V2-SIM-001 |
| No substitution | Operational nodes contain no mock code path. A failed sensor produces `UNAVAILABLE`, never synthetic data | V2-SIM-002 |
| No actuator in non-physical environments | The Motor Nano driver opens a physical port only in a physical profile, identified by the profile manifest and by the role-named device; in E1 to E4 it is given a simulator endpoint, and the development, CI and simulation images contain no device rules. The driver refuses a physical device path when its profile is not physical | V2-SIM-003 |
| Separate stores | Non-physical records go to a separate database; the operational store refuses them | V2-SIM-006 |
| Evidence labelling | Every verification result records its environment, the commit and the configuration identity | V2-SIM-004 |

### 31.4 Device simulators

| Simulator | Reproduces | Injectable faults |
|---|---|---|
| Motor Nano (RevB protocol) | Commands and replies of §12.3; the 33 ms frame; the integer PID with its dead band; the 500 ms auto-stop; the reset on port open with a silent boot period; `Invalid Command`; a simple wheel model | No reply; late reply; corrupted reply; torn counter read; reset during operation; wrong role (emits Sensor Nano records); reversed sign (runaway) |
| Sensor Nano | The framed record stream of §12.4 with the documented rates, sequence counter and time counter | CRC errors; gaps; reset; re-initialization pause; rate change; self-check failure line; out-of-range counts; a frozen value |
| Synthetic observation sources | Detection, thermal candidate and acoustic event streams scripted from scenario files | Dropouts, stale stamps, out-of-order messages, clock offset, multiple detections |

The simulators are test equipment for E2. They are the proposed successors of the mocks that are
now inside operational nodes (V2-SIM-005), and their fidelity is limited to the documented
firmware behaviour: they say nothing about motors.

### 31.5 Verification infrastructure (defined, not implemented)

| Element | Proposal |
|---|---|
| Test tiers | Unit tests in each package (E1); integration tests in `billiebot_tests` against the simulators (E2); simulation scenarios in `billiebot_sim` (E3); replay cases with labelled data kept outside the repository (E4) |
| Transition-table tests | Each row of the mission and supervisor tables is one test |
| Fault-injection suite | One scenario per row of §29.3 and per fault code of §23.6, including PQR absent or mismatched, battery uncalibrated, override expiry during a mission, Pi link loss during a mission, and cancellation with Nav2 not answering |
| Traceability | Each test names the SVO it serves; a report lists SVOs without evidence |
| Continuous integration | A proposed addition of a ROS build and the E1 and E2 tiers in the development image. **Not made in this document**; CI workflows are unchanged |
| Physical procedures | Not defined here (Integration Plan) |

### 31.6 IMPLEMENTATION GAP and VERIFICATION STATUS

IG-109 mock code and mock launch arguments inside operational software; IG-110 no device
simulators that reproduce firmware timing and fault modes; IG-111 bench suite coupled to
operational packages and carrying its own Sensor Nano bridge; IG-112 no ROS build or integration
tier in continuous integration, and no replay infrastructure. Objectives SVO-SIM-001 to -006.

---

# Part V — Verification and transition

## 32. Verification and validation strategy

### 32.1 Strategy

This section defines **what** has to be shown for each requirement, by **which method**, in **which
environment** and against **which criterion**. It does not define an order of work, a commissioning
sequence or an executable procedure, and it authorizes no test. Physical verification belongs to
the future V2 Integration and Commissioning Plan and to its prerequisites (DD-01; HW §19.4).

Principles:

1. **Every requirement has one verification objective** (`SVO-…`, same suffix as the requirement).
2. **The cheapest environment that can establish the claim is used first, and no environment is
   credited with more than it can establish** (§31.2). Logic is shown offline; integration against
   device simulators; physical behaviour only on hardware.
3. **Evidence is bound to a configuration.** A result is valid for the commit, configuration
   identity, firmware, hardware and environment it was obtained with (V2-SIM-004). Historical
   results are cited with that configuration and are not generalized.
4. **A criterion is either justified or marked provisional.** Where no evidence supports a number,
   the measurement is defined and the criterion is left to be set from characterization data. No
   target is invented to fill a cell.
5. **A requirement is verified only when** its design is implemented, its criterion is not
   provisional (or the provisional value has been accepted), and evidence from every environment
   listed for it exists. No requirement meets this today.

**Methods** (column M of the matrix):

| Code | Method | Use |
|---|---|---|
| I | Inspection | Structure, naming, absence of a function, configuration content, documentation wording |
| A | Analysis | A derivation in this document, checked and, where needed, repeated with accepted parameter values |
| T | Test | Automated or instrumented test with a pass or fail criterion |
| D | Demonstration | An operator-visible function shown to work, without quantitative measurement |
| M | Integrated mission validation | The end-to-end scenario of §32.6 |

### 32.2 Verification architecture

**Figure SW-36 — Verification architecture (AS DESIGNED).** Requirements: V2-SIM-001…006. Solid
paths can be exercised without hardware. Dashed paths need hardware and are not authorized by this
document.

```mermaid
flowchart TB
  REQ["V2 requirements, §7"] --> SVO["Verification objectives<br/>SVO, one per requirement"]
  SVO --> E1["E1 Offline<br/>algorithms, parsers, state tables,<br/>resolver, schemas, aggregation"]
  SVO --> E2["E2 Mocked ROS integration<br/>real nodes + device simulators<br/>fault injection"]
  SVO --> E3["E3 Gazebo simulation<br/>navigation and mission logic"]
  SVO --> E4["E4 Recorded-data replay<br/>perception, fusion, reports<br/>against labelled data"]
  SVO -.-> E5["E5 Physical subsystem characterization<br/>commissioning profile"]
  SVO -.-> E6["E6 Integrated physical verification<br/>operational profile"]
  SVO -.-> E7["E7 End-to-end mission validation"]
  GATE["Approved Integration Plan and<br/>physical prerequisites: DD-01, VO-nn<br/>NOT AUTHORIZED HERE"] -.-> E5
  GATE -.-> E6
  GATE -.-> E7
  E5 -.->|"captures, calibration,<br/>parameter values"| E4
  E5 -.->|"accepted calibration"| CAL["Option C+ accepted layer"]
  E1 --> EV["Evidence record<br/>environment, commit, configuration identity,<br/>data source, result"]
  E2 --> EV
  E3 --> EV
  E4 --> EV
  E5 -.-> EV
  E6 -.-> EV
  E7 -.-> EV
  EV --> ST["Verification status per requirement"]
  SIMS["Device simulators and synthetic sources<br/>test equipment, data source MOCK"] --> E2
  SIMS --> E3
```

The same node executables run in E2, E3, E6 and E7. What changes is what they are connected to and
which profile they run under; the data-source label and the separate store keep the evidence apart
(§31.3).

### 32.3 Reading the verification matrix

| Column | Content |
|---|---|
| Requirement | The requirement identifier. The objective's identifier is the same with the prefix `SVO-` |
| Verification objective | What must be shown |
| M | Method, from §7 |
| Env. | Environments E1 to E7 (§31.2) in which evidence is needed |
| Prerequisites | What is needed **in addition to the implementation of the allocated design**, which every objective presupposes. `SIM` device simulators and synthetic sources (§31.4). `REP` labelled recorded data. `IP` an approved Integration Plan with its physical prerequisites; required for every E5, E6 and E7 activity. `VO-nn` a hardware verification obligation. `P-…` a provisional parameter whose value must be settled. `OQ-nn` an owner answer (§36) |
| Proposed acceptance criterion | A proposal of this document. Numbers marked [PRV] follow provisional parameters and change with them. "(proposed)" marks a sample size or tolerance chosen by this document |
| Existing evidence | Evidence that exists today, with its class. "None" means none. "Existing code conflicts" means the code at the inspection commit does the opposite |
| Status | Implementation / verification status (§1.4) |
| Outstanding evidence | What is still needed. "All" means all evidence for the criterion |

**Status of the baseline** (counted from §7): implementation — 101 NI, 75 CF, 44 PI, 8 IU;
verification — 204 NV, 17 AN, 7 HD (228 requirements). **No requirement is verified.**

### 32.4 Requirements verification matrix

**Table 32-3 — Verification matrix: System (V2-SYS).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-SYS-001 | Missions start only on an operator request through the console | T, D | E2, E6 | SIM; IP for E6 | In every scripted scenario the number of missions started equals the number of requests accepted from the gateway with a valid session; zero otherwise | None | NI / NV | E2 results; E6 demonstration |
| V2-SYS-002 | No mission and no motion follow from a detection, a schedule, inactivity, start-up or a restart | T, I | E1, E2 | SIM | With detections, timers and restarts injected and no operator request: lease source stays `NONE` and the serial trace has no non-zero `m`, in every run | None | PI / NV | All |
| V2-SYS-003 | The system performs the approved observation mission end to end | M | E3, E6, E7 | IP; all subsystem objectives | The validation scenario of §32.6 meets each of its listed criteria | None | PI / NV | All; several criteria depend on provisional parameters (§26.7) |
| V2-SYS-004 | No function intended to influence the dog exists | I | E1 | — | Operational profiles contain no speech, playback, dispensing or approach entry point, interface or dependency (inspection checklist of §10.4) | None. Existing code conflicts (§22.2) | CF / NV | Inspection after removal |
| V2-SYS-005 | Detection is generic and the single-dog assumption is recorded | I, T | E1, E2 | SIM | Every dog-related record carries `ASSUMED_SINGLE_DOG`; no field or text states that an individual animal was identified | None | NI / NV | All |
| V2-SYS-006 | Outputs carry validity, time and source; nothing unknown is replaced by a default | I, T | E1, E2 | SIM | Schema inspection finds the three items on every state and observation message; with inputs made invalid, no in-range default value appears on any output | None. Existing code conflicts | CF / NV | All |
| V2-SYS-007 | The robot stays stationary while observation is adequate and repositions only within bounds | T, M | E2, E3, E7 | SIM; P-MSN-07 to -12; IP for E7 | No motion command during adequate observation; repositionings per observation ≤ budget, each with a recorded reason | None | NI / NV | All |
| V2-SYS-008 | Operational profiles persist structured records only | I, T | E1, E2 | — | The operational schema has no binary payload class; a file-system audit after a run finds no audio, image or thermal-frame file | None. Existing code conflicts (snapshots) | CF / NV | All |
| V2-SYS-009 | Motion is possible only while a session with a live workstation connection exists; no presence or attention check is required | T, D | E2, E6 | SIM; P-HMI-01; IP for E6 | The lease is never valid without an open session; after heartbeat loss it is invalid within 2.2 s [PRV, conditional estimate]; no authorization path depends on an attention input | AN-08 [DER] | NI / NV | Tests; timing on the targets |
| V2-SYS-010 | No required function depends on excluded hardware | I | E1 | — | No required node imports, launches or waits for the NoIR camera, a speaker, an amplifier or a dispenser | None. Existing code conflicts | CF / NV | Inspection after refactoring |
| V2-SYS-011 | Required functions work without Internet access | I, T | E2, E6 | IP for E6 | Every readiness capability reaches ready with the external network disconnected | None (no run-time external dependency is known) | IU / NV | Test on the targets |
| V2-SYS-012 | The software conforms to the approved hardware design | I, A | E1 | — | Every HF and VO row of §33 has an allocated design element; inspection finds no code that assumes a hardware function the design does not provide | §33 [DER] | CF / NV | Inspection of the implementation |
| V2-SYS-013 | Software inhibition is never represented as isolation, a defined electrical state or an emergency stop | I | E1 | — | Review of interface names, status values and operator texts finds no such representation | None. Existing code conflicts (`/e_stop`) | CF / NV | All |
| V2-SYS-014 | Orchestration and fusion are deterministic and rule-based | I, T | E1, E4 | — | No learned policy or generative model in the mission, estimator or report code paths; the replay determinism test of SVO-COG-014 passes | None | PI / NV | All |
| V2-SYS-015 | Optional capabilities can be disabled one by one, and restrictions they would relax then apply | I, T | E1, E2 | SIM | With each optional capability disabled in turn, all required capabilities reach ready and their tests pass, and the AN-11 restrictions remain enforced with the depth-derived source disabled | None | PI / NV | All |

**Table 32-4 — Verification matrix: Mobility and motor control (V2-MOB).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-MOB-001 | One process owns the Motor Nano port and accepts only IF-ROS-03 | I, T | E1, E2 | SIM | The device lock is held by one process; the driver has one command subscription; a second opener is refused | None. Existing code conflicts | CF / NV | All |
| V2-MOB-002 | Wheel speed is converted with the firmware frame period | A, T | E1 | — | For a table of speeds, counts per frame equal the AN-02 expression with T = 0.033 s, within 0.5 count | AN-02 [DER]; `tools/kinematics` offline tests [HIS] | CF / AN | Unit tests of the driver library |
| V2-MOB-003 | r, b and N come from the resolved configuration, with provenance | I, T | E1, E2 | — | Changing a layer value changes the effective value and layer label the driver reports; the code holds no default | None | NI / NV | All |
| V2-MOB-004 | Over-limit commands are scaled uniformly | A, T | E1 | — | For commands above the wheel limit, output curvature equals input curvature within 1 % and the faster wheel equals the limit | AN-03 [DER] | NI / AN | Unit tests |
| V2-MOB-005 | Targets that the firmware will not execute are reported | T | E1, E2 | SIM | Targets of 1 or 2 counts per frame are reported as below the minimum effective target and not as executed | AN-02 [DER] | NI / AN | All |
| V2-MOB-006 | The port is opened once; the driver stays inhibited through boot wait and role check | T, I | E2, E5 | SIM; P-MOB-09; IP for E5 | No command precedes boot wait and role verification; one open per driver lifetime | None | CF / NV | All; boot time of the installed Nano |
| V2-MOB-007 | The device role is verified by protocol before any motor command | T | E2, E5 | SIM; VO-11; IP for E5 | With the Sensor Nano simulator on the motor port: `FLT-ROLE-MOTOR` raised and no `m` command sent | None | NI / NV | All |
| V2-MOB-008 | Only whitelisted firmware commands are issued; generic pin commands never | I, T | E1, E2 | SIM | The serial trace of an operational run contains only `m`, `e`, `r` and `b`; no V2 package, commissioning tools included, contains a code path that emits `a`, `c`, `d`, `p`, `w` or `x` | None. Existing code conflicts | CF / NV | All |
| V2-MOB-009 | Only `m 0 0` is issued while motion is not authorized | T | E2 | SIM | No non-zero `m` on the serial trace in any lease state other than valid | None | NI / NV | All |
| V2-MOB-010 | A stale command or an expired lease gives zero | T | E2, E6 | SIM; P-MOB-07; P-SAF-02; IP for E6 | Zero command within one driver cycle after the command age exceeds 0.25 s or the lease expires [PRV] | AN-08 [DER] | PI / AN | Tests; cycle jitter on the Jetson |
| V2-MOB-011 | Transactions are sequential, timed, counted, and a bounded failure count raises a fault | T | E2 | SIM; P-MOB-08 | Every injected fault class is counted; `FLT-BASE-COMM` after 5 consecutive failures [PRV]; no interleaved transaction | None | PI / NV | All |
| V2-MOB-012 | Encoder deltas handle wrap; impossible deltas and resets are rejected | T | E1 | — | Wrap across the 32-bit boundary yields the correct delta; a jump beyond the physical bound is rejected and flagged; a counter reset is detected | None | NI / NV | Unit tests |
| V2-MOB-013 | Odometry has a model-based covariance and the driver publishes no transform | T, I | E1, E2 | P-MOB-17 | Covariance diagonal positive and consistent with the AN-05 model; no `odom → base_link` transform from the driver | AN-05 [DER], model only | PI / NV | Tests; coefficient characterization |
| V2-MOB-014 | Targets, measurements and their difference are published; no-motion and uncommanded motion are detected | T | E2, E6 | SIM; P-MOB-18; IP for E6 | Simulated stalled wheel → `FLT-BASE-NOMOTION` within 1.0 s plus one cycle; simulated motion while inhibited → `FLT-BASE-UNCMD` within 0.3 s plus one cycle [PRV] | None | NI / NV | All; false-alarm rate on hardware |
| V2-MOB-015 | Acceleration is limited upstream, the driver bounds the per-cycle change, and zero is never delayed | T | E2, E3 | SIM; P-MOB-14, -15 | A step command gives a ramp within the limit; a zero command reaches the serial line in the next cycle whatever the limiter state | None | NI / NV | All |
| V2-MOB-016 | Non-zero `m` commands are refused unless the PQR records the direction and sign qualification | T, I | E2 | SIM | Without the PQR qualification the driver stays inhibited with the reason shown; with a synthetic PQR in a test profile, commands pass | None | NI / NV | All. The record itself needs VO-06 |
| V2-MOB-017 | Firmware identity is reported as not established | I | E1, E2 | — | The runtime identity shows *not established* for both Nanos unless an accepted record exists | None | NI / NV | All. The record needs VO-01 |
| V2-MOB-018 | The motor driver has no battery function | I, T | E1, E2 | — | No battery publisher, parameter or computation in the driver; `b` is used only in the role check | None. Existing code conflicts | CF / NV | All |
| V2-MOB-019 | Every motion limit is a named parameter with derivation and status | I, A | E1 | — | Each limit in the effective configuration maps to a row of §26.7; the code contains no unnamed literal limit | §26.7, AN-03 [DER] | CF / AN | Inspection of the implementation |

**Table 32-5 — Verification matrix: Power and battery (V2-PWR).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-PWR-001 | Battery voltage comes only from Sensor Nano `B` records | I, T | E1, E2 | SIM | The only input of `battery_monitor` is IF-ROS-11; no other node computes a battery voltage | None. Existing code conflicts | CF / NV | All |
| V2-PWR-002 | `/battery_state` has one publisher, on the Jetson | I, T | E2 | SIM | Publisher count is one in every profile launch | None. Existing code conflicts | CF / NV | All |
| V2-PWR-003 | Conversion uses the effective constants; uncalibrated state is marked | T, I | E1, E2 | SIM | Output equals the AN-06 conversion within one count; with nominal constants the state is uncalibrated and manual and mission readiness are both false | AN-06 [DER] | CF / NV | Tests. Accepted constants need VO-23 |
| V2-PWR-004 | Battery validity is explicit and nothing is published before a measurement | T | E2 | SIM | State sequence unknown → valid → stale, invalid or unavailable under the injected conditions; the voltage field is NaN whenever not valid | None. Existing code conflicts | CF / NV | All |
| V2-PWR-005 | No per-cell voltage and no state of charge | I, T | E1 | — | Cell fields empty, percentage NaN, no state-of-charge code | None. Existing code conflicts | CF / NV | All |
| V2-PWR-006 | Listed measurement faults are detected, and no others are claimed | T, I | E2 | SIM | Each injected fault (gap, CRC error, stale data, range, rate, frozen value) gives its documented status within its limit | None | PI / NV | All |
| V2-PWR-007 | Policy state follows valid measurements with persistence; thresholds follow AN-07 | A, T | E1, E2 | SIM; P-PWR-05 to -08; VO-16 to -21, VO-23 | Transition-table tests pass with test thresholds; each operational threshold has a recorded AN-07 derivation | AN-07 [DER], method only | CF / AN | Tests; threshold values |
| V2-PWR-008 | Warning blocks missions; critical inhibits, aborts and latches; nothing clears on rebound | T | E2 | SIM | A voltage profile that crosses each threshold and rebounds gives the specified states and latches, with no automatic clear | None | PI / NV | All |
| V2-PWR-009 | An invalid battery state refuses authorization and ends operational motion without a grace allowance | T | E2 | SIM; P-PWR-09 | Request refused while invalid; after the last valid record the lease ends within ≈ 1.4 s [PRV], for manual and navigation sources; an active mission ends `ABORTED_SYSTEM_FAILURE`; nothing resumes when validity returns | None. Existing code conflicts (fails open) | CF / NV | All |
| V2-PWR-013 | Operational motion needs accepted battery calibration, valid fresh data, an established policy and PQR power qualification | T, I | E1, E2 | SIM | With nominal constants, missing thresholds or no PQR power qualification, both `MANUAL` and `MISSION` requests are refused with the reason; a commissioning activity runs only under its activity authorization | None. Existing code conflicts | NI / NV | All. Accepted calibration needs VO-23 |
| V2-PWR-010 | Records in the settling time are invalid; no ADC-protection claim is made | T, I | E1, E2 | SIM; P-PWR-03; VO-24 | Records in the first 3.0 s after connection or reset are invalid [PRV]; no text claims protection of the input | None | PI / NV | All |
| V2-PWR-011 | Software shutdown follows the defined order and informs the operator | T, D | E2, E6 | SIM; IP for E6 | Order inhibit → flush → Pi → Jetson; clean-shutdown marker written; the notice states that the battery bus remains energized | None | NI / NV | All |
| V2-PWR-012 | Threshold evaluation is robust to sag | A, T | E1, E4 | REP (voltage traces under load, VO-20); P-PWR-08 | Sag steps shorter than the persistence time cause no state change; a deep excursion triggers the fast path within 1 s [PRV] | AN-07 [DER] | NI / AN | Tests; recorded sag data |

**Table 32-6 — Verification matrix: State estimation, mapping and navigation (V2-NAV).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-NAV-001 | Mapping uses the manual source under supervision | D | E2, E6 | SIM; IP for E6 | In mapping mode the lease source can only be manual; a navigation-source request is refused | None | NI / NV | All |
| V2-NAV-002 | Maps have identity; routes are bound to it; a mismatch is rejected | T, I | E1, E2 | — | A route bound to another map hash gives `REJECTED` with the reason | None | NI / NV | All |
| V2-NAV-003 | The initial pose comes from the operator | T, I | E2, E3 | — | Localization validity stays false until an operator pose arrives; no default pose in configuration | None. Existing code conflicts | CF / NV | All |
| V2-NAV-004 | Localization validity is evaluated continuously and gates the navigation source | T | E2, E3, E6 | P-NAV-03; IP for E6 | Covariance above the bound or a stale pose gives `CND-LOC` and withdrawal of the navigation source within the stated limit | None | NI / NV | All; bounds from characterization |
| V2-NAV-005 | Navigation velocity reaches the driver only through the authorization chain | I, T | E1, E2 | SIM | IF-ROS-03 is the driver's only command input; the navigation output has the chain as its only consumer | None. Existing code conflicts | CF / NV | All |
| V2-NAV-006 | Each transform has one publisher | I, T | E2, E3 | — | Publisher count per transform is one, in localization mode and in mapping mode | Simulation smoke tests of the existing transform tree [HIS, development container] | IU / HD | The V2 launch configurations |
| V2-NAV-007 | The estimator fuses odometry velocity; the IMU only after acceptance | I, T | E1, E2 | VO-25 to enable the IMU | EKF takes velocity only from odometry; the IMU input is off unless the accepted orientation record exists | None | PI / NV | All |
| V2-NAV-008 | The footprint is the CAD footprint and is the only one | I | E1 | — | CAD guard passes; no robot radius or second footprint in any V2 configuration file | CAD baseline guard in CI, protected file only [HIS] | IU / HD | The V2 overlay files |
| V2-NAV-009 | Recovery is bounded; no autonomous reversing; rotation respects the proximity hold | T, I | E1, E3 | P-NAV-02 | The navigation behaviour tree has no back-up behaviour; retries ≤ 2; a spin is blocked while the proximity hold is active | None. Existing code conflicts | CF / NV | All |
| V2-NAV-010 | Goals are in the map frame of an identified map, with tolerances | I, T | E1, E2 | — | Every goal sent carries frame `map`, the map identity and both tolerances | None | NI / NV | All |
| V2-NAV-011 | A goal is reached only on success and measured pose; other outcomes are distinct | T | E2, E3 | P-NAV-01 | A success result with the pose outside tolerance is classified as not reached; abort, cancel and time-out map to different results | None. Existing code conflicts | CF / NV | All |
| V2-NAV-012 | Autonomous motion needs fresh lidar data and costmaps | T | E2, E3, E6 | P-NAV-04; IP for E6 | Scan stopped → navigation source withdrawn within 0.67 s [PRV, AN-08] | AN-08 [DER] | NI / NV | All; lidar rate |
| V2-NAV-013 | No protection is claimed below the scan plane; the AN-11 restrictions are enforced | A, I, T | E1, E2 | — | Restrictions R-1 to R-7 are present as configuration, checks or PQR environmental restrictions; no text claims low-obstacle protection or that standing Billie intersects the scan plane | AN-11 [DER] | NI / AN | Inspection and tests. Validation of a low-obstacle source is deferred |
| V2-NAV-014 | Routes are validated on load | T | E1, E3 | P-NAV-07 | A route with a waypoint in occupied or unknown space, or without the clearance, is rejected and the waypoint named | None | NI / NV | All |
| V2-NAV-015 | Unreachable waypoints are skipped after bounded attempts | T | E3 | P-NAV-02, -10 | A blocked waypoint is skipped after 2 attempts and recorded; 3 consecutive skips end the mission `ABORTED_NAVIGATION` [PRV] | None | NI / NV | All |
| V2-NAV-016 | Navigation limits are generated from the envelope | I, T | E1, E2 | — | Generated limits ≤ the active envelope for every envelope; the resolver fails on a violation | None. Existing configuration conflicts | CF / NV | All |
| V2-NAV-017 | A lidar stop and slow-down layer acts before arbitration and is described as a software layer | T, I | E3, E6 | P-NAV-08; IP for E6 | An obstacle in the stop zone gives zero navigation velocity at the layer output; wording check on documentation and console | None | NI / NV | All; zone sizing from stopping distance |

**Table 32-7 — Verification matrix: Perception (V2-PER).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-PER-001 | The detector reports the generic class and its model identity | T, I | E2, E5 | P-PER-02; IP for E5 | Status reports model name, hash, input size and class map equal to the manifest; detections carry the class *dog* only | UT-OAK-01 and DT-OAK-01 [HIS]: the existing node produced detections at ≈ 5 Hz (smoke level) | PI / HD | Identity reporting; detection performance |
| V2-PER-002 | Detections carry the image acquisition time | T | E2, E5 | IP for E5 | Header stamp equals the device capture time; latency reported separately; a stamp is never later than receipt | None. Existing code conflicts | CF / NV | All; SDK synchronization accuracy |
| V2-PER-003 | Position validity is explicit; invalid depth never appears as coordinates | T | E1, E4 | REP | For frames with invalid depth the coordinates are NaN and the reason is one of the closed set | None. Existing code conflicts (zeros) | CF / NV | All |
| V2-PER-004 | A detection without a valid position is still reported | T | E1, E4 | REP | Such frames give a detection with the position marked invalid | None | PI / NV | All |
| V2-PER-005 | Positions carry a range-dependent uncertainty | A, T | E1, E5 | P-PER-04; IP for E5 | The reported value equals the AN-13 model; measured dispersion on targets at 1 to 3 m lies within it | AN-13 [DER]; UT-OAK-02 [HIS]: flat target at 1.49 m, bias −0.043 m | NI / AN | Characterization on a furred target |
| V2-PER-006 | All detections of a frame are published together | T | E1, E4 | REP | A frame with n detections gives one array of n; a frame with none gives an empty array | None | PI / NV | All |
| V2-PER-007 | Positions are in the REP-103 optical frame with a verified conversion | T | E1, E5 | IP for E5 | Unit test of the axis conversion; a target displaced left, up and away changes the reported position with the correct signs | None | PI / NV | All |
| V2-PER-008 | Detector health is reported; device loss gives unavailable, never mock data | T | E2, E5 | IP for E5 | Device removal → status unavailable within 1.0 s and no detections published; no mock path in the node | None. Existing code conflicts | PI / NV | All |
| V2-PER-009 | No perception node publishes a presence conclusion | I | E1 | — | No perception node has a presence flag or topic | None. Existing code conflicts | CF / NV | Inspection after refactoring |
| V2-PER-010 | Thermal frames carry per-frame validity | T | E2, E5 | IP for E5 | An injected read error, an incomplete sub-page and a masked pixel each give the documented validity state | UT-THM-01 [HIS]: frame rate 3.93 Hz with the existing node | PI / HD | Validity handling |
| V2-PER-011 | Thermal candidates are connected regions of relative contrast, several per frame | T | E1, E4 | REP; P-THM-02, -03 | Synthetic frames with k separated warm regions give k candidates with centroids within one pixel | None. DT-THM-01 [HIS] failed with the existing method | CF / NV | All; thresholds |
| V2-PER-012 | A thermal candidate is never labelled a dog and carries no behavioural meaning | I, T | E1 | — | Message and record schemas have no dog label and no behavioural or medical field for thermal data | None. Existing code conflicts | CF / NV | Inspection |
| V2-PER-013 | Thermal start-up or read failure gives an explicit unavailable status | T | E2 | — | Start without the device → unavailable with a reason; the node does not report ready | None. Existing code conflicts | CF / NV | All |
| V2-PER-014 | Thermal frames are neither published nor stored operationally | I, T | E1, E2 | — | No image topic in the operational launch; no frame file after a run | None. Existing code conflicts | CF / NV | All |
| V2-PER-015 | Audio stays in memory | I, T | E1, E2 | — | No audio topic or file in the operational profile; the ring buffer is bounded | None | IU / NV | Inspection and file-system audit |
| V2-PER-016 | Vocalization evidence is a class-set score per window, with model identity | T | E1, E4 | REP; P-AUD-02, -03 | For recorded windows the score equals the maximum over the class set; identity reported with hashes | DT-AUD-01 [HIS]: one bark, existing top-class method, smoke level | CF / HD | All; labelled data |
| V2-PER-017 | Loud noise is based on relative level and never labelled as sound pressure level | T, I | E1, E4 | REP; P-AUD-05 | A level step of 15 dB above background gives an event whatever the class [PRV]; unit label is relative digital level | None. Existing code conflicts | CF / NV | All |
| V2-PER-018 | Positive windows are consolidated into episodes counted once | A, T | E1, E4 | REP; P-AUD-04 | Synthetic sequences: one bark → one episode; barks separated by more than 2.0 s → separate episodes [PRV] | AN-15 [DER] | CF / AN | Tests; labelled recordings |
| V2-PER-019 | Acoustic events carry the acquisition bounds of their audio | T | E1, E2 | — | Event bounds equal the times derived from sample indices; duration equals samples divided by the sample rate | None. Existing code conflicts | CF / NV | All |
| V2-PER-020 | The attribution field never asserts that Billie made the sound | I, T | E1 | — | The closed value set contains no value that names the dog as the source | None | NI / NV | Inspection and tests |
| V2-PER-021 | Direction of arrival is optional, has its own validity and influences nothing | I, T | E1, E2 | SIM | With the option on and off, mission and navigation traces are identical for identical inputs | None | PI / NV | All |
| V2-PER-022 | The microphone power policy is applied and verified at start | T | E5 | IP | Start-up reads back the LED and amplifier settings; a mismatch gives a degraded status with the reason | Bench campaign [HIS]: the existing control module applied and read back the policy | IU / HD | Read-back under the V2 node |
| V2-PER-023 | Acoustic health is reported and affected windows are flagged | T | E2, E5 | P-AUD-06; IP for E5 | Injected overrun and clipped input give flags and counters on the affected windows | UT-AUD-01 [HIS] failed: clipping present at the bench gain | PI / NV | All; a clipping-free gain setting |

**Table 32-8 — Verification matrix: Cognition and fusion (V2-COG).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-COG-001 | One node is the sole authority for dog state (allocated to the Jetson by the V2D-SA-02 preference) | I, T | E1, E2 | — | One publisher of IF-ROS-35 and IF-ROS-36, in the allocated node | None. Existing code conflicts | CF / NV | All |
| V2-COG-002 | Dog state is reported as independent dimensions | I, T | E1 | — | The message definition matches the dimension table of §21.4 | None. Existing code conflicts | CF / NV | Inspection |
| V2-COG-003 | Presence needs valid RGB detections that meet the confirmation rule | T | E1, E4 | REP; P-COG-01 | Presence is detected if and only if 3 of the last 5 valid frames hold an associated detection [PRV] | None. Existing code conflicts | CF / NV | All; rule value |
| V2-COG-004 | Thermal or acoustic evidence alone never asserts presence | T | E1 | — | Exhaustive rule test: with no RGB detection, presence is never detected | None. Existing code conflicts | CF / NV | Tests |
| V2-COG-005 | Thermal corroboration needs time and bearing consistency and does not affect presence | T | E1, E4, E5 | P-THM-05, -06; IP for E5 | The three results follow the evaluability rules of §19; presence is identical with and without thermal input | AN-14 [DER] | CF / NV | All; boresight measurement |
| V2-COG-006 | No detection is reported as not detected or unknown, never as absent | T, I | E1 | — | No *absent* value exists; sensor-invalid cases give unknown | None. Existing code conflicts | CF / NV | Tests |
| V2-COG-007 | Presence and position expire; the last known position is labelled historical | T | E1 | P-COG-02, -03 | Presence leaves detected within 2.0 s of the last valid detection [PRV]; the last known position keeps its time and is never copied into the current position | None. Existing code conflicts | CF / NV | Tests |
| V2-COG-008 | Motion state is moving, stationary (no motion above threshold established) or unknown, evaluated with the robot stationary | A, T | E1, E4, E6 | REP; P-COG-05; IP for E6 | Unknown whenever the robot moves; agreement with labelled sequences at a rate to be set with the labelled data; no output or report text presents `STATIONARY` as proof that the dog is motionless | AN-16 [DER] | CF / AN | All; thresholds; labelled data |
| V2-COG-009 | No behavioural or emotional state is produced | I, T | E1 | — | No such value in any enumeration, message or record | None. Existing code conflicts | CF / NV | Inspection |
| V2-COG-010 | Scores are raw, per source, never summed or shown as probabilities | I, T | E1 | — | Output scores equal their inputs; no arithmetic across sources | None. Existing code conflicts | CF / NV | Inspection and tests |
| V2-COG-011 | Simultaneous incompatible detections set an ambiguity flag; continuation is deterministic | T | E1, E4 | REP; P-COG-06 | Two non-overlapping detections in 3 of 5 frames set the flag; the continued track follows the stated rule | None | NI / NV | All |
| V2-COG-012 | Fusion uses acquisition times and rejects stale, future and out-of-order inputs | T | E1, E2 | SIM; P-TIM-01 | Each injected timing violation is rejected and counted; an offset above the bound makes cross-host evidence not evaluable | None. Existing code conflicts | CF / NV | All |
| V2-COG-013 | State changes generate events for the store | T | E2 | SIM | Each scripted change gives exactly one event record with matching identifiers | None | PI / NV | All |
| V2-COG-014 | The estimator is deterministic | T | E1, E4 | — | Two replays of one input log give identical outputs | None | PI / NV | All |
| V2-COG-015 | Loss of the Pi link affects only thermal and acoustic dimensions | T | E2 | SIM | With the Pi sources stopped, RGB-based dimensions are unchanged and the others are unavailable | None | NI / NV | All |
| V2-COG-016 | A map position is valid only under the stated conditions | T | E1, E2, E6 | P-COG-07; IP for E6 | Each failed condition gives an invalid map position with its reason | AN-10, AN-13 [DER] | CF / AN | All; timing accuracy on the targets |

**Table 32-9 — Verification matrix: Mission management (V2-MSN).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-MSN-001 | Missions are patrol or search on a named route, one at a time | T | E1, E2 | SIM | A second request while one is active, or an unknown route, gives `REJECTED` | None | NI / NV | All |
| V2-MSN-002 | Requests are validated and rejections give a reason | T | E1, E2 | SIM | One test per check of §22.4: each failed check gives a rejection with its reason code | None | NI / NV | All |
| V2-MSN-003 | One state machine is the only mission orchestrator | I, T | E1 | — | One orchestration process; no BillieBot behaviour-tree executable in the operational profile | None. Existing code conflicts | CF / NV | Inspection |
| V2-MSN-004 | In patrol a confirmed detection gives a bounded observation, then the patrol resumes | T, M | E2, E3, E7 | SIM; P-MSN-02, -03, -05; IP for E7 | Observation ≤ 60 s [PRV]; the next goal after it is the waypoint that was active | None | NI / NV | All |
| V2-MSN-005 | Search is sequential; a detection ends it; an exhausted route ends as not found | T, M | E2, E3, E7 | SIM; IP for E7 | Visit order equals configured order; outcomes `COMPLETED_FOUND` and `COMPLETED_NOT_FOUND` as scripted | None | NI / NV | All |
| V2-MSN-006 | The robot holds position while observation is adequate, within the budget | T | E2, E3 | SIM; P-MSN-02, -04, -14 | No motion command while adequacy holds; observation ends at its budget | None | NI / NV | All |
| V2-MSN-007 | Observation poses come from a valid position, pass all checks and are selected by the single deterministic policy | A, T | E1, E3 | P-MSN-10, -15 | On synthetic maps every selected pose satisfies standoff, clearance, line of sight (with the target exclusion radius) and a computed path; the same inputs give the same pose; none is selected, and no motion occurs, when no candidate passes | AN-12 [DER] | CF / AN | Tests; trials |
| V2-MSN-008 | Repositioning is triggered, counted and spaced as specified, never a moving goal | T | E2, E3 | SIM; P-MSN-07, -08, -12 | Goals per observation ≤ 2; interval ≥ 20 s; each after ≥ 10 s of inadequacy [PRV]; no goal update while navigating | None. Existing code conflicts | CF / NV | All |
| V2-MSN-009 | The dog's position is never a goal and the minimum standoff holds | T, I | E1, E3 | P-MSN-10 | Distance from every goal to the dog estimate ≥ 1.5 m [PRV] in all scenario runs | None. Existing code conflicts | CF / NV | All |
| V2-MSN-010 | Inside the proximity radius the robot holds with zero motion; only the release rule ends the hold | T | E2, E3 | SIM; P-NAV-06 | Dog within 0.6 m → zero commanded motion until the release rule; no reverse and no rotation issued. With the hold active and the dog then lost from view: canceling the mission and requesting a new one is refused with the reason "proximity hold active" and no navigation motion occurs; an area-clear confirmation is refused while a current valid observation places the dog inside 0.6 m [PRV] | None | NI / NV | All |
| V2-MSN-011 | Each budget bounds its quantity | T | E1, E2 | SIM; P-MSN-01 to -12 | Each budget, exhausted in a scripted run, gives its documented transition | None | PI / NV | All |
| V2-MSN-012 | Cancellation revokes authority first and works in every state | T, D | E2, E3, E6 | SIM; P-SAF-06; IP for E6 | From each state: the lease is withdrawn before the Nav2 cancel is requested; with Nav2 made unresponsive the arbiter still forwards nothing; stop confirmed within 3 s [PRV] or reported *not confirmed* (never zero when encoder data are missing); outcome `CANCELED_BY_OPERATOR` | None | NI / NV | All |
| V2-MSN-013 | Results are matched to goals; stale results are ignored | T | E1, E2 | SIM | One test per row of the race table of §22.10: a late result of a canceled goal is ignored and logged | None | NI / NV | All |
| V2-MSN-014 | Every mission ends with one outcome from the closed set | T | E1, E2 | SIM | Every scripted run ends with exactly one outcome record | None | NI / NV | All |
| V2-MSN-015 | Normal termination is at a permitted location and returns to monitoring | T, M | E2, E3, E7 | SIM; IP for E7 | Normal outcomes end at a permitted-stop waypoint or carry the outside-permitted flag; mode returns to `MONITORING` | None | NI / NV | All |
| V2-MSN-016 | Loss of authorization ends the mission without moving to any location, with the outcome by cause | T | E2 | SIM | Latched fault → no new goal, navigation canceled, `ABORTED_SAFETY`; class B condition lost → the same with `ABORTED_SYSTEM_FAILURE` and the condition as reason | None | NI / NV | All |
| V2-MSN-017 | The mission manager neither clears faults nor authorizes motion | I, T | E1 | — | It has no client of the clear service and publishes no lease | None. Existing code conflicts | CF / NV | Inspection |
| V2-MSN-018 | Waypoint order is immune to run-time evidence | I, T | E1, E2 | SIM | Order is identical with and without acoustic, thermal and last-known inputs | None | PI / NV | All |
| V2-MSN-019 | Patrol context survives an observation | T | E1, E2 | SIM | Lap, waypoint index and consumed budgets are unchanged after an observation | None | NI / NV | All |
| V2-MSN-020 | Mission state is published and its records are written | T | E2 | SIM | Status at the stated rate; records for start, steps, observation episodes and outcome present in the store | None | PI / NV | All |
| V2-MSN-021 | After a restart the mission manager is idle and the interrupted mission is recorded | T | E2 | SIM | Process killed during a mission → after restart: idle, record `ABORTED_RESTART`, no goal sent | None | NI / NV | All |

**Table 32-10 — Verification matrix: Safety supervision (V2-SAF).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-SAF-001 | Supervision is a separate process with its own state machine | I | E1 | — | Supervisor and mission manager are separate executables and processes | None | NI / NV | Inspection |
| V2-SAF-002 | IF-ROS-03 has one publisher; a second raises a latched fault | T | E2 | SIM; P-SAF-05 | A rogue publisher gives `FLT-ARB-PUBLISHER` within 1.0 s plus one cycle and the driver inhibits [PRV] | None | NI / NV | All |
| V2-SAF-003 | One command source is selected; others are discarded | T | E2 | SIM | Commands from an unselected source never appear on IF-ROS-03 | None | NI / NV | All |
| V2-SAF-004 | Authorization is a lease; arbiter and driver enforce expiry independently | T | E2, E6 | SIM; P-SAF-01, -02; IP for E6 | Supervisor stopped → arbiter output zero within 0.30 s plus one cycle; arbiter stopped → driver zero within 0.25 s plus one cycle [PRV] | AN-08 [DER] | NI / AN | Tests; timing on the Jetson |
| V2-SAF-005 | A missing, expired or malformed lease, or a restart, gives zero motion | T | E2 | SIM | Each case (absent, expired, wrong epoch, wrong sequence, restart of each of the three processes) gives a zero command | None | NI / NV | All |
| V2-SAF-006 | Authorization requires all stated conditions | T | E1, E2 | SIM | Truth-table test: the lease is valid if and only if every condition of C1 to C14 that applies to the source holds, including the PQR (C6) and battery calibration (C5) | None | NI / NV | All |
| V2-SAF-007 | Faults latch and are cleared only by the operator through the supervisor | T | E2 | SIM | Clearing is refused while the cause persists and accepted afterwards; no other path clears a latch | None. Existing code conflicts | CF / NV | All |
| V2-SAF-008 | A software stop request inhibits immediately and latches | T, D | E2, E6 | SIM; IP for E6 | Zero command within 0.17 s of receipt [PRV, AN-08]; `FLT-OP-STOP` latched | AN-08 [DER] | CF / NV | All |
| V2-SAF-009 | Loss of the workstation connection inhibits and latches; restoration resumes nothing | T | E2, E6 | SIM; P-HMI-01; IP for E6 | Heartbeat stopped → `FLT-SUP-LOSS` and zero command within 2.17 s [PRV, conditional estimate]; after reconnection no lease is issued until the latch is cleared and a new request is made | AN-08 [DER] | NI / NV | All |
| V2-SAF-010 | The supervisor starts inhibited and needs an explicit authorization after every start | T | E2 | SIM | After each start the lease source is `NONE` until a request with a session | None | NI / NV | All |
| V2-SAF-011 | Six motion-status items are reported separately | I, T | E1, E2 | — | The status message has the six fields; power availability always reads *not sensed* | None | NI / NV | All |
| V2-SAF-012 | Wheel motion while inhibited latches a fault with the required text | T | E2, E6 | SIM; P-MOB-18; IP for E6 | Simulated uncommanded motion → `FLT-BASE-UNCMD` latched; the alert states that software cannot remove motor power | None | NI / NV | All |
| V2-SAF-013 | "Software stop" is the only term used | I | E1 | — | No occurrence of "emergency stop" or "e-stop" for a software function in interfaces or console | None. Existing code conflicts | CF / NV | Inspection |
| V2-SAF-014 | The stop means is a zero command and navigation cancellation, stated as not removing power | T, I | E2 | SIM | On inhibit the serial trace shows `m 0 0` and navigation receives a cancel; the statement is present | None | PI / NV | All |
| V2-SAF-015 | Each authorization input has a freshness time-out | T | E2 | SIM; P-SAF-03 | Each input delayed beyond its limit makes its condition false within the limit plus one cycle | None | NI / NV | All |
| V2-SAF-016 | The supervisor selects the envelope and the arbiter clamps to it | T | E1, E2 | SIM; P-MOB-11 to -13; P-NAV-06 | For randomized inputs the output never exceeds the active envelope; the envelope switches by the stated rule; the zero envelope is in force for the navigation source whenever the proximity hold is active, including after the mission that set it has ended | None | NI / NV | All |
| V2-SAF-017 | Only the arbiter can command the driver; legacy interfaces do not exist | I, T | E1, E2 | — | The operational graph has no `/cmd_vel` input to the driver, no `/e_stop` and no `/set_mode` | None. Existing code conflicts | CF / NV | All |
| V2-SAF-018 | Raw-PWM and gain commands exist only in the Jetson commissioning profile | I, T | E1, E2 | SIM | The operational driver has no code path for `o` or `u`; the commissioning tool refuses to start while the device lock is held | None | NI / NV | All |
| V2-SAF-019 | Each lower layer bounds motion when the layer above stops | A, T | E1, E2, E6 | SIM; VO-01; IP for E6 | With the layers above stopped, motion ends within 0.30 s (arbiter), 0.25 s (driver) and 0.5 s (firmware) | AN-08 [DER]; firmware source [IMP] | PI / AN | Tests; auto-stop of the installed firmware |
| V2-SAF-020 | Loss of lidar or RGB-D during a mission ends it | T | E2 | SIM; P-NAV-04 | Each loss withdraws the navigation source; outcome `ABORTED_SYSTEM_FAILURE` | None | NI / NV | All |
| V2-SAF-021 | Loss of the Pi link ends an active mission in an orderly way, blocks new missions and latches nothing | T | E2 | SIM | Link down: navigation source withdrawn, mission `ABORTED_SYSTEM_FAILURE` (reason Pi link lost), no latch, manual source still authorizable; a new mission request is `REJECTED`; Pi-side records continue | None | NI / NV | All |
| V2-SAF-022 | Operational motion only under a valid, matching PQR | T, I | E1, E2 | SIM | With no PQR, an invalid one, a firmware or configuration mismatch, or a mode not authorized, the corresponding request is refused with the reason; no PQR field is ever set by software | None | NI / NV | All. Real PQR content needs VO-01, VO-06 and the DD-01 prerequisites |
| V2-SAF-023 | Commissioning activities only under an activity authorization | I, T | E1, E2 | SIM | The commissioning tool refuses to start without a matching authorization, issues only the commands it lists, logs each one, and grants no operational mode | None | NI / NV | All |

**Table 32-11 — Verification matrix: Persistence and reporting (V2-DAT).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-DAT-001 | One store, one writer | I, T | E1, E2 | — | One process opens the database for writing; every other access is read-only | None | PI / NV | All |
| V2-DAT-002 | Records are typed | I | E1 | — | The schema set contains exactly the listed classes | None. Existing code conflicts | CF / NV | Inspection |
| V2-DAT-003 | Every record has the envelope fields | I, T | E1, E2 | — | Schema validation rejects a record that lacks any envelope field | None. Existing code conflicts | CF / NV | All |
| V2-DAT-004 | Ingestion is idempotent | T | E1, E2 | — | A replayed batch adds no row and increments the duplicate counter | None | NI / NV | All |
| V2-DAT-005 | A batch is one atomic, durable transaction | T | E2 | — | A process kill during ingestion leaves the whole batch or none of it | None | PI / NV | All |
| V2-DAT-006 | Integrity is checked at start; damage is quarantined and recorded | T | E2 | — | A corrupted file is quarantined, a new database started and the gap recorded | None | NI / NV | All |
| V2-DAT-007 | Producers spool within bounds and account for losses | T | E2 | SIM; P-DAT-02 | In an outage longer than the spool capacity, discards follow the priority order and the lost-record account equals the number discarded | None | NI / NV | All |
| V2-DAT-008 | Retention is bounded and pruning recorded | T | E1, E2 | P-DAT-01 (180 days, OQ-06 resolved) | Records older than the limit are removed; a pruning record is written | None | NI / NV | All |
| V2-DAT-009 | Schema version, forward-only migration, refusal of incompatible versions | T | E1, E2 | — | A reader opened on a newer schema refuses; each migration is recorded | None | NI / NV | All |
| V2-DAT-010 | Coverage intervals record when each capability was valid | T | E1, E2 | SIM | A scripted availability pattern is reproduced by the coverage records within one sample period | None | NI / NV | All |
| V2-DAT-011 | The daily report is deterministic and reproducible | T | E1 | — | Two generations from one database and configuration are identical | None | PI / NV | All |
| V2-DAT-012 | The report has the required content | T, I | E1 | — | A report from a synthetic day has every listed section, with values equal to an independent computation | None. Existing code conflicts | CF / NV | All |
| V2-DAT-013 | Durations cover only recorded intervals | A, T | E1 | — | On synthetic records with gaps the totals equal the AN-19 definitions; unobserved time is attributed to no state | AN-19 [DER] | CF / AN | Tests |
| V2-DAT-014 | Barking is reported as episodes with the limitation | T, I | E1 | — | The report shows episode count, total duration and the attribution statement; no bark count | None. Existing code conflicts | CF / NV | Tests and inspection |
| V2-DAT-015 | No generative model produces report content | I | E1 | — | The report generator has no model dependency | None (the existing generator is template-based) | IU / NV | Inspection of the V2 generator |
| V2-DAT-016 | Reports are daily, on demand and retroactive, with no motion | T | E1, E2 | — | Missed days are generated at the next run; the generator has no ROS dependency | None | PI / NV | All |
| V2-DAT-017 | Report access is read-only, local, without control functions | I, T | E1, E2 | — | The server binds to the configured local address; only retrieval of static files succeeds | None | PI / NV | All |
| V2-DAT-018 | Raw capture exists only in commissioning profiles | I | E1 | — | Capture code is absent from the operational profile closure | None | NI / NV | Inspection |
| V2-DAT-019 | Record times are UTC with a monotonic sequence | T | E1 | — | Records have UTC bounds and a source sequence; the report states its time zone | None. Existing code conflicts | CF / NV | All |
| V2-DAT-020 | Location labels come from operator-defined site configuration; no secrets tracked | I | E1 | — | Zones are read only from the site configuration bound to a map identity; no placeholder zones remain in package configuration; no credential, passphrase, token or key is tracked | None. Existing content conflicts (placeholder rooms, IG-092) | CF / NV | Inspection |

**Table 32-12 — Verification matrix: Interfaces (V2-IF).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-IF-001 | Each interface has one authoritative producer | I, T | E1, E2 | — | For each row of the interface register the publisher count equals the register | None. Existing code conflicts | CF / NV | All |
| V2-IF-002 | Acquisition time is carried and preserved | I, T | E1, E2 | — | The stamp of each derived message equals the stamp of its source | None. Existing code conflicts | CF / NV | All |
| V2-IF-003 | Invalid values use status fields, not sentinels | I, T | E1 | — | Message definitions and unit tests show no zero-as-invalid convention | None. Existing code conflicts | CF / NV | All |
| V2-IF-004 | QoS, rate and freshness follow the register | I, T | E1, E2, E6 | P-SAF-03; IP for E6 | Configured QoS equals the register; measured rates on the targets within 10 % of the stated rate (proposed) | None | NI / NV | All |
| V2-IF-005 | A version mismatch between hosts is detected | T | E2 | — | Hosts with different interface versions: mission readiness false with the reason | None | NI / NV | All |
| V2-IF-006 | Operational nodes publish no bench topics | I, T | E1, E2 | — | The operational topic list has no bench or commissioning topic | None. Existing code conflicts | CF / NV | All |
| V2-IF-007 | Retired interfaces are removed in coordinated changes | I | E1 | — | For each retired interface no producer, consumer, launch entry or test remains (checklist of §11.6) | None | NI / NV | Inspection at each migration step |
| V2-IF-008 | The host uses only documented firmware behaviour and tolerates its failure modes | I, T | E1, E2 | SIM; VO-01 | Each failure mode of §12.3 and §12.4, injected, gives the specified host behaviour | None | PI / NV | All; confirmation on the installed firmware |
| V2-IF-009 | Consumers enforce the maximum age of their inputs | T | E2 | SIM | Each consumer rejects and reports over-age data on each of its inputs | None. Existing code conflicts | CF / NV | All |

**Table 32-13 — Verification matrix: Configuration and calibration (V2-CFG).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-CFG-001 | Calibration is resolved with the Option C+ precedence at run time | T | E1, E2 | — | Layer combinations give the expected effective value through the launch path | `tools/calibration` offline tests [HIS], library only | NI / NV | The run-time path |
| V2-CFG-002 | Each parameter has one nominal owner; the register is not read at run time | I | E1 | — | No code reads this document or a register derived from it; each parameter has one defining file | None | PI / NV | Inspection |
| V2-CFG-003 | Resolution happens at launch as overrides; protected files are untouched | I, T | E1, E2 | — | After a launch the 18 protected files are byte-identical; generated files exist only in the run-time directory | None | NI / NV | All |
| V2-CFG-004 | All consumers get the same value and report their configuration identity | T | E2 | — | All reported identities are equal; a deliberately divergent node is detected | None | NI / NV | All |
| V2-CFG-005 | Invalid calibration fails resolution and motion functions do not start | T | E1, E2 | — | Each invalid case gives a resolver error and `FLT-CFG`; the driver is not started | Library tests of the validation rules [HIS] | NI / NV | Launch behaviour |
| V2-CFG-006 | Overrides are local, attributed, expiring, visible and restricted | T, I | E1, E2 | — | An override of a safety parameter is refused; an active override appears in the identity and in records | Library tests of attribution and expiry [HIS] | NI / NV | Visibility and restriction at run time |
| V2-CFG-007 | No historical value is accepted without a recorded owner acceptance | I | E1 | — | Each entry of the accepted-calibration file cites an acceptance record | None (no accepted file exists) | IU / NV | Inspection when the file is created |
| V2-CFG-008 | Each parameter has a change class | I | E1 | — | Every parameter of the effective set has a class in its schema | §26.7 [PRO] | NI / NV | Inspection |
| V2-CFG-009 | Configuration is schema-validated; unknown keys are errors | T | E1 | — | An unknown key, a wrong unit or an out-of-range value gives a resolver error naming the key | None | NI / NV | All |
| V2-CFG-010 | Mission configuration is validated and bound to a map | T, I | E1, E2 | — | A route file without a map identity, outside the budget bounds or without a degraded-monitoring policy is rejected; the placeholder waypoint file is not used | None. Existing content conflicts | CF / NV | All |
| V2-CFG-012 | Override expiry during operation ends motion without changing values | T | E1, E2 | SIM | With a motion-relevant override expiring mid-mission: the lease is not renewed, the mission ends `ABORTED_SYSTEM_FAILURE` (*configuration expired*), no effective value changes before restart, and no lease is issued until re-resolution and a new request | None | NI / NV | All |
| V2-CFG-011 | The calibration slots of `geometry.yaml` stay null | I | E1 | — | Slots are null at every commit | CAD baseline guard in CI [HIS] | IU / HD | Continued guard evidence |

**Table 32-14 — Verification matrix: Deployment and runtime identity (V2-DEP).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-DEP-001 | Six profiles with roots and entry points | I | E1 | — | The manifest defines six profiles, each with roots and entry points | Groundwork `profiles.yaml` for the existing packages [HIS] | PI / NV | The V2 manifests |
| V2-DEP-002 | Operational profiles contain only what their host needs | A, I | E1 | — | Closure tool on the 19-package graph: 11 for the Jetson, 6 for the Pi operational; 12 and 7 for the commissioning profiles; none unneeded | §30.2 [DER]; closure-tool tests [HIS] | CF / AN | Closure computed on the V2 packages |
| V2-DEP-003 | Each profile has a manifest with versions and hashes | I, T | E1, E2 | — | Every external dependency and asset of a clean install appears in the manifest; none is undeclared | None | PI / NV | All |
| V2-DEP-004 | A runtime identity is published and recorded at start | T, I | E2, E6 | IP for E6 | The identity message and record contain every element of §30.5 | None | NI / NV | All |
| V2-DEP-005 | Unestablished identity elements are reported as such | I, T | E1, E2 | — | Elements without a source read *not established* | None | NI / NV | All |
| V2-DEP-006 | "Qualified" requires clean-environment evidence | I | E1 | — | Each profile's qualification record cites a clean install, build, test and launch on its target | None | NI / NV | Evidence per target |
| V2-DEP-007 | Deployments come from a tag; a modified tree is flagged | T | E2 | — | A build from a modified tree sets the flag in the identity | None | NI / NV | All |
| V2-DEP-008 | Operational and commissioning profiles never share a device | T | E2 | SIM | The second entry point refuses to start while the device lock is held | None | NI / NV | All |
| V2-DEP-009 | Excluded functions are not installed as entry points | I | E1 | — | The operational profile's executables and launch files contain no excluded function | None. Existing code conflicts | CF / NV | Inspection |
| V2-DEP-010 | Device naming and permissions are deterministic | I, T | E1, E5 | VO-11; IP | Role names resolve to the intended devices across 10 restarts and re-connections; permissions are as the profile states (proposed) | None | CF / NV | All |
| V2-DEP-011 | Humble and CycloneDDS are retained; compatibility is evidenced | I, T | E1, E6 | IP | Each row of the compatibility table of §28.2 has install, build and launch evidence | Development container only [HIS] | PI / NV | Evidence on both targets |

**Table 32-15 — Verification matrix: Operator interface (V2-HMI).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-HMI-001 | The console provides the listed functions | D, T | E2, E6 | SIM; IP for E6 | Each listed function is demonstrated from the console against the simulators | None | NI / NV | All |
| V2-HMI-002 | Supervision needs an explicit action from the workstation and a live connection | T | E2 | SIM; P-HMI-01 | A session exists only after the explicit action; an SSH session, an RViz window or a Foxglove session never creates one; no attention input is required (SC-16 for the background-page heartbeat) | None | NI / NV | All |
| V2-HMI-003 | The software stop is always available and correctly labelled | D, I | E2 | — | The control is present and enabled in every console state, with the specified label | None | NI / NV | All |
| V2-HMI-004 | Motion-status distinctions, battery validity and link states are shown separately | D, I | E2 | — | Each item of §25.3 has its own indicator | None | NI / NV | All |
| V2-HMI-005 | Re-authorization is an explicit sequence | T, D | E2 | SIM | A request before clearing is refused; the full sequence succeeds | None | NI / NV | All |
| V2-HMI-006 | Requests are accepted only from the gateway with a valid session | T | E2 | SIM | A direct service or action call without a valid session identifier is rejected | None. Existing code conflicts (open services) | CF / NV | All |
| V2-HMI-007 | RViz has no path to command motion | I, T | E1, E2 | — | The RViz configuration has no goal or pose tool bound to a command interface; a foreign goal raises `FLT-NAV-FOREIGN` | None. Existing configuration conflicts | CF / NV | All |
| V2-HMI-008 | Operator-link loss and Pi-link loss are distinct | T | E2 | SIM | Each loss has its own indicator and its own response (DG-01, DG-02) | None | NI / NV | All |
| V2-HMI-009 | The console gives access to daily reports | D | E2 | — | The console links to the report index and a report opens | None | PI / NV | Demonstration |
| V2-HMI-010 | The console stays a single-purpose local page | I | E1 | — | Console functions equal the lists of V2-HMI-001 and V2-HMI-009 | None | NI / NV | Inspection |

**Table 32-16 — Verification matrix: Operations (V2-OPS).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-OPS-001 | Start-up neither starts a mission nor authorizes motion | T | E2, E6 | SIM; IP for E6 | 20 cold starts (proposed): mode `MONITORING`, lease `NONE`, no non-zero `m` | None | PI / NV | All |
| V2-OPS-002 | Every node publishes a status; readiness is per capability | T | E2 | SIM | Every operational node publishes its status; the readiness table of §29.1 is reproduced by test | None | NI / NV | All |
| V2-OPS-003 | The system behaves as the degraded-operation table states | T | E2, E6 | SIM; IP for E6 | One fault-injection test per row DG-01 to DG-15 gives the stated response, availability and authorization | None | NI / NV | All |
| V2-OPS-004 | Motion never resumes automatically | T | E2 | SIM | After a latch, a restart or a simulated power interruption there is no motion without a new operator sequence | None | NI / NV | All |
| V2-OPS-005 | Passive functions continue while motion is inhibited | T | E2 | SIM | With a latched fault, dog state, acoustic episodes and records continue | None | PI / NV | All |
| V2-OPS-006 | Clocks are synchronized, the offset is reported and enforced | T | E2, E6 | P-TIM-01; IP for E6 | Offset published every 10 s; an injected offset above 20 ms makes cross-host evidence not evaluable [PRV] | None | NI / NV | All; achievable offset |
| V2-OPS-007 | Time-outs are monotonic; records are UTC | I, T | E1, E2 | — | A wall-clock step of one hour during a run changes no time-out behaviour | None | PI / NV | All |
| V2-OPS-008 | Shutdown is orderly and claims nothing about physical power | T | E2 | SIM | The sequence runs in order; no text makes a claim about the physical power state | None | NI / NV | All |
| V2-OPS-009 | Restarted motion-chain processes are inhibited | T | E2 | SIM | Kill and restart of each motion-chain process gives the inhibited state, latched where §23.7 says so | None | NI / NV | All |
| V2-OPS-010 | DDS peers are static and multicast is off; no secrets tracked | I | E1 | — | Peers come from the site configuration; multicast is disabled; no credential or key is tracked | Existing static-peer configuration [IMP] | PI / NV | Inspection |
| V2-OPS-011 | Resources are measured on the targets against budgets | T | E6 | IP; P-TIM-03 | CPU, memory, storage, latency and bandwidth recorded per process against §28.3; reserves at least as allocated | None | NI / NV | All |
| V2-OPS-012 | After power loss the database recovers and the system starts inhibited | T | E2 | — | Abrupt termination: database recovers, interruption recorded, start inhibited | None | NI / NV | All |
| V2-OPS-013 | Health changes are recorded, with periodic snapshots | T | E2 | SIM; P-DAT-07 | Each status change gives one health event; a snapshot every 60 s [PRV] | None | NI / NV | All |

**Table 32-17 — Verification matrix: Simulation and development (V2-SIM).**

| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |
|---|---|---|---|---|---|---|---|---|
| V2-SIM-001 | Non-physical data is identified | T, I | E1, E2 | — | Records made with the simulators carry the mock, simulated or replay source; none carries the physical source | None | NI / NV | All |
| V2-SIM-002 | Operational launch files have no mock option | I, T | E1 | — | Operational launch files declare no mock argument; operational nodes have no mock branch | None. Existing code conflicts | CF / NV | Inspection |
| V2-SIM-003 | No actuator port is opened outside physical environments | I, T | E1, E2 | — | The driver refuses a physical device path under a non-physical profile; the images contain no device rules | None | PI / NV | All |
| V2-SIM-004 | Environments are distinct and evidence is labelled | I | E1 | — | Every verification record names its environment E1 to E7 | §31.2 [PRO] | PI / NV | Evidence records |
| V2-SIM-005 | Device simulators reproduce documented firmware behaviour | T | E1, E2 | — | Conformance tests against §12.3 and §12.4: frame period, auto-stop, record rates, CRC, reset behaviour | None (existing mocks lack timing and faults) | PI / NV | All; comparison with captured device traces in E5 |
| V2-SIM-006 | Non-physical records go to a separate database | T, I | E1, E2 | — | The operational store rejects records whose source is not physical | None | NI / NV | All |

### 32.5 Existing evidence and its limits

| Evidence | Configuration | Establishes | Does not establish |
|---|---|---|---|
| Workspace regression [HIS, EBR corrective actions record]: 11 of 11 packages built, 502 of 502 tests passed | Development container (ROS 2 Humble, arm64) on the developer host; existing V1-era code with mocks | The existing workspace builds and its own tests pass in that container | Any V2 requirement; any behaviour on the Jetson or the Pi; any behaviour with hardware. Most of the tested behaviour is superseded by this design |
| CAD and description suite [HIS]: 192 of 192 checks; CAD baseline guard and its mutation tests in CI | Offline; tagged CAD baseline | Geometry files equal the approved baseline; the description expands consistently; the footprint is the CAD footprint | That the physical robot matches the CAD model (VO-28); sensor mounting accuracy |
| Offline tool tests [HIS]: kinematics, calibration layers, deployment closure | Offline | Library arithmetic and rule handling | Run-time integration |
| Gazebo smoke tests [HIS] | Simulation image; simulated lidar and drive | The description loads and Nav2 runs in simulation with the CAD footprint | Real sensing or motion; V2 mission behaviour |
| UT-OAK-01 [HIS] pass; DT-OAK-01 [HIS] smoke | Bench: OAK-D Lite, existing detector node, existing model file (identity not recorded), bench host | The pipeline produced detections at about 4.97 Hz; a dog-class detection was produced for the bench target in 79 % of cycles | Precision, recall, range limits, performance on Billie or in the home |
| UT-OAK-02 [HIS] qualified pass | Bench: flat target at 1.492 m (the required 2.00 m distance was not used) | Median depth 1.449 m (bias −0.043 m), robust σ ≈ 0.012 m, valid fraction 96.7 % at that range on that target | Depth behaviour on a furred, curved target; any other range |
| UT-THM-01 [HIS] pass; UT-THM-02 [HIS] characterization | Bench: MLX90640 on the Pi, existing node | Frame rate 3.93 Hz; temporal noise ≈ 0.36–0.39 °C; background spatial σ ≈ 0.44 °C; apparent-temperature bias +10.7 °C against a ±1.5 °C reference on a hot object | Contrast of a dog; emissivity effects of fur; range behaviour |
| DT-THM-01 [HIS] **fail** | Bench: existing absolute-threshold method; hot-object target | The existing method gave 7.84 % false positives on an empty scene | Anything about the proposed contrast method |
| UT-AUD-01 [HIS] **fail** | Bench: XVF3800 at the bench gain | Clipping occurred (0.785 % of samples on speech; impulses above the 0.1 % criterion) | A usable gain setting |
| DT-AUD-01 [HIS] smoke; DT-AUD-02 deferred | Bench: one bark, existing classifier and model file (identity not recorded) | One bark produced two consecutive positive windows with different top classes | Detection performance; episode behaviour |
| Battery divider and UT-BAT-01 points [HIS, OWN; issue #44 and the recovered bench records, §15.2] | Sensor Nano on the bench host; run-time constants apparently k = 5.7012 and V<sub>ref</sub> = 4.650 V (inferred from the recorded points) | Resistances measured (ratio 5.7012); measured rail ≈ 4.650 V; five-point error against a DMM: mean +0.187 V (+1.7 %), maximum 0.223 V, RMSE 0.188 V; an inferred effective reference ≈ 4.573 V | The reference on the Jetson port (VO-23); in-system accuracy; acceptance (the provisional bench criteria of 0.20 V maximum and 0.15 V RMSE were not met). The **+15.1 %** figure is a prediction for the nominal constants, not a measured error |
| UT-BAT-02 [OWN, reported] | Bench host, existing mission node | Owner-reported: a low-voltage condition propagated to `SAFE` (≈ 52.55 ms reported); raw records not in the repository | Independent confirmation; behaviour with the V2 monitor |
| UT-BAT-02B [HIS] **fail** | Existing mission controller, injected voltages, no hardware | At exactly 10.5000 V the controller does not enter `SAFE` (strict comparison, BLK-05); 10.5001 V and 10.4999 V behave as required | Any V2 behaviour; any motion effect (`SAFE` is a label, §22.2). The fail-open handling of missing data is a code-inspection finding (§15.2), not a result of this test |
| Motor and encoder tests [HIS] | Firmware `d3224f0` with the **previous** J4 harness | Behaviour of that configuration | Anything about the rewired harness (HF-03) or the installed firmware (VO-01) |

Use of the historical sensor results in this design: they set expectations for rates and noise
floors (inputs to AN-13, AN-14, AN-15), and two of them motivate design changes (thermal contrast
method; clipping flag and gain characterization). None is used as an acceptance result.

### 32.6 Representative verification objectives and the mission validation scenario

**Table 32-1 — Representative objectives.** "Criterion basis" states whether a number is justified
now or must come from characterization.

| Topic | Objectives | Environment | What is measured | Criterion basis |
|---|---|---|---|---|
| Motor command conversion | SVO-MOB-002, -004, -005 | E1 | Counts per frame against the AN-02 expression over the speed range; curvature after scaling; reporting of sub-minimum targets | Exact arithmetic: justified now |
| Encoder signs and calibration | SVO-MOB-016, -003; VO-06, VO-07 | E2 for the gating logic; E5 for the physical record | That no closed-loop command is possible without the record; then, on hardware, wheel identity, direction per command sign, count sign, counts per revolution | Gating: binary. Physical values: from VO-06 and VO-07, with an acceptance procedure defined by the Integration Plan |
| Serial parser validity | SVO-MOB-011, -012; SVO-PWR-006; SVO-IF-008 | E1, E2 | Every documented reply and record form; every malformed form (truncation, bad CRC, wrong length, interleaving, text lines) | Binary: each malformed input rejected and counted; no exception; no value published from a rejected record |
| Battery source ownership | SVO-PWR-001, -002; SVO-MOB-018 | E1, E2 | Publisher count; inputs of the battery monitor; absence of battery code in the motor driver | Binary |
| Measurement uncertainty and stale data | SVO-PWR-003, -004, -006, -009, -010, -013 | E1, E2; E5 for accuracy | Validity state sequence under injected faults; response to loss of validity (no grace); refusal of manual and mission motion when uncalibrated; conversion arithmetic; on hardware, reading against a reference meter | Logic: binary. Accuracy: ±0.15 V is the AN-06 estimate with an in-situ reference; the historical error (≈ 0.19 V, 1.7 %) did not meet the bench criteria; the accepted figure follows VO-23 |
| Physical qualification gating | SVO-SAF-022, -023; SVO-MOB-016 | E1, E2 | Refusal of each operational mode for each missing or mismatched PQR element; commissioning tool refusal without an activity authorization | Binary |
| Command gating | SVO-MOB-009; SVO-SAF-003, -006, -017 | E2 | Serial trace for every combination of lease state and source selection | Binary: no non-zero motor command outside a valid lease |
| Authorization expiration | SVO-SAF-004, -005, -019; SVO-MOB-010 | E2; E6 for timing | Time from the triggering event to a zero command on the serial line, per layer; separately, firmware acknowledgement, measured wheel cessation and (E6) physical cessation | AN-08 conditional estimates [PRV], confirmed or revised with measured jitter; not stopping times |
| Operator supervision loss | SVO-SAF-009; SVO-HMI-002, -008 | E2; E6 | Time from heartbeat stop to zero command and latch; behaviour on page close and network loss; heartbeat delivery with the console in the background on the MacBook Pro (SC-16); no resumption on reconnection | 2.17 s [PRV] from AN-08 (OQ-02 resolved: connectivity only) |
| Fault latching | SVO-SAF-007, -010; SVO-OPS-004 | E2 | For each class A code: latch set, persistence across supervisor restart, refusal to clear while the cause persists | Binary |
| Mission cancellation | SVO-MSN-012, -013 | E2, E3; E6 | Cancellation from every state; order of revocation before the Nav2 cancel; behaviour with Nav2 unresponsive; every row of the race table; stop confirmation time | Binary for logic; 3 s [PRV] for stop confirmation |
| Degraded-operation policy | SVO-SAF-020, -021; SVO-OPS-003 | E2 | Each row of the PC-08 table of §29.3 by fault injection during a mission | Binary: the specified outcome and authorization state |
| Override expiry | SVO-CFG-012 | E1, E2 | Expiry mid-mission | Binary |
| Sequential search ordering | SVO-MSN-005, -018 | E2, E3 | Order of goals sent, with and without acoustic, thermal and last-known inputs | Binary: identical order |
| Bounded recovery | SVO-NAV-009, -015; SVO-MSN-011 | E3 | Retries per goal, attempts per waypoint, absence of reverse motion, outcome after consecutive skips | Binary against the configured budgets |
| Observation-driven repositioning | SVO-MSN-006 to -010; SVO-SYS-007 | E1, E3; E7 | Motion during adequate observation (none); number, spacing and trigger of repositionings; distance of every goal to the dog estimate | Binary against the budgets and the minimum standoff [PRV] |
| Proximity hold across mission boundaries (SRB-01) | SVO-MSN-010; SVO-SAF-016 | E2, E3 | Simulated dog placed inside 0.6 m during an observation, then removed from view; the mission is canceled and a new mission requested; then the area-clear confirmation is given with the dog (a) out of view and (b) still observed inside 0.6 m | Binary: the new mission is refused and no navigation command reaches the driver while the hold is active; confirmation accepted in (a), refused in (b); after release, motion still needs every other condition of §23.4 |
| Small-animal obstacle coverage | SVO-NAV-013 | E1 (geometry); E5 and E6 for confirmation | The blind regions of AN-11 against measurements with objects of known height at known positions; presence of restrictions R-1 to R-7; keep-out removal at expiry (explicit empty update) | Geometry: the AN-11 values within measurement tolerance. No protection criterion is proposed, because none is claimed |
| RGB dog detection precision and recall | SVO-PER-001; SVO-COG-003 | E4 with labelled data from E5 | Per-frame precision and recall by range band and pose; rate of false confirmed presence per hour of valid observation; time to confirmation | **No numerical target is proposed.** No evidence exists for this detector on this dog in this home. The target is set after the first labelled data set, as a trade between missed observation and false records |
| Dog localization uncertainty | SVO-PER-005; SVO-COG-016 | E5; E4 | Range and bearing error against a surveyed target position at 1 to 3 m, stationary robot; then on a dog-like target | The AN-13 model is the proposed bound [DER]; it is accepted or revised from the data |
| Thermal candidate and association performance | SVO-PER-011; SVO-COG-005 | E4; E5 | Candidate rate on an empty scene; candidate presence and bearing error on a warm target by range; share of detections that are evaluable; corroboration rate when the dog is present and visible | Geometry: bearing within the AN-14 gate. Rates: no target proposed; corroboration is supporting evidence only and gates nothing |
| Barking episode detection | SVO-PER-016, -018 | E4 with labelled recordings | Episode-level detection: labelled episodes found, spurious episodes per hour, error of episode start, end and duration | No target proposed until labelled data exists; consolidation logic itself is binary |
| Duplicate-count prevention | SVO-PER-018; SVO-DAT-004, -014 | E1, E2 | One bark across overlapping windows; one episode delivered twice; one record ingested twice | Binary: counted once |
| Loud-noise event detection | SVO-PER-017 | E1, E4; E5 | Events on synthetic level steps; events on recorded household sounds; behaviour with automatic gain control | Logic: binary at the configured margin [PRV]. Margin value from characterization |
| Motion classification | SVO-COG-008 | E4; E6 | Agreement with labelled moving and stationary intervals; latency of a change; share of time reported unknown | Thresholds are AN-16 derivations [PRV]; target agreement set with the labelled data |
| Cross-host timing | SVO-OPS-006; SVO-COG-012 | E2; E6 | Measured offset and its stability; behaviour when the bound is exceeded; end-to-end ages against AN-09 | Logic: binary. Bound 20 ms [PRV], set from what the network achieves |
| Structured persistence | SVO-DAT-001 to -006, -009 | E1, E2 | Schema conformance; atomicity under process kill; idempotence; integrity recovery | Binary |
| Data loss accounting | SVO-DAT-007, -010 | E2 | Records produced, stored and accounted as lost, for outages shorter and longer than the spool | Exact balance: produced = stored + accounted lost |
| Daily report accuracy | SVO-DAT-011 to -014 | E1; E4; E7 | Report values against an independent computation on synthetic days; against a human-annotated timeline in the validation scenario | Synthetic: exact. Against annotation: tolerance set after replay evaluation |

**End-to-end mission validation scenario MV-01 (defined, not executed).** Approval of this document
does not authorize it. It presupposes an approved Integration Plan, the applicable DD-01
prerequisites, a PQR that authorizes `MISSION` with environmental restrictions permitting the
scenario, completed subsystem objectives, accepted calibration, a mapped home with validated
routes, and the owner nearby throughout.

| Step | Activity | What it demonstrates | Pass criterion |
|---|---|---|---|
| 1 | Start both hosts | Start-up without motion; runtime identity | Mode `MONITORING`, no lease, identity recorded with no unexplained *not established* element |
| 2 | Passive monitoring with the dog at times in view | Monitoring without motion; coverage accounting | Records present; no motion command; coverage intervals match the observer's log |
| 3 | Operator opens a session and requests a patrol on a route of at least four waypoints | Request validation; authorization | Mission accepted only after validation; lease source navigation |
| 4 | The dog is encountered during the patrol | Detection, bounded observation, resumption | Observation within budget; patrol resumes to the waypoint that was active; no goal inside the minimum standoff |
| 5 | Patrol completes | Normal termination | `COMPLETED_PATROL`; robot stopped at a permitted location; mode `MONITORING` |
| 6 | Search with the dog at a later waypoint; during observation the dog moves so that framing becomes inadequate | Sequential search; observation; one repositioning | Waypoints visited in order; `COMPLETED_FOUND`; at most the budgeted repositionings, each with a recorded reason |
| 7 | Search with the dog not on the route | Exhaustion | `COMPLETED_NOT_FOUND`, reported as not found on the route, not as absent |
| 8 | Operator cancels during a navigation leg | Cancellation | Stop confirmed within the stated time; `CANCELED_BY_OPERATOR` |
| 9 | The MacBook Pro's connection is interrupted during a navigation leg (for example Wi-Fi off) | Supervision loss | Stop and latch within the stated time; no motion on reconnection until the re-authorization sequence |
| 10 | The Pi link is interrupted during a mission | Degraded operation (PC-08) | Mission ends in an orderly way, `ABORTED_SYSTEM_FAILURE` (reason Pi link lost), no latch; Pi-side sensing continues; spool drains afterwards; losses accounted; a new mission is possible after the link returns and a new request |
| 11 | Naturally occurring barking and household noise during monitoring | Acoustic episodes without provocation | Episodes and loud-noise events recorded with attribution limits. The dog is not provoked and no sound is played to it |
| 12 | Daily report generated after local midnight | Reporting | Report sections complete; durations and counts agree with the observer's annotated timeline within the tolerance set beforehand; every reported gap corresponds to a real one |
| 13 | Audit | Privacy and integrity | No raw audio, image or thermal frame stored; every record carries a configuration identity; no motion command in the serial trace outside a valid lease |

### 32.7 Traceability example

**Figure SW-37 — Traceability from a decision and from a hardware fact to verification (example).**
Two chains are shown: one from an owner decision, one from a hardware finding. Every requirement
has the same structure.

```mermaid
flowchart LR
  subgraph C1["Chain from an owner decision"]
    D1["V2D-AD-05<br/>supervised operation;<br/>OQ-02 connectivity contract"] --> S1["V2-SYS-009<br/>motion only with a live<br/>workstation connection"]
    S1 --> R1["V2-SAF-009<br/>connection loss inhibits and latches"]
    S1 --> R2["V2-HMI-002<br/>explicit supervision"]
    R1 --> A1["Allocation<br/>safety_supervisor, operator_gateway<br/>IF-ROS-21, IF-ROS-22<br/>P-HMI-01, AN-08"]
    R2 --> A1
    A1 --> V1["SVO-SAF-009, SVO-HMI-002<br/>E2 fault injection, E6 timing"]
    A1 --> G1["Gap IG-067<br/>no supervision session today"]
  end
  subgraph C2["Chain from a hardware finding"]
    H1["HF-03, VO-06, DD-01<br/>direction and sign unverified"] --> R3["V2-MOB-016, V2-SAF-022<br/>refuse non-zero m without<br/>the PQR qualification"]
    R3 --> A2["Allocation<br/>motor_nano_driver, resolver, PQR<br/>P-MOB-04, condition C6"]
    A2 --> V2["SVO-MOB-016, SVO-SAF-022<br/>E2 gating test"]
    A2 --> G2["Gap IG-006, IG-098, IG-116<br/>no gating, no acceptance record, no PQR"]
    V2 -.-> P2["Physical record itself: VO-06<br/>Integration Plan, not this document"]
  end
```

### 32.8 Conditions on evidence

| Condition | Rule |
|---|---|
| Configuration binding | Each evidence record names the environment, commit, configuration identity, firmware identity (or *not established*), hardware and data source |
| Regression | A change to a requalification-required or engineering-authorized parameter (§26.3), or to an allocated component, returns the dependent objectives to *not verified* |
| Simulators | Evidence from E2 and E3 is valid for logic and integration only. It is never cited for motor, sensor or timing behaviour on the targets |
| Historical results | Cited with their configuration; never upgraded to V2 evidence by reference |
| Independence | Report accuracy is judged against data produced independently of the system (synthetic ground truth or human annotation) |

---

## 33. Hardware–software traceability

This section dispositions every software-relevant hardware finding (HF), every hardware
verification obligation (VO) and DD-01. "Dependency" states what the software design relies on;
"Blocks" states what cannot be relied on, in operation, until the item is closed. **None of these
items blocks approval of the software design**: the design is written to be correct whatever their
outcome, by keeping the affected function disabled, parameterized or flagged.

### 33.1 Hardware findings

| HF | Finding (short) | Software disposition | Requirements | Design reference |
|---|---|---|---|---|
| HF-01 | RevB firmware applies; the installed build is unrecorded; generic pin commands can drive bridge inputs | Firmware identity reported *not established*; protocol role check; command whitelist; raw-PWM and gain commands only in the commissioning tool | V2-MOB-008, -017; V2-SAF-018; V2-DEP-005 | §12.2, §12.3, §30.5 |
| HF-02 | PID frame 33 ms; integer counts per frame; auto-stop 500 ms | Conversion with the firmware frame period; quantization and dead band handled and reported; driver cycle and freshness below the auto-stop; time-out ordering checked by the resolver | V2-MOB-002, -005, -010; V2-SAF-019 | §13.6, §23.8, §26.4 |
| HF-03 | Wheel identity, direction and encoder sign unverified with the corrected J4 harness | No sign parameter changed; non-zero closed-loop commands refused until the PQR records the VO-06 qualification | V2-MOB-016; V2-SAF-006, -022 | §13, §23.4, §23.9 |
| HF-04 | Speed zero is a brake | The software stop is `m 0 0`; described as braking by command, not as removal of power | V2-SAF-014 | §23.5 |
| HF-05 | 2000 counts per revolution is historical | N is a calibration parameter; nominal until accepted; odometry marked accordingly | V2-MOB-003; V2-CFG-007 | §13.8, §26.7 |
| HF-06 | Opening the Motor Nano port resets it; inputs undriven meanwhile | One open per driver lifetime; boot wait; inhibited until verified; device lock; no claim about the reset interval | V2-MOB-006; V2-DEP-008 | §12.2, §13, §29.5 |
| HF-07 | Two CH340 devices on the Jetson may be indistinguishable | Role names by physical port path **and** protocol role verification by each driver; a role fault latches | V2-MOB-007; V2-DEP-010 | §12.2, §30.4 |
| HF-08 | Motor Nano A0 unconnected | Motor Nano battery path removed; the driver has no battery function | V2-MOB-018; V2-PWR-001 | §13, §15 |
| HF-09 | Sensor Nano is the sole battery source; `B` is a raw count referenced to AVcc | One battery publisher on the Jetson; ratio and reference are calibration parameters | V2-PWR-001, -002, -003 | §14, §15 |
| HF-10 | The nominal constants would over-read by a **predicted** ≈ 15.1 % on the characterized hardware (hypothetical, not measured); the measured historical error with bench constants was ≈ 0.19 V (≈ 1.7 %); thresholds not approved. Hardware Revision 2 (HW HF-10, corrected by ERR-HW-02) states the same characterization (§36.6) | No inherited threshold; state marked uncalibrated; **no operational motion, manual included, without accepted calibration**; thresholds by the AN-07 method | V2-PWR-003, -007, -013 | §15.2, §15.4, §15.6 |
| HF-10a | Some measurement faults are undetectable in software | The detectable checks are implemented; no claim of complete detection; residual risk stated | V2-PWR-006 | §15.5 |
| HF-10b | The divider can drive A0 while the Sensor Nano is unpowered | Readings in the settling time and in partial-power conditions are invalid; software sequencing is not presented as protection | V2-PWR-010; V2-OPS-008 | §15, §29.5 |
| HF-11 | Pack voltage only | No per-cell values; no state of charge | V2-PWR-005 | §15 |
| HF-12 | Sensor Nano record types and rates | Production driver on the Jetson implementing the documented framing; magnetometer and pressure records parsed, published only as diagnostics | V2-IF-008 | §12.4, §14 |
| HF-13 | IMU orientation unverified | IMU not fused; optional capability enabled only after an accepted orientation record | V2-NAV-007; V2-SYS-015 | §16 |
| HF-14 | OAK-D on Jetson USB 3; a USB brown-out can reset the Motor Nano | Detector loss and Motor Nano reset are detected independently; a reset latches `FLT-BASE-RESTART` | V2-PER-008; V2-OPS-003 | §18.8, §29.3 |
| HF-15 | MLX90640 on Pi I²C bus 1 at 0x33 | Bus and address are honoured configuration | — | §19, §30.4 |
| HF-16 | XVF3800 on Pi USB; no speaker or amplifier | Audio-output code removed; power policy keeps the on-board amplifier off | V2-SYS-004, -010; V2-PER-022 | §20, §10.4 |
| HF-17 | NoIR camera excluded | Node, launch entry and topic removed | V2-SYS-010; V2-DEP-009 | §10.4 |
| HF-18 | No motor-power-present feedback; an accepted command does not show motion | Six separate status items; power availability *not sensed*; no-motion and uncommanded-motion detection from encoder counts | V2-SAF-011, -012; V2-MOB-014 | §13.9, §23 |
| HF-19 | Battery bus unregulated; lower operating limit and converter minimums unconfirmed | Thresholds remain *to be determined*; method defined; fast path for deep excursions | V2-PWR-007, -012 | §15.6 |
| HF-20 | The only motor-specific stop is software; the master switch is not an emergency stop | Terminology and labels; no representation of the software stop as isolation; residual limitations stated | V2-SYS-013; V2-SAF-013, -014; V2-HMI-003 | §23.9, §23.12, §25 |
| HF-21 | Nominal wheel speed 0.463 m/s; the existing limits use 98 % of it | Per-wheel limit with uniform scaling; provisional envelopes well below the nominal figure; limits are parameters with status | V2-MOB-004, -019; V2-NAV-016 | §13.7, §26.7 |
| HF-22 | Bus energized with the Sensor Nano unpowered is a possible state | As HF-10b | V2-PWR-010 | §29.5 |

### 33.2 Hardware verification obligations

"Software relation" is what the software design does about the obligation. "Until closed" is the
software-side restriction that stays in force. Obligations with no software consequence are listed
so that the disposition is complete.

| VO | Obligation (short) | Software relation | Until closed |
|---|---|---|---|
| VO-01 | Installed Motor Nano firmware build | Identity field; protocol role check; AN-08 assumes RevB timing | Identity *not established*; firmware-layer timing unconfirmed (SVO-SAF-019) |
| VO-02 | Motor Nano seating | None | — |
| VO-03 | PCB inspection and harness continuity | None | — |
| VO-04 | Encoder connector mapping | None directly; precedes VO-06 | — |
| VO-05 | Distribution wiring | None | — |
| VO-06 | Wheel identity, direction, encoder sign, negative feedback | Recorded in the PQR; condition C6; performed under a commissioning activity authorization (§23.10) | **No non-zero closed-loop command** (V2-MOB-016) |
| VO-07 | Encoder counts per revolution | `P-MOB-03` through accepted calibration | Odometry scale nominal; localization and envelope evidence provisional |
| VO-08 | Motor suppression capacitors | None directly; serial error counters will show noise effects | — |
| VO-09 | Motor current, L298N drop and temperature | Informs envelopes and duty; no software protection is claimed | Envelopes provisional |
| VO-10 | L298N module equivalence and jumpers | None; relevant to start-up states (DD-01) | No claim about start-up states |
| VO-11 | USB allocation and CH340 identification on the Jetson | Device rules by port path; protocol role verification | Role names unproven; role fault protects against a swap |
| VO-12 | OAK-D USB cable and power | Detector health reporting will show link problems | — |
| VO-13 | Motor data | Wheel-speed limit and nominal N | `P-MOB-03`, `P-MOB-10` provisional |
| VO-14 | Main fuse suitability | None. No software function substitutes for protection | — (hardware prerequisite for battery-powered tests) |
| VO-15 | Switch, terminals and conductors | None | — |
| VO-16 | Distribution voltage drops | Input to AN-07 thresholds | `P-PWR-05` to `-07` undetermined |
| VO-17 | Jetson input range | Input to AN-07 | as above |
| VO-18 | GeeekPi model and input range | Input to AN-07 | as above |
| VO-19 | `+5V_LOGIC` level | None directly; affects encoder signal margins seen as count plausibility | — |
| VO-20 | Power per scenario | Input to AN-07 and AN-17; mission duration budget | `P-MSN-01` provisional |
| VO-21 | Endurance | Mission duration budget | as above |
| VO-22 | Ground offsets | Battery measurement uncertainty (AN-06) | Battery state uncalibrated |
| VO-23 | ADC reference on the Jetson port and divider calibration | `P-PWR-01`, `P-PWR-02` through accepted calibration; PQR power-system qualification | Battery state uncalibrated; **all operational motion refused**, manual included (V2-PWR-003, -013) |
| VO-24 | Sensor Nano partial-power behaviour and sequencing | Settling-time invalidation; shutdown text; no protection claim | No software sequencing is treated as safe |
| VO-25 | IMU orientation | Accepted orientation record enables the optional IMU input | IMU not fused |
| VO-26 | Pi I²C loading | Thermal bus speed is a deployment parameter | `P-THM-08` provisional |
| VO-27 | ReSpeaker variant | Channel selection and control interface | `P-AUD-08` provisional |
| VO-28 | Sensor Nano location, masses, antenna clearance | None for software; CAD review | — |
| VO-29 | DD-01 motor safety functions | None is designed or assumed here (§23.9). Their status is recorded in the PQR, which restricts the modes it authorizes accordingly | The software stop remains the only motor-specific stop; all DD-01 prerequisites remain |

### 33.3 DD-01 prerequisites

| DD-01 prerequisite (HW §19.4) | Software position |
|---|---|
| Independent motor-power isolation method before powered motor commissioning | Not designed, not selected and not substituted. The software has no interface to such a function. If one is later installed with a feedback signal, the status item "motor-power availability" has a defined place for it (§23.9) |
| Defined safe start-up and reset behaviour before powered motor operation | Not established by software. The driver's open-once policy and boot wait reduce how often the undefined interval occurs; they do not define it |
| Direction and encoder-sign verification before closed-loop operation | Enforced as a software gate through the PQR (V2-MOB-016, V2-SAF-022); the verification itself is physical (VO-06) |
| Power-protection suitability before battery-powered tests | No software relation |
| Other distribution components | No software relation |
| Sensor Nano partial-power evaluation and arrangement | Readings invalidated in the conditions software can recognize; nothing more is claimed |
| Qualified emergency stopping capability before unrestricted autonomous operation | Not provided. V2 initial acceptance is supervised operation only (V2D-AD-05); this design proposes no unrestricted autonomous mode |
| Every prerequisite, for every powered activity | Recorded, satisfied or not, in the PQR (operational modes) or in the restrictions of a commissioning activity authorization; never inferred by software and never deferred beyond the activity that requires it |

Connector handling (J5, J6 and the battery connectors) appears in no software procedure, state or
operator text as a control or a response. The Figure 18 erratum (ERR-HW-01) is applied in hardware Revision 2 and closed (§3.3, §36.6).

### 33.4 CAD baseline and Option C+

| Item | Software disposition |
|---|---|
| CAD baseline tag `billiebot-cad-ros-baseline-v1.0.0` | Geometry, frames and footprint are taken from it unchanged; its identity is part of the runtime identity |
| 18 protected files, `ebr-strict` | Unchanged by this document. The design reaches calibrated values through generated overlays (§26.4). Under the owner's hybrid governance decision (OQ-05) implementation supersedes the five affected Tier 2 files by new files where practical; any change to a protected file needs explicit authorization and the geometry, configuration and equivalence checks |
| Option C+ layers | Become the run-time resolution of §26.4; precedence unchanged; in-file slots stay null |
| Nominal r 0.034 m, b 0.310 m | Used as nominal values with status; never called calibrated |

---

## 34. Existing-to-target implementation disposition

### 34.1 Disposition classes

| Class | Meaning |
|---|---|
| **Retain** | Kept as it is. Unqualified for V2 until verified |
| **Refactor** | Behaviour kept; structure, packaging, interfaces or configuration changed |
| **Redesign** | Function kept; behaviour replaced by the design of this document, reusing parts where stated |
| **Split** | Divided along a host or fault boundary |
| **Add** | New; no existing counterpart |
| **Remove** | Deleted from operational profiles because it conflicts with V2 or is superseded |
| **Exclude** | Outside the approved V2 scope [EXC] |

A disposition is a proposal for the backlog. **Nothing is changed, moved or removed by this
document.** The approach is selective restructuring (V2D-SA-01): no clean-sheet rewrite is proposed,
and no existing component is carried forward merely because it exists.

### 34.2 Disposition by component

| Existing component | Disposition | Reused | Replaced or removed | Target | Gaps |
|---|---|---|---|---|---|
| `billiebot_interfaces` | Refactor | Package and build set-up | All six messages, three services and five actions are replaced or removed; V2 definitions added with validity fields and a version | `billiebot_interfaces` | IG-113 |
| `billiebot_description` | Retain | Everything (CAD baseline, protected) | — | unchanged | IG-030 (simulation launch only) |
| `base_bridge` | Redesign | Serial framing of the `m`, `e`, `r` exchange; midpoint odometry integration; joint-state publication | Direct `/cmd_vel` input, `/e_stop`, battery path, mock, rate-based conversion | `motor_nano_driver` + `diff_drive` library | IG-001 to IG-012, IG-018, IG-020 |
| `mock_scan` | Refactor | Node | Its selection by an operational launch argument | `billiebot_sim` | IG-109 |
| Sensor Nano bench bridge and protocol parser | Refactor | Parser, CRC, reader thread, queue, message shape | Nominal conversion, bench topics, second battery publisher | `sensor_nano_driver` + protocol library in `billiebot_base` | IG-013 to IG-017 |
| — | Add | — | — | `battery_monitor`, `motion_arbiter`, `safety_supervisor` (`billiebot_safety`) | IG-019, IG-021 to IG-024, IG-083 to IG-088 |
| Nav2, AMCL, SLAM Toolbox, EKF configuration | Refactor | Stack selection, CAD footprint, costmap structure, planner and controller choice | Velocity path, limits, recovery behaviours, forced initial pose, pose fusion, autostart assumptions | `billiebot_navigation` with generated overlays | IG-026 to IG-040 |
| Tracked map and placeholder waypoints | Map: **Retain** in the repository (owner decision OQ-04: residential maps accepted); placeholder waypoints: Remove from operational use | Map file | Placeholder waypoints | Site configuration (may be tracked) | IG-036 |
| `oakd_dog_detector` | Redesign | Device pipeline construction; class filter; start-up failure exit | Stamps, per-detection messages, presence flag, zero coordinates, mock, blocking read | `oakd_detector` (`billiebot_perception_rgbd`) | IG-041 to IG-047 |
| `dog_locator` | Remove | — | Function moves into the estimator | `dog_state_estimator` | IG-045 |
| `thermal_node` | Redesign | Sensor access through the existing library; frame timing | Pooled centroid, absolute thresholds, image topic, silent failure, mock | `thermal_camera` (`billiebot_perception_thermal`) | IG-048 to IG-051 |
| `noir_cam_node`, its launch and configuration | Exclude | — | All | — | IG-047 |
| `audio_classifier`, ring buffer, device selection, XVF3800 control | Redesign | Capture stream, ring buffer, power-policy control, model loading | Timer windows, top-class decision, class-based loud noise, per-window events, bench topic, mock | `acoustic_monitor` | IG-052 to IG-057 |
| `speaker_node` | Exclude | — | All | — | IG-056 |
| `state_fusion` | Redesign | Nothing but the role | Every rule (§21.2); host | `dog_state_estimator` on the Jetson | IG-058 to IG-065 |
| `dog_logger` | Redesign | SQLite and WAL choice | Schema, write path, snapshots, room lookup, learning columns | `event_store` + `record_forwarder` | IG-089 to IG-092, IG-096 |
| `daily_report` | Redesign | Template-based generation | Trigger, aggregation, content, ROS dependency | `daily_report` program (`billiebot_reporting`) | IG-093 to IG-095 |
| `report_server` | Remove | — | Replaced by static read-only access | `report_access` | IG-069 |
| `mission_controller` | Redesign | Nothing but the role | Mode labels, `/set_mode`, raw-flag switching, battery handling | `mission_manager` | IG-073 to IG-076, IG-081, IG-082 |
| `approach_dog_server`, `retreat_server` | Remove | — | All | Observation-pose selection inside `mission_manager`; no retreat | IG-077, IG-078 |
| `speak_server`, `dispense_treat_server` | Exclude | — | All | — | IG-080 |
| Behaviour-tree library and tree | Remove | — | All | — | IG-079 |
| `billiebot_bringup` | Split | Launch structure per function; DDS configuration structure; lidar configuration; site addresses (may stay tracked, OQ-04) | Cross-host dependency; mock arguments; legacy device rule | `billiebot_bringup_jetson`, `billiebot_bringup_pi` | IG-040, IG-102, IG-105, IG-109 |
| — | Add | — | — | `billiebot_common` (resolver, PQR check, node status, record forwarder, host monitor), `billiebot_operator`, `billiebot_sim` | IG-066, IG-067, IG-097, IG-100, IG-106, IG-110, IG-114, IG-115, IG-116 |
| `billiebot_sensor_tests` | Split and refactor | Characterization launches, scoring tools, test registry | Own Sensor Nano bridge; dependencies on operational packages of the other host | `billiebot_sensor_tests_jetson`, `billiebot_sensor_tests_pi` (TS-15): commissioning tools under activity authorizations | IG-111, IG-116 |
| `billiebot_tests` | Refactor | Test structure | Tests of retired interfaces; dependencies on the bring-up packages | Integration tier against the simulators | IG-112 |
| Motor Nano firmware RevB | Retain | Protocol, PID, auto-stop | — (proposed future changes in §12.5 are not authorized) | unchanged | IG-106 (identity) |
| Sensor Nano firmware | Retain | Record protocol | — | unchanged | IG-106 |
| `tools/kinematics`, `tools/calibration` | Refactor | Algorithms and tests | Stand-alone status | Libraries used at run time | IG-003, IG-097 |
| `tools/deployment`, `tools/validation`, `tools/onshape` | Retain | Everything | Profile content updated when packages exist | unchanged | IG-102, IG-107 |
| `docker/Dockerfile` | Retain | Development image | — | Development profile | — |
| Continuous integration workflow | Retain | Offline checks | — (an integration tier is proposed, not made) | unchanged | IG-112 |

**Documentation.** Historical documents under `docs/md/` (system design, MBSE decomposition,
bring-up ladder analysis, verification notes, discrepancy plan, installation guide) describe V1 or
transitional states and conflict with this design in many places. They are **not** edited, moved or
archived by this document (EBR-F08; prohibited activities). Until a separately authorized
documentation activity dispositions them, the authority hierarchy of §1.3 decides every conflict.
The installation guide is used here only as evidence of what is documented about the targets
(§28.2).

*Revision 2.1 (administrative).* The separately authorized documentation activity was EBR Prompt 5. The
V1 system design, MBSE decomposition, bring-up ladder analysis, verification notes, Foxglove guide,
measurement list, discrepancy plan, signal catalog reviews, sensor specification sheets and the
Pre-Hardware Integration Plan Rev 2 were removed from the active repository; they remain in Git history
and are cited as historical references at commit `30073c4`. The bench records were relocated unchanged
to `docs/historical_bench_testing/`. The installation guide and the CAD-to-ROS documents are retained in
`docs/md/`. The disposition record is `docs/engineering_records/BILLIEBOT_V2_EBR_CLOSEOUT.md`.

### 34.3 Disposition of the preliminary findings

The assignment listed candidate discrepancies from earlier reviews for independent confirmation.
Each was checked against the source at the inspection commit.

| # | Preliminary finding | Result | Evidence | Gap |
|---|---|---|---|---|
| 1 | Motor Nano battery ADC acquisition remains in the base driver | **Confirmed** | §15.2 | IG-018 |
| 2 | Synthesized cell voltages are published | **Confirmed** | §15.2 | IG-020 |
| 3 | The base driver consumes velocity commands without independent authorization | **Confirmed** | §13.2 | IG-001 |
| 4 | Battery thresholds and motor-control parameters are historical or unqualified | **Confirmed and expanded**: with nominal constants the thresholds act at about 9.13 V and 8.60 V actual; the conversion uses a host rate instead of the firmware frame (+1.01 %); navigation limits use 98 % of the nominal wheel speed | §15.6, §13.6, §13.7 | IG-021, IG-003, IG-033 |
| 5 | Motion authority, acceptance, execution and motor-power availability are not distinguished | **Confirmed** | §23.2 | IG-011, IG-087 |
| 6 | A production Sensor Nano path is required | **Confirmed** | §14.2 | IG-013 |
| 7 | Mission orchestration may be incomplete | **Confirmed and expanded**: no navigation goal is ever sent | §22.2 | IG-073 |
| 8 | Mission modes do not correspond to implemented behaviours | **Confirmed**: `SAFE`, `INVESTIGATE` and `RETURN` are labels | §22.2 | IG-076, IG-081 |
| 9 | Direct mode switching bypasses validated transitions | **Confirmed** | §22.2 | IG-074 |
| 10 | Behaviour trees include acoustic reordering, stress proxies and excluded intervention | **Confirmed, with a correction**: the tree is installed and never loaded or executed; in running code the reordering is only a log line | §22.2 | IG-079, IG-082 |
| 11 | Approach-pose calculation is geometrically deficient | **Confirmed**: offset along the map x axis whatever the geometry | §22.2 | IG-077 |
| 12 | Navigation success and observation geometry are not verified | **Confirmed** | §22.2, §17 | IG-077 |
| 13 | Configured approach speed limits may not be enforced | **Confirmed**: the speed parameter and goal field are never applied | `approach_dog_server.py` | IG-077, IG-085 |
| 14 | Mission launch starts speech and dispenser servers | **Confirmed** | §22.2 | IG-080 |
| 15 | Competing publishers of `/dog/found` | **Confirmed** | §18.2 | IG-044 |
| 16 | Stale positive presence information | **Confirmed**: the second publisher only ever publishes true | §18.2, §21.2 | IG-045, IG-063 |
| 17 | Time stamps replaced during transformation | **Confirmed** | §18.2 | IG-045 |
| 18 | Insufficient depth and spatial validity | **Confirmed and expanded**: an invalid depth is published as coordinates (0, 0, 0) | §18.2 | IG-042 |
| 19 | Thermal candidates pooled into one centroid | **Confirmed** | §19.2 | IG-048 |
| 20 | Temporal coincidence treated as association | **Confirmed** | §21.2 | IG-051 |
| 21 | Thermal-only observations produce a resting state | **Confirmed** | §21.2 | IG-060 |
| 22 | Apparent temperature produces a sleeping state | **Confirmed** | §21.2 | IG-060 |
| 23 | Visual detection interpreted as activity | **Confirmed** | §21.2 | IG-060 |
| 24 | Bark detections produce behavioural conclusions without attribution | **Confirmed** | §21.2 | IG-061 |
| 25 | Bark-rate stress proxy | **Confirmed** | §21.2 | IG-059 |
| 26 | Mutually exclusive state enumeration | **Confirmed** | §21.2 | IG-059 |
| 27 | Historical positions without expiry | **Confirmed** | §21.2 | IG-063 |
| 28 | Overlapping windows duplicate counts | **Confirmed**, and supported by one historical bench observation (one bark, two positive windows) | §20.2, AN-15 | IG-054 |
| 29 | Non-dog classes mapped to loud noise | **Confirmed and expanded**: dog parent classes are unmapped, so a bark can itself be reported as loud noise | §20.2 | IG-052, IG-053 |
| 30 | Relative digital amplitude interpreted without calibration | **Confirmed** | §20.2 | IG-053 |
| 31 | Snapshots enabled despite the structured-records decision | **Confirmed** | §24.2 | IG-091 |
| 32 | Snapshots are placeholder files | **Confirmed**: zero-byte files | §24.2 | IG-091 |
| 33 | Report durations extrapolate across unobserved intervals | **Confirmed** | §24.2 | IG-093 |
| 34 | Room boundaries are example coordinates | **Confirmed** | §24.2 | IG-092 |
| 35 | The shared bring-up package pulls cross-host dependencies | **Confirmed**: 9 of 11 packages on the Pi | §10.2 | IG-102 |
| 36 | Jetson and Pi perception code share a package | **Confirmed** | §10.2 | IG-102 |
| 37 | Existing profiles are groundwork | **Confirmed** | §30.1 | IG-107 |
| 38 | External dependencies and model assets are not captured | **Confirmed** | §10.2, §30.1 | IG-103, IG-104 |

**Principal findings beyond the preliminary list:** the stop flag can be released by any caller
(IG-002, IG-084); a start-up failure leaves the thermal node alive and blind (IG-049); the serial
port is opened with no boot wait or role check (IG-006); odometry and the fused estimate carry zero
covariance (IG-010, IG-026); navigation recovery includes autonomous reversing (IG-034); nothing
accounts for objects below the scan plane (IG-039); the authoritative dog state is computed on the
Pi (IG-058); no operator console, supervision session or access control exists (IG-066, IG-067);
the calibration layers have no run-time integration (IG-097); a hard-coded personal model path
makes deployment non-portable (IG-072). (A residential map, network peer addresses and personal
paths are tracked in the public repository; the owner accepts this, OQ-04, so IG-070 and IG-071 are
closed by decision.)

---

## 35. Implementation gap register

> **Frozen register (Revision 2.1 administrative notice).** The 116 identifiers IG-001 to IG-116 are
> preserved for traceability. The state recorded here, 114 open and 2 closed by owner decision
> (IG-070, IG-071; OQ-04), is the historical state at Revision 2 approval. This register is **not an
> active tracker**: since EBR Prompt 4, [GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues)
> (milestone *V2 MVP*) is the sole active engineering backlog, each open gap is allocated there to a
> primary issue, and progress is recorded only there. No synchronization between this register and the
> issues is required or maintained.

### 35.1 Purpose and reading

This register lists the significant differences between the software at the inspection commit and
the design proposed here. It is a **temporary analysis artifact for Prompt 4**, where gaps and
outstanding verification will be reconciled with the GitHub Issues backlog. It is not a second
backlog, it defines **no order of work and no work packages**, and it does not assume that an old
issue must be carried forward.

| Field | Content |
|---|---|
| Gap; Subsystem | Identifier `IG-nnn`; affected subsystem |
| Existing condition; Intended condition | What the repository contains; what this design proposes |
| Source evidence | File, and the section of this document that holds the line-level evidence |
| Requirement or decision | What the gap is measured against |
| Proposed disposition | Class of §34.1 |
| Engineering impact | **S** motion authority or safety; **D** correctness or honesty of data; **F** a required function is missing; **P** privacy or public-repository content; **B** build, deployment or maintainability; **V** verification capability |
| Dependencies | Other gaps, hardware obligations (`VO`), owner questions (`OQ`). A dependency is a logical relation, not a sequence |
| Verification objective | The principal `SVO` that closes the gap |
| GitHub issue | Existing issue with related context, read on 2026-12-05. **No issue was created, closed, edited or relabelled** |
| Outstanding | **I** implementation; **V** verification; **H** depends on physical characterization or verification; **O** owner decision |

### 35.2 Register

**Table 35-1 — Gap definition.**

| Gap | Subsystem | Existing condition | Intended condition | Source evidence | Requirement or decision |
|---|---|---|---|---|---|
| IG-001 | Mobility | The base node consumes `/cmd_vel` directly; any publisher moves the robot | The driver executes only IF-ROS-03 under a valid lease | `billiebot_base/base_bridge.py`; §13.2 | V2-MOB-001, -009; V2-SAF-017 |
| IG-002 | Mobility | The base node holds a stop flag that any caller can set and release through `/e_stop` | No stop state in the driver; inhibition follows the lease; stops latch in the supervisor | `base_bridge.py`; §13.2 | V2-SAF-007, -013 |
| IG-003 | Mobility | Counts per frame computed with a host rate parameter (30.0 Hz), not the 33 ms firmware frame (+1.01 % speed bias) | Conversion with the firmware frame period, bound to the firmware identity | `base_bridge.py`; `base_driver.yaml`; §13.6 | V2-MOB-002 |
| IG-004 | Mobility | No wheel-speed limit, no uniform scaling, no acceleration bound in the driver | Per-wheel limit with curvature-preserving scaling; per-cycle change bound | `base_bridge.py`; §13.7 | V2-MOB-004, -015, -019 |
| IG-005 | Mobility | Targets of 1–2 counts per frame are sent as if executed; the firmware PID dead band ignores them | Sub-minimum targets reported; navigation minimum speed above the effective minimum | Firmware RevB source; `base_bridge.py`; §13.6 | V2-MOB-005 |
| IG-006 | Mobility | Port opened at start with no boot wait, role check, single-open policy or sign-record gate; a missing device crashes the node | Open once; boot wait; protocol role verification; inhibited until verified; non-zero commands refused without the accepted sign record | `base_bridge.py`; §12.2 | V2-MOB-006, -007, -016 |
| IG-007 | Mobility | Generic firmware commands are unrestricted; the battery read uses `a 0` | Whitelist `m`, `e`, `r`, `b`; `o`, `u` only in the commissioning tool | `base_bridge.py`; firmware RevB; §12.3 | V2-MOB-008; V2-SAF-018 |
| IG-008 | Mobility | Host command time-out equals the firmware auto-stop (0.5 s); serial reads can block for 0.5 s; failed reads are skipped silently | Layered time-outs 0.25 < 0.30 < 0.5 s; transaction time-outs; counted failures; communication fault | `base_bridge.py`; `base_driver.yaml`; §23.8 | V2-MOB-010, -011; V2-SAF-019 |
| IG-009 | Mobility | No wrap, reset or implausible-delta handling of encoder counts | 32-bit wrap handling; rejection and flagging of impossible deltas and resets | `base_bridge.py`; §13 | V2-MOB-012 |
| IG-010 | Mobility | Odometry covariance is never set (all zeros) | Model-based, non-zero covariance | `base_bridge.py`; §16.5 | V2-MOB-013 |
| IG-011 | Mobility | No comparison of commanded and measured wheel motion; a firmware `OK` is the only acknowledgement | Base status with targets, measurements, tracking error; no-motion and uncommanded-motion detection | `base_bridge.py`; §13.9 | V2-MOB-014; V2-SAF-011, -012 |
| IG-012 | Mobility | A mock serial device is selected by a parameter of the operational node; the package has no tests | Simulator outside the operational node; offline tests of the driver library | `base_bridge.py`; §31 | V2-SIM-002, -005 |
| IG-013 | Sensor Nano | No production driver; the only host software is a bench bridge | `sensor_nano_driver` in `billiebot_base` on the Jetson | `billiebot_sensor_tests/sensor_nano/`; §14.2 | V2-PWR-001; V2-IF-008 |
| IG-014 | Sensor Nano | The bridge lives in the bench suite, which depends on mission, perception, audio and visualization packages | Parser as a library in `billiebot_base`; bench suite depends on it, not the reverse | `billiebot_sensor_tests/package.xml`; §10.2 | V2-DEP-002 |
| IG-015 | Sensor Nano | No staleness, reset or reconnection handling: when the Nano is silent, messages stop | Per-record freshness, reset detection, settle time, link time-out, status topic | Bench bridge; §14 | V2-PWR-006, -010 |
| IG-016 | Sensor Nano | No verification that the opened device is the Sensor Nano | Protocol role verification; role fault | Bench bridge; §12.2 | V2-MOB-007; V2-DEP-010 |
| IG-017 | Sensor Nano | Bench configuration uses nominal conversion constants (over-read ≈ 15.1 %) and a historical threshold | The driver publishes raw counts; conversion in the battery monitor with resolved constants | `sensor_bench.yaml`; §14.2; HF-10 | V2-PWR-003 |
| IG-018 | Power | Battery voltage is read from Motor Nano analog pin 0, which is unconnected | No battery function on the Motor Nano path | `base_bridge.py`; HF-08 | V2-MOB-018; V2-PWR-001 |
| IG-019 | Power | `/battery_state` has two publishers with different semantics | One publisher, `battery_monitor`, on the Jetson | `base_bridge.py`; bench bridge; §15.2 | V2-PWR-002 |
| IG-020 | Power | Three cell voltages are fabricated as V/3 | No per-cell values; no state of charge | `base_bridge.py`; HF-11 | V2-PWR-005 |
| IG-021 | Power | Nominal constants and historical thresholds (10.5 V, 9.9 V) act at ≈ 9.13 V and 8.60 V actual | Constants through accepted calibration; thresholds by the AN-07 method; uncalibrated state marked | `base_bridge.py`; `mission.yaml`; §15.6 | V2-PWR-003, -007 |
| IG-022 | Power | No validity states; plausible initial values (12.6 V) in the mock and in the mission node | Explicit validity; nothing published before a measurement | `base_bridge.py`; `mission_controller.py`; §15.2 | V2-PWR-004; V2-SYS-006 |
| IG-023 | Power | No power policy: the only response to low voltage is a mission-mode label | Policy states with persistence, latching and a fast path; critical inhibits and latches | `mission_controller.py`; §15.6 | V2-PWR-007, -008, -012 |
| IG-024 | Power | No shutdown coordination between the hosts | Ordered software shutdown with an operator notice that the bus stays energized | —; §15.8, §29.5 | V2-PWR-011; V2-OPS-008 |
| IG-025 | Power | The calibration registry names the Motor Nano path as owner of the battery parameters | Owners re-homed to the Sensor Nano path and the battery monitor | `tools/calibration/parameter_registry.yaml` | V2-CFG-002 |
| IG-026 | State estimation | The EKF fuses absolute pose and velocity from the same wheel odometry, whose covariance is zero | Velocity only from odometry, with model covariance | `billiebot_navigation/config/ekf.yaml`; §16.2 | V2-NAV-007; V2-MOB-013 |
| IG-027 | State estimation | AMCL forces an initial pose at the map origin | Initial pose supplied or confirmed by the operator | `amcl_params.yaml`; §16.2 | V2-NAV-003 |
| IG-028 | State estimation | No localization validity signal | Continuous validity from covariance and freshness, used as an authorization input | —; §16.8 | V2-NAV-004 |
| IG-029 | State estimation | IMU path absent in production; orientation unverified | Optional input, enabled only after an accepted orientation record | `ekf.yaml`; bench bridge; HF-13 | V2-NAV-007; V2-SYS-015 |
| IG-030 | State estimation | In simulation the drive plugin also publishes `odom → base_link` | One publisher per transform in every environment; simulation configuration separate | `gazebo_sim.xacro` (protected); §16.6 | V2-NAV-006 |
| IG-031 | Navigation | Controller and behaviour servers publish `/cmd_vel` straight to the base | Navigation velocity only through smoother, stop layer and arbiter | `nav2_params.yaml`; `navigation.launch.py`; §17.2 | V2-NAV-005 |
| IG-032 | Navigation | No velocity smoother and no collision monitor | Both, before arbitration | `nav2_params.yaml`; TS-14 | V2-NAV-017; V2-MOB-015 |
| IG-033 | Navigation | Limits 0.3 m/s, 1.0 rad/s, 2.5 m/s², 3.2 rad/s² are unqualified and use 98 % of nominal wheel speed | Limits generated from the active envelope | `nav2_params.yaml`; AN-03 | V2-NAV-016; V2-MOB-019 |
| IG-034 | Navigation | Default recovery behaviours with spin and back-up | Bounded recovery; no autonomous reversing; rotation subject to the proximity hold | `nav2_params.yaml` (no behaviour-tree key); §17 | V2-NAV-009 |
| IG-035 | Navigation | Maps have no identity | Map identifier and hash; routes bound to them | `billiebot_navigation/maps/`; §17 | V2-NAV-002, -010 |
| IG-036 | Navigation | A placeholder waypoint file that no node loads; no route validation | Route loader with validation, in site configuration | `config/patrol_waypoints.yaml`; §17 | V2-NAV-014; V2-CFG-010 |
| IG-037 | Navigation | Planning through unknown space is allowed | Planning restricted to known free space | `nav2_params.yaml`; §17 | V2-NAV-013, -014 |
| IG-038 | Navigation | The navigation action accepts goals from any client | The mission manager is the only client; a foreign goal is canceled and latches a fault | `navigation.launch.py`; §17, §23.6 | V2-HMI-007; V2-SAF-006 |
| IG-039 | Navigation | No account of objects below the scan plane (0.252 m) and no operating restriction | Restrictions R-1 to R-7; dog keep-out with a defined lifecycle; no protection claim | `geometry.yaml`; AN-11 | V2-NAV-013 |
| IG-040 | Navigation | Lifecycle managers autostart with no readiness contract | Activation is not authorization; readiness per capability | Navigation launch files; §17.8, §29 | V2-OPS-001, -002 |
| IG-041 | RGB-D | Detections stamped with the publication time | Camera capture time; latency reported separately | `billiebot_perception/oakd_dog_detector.py`; §18.2 | V2-PER-002; V2-IF-002 |
| IG-042 | RGB-D | No depth validity; an invalid depth is published as (0, 0, 0); no uncertainty | Validity flag and reason; NaN when invalid; uncertainty by the AN-13 model | `oakd_dog_detector.py`; §18.2 | V2-PER-003, -004, -005 |
| IG-043 | RGB-D | Device coordinates copied without an explicit axis conversion to the optical frame | Explicit, verified conversion to the REP-103 optical frame | `oakd_dog_detector.py`; §18.2 | V2-PER-007 |
| IG-044 | RGB-D | One message per detection and a presence flag with two publishers | One array per frame, empty frames included; no presence output | `oakd_dog_detector.py`; `dog_locator.py` | V2-PER-006, -009; V2-IF-001 |
| IG-045 | RGB-D | The map transformation refreshes the stamp, has no validity and hides lookup failures | Transformation in the estimator at the acquisition time, with validity conditions | `dog_locator.py`; §18.7 | V2-COG-016; V2-IF-002 |
| IG-046 | RGB-D | Blocking device read in a timer; no status; no model identity; undeclared dependency | Non-blocking acquisition; node status; model identity; declared dependencies | `oakd_dog_detector.py`; `package.xml` | V2-PER-001, -008; V2-DEP-003 |
| IG-047 | RGB-D | A mock path in the operational detector; the excluded NoIR node, launch and configuration remain | No mock path; excluded components removed | `oakd_dog_detector.py`; `10_noir.launch.py`; `perception.yaml` | V2-SIM-002; V2-SYS-010; V2-DEP-009 |
| IG-048 | Thermal | All warm pixels pooled into one centroid; absolute thresholds; a flag that is always true | Connected regions of relative contrast; several candidates; never labelled a dog | `thermal_node.py`; §19.2 | V2-PER-011, -012 |
| IG-049 | Thermal | Start-up failure leaves the node alive and blind; bus parameters are declared and ignored | Explicit unavailable status; parameters honoured | `thermal_node.py` | V2-PER-013; V2-CFG-009 |
| IG-050 | Thermal | Raw frames published over Wi-Fi; no frame validity or bad-pixel handling; a mock path | Candidates only; per-frame validity; mask; no mock | `thermal_node.py`; §19.2 | V2-PER-010, -014; V2-SIM-002 |
| IG-051 | Thermal | No geometric relation between thermal and colour images | Bearing-level association with a measured boresight and stated evaluability | `state_fusion.py`; AN-14 | V2-COG-005 |
| IG-052 | Acoustic | Decision on the top-ranked class only; parent classes unmapped | Class-set score per window; model and class-map identity | `billiebot_audio/audio_classifier.py`; §20.2 | V2-PER-016 |
| IG-053 | Acoustic | "Loud noise" is any non-dog class above a score, whatever the level; levels labelled as decibels without reference | Level-based detection relative to background; relative digital level | `audio_classifier.py` | V2-PER-017 |
| IG-054 | Acoustic | One event per positive window; overlapping windows duplicate one bark | Episodes with start, end and duration, counted once | `audio_classifier.py`; AN-15 | V2-PER-018 |
| IG-055 | Acoustic | Publication-time stamps; timer-placed windows; direction read at publication with zero on failure | Sample-domain windows and bounds; direction optional with validity | `audio_classifier.py` | V2-PER-019, -021 |
| IG-056 | Acoustic | The speaker server is launched; a bench topic is published in production; undeclared dependencies; a mock path | Removed; health on the status interface; declared dependencies | `audio.launch.py`; `audio_classifier.py`; `package.xml` | V2-SYS-010; V2-IF-006; V2-DEP-003 |
| IG-057 | Acoustic | Clipping is not detected; channel content and gain are uncharacterized | Clipping fraction per window with a flag; characterized gain and channel | `audio_classifier.py`; bench results | V2-PER-023 |
| IG-058 | Cognition | The authoritative dog state is computed on the Pi | `dog_state_estimator` on the Jetson | `pi.launch.py`; `state_fusion.py`; TS-01 | V2-COG-001 |
| IG-059 | Cognition | One mutually exclusive state enumeration; a stress proxy; a context vector | Independent dimensions; no emotional or learning scaffolding | `DogState.msg`; `state_fusion.py` | V2-COG-002, -009 |
| IG-060 | Cognition | Thermal alone asserts presence and resting; temperature asserts sleeping; a detection asserts activity | Presence from RGB only; motion from position change; no behaviour from temperature | `state_fusion.py`; §21.2 | V2-COG-003, -004, -008; V2-PER-012 |
| IG-061 | Cognition | Barking state from counts of window events | Acoustic activity from episodes, with an attribution field | `state_fusion.py` | V2-PER-018, -020; V2-COG-013 |
| IG-062 | Cognition | Evidence timed by local receipt; message stamps ignored | Acquisition-time fusion with age, order and clock-offset checks | `state_fusion.py` | V2-COG-012; V2-IF-009 |
| IG-063 | Cognition | The last position never expires and is reported as current | Expiry; a labelled, timed last-known position | `state_fusion.py` | V2-COG-007 |
| IG-064 | Cognition | Hysteresis measured from the last change; a declared, unused parameter | Persistence rules of AN-16; no dead configuration | `state_fusion.py`; `cognition.yaml` | V2-COG-008; V2-CFG-009 |
| IG-065 | Cognition | No tracking, no multiple-detection handling, no motion estimate, no tests | Track life cycle, ambiguity flag, motion classification, deterministic replay tests | `billiebot_cognition` | V2-COG-011, -014 |
| IG-066 | Operator | No operator console; services and actions open to any client; no manual command source | Local console through `operator_gateway`; session-bound requests; hold-to-run manual source | —; §25.2 | V2-HMI-001, -006 |
| IG-067 | Operator | No supervision session or workstation heartbeat | Explicit session with a workstation-connectivity heartbeat as an authorization condition; no attention confirmation (OQ-02) | —; §25.4 | V2-SYS-009; V2-HMI-002; V2-SAF-009 |
| IG-068 | Operator | Visualization and teleoperation tools can inject goals and velocities | RViz configuration without command tools; no velocity path outside the arbiter | Installation guide; development image | V2-HMI-007 |
| IG-069 | Reporting | The report server runs inside a ROS node, bound to all interfaces, without restriction | Static read-only access bound to the local interface | `billiebot_cognition/report_server.py`; `cognition.yaml` | V2-DAT-017 |
| IG-070 | Privacy | A residential map is tracked in the public repository | **Closed by owner decision OQ-04** (Revision 1): retained; no removal and no history rewrite | `billiebot_navigation/maps/` | OQ-04 |
| IG-071 | Privacy | Network peer addresses are committed in the DDS configuration | **Closed by owner decision OQ-04** (Revision 1): may stay tracked; secrets are never tracked | `billiebot_bringup/config/cyclonedds.xml` | OQ-04; V2-OPS-010 |
| IG-072 | Deployment | A personal absolute path is committed as the model location. Accepted in the repository (OQ-04); it remains a **portability** defect | Model location from the profile manifest, so that deployment does not depend on one home directory | `billiebot_perception/config/perception.yaml` | V2-DEP-003 |
| IG-073 | Mission | No navigation goal is ever sent; the waypoint index never advances | Mission manager executes patrol and search over validated routes | `billiebot_mission/mission_controller.py`; §22.2 | V2-MSN-001, -004, -005 |
| IG-074 | Mission | `/set_mode` lets any client set any mode, including leaving `SAFE` | Missions only through the action from the gateway, with validation | `mission_controller.py` | V2-MSN-002; V2-HMI-006; V2-SAF-017 |
| IG-075 | Mission | Mode switching follows a raw per-frame flag with two publishers | Transitions on confirmed presence from the estimator | `mission_controller.py` | V2-MSN-004; V2-COG-003 |
| IG-076 | Mission | `SAFE` is a label: it cancels nothing; the stop state is never learned | Loss of authorization cancels navigation and ends the mission as aborted for safety | `mission_controller.py` | V2-MSN-016 |
| IG-077 | Mission | Approach goal = dog position minus a standoff along the map x axis, updated continuously | Observation pose selection with standoff, clearance, line of sight and reachability; bounded repositioning | `approach_dog_server.py`; AN-12 | V2-MSN-007, -008, -009 |
| IG-078 | Mission | A server drives a timed reverse velocity directly on `/cmd_vel` | No automatic reversing; supervisor-owned proximity hold with zero motion, released only by its release rule (not by mission end) | `retreat_server.py` | V2-MSN-010; V2-NAV-009 |
| IG-079 | Mission | A behaviour-tree library and tree are built and never executed; they contain excluded behaviour | One state machine; the library removed | `billiebot_mission/src/`, `behavior_trees/`; TS-02 | V2-MSN-003 |
| IG-080 | Mission | Speech and dispenser action servers are launched on the Jetson | Not installed in any operational profile | `mission.launch.py` | V2-SYS-004; V2-DEP-009 |
| IG-081 | Mission | No mission identity, outcomes, budgets, recovery or cancellation; placeholder waypoints | Closed outcome set, budgets, cancellation from every state, mission journal | `mission_controller.py`; §22 | V2-MSN-011 to -015, -019 to -021 |
| IG-082 | Mission | No tests; a stated intent to reorder waypoints from acoustic direction | Transition-table tests; order immune to run-time evidence | `mission_controller.py` | V2-MSN-018 |
| IG-083 | Safety | No supervisor and no arbitration: motion authority is spread over the base node and a mission label | `safety_supervisor` and `motion_arbiter` as separate processes | —; §23.2 | V2-SAF-001, -003, -006 |
| IG-084 | Safety | The stop is not latched, has no operator-only clear, and is named an emergency stop | Latched software stop cleared only by the operator; correct naming | `base_bridge.py`; `EStop.srv`; §23.5 | V2-SAF-007, -008, -013; V2-SYS-013 |
| IG-085 | Safety | No time-limited authorization, no layered enforcement, no motion envelopes | Lease enforced by arbiter and driver; normal, near-dog, manual and zero envelopes | —; §23.3, §23.4 | V2-SAF-004, -005, -016, -019 |
| IG-086 | Safety | No fault classes, no latching, no re-authorization; battery handling fails open | Classes A, B, C with latching and an explicit re-authorization sequence | —; §23.6, §23.7 | V2-SAF-007, -010; V2-PWR-009; V2-OPS-004 |
| IG-087 | Safety | No verification of measured motion; one "motion enabled" notion | Six separate status items; latched fault on motion while inhibited | —; §23 | V2-SAF-011, -012 |
| IG-088 | Safety | Commissioning commands reachable by anything that opens the port; no device lock; no profile separation | Commissioning tool in its own profile; advisory device lock | `base_bridge.py`; firmware; §23.10 | V2-SAF-018; V2-DEP-008 |
| IG-089 | Persistence | Database writes committed inside a subscription callback of the fusion-side logger | One store process with batch ingestion; producers use a forwarder with a spool | `billiebot_cognition/dog_logger.py`; §24.2 | V2-DAT-001, -005 |
| IG-090 | Persistence | One table of state rows in naive local time, with no identifier, source, schema version or configuration identity | Typed records with an envelope, UTC bounds and schema version | `dog_logger.py` | V2-DAT-002, -003, -009, -019 |
| IG-091 | Persistence | Snapshots enabled: a zero-byte image file per transition | No image capture in operational profiles | `dog_logger.py`; `cognition.yaml` | V2-SYS-008; V2-DAT-018 |
| IG-092 | Persistence | Positions always written, (0, 0) when the dog was never seen; rooms from placeholder rectangles in package configuration | Positions only when valid; zones from operator-defined site configuration | `dog_logger.py`; `rooms.yaml` | V2-SYS-006; V2-DAT-020 |
| IG-093 | Reporting | Durations credit each row with the time to the next row (capped at 300 s), across unobserved time | Interval aggregation over recorded validity only | `billiebot_cognition/daily_report.py`; AN-19 | V2-DAT-013 |
| IG-094 | Reporting | "Bark count" is the number of state rows | Episode count and duration with the attribution limitation | `daily_report.py` | V2-DAT-014 |
| IG-095 | Reporting | Generation only if a timer fires in one exact minute; ROS dependency; no coverage, quality, mission or version content | Scheduled program with catch-up; required content | `daily_report.py` | V2-DAT-011, -012, -016 |
| IG-096 | Persistence | No buffering, loss accounting, recovery, retention or tests | Spool, lost-record accounts, integrity check and quarantine, retention, tests | `billiebot_cognition`; §24 | V2-DAT-006, -007, -008, -010 |
| IG-097 | Configuration | The calibration layers are an offline library with no run-time integration | Resolver at launch generating overrides and an identity | `tools/calibration/`; §26.4 | V2-CFG-001, -003, -005 |
| IG-098 | Configuration | No accepted-calibration file and no acceptance procedure for the V2 parameters | Owner-accepted records for signs, N, r, b, battery constants, boresights, IMU orientation | `hardware/calibration/` (absent); §26.5 | V2-CFG-007; V2-MOB-016; V2-PWR-003 |
| IG-099 | Configuration | Duplicated physical defaults, unused and unvalidated keys, no schemas | One owner per parameter; schemas; unknown keys are errors | `base_bridge.py`; `base_driver.yaml`; `cognition.yaml`; `perception.yaml` | V2-CFG-002, -004, -009 |
| IG-100 | Configuration | No configuration identity and no consistency check between consumers | Identity hash reported by every node, compared by the supervisor, stamped on records | —; §26.4 | V2-CFG-004; V2-DEP-004 |
| IG-101 | Configuration | Mission placeholders live in package files; no site-configuration mechanism | A site-configuration layer with schemas (may be tracked, OQ-04); secrets in an untracked local file | `patrol_waypoints.yaml`; `rooms.yaml`; `cyclonedds.xml` | V2-CFG-010; V2-OPS-010 |
| IG-102 | Deployment | One bring-up package depends on every subsystem (Pi closure 9 of 11); one perception package holds Jetson and Pi nodes; cognition, persistence and reporting share a package | Packages split by host and fault boundary (§10.3): Jetson 11, Pi 6 of 19 | `billiebot_bringup/package.xml`; `billiebot_perception/setup.py`; §10.2 | V2-DEP-002 |
| IG-103 | Deployment | External Python dependencies are imported and undeclared; no manifests | Profile manifests with versions; declared dependencies | Package manifests; `tools/deployment/README.md` | V2-DEP-003 |
| IG-104 | Deployment | Model files are outside the repository, without recorded hashes or a controlled location | Assets in the manifest with hashes; identity reported at run time | `perception.yaml`; `audio.yaml` | V2-DEP-003; V2-PER-001, -016 |
| IG-105 | Deployment | No role-named devices for the two Nanos and no device exclusivity | Device rules by physical port path; advisory locks | `billiebot_bringup/udev/99-billiebot.rules`; §30.4 | V2-DEP-008, -010 |
| IG-106 | Deployment | No runtime identity; installed firmware builds unrecorded | Identity published and recorded at start; unestablished elements reported as such | —; §30.5; HF-01 | V2-DEP-004, -005; V2-MOB-017 |
| IG-107 | Deployment | No clean-environment qualification of any target profile; platform compatibility unevidenced | Qualification evidence per profile and target | `tools/deployment/profiles.yaml`; §28.2 | V2-DEP-006, -011 |
| IG-108 | Operations | No resource measurement and no budget | Budgets of §28.3 and measurement on the targets | —; AN-17 | V2-OPS-011 |
| IG-109 | Simulation | Mock code inside operational nodes and a mock argument on operational launch files | Mocks only in `billiebot_sim`; no mock option in operational launch | `01_lidar.launch.py`; node sources; §31.1 | V2-SIM-001, -002 |
| IG-110 | Simulation | No device simulator reproduces firmware timing and fault modes | Simulators for both serial protocols with fault injection | `base_bridge.py` (`MockSerial`); §31.4 | V2-SIM-005 |
| IG-111 | Verification | The bench suite depends on operational packages of both hosts and carries its own Sensor Nano bridge | Host-specific commissioning tools (`sensor_tests_jetson`, `sensor_tests_pi`, TS-15) that use the production drivers, with explicit capture, under activity authorizations | `billiebot_sensor_tests` | V2-DAT-018; V2-DEP-008 |
| IG-112 | Verification | No ROS build or integration tier in continuous integration; no replay infrastructure | Build, offline and mocked-integration tiers; replay cases with labelled data | `.github/workflows/`; §31.5 | V2-SIM-004 |
| IG-113 | Interfaces | Interface definitions lack validity fields and a version; definitions for excluded functions remain | V2 messages of Appendix A; version constant; excluded definitions removed | `billiebot_interfaces`; §11.5, §11.6 | V2-IF-003, -005, -007 |
| IG-114 | Timing | No clock synchronization or offset check; no consumer enforces a maximum age | Local time synchronization with a measured offset; freshness limits per interface | —; §27 | V2-OPS-006; V2-IF-009 |
| IG-115 | Operations | No node status, readiness or defined degraded behaviour | Node status, readiness per capability, degraded-operation table | —; §29 | V2-OPS-002, -003, -005 |
| IG-116 | Safety | Physical qualification is not represented anywhere: no record, no readiness check, no commissioning activity authorization | Versioned owner-accepted physical qualification record matched by the resolver and checked by the supervisor (C6); activity authorizations for the commissioning tools (Revision 1, SR-01) | —; §23.9, §23.10 | V2-SAF-022, -023; V2-MOB-016; V2-PWR-013 |

**Table 35-2 — Gap disposition.**

| Gap | Proposed disposition | Engineering impact | Dependencies | Verification objective | GitHub issue | Outstanding |
|---|---|---|---|---|---|---|
| IG-001 | Redesign (new `motor_nano_driver`) | S: unauthorized motion path | IG-083, IG-085 | SVO-MOB-001, -009 | — | I, V |
| IG-002 | Remove; replace by the lease | S: a stop can be released by any node | IG-084 | SVO-SAF-007 | #7 | I, V |
| IG-003 | Redesign (reuse `tools/kinematics`) | D: systematic speed and odometry-consistency error | OQ-05 for the protected file | SVO-MOB-002 | — | I, V |
| IG-004 | Add | S: commands beyond wheel capability distort the path | IG-033 | SVO-MOB-004, -015 | — | I, V, H |
| IG-005 | Add | D: commanded motion that does not happen | — | SVO-MOB-005 | — | I, V |
| IG-006 | Redesign | S: commands to an unverified device or with unverified signs | IG-098; VO-06; VO-11 | SVO-MOB-006, -007, -016 | — | I, V, H |
| IG-007 | Redesign | S: pin commands can drive bridge inputs (HF-01) | IG-088 | SVO-MOB-008 | — | I, V |
| IG-008 | Redesign | S: no margin between layers; silent communication loss | IG-085 | SVO-MOB-010, -011 | — | I, V |
| IG-009 | Add | D: odometry jumps after a Nano reset | — | SVO-MOB-012 | — | I, V |
| IG-010 | Add | D: the estimator is told odometry is exact | IG-026 | SVO-MOB-013 | — | I, V, H |
| IG-011 | Add | S: absent or unintended motion is invisible (HF-18) | IG-087 | SVO-MOB-014 | — | I, V, H |
| IG-012 | Refactor; add tests | V: no test evidence; mock can replace hardware silently | IG-109, IG-110 | SVO-SIM-002 | — | I, V |
| IG-013 | Refactor (reuse parser and reader) | F: no production battery or IMU source (HF-09) | — | SVO-PWR-001 | #43 | I, V |
| IG-014 | Refactor | B: undeployable dependency closure | IG-111 | SVO-DEP-002 | #43 | I, V |
| IG-015 | Add | S/D: stale battery data is indistinguishable from none | — | SVO-PWR-006, -010 | — | I, V |
| IG-016 | Add | S: swapped CH340 devices (HF-07) | IG-105; VO-11 | SVO-MOB-007 | — | I, V, H |
| IG-017 | Redesign | D: battery over-read | IG-021; VO-23 | SVO-PWR-003 | — | I, V, H |
| IG-018 | Remove | D: a meaningless number published as battery voltage | — | SVO-MOB-018 | #44 | I, V |
| IG-019 | Redesign | D: consumers cannot know which value they read | IG-013, IG-018 | SVO-PWR-002 | #44 | I, V |
| IG-020 | Remove | D: fabricated measurement | — | SVO-PWR-005 | #44 | I, V |
| IG-021 | Redesign | S: protection thresholds far below intent | VO-16 to -18, -20, -21, -23 | SVO-PWR-007 | — | I, V, H |
| IG-022 | Redesign | S: fails open (code inspection; the historical boundary test also failed) | — | SVO-PWR-004, -009 | — | I, V |
| IG-023 | Add (`battery_monitor`) | S: low battery has no effect on motion | IG-083 | SVO-PWR-008, -012 | — | I, V |
| IG-024 | Add | D: records lost at shutdown; false sense of a powered-down robot | VO-24 | SVO-PWR-011 | — | I, V |
| IG-025 | Refactor | B: wrong authority recorded | IG-097 | SVO-CFG-002 | — | I, V |
| IG-026 | Reconfigure | D: over-confident, double-counted odometry | IG-010 | SVO-NAV-007 | — | I, V |
| IG-027 | Reconfigure | S: navigation from a wrong pose | IG-066 | SVO-NAV-003 | — | I, V |
| IG-028 | Add | S: autonomous motion while lost | IG-083 | SVO-NAV-004 | — | I, V, H |
| IG-029 | Add as optional | D: none while disabled | VO-25; IG-013 | SVO-NAV-007 | #43, #19 | I, V, H |
| IG-030 | Reconfigure the simulation launch | V: simulation differs from the target transform ownership | OQ-05 | SVO-NAV-006 | #4, #5, #6 (closed) | I, V |
| IG-031 | Reconfigure | S: unauthorized motion path | IG-001, IG-083; OQ-05 | SVO-NAV-005 | — | I, V |
| IG-032 | Add | S: unbounded acceleration requests; no lidar stop layer | Availability in the installed binaries | SVO-NAV-017 | #57 | I, V, H |
| IG-033 | Reconfigure (generated overlay) | S: limits beyond what the wheels can track | IG-004; OQ-05 | SVO-NAV-016 | — | I, V, H |
| IG-034 | Reconfigure | S: reversing into the lidar's blind sector and below-plane objects | — | SVO-NAV-009 | — | I, V |
| IG-035 | Add | D: routes can be run on the wrong map | IG-101 | SVO-NAV-002 | — | I, V |
| IG-036 | Add | F: no routes | IG-035, IG-101 | SVO-NAV-014 | #9 | I, V |
| IG-037 | Reconfigure | S: paths through unmapped areas | — | SVO-NAV-014 | — | I, V |
| IG-038 | Add (goal ownership check) | S: motion without a mission | IG-068 | SVO-HMI-007 | — | I, V |
| IG-039 | Add | S: contact with low objects and a lying dog is not prevented by sensing | OQ-01 resolved (approximate dimensions); detailed sensing analysis deferred (DFR-03) | SVO-NAV-013 | #57 | I, V, H |
| IG-040 | Reconfigure | S: start-up reaches a motion-capable state unsupervised | IG-115 | SVO-OPS-001 | — | I, V |
| IG-041 | Redesign | D: wrong transforms and ages | — | SVO-PER-002 | — | I, V, H |
| IG-042 | Redesign | D: a dog "at the camera"; false positions in the map | — | SVO-PER-003, -005 | — | I, V, H |
| IG-043 | Redesign | D: mirrored or inverted positions | — | SVO-PER-007 | — | I, V, H |
| IG-044 | Redesign | D: no frame boundary; contradictory presence | IG-075 | SVO-PER-006, -009 | #14 | I, V |
| IG-045 | Remove node; redesign in the estimator | D: stale positions look current | IG-058 | SVO-COG-016 | #14 | I, V |
| IG-046 | Redesign | D/B: undetected stalls; unreproducible model | IG-103, IG-104 | SVO-PER-001, -008 | — | I, V |
| IG-047 | Remove | D: fabricated detections on operational topics | IG-109 | SVO-SIM-002, SVO-DEP-009 | #49, #48 | I, V |
| IG-048 | Redesign | D: meaningless centroid; historical false positives | — | SVO-PER-011 | — | I, V, H |
| IG-049 | Redesign | D: silent loss of a sensor | IG-115 | SVO-PER-013 | #47 | I, V |
| IG-050 | Redesign | D/P: raw frames leave the host; invalid frames are used | IG-109 | SVO-PER-010, -014 | — | I, V |
| IG-051 | Add | D: co-occurrence treated as association | — | SVO-COG-005 | — | I, V, H |
| IG-052 | Redesign | D: barks missed or mislabelled | IG-104 | SVO-PER-016 | — | I, V, H |
| IG-053 | Redesign | D: quiet sounds reported as loud; barks reported as noise | — | SVO-PER-017 | — | I, V, H |
| IG-054 | Redesign | D: inflated counts | — | SVO-PER-018 | — | I, V |
| IG-055 | Redesign | D: unknown event times; a false bearing of zero | — | SVO-PER-019, -021 | #10 | I, V |
| IG-056 | Remove; refactor | B/D: excluded function installed | IG-103, IG-109 | SVO-IF-006 | #17 | I, V |
| IG-057 | Add | D: distorted input classified without notice | VO-27 | SVO-PER-023 | — | I, V, H |
| IG-058 | Redesign | S/D: mission decisions wait on two Wi-Fi hops | OQ-05 for the protected launch file | SVO-COG-001 | — | I, V |
| IG-059 | Redesign | D: unsupported states reported | IG-113 | SVO-COG-002, -009 | — | I, V |
| IG-060 | Remove; redesign | D: fabricated behavioural conclusions | — | SVO-COG-004, -008 | — | I, V |
| IG-061 | Redesign | D: one bark can create a barking state | IG-054 | SVO-PER-020 | — | I, V |
| IG-062 | Redesign | D: stale evidence fused as current | IG-114 | SVO-COG-012 | — | I, V |
| IG-063 | Redesign | D: a past location presented as current | — | SVO-COG-007 | — | I, V |
| IG-064 | Redesign | D: single-sample state flips | — | SVO-COG-008 | — | I, V |
| IG-065 | Add | D/V: no basis for motion state; no evidence | — | SVO-COG-011, -014 | — | I, V |
| IG-066 | Add | F/S: no operator interface; no access control | OQ-02, OQ-03 | SVO-HMI-001, -006 | #51 | I, V |
| IG-067 | Add | S: motion without supervision | IG-083 | SVO-SAF-009, SVO-HMI-002 | — | I, V |
| IG-068 | Reconfigure | S: motion from an engineering tool | IG-038 | SVO-HMI-007 | — | I, V |
| IG-069 | Replace | P: reports exposed on every interface | IG-103 | SVO-DAT-017 | — | I, V |
| IG-070 | Closed by owner decision (OQ-04) | — (accepted) | — | — | — | — |
| IG-071 | Closed by owner decision (OQ-04) | — (accepted) | — | — | — | — |
| IG-072 | Refactor | B: deployment not portable | IG-104 | SVO-DEP-003 | — | I |
| IG-073 | Redesign | F: no mission is performed | IG-036 | SVO-MSN-004, -005 | #8, #9 | I, V |
| IG-074 | Remove; redesign | S: unvalidated mode changes | IG-066 | SVO-MSN-002 | — | I, V |
| IG-075 | Redesign | D: mode chatter on single frames | IG-044 | SVO-MSN-004 | #14 | I, V |
| IG-076 | Redesign | S: a "safe" mode with no effect | IG-083 | SVO-MSN-016 | #7 | I, V |
| IG-077 | Remove; redesign | S: pursuit of the dog; goals inside obstacles | — | SVO-MSN-007, -009 | — | I, V |
| IG-078 | Remove | S: blind reversing without authorization | — | SVO-MSN-010 | #46 | I, V |
| IG-079 | Remove | B: build fragility; dead excluded logic | — | SVO-MSN-003 | #18, #55 | I, V |
| IG-080 | Remove | B: excluded functions running | — | SVO-SYS-004 | #17 | I, V |
| IG-081 | Redesign | F: missions cannot end in a defined way | — | SVO-MSN-011 to -015 | — | I, V |
| IG-082 | Add tests; remove the intent | V/D: contradicts the sequential-search decision | — | SVO-MSN-018 | #10 | I, V |
| IG-083 | Add (`billiebot_safety`) | S: nothing owns motion authority | — | SVO-SAF-001, -003, -006 | — | I, V |
| IG-084 | Redesign | S: misrepresents a software stop | IG-002 | SVO-SAF-008, -013 | #7 | I, V |
| IG-085 | Add | S: a command stays valid until replaced | IG-008 | SVO-SAF-004, -016, -019 | #11 | I, V |
| IG-086 | Add | S: motion can resume by itself | IG-022 | SVO-SAF-007, -010 | — | I, V |
| IG-087 | Add | S: an accepted command is taken as motion (HF-18) | IG-011 | SVO-SAF-011, -012 | — | I, V, H |
| IG-088 | Add | S: raw PWM beside an operational stack | IG-105 | SVO-SAF-018, SVO-DEP-008 | — | I, V |
| IG-089 | Redesign | D: blocking writes; no delivery guarantee | — | SVO-DAT-001, -005 | — | I, V |
| IG-090 | Redesign (existing database not migrated) | D: records cannot be traced or de-duplicated | IG-106 | SVO-DAT-003, -009 | — | I, V |
| IG-091 | Remove | P/D: contradicts the structured-records decision | — | SVO-SYS-008 | #13 | I, V |
| IG-092 | Redesign | D: fabricated locations in records and reports | IG-101 | SVO-DAT-020 | — | I, V |
| IG-093 | Redesign | D: durations invented for unobserved time | IG-090 | SVO-DAT-013 | — | I, V |
| IG-094 | Redesign | D: a number that counts nothing real | IG-054 | SVO-DAT-014 | — | I, V |
| IG-095 | Redesign | F/D: missed reports; incomplete content | — | SVO-DAT-012, -016 | — | I, V |
| IG-096 | Add | D: silent data loss | OQ-06 | SVO-DAT-006, -007 | — | I, V |
| IG-097 | Refactor into `billiebot_common` | D: calibration cannot reach any node | OQ-05 | SVO-CFG-001, -003 | — | I, V |
| IG-098 | Add (procedure in the Integration Plan) | S: functions stay disabled until records exist | VO-06, -07, -23, -25 | SVO-CFG-007 | #52 | I, V, H |
| IG-099 | Refactor | D: consumers can disagree silently | IG-097 | SVO-CFG-004, -009 | #47 | I, V |
| IG-100 | Add | D: evidence cannot be tied to a configuration | IG-097, IG-106 | SVO-CFG-004 | — | I, V |
| IG-101 | Add | B/D: placeholders used as data; no site-configuration mechanism | — | SVO-CFG-010 | — | I, V |
| IG-102 | Split | B: each host carries the other's dependencies | OQ-05 | SVO-DEP-002 | — | I, V |
| IG-103 | Add | B: a clean target cannot be reproduced | — | SVO-DEP-003 | — | I, V |
| IG-104 | Add | D: results cannot be tied to a model | — | SVO-DEP-003 | — | I, V |
| IG-105 | Add | S: the wrong device can be opened | VO-11 | SVO-DEP-010 | — | I, V, H |
| IG-106 | Add | D: evidence cannot be tied to what ran | VO-01 | SVO-DEP-004, -005 | #45 | I, V, H |
| IG-107 | Add (evidence) | B: targets cannot be reproduced | IG-103 | SVO-DEP-006, -011 | — | V, H |
| IG-108 | Add (monitors; evidence) | S/B: timing assumptions of AN-08 unconfirmed | — | SVO-OPS-011 | — | I, V, H |
| IG-109 | Refactor | D: fabricated data on operational topics | OQ-05 | SVO-SIM-002 | — | I, V |
| IG-110 | Add | V: the motion chain cannot be tested without hardware | — | SVO-SIM-005 | — | I, V |
| IG-111 | Refactor | B/V: bench results come from different code than production | IG-013, IG-014 | SVO-DAT-018 | #35 | I, V |
| IG-112 | Add (proposal; CI unchanged here) | V: regressions are not caught automatically | IG-110 | SVO-SIM-004 | — | I, V |
| IG-113 | Refactor | D/B: invalid values travel as numbers | — | SVO-IF-003, -005 | #15 | I, V |
| IG-114 | Add | D: cross-host times are not comparable | — | SVO-OPS-006, SVO-IF-009 | — | I, V, H |
| IG-115 | Add | S/D: failures are silent | IG-083 | SVO-OPS-002, -003 | — | I, V |
| IG-116 | Add | S: motion authorization not connected to physical qualification | IG-083, IG-097, IG-098; VO-01, VO-06, VO-29 | SVO-SAF-022, -023 | — | I, V, H |

### 35.3 Summary

| Subsystem | Gaps | S | D | F | P | B | V |
|---|---|---|---|---|---|---|---|
| Mobility | 12 | 7 | 4 | — | — | — | 1 |
| Sensor Nano | 5 | 2 | 2 | 1 | — | 1 | — |
| Power | 8 | 3 | 4 | — | — | 1 | — |
| State estimation | 5 | 2 | 2 | — | — | — | 1 |
| Navigation | 10 | 8 | 1 | 1 | — | — | — |
| RGB-D | 7 | — | 7 | — | — | 1 | — |
| Thermal | 4 | — | 4 | — | 1 | — | — |
| Acoustic | 6 | — | 6 | — | — | 1 | — |
| Cognition | 8 | 1 | 8 | — | — | — | 1 |
| Operator | 3 | 3 | — | 1 | — | — | — |
| Reporting | 4 | — | 3 | 1 | 1 | — | — |
| Mission | 10 | 4 | 2 | 2 | — | 2 | 1 |
| Safety | 7 | 7 | — | — | — | — | — |
| Persistence | 5 | — | 5 | — | 1 | — | — |
| Configuration | 5 | 1 | 4 | — | — | 1 | — |
| Deployment | 7 | 1 | 2 | — | — | 4 | — |
| Operations | 2 | 2 | 1 | — | — | 1 | — |
| Simulation | 2 | — | 1 | — | — | — | 1 |
| Verification | 2 | — | — | — | — | 1 | 2 |
| Interfaces | 1 | — | 1 | — | — | 1 | — |
| Timing | 1 | — | 1 | — | — | — | — |
| **Total (open)** | **114** | **41** | **58** | **6** | **3** | **14** | **7** |

A gap can carry more than one impact class, so the class columns do not sum to the gap count.
Revision 1 changes: IG-116 added (Safety); IG-070 and IG-071 are **closed by owner decision OQ-04**
and kept in the register for traceability only, so they are not counted; IG-072 is reclassified
from privacy to deployment portability; IG-101 is no longer a privacy gap. The register now holds
116 identifiers, 114 open.

**Required work versus deferred refinement.** Every open gap above is a required correction for the
initial V2 design. The deferred refinements of §36.9 are deliberately **not** entered as gaps; one
is promoted to a gap only if testing reveals a material problem (§36.9).

### 35.4 Existing GitHub issues (read-only cross-reference)

> **Historical (Revision 2.1 administrative notice).** This table records the issue tracker as read on
> 2026-12-05, before the EBR Prompt 4 backlog refresh. Many of these issues were since closed, retitled
> or re-scoped, and new issues (#63 onward) were created. The table is not maintained; consult GitHub
> Issues for current status.

Thirty-three issues existed when inspected (27 open, 6 closed). This table records how each relates
to the V2 design, as input to Prompt 4. It proposes no change to any issue.

| Issue | Subject (short) | Relation to the V2 design |
|---|---|---|
| #57 | Footprint-aware navigation behaviour | Verification context for IG-032, IG-039; SVO-NAV-008, -017 |
| #56 | Documentation update for the CAD-to-ROS baseline | Documentation activity outside this design (§34.2) |
| #55 | Mission package build failure | Disappears with the removal of the behaviour-tree library (IG-079) |
| #53 | Power distribution verification | Hardware obligations VO-05, VO-14, VO-15; no software gap |
| #52 | Physical calibration backlog | IG-098; VO-06, VO-07, VO-25, VO-28 |
| #51 | No teleoperation | Superseded in form by the supervised manual source (IG-066) |
| #50 | Stale architecture documents | Superseded by this document once approved; historical documents remain (§34.2) |
| #49, #48 | NoIR image path; NoIR bench diagnostics | Moot: NoIR excluded (IG-047) |
| #47 | Thermal node ignores bus parameters | IG-049, IG-099 |
| #46 | Retreat server drives `/cmd_vel` | IG-078 (server removed) |
| #45 | Motor Nano firmware provenance | IG-106; VO-01 |
| #44 | Two publishers of `/battery_state` | IG-018 to IG-020 |
| #43 | Sensor Nano bench-only | IG-013, IG-014, IG-029 |
| #35 | Bench acquisition versus visualization topics | IG-111 |
| #20 | Preview image topic not published | **Not carried forward**: V2 publishes no image stream in operational profiles (V2D-MD-06) |
| #19 | IMU blocked by a pin conflict | Historical; the IMU is on the Sensor Nano (IG-029; VO-25) |
| #18 | Python state machine versus behaviour tree | Decided by V2D-SA-05 and TS-02 (IG-079) |
| #17 | Speak action naming | Moot: speech excluded (IG-056, IG-080) |
| #15 | Unpublished battery status message | Message removed (IG-113) |
| #14 | Two publishers of `/dog/found` | IG-044, IG-045, IG-075 |
| #13 | Logger gaps including empty snapshots | IG-091; the remainder superseded by the redesign (IG-089, IG-090) |
| #11 | No near-dog speed restriction | Near-dog envelope (IG-085); the value is a provisional parameter, not the issue's figure |
| #10 | Acoustic direction response | **Intent not carried forward**: waypoint order is fixed (V2D-AD-02; IG-082) |
| #9, #8 | No waypoint executor; no navigation goals | IG-036, IG-073 |
| #7 | Mission never learns of the stop | IG-002, IG-076, IG-084 |
| #24, #16, #12, #6, #5, #4 | Closed | Historical. #4 to #6 concern transform ownership, retained (IG-030 for simulation only) |

---

## 36. Open decisions, provisional parameters and verification obligations

Eight kinds of item are kept apart so that an unresolved number is not mistaken for an unresolved
design, an engineering choice is not presented as an owner decision, and a deferred refinement is
not mistaken for a required function or an outstanding physical qualification.

### 36.1 Owner decisions already approved

The 30 decisions of §3.1, the EBR dispositions of §3.2, DD-01 (§3.3) and the Prompt 3B owner
dispositions of §3.4. **None is reopened.** Both architectural preferences (V2D-SA-02, V2D-SA-05)
were evaluated by trade study and are followed; no departure is proposed.

### 36.2 Technical decisions resolved by engineering analysis

These were within the delegated engineering scope. They are part of the proposal and are approved
or rejected with the document; they are not separate questions for the owner.

| ID | Decision | Basis |
|---|---|---|
| TD-01 | Authoritative dog state on the Jetson | TS-01 |
| TD-02 | Mission orchestration by one hierarchical state machine | TS-02 |
| TD-03 | Arbiter with a time-limited lease, enforced again in the driver | TS-03 |
| TD-04 | Battery validity and policy in a separate monitor | TS-04 |
| TD-05 | One SQLite store on the Pi with a single writer | TS-05 |
| TD-06 | Records delivered by acknowledged, idempotent batches with spools | TS-06 |
| TD-07 | Thermal association at bearing level | TS-07 |
| TD-08 | Tag-pinned selective source build per profile | TS-08 |
| TD-09 | Low obstacles: operating restrictions plus a dog keep-out; a depth source only as a conditional, validated option | TS-10 |
| TD-10 | Option C+ resolved once at launch into generated overrides | TS-11 |
| TD-11 | Episode aggregation on the Pi; attribution on the Jetson | TS-12 |
| TD-12 | One bring-up package per host | TS-13 |
| TD-13 | Velocity smoother and collision monitor before arbitration | TS-14 |
| TD-14 | Detector stateless; presence decided only by the estimator | §18.4, §21.3 |
| TD-15 | Existing database not migrated; a new schema starts empty | §24.5 |
| TD-16 | Role names by physical port path **and** protocol role verification | §12.2, §30.4 |

### 36.3 Proposed design choices and their Revision 1 dispositions

Choices that go beyond direct engineering consequence, or that shape how the robot is used. The
owner dispositioned each in Prompt 3B (§3.4). The last column separates **owner decisions** (the
owner directed or accepted the content) from **engineering choices retained by recommendation**
(the owner retained the proposal without a new trade study; it is approved or rejected with the
document). No velocity, timing, calibration or sensing value in this table is an approved operating
limit.

| ID | Choice (as revised) | Owner disposition (Prompt 3B) | Classification |
|---|---|---|---|
| PC-01 | Operator console as a local web page served from the Jetson (TS-09) | Retain as the proposed initial architecture | Engineering choice retained by recommendation |
| PC-02 | Connectivity-based supervision: a workstation heartbeat (0.5 s; time-out 2.0 s, provisional); no attention confirmation; optional non-blocking reminder ≈ 300 s; connection loss inhibits and latches (§25.4) | Revise to the relaxed supervision contract (OQ-02) | **Owner decision**; numeric values provisional |
| PC-03 | Lightweight command ownership: one controlling session, passphrase from an untracked file, no DDS security; logical ownership, not enforcement (§23.10) | Retain; defer hardening (DFR-05) | Engineering choice retained by recommendation |
| PC-04 | Provisional motion envelopes: normal 0.20 m/s and 0.8 rad/s; near-dog 0.10 m/s and 0.5 rad/s inside 2.0 m; manual 0.15 m/s and 0.6 rad/s; clamped by the PQR's qualified envelope | Retain as provisional analytical candidates | Engineering choice retained by recommendation; **not** approved limits |
| PC-05 | Observation geometry (2.0 m nominal, 1.5 m minimum standoff) and the proximity hold at 0.6 m, with the SR-07 consistency corrections | Retain with the limited corrections | Engineering choice retained by recommendation; provisional geometry, not qualified clearance |
| PC-06 | Operating restrictions R-1 to R-7 in place of any claim of low-obstacle protection, with Billie's approximate dimensions (AN-11) | Retain; incorporate the dimensions; defer detailed characterization (DFR-03) | Engineering choice retained by recommendation |
| PC-07 | **No operational motion, manual included, without accepted battery calibration, valid fresh data, established policy and PQR power qualification; no grace time**; commissioning activities under their own authorizations | Revise per the battery calibration and operational motion policy (SR-02). The Revision 0 manual allowance is withdrawn | **Owner decision** |
| PC-08 | Conservative degraded-operation policy (§29.3): Pi link loss now ends an active mission | Implement the owner-approved policy | **Owner decision** |
| PC-09 | Structured record retention ≈ 180 days with a size cap | Retain, provisionally accepted (OQ-06) | **Owner decision** (provisional) |
| PC-10 | Whine detection and direction of arrival outside the V2 output set (deferred; optional and off) | Retain the deferral | Engineering choice retained by recommendation |
| PC-11 | UTC storage, local-time presentation, the Jetson as time reference, with clock-validity handling | Retain | Engineering choice retained by recommendation |

### 36.4 Provisional engineering parameters

The complete register is §26.7: 109 parameters, each with its significance, existing or historical
value, proposed value, change class, outstanding characterization and blocking effect. The owner of
each group is named in its heading. **No parameter blocks approval of the design.** The parameters
with the greatest safety or operational consequence are expanded below.

| Parameter | Significance | Available evidence | Historical value | Proposed value or range | Authority | Required characterization | Implication if wrong | Blocks |
|---|---|---|---|---|---|---|---|---|
| P-MOB-04 signs | Direction of every motor command and of the feedback loop | Previous-harness tests [HIS]; the rewired harness is untested | All +1 | To be determined; a record is mandatory | Accepted calibration (engineering-authorized) | VO-06 | Positive feedback: runaway bounded only by the tracking fault and the firmware | Operation, not design |
| P-MOB-03 N | Odometry and speed scale | 2000 [HIS, V1] | 2000 | To be determined; 2000 nominal | Accepted calibration | VO-07 | Scale error in distance and speed | Operation |
| P-MOB-10, -11 envelope | Maximum wheel and body speeds | Nominal no-load speed 0.463 m/s [APP nominal, UNV] | 0.3 m/s; 1.0 rad/s | 0.25 m/s per wheel; 0.20 m/s; 0.8 rad/s | Envelope file (requalification) | Wheel-speed capability against voltage and load; stopping distance | Commands the wheels cannot track; longer stops | Operation |
| P-MOB-12 near-dog envelope | Speed near the dog | None | None | 0.10 m/s; 0.5 rad/s; inside 2.0 m | Envelope file | Stopping distance; operating experience | Contact energy and startle near the dog | Operation |
| P-MOB-07, P-SAF-01, -02 timing | Bound on motion after a lost authorization | Firmware auto-stop 0.5 s [IMP] | 0.5 s host time-out | 0.25 s; 0.10 s; 0.30 s | Safety file (engineering-authorized) | Scheduling jitter on the Jetson | Spurious stops if too tight; longer coast if too loose | Operation |
| P-HMI-01 supervision | Bound on motion after losing the workstation connection | None | None | 0.5 s and 2.0 s (first-pass, OQ-02); no attention interval | Safety file | Heartbeat delivery in the background (SC-16); jitter on the home network (SC-12) | ≈ 0.43 m travelled at 0.20 m/s before the zero command (AN-08, conditional estimate) | Operation |
| P-PWR-01, -02 constants | Battery voltage accuracy | Bench host: k = 5.7012 [OWN]; rail measured 4.650 V; ≈ 4.573 V an inferred effective reference; historical error ≈ + 0.19 V (+ 1.7 %) [OWN, DER] | 6.0 and 5.0 V nominal | To be determined | Accepted calibration | VO-23, VO-22 | With the nominal constants, a **predicted** over-read of ≈ 15 % (hypothetical) | Operation |
| P-PWR-09 validity response | Motion after the battery measurement becomes invalid | None | 10 s grace (Revision 0, withdrawn) | No grace; ≈ 1.4 s response bound | Safety file | `B`-record gaps (SC-17) | Motion on an unmeasured battery, or nuisance stops | Operation |
| P-PWR-05 to -07 thresholds | Battery protection | None valid: converter minimums unconfirmed | 10.5 V and 9.9 V | To be determined by AN-07 | Power-policy file (engineering-authorized) | VO-16 to VO-21, VO-23; battery limits | Brown-out of a computer, or over-discharge | Operation |
| P-NAV-03 localization validity | Gate on autonomous motion | None | None | 0.15 m; 0.15 rad; 2.0 s | Navigation file | Covariance behaviour in the home | Motion while lost, or needless aborts | Operation |
| P-NAV-06 proximity hold | Zero-motion distance to the dog | Billie's approximate dimensions [OWN] (half-length ≈ 0.31 m) | None | 0.6 m; release 0.9 m for 3 s | Navigation file | Operating experience; DFR-03 | Motion too close to the dog | Operation |
| P-MSN-10 standoff | Distance kept by observation poses | Billie's approximate dimensions [OWN]; AN-12 [DER] | 1.0–1.5 m (approach) | 2.0 m; minimum 1.5 m | Mission bounds | AN-12 trials | Truncated views or approach too close | Operation |
| P-PER-07 metric range | Limit of valid positions | Depth resolution analysis (AN-13) [DER] | 5.0 m | 3.0 m | Detector file | Depth noise on a furred target | Position error beyond the motion thresholds | Operation |
| P-COG-01 confirmation | When presence is asserted | None | Per-frame flag | 3 of 5 frames | Estimator file | False-positive behaviour of the detector | False records, or late detection | Operation |
| P-COG-05 motion thresholds | Moving versus stationary | AN-16 [DER] | None | AN-16 values | Estimator file | Labelled position series | Wrong activity totals in reports | Operation |
| P-AUD-02 to -04 acoustic | What counts as a barking episode | One bench bark [HIS] | 0.3 on the top class | Class set; 0.3 and 0.2; 2.0 s gap | Acoustic file | Labelled recordings | Wrong episode counts | Operation |
| P-THM-02, -03 thermal | Candidate sensitivity | Noise ≈ 0.4 °C [HIS]; existing method failed | 30–40 °C absolute | 3.0 °C contrast; 4 pixels | Thermal file | Contrast of a dog by range | Corroboration rate only; presence unaffected | Operation |
| P-TIM-01 clock offset | Validity of cross-host evidence | None | None | 20 ms | Timing file | Achievable offset over Wi-Fi | Thermal and acoustic evidence not evaluable | Operation |

"Operation" means the unresolved value prevents operational qualification of the dependent
function, not approval of the design: in each case the architecture, the validity conditions and
the verification approach are defined, and the function stays disabled, flagged or conservative
until the value is settled.

### 36.5 Physical verification and characterization obligations

**Hardware obligations** VO-01 to VO-29 and the DD-01 prerequisites are dispositioned in §33. They
are unchanged and none is closed here.

**Characterization needs created by this design.** They are measurements, not procedures; how and
when they are made belongs to the Integration Plan.

| ID | Measurement | Needed for |
|---|---|---|
| SC-01 | Scheduling jitter of the driver, arbiter and supervisor cycles on the Jetson under navigation load, including lease delivery delay from supervisor to arbiter and driver | AN-08; P-MOB-07; P-SAF-02 |
| SC-02 | Motor Nano reset and boot duration after the port is opened | P-MOB-09 |
| SC-03 | Wheel-speed capability and PID tracking against battery voltage and load; stopping distance and time from the envelope speeds | P-MOB-10 to -14; P-SAF-04, -06; P-NAV-08 |
| SC-04 | Odometry error growth on the home's floor surfaces | P-MOB-17; AN-05 |
| SC-05 | Lidar scan rate and latency; minimum-range behaviour | P-NAV-04; AN-09; AN-11 |
| SC-06 | Localization covariance behaviour in the home, including after displacement | P-NAV-03 |
| SC-07 | Detector capture-to-publication latency and time-stamp synchronization; field of view and crop of the configured pipeline | AN-09; AN-13 |
| SC-08 | Depth validity and noise on a furred, dog-sized target from 0.5 to 4 m | P-PER-04, -05, -07 |
| SC-09 | Labelled image sequences of the dog in the home (poses, ranges, lighting) | P-PER-01; P-COG-01, -05 |
| SC-10 | Thermal contrast of the dog against typical backgrounds by range; thermal-to-colour boresight | P-THM-02 to -06 |
| SC-11 | Labelled audio of barking and household sounds at the installed microphone; a clipping-free gain; channel content | P-AUD-02 to -08 |
| SC-12 | Clock offset and network latency between the hosts over the home Wi-Fi; heartbeat jitter to the workstation | P-TIM-01; P-HMI-01 |
| SC-13 | CPU, memory, storage and power per process on both hosts | AN-17; P-TIM-03 |
| SC-14 | Whether the Jetson keeps time across power cycles | §27.4 |
| SC-15 | Clean-environment install, build and launch of each profile on its target | §28.2; V2-DEP-006 |
| SC-16 | Supervision heartbeat on the owner's MacBook Pro with the console window in the background and Foxglove or another application in the foreground: delivery within the connectivity time-out (Revision 1) | P-HMI-01; §25.4 |
| SC-17 | Sensor Nano `B`-record inter-arrival and gap distribution on the Jetson port, including IMU re-initialization pauses (Revision 1) | P-PWR-03, P-PWR-09 |

### 36.6 Hardware-document errata: ERR-HW-01 and ERR-HW-02 (closed)

Both errata were proposed during the design review, authorized separately by the owner (Prompt 3C)
and **applied in hardware Revision 2**. They are closed. Neither changes the hardware architecture,
DD-01 or any verification obligation.

| Erratum | Defect in hardware Revision 1 | Correction in hardware Revision 2 | Effect on this design |
|---|---|---|---|
| ERR-HW-01 | HW §19.3 Figure 18 caption, hazard transition and de-energized state presented battery disconnection as a hazard response, against the connector-handling rule of HW §19.1 rule 5 and §19.2 | Figure 18, caption and the associated HW §9.8 and §19.2 wording corrected: hazard, software stop, required but unavailable independent physical response (DD-01), de-energized safe state and connector handling are distinct; connectors and the master switch are never a hazard response or emergency stop | None: the wording was never propagated (§33.3) |
| ERR-HW-02 (with SRB-02) | ≈ 4.573 V presented as a measured or characterized AVcc and as a Nano supply figure; the + 15.1 % figure presented without stating that it is a predicted nominal-constant bias | HW §6.10, §11.3, §12.2 to §12.5, SH-09, CP-05, EV-05, EV-06, EV-09, DX-05, HF-10, §25.2, §26.1, VO-19 and Appendix C: measured rail ≈ 4.650 V; inferred effective reference ≈ 4.573 V (a conversion parameter, not a supply voltage or bound); measured historical error ≈ + 0.19 V (+ 1.7 %); hypothetical bias ≈ + 15.1 %; `+5V_LOGIC` calculations labelled illustrative | None beyond the characterization already used in §15.2 |

### 36.7 Owner questions — resolved in Revision 1

All six owner questions of Revision 0 were answered in the Prompt 3B assignment (§3.4). None remains
open.

| ID | Question (Revision 0) | Owner answer | Effect |
|---|---|---|---|
| OQ-01 | Billie's approximate dimensions | Standing height to back 10 in (254 mm); lying ≈ 5 in (127 mm); body length 16 in (406 mm); width ≈ 6 in (152 mm); nose-to-tail ≈ 24 in (610 mm). Approximate; more accurate values may follow | `P-ENV-01` to `-05`; AN-11, AN-12, AN-13. Not qualified maximum dimensions; standing Billie is not assumed to intersect the 252 mm lidar plane |
| OQ-02 | Acceptability of the supervision contract | Relaxed connectivity-based contract with the owner nearby; no mandatory attention confirmation; no autonomous hold-to-enable | §25.4; PC-02 |
| OQ-03 | Operator workstation | The owner's MacBook Pro, sole workstation; console, Foxglove and RViz | AS-06; §25.3 |
| OQ-04 | Map, network addresses and personal path in the public repository | Accepted; no removal and no history rewrite; secrets never published; the identified files are not modified in Prompt 3B | §26.6; IG-070, -071 closed; IG-072 portability |
| OQ-05 | Governance of protected operational files | Hybrid: all 18 files unchanged and `ebr-strict` kept during the EBR; in implementation prefer new launch files and overlays where practical, without needless duplication; change a protected file only with explicit authorization under the CAD protection policy and with the geometry, configuration and equivalence checks; keep the historical CAD tag; establish any later V2 operational baseline through a controlled process | §33.4. Implementation dependency: the five Tier 2 files (`pi.launch.py`, `14_full_bringup.launch.py`, `perception.launch.py`, `base_driver.yaml`, `nav2_params.yaml`) are superseded by new files where practical; any that must change needs that authorization |
| OQ-06 | Record retention | ≈ 180 days of structured records, provisional, with a storage cap; ancillary retention deferred | §24.6; `P-DAT-01`; DFR-08 |

### 36.8 Design blockers

**None identified.** No unresolved item prevents the architecture, the interfaces, the validity
rules or the verification approach from being defined. The items that prevent *operation* are
physical: the DD-01 prerequisites, VO-06 (signs), VO-23 (battery calibration) and the other
obligations of §33, together with the characterization needs of §36.5. They are prerequisites of
integration and qualification, governed by the future Integration Plan, and are deliberately not
resolved here.

Limitations recorded at approval (the independent review of Revision 1 considered both and
accepted the architecture; they remain recorded, not open):

- The original review record that numbered the EBR findings is still not available (§3.2). The
  dispositions used are those stated in the assignments, the corrective-action record and the
  context recovered with Prompt 3B for Findings #6, #9 and #10. If the original contains further
  conditions, they are not reflected here.
- The relaxed supervision contract (OQ-02, PC-02) rests on the owner's operating assumption of
  nearby supervision; the software verifies connectivity only. Together with the physical
  qualification record (§23.9), it is the element of this design that most directly bounds risk
  during motion with the as-built hardware.

### 36.9 Deferred-refinement register

The owner deliberately deferred several review recommendations. This register keeps them visible
without turning them into requirements or gaps. Four categories are distinguished:

| Category | What it is | Where it is kept | Can it be deferred? |
|---|---|---|---|
| Required initial V2 functionality | What the requirements of §7 demand of the first implementation | §7; gaps in §35 | No |
| Outstanding physical qualification | Measurements, verifications and prerequisites that powered activities depend on | VO-01 to VO-29 and DD-01 (§33); SC-01 to SC-17 (§36.5); the PQR (§23.9) | **Never beyond the physical activity that requires it** |
| Deferred engineering refinement | An improvement the review recommended; the first-pass design works without it | DFR-01 to DFR-08 below | Yes, until testing shows a material problem |
| Potential future enhancement | Optional capabilities outside the initial V2 output | DFR-09 below; optional capabilities of V2-SYS-015 | Yes |

| ID | Subject | Category | What the initial V2 design does instead | Promotion trigger |
|---|---|---|---|---|
| DFR-01 | Motion-lease freshness and replay hardening: absolute expiry, elaborate epoch management, command-to-lease binding, replay prevention, custom authorization transport | Deferred refinement (SR-04) | Receipt-timed 0.30 s lease with sequence, latest-message semantics and local command freshness; limitations stated (§23.3) | Measured lease delivery delay comparable to the validity, or an observed stale or out-of-order authorization in integration (SC-01) |
| DFR-02 | Detailed command-timing characterization and optimization: serial transaction scheduling, watchdog architecture, real-time scheduling | Deferred refinement (SR-05). The **measurements** SC-01 and SC-03 are outstanding qualification and are not deferred beyond powered operation | AN-08 conditional estimates; layered time-outs | Measured responses exceeding the estimates materially, or stop confirmation failures |
| DFR-03 | Comprehensive small-animal sensing: dynamic animal tracking, uncertainty-aware swept volumes, expanded obstacle-detection architecture (including the conditional depth source, TS-10 c) | Deferred refinement (SR-06) | Restrictions R-1 to R-7, keep-out and proximity hold; PQR environmental restrictions; no protection claim (AN-11) | Any operation with Billie free in the area being considered for the PQR; near-miss or contact in trials |
| DFR-04 | Advanced observation-pose planning: target trajectory estimation, continuous goal optimization, probabilistic clearance, optimized candidate search, uncertainty propagation, target modelling better than the exclusion radius | Deferred refinement (SR-07) | Deterministic bounded selection of §22.7 with fixed goals and no pursuit | High rate of failed or useless repositionings in trials |
| DFR-05 | Network and DDS security hardening: DDS security, participant authentication, console transport encryption, cryptographic motion authorization | Deferred refinement (SR-09) | Controlled home network, one workstation, logical command ownership, no secrets in the repository (§23.10, §25.3) | A change of network exposure or of the operating assumption AS-08 |
| DFR-06 | Cross-midnight reporting semantics for acoustic episodes and intervals | Deferred refinement (SR-11) | Episodes counted on their start day with their whole duration; intervals clipped to the day (AN-19) | Reports found misleading in validation |
| DFR-07 | Expanded data-loss accounting | Deferred refinement (SR-11) | Lost-record accounts, sequence gaps and coverage intervals (§24.7) | Unexplained data gaps in validation |
| DFR-08 | Retention of reports, spools and quarantined files | Deferred refinement (SR-11) | Records 180 days with a size cap; reports kept independently (§24.6) | Storage pressure on the Pi |
| DFR-09 | Whine detection; direction of arrival; moving-robot motion classification | Potential future enhancement (PC-10; V2-SYS-015) | Off and outside the V2 output set | Owner request after validation |

A refinement is promoted into required work only through the approved engineering process — a
requirement change record (§7.18) and a new implementation gap — when testing reveals a material
problem. A deferred refinement is never a reason to defer an applicable physical prerequisite, and
none of them is an approval blocker.

---

## 37. References and evidence index

### 37.1 Governing documents

| Reference | Location | Use |
|---|---|---|
| V2 Hardware and Electrical Design, Revision 2 (approved; errata revision of Revision 1) | `docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md` | Physical and electrical interface contract; HF, VO, DD-01 |
| Hardware figures | `docs/design/figures/hardware_v2/` | As-built drawings |
| Motor power isolation rule; firmware descriptions | `firmware/README.md` | Binding rule; firmware families |
| Motor Nano firmware RevB; Sensor Nano firmware | `firmware/motor_nano/`, `firmware/sensor_nano/` | Serial contracts (§12) |
| CAD baseline policy and guard | `tools/validation/` | Protected files; tag `billiebot-cad-ros-baseline-v1.0.0` |
| CAD-to-ROS pipeline description | `docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md` | Geometry provenance |
| EBR Prompt 3 assignment | Provided by the owner; not in the repository | Scope, decisions, gates |

### 37.2 Repository evidence inspected

All at commit `d85090d` on `main`. Line references are given in the AS IMPLEMENTED tables.

| Area | Paths (under `billiebot_ws/src/` unless stated) |
|---|---|
| Base and motor serial | `billiebot_base/` |
| Sensor Nano host software | `billiebot_sensor_tests/` (bridge, parser, bench configuration) |
| Navigation and estimation | `billiebot_navigation/config/`, `launch/` |
| Description | `billiebot_description/` (read only; protected) |
| Perception | `billiebot_perception/` |
| Audio | `billiebot_audio/` |
| Cognition, logging, reporting | `billiebot_cognition/` |
| Mission | `billiebot_mission/` |
| Bring-up | `billiebot_bringup/` |
| Interfaces | `billiebot_interfaces/` |
| Tests | `billiebot_tests/`, package `test/` directories |
| Tools | `tools/kinematics/`, `tools/calibration/`, `tools/deployment/`, `tools/validation/`, `tools/onshape/` (repository root) |
| Build and CI | `docker/Dockerfile`, `.github/workflows/` (repository root) |
| GitHub issues | Read-only listing of 33 issues on 2026-12-05 |

### 37.3 Historical evidence

| Evidence | Location | Class |
|---|---|---|
| Sensor bench results (OAK-D, thermal, audio) | `docs/historical_bench_testing/BillieBot_Sensor_Bench_Test_Results.md` (relocated from `docs/md/`, Revision 2.1) | [HIS] |
| Sensor bench and IMU/battery bench plans | `docs/historical_bench_testing/BILLIEBOT_SENSOR_BENCH_TEST_PLAN.md`, `docs/historical_bench_testing/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md` | Context |
| Installation and set-up guide | `docs/md/INSTALLATION_AND_SETUP.md` | Documented, unverified platform statements |
| CAD geometry validation and change reports | `docs/md/BILLIEBOT_CAD_GEOMETRY_VALIDATION_REPORT.md`, `…_CHANGE_REPORT.md` | [HIS] |
| Workspace regression and corrective actions | Owner's EBR records; not in the repository | [HIS]; summarized in §32.5 without reproducing the records |
| Battery characterization: divider resistances, measured rail, UT-BAT-01 points, UT-BAT-02 result | Issue #44 (read only); the owner's recovered notes supplied with Prompt 3B; bench plan §16.3, §16.8, §18.3. The bench-host result directories were not recovered (EBR-00 MI-09) | [HIS], [OWN]; reconciled in §15.2 |
| Focused recovery search for the conditions of EBR Findings #6, #9 and #10 (Revision 1, 2026-12-06) | Text search of the repository and of the local EBR record folders (EBR-00 output, corrective-actions output, reference documents) for the finding numbers and the cited section numbers | Found: the Corrective Actions Report's carry-forward lists for the three findings and the finding labels in `tools/deployment/` and `tools/kinematics/`. **Not found:** the verbatim review conditions. Result recorded in §3.2 |

### 37.4 Standards and component documentation

REP-103 (units and coordinate conventions) and REP-105 (frames for mobile platforms); ROS 2 Humble
and CycloneDDS documentation; Navigation2 documentation (controller, planner, behaviour, velocity
smoother, collision monitor, costmap layers); `robot_localization` and SLAM Toolbox documentation;
the ROSArduinoBridge protocol as implemented by the RevB firmware; Luxonis DepthAI documentation
for the spatial detection network; the Melexis MLX90640 datasheet; the AudioSet ontology and the
YAMNet model description; SQLite documentation on write-ahead logging and integrity checking. No
performance figure in this document is taken from these sources without being marked as a
manufacturer or documentation figure.

---

## Appendix A — Interface definition sketches

These sketches show the intended content of the new message, service and action types. They are
**proposals**: field names and types are settled at implementation, under the migration rule of
§11.6. Every type carries a `std_msgs/Header` unless noted. "Enum" fields are small integers with
named constants in the definition. No definition file is created by this document.

| Type | Interface | Principal fields |
|---|---|---|
| `MotionCommand` | IF-ROS-03 | Linear and angular velocity; source (none, navigation, manual); lease epoch and sequence the command was issued under; envelope applied; stamp of the originating input |
| `MotionAuthorization` | IF-ROS-04 | Epoch (changes on supervisor restart); sequence; source; validity duration; envelope identifier and limits (v, ω, wheel, accelerations); session identifier; mission identifier |
| `BaseStatus` | IF-ROS-05 | Driver state (starting, role check, inhibited, active, fault); commanded and measured wheel targets in counts per frame and m/s; tracking error; last acknowledgement age; counters (time-outs, malformed, resets); flags (below minimum target, scaled, no motion, uncommanded motion, odometry discontinuity); role verification result; firmware identity status |
| `BatteryRaw` | IF-ROS-11 | Mean ADC count; device sequence; device time; stamp source; CRC-valid flag |
| `SensorNanoStatus` | IF-ROS-12 | Link state; role verification; per-record rates and ages; error counters; last self-check record; reset count |
| `PowerStatus` | IF-ROS-16 | Validity (unknown, valid, stale, invalid, unavailable); calibrated flag; policy state (normal, warning, critical, shutdown requested); latched flags; filtered voltage; uncertainty; measurement age; reasons |
| `SafetyStatus` | IF-ROS-17 | System mode; latched faults (code, class, time, clearable); authorization conditions C1–C14 with state and age; PQR identity and the mode or commissioning activity it authorizes; the six motion-status items: command acceptance, mission authorization, software motion authorization, motor-power availability (*not sensed*), execution acknowledgement, measured motion; active source and envelope |
| `RequestStop`, `ClearFault`, `RequestMotion`, `ReleaseMotion` | IF-ROS-18 to -20 | Request: caller, reason, session identifier (where required), fault codes or source requested. Response: accepted, reasons |
| `OpenSession`, `CloseSession` | IF-ROS-22 | Request: operator action evidence from the gateway. Response: session identifier or refusal with reasons |
| `OperatorHeartbeat` | IF-ROS-21 | Session identifier; heartbeat sequence; measured workstation round-trip time. No attention or page-visibility field: supervision is connectivity only (§25.4) |
| `NodeStatus` | IF-ROS-23 | Node name; state; reasons; configuration identity loaded; data source (physical, simulated, mock, replay); software version |
| `Readiness` | IF-ROS-25 | Per capability: ready flag and blocking reasons |
| `RuntimeIdentity` | IF-ROS-26 | The elements of §30.5, each with a value or *not established*, including the PQR identifier and version |
| `DogDetection`, `DogDetectionArray` | IF-ROS-31 | Array: acquisition stamp, frame sequence, model identity reference, detections. Each detection: bounding box, score, truncation flags, position in the optical frame (NaN when invalid), position validity and reason, range uncertainty, number of depth pixels used |
| `ThermalCandidate`, `ThermalCandidateArray` | IF-ROS-32 | Array: frame mid-time and half-spread, frame validity, background statistic, candidates. Each candidate: centroid in pixels, bearing (azimuth, elevation), area, contrast, apparent mean and maximum temperature, edge flag |
| `AcousticActivity` | IF-ROS-34 | Window bounds; relative level; class-set score; context score; flags (clipped, overrun, gated) |
| `AcousticEvent` | IF-ROS-33 | Event kind (episode open, update, close; loud noise); episode identifier; start and end bounds; duration; positive-window count; peak score; relative level; flags; optional direction with validity |
| `DogState` | IF-ROS-35 | One block per dimension of §21.4, each with value, reason, evidence time and age: availability; presence; identity assumption and multiple-detections flag; relative position; map position; last known position; motion with its basis; thermal corroboration; acoustic activity; attribution; track; observation geometry |
| `DogEvent` | IF-ROS-36 | Event kind; time; related track or episode identifier; state snapshot reference |
| `ExecuteMission` (action) | IF-ROS-37 | Goal: mission type, route identifier, map identity, session identifier, budget overrides within bounds. Feedback: state path, active waypoint, budgets used. Result: outcome, reason, flags, mission identifier |
| `MissionStatus` | IF-ROS-38 | Mission identifier; type; route; state path; active waypoint; lap; budgets used; last outcome |
| `IngestRecords` (service) | IF-ROS-39 | Request: producer boot identifier, batch of records (envelope and payload). Response: accepted identifiers, duplicate identifiers, rejected identifiers with reasons |
| `StoreStatus` | IF-ROS-40 | Store state; schema version; size; last write; integrity result; retention state |
| `HostStatus` | IF-ROS-41 | CPU, memory, storage, temperature; clock offset and round-trip time to the reference host; link state; scheduling jitter of monitored cycles |

**Record envelope** (IF-FILE-03; §24.5): record identifier; record class; schema version; producer
and boot identifier; source sequence; acquisition time bounds (UTC); validity; data source;
configuration identity; mission identifier when applicable; payload.

---

## Appendix B — Figure index

Figures are numbered by subject, not by order of appearance. Mermaid figures are embedded in the
text and are their own editable source. SVG figures are in `figures/software_v2/`; their editable
source is the generator `figures/software_v2/src/make_figures.py`.

| Figure | Subject | Section | Form | View |
|---|---|---|---|---|
| SW-01 | System context | §4.1 | Mermaid | As designed |
| SW-02 | Use cases | §6.1 | Mermaid | As designed |
| SW-03 | Functional decomposition | §6.2 | Mermaid | As designed |
| SW-04 | Logical block architecture | §8.2 | Mermaid | As designed |
| SW-05 | Physical deployment | §9.1 | Mermaid | As designed |
| SW-06 | Existing package dependencies | §10.1 | Mermaid | As implemented |
| SW-07 | Proposed package dependencies | §10.3 | Mermaid | As designed |
| SW-08 | Runtime nodes and principal interfaces | §11.1 | Mermaid | As designed |
| SW-09 | Hardware abstraction and serial architecture | §12.1 | Mermaid | As designed |
| SW-10 | Differential-drive control chain and encoder feedback | §13.3 | Mermaid | As designed |
| SW-11 | Layered command time-outs and estimated response (conditional analytical estimates, not worst-case bounds) | §23.8 | SVG | As designed (revised in Revision 1) |
| SW-12 | TF tree with owners | §16.6 | Mermaid | As designed |
| SW-13 | Battery measurement chain | §15.3 | Mermaid | As designed |
| SW-14 | Power-policy state machine | §15.7 | Mermaid | As designed |
| SW-15 | Mission state machine | §22.3 | Mermaid | As designed |
| SW-16 | Patrol activity | §22.5 | Mermaid | As designed |
| SW-17 | Sequential search activity | §22.5 | Mermaid | As designed |
| SW-18 | Observation and repositioning activity | §22.6 | Mermaid | As designed |
| SW-19 | Mission authorization sequence | §22.4 | Mermaid | As designed |
| SW-20 | Mission cancellation sequence (authority revoked first) | §22.10 | Mermaid | As designed (revised in Revision 1) |
| SW-21 | RGB-D perception pipeline | §18.3 | Mermaid | As designed |
| SW-22 | Sensor coverage and blind regions, with Billie's approximate outline | §17.7 | SVG | As designed (revised in Revision 1) |
| SW-23 | Thermal candidate processing and association | §19.3 | Mermaid | As designed |
| SW-24 | Analysis windows, positive windows and episode consolidation | §20.4 | SVG | As designed |
| SW-25 | Multimodal observation fusion | §21.3 | Mermaid | As designed |
| SW-26 | Dog observation validity lifecycle | §21.7 | Mermaid | As designed |
| SW-27 | Command arbitration and motion authorization | §23.3 | Mermaid | As designed |
| SW-28 | Software safety state machine: system mode | §23.4 | Mermaid | As designed |
| SW-29 | Start-up and reset sequence | §23.7 | Mermaid | As designed |
| SW-30 | Supervision-loss response | §23.11 | Mermaid | As designed |
| SW-31 | Critical fault response: Motor Nano serial link lost during navigation | §23.11 | Mermaid | As designed |
| SW-32 | Structured data model | §24.5 | Mermaid | As designed |
| SW-33 | Event persistence and reporting pipeline | §24.3 | Mermaid | As designed |
| SW-34 | Option C+ configuration resolution at launch | §26.4 | Mermaid | As designed |
| SW-35 | Deployment-profile architecture | §30.2 | Mermaid | As designed |
| SW-36 | Verification architecture | §32.2 | Mermaid | As designed |
| SW-37 | Traceability from a decision and from a hardware fact to verification (example) | §32.7 | Mermaid | Example |
| SW-38 | Observation-pose geometry, with Billie's approximate outline | §22.8 | SVG | As designed (revised in Revision 1) |

---

## Appendix C — Derivations and numerical checks

The numbers quoted in the analyses can be reproduced from the expressions below. Inputs marked
nominal or historical are not accepted values.

| Quantity | Expression | Inputs | Result |
|---|---|---|---|
| Speed per count per frame | 2πr / (N·T) | r 0.034 m; N 2000 [HIS]; T 0.033 s | 3.237 mm/s |
| Counts per frame per m/s | N·T / (2πr) | as above | 308.95 |
| Speed bias from the host rate | (1/30) / 0.033 − 1 | 30.0 Hz parameter; 33 ms frame | +1.01 % |
| PID dead band | Kp·e / Ko truncates to zero for abs(e) ≤ 2 | Kp 20; Ko 50 [IMP firmware] | ±2 counts per frame = ±6.5 mm/s |
| Minimum effective target | 3 counts per frame | as above | 9.71 mm/s; in-place rotation 0.0626 rad/s |
| Rotation quantum | 2 × 3.237 mm/s / b | b 0.310 m | 0.0209 rad/s |
| Outer wheel speed | v + ω·b/2 | 0.3 m/s; 1.0 rad/s | 0.455 m/s = 98 % of 0.463 m/s nominal |
| Provisional envelope check | v + ω·b/2 | 0.20 m/s; 0.8 rad/s | 0.324 m/s, scaled to the 0.25 m/s wheel limit when both are at maximum |
| Encoder resolution | 2πr / N | as above | 0.107 mm per count |
| Divider ratio | (R1 + R2) / R2 | 46.73 kΩ; 9.94 kΩ [OWN] | k = 5.7012 |
| Divider check at 3.000 V | 3.000 / k | measured A0 0.528 V [OWN] | 0.5262 V calculated; + 1.8 mV (+ 0.34 %) |
| Battery count weight | V<sub>ref</sub>·k / 1024 | ≈ 4.573 V (inferred effective reference); 5.7012 | ≈ 25.5 mV per count |
| Measured rail against inferred reference | 4.650 / 4.573 − 1 | measured rail; inferred reference | + 1.68 % |
| Historical UT-BAT-01 error (five points) | mean, RMSE and maximum of (ROS − DMM) | §15.2 table [OWN] | mean + 0.187 V (+ 1.71 %); RMSE 0.188 V; maximum 0.223 V. **Measured** |
| Consistency of the UT-BAT-01 runtime parameters | (ROS / 5.7012) / A0<sub>measured</sub>; DMM / A0<sub>measured</sub> | five points | 1.0166–1.0176; 5.696–5.703 (consistent with k = 5.7012 and V<sub>ref</sub> = 4.650 V) [DER] |
| Hypothetical nominal-configuration bias | G = (5.0 × 6.0) / (4.573 × 5.7012) | nominal constants on the characterized hardware | G = 1.1507: + 15.07 % (+ 15.18 % with a 1023 divisor). **Predicted, not measured** |
| Actual voltage at a nominal threshold (hypothetical) | V<sub>thr</sub> / G | 10.5 V; 9.9 V | 9.13 V; 8.60 V |
| Battery validity response bound | freshness + supervisor cycle + lease validity | 1.0 + 0.1 + 0.3 s | ≈ 1.4 s (≈ 2.4 s if the power-status topic stops) [PRV] |
| Lidar plane height | z<sub>laser</sub> + r | 0.218 m; 0.034 m [APP] | 0.252 m |
| Stereo focal length | (W/2) / tan(HFOV/2) | 640 px; 73° | ≈ 432 px; f·B ≈ 32.4 px·m with B 0.075 m |
| Depth step for one disparity level | Z² / (f·B) | Z = 1, 2, 3 m | 0.03, 0.12, 0.28 m |
| Detector field of view | 2·atan((416/2) / f<sub>nn</sub>) | f<sub>nn</sub> ≈ 590 px [DER, UNV] | ≈ 38.9° |
| Whole-body visibility distance | (h − z<sub>cam</sub>) / tan(α<sub>up</sub>) | z<sub>cam</sub> 0.154 m; α<sub>up</sub> 14.4° | 0.76, 1.35, 1.73 m for h 0.35, 0.50, 0.60 m; **0.39 m** for Billie standing (h 0.254 m [OWN]) |
| Side-on length inside the detector field | L / (2·tan(HFOV<sub>nn</sub>/2)) | HFOV<sub>nn</sub> ≈ 38.9°; L 0.61 m and 0.41 m [OWN] | 0.86 m; 0.58 m |
| Billie against the lidar plane | 0.252 m − 0.254 m | standing height to the back, approximate | −2 mm: within the uncertainty of an approximate measurement; intersection **not inferred** (AN-11) |
| Thermal pixel field | FOV / pixels | 55° / 32; 35° / 24 | 1.72° × 1.46° |
| Thermal parallax | atan(Δz / Z) | Δz 0.028 m | 1.6°, 0.8°, 0.5° at 1, 2, 3 m |
| Acoustic window and hop | samples / f<sub>s</sub> | 15 600; 7 800; 16 kHz | 0.975 s; 0.4875 s; 2.05 windows per second |
| Software stop latency | supervisor cycle + arbiter cycle + driver cycle + serial | 0.10 + 0.033 + 0.033 + 0.008 s | ≈ 0.17 s |
| Supervision-loss latency | heartbeat time-out + software stop latency | 2.0 + 0.17 s | ≈ 2.17 s to the zero command; 0.43 m at 0.20 m/s. Conditional analytical estimate, not a worst-case bound or a stopping distance (§23.8) |
| Dependency closures (Revision 1) | Recursive closure over the edges of §10.3 | 19 packages | Jetson operational 11; Pi operational 6; Jetson commissioning 12 (+ `sensor_tests_jetson`); Pi commissioning 7 (+ `sensor_tests_pi`); development 19; integration tests 12 (`tests`, `sim`, `base`, `description`, `safety`, `mission`, `cognition`, `operator`, `navigation`, `reporting`, `common`, `interfaces`) |
| Storage per day | records × bytes per record | 1 900 to 34 000 records; ≈ 0.6–1 kB | 1–34 MB |

---

## Appendix D — Where the assignment's required content is addressed

| Required content | Section |
|---|---|
| Document control, authority, evidence classification | §1 |
| Purpose, scope, assumptions, exclusions | §2 |
| Owner decisions, EBR findings, hardware decisions, errata | §3, §36.6 |
| Prompt 3B owner dispositions (SR-01 to SR-12, PC-08, OQ-01 to OQ-06, PC-01 to PC-11) | §3.4, §36.3, §36.7 |
| Physical qualification record and commissioning activity authorization | §23.9, §23.10 |
| Deferred-refinement register | §36.9 |
| Requirement change record | §7.18 |
| Context, boundaries, concept of operations, use cases, functions | §4–§6 |
| Requirements baseline with traceability | §7, §32.4 |
| Logical, physical, package and run-time architecture; trade studies | §8–§11 |
| Interface register; serial contracts; hardware abstraction | §11.4, §12 |
| Subsystem designs with the four views | §13–§25 |
| Configuration and calibration; parameter register | §26 |
| Timing, networking, computing resources | §27, §28 |
| Start-up, shutdown, degraded operation | §29 |
| Deployment profiles and runtime identity | §30 |
| Simulation, development and verification infrastructure | §31 |
| Verification strategy, matrix, representative objectives, mission validation scenario | §32 |
| Hardware finding, obligation and DD-01 traceability | §33 |
| Existing-to-target disposition; preliminary findings | §34 |
| Implementation gap register | §35 |
| Open decisions, parameters, obligations, questions, blockers | §36 |
| Analyses AN-01 to AN-19 | Index in §1.6 |
| Figures | Appendix B |
