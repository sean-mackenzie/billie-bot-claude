# BillieBot V2 Integration and Commissioning Plan

**Revision 0 — Draft for Owner Review**

| Item | Value |
|---|---|
| Document | BillieBot V2 Integration and Commissioning Plan (ICP) |
| Status | **Revision 0 — Draft for Owner Review. Not approved. Not effective.** |
| Date | 2026-12-06 |
| Governing issue | [#63](https://github.com/sean-mackenzie/billie-bot-claude/issues/63) (remains open until owner approval and merge) |
| Prepared under | ICP Prompt 1 (planning only; no implementation, no physical activity) |
| Baseline | `main` at `270dfc4`; tag `billiebot-v2-ebr-baseline-v1.0.0`; CAD tag `billiebot-cad-ros-baseline-v1.0.0`; CAD protection mode `ebr-strict` (§3) |

---

## 1. Document control and approval status

**1.1 Status.** This is a draft. It becomes effective only when the owner records approval and the
pull request is merged (#63 acceptance criteria). Until then the EBR baseline stands unchanged and
nothing in this document may be executed.

**1.2 What approval of this plan does and does not do.**

| Approval of the ICP establishes | Approval of the ICP does **not** establish |
|---|---|
| The work-package structure, increment sequence, campaigns, gates and procedure frameworks | Authorization of any implementation assignment (each is authorized separately) |
| The planning basis for the DD-01 motor-safety route (§10) | Authorization of any hardware change, purchase, inspection, energization, flashing, deployment or test |
| The CAD governance transition **procedure** (§9) | Execution of the transition, or any change of policy, ruleset or tag |
| The record formats for activity authorization, evidence and calibration acceptance | Any accepted calibration, any physical qualification record content, any operational mode |

**1.3 Change control.** The ICP is one permanent document (IP-07). It is revised by pull request
with owner acceptance. It holds no status: current work status, evidence links and closure are
kept only in GitHub Issues. Tables in this document allocate and sequence; none is a progress
register and none is to be updated to record progress.

**1.4 Identifiers used in this plan.** These label plan elements; they are not requirements and
not backlog items.

| Prefix | Meaning | Defined in |
|---|---|---|
| WP-00 … WP-08 | Work packages (capability grouping of the 55 required issues) | §6 |
| INC-1 … INC-13 | Offline implementation increments (the default assignment and PR units) | §6.4 |
| GOV-A | CAD governance transition action | §9 |
| PC-0 … PC-6 | Physical power and motion configurations | §11.2 |
| CA-n, CB-n, CC-n, CD-n | Activities of physical campaigns A, B, C and D | §11, §12 |
| D0 … D3 | Deployment checkpoints | §15 |
| PQR v0 … v3 | Stages of the physical qualification record (actual version numbers increase monotonically) | §17 |
| H-n | Owner hold points | §7.5 |
| OD-n, EQ-n | Owner decisions and equipment-availability questions | §20 |

Design references use **HW §n** (Hardware and Electrical Design) and **SW §n** (System and
Software Design). `V2-…`, `SVO-…`, `VO-…`, `SC-…`, `IG-…`, `P-…`, `DFR-…`, `R-…`, `C…` and `DD-01`
keep their approved definitions; this plan does not restate them.

---

## 2. Purpose, scope and engineering authority

**2.1 Purpose.** The approved designs state what V2 must be. GitHub Issues state what remains to be
done. This plan states **how and in what order** the remaining work is implemented, integrated,
verified and commissioned, and which owner authorization each physical step needs.

**2.2 Scope.** The 55 required issues of milestone *V2 MVP*; the 29 hardware verification
obligations (VO-01 to VO-29); the 17 software characterization obligations (SC-01 to SC-17); the
DD-01 prerequisites (HW §19.4); the 374 prescribed requirement–environment pairs (SW §32.4); the
six deployment profiles (SW §30.2); the PQR sequence and MV-01 (SW §23.9, §32.6; #106).

**2.3 Out of scope.** Changing a requirement, decision, analysis or verification criterion of the
designs; reopening the EBR; the deferred refinements #107–#111 (§19.4); a second backlog.

**2.4 Authority.**

| Source | Governs |
|---|---|
| HW and SW designs (Revision 2 with the Revision 2.1 administrative amendment) | Requirements, architecture, interfaces, analyses, verification criteria |
| Accepted CAD baseline (`hardware/`, CAD tag) | Nominal geometry |
| GitHub Issues, milestone *V2 MVP* | Remaining work, acceptance criteria, status, evidence links |
| **This plan, once approved** | Execution sequence, campaign structure, procedure frameworks, authorization and evidence formats, commissioning gates |
| Source code and firmware | Implemented behaviour |
| Test and qualification records | Demonstrated behaviour |
| Historical bench records | Configuration-limited historical evidence only (§18.6) |

Where this plan and a design disagree, the design governs and the disagreement is reported to the
owner. Two points where this plan interprets rather than repeats an approved source are raised as
owner decisions and not applied silently: OD-01 (progressive PQR versions, §17.2) and OD-05
(arrangement for Billie in MV-01, §17.5).

**2.5 Roles.** The owner is the hardware engineer and the decision authority, and performs or
directly supervises every physical activity. Claude Code performs repository engineering inside
explicitly authorized assignments. ChatGPT performs independent engineering review. No role other
than the owner authorizes a physical activity, accepts a calibration, accepts a PQR version,
changes the CAD governance state or merges.

---

## 3. Accepted execution baseline

Verified on 2026-12-06 by inspection (not a re-audit):

| Item | Verified value |
|---|---|
| `main` = `origin/main` | `270dfc4630d3da1692363c0ca3125e287971dc53` (PR #113 merge); no later commit |
| EBR baseline tag | `billiebot-v2-ebr-baseline-v1.0.0` → tag object `b754ea6…` → `270dfc4` |
| CAD baseline tag | `billiebot-cad-ros-baseline-v1.0.0` → tag object `8b01361…` → `96348de` |
| CAD protection | `tools/validation/cad_baseline_policy.yaml`: `enforced_mode: ebr-strict`; 10 Tier 1 + 8 Tier 2 files |
| Required check on `main` | Ruleset "main: CAD baseline guard required": status check `guard`; no bypass actors |
| Backlog | 60 open issues: 55 in milestone *V2 MVP*, 5 deferred (#107–#111) |
| Guard, local | `cad-baseline-guard [ebr-strict]: PASS` with `--base-ref origin/main` |
| Offline suites, local | validation 28, calibration 27 (+ `check-ownership: OK`), deployment 4, kinematics 23, CAD pipeline 192 (2 deselected): all pass |
| ROS workspace regression | Not re-run for this plan (container engine not running). Last recorded: 11 of 11 packages built, 502 of 502 tests, development container, 2026-12-01 (EBR corrective actions); the workspace is unchanged since |

**Implementation state.** Most of V2 is not implemented. The designs are the target; none of the
physical obligations is closed; no calibration is accepted; no PQR exists; no deployment profile
is qualified; the installed Motor Nano firmware is unidentified; the corrected J4 harness is
untested.

**Traceability carried forward (accepted at EBR closure, re-checked by extraction for this plan,
Appendix B):** 228 requirements, 228 SVOs, 374 requirement–environment pairs, 29 VO, 17 SC,
43 requirements with a physical environment (44 pairs), plus the additional physical confirmation
of SVO-NAV-013 (SW §32.6).

---

## 4. Owner-approved planning decisions

| ID | Decision | Realized in |
|---|---|---|
| IP-01 | Hybrid organization: capability work packages, executed in dependency-staged increments | §6, §7 |
| IP-02 | Maximum offline progress; early hardware safety work separately authorized and run in parallel | §7.2, §8, §11.3 |
| IP-03 | Planned, owner-authorized transition to `phase-minus-1` before the first assignment that needs Tier 2 changes; `ebr-strict` until then | §9 |
| IP-04 | DD-01: prefer retaining PCB RevA and the L298N, with localized or external modifications | §10 |
| IP-05 | Progressive, consolidated physical campaigns | §11, §12 |
| IP-06 | Coordinated deployment checkpoints | §15 |
| IP-07 | One permanent ICP plus reusable procedures and evidence records; GitHub Issues the only backlog | §1.3, §18 |

---

## 5. Practical starting-state assessment

This is a readiness assessment for planning, taken from SW §34.2 (existing-code disposition) and a
targeted inspection of the code. It is not a new gap register: the 116 implementation gaps stay
where they are, in the issues.

### 5.1 Existing software: reuse, restructure, replace

Workspace: 11 packages in `billiebot_ws/src/`. Lines are non-test Python (approximate).

| Package (lines / test files) | Disposition | Planning consequence |
|---|---|---|
| `billiebot_description` (49 / 0) | **Reuse.** CAD-derived; protected | No change planned. Any geometry change is a CAD pipeline matter (§9.5) |
| `billiebot_interfaces` | **Restructure.** V2 messages of SW Appendix A, version constant; excluded definitions removed (#94) | Foundation of everything; first increment |
| `billiebot_base` (617 / 0) | **Replace.** `base_bridge` → `motor_nano_driver` + `diff_drive`; `sensor_nano_driver` moves here with its parser library (#71, #43, #72) | Existing node mixes mock, battery and motor code and has no tests; its serial handling informs the new library but is not carried over |
| `billiebot_navigation` (161 / 0) | **Restructure.** Nav2, AMCL, SLAM and EKF configuration kept and corrected; smoother and collision monitor added; back-up behaviour removed (#74–#76) | Edits `nav2_params.yaml` (Tier 2) → needs GOV-A (§9.2) |
| `billiebot_perception` (861 / 2) | **Replace and split** into `perception_rgbd` (Jetson) and `perception_thermal` (Pi); `dog_locator` and NoIR removed (#77, #78, #82) | Host split removes the mixed-SDK package boundary |
| `billiebot_audio` (1355 / 4) | **Replace** `audio_classifier` (class-set scoring, episodes); remove audio output (#79, #82) | XVF3800 control module and tests are reusable |
| `billiebot_cognition` (959 / 0) | **Replace.** `state_fusion` → `dog_state_estimator` on the Jetson; `dog_logger` → `event_store` + `record_forwarder`; `daily_report` redesigned (#83, #84, #13, #93) | No tests exist; logic rebuilt against E1 tables |
| `billiebot_mission` (640 Python + 202 C++ / 0) | **Replace.** `mission_controller` → `mission_manager`; approach/retreat servers, speak/dispense servers and the BehaviorTree.CPP library removed (#85, #8, #86, #87) | Removes the project's own BehaviorTree.CPP dependency and the `--packages-ignore billiebot_mission` workaround in `tools/onshape/scripts/ros_verify_candidate.sh` |
| `billiebot_bringup` (515 / 0) | **Split** into `bringup_jetson` and `bringup_pi`; `mock` launch arguments removed (#97, #102) | Three of its launch files are Tier 2 protected (§9.2) |
| `billiebot_sensor_tests` (10 352 / 13) | **Restructure and split** into `sensor_tests_jetson` and `sensor_tests_pi`, using the production drivers (#103) | Largest reusable asset: characterization launches, scoring tools and test registry. Its own Sensor Nano bridge is retired in favour of the production parser |
| `billiebot_tests` (28 / 1) | **Restructure** to the V2 interfaces (#104) | Becomes the E2 tier |
| **New:** `billiebot_common`, `billiebot_safety`, `billiebot_operator`, `billiebot_sim`, `billiebot_reporting` | **New implementation** | Supervisor, arbiter, battery monitor, gateway and console, simulators, record store and reports do not exist in any form |

Firmware (`firmware/motor_nano/RevB`, `firmware/sensor_nano`) is retained unchanged. The firmware
proposals FW-1 to FW-7 (SW §12.5) are not authorized and nothing in this plan depends on them.

### 5.2 Existing infrastructure that is reusable now

| Asset | State | Use in this plan |
|---|---|---|
| `tools/calibration` (layers, registry, 27 tests) | Works offline; read by no node | Becomes the resolver's library (INC-1) |
| `tools/kinematics` (23 tests) | Works offline | Becomes runtime library for `diff_drive` (INC-3) |
| `tools/deployment` (closure tool, six groundwork profiles, 4 tests) | Works offline; no profile qualified; `deployment/` is empty | Basis of the manifests (INC-6) |
| `tools/validation` (guard, 28 mutation tests) | Works; enforced as required check | Unchanged; governs §9 |
| `tools/onshape` (192 tests) and `tools/onshape/sim` (Gazebo image, world, smoke tests) | CAD suite passes; simulation groundwork exists | Basis of environment E3 (INC-11 to INC-13) |
| `docker/Dockerfile`, `.devcontainer` | Development image `billiebot-dev` (Humble, arm64) | Environment D0 for all offline work |
| CI workflow `cad-baseline-guard.yml` | One job `guard`: guard, mutation tests and the four tool suites. **No ROS build** | A ROS build and test job is added in INC-1 as a separate job (§8.4) |

### 5.3 Foundational changes that unlock the most downstream work

1. V2 interface package with a version constant (#94): every new node depends on it.
2. Configuration resolver with schemas and identity (#95, #96): every node's parameters, the
   calibration loop, the PQR match and runtime identity depend on it.
3. A ROS build and test tier in CI (#104): today a regression in a ROS package is invisible to CI.
4. Device simulators with fault injection (#102): the E2 evidence of drivers, supervisor and
   mission depends on them, and they replace the mock paths that must leave operational nodes.
5. Supervisor, arbiter and lease (#88, #89): operator, navigation and mission all publish motion
   through them.
6. PQR enforcement and the commissioning tools (#91, #103): no device-commanding physical activity
   can start without them (§12.1).

### 5.4 Development-environment and dependency risks

| Risk | Evidence | Planned handling |
|---|---|---|
| No ROS build in CI | Workflow inspection | INC-1 |
| Raspberry Pi 5 platform: Humble runs only in an Ubuntu 22.04 container; host system, runtime and image are unrecorded; device pass-through unevidenced | SW §28.2 [UNV] | Early read-only target inventory (CB-0), before the manifests of INC-6 are finalized. Highest deployment risk |
| Jetson platform (JetPack 6, native Humble) unevidenced; DepthAI 2.32.0.0 on the Jetson unevidenced | SW §28.2 [UNV] | CB-0, then D1 |
| Nav2 velocity smoother and collision monitor availability in the Humble binaries | SW §28.2 (TS-14) | Confirmed in the development image at the start of INC-11; cheap check, done earlier if convenient |
| Pinned NumPy 1.26.4; TFLite runtime wheel on the Pi container | SW §28.2 | Manifest constraint (INC-6); evidenced at D1 |
| Package coupling: one bring-up for two hosts; `billiebot_sensor_tests` depends on mission, perception and audio; perception mixes Jetson and Pi SDKs | SW §30.6, §31.1 | New code is written directly in its target package (§6.5), so no interim structure is created |
| Gazebo scenario run time on the arm64 development host | Not measured | Measured in INC-11; scenario count sized to it |
| Development-image rebuilds are slow and must be deliberate | EBR corrective actions | Image changes confined to increments that need them |
| DDS between the development container on macOS and the robot | SW §28.2 [UNV] | Not needed: the console needs only a browser; evidenced at D2 if used |

### 5.5 Physical assumptions that remain unverified

Installed Motor Nano firmware identity (VO-01); corrected J4 harness continuity and the resulting
motor direction and encoder sign (VO-03, VO-06); counts per revolution (VO-07, nominal 2000);
L298N module input circuitry and jumpers (VO-10); main fuse DC interrupting capability and master
switch DC rating (VO-14, VO-15); motor currents (VO-09, VO-13); rails under load (VO-16 to VO-19);
battery measurement constants on the Jetson port (VO-23); Sensor Nano partial-power behaviour
(VO-24); IMU orientation (VO-25); USB identification of the two CH340 adapters (VO-11); both
target platforms (SW §28.2). Each has an activity in §13.

### 5.6 Measured parameters that will change software behaviour

Signs and counts per revolution (`P-MOB-03`, `P-MOB-04`); boot wait (`P-MOB-09`); speed envelope
and stopping (`P-MOB-10` to `-14`, `P-SAF-04`, `-06`, `P-NAV-08`); odometry covariance (`P-MOB-17`);
timing (`P-MOB-07`, `P-SAF-01`, `-02`, `P-HMI-01`, `P-TIM-01`); battery constants, thresholds and
validity (`P-PWR-01` to `-09`); localization and lidar gates (`P-NAV-03`, `-04`); perception,
thermal and acoustic thresholds (`P-PER-…`, `P-THM-…`, `P-AUD-…`, `P-COG-…`). Software is built and
verified offline with provisional values (§8.5); the physical function stays inhibited until the
value is accepted (§14).

### 5.7 Activities that need protected-file authorization

See §9.2. In summary: none in INC-1 and INC-2; possible from INC-3 (`base_driver.yaml` clean-up);
certain in INC-11 (`nav2_params.yaml`); a separate inventory decision at the package split (§9.6).

---
## 6. Work-package organization

### 6.1 Structure

The preliminary allocation of the 55 issues to WP-00 … WP-08 is **kept without change**. The
dependency analysis found no reallocation that improves execution: the efficiency comes from how
the packages are cut into increments (§6.4), not from moving issues between packages. Work
packages group by capability and give each issue one home. They are not an execution order and a
work package is not a pull request.

Five completion states are kept distinct for every issue and every work package:

| State | Meaning | Established by |
|---|---|---|
| Implementation complete | The code for the issue's gaps is merged | Accepted PR |
| Offline verification complete | The issue's E1–E4 objectives pass with recorded evidence | Test-tier evidence bound to commit and configuration identity |
| Physical verification complete | The issue's E5–E7 objectives, VO and SC items are evidenced | Accepted evidence records from the campaigns |
| Operational qualification | A PQR version authorizes a mode on that evidence | Owner-accepted PQR version |
| Formal closure | Every acceptance criterion is evidenced | Owner closes the issue |

A downstream activity depends on a **specific deliverable or evidence item** (§7.1), never on
formal closure of a whole upstream issue unless closure itself is the stated condition.

### 6.2 Work packages

Environments are those of SW §31.2. "Owner" columns state the owner's involvement beyond normal
PR acceptance.

| WP | Objective | Issues | Entry criteria and inputs | Environments | Hold points | Owner involvement |
|---|---|---|---|---|---|---|
| WP-00 | An approved plan | #63 | EBR baseline | — | Owner approval | Review, decisions of §20, approval |
| WP-01 | Interfaces, configuration, identity, records, profiles, simulators and test tiers that all other software uses | #13, #82, #94, #95, #96, #97, #98, #101, #102, #104 | Approved ICP; SW §10, §24, §26, §30, §31 | E1, E2; E6 for #101 | GOV-A before Tier 2 edits; H-6 (inventory decision at the package split) | Ruleset action in GOV-A |
| WP-02 | A motion chain in which no non-zero motor command exists without a valid lease, and the tools to commission it | #43, #44, #71, #72, #73, #88, #89, #90, #91, #100, #103 | INC-1, INC-2; SW §12, §13, §14, §23 | E1, E2 | — | None beyond review |
| WP-03 | Perception back-ends and the authoritative dog state | #77, #78, #79, #83, #84 | #94, #98, #100, #101 deliverables; SW §18–§21 | E1, E2, E4 | — | Labelling of captured data (§8.6) |
| WP-04 | State estimation, navigation chain, routes and dog-aware motion constraints | #9, #11, #74, #75, #76 | Supervisor and lease; estimator output; GOV-A | E1, E2, E3 | GOV-A | Route and zone definition for the home |
| WP-05 | Operator interaction, mission management and reports | #8, #51, #85, #86, #87, #92, #93 | Supervisor, routes, estimator, record store | E1, E2, E3 | — | Console usability feedback |
| WP-06 | Safe hardware, identified firmware, verified wiring and subsystem characterization | #45, #52, #53, #64, #65, #66, #67, #68, #69, #70 | Approved ICP; activity authorization per activity; D1 for device-commanding work | E5 (and E1/E2 for #66) | H-1 to H-5 | Performs every activity; accepts results and calibration |
| WP-07 | Subsystem capability and integrated behaviour evidenced on the robot | #57, #80, #81, #99, #105 | D1 (E5 parts), D2 and PQR v1/v2 (E6 parts) | E5, E6; E7 for one objective of #105 | H-7, H-8 | Performs and supervises; accepts PQR versions |
| WP-08 | Restricted operational qualification and MV-01 | #106 | E3: INC-13. Physical: Campaign C evidence, PQR v3, D3 | E1, E3, E6, E7 | H-9, H-10 | Accepts PQR v3; supervises MV-01; records the disposition |

Common to every work package:

- **Completion evidence:** per issue, as its "Completion evidence" section states, in the format of §18.3.
- **Closure:** each issue closes individually on its own criteria (§18.5). A work package has no
  separate closure event.
- **Restrictions:** CLAUDE.md physical-work boundaries; SW §31.3 isolation rules; §12.1 of this plan.

### 6.3 Dependencies by work package

| WP | Implementation dependencies | Verification dependencies | Physical prerequisites | Authorization dependencies | Delivers downstream |
|---|---|---|---|---|---|
| WP-01 | None external (#94 has none) | #98 firmware element needs VO-01 (#45) to be other than *not established* | None | Tier 2 edits: OQ-05 through GOV-A; #101 physical part: activity authorization | Interfaces; resolver and identities; simulators; CI tiers; manifests; record store |
| WP-02 | WP-01 (INC-1, INC-2) | E2 evidence needs the simulators (#102) | None for implementation | None for implementation | Drivers; lease chain; PQR enforcement; commissioning tools (D1) |
| WP-03 | #94, #98, #100, #101 | E4 needs labelled data from CB-9, CB-10 (§8.6) | None for implementation | None | Detections, candidates, episodes, dog state |
| WP-04 | #72, #88, #89; #83 for #11 | E3 needs `billiebot_sim` | None for implementation | GOV-A | Localization validity, navigation velocity chain, keep-out, validated routes |
| WP-05 | #88, #89, #9, #83, #13, #79 | E3 scenarios | None for implementation | None | Console, session, mission manager, reports |
| WP-06 | D1 tools for commanding activities; #96 record format | — | The ladder of §12.2 | One authorization per activity (§12.1) | Safety functions; identities; accepted calibration; characterized parameters |
| WP-07 | INC-8 (E5 parts); INC-13 (E6 parts) | E5 results precede E6 | WP-06 results; DD-01 isolation and start-up states | PQR v0 (E5), v1 and v2 (E6) | Evidence for PQR v3 |
| WP-08 | INC-13 (E3) | Campaign C evidence of #105, #57, #80, #81, #99 (§17.3) | DD-01 prerequisites applicable to `MISSION` | PQR v3; MV-01 activity authorization | MVP acceptance evidence |

### 6.4 Assignment increments

The default translation of work packages into Claude Code assignments is **thirteen offline
increments**, each one coherent pull request (or two where stated), plus the governance action
GOV-A. An increment groups issues that share an interface so that the interface is written once.
Each grouped issue keeps its own acceptance criteria and evidence.

| Inc. | Name | Issues (portion) | Principal deliverables | Env. | Unlocks |
|---|---|---|---|---|---|
| INC-1 | Interfaces, configuration core and build tier | #94; #95; #96; #104 (ROS build and E1 tier in CI) | V2 `billiebot_interfaces` with version constant; `billiebot_common` (resolver, schemas, identity hash, accepted-calibration and override handling); CI job that builds the workspace and runs unit tests | E1 | Everything |
| INC-2 | Simulators, mocked-integration tier and runtime identity | #102; #104 (E2 tier, SVO evidence report); #98 | `billiebot_sim` with Motor Nano and Sensor Nano simulators and fault injection; E2 harness in `billiebot_tests`; per-SVO evidence report; identity publication | E1, E2 | Driver and safety E2 evidence |
| **GOV-A** | CAD governance transition | — | `enforced_mode: phase-minus-1` under the procedure of §9.4 | — | Tier 2 edits |
| INC-3 | Base drivers and kinematics | #71, #43, #72 | Protocol and parser libraries; `motor_nano_driver`; `sensor_nano_driver`; `diff_drive` | E1, E2 | Safety core; battery; commissioning tools |
| INC-4 | Safety core | #88, #89, #73 | `safety_supervisor`, `motion_arbiter`, lease and envelopes, base status and motion-consistency faults | E1, E2 | PQR, operator, navigation, mission |
| INC-5 | Battery, faults and PQR enforcement | #44, #90, #91 | `battery_monitor`; fault classes and latching; PQR schema, resolver match, condition C6; activity-authorization check | E1, E2 | Commissioning tools; PQR v0 |
| INC-6 | Host package split, profile manifests, device rules, base commissioning tools | #97; #103 (framework, Motor Nano and Sensor Nano tools); #66 (IG-105); #82 (profile exclusions) | `bringup_jetson`, `bringup_pi`; six manifests with closures; device rules by port path and advisory lock; `sensor_tests_jetson` base tools with evidence output | E1, E2 | **D1a**; CB-1 to CB-7 |
| INC-7 | Records, readiness and time | #13, #100, #101 (offline part) | `billiebot_reporting` store, forwarder and spool; node status and start-up readiness; degraded-operation handling; clock-offset measurement and freshness checks | E1, E2 | Perception, mission outcomes, reports |
| INC-8 | Perception back-ends and perception commissioning tools | #77, #78, #79; #103 (RGB-D, lidar, thermal and audio tools with explicit capture) | `perception_rgbd`, `perception_thermal`, acoustic monitor; `sensor_tests_pi`; capture manifests | E1, E2, E4 | **D1b**; CB-8 to CB-10; data collection |
| INC-9 | Dog-state estimation and fusion | #83, #84 | `dog_state_estimator` on the Jetson; fusion, tracking, motion classification; replay cases | E1, E2, E4 | Proximity hold; mission |
| INC-10 | Operator gateway, console and supervision session | #51, #92 | `billiebot_operator` gateway and console; session and heartbeat; hold-to-run manual source | E1, E2 | Manual mode; SC-16 preliminary on the workstation |
| INC-11 | State estimation, navigation chain and routes | #74, #75, #9 | Transform ownership and localization validity; smoother and collision monitor; envelope-generated limits; map identity and validated routes; E3 navigation scenarios | E1, E2, E3 | Navigation in E3 |
| INC-12 | Dog-aware motion constraints and mission core | #11, #76, #85, #8 | Proximity hold; keep-out source; bounded recovery without reversing; request path; `mission_manager` state machine; removal of obsolete mission code | E1, E2, E3 | Missions in E3 |
| INC-13 | Mission completion, reports and simulated MV-01 | #86, #87, #93; #106 (E3 SVO-SYS-003, E1 SVO-SYS-012); #82 (closure); #104 (replay cases) | Outcomes, budgets, cancellation; observation and repositioning; daily report; the MV-01 scenario in Gazebo; complete fault-injection suite | E1–E4 | **D2 candidate**; Campaign C |

Rules for increments:

1. **One assignment at a time**, each explicitly authorized by the owner (CLAUDE.md). The table is
   the default order; the owner may authorize a different order that respects §7.
2. An increment whose pull request would be too large to review well is delivered as two pull
   requests inside the same assignment. Expected for INC-1 (interfaces and build tier; then
   configuration) and INC-8 (Jetson; then Pi).
3. Issues are not split across increments except where the table says "(portion)". #82, #103 and
   #104 span increments because their content follows the code they touch; each stays one issue
   with its own criteria.
4. No increment needs hardware. Physical verification of an issue is a later campaign activity
   recorded under the same issue.

### 6.5 Avoiding rework and discarded integration

- **New code is written in its target package from the start.** The 19-package structure of SW
  §10.3 is created incrementally: a package appears when its first node is written. No code is
  written in a package that the design removes or splits.
- **The existing workspace keeps building at every merge.** Existing nodes are left untouched until
  the increment that replaces them, then removed in that increment. Excluded interface definitions
  are removed from `billiebot_interfaces` when their last user is removed; #94 stays open until
  then.
- **Legacy packages are never part of a V2 profile.** The manifests of INC-6 list only V2 packages,
  so untouched legacy code cannot reach a target.
- **Interfaces are fixed before their users.** INC-1 defines every message of SW Appendix A. A
  later change to a message is an interface version change and is reviewed as such.

---

## 7. Dependency analysis and execution roadmap

### 7.1 Dependency model

| Type | Meaning | How it is satisfied |
|---|---|---|
| Implementation | A deliverable must exist | The named deliverable is merged. Upstream closure is not required |
| Verification | Evidence is needed before a downstream claim or activity | The named evidence record exists and is accepted where acceptance is required |
| Physical prerequisite | A physical condition or measurement must be established first | The named VO or DD-01 item is evidenced and its hold point passed (§12.2) |
| Authorization | Owner authorization or qualification | Activity authorization, accepted calibration or accepted PQR version (§12.1, §17) |
| Interface coordination | Two activities must agree a contract | The interface in `billiebot_interfaces`; no serial ordering needed |

Issue dependencies were read from the issue bodies. The consequential ones are satisfied as follows:

| Dependency in the backlog | Satisfied by (not by closure) |
|---|---|
| #65 → #64 (implementation) | The VO-10 inspection record of CA-1 |
| #45 → #64 (physical) | The VO-02 seating record of CA-1 |
| #52 → #45, #64, #65, #53 (physical), #103 (verification) | VO-01, VO-03, VO-04 records; isolation and start-up-state verification of CB-5; VO-14 and VO-15 conclusions; the Motor Nano commissioning tool at D1a |
| #69 → #43 (verification) | The production `sensor_nano_driver` publishing raw counts, deployed at D1a |
| #68 → #69 (physical) | The VO-24 **evaluation** part of CB-3 |
| #44 → #69, #68 (verification) | Accepted battery calibration (VO-23) and rail data (VO-16 to VO-21) for the threshold derivation of AN-07. #44's implementation and E1/E2 evidence do not wait |
| #98 → #45 (verification) | The firmware identity record; until then identity reports *not established*, which is the designed behaviour |
| #57 → #75, #76, #74 (implementation); #52, #65 (physical) | INC-11 and INC-12 deployed at D2; VO-06, VO-07 accepted; isolation and start-up states verified |
| #80, #81 → #77, #78, #79, #103 | INC-8 at D1b |
| #99 → #97, #98 | Manifests and identity at D1 (commissioning profiles) and D2 (operational profiles) |
| #105 → #65, #52, #69, #53 (physical); #88, #89, #90, #92 (implementation) | Campaign B records; INC-4, INC-5, INC-10 deployed at D2 |
| #106 → #105, #57, #80, #81, #99 (verification) | Their E5 and E6 evidence (§17.3). **Not** their closure: #105 keeps one E7 objective open until MV-01 |

### 7.2 Execution roadmap

Two lanes run in parallel: offline software (Claude Code assignments) and physical work (owner
activities). They meet at the deployment checkpoints. The owner's physical work in Campaign A
needs no software and starts as soon as the plan is approved and the activity is authorized.

```mermaid
flowchart TB
  P0["ICP approved (#63)"]

  subgraph SW["Offline software lane (development container, E1–E4)"]
    direction TB
    I1["INC-1 interfaces, configuration, build tier"]
    I2["INC-2 simulators, E2 tier, identity"]
    GA["GOV-A CAD mode transition<br/>(owner governance action)"]
    I3["INC-3 base drivers"]
    I4["INC-4 safety core"]
    I5["INC-5 battery, faults, PQR enforcement"]
    I6["INC-6 package split, manifests,<br/>base commissioning tools"]
    I7["INC-7 records, readiness, time"]
    I8["INC-8 perception back-ends<br/>and capture tools"]
    I9["INC-9 dog-state estimation"]
    I10["INC-10 operator console and session"]
    I11["INC-11 estimation, navigation, routes"]
    I12["INC-12 dog-aware constraints, mission core"]
    I13["INC-13 mission completion, reports,<br/>simulated MV-01 (E3)"]
    I1 --> I2 --> GA --> I3 --> I4 --> I5 --> I6 --> I7 --> I8 --> I9 --> I10 --> I11 --> I12 --> I13
  end

  subgraph PH["Physical lane (owner; each activity separately authorized)"]
    direction TB
    CA["Campaign A<br/>unpowered inspection, documentation,<br/>DD-01 design and installation"]
    CB0["CB-0 target inventory<br/>CB-1 firmware identity"]
    CBa["CB-2 to CB-7<br/>roles, battery, rails,<br/>motor safety, signs, drive"]
    CBb["CB-8 to CB-10<br/>lidar, RGB-D, thermal, audio<br/>and passive data collection"]
    CC["Campaign C<br/>integrated verification (E6)"]
    CD["Campaign D<br/>PQR v3, physical MV-01 (E7),<br/>owner disposition"]
    CA --> CB0 --> CBa --> CBb --> CC --> CD
  end

  P0 --> I1
  P0 --> CA
  I6 -->|"D1a + PQR v0"| CBa
  I8 -->|"D1b"| CBb
  CBa -->|"accepted calibration,<br/>characterized parameters"| I11
  CBb -->|"labelled data for E4"| I9
  I13 -->|"D2 + PQR v1, v2"| CC
  CC -->|"D3 + PQR v3"| CD
```

Mapping to the thirteen stages of the assignment:

| Stage | In this plan |
|---|---|
| 1 ICP approval and preparation | #63; decisions OD-01 to OD-06; equipment answers EQ-1 to EQ-6 |
| 2 CAD governance transition | GOV-A, after INC-2 (§9.3) |
| 3 Foundational offline software | INC-1, INC-2 |
| 4 Early hardware inspection and DD-01 preparation | Campaign A, in parallel with INC-1 to INC-5 |
| 5 Offline mobility and safety | INC-3, INC-4, INC-5 |
| 6 Offline perception, navigation, mission | INC-7 to INC-13 |
| 7 Commissioning tools available | INC-6 (D1a), INC-8 (D1b) |
| 8 Subsystem commissioning and characterization | Campaign B |
| 9 Accepted calibration and configuration integration | §14, continuous from CB-3 onward |
| 10 Target deployment qualification | D1 (commissioning profiles), D2 (operational profiles), CC-1 |
| 11 Integrated physical verification | Campaign C |
| 12 Restricted operational qualification | PQR v3 (CD-1) |
| 13 Physical MV-01 and MVP acceptance | CD-2, CD-3, §19 |

### 7.3 Critical path, parallel work and integration checkpoints

**Critical path to the first motor command:**
INC-1 → INC-2 → INC-3 → INC-4 → INC-5 → INC-6 (D1a) → CB-5, with Campaign A and the DD-01
hardware (CA-4) required in parallel before CB-5. The commissioning tool, the PQR enforcement and
the isolation device are all prerequisites of the first powered motor activity; none can be
skipped by using other software (§12.1).

**Critical path to MV-01:** … → INC-13 (D2) → CC-1 → CC-2 → CC-3 → PQR v3 → CD-2.

**Independent or interleavable:**

- Campaign A needs no software and no power.
- CB-0 (target inventory) and CB-1 (firmware identity) need no V2 software.
- INC-7 to INC-10 do not depend on Campaign B results; INC-11 can start on provisional values.
- Passive data collection (CB-9, CB-10) runs in the background from D1b while INC-9 to INC-13
  are developed. Naturally occurring barking cannot be scheduled, so this collection starts as
  early as possible. It is the main reason perception (INC-8) is placed before the operator and
  navigation increments.
- SC-16 (console heartbeat with the browser in the background) is first measured on the owner's
  MacBook Pro against the development container (D0) after INC-10, and confirmed on the home
  network in CC-1.

**Hardware procurement and modification dependencies:** the DD-01 devices (CA-4, after hold point
H-2); any fuse or switch replacement that VO-14 or VO-15 shows to be necessary (H-1); test
equipment per EQ-1 to EQ-6. These are the long-lead items; Campaign A is started first so that
they are known early.

**Measured parameters needed by downstream software** and the increment that consumes them: §14.3.

**Integration checkpoints:** D1a, D1b, D2, D3 (§15); the simulated MV-01 at the end of INC-13.

**High-risk integration points:**

| Risk | Why | Mitigation in the plan |
|---|---|---|
| Raspberry Pi 5 container platform | Unrecorded host system; device pass-through unevidenced | CB-0 early; Pi commissioning profile qualified at D1b before anything depends on it |
| First closed-loop motion | Harness correction may have inverted direction relative to the firmware constants; positive feedback is possible (firmware README) | VO-06 by open-loop commands only, wheels off the floor, current-limited supply (CB-5) |
| Undefined bridge input states at reset | No pull-downs; enables jumpered | DD-01 function 2 verified in CB-5 before any powered motor operation |
| Timing margins on the Jetson | All AN-08 values are conditional estimates | SC-01 measured in CC-2 and CC-3; DFR-01 and DFR-02 promotion triggers apply |
| Detector performance on Billie | No evidence exists; no target is proposed | Data collected early (CB-9); thresholds set from E4 |
| Simulated mission needs an adapter between the V2 motion chain and Gazebo | The Tier 1 simulation description is protected | Adapter in `billiebot_sim` (§9.2) |

### 7.4 Sequencing problems found and their resolution

**(a) #105 and #106 (E7 circularity).** #105 owns 17 physical pairs: 15 at E6, SVO-MOB-006 at E5
and SVO-MSN-015 at **E7**. #106 lists #105 as a verification dependency for accepting the PQR that
authorizes `MISSION`. Read as "close #105 first", this is circular, because SVO-MSN-015 (E7) can
only be evidenced during the physical mission that the PQR must authorize first.

Resolution, at activity level, with no change to either issue:

| Evidence of #105 | Collected in | Role |
|---|---|---|
| SVO-MOB-006 (E5) | CB-2 | Subsystem evidence |
| The 15 E6 objectives (§16.2) | CC-1, CC-2, CC-3 | **This is the #105 evidence that #106 step 2 depends on** |
| SVO-MSN-015 (E7) | CD-2 (MV-01 step 5), recorded under #105 | Mission-validation evidence; follows PQR v3 |

#105 therefore stays open through MV-01 and closes with it. #106's dependency on #105 is satisfied
by the E5 and E6 evidence, not by closure.

**(b) E6 evidence that needs an operational mode (a similar problem, wider than (a)).** E6 is
"the assembled robot under the operational profile" (SW §31.2). In the operational profile, motion
exists only in `MANUAL` or `MISSION`, and each requires the PQR to authorize that mode (C6). A
commissioning activity authorization does not help: it covers only commissioning-profile tools.
Yet the E6 objectives of #105, #57 and #99 that involve motion (for example SVO-SAF-004, -008,
-009, -019, SVO-MOB-010, SVO-MSN-012, SVO-NAV-004, -012, -017, SC-01, SC-06) are part of the
evidence for the PQR that authorizes `MISSION` for MV-01. A single PQR acceptance immediately
before MV-01 would again be circular.

Resolution: **progressive PQR versions**, each owner-accepted and each authorizing only what the
evidence existing at that moment supports (§17.2). PQR v1 authorizes `MANUAL` for integrated
verification; PQR v2 authorizes `MISSION` under verification conditions with Billie excluded;
PQR v3 is the restricted operational record that #106 step 2 requires before MV-01. This uses the
versioned mechanism of SW §23.9 as designed, but it reads #106 step 2 as the acceptance of the
version for MV-01 rather than of the first version that mentions `MISSION`. It is therefore put
to the owner as **OD-01** and not assumed.

**(c) VO-06 and the first closed-loop command.** VO-06 includes "negative-feedback behaviour" and
is required before any closed-loop `m` command. It is established from open-loop commands and
encoder reads alone (direction per command sign and count sign give the loop sign). The first `m`
command is a later, separately authorized step (CB-6).

**(d) VO-09 and the isolation device rating.** The isolation device must exist before the first
powered motor test, but measured motor current (VO-09) comes from such tests. The device is
selected against documented motor data (VO-13, a documentation task in CA-2) and the branch
protection rating, used first with a current-limited supply, and confirmed against VO-09 at hold
point H-4.

**(e) VO-24 and battery-powered work.** The partial-power evaluation is required before integrated
battery-powered tests that expose those conditions, and every battery power-up exposes them. The
evaluation is therefore done first, by circuit analysis and measurement on a current-limited
supply (CB-3), before the first integrated battery-powered session.

No inconsistency was found that needs a change to an issue or a design.

### 7.5 Owner hold points

| ID | Hold point | Before |
|---|---|---|
| H-1 | Review of Campaign A findings: VO-14 and VO-15 conclusions; any replacement need | Any battery-powered activity |
| H-2 | DD-01 design record accepted (after VO-10) | Procurement and installation (CA-4) |
| H-3 | DD-01 installation verified unpowered; PQR v0 accepted | First powered motor activity (CB-5) |
| H-4 | VO-06 record accepted; isolation and start-up-state verification accepted; device rating confirmed against first current data | First closed-loop command (CB-6) |
| H-5 | Battery calibration and policy thresholds accepted; drive characterization accepted | PQR v1 |
| H-6 | Protected-inventory decision for superseded launch files (§9.6) | The package split of INC-6 touches them |
| H-7 | PQR v1 accepted (`MANUAL`) | CC-2 |
| H-8 | PQR v2 accepted (`MISSION`, verification conditions) | CC-3 |
| H-9 | PQR v3 accepted (restricted operational `MISSION`) | CD-2 |
| H-10 | Owner operational validation disposition | MVP acceptance |

---

## 8. Offline implementation and verification strategy

### 8.1 Principle

Everything that does not need a physical device is implemented and verified in the development
container on the owner's MacBook Pro (D0) before the hardware is involved. The Jetson and the Pi
are deployment targets, not development machines.

### 8.2 What can be completed offline and what cannot

| Capability | Offline (E1–E4) establishes | Needs physical input |
|---|---|---|
| Interfaces, versioning, schemas, resolver, calibration and override layers | Complete | No |
| Serial protocol libraries, drivers, simulators | Logic, gating, time-outs, malformed-input handling | Boot time, record timing, role detection on the real adapters (SC-02, SC-17, VO-11) |
| Supervisor, arbiter, lease, envelopes, faults, PQR enforcement | Complete logic; every refusal path | Timing on the Jetson (SC-01) |
| Battery monitor | Validity logic, conversion arithmetic, policy sequencing | Constants and thresholds (VO-23, VO-16 to VO-21) |
| Kinematics, odometry, state estimation | Arithmetic; estimator configuration in simulation | Signs, counts, envelope, covariance (VO-06, VO-07, SC-03, SC-04) |
| Navigation chain, recovery, keep-out, routes | Logic and configuration in E3 | Lidar behaviour, localization covariance, blind regions (SC-05, SC-06, SVO-NAV-013) |
| Perception back-ends | Pipeline structure, time stamps, validity handling, model identity | Detection performance, depth validity, thermal contrast, gain (SC-07 to SC-11) |
| Dog-state estimation and fusion | Rules against synthetic and replayed data | Thresholds from labelled data |
| Mission manager, operator gateway, console, records, reports | Complete logic; simulated MV-01 | Heartbeat delivery on the real network (SC-12, SC-16) |
| Commissioning tools, profiles, manifests, identity | Tool logic, refusal without authorization, closure computation | Clean install on the targets (SC-15) |

### 8.3 Simulated end-to-end mission before integrated deployment

The E3 portion of SVO-SYS-003 (#106) is executed at the end of INC-13: the MV-01 scenario steps
that simulation can represent, run in Gazebo with the navigation stack, the mission manager, the
supervisor chain, the device simulators and scripted observation sources. It is **not** deferred
until operational qualification, it commands no hardware, and it is recorded as simulation
evidence only (SW §32.8). D2 is not declared ready before this scenario passes.

Isolation (SW §31.3), verified by test in INC-2 and re-verified in INC-13:

- The motor driver refuses a physical device path when its profile is not physical (V2-SIM-003).
- The development, CI and simulation images contain no device rules.
- Non-physical records go to a separate database; the operational store refuses them (V2-SIM-006).
- Every status and record carries its data source (`PHYSICAL`, `SIMULATED`, `MOCK`, `REPLAY`).
- Operational nodes contain no mock path; operational launch files have no `mock` argument.

### 8.4 Verification infrastructure

| Capability | Exists today | Added in |
|---|---|---|
| Static checks; CAD guard; tool suites | Yes (`guard` job) | Unchanged |
| ROS workspace build in CI | No | INC-1: a **separate** CI job in the development image. The `guard` job and the ruleset are not altered by Claude Code; making the new job a required check is an owner ruleset action |
| Unit tests (E1) in each V2 package | Partly (audio, perception, sensor tests) | From INC-1, per package |
| Mocked ROS integration (E2) against simulators | No (`billiebot_tests` is a stub) | INC-2 |
| Serial protocol simulation and fault injection | No (mocks inside nodes) | INC-2; suite completed in INC-13 |
| Transition-table tests (supervisor, mission) | No | INC-4, INC-12 |
| Gazebo simulation (E3) | Groundwork in `tools/onshape/sim` | INC-11 to INC-13 |
| Deterministic replay (E4) | No | Harness in INC-8; labelled cases in INC-9 and INC-13 (data kept outside the repository) |
| Configuration and calibration validation | `tools/calibration` | Extended by INC-1 |
| Deployment profile validation | Closure tool | INC-6 |
| Evidence capture: per-SVO report naming environment, commit and configuration identity | No | INC-2 |

The per-SVO evidence report is generated by the test tiers. It lists each SVO, the environments in
which it has passing evidence at that commit, and the SVOs without evidence. It is a CI artifact
linked from the issues, not a file maintained by hand in the repository.

### 8.5 Provisional and measured parameters (Option C+)

Precedence stays `temporary_override > accepted_calibration > nominal`. Seven kinds of value are
kept distinct and are never substituted for one another:

| Kind | Where it lives | May it enable physical motion? |
|---|---|---|
| Nominal design value | Owner file in the parameter registry (`geometry.yaml` for CAD quantities; protected) | Not by itself |
| Provisional engineering value [PRV] | Tracked nominal configuration, marked provisional in the schema (SW §26.7) | No: the dependent function stays disabled, flagged or conservative until accepted |
| Synthetic test value | Test fixtures and `billiebot_sim` only | Never; cannot reach a physical profile |
| Raw measurement | Evidence record and external raw data | No |
| Owner-accepted calibration | `hardware/calibration/accepted_calibration.yaml`, reviewed PR | Yes, as an input the PQR names |
| Temporary override | Outside the repository; expires | Only where the PQR marks the parameter override-permitted |
| Physically qualified operating limit | PQR envelope and restrictions | Yes: this is the authorization |

Algorithms and interfaces are developed and verified with provisional or synthetic values. Where a
missing physical input affects authorization, the software keeps the physical operation inhibited:
no PQR, no mode (C6); no accepted battery calibration, no operational motion (C5, V2-PWR-013); no
VO-06 qualification in the PQR, no non-zero `m` (V2-MOB-016). These refusals are themselves E2
objectives (SVO-SAF-022, -023, SVO-MOB-016, SVO-PWR-013) and are evidenced in INC-5.

### 8.6 Replay and characterization data

| Data | Use | Limits |
|---|---|---|
| Synthetic inputs | E1, E2, E3 logic | Establish logic only |
| Historical recordings with known provenance | Test design; early replay harness development | Configuration-limited; never V2 evidence (§18.6) |
| New labelled commissioning data sets (CB-9, CB-10, CC-4) | E4 thresholds and accuracy (SC-09, SC-11) | Valid for the conditions recorded |
| Operational structured records | Reports, MV-01 audit | No raw audio, image or thermal frame is stored |

E4 objectives that need representative data (for example SVO-PER-001, -016, -018, SVO-COG-003,
-005, -008) are completed **after** the collection activity that supplies the data; their issues
stay open for that evidence and are not blocked from merging their implementation. Captures are
made only in commissioning profiles, to a separate directory, with a manifest per session, and are
never committed (SW §24.10). Billie is never provoked and no distressing sound is played to her:
acoustic data are naturally occurring.

---
## 9. CAD configuration governance

### 9.1 Current state

`ebr-strict` is enforced: all 18 protected files are byte-identical to the CAD anchor. The guard
runs as the required status check `guard` on `main`. With `--base-ref`, check `GOV-01` fails on any
difference in the policy file (anchor, mode, inventory, protected fields) against the base branch.
The ruleset has **no bypass actors**, so today nobody, including the owner, can merge a pull
request whose `guard` check fails. `tools/validation/README.md` records that the governance
procedure "is not yet defined". This section defines it.

### 9.2 Which work needs protected-file changes

| Issue | Protected file concerned | Need | Assessment |
|---|---|---|---|
| #95 (resolver) | None | The resolver reads nominal owner files and generates overlays; it writes no protected file | **No change.** INC-1 runs under `ebr-strict` |
| #102 (simulation separation) | `14_full_bringup.launch.py`, `pi.launch.py`, `perception.launch.py` carry `mock` arguments | V2 operational entry points are **new** launch files in new packages, without `mock` | **No change needed** for INC-2. The legacy files are superseded, not edited (§9.6) |
| #72 (kinematics, base configuration) | `base_driver.yaml` (Tier 2) | The V2 drivers take parameters from the resolver. The file still holds dead legacy keys (`mock`, `battery_*`, a reference to a removed document). Its protected fields are `wheel_radius`, `wheel_separation`, the frame and joint names, under node key `base_bridge` | **Optional non-geometric clean-up**, allowed only in `phase-minus-1`. The node key and protected fields must stay |
| #74 (state estimation) | `billiebot.urdf.xacro`, `imu.xacro`, `description.launch.py` (Tier 2); simulation description (Tier 1) | Transform ownership is launch and node configuration. IMU orientation is an accepted-calibration value, never a xacro edit | **No change planned.** The simulation adapter between the V2 motion chain and Gazebo is written in `billiebot_sim`, not in `gazebo_sim.xacro` |
| #75, #76 (navigation chain, recovery) | `nav2_params.yaml` (Tier 2) | Add velocity smoother and collision monitor; remove the `backup` behaviour (R-3); replace hand-typed speed limits by envelope-generated limits | **Tier 2 edit required.** Non-geometric: footprint, padding, frames and the protected controller critics are untouched. This is the legitimate use of `phase-minus-1`; an overlay that leaves a nominal file loading the back-up behaviour would be worse engineering |
| #83 (perception host placement) | `perception.launch.py` | The estimator moves to the Jetson through the new host entry points | **No change needed**; superseded file (§9.6) |
| #97 (package split) | The three launch files above live in packages that are split | Removing or moving a protected file changes the inventory | **Not an ordinary Tier 2 edit** (§9.6, hold point H-6) |
| #70 (VO-28 CAD review) | Possibly Tier 1 | Only if the review finds a geometry error | CAD pipeline, new tag (§9.5); not planned |

Conclusion: generated overlays and new launch entry points avoid protected-file changes for all
of WP-01 and most of WP-02. A direct Tier 2 edit is required for the navigation chain (INC-11) and
is useful for the base configuration (INC-3).

### 9.3 Timing and scope of the transition

- `ebr-strict` is retained through INC-1 and INC-2.
- **GOV-A is planned after INC-2 and before INC-3**, as its own pull request and its own owner
  authorization. Latest possible point: before INC-11.
- GOV-A changes the mode only. It carries no implementation and no protected-file edit, so the
  first Tier 2 edit is reviewed separately, under the new mode, with `GOV-01` passing again.

### 9.4 Procedure GOV-A — transition from `ebr-strict` to `phase-minus-1`

**Why a normal pull request is not enough.** The pull request that changes `enforced_mode` fails
`GOV-01` by design. `guard` is required and no bypass exists, so the merge is blocked. The
procedure must let exactly this one change through, with the owner's explicit approval, without
weakening the guard or leaving the ruleset changed.

**Scope of the pull request (complete list; anything else fails review):**

| File | Change |
|---|---|
| `tools/validation/cad_baseline_policy.yaml` | `enforced_mode: ebr-strict` → `enforced_mode: phase-minus-1`. Nothing else: anchor, tag object, commit, approval hash, Tier 1 list, Tier 2 list and semantic specification are unchanged |
| `tools/validation/tests/test_cad_baseline_guard.py` | Only the mutation anchor of `test_policy_change_detected_against_base_ref`, which today rewrites the literal `enforced_mode: ebr-strict` and would otherwise fail once the policy no longer contains that text. The test must still prove that a mode change is detected by `GOV-01` |
| `tools/validation/README.md`, `README.md`, `CLAUDE.md` | The statements of the enforced mode, and a reference to this procedure in place of "not yet defined" |

The guard script, the CI workflow, the tags, the approval record, every protected file and both
designs are not touched.

**Steps.**

| # | Actor | Action | Evidence |
|---|---|---|---|
| 1 | Owner | Authorizes the GOV-A assignment | Recorded authorization (§12.1) |
| 2 | Claude Code | Prepares the pull request with the scope above | Diff limited to the listed files |
| 3 | Claude Code | Runs locally and attaches: (a) guard with `--base-ref origin/main` — expected **FAIL with `GOV-01` as the only failed check**, its message naming `enforced_mode` as the only differing key; (b) guard in the new enforced mode without `--base-ref` — PASS; (c) guard with `--mode ebr-strict` — PASS (proves no protected file changed); (d) the 28 guard mutation tests — pass | Command outputs in the PR |
| 4 | CI | `guard` fails on the pull request. The JSON result shows `GOV-01` only. Later steps of the job do not run after the guard step fails; (d) above and step 9 cover them | CI run |
| 5 | ChatGPT | Independent review confirms scope and evidence | Review record |
| 6 | Owner | States in the pull request that the change is approved as a CAD governance action | Owner comment |
| 7 | Owner | In the ruleset "main: CAD baseline guard required", adds one temporary bypass actor (repository administrator role, **pull requests only**) | Ruleset history |
| 8 | Owner | Merges this pull request using the bypass, then **immediately removes the bypass actor** | Merge record; rule insights show one bypass |
| 9 | Claude Code or owner | Verifies: ruleset again has no bypass actors, is active and still requires `guard`; the push run of `guard` on `main` passes in `phase-minus-1` (all steps, including mutation tests); both CAD tag identities are unchanged; the next ordinary pull request shows `GOV-01` passing | Outputs attached to the merged PR |

**Stop conditions.** Any failed check other than `GOV-01`; any file outside the scope; a `GOV-01`
message naming any key other than `enforced_mode`. In each case the pull request is not merged and
the ruleset is not touched.

**Reversal.** Returning to `ebr-strict` is the same governance action in the other direction and
uses the same procedure.

**What is preserved.** The CAD tag and anchor identities; Tier 1 byte-level protection; all Tier 2
geometric semantics (T2-BASE, T2-NAV, T2-URDF, T2-LAUNCH); the mutation tests; the required check;
the guard code. Nothing is permanently weakened or removed.

**Alternatives considered and not recommended.**

| Alternative | Why not |
|---|---|
| Disable or set the ruleset to evaluate-only during the merge | Removes the check for every change in that window, not for one pull request |
| Teach the guard to accept a mode change carrying an approval marker | Puts a permanent bypass path inside repository content that any author can write |
| Drop `--base-ref` in CI for this pull request | Changes CI enforcement inside the change it should judge |
| Obtain a green `guard` from a manually dispatched run | See §9.7; it would defeat `GOV-01` rather than account for it |

The bypass method is put to the owner as **OD-06** because only the owner can change the ruleset.

### 9.5 Changes that are not ordinary Tier 2 edits

`phase-minus-1` permits non-geometric software changes in the eight Tier 2 files. It does **not**
permit, and GOV-A does not authorize:

- any change to a Tier 1 file;
- any change to a protected semantic field: `wheel_radius`, `wheel_separation`, the odometry and
  base frames and wheel joint names; costmap `footprint`, `footprint_padding`, `robot_base_frame`,
  `global_frame`; reintroducing `robot_radius`; the `FollowPath` controller's required and
  forbidden critics; the expanded robot description for any protected argument set; the
  geometry-selecting launch arguments and the transform-publishing nodes of the protected launch files;
- any change to the policy inventory or the anchor.

Such a change is a geometry revision. It goes through the CAD-to-ROS pipeline, a new annotated
owner tag and an anchor re-point, with explicit owner approval. Measured values (wheel radius,
separation, IMU orientation, boresights) are never written into these files: they are accepted
calibration (§14). New geometry-like navigation parameters (for example collision-monitor zones)
are generated from the approved footprint and the accepted stopping data by the resolver, not
typed by hand.

### 9.6 Foreseen inventory matter at the package split (hold point H-6)

Three Tier 2 launch files (`14_full_bringup.launch.py`, `pi.launch.py`,
`perception.launch.py`) belong to packages that the design splits. The guard's check `ANC-04`
requires the protected inventory to equal the anchored approval record, so removing or moving
them is not a policy edit that GOV-A could cover: it needs a new CAD baseline approval and tag.

Recommended handling for the MVP (owner confirms at H-6, in the INC-6 assignment):

1. The three files **stay where they are**, superseded and unused, outside every V2 profile
   manifest. Under `phase-minus-1` they may receive non-geometric edits only.
2. Every V2 entry point obtains the robot description by including the protected
   `description.launch.py` (which stays in the retained `billiebot_description` package), so that
   geometry selection remains under the guard's description checks.
3. Re-homing the launch protection to the V2 entry points is recorded as an item for the **next
   CAD baseline revision** (a new tag), which the owner schedules; it is not MVP work.

### 9.7 Observation reported to the owner (not used by this plan)

The CI workflow passes `--base-ref` only on `pull_request` events. A manually dispatched run on a
branch evaluates no base reference, so it can produce a passing `guard` result that did not
evaluate `GOV-01`. Whether such a run can satisfy the required check for a pull request was not
tested (testing it would be an attempt to bypass the control). Recommended disposition: the owner
decides whether to have the workflow tightened in a future authorized CI assignment. No change is
made here.

---

## 10. DD-01 motor-safety implementation strategy

### 10.1 Functions and distinctions

DD-01 (Option A) retains the as-built hardware and leaves three functions to this plan. They are
distinct and are verified one by one; establishing one does not establish another.

| # | Function | As built (HW §19.2) | Required before |
|---|---|---|---|
| F1 | Independent motor-power isolation | Not provided: the motor branch (`#3.11A/#3.12A` → J5) has no switch or fuse | Applicable powered motor commissioning |
| F2 | Defined start-up and reset states of the bridge inputs | Not provided: no pull-downs on IN1–IN4; ENA/ENB hard-jumpered | Applicable powered motor operation |
| F3 | Qualified independent emergency stop | Not provided | Unrestricted autonomous operation |

Preserved without exception: a software stop is not isolation; the firmware watchdog is not
isolation; the master switch is not a qualified emergency stop; J5, J6 and the battery connector
are never opened or mated energized and are never a hazard response; there is no motor-power
feedback, and motor-power status is never inferred from software state.

### 10.2 Alternatives evaluated

| Alt. | Arrangement | F1 | F2 | F3 | Compatibility and effort | Residual limitations |
|---|---|---|---|---|---|---|
| A | Manually operated, direct-break, DC-rated latching switch in the **positive conductor of the motor branch**, between Block #3 and J5 (in harness H-J5), reachable by the operator | **Yes** | Partly: allows "motor power applied last, removed first"; does not define input states | **Candidate**: independent of firmware and of both computers; acts on motor power. Needs qualification | External harness part; no PCB or firmware change; low part count; simple verification | Position at power-up is procedural; operator must reach the robot; not commandable by software (none is assumed by SW §23.9) |
| B | Relay or contactor in the motor branch with a self-holding arm circuit and a stop button in the coil circuit; drops out when the battery bus is lost | **Yes** | Stronger: motor branch is open after every power-up by hardware | **Candidate** | More parts; coil behaviour over the pack voltage range; coil suppression; contact DC rating; more verification. Allows a second stop button and a future auxiliary-contact feedback | Coil and contact failure modes; vibration; higher verification effort |
| C | Solid-state high-side switch in the motor branch | Limited: typical failure is short-circuit; a body diode passes regenerated current back to the bus | No | Not suitable alone | Needs a drive and control design | Not galvanic isolation |
| D | Pull-down resistors on IN1–IN4, fitted outside the PCB (J3 harness or module input header), or at TP8–TP11 if VO-10 shows that is better | No | **Yes**, for every state in which the Nano pins are high-impedance (unpowered, reset, bootloader, enumeration, flashing) | No | Four resistors; no firmware change; values from the device datasheet and the VO-10 finding | Does not help when the Nano actively drives the inputs wrongly; that case is covered by F1 and F3 |
| E | ENA/ENB driven from spare Nano pins (D2, D4, D5, D8, D12) with pull-downs; jumpers removed | No | Yes, strongest: bridge disabled until firmware enables it | Possible stop on the enables | **Needs a firmware change**, which is not authorized (SW §12.5), and new wiring | Depends on bridge logic working; not power isolation |
| F | Firmware-independent stop switch acting on ENA/ENB | No | No | Candidate, logic-level | Jumper removal and wiring | Not isolation; depends on the bridge logic |
| G | Fuse in the motor branch; main fuse with a documented DC interrupting rating if VO-14 requires it | Protection only | — | — | One holder in the same harness as A | Protection is not a safety function of this list |
| H | New PCB revision integrating D, E and a branch switch | Yes | Yes | Yes | Design, fabrication, re-verification of the whole board | Unjustified unless A and D fail verification |

Sensor Nano input protection or power sequencing is a separate ladder item (VO-24, CB-3); the
isolation device does not address it.

### 10.3 Recommended route

**Route A + D, with the branch-fuse position of G, built as one external motor-branch harness
assembly. PCB RevA, the L298N module and the RevB firmware are retained unchanged.**

| Function | Realized by | Verified in |
|---|---|---|
| F1 isolation | Switch A in the motor-branch positive conductor | CB-5 |
| F2 start-up and reset states | Pull-downs D on IN1–IN4 **and** the operating rule "motor branch closed only after RevB is running; opened before any reset, port open, USB change, flashing or shutdown", which switch A makes possible | CB-5 |
| F3 emergency stop | The same switch A, chosen with a latching emergency-stop actuator and a documented DC rating so that it can be qualified without new hardware | CB-5, CB-7; qualification scope per OD-03 |
| Branch protection | Fuse position in the same harness; the positive lead is marked (both H-J5 leads are black today) | CA-4, H-1 |

Reasons: it satisfies IP-04; it needs no firmware change and no PCB rework; a direct mechanical
break in the positive conductor also blocks regenerated current from reaching the bus; one device
serves F1 and F3; and each function can be verified with simple measurements at existing test
points (TP1 for the motor supply, TP8–TP11 for IN1–IN4, TP2 for `+5V_LOGIC`).

**Fallbacks, with their triggers:**

| Trigger (found at) | Fallback |
|---|---|
| With A and D fitted, motor current or motion is observed in any start-up, reset or power-transition state, including motor supply present with the logic supply absent (CB-5) | B (motor branch open after every power-up by hardware) |
| No switch with a documented DC rating suitable for the documented and measured current can be obtained in a mountable form (H-2, H-4) | B with a suitably rated relay or contactor |
| VO-10 shows the installed module's input circuitry prevents pull-downs from holding a valid low level | E, which requires a separately authorized firmware change |
| A and D and their fallbacks fail verification | H (new PCB revision), by owner decision |

### 10.4 What is not yet known, and how it is decided

| Open information | Obtained by | Decision criterion | Hold point |
|---|---|---|---|
| Installed L298N module input circuitry, jumpers, diodes | VO-10 (CA-1) | Pull-down location and value: holds each input below the device's maximum low-level input voltage at the worst-case input current of the datasheet plus whatever the module adds; does not overload the Nano output | H-2 |
| Documented motor stall and rated current | VO-13 (CA-2) | Switch and fuse ratings selected against documented current; no rating is assumed here | H-2 |
| Conductor gauges and branch length | VO-15 (CA-2) | Fuse coordinates with the smallest conductor it protects | H-1, H-2 |
| Mounting position | CA-4 with a CAD check | Reachable by the operator; outside the lidar plane, the camera field and the approved footprint; added mass recorded. If the footprint or a sensor's visibility would change, it is a CAD matter (§9.5) and the position is changed instead | H-2 |
| Bridge behaviour with motor supply present and logic supply absent | CB-5 | No motor current and no motion | H-4 |
| Measured running, start and stall current | VO-09 (CB-6) | Confirms or replaces the device selected from documentation | H-4, H-5 |
| Stopping distance and time when the branch is opened at envelope speed | CB-7 | Recorded; basis of the F3 qualification record and of the PQR restrictions | H-5 |

**Switch selection requirements** (no value is invented; the design record states the actual
figures): documented DC voltage rating at or above the full-pack bus voltage with margin for
regeneration; documented DC breaking current at or above the branch fuse rating and the documented
stall current of both motors together; suitability for inductive load documented, or a recorded
margin rationale; latching actuator that needs a deliberate reset; terminals suitable for the
branch conductor.

**DD-01 design record.** Before H-2 a short design record is prepared (an authorized documentation
assignment under #65, after CA-1 and CA-2): selected parts with their documented ratings,
connection diagram, pull-down values with the calculation, mounting position with the CAD check,
verification steps, and the owner's approval of the design for each of the three functions. It is
kept in `docs/engineering_records/`. Purchase and installation follow H-2 and are performed by the
owner under their own authorization (CA-4).

### 10.5 Verification of each function

| Function | Method (finalized in the CB-5 and CB-7 procedures) | Evidence |
|---|---|---|
| F1 | With both computers and both Nanos powered: open the device; measure TP1 decay; attempt an authorized open-loop command and observe no motor current; close and observe restoration. Repeat with motors running at the authorized maximum | Voltage and current records; tool command log |
| F2 | Wheels off the floor, current-limited supply. For each state — Nano unpowered, power-up, reset by port open, manual reset, bootloader interval, USB removal and return, shutdown — with the motor branch deliberately closed: record IN1–IN4 levels and motor current | Per-state table; no current, no motion |
| F3 | Device operated while the firmware continues to receive run commands and, separately, with the serial link removed: motors stop. Stopping time and distance from envelope speed on the floor (CB-7). Documented rating against measured current. Accessibility assessed | Qualification record accepted by the owner, stating the scope for which it is qualified |

The PQR field "Electrical safety prerequisites" records each function as satisfied or not, with
its evidence reference (SW §23.9). The PQR records status; it satisfies nothing.

### 10.6 Current-limited laboratory supply

A current-limited supply in place of the LiPo is **recommended for the first powered motor work**,
if the owner has a suitable one (EQ-1).

| Aspect | Definition |
|---|---|
| Scope | CB-3 (battery-measurement points across the voltage range; partial-power evaluation); CB-5 (F1, F2, direction and sign); first part of CB-6 (first closed-loop command, counts per revolution) |
| Electrical configuration | Supply connected de-energized in place of the battery, feeding the existing switch, fuse and distribution (PC-2). Voltage within the pack range. Current limit set, per procedure, to the lowest value that permits the activity, from the idle consumption measured at the start of the session |
| Isolation | Unchanged: the motor branch is opened and closed only with switch A. Connectors are handled de-energized |
| Suitability | Supply rating must cover the computers' consumption plus the limited motor current (EQ-1); its output capacitance and limit behaviour are recorded in the evidence |
| Prerequisites | Exactly those of the activity on a battery, **except** VO-14 reliance: with the battery disconnected the battery's fault energy is absent, so the fuse's DC interrupting capability is not relied on |
| Authorization | The activity's own authorization names the supply, voltage and current limit in its monitoring and restrictions |
| Limits of the evidence | Says nothing about battery sag, endurance, fuse coordination, battery fault behaviour, or stall behaviour at battery source impedance. SC-03 and VO-09 results on the supply are preliminary; the accepted figures are taken on the battery |

A current-limited supply is **not** an exemption from the isolation rule, from VO-01 to VO-04,
from F1 and F2, or from activity authorization. A supply in current limit can still turn a motor.

---

## 11. Physical commissioning campaigns

### 11.1 Principles

- Four campaigns (IP-05). A campaign is a grouping of compatible activities; **each activity keeps
  its own authorization gate** (§12.1). Completing a campaign authorizes nothing.
- Activities are grouped by physical configuration, power source, deployment profile and
  equipment, so that the robot is opened, re-cabled, deployed to and instrumented as few times as
  possible.
- Activities with different safety prerequisites are not merged for convenience.
- Billie is never in the operating area during any activity with the motor branch closed, until a
  PQR version states otherwise (R-7). Activities with the motor branch open and verified open may
  take place with her present.

### 11.2 Physical configurations

| ID | Configuration | Motor supply | Typical use |
|---|---|---|---|
| PC-0 | De-energized safe state: master switch open, then battery disconnected, capacitors discharged, wheels stationary | Absent | Inspection, continuity, modification |
| PC-1 | USB only: battery disconnected; one Nano powered from a host USB port | Absent | Firmware identity work |
| PC-2 | Current-limited laboratory supply in place of the battery | Per activity, through switch A | First powered motor work; battery-measurement sweep |
| PC-3 | Battery; **motor branch open** (switch A open and verified at TP1; before A is installed: J5 opened in PC-0, an existing configuration under HW §19.2) | Absent | Target, sensor and power work; all passive data collection |
| PC-4 | Battery or supply; motor branch closed; **wheels off the floor**, robot secured | Present | Direction, sign, counts, tracking |
| PC-5 | Battery; on the floor in a cleared area; Billie excluded; operator within reach of switch A | Present | Stopping, odometry, manual and autonomous verification |
| PC-6 | Battery; home routes under PQR v3 restrictions | Present | MV-01 |

### 11.3 Campaign overview

| Campaign | Purpose | Activities | Software needed | Authorization form |
|---|---|---|---|---|
| **A** — Electrical inspection and safety preparation | Know the as-built hardware; settle and install DD-01 | CA-1 PCB, harness and module inspection · CA-2 distribution inspection and component documentation · CA-3 sensor, mounting and USB inspection · CA-4 DD-01 design record, procurement, installation, unpowered verification | None | Activity authorization record |
| **B** — Subsystem bring-up and characterization (E5) | Identify, verify, calibrate and characterize each subsystem | CB-0 target inventory · CB-1 Motor Nano firmware identity · CB-2 device roles and boot timing · CB-3 Sensor Nano: battery measurement, partial power, record timing, IMU orientation · CB-4 rails and loads, motors isolated · CB-5 motor-safety verification, direction and sign · CB-6 counts per revolution and drive characterization off the floor · CB-7 drive characterization on the floor · CB-8 lidar and low-obstacle geometry · CB-9 RGB-D characterization and image data · CB-10 thermal and acoustic characterization and audio data | CB-0, CB-1: none. CB-2 to CB-7: D1a. CB-8 to CB-10: D1b | Activity authorization record; for device-commanding work also a PQR v0 activity entry |
| **C** — Integrated robot verification (E6) | Evidence integrated behaviour under the operational profile | CC-1 deployment qualification and static integrated checks · CC-2 manual-mode verification and supervised mapping · CC-3 autonomous verification, Billie excluded · CC-4 stationary observation session · CC-5 evidence review and PQR v3 proposal | D2 | PQR v0 (CC-1, CC-4), v1 (CC-2), v2 (CC-3), plus an activity authorization record each |
| **D** — Restricted operational mission validation (E7) | Qualify and validate | CD-1 prerequisite review and PQR v3 acceptance · CD-2 physical MV-01 · CD-3 review and owner disposition | D3 | PQR v3 and the MV-01 authorization |

### 11.4 Consolidation of sessions

| Session | Configuration | Activities combined | Why they combine |
|---|---|---|---|
| S-1 Open robot, unpowered | PC-0 | CA-1, CA-2, CA-3 | One disassembly; continuity meter and camera only |
| S-2 Modification | PC-0 | CA-4 installation and unpowered checks | Same access as S-1 if the parts are available; otherwise a second opening is accepted rather than delaying S-1 |
| S-3 First power, no motors | PC-1, PC-2 | CB-0, CB-1; then, at D1a, CB-2 and CB-3 | No motor supply and no battery; firmware flashed at most once; the partial-power evaluation precedes every battery session |
| S-4 Supply bench session, motors | PC-2, PC-4 | CB-5, start of CB-6 | Same supply set-up as S-3; reference meter and current measurement stay connected |
| S-5 Battery, off the floor | PC-3, PC-4 | CB-4, rest of CB-6 | Rail instrumentation shared between static and running loads |
| S-6 Battery, on the floor | PC-5 | CB-7 | Measured course laid out once |
| S-7 Sensors | PC-3 | CB-8, CB-9, CB-10; continues unattended as passive collection | Motor branch open; Billie may be present |
| S-8 to S-10 | PC-3, PC-5 | CC-1; CC-2; CC-3 with CC-4 | One D2 deployment; PQR versions advance between sessions |
| S-11 | PC-6 | CD-2 | One D3 release |

Firmware is flashed at most once (CB-1, only if OD-04 selects it). Targets receive four planned
deployments (D1a, D1b, D2, D3); corrective deployments are permitted when a defect requires one
(§15.2).

---

## 12. Physical procedures and activity gates

### 12.1 Authorization process

Eight events are distinct. None implies another.

| # | Event | Record | Who |
|---|---|---|---|
| 1 | Approval of the ICP | Owner approval on #63 | Owner |
| 2 | Authorization of a physical inspection | Activity authorization record (AAR) | Owner |
| 3 | Authorization of an electrical or hardware modification | AAR referring to the accepted design record | Owner |
| 4 | Authorization of a commissioning activity | AAR | Owner |
| 5 | Authorization to issue specified device commands | An activity entry in the PQR (SW §23.10 fields), accepted by pull request; the tool refuses to run without it | Owner |
| 6 | Acceptance of characterization results | Owner acceptance on the evidence record; for parameters, the accepted-calibration pull request (§14) | Owner |
| 7 | Acceptance of a PQR version | Owner-accepted pull request changing `hardware/calibration/physical_qualification.yaml` | Owner |
| 8 | Operational mode authorization | The accepted PQR version's mode fields, enforced by the supervisor (C6) | Owner, through 7 |

**Activity authorization record (AAR).** One short record per activity or per session of
compatible activities, written as an owner comment on the governing issue (no new tracker). The
procedure supplies everything except the owner's decision.

| Field | Content |
|---|---|
| Activity and procedure | Activity ID (for example CB-5) and the procedure file and revision |
| Hardware and software configuration | Physical configuration (PC-n); commit or tag and deployment profile; firmware identity or *not established*; calibration and PQR version in force |
| Devices and commands | Devices accessed; for commanding work, the PQR activity entry and its permitted commands (a subset of `m`, `e`, `r`, `b`, `o`, `u`) |
| Preconditions | The ladder rows of §12.2 that apply, each with its evidence reference |
| Operating limits | Command magnitude and duration; supply voltage and current limit; speed |
| Physical restrictions | Wheels off the floor or cleared area; Billie's location; operator position |
| Validity | Date or session; ends on completion, on any abort, or on any configuration change |
| Owner approval | Name and date |
| Evidence required | The evidence records the activity must produce |

**Rules.**

- Generic pin commands (`a`, `c`, `d`, `p`, `w`, `x`) are issued by no software in any profile and
  appear in no authorization (SW §23.10).
- Raw PWM (`o`) and gain (`u`) commands exist only in the Motor Nano commissioning tool and only
  for an activity whose PQR entry lists them.
- **A missing tool is not a licence.** Until the commissioning tools exist (D1a), no activity that
  commands a device takes place. Legacy nodes, serial terminals and ad-hoc scripts are not used to
  command the Motor Nano. Unpowered inspection (Campaign A), read-only host inventory (CB-0) and
  firmware identity work with the motor supply absent (CB-1) are the only physical activities that
  precede D1a.
- Operational and commissioning profiles are never run together; the advisory device lock enforces
  it (V2-DEP-008).
- An activity authorization grants no operational mode and satisfies no DD-01 prerequisite.

### 12.2 Physical safety prerequisite ladder

Each row gates the activities named. No prerequisite is deferred beyond the first activity that
needs it.

| # | Prerequisite | Source | Established by | Gates |
|---|---|---|---|---|
| L-1 | Motor Nano correctly seated | VO-02 | CA-1 | First power-up of the stack: CB-1 and everything after |
| L-2 | PCB inspected; H-J3, corrected H-J4, H-J5, H-J6 continuity; H-J1/H-J2 polarity | VO-03, VO-04 | CA-1 | Any powered motor test: CB-5 onward |
| L-3 | Distribution wiring continuity, terminals, routing | VO-05 | CA-2 | Integrated power-up: CB-0 onward |
| L-4 | Main fuse suitability conclusion (DC voltage, DC interrupting capability, time-current, holder, coordination) | VO-14; HW §19.4 | CA-2, hold point H-1 | **Any battery-powered activity, including bench work**: PC-3, PC-4 on battery, PC-5, PC-6. Not relied on in PC-1 and PC-2 |
| L-5 | Master switch, terminal strips and conductors suitable | VO-15 | CA-2, H-1 | Activities relying on them: all battery-powered activities |
| L-6 | Motor supply electrically isolated during any unverified start-up, reset, bootloader, USB enumeration or firmware installation | Motor power isolation rule; HW §19.1 | PC-1, or the motor branch open in PC-2 or PC-3 and verified at TP1 | CB-0 to CB-4, CB-8 to CB-10, CC-1, CC-4 and every flashing or deployment step |
| L-7 | Installed firmware identity established | VO-01 | CB-1 | Any powered motor test: CB-5 onward |
| L-8 | Sensor Nano partial-power behaviour evaluated | VO-24 (evaluation) | CB-3 step 1, on the supply or on the Sensor Nano assembly alone | **Every integrated battery-powered session** (PC-3 to PC-6 on battery): each one exposes these conditions at power-up. CB-0 to CB-3 therefore run in PC-1, PC-2 or on the computers' own adapters until the evaluation is accepted |
| L-9 | Sensor Nano sequencing or protection arrangement justified | VO-24 (arrangement) | CB-3, owner acceptance | Relying on the measurement in those conditions: battery policy, PQR v1 |
| L-10 | Independent motor-power isolation installed and verified (F1) | DD-01; VO-29 | CA-4 (unpowered), CB-5 (powered) | Applicable powered motor commissioning: closing the motor branch in CB-5 requires the installed device; CB-6 onward requires the verified function |
| L-11 | Defined start-up and reset states verified (F2) | DD-01; VO-29 | CB-5 | Applicable powered motor operation: CB-6 onward |
| L-12 | `+5V_LOGIC` measured at TP2 | VO-19 | CB-2 (first measurement, motor branch open), repeated in CB-4 (load scenarios) and CB-6 (running) | Powered motor operation: CB-5 onward |
| L-13 | Wheel identity, direction, encoder identity and sign, negative feedback, with the corrected harness | VO-06; DD-01 | CB-5, accepted at H-4 and recorded in the PQR | **Any closed-loop `m` command**: CB-6 onward. Enforced in software (V2-MOB-016) |
| L-14 | Motor current, bridge voltage drop and temperature | VO-09 | CB-6 | Sustained motor operation: CB-7, Campaign C |
| L-15 | Counts per revolution accepted | VO-07 | CB-6 | Odometry use: CB-7 (SC-04), Campaign C |
| L-16 | Battery calibration accepted; battery policy thresholds accepted | VO-22, VO-23; VO-16 to VO-21 through AN-07 (#44) | CB-3, CB-4, CB-6, H-5 | Battery protection reliance and any operational motion (C5; V2-PWR-013): PQR v1 |
| L-17 | Emergency stop qualified (F3) | DD-01; VO-29 | CB-5, CB-7, owner acceptance | **Unrestricted autonomous operation.** No PQR version of the MVP grants that. Scope within the MVP: OD-03 |

The battery connector, J5 and J6 are handled only in PC-0. The master switch de-energizes
everything and is not presented as an emergency stop.

### 12.3 Content common to every procedure

Each activity below is a **procedure framework**. The executable procedure (exact tool invocation,
instrument settings, data sheet) is completed by the assignment named in "Finalized by", once the
tool exists or the physical finding is known. No command or instrument setting is invented here.
Procedures are reusable files in `docs/procedures/` (§18.4).

Every executable procedure contains these parts: objective; identifiers served; hardware
configuration; software and firmware configuration; equipment; set-up; entry conditions; safety
prerequisites (ladder rows); authorization; method; expected observations and data; acceptance
criteria or the approved method to derive them; abort conditions; safe termination and
restoration; evidence to retain; result disposition.

**Common abort conditions (all powered activities):** any wheel motion that was not commanded;
smoke, smell or unexpected heat; the supply entering current limit unexpectedly; a fault report
stating that software cannot stop the robot (`FLT-BASE-UNCMD`); loss of communication with the
tool during motion; Billie or a person entering the area during a motion activity; any
observation the procedure does not predict.

**Common operator response and safe termination:** command zero or stop from the tool or console;
**open motor-branch switch A**; if anything still requires it, open the master switch (this
removes all power and is not an emergency-stop function); wait for discharge; establish PC-0
before touching any connector. Connectors are never the response.

**Common result disposition:** pass, fail or inconclusive, recorded per identifier (§18.3). A fail
or an abort ends the authorization; the finding is recorded on the governing issue and the
corrective route is decided by the owner. Parameters go through §14.

### 12.4 Campaign A procedures

**CA-1 — PCB, harness and bridge-module inspection** (#64)
- *Objective:* establish the as-built motor electronics. *Identifiers:* VO-02, VO-03, VO-04, VO-08, VO-10; firmware README checks 1, 3, 4, 5.
- *Configuration:* PC-0. No software. *Equipment:* continuity meter, camera, KiCad netlist and schematic of PCB RevA.
- *Method:* board identity from silkscreen; Nano seating in J7/J8 against "USB ^ JETSON"; continuity of H-J3 (IN1–IN4), corrected H-J4 against the **copper** mapping (J4.1 OUT3, J4.2 OUT2, J4.3 OUT4, J4.4 OUT1), H-J5, H-J6; pin-to-pin H-J1/H-J2 including encoder supply polarity; suppression capacitors; module compared with the MDU-1049 reference (input pull-downs, input series parts, diodes, ENA/ENB jumpers fitted, 5V_Enable jumper removed), with photographs and resistance from each input to ground.
- *Acceptance:* each mapping equals the netlist; deviations recorded as findings. No rework is authorized here.
- *Evidence:* inspection record with photographs and the continuity table. *Finalized by:* DD-01 preparation assignment (data sheet only; no tool dependency).

**CA-2 — Distribution inspection and component documentation** (#53, #67, #68)
- *Objective:* suitability conclusions for protection and distribution; documented motor and converter data. *Identifiers:* VO-05, VO-14, VO-15; documentation parts of VO-13, VO-17, VO-18.
- *Configuration:* PC-0. *Equipment:* continuity meter, camera, torque or tightness check as the terminals require; manufacturers' documentation.
- *Method:* continuity and tightness of Blocks #1–#3, fuse holder and switch wiring; identify fuse, holder and switch by marking and obtain their documentation; compare DC voltage rating, DC interrupting capability, time-current characteristic and conductor gauges (including the 18 AWG jumpers) with the S4 and S7 scenario currents of HW §6; motor data for SKU-GS20179-04; Jetson carrier input range and polarity from NVIDIA documentation; GeeekPi model and ratings.
- *Acceptance:* a recorded conclusion per component: suitable, unsuitable, or not established. The owner-reported 250 VDC rating and the "120C" figure establish neither interrupting capability nor prospective current. "Not established" is treated as unsuitable for reliance.
- *Disposition:* hold point **H-1**. An unsuitable or undocumented fuse or switch is replaced by a documented part (controlled hardware change, own authorization) before any battery-powered activity.
- *Finalized by:* DD-01 preparation assignment.

**CA-3 — Sensor, mounting and USB inspection** (#70, #66)
- *Identifiers:* VO-25 (physical orientation observed), VO-27, VO-28 (inputs to the CAD review), VO-11 (physical port allocation), VO-12 (cable identification).
- *Configuration:* PC-0. *Method:* photograph and record the IMU board orientation against the CAD `imu_link` axes; ReSpeaker variant and presence of the XIAO; Sensor Nano stack location, unmodelled masses, antenna clearance; which device is cabled to which Jetson port; OAK-D cable type and length.
- *Acceptance:* records complete. VO-25 and VO-11 are completed with powered checks in CB-3 and CB-2. A geometry discrepancy is reported for an authorized CAD review, not corrected.

**CA-4 — DD-01 design record, procurement, installation and unpowered verification** (#65)
- *Entry:* CA-1 and CA-2 records; OD-02 and OD-03 decided; design record accepted (**H-2**).
- *Configuration:* PC-0. *Equipment:* as the design record states; continuity and resistance meter.
- *Method:* install the motor-branch harness assembly (switch, fuse position, marked positive lead) between Block #3 and J5; fit the pull-downs; verify continuity through the closed switch, open-circuit through the open switch, resistance from each IN line to ground equal to the designed value, no short between motor supply and logic; verify the mounting position against the CAD check.
- *Acceptance:* every unpowered check equals the design record. *Disposition:* hold point **H-3**. The powered verification of F1 and F2 is CB-5.
- *Finalized by:* the DD-01 design record.

### 12.5 Campaign B procedures

**CB-0 — Target host inventory (read-only)** (#99, #97)
- *Objective:* record what is installed on the Jetson and the Pi so that the manifests are written against facts. *Identifiers:* inputs to SC-15, SVO-DEP-011; SC-14 (Jetson time across power cycles) may be recorded here.
- *Configuration:* the computers' own mains adapters, or PC-2; on battery (PC-3) only after ladder rows L-4, L-5 and L-8. Motor branch open (L-6). No V2 software; read-only shell access by the owner. Nothing is installed or changed.
- *Data:* operating system and versions, JetPack, container runtime and images, ROS installation, Python, key libraries, storage and memory, clock state after a power cycle.
- *Acceptance:* record complete; deviations from SW §28.2 listed for INC-6. *Finalized by:* a short checklist with INC-1.

**CB-1 — Motor Nano firmware identity** (#45)
- *Objective:* a known, recorded firmware on the Motor Nano. *Identifier:* VO-01.
- *Configuration:* PC-1 preferred (motor supply physically absent); ladder L-1, L-6. *Equipment:* host with the pinned Arduino toolchain.
- *Method (per OD-04):* (a) read back the flash and compare with a build of a recorded RevB commit made with a recorded toolchain; or (b) controlled installation of RevB built from a recorded commit, with the toolchain version, the image hash and the date recorded. Sensor Nano firmware identity is recorded the same way if the owner authorizes it; otherwise it stays *not established*.
- *Acceptance:* identity recorded as source commit, toolchain and image hash; or recorded as unestablishable with the owner's disposition. RevA firmware is never installed on PCB RevA.
- *Authorization:* flashing is its own explicit authorization. *Evidence:* deployment record consumed by runtime identity (#98) and the PQR firmware field (#91).
- *Finalized by:* assignment preparing CB-1 (pins the toolchain; establishes whether a reproducible build is practical).

**CB-2 — Device roles, boot timing and USB suitability** (#66, #45, #105)
- *Identifiers:* VO-11, VO-12; VO-19 (first measurement); SC-02; SVO-MOB-006 (E5), SVO-MOB-007 (E5), SVO-DEP-010 (E5).
- *Configuration:* PC-2, or PC-3 once L-4, L-5 and L-8 are met; motor branch open; Jetson commissioning profile (D1a); PQR v0 entry permitting `b`, `e`, `r` only (no motion command). Ladder L-1, L-3, L-6.
- *Method:* record the identification strings of both CH340 adapters and their port paths; role names across ten restarts and reconnections; exchange the two Nano cables in PC-0 and confirm a role-mismatch fault and no motor command; measure reset-to-ready time over repeated port opens; confirm a single open per driver lifetime and no command before boot wait and role check; OAK-D enumeration speed and stability on its port; `+5V_LOGIC` at TP2 with the Motor Nano powered from its Jetson port.
- *Acceptance:* the SW §32.4 criteria of the three SVOs; `P-MOB-09` accepted or revised from the SC-02 distribution. *Finalized by:* INC-6.

**CB-3 — Sensor Nano: battery measurement, partial power, record timing, IMU orientation** (#69, #70)
- *Identifiers:* VO-22, VO-23, VO-24, SC-17; VO-25 (powered confirmation).
- *Configuration:* PC-2 preferred (voltage set across the operating range), motor branch open; Jetson commissioning profile with the production `sensor_nano_driver` reporting raw counts. *Equipment:* reference meter (EQ-2), supply (EQ-1).
- *Method:* (1) **VO-24 first**: circuit analysis of the divider into an unpowered input, then measurement of the A0 node and input current for start-up, shutdown, USB loss and return, and port power cycling; propose a sequencing or protection arrangement. (2) VO-22: ground offsets between the measurement points under load. (3) VO-23: raw counts against the reference meter at several voltages across the range, with the Nano rail measured; derive divider ratio and conversion reference with uncertainty. (4) SC-17: `B`-record inter-arrival and gap distribution, including IMU re-initialization pauses. (5) VO-25: gravity vector in several static attitudes against the CA-3 observation.
- *Acceptance:* accuracy is assessed against the AN-06 estimate; the accepted figure is the owner's decision on the data (SW §32.6). No threshold is set here. The historical values (5.7012; 4.650 V rail; 4.573 V inferred reference; +0.187 V mean error; the hypothetical +15.1 % nominal-constant bias; UT-BAT-02 as a propagation test only; UT-BAT-02B failed) are planning inputs and expected magnitudes, not calibration.
- *Disposition:* accepted calibration record for the battery constants and, if accepted, IMU orientation (§14); VO-24 arrangement accepted by the owner; `P-PWR-03`, `P-PWR-09` accepted or revised. *Finalized by:* INC-6.

**CB-4 — Rails and loads with motors isolated** (#68)
- *Identifiers:* VO-16, VO-17, VO-18, VO-19, VO-20 (non-motion scenarios).
- *Configuration:* PC-3 on battery; ladder L-3 to L-6, L-8. Commissioning profile to place the computers in defined load scenarios. *Equipment:* meter, current measurement (EQ-4).
- *Method:* voltage at each distribution point, at the Jetson and GeeekPi inputs and at TP2 per scenario of HW §6; battery-side current per scenario.
- *Acceptance:* values recorded against documented input ranges; the TP2 value replaces the illustrative estimate as evidence. Thresholds are derived in #44 by AN-07, not here. *Finalized by:* INC-6.

**CB-5 — Motor-safety verification, direction and encoder sign** (#65, #52)
- *Identifiers:* VO-29 (F1, F2; first part of F3), VO-06.
- *Entry:* H-3 passed; ladder L-1, L-2, L-7, L-10 (installed), L-12; PQR v0 entry permitting `o`, `e`, `r`, `b` with a low PWM limit and short burst length stated in the entry. **No `m` command.**
- *Configuration:* PC-2 preferred, then PC-4; wheels off the floor; robot secured; Billie not in the room. Jetson commissioning profile, Motor Nano tool. *Equipment:* supply, meter, current measurement, and an oscilloscope or logic analyser for input states if available (EQ-3).
- *Method:* (1) F2 per §10.5, before any command. (2) F1 per §10.5. (3) One wheel at a time, lowest effective PWM, short bursts: which physical wheel turns for each channel; direction for each command sign; which encoder counts and with what sign; from these, whether the loop sign gives negative feedback. (4) F3 first part: open the switch during an open-loop run.
- *Acceptance:* F1 and F2 as §10.5; VO-06 complete for both wheels and both signs. A result showing positive feedback is a **finding**, not something to correct on the spot: signs and direction constants are not edited to make it pass; the correction route (accepted calibration of signs, harness, or an authorized firmware change) is the owner's decision.
- *Disposition:* hold point **H-4**: VO-06 record accepted, signs entered as accepted calibration, PQR updated with the direction and sign qualification and with F1 and F2 status. *Finalized by:* INC-6 and the DD-01 design record.

**CB-6 — Counts per revolution and drive characterization off the floor** (#52, #67, #68)
- *Identifiers:* VO-07; VO-09; VO-13 (measured confirmation); SC-03 (tracking part); VO-19 (running); VO-16, VO-20 (motion scenarios); VO-21 (bench discharge run).
- *Entry:* H-4 passed; ladder L-11, L-13; PQR entry now permitting `m` within a stated speed and duration, and `u` only if gain work is authorized.
- *Configuration:* PC-4; supply for the first closed-loop command, then battery.
- *Method:* first closed-loop command at the lowest speed with the current limit set; counts over a counted number of wheel revolutions in both directions; running and start current, bridge voltage drop and module temperature against time; stall current by the method the procedure defines within the bridge's documented limits; step responses across the speed range at several supply voltages; on the battery, a discharge run in a representative load scenario for a first endurance figure.
- *Acceptance:* counts per revolution with repeatability stated; no accepted value is assumed to be 2000. Current and temperature against the documented ratings of VO-13 and the bridge. `P-MOB-10` to `-14` assessed provisionally (final in CB-7). Device selection of §10 confirmed or replaced.
- *Disposition:* accepted calibration for counts per revolution. *Finalized by:* INC-6.

**CB-7 — Drive characterization on the floor** (#67, #65)
- *Identifiers:* SC-03 (capability under load; stopping distance and time), SC-04; F3 stopping data.
- *Entry:* ladder L-14, L-15; PQR entry for closed-loop motion on the floor within the provisional envelope.
- *Configuration:* PC-5; commissioning profile; measured course on each floor surface of the home.
- *Method:* straight runs and in-place rotations at envelope speeds; stop by zero command, by stopping commands (firmware auto-stop), and by opening switch A; distance and time for each; odometry against the measured course.
- *Acceptance:* data recorded; `P-MOB-10` to `-14`, `P-MOB-17`, `P-SAF-04`, `-06`, `P-NAV-08` accepted or revised by the owner on the data. No limit is invented here.
- *Disposition:* hold point **H-5** together with CB-3 and CB-4. *Finalized by:* INC-6.

**CB-8 — Lidar and low-obstacle geometry** (#57)
- *Identifiers:* SC-05; SVO-NAV-013 (E5 confirmation).
- *Configuration:* PC-3; Jetson commissioning profile (D1b); robot stationary.
- *Method:* scan rate and latency; minimum-range behaviour; objects of known height at known positions to confirm the AN-11 blind regions, including the height at which the lidar plane is intersected.
- *Acceptance:* AN-11 values within measurement tolerance. No protection criterion exists and none is claimed. `P-NAV-04` accepted or revised. *Finalized by:* INC-8.

**CB-9 — RGB-D characterization and image data** (#80)
- *Identifiers:* SC-07, SC-08, SC-09; SVO-PER-001, -002, -005, -007, -008 (E5).
- *Configuration:* PC-3 (motor branch verified open, so Billie may be present); Jetson commissioning profile with explicit capture.
- *Method:* model identity against the manifest; capture-to-publication latency and stamp behaviour; field of view and crop; axis signs with a displaced target; depth validity and noise on a furred, dog-sized surrogate from 0.5 to 4 m; device removal; labelled image sequences of Billie in ordinary household situations.
- *Acceptance:* SVO criteria of SW §32.4; the AN-13 model accepted or revised. **No detection target exists yet**: it is set after the first labelled data set (SW §32.6).
- *Evidence:* capture manifests; data outside the repository. *Finalized by:* INC-8.

**CB-10 — Thermal and acoustic characterization and audio data** (#81, #70)
- *Identifiers:* SC-10, SC-11; SVO-PER-010, -022, -023, SVO-COG-005 (E5); VO-26.
- *Configuration:* PC-3; Pi commissioning profile.
- *Method:* I²C bus loading and read reliability; thermal validity states; contrast of Billie against typical backgrounds by range; thermal-to-colour boresight with a warm target; microphone policy read-back; a clipping-free gain; channel content; labelled audio of **naturally occurring** barking and household sounds.
- *Acceptance:* SVO criteria; `P-THM-02` to `-06`, `P-AUD-02` to `-08` accepted or revised from the data. Billie is not provoked and no sound is played to her. *Finalized by:* INC-8.

### 12.6 Campaign C procedures

**CC-1 — Deployment qualification and static integrated checks** (#99, #101, #105, #92)
- *Identifiers:* SC-15, SC-13 (static), SC-12, SC-14, SC-16 (confirmation); SVO-DEP-004, -011, SVO-SYS-011, SVO-OPS-011 (static part), SVO-OPS-006, SVO-OPS-001, SVO-HMI-001, SVO-IF-004, SVO-PWR-011, and the rows of SVO-OPS-003 that need no motion (all E6).
- *Configuration:* PC-3; operational profiles (D2); PQR v0 (no mode authorized; the supervisor must report that).
- *Method:* clean-environment install, build and launch of each target profile; identity complete; twenty cold starts ending in `MONITORING` with no lease and no non-zero `m`; external network disconnected; clock offset and latency over the home Wi-Fi; heartbeat with the console in the background; per-process resources; rates against the interface register; ordered shutdown.
- *Acceptance:* SW §32.4 criteria. *Finalized by:* INC-13.

**CC-2 — Manual-mode verification and supervised mapping** (#105, #57, #99, #9)
- *Entry:* H-5 and **H-7** (PQR v1). *Identifiers:* SVO-SYS-009, SVO-SAF-004, -008, -009, -012, -019, SVO-MOB-010, -014, SVO-NAV-001 (E6); SC-01 (manual load).
- *Configuration:* PC-4 first, then PC-5; operational profile; Billie excluded.
- *Method:* hold-to-run manual motion; time from each triggering event (supervisor stopped, arbiter stopped, software stop, heartbeat stopped, command stale) to zero on the serial line and to wheel cessation, per layer; wheel turned by hand while inhibited to confirm the uncommanded-motion fault and its text; stalled-wheel detection; map the home with the manual source and confirm the navigation source is refused in mapping mode.
- *Acceptance:* SW §32.4 criteria, with the AN-08 conditional estimates confirmed or revised from the measured jitter. *Output:* the home map with identity; candidate routes for validation (#9).

**CC-3 — Autonomous verification, Billie excluded** (#57, #105, #99, #68)
- *Entry:* **H-8** (PQR v2). *Identifiers:* SVO-NAV-004, -012, -017, SVO-SYS-001, SVO-MSN-012, SVO-OPS-003 (motion rows), SVO-OPS-011 (under load), SVO-NAV-013 (E6 confirmation) (E6); SC-01 (navigation load), SC-06, SC-13 (under load); VO-20 (mission scenarios), VO-21 (confirmation).
- *Configuration:* PC-5 on the mapped routes; operational profile.
- *Method:* localization validity including after displacement; scan stopped; obstacle in the stop zone; cancellation from each state; degraded-operation rows by fault injection on the robot; restrictions R-1 to R-7 present and effective; route validation; consumption and endurance on a representative mission.
- *Acceptance:* SW §32.4 criteria; `P-NAV-03` accepted or revised.

**CC-4 — Stationary observation session** (#80)
- *Identifiers:* SVO-COG-008, SVO-COG-016 (E6).
- *Configuration:* PC-3, robot localized and stationary, **motor branch open and verified**; Billie present in ordinary activity; operational profile in `MONITORING`.
- *Method:* labelled intervals of moving and stationary behaviour by the owner's annotation; map-position validity under each stated condition.
- *Acceptance:* agreement rate set with the labelled data (SW §32.6); binary validity criteria.

**CC-5 — Evidence review and PQR v3 proposal** (#106 step 1)
- Each prerequisite the proposed PQR relies on is checked against its evidence in its own issue (§17.3); the proposed envelope and restrictions are derived from CB-7, CC-2 and CC-3 data; the D3 release is tagged and its configuration identity entered in the proposal.

### 12.7 Campaign D procedures

**CD-1 — Prerequisite review and PQR v3 acceptance** (#106 steps 1 and 2): hold point **H-9**. The record is accepted **before** physical MV-01, with firmware, hardware and configuration identities matching the D3 system and each element citing its evidence.

**CD-2 — Physical MV-01** (#106 step 3; #105)
- *Identifiers:* SVO-SYS-003 (E6, E7), SVO-SYS-007, SVO-MSN-004, SVO-MSN-005 (E7); SVO-MSN-015 (E7, recorded under #105).
- *Configuration:* PC-6; D3 release; PQR v3; MV-01 authorization; owner nearby throughout; arrangement for Billie per §17.5.
- *Method:* the thirteen steps of SW §32.6 with their pass criteria; the owner's annotated timeline as independent reference; the tolerance for step 12 is fixed before the run.
- *Abort:* the common conditions, and any departure from the PQR restrictions.

**CD-3 — Review and owner disposition** (#106 step 4): hold point **H-10** (§17.4).

---
## 13. VO and SC allocation

All 29 hardware verification obligations (HW Appendix A) and all 17 software characterization
obligations (SW §36.5) are allocated. Definitions are the approved ones and are abbreviated here.
"Required before" repeats the approved condition and names the plan gate that preserves it.
Ownership is unchanged from the issues. This table allocates; it carries no status.

### 13.1 Hardware verification obligations

| ID | Objective (abbreviated) | Issue | Activity | Prerequisites | Required before → gate in this plan | Evidence | Downstream input |
|---|---|---|---|---|---|---|---|
| VO-01 | Installed Motor Nano firmware build | #45 | CB-1 | L-1, L-6 | Any powered motor test → L-7, before CB-5 | Firmware identity record | Runtime identity (#98); PQR firmware field |
| VO-02 | Motor Nano seating in J7/J8 | #64 | CA-1 | PC-0 | First power-up of the stack → L-1, before CB-1 | Inspection record | — |
| VO-03 | PCB inspection; continuity of H-J3, corrected H-J4, H-J5, H-J6 | #64 | CA-1 | PC-0 | Powered motor tests → L-2, before CB-5 | Continuity table | Harness identity in the PQR |
| VO-04 | H-J1/H-J2 pin mapping and encoder supply polarity | #64 | CA-1 | PC-0 | Powered motor tests → L-2, before CB-5 | Continuity table | — |
| VO-05 | Distribution wiring continuity, tightness, routing | #53 | CA-2 | PC-0 | Integrated power-up → L-3, before CB-0 | Inspection record | — |
| VO-06 | Wheel identity, direction per command sign, encoder identity and sign, negative feedback (corrected J4) | #52 | CB-5 | L-1, L-2, L-7, L-10, L-12; H-3 | **Any closed-loop `m` command** → L-13, H-4, before CB-6; software gate V2-MOB-016 | VO-06 record; accepted sign calibration | `P-MOB-04`; PQR direction and sign field |
| VO-07 | Counts per wheel revolution | #52 | CB-6 | L-13 | Odometry use → L-15, before CB-7 and Campaign C | Accepted calibration record | `P-MOB-03`; `diff_drive`; odometry |
| VO-08 | Motor suppression capacitors present | #64 | CA-1 | PC-0 | Noise assessment → before encoder or interference anomalies are assessed in CB-6 | Inspection record | Interpretation of CB-6 data |
| VO-09 | Motor current (running, start, stall), bridge voltage drop, module temperature | #67 | CB-6 | L-11, L-13 | Sustained motor operation → L-14, before CB-7 | Current and temperature records | Device confirmation (§10.4); envelope; power budget |
| VO-10 | Installed L298N module against the MDU-1049 reference; jumpers | #64 | CA-1 | PC-0 | Start-up-state assessment → before the DD-01 design record, H-2 | Inspection record with photographs and input resistances | Pull-down design (§10.4) |
| VO-11 | Jetson USB allocation; CH340 identification strings; deterministic role association | #66 | CA-3 (allocation), CB-2 (strings, determinism) | L-6 | Software integration → before any driver relies on a role name on the target (CB-2 is the first use) | Port map; ten-restart record | Site configuration; device rules (INC-6) |
| VO-12 | OAK-D USB cable and power suitability | #66 | CA-3 (cable), CB-2 (enumeration), confirmed under streaming in CB-9 | L-6 | Perception integration → before CB-9 results are relied on | Record | Detector deployment |
| VO-13 | Motor data: gear ratio, encoder PPR and output type, rated and stall current | #67 | CA-2 (documentation), CB-6 (measured confirmation) | — | Motor-current limits, encoder pull-ups → before H-2 device selection and before CB-5 | Documentation record | Switch and fuse selection; current limits |
| VO-14 | Main fuse: DC voltage rating, DC interrupting capability, time-current, holder, coordination | #53 | CA-2 | PC-0 | **Any battery-powered test relying on it, including bench tests** → L-4, H-1 | Suitability conclusion with documentation | Replacement decision |
| VO-15 | Master switch DC rating and breaking behaviour; terminal strips; conductors | #53 | CA-2 | PC-0 | Tests relying on those components → L-5, H-1 | Suitability conclusion | Replacement decision |
| VO-16 | Distribution voltage drops under load | #68 | CB-4, CB-6 | L-3 to L-6, L-8 | Integration → before D2 and Campaign C | Voltage records per scenario | Battery thresholds (AN-07, #44) |
| VO-17 | Jetson carrier input range and polarity; input voltage under load | #68 | CA-2 (documentation), CB-4 | as VO-16 | Battery warning and shutdown policy → before threshold acceptance, H-5 | Documentation; voltage record | `P-PWR-05` to `-07` |
| VO-18 | GeeekPi model, range, USB-PD behaviour; input under load | #68 | CA-2 (documentation), CB-4 | as VO-16 | Battery policy; Pi peripheral power budget → H-5 | Documentation; voltage record | `P-PWR-05` to `-07`; Pi budget |
| VO-19 | `+5V_LOGIC` at TP2 under representative conditions | #68 | CB-2 (first measurement), CB-4 (load scenarios), CB-6 (running) | L-6 | Powered motor operation → L-12, before CB-5 | Voltage record | Encoder and bridge logic margin |
| VO-20 | Battery-side consumption per scenario | #68 | CB-4, CB-6; mission scenarios in CC-3 | L-4, L-5, L-8 | Endurance estimate → before VO-21 | Current records | Endurance; power budget |
| VO-21 | Battery endurance | #68 | CB-6 (bench discharge run), confirmed on a representative mission in CC-3 | VO-20 | Mission planning → first figure before H-5; confirmed before MV-01 route and duration planning, CC-5 | Endurance record | Mission duration; PQR restrictions |
| VO-22 | Ground-return currents and offsets | #69 | CB-3 | L-6 | Battery-measurement acceptance → before H-5 | Offset record | Measurement uncertainty |
| VO-23 | Sensor Nano ADC reference on the Jetson port; divider calibration | #69 | CB-3 | L-6; D1a | Battery protection reliance → L-16, before PQR v1 | Accepted calibration record | `P-PWR-01`, `-02`; C5 |
| VO-24 | Sensor Nano unpowered-input and partial-power behaviour; sequencing or protection arrangement | #69 | CB-3 | L-6 | Integrated battery-powered tests exposing the conditions (evaluation) → L-8, before CB-4 on battery; relying on the circuit (arrangement) → L-9, before PQR v1 | Evaluation record; accepted arrangement | Power-up procedure; `P-PWR-09` |
| VO-25 | IMU physical orientation against CAD `imu_link` | #70 | CA-3, CB-3 | — | IMU use → the IMU input stays disabled until an accepted record exists (#74) | Accepted calibration record | Optional IMU input |
| VO-26 | Pi I²C bus 1 loading | #70 | CB-10 (first step) | D1b | Thermal integration → before thermal characterization results are relied on | Record | Thermal node reliability |
| VO-27 | ReSpeaker variant | #70 | CA-3 | — | Audio integration (non-blocking) | Record | Audio control configuration |
| VO-28 | Sensor Nano stack location, unmodelled masses, antenna clearance | #70 | CA-3; CAD check of the DD-01 mounting in CA-4 | — | Authorized CAD review | Record | Input to a CAD revision if the owner authorizes one |
| VO-29 | DD-01 functions F1, F2, F3 | #65 | CA-4 (install), CB-5 (F1, F2), CB-7 (F3 stopping data) | H-2, H-3 | As HW §19.4 → L-10, L-11, L-17 | Design record; verification records; qualification record | PQR electrical-safety field |

### 13.2 Software characterization obligations

| ID | Measurement (abbreviated) | Issue | Activity | Prerequisites | Needed for → how it is accepted | Evidence |
|---|---|---|---|---|---|---|
| SC-01 | Scheduling jitter of driver, arbiter and supervisor on the Jetson under load; lease delivery delay | #99 | CC-2 (manual load), CC-3 (navigation load) | D2; PQR v1, v2 | AN-08; `P-MOB-07`, `P-SAF-02` → confirmed or revised before PQR v3; DFR-01 and DFR-02 triggers evaluated on the data | Timing distributions |
| SC-02 | Motor Nano reset and boot duration after port open | #45 | CB-2 | D1a | `P-MOB-09` → accepted or revised | Distribution over repeated opens |
| SC-03 | Wheel-speed capability and PID tracking against voltage and load; stopping distance and time | #67 | CB-6 (tracking), CB-7 (load, stopping) | L-13, L-14 | `P-MOB-10` to `-14`, `P-SAF-04`, `-06`, `P-NAV-08` → owner accepts at H-5; envelope enters the PQR | Step responses; stop records |
| SC-04 | Odometry error growth on the home's floors | #67 | CB-7 | L-15 | `P-MOB-17`; AN-05 → accepted at H-5 | Course records per surface |
| SC-05 | Lidar scan rate, latency, minimum-range behaviour | #57 | CB-8 | D1b | `P-NAV-04`; AN-09; AN-11 → accepted before PQR v2 | Rate and latency records |
| SC-06 | Localization covariance in the home, including after displacement | #57 | CC-3 | PQR v2; map | `P-NAV-03` → accepted before PQR v3 | Covariance records |
| SC-07 | Detector latency and time-stamp synchronization; field of view and crop | #80 | CB-9 | D1b | AN-09; AN-13 | Latency and geometry records |
| SC-08 | Depth validity and noise on a furred, dog-sized target, 0.5–4 m | #80 | CB-9 | D1b | `P-PER-04`, `-05`, `-07` → accepted or revised | Range series |
| SC-09 | Labelled image sequences of the dog in the home | #80 | CB-9; continued passively; CC-4 | D1b; PC-3 | `P-PER-01`; `P-COG-01`, `-05` → set by E4 replay (INC-9, INC-13) | Capture manifests; labels |
| SC-10 | Thermal contrast by range; thermal-to-colour boresight | #81 | CB-10 | D1b | `P-THM-02` to `-06` → accepted; boresight as accepted calibration | Contrast series; boresight record |
| SC-11 | Labelled audio at the installed microphone; clipping-free gain; channel content | #81 | CB-10; continued passively | D1b | `P-AUD-02` to `-08` → set by E4 replay | Capture manifests; labels; gain record |
| SC-12 | Clock offset and network latency between hosts; heartbeat jitter to the workstation | #101 | CC-1 | D2 | `P-TIM-01`; `P-HMI-01` → confirmed or revised before PQR v1 | Offset and latency distributions |
| SC-13 | CPU, memory, storage and power per process on both hosts | #99 | CC-1 (static), CC-3 (load) | D2 | AN-17; `P-TIM-03` | Resource records |
| SC-14 | Whether the Jetson keeps time across power cycles | #101 | CB-0 (first record), CC-1 | — | SW §27.4 | Power-cycle record |
| SC-15 | Clean-environment install, build and launch of each profile on its target | #99 | D1a, D1b (commissioning profiles); CC-1 (operational profiles); D0 (development, CI and simulation profiles) | CB-0 | SW §28.2; V2-DEP-006 | Install logs; identity |
| SC-16 | Supervision heartbeat with the console in the background on the MacBook Pro | #92 | D0 preliminary after INC-10; CC-1 confirmation on the home network | INC-10 | `P-HMI-01`; SW §25.4 → confirmed or revised before PQR v1 | Delivery distribution |
| SC-17 | Sensor Nano `B`-record inter-arrival and gaps, including IMU re-initialization | #69 | CB-3 | D1a | `P-PWR-03`, `P-PWR-09` → accepted or revised | Gap distribution |

No final acceptance threshold is introduced by these tables. Where the design gives a provisional
criterion [PRV], the activity collects the data, the analysis compares it with the provisional
value, and the owner accepts or revises the parameter (§14).

---

## 14. Calibration and configuration acceptance

### 14.1 Loop

```mermaid
flowchart LR
  M["Physical measurement<br/>(campaign activity)"] --> E["Evidence record<br/>raw data referenced"]
  E --> A["Analysis<br/>candidate value with uncertainty"]
  A --> O{"Owner acceptance"}
  O -->|accepted| C["accepted_calibration.yaml<br/>reviewed pull request"]
  O -->|not accepted| M
  C --> R["Resolver<br/>new configuration identity"]
  R --> T["Regression: E1 and E2 tiers<br/>at that commit"]
  R --> Q["PQR no longer matches<br/>→ new PQR version needed"]
```

Nominal values are never edited because a measurement differs from them. `geometry.yaml` and the
in-file calibration slots stay as they are; measured values exist only in the accepted-calibration
layer (SW §26; `tools/calibration`).

### 14.2 Accepted calibration records

| Record | From | Format and provenance | Consumers | Recalibration or requalification trigger |
|---|---|---|---|---|
| Motor direction and encoder signs | CB-5 | Per #96: procedure, measurement time, evidence reference, units, accepted by, accepted time, CAD baseline tag; plus harness identity and firmware identity | `motor_nano_driver`; PQR | Any change to J4, motor or encoder wiring, motors, or Motor Nano firmware |
| Counts per revolution | CB-6 | As above, with repeatability | `diff_drive`; odometry | Motor or encoder change |
| Effective wheel radius and separation | CB-7 | As above, with uncertainty. The owner accepts an effective value, or records that the nominal value is used with the measured error | `diff_drive`; odometry | Wheel, tyre or chassis change; new CAD baseline tag (record becomes stale) |
| Battery divider ratio and conversion reference | CB-3 | As above, with the reference meter identity and the measurement uncertainty | `battery_monitor`; C5 | Divider, Sensor Nano, its USB port or its firmware changed; drift against a reference check |
| IMU mounting orientation | CA-3, CB-3 | As above | State estimation (optional input) | IMU remounted |
| Thermal-to-colour boresight | CB-10 | As above | Fusion (corroboration only) | Either sensor remounted |

Policy parameters (battery thresholds, envelope, timing, perception thresholds) are not
calibration. They are accepted through their own change class (SW §26.3) by a reviewed change to
their owner file, citing the evidence record.

**Rules.** A value without recorded owner acceptance is not accepted calibration. Historical and
candidate values are never entered as accepted. A temporary override stays outside the repository,
expires, and enables physical motion only where the PQR marks the parameter override-permitted. A
record made against a different CAD baseline tag is stale and must be re-verified.

### 14.3 Measured inputs and where they are consumed

| Input | From | Consumed by | Until then |
|---|---|---|---|
| Port paths and role strings | CA-3, CB-2 | Site configuration; device rules | Template only |
| Boot wait | CB-2 | Driver start-up | Provisional `P-MOB-09` |
| Signs, counts, wheel geometry | CB-5 to CB-7 | INC-11 verification on real odometry; Campaign C | Simulated values in E2 and E3; closed-loop motion refused |
| Envelope and stopping data | CB-7 | Envelope file; collision-monitor zones; PQR envelope | Proposed conservative envelope; no operational motion |
| Battery constants and thresholds | CB-3, CB-4, AN-07 | `battery_monitor`; C5 | Operational motion refused |
| Timing margins | CC-1 to CC-3 | Safety and timing files | AN-08 conditional estimates |
| Lidar and localization gates | CB-8, CC-3 | Navigation file | Provisional |
| Perception, thermal and acoustic thresholds | CB-9, CB-10, E4 | Detector, thermal, acoustic and estimator files | Provisional; reports flagged accordingly |

---

## 15. Deployment and target qualification

### 15.1 Profiles

All six profiles of SW §30.2 are implemented (INC-6), verified and qualified. Existing
`tools/deployment` content is groundwork, not qualified infrastructure.

| Profile | Qualified at | Qualification evidence (SW Table 30-2) |
|---|---|---|
| Development | D0 | Build and full test suite in `billiebot-dev` |
| CI and simulation | D0 | Jobs pass; no job has device access; simulation image runs the E3 scenarios |
| Jetson commissioning | D1a (base tools), D1b (perception tools) | Clean install, build, unit tests; tools start only with an activity authorization; mutual exclusion with the operational entry point |
| Pi commissioning | D1b | As above, in the Pi container image; device pass-through shown |
| Jetson operational | D2 | Clean install, build, unit tests; launch to `MONITORING` with the simulators, then with devices; identity complete |
| Pi operational | D2 | Clean install in the container image; launch with devices; store integrity; report generated |

### 15.2 Checkpoints

| Checkpoint | Content | Ready when | Enables |
|---|---|---|---|
| D0 — Development | MacBook Pro, `billiebot-dev`; E1–E4 | Now; extended by every increment | All offline work |
| D1a — Base commissioning | Jetson commissioning profile with the Motor Nano and Sensor Nano tools | INC-6 merged and tagged; CB-0 done | CB-2 to CB-7 |
| D1b — Perception commissioning | Jetson commissioning profile with lidar and RGB-D tools; Pi commissioning profile | INC-8 merged and tagged | CB-8 to CB-10; passive collection |
| D2 — Integrated verification | Both operational profiles | INC-13 merged; simulated MV-01 passes; tagged | Campaign C |
| D3 — Qualified operational release | Operational profiles at a tag whose configuration identity the PQR v3 names | Campaign C corrections merged; accepted calibration and parameters in place | Campaign D |

These are logical checkpoints, not a limit on deployments. A corrective deployment is made when an
integration defect requires one; it is a new tag with its own identity, and any change to a
motion-relevant parameter requires a new PQR version before motion (SW §23.9).

### 15.3 Deployment integrity

| Element | Definition |
|---|---|
| Release identity | An annotated tag on `main`; an untagged or modified tree is flagged in the runtime identity (V2-DEP-007) |
| Profile manifest | Package roots, external dependencies with versions, model assets with hashes, device rules, entry points (INC-6) |
| Closure | Computed by the closure tool: Jetson operational 11, Pi operational 6, Jetson commissioning 12, Pi commissioning 7, development 19 of 19 packages. A closure calculation is not qualification |
| Target content | Selective checkout and source build of the profile's closure only (TS-08). Targets do not receive designs, procedures, evidence, PCB files, CAD pipeline tooling or data sets |
| Runtime assets | Detector model, acoustic model and class map, by hash from the manifest |
| Configuration identity | From the resolver; stamped on every record |
| Calibration identity | Accepted-calibration file identity and override state |
| Firmware identity | The CB-1 record, or *not established*. Never fabricated |
| Device roles | Role-named devices by physical port path, verified by protocol in each driver |
| Installation and verification | A per-profile procedure in `docs/procedures/`, prepared in INC-6; ends with the identity record and the profile's qualification checks |
| Restrictions | Deployment and firmware installation take place with the motor branch open (L-6) |
| Recovery and rollback | Redeploy the previous tag by the same procedure. A rolled-back configuration that does not match the PQR in force authorizes no mode, by design |
| Evidence | Install log, test results and published identity, in an evidence record (§18.3) under #99 |

| Kind of deployment | Profile | May command motion? |
|---|---|---|
| Development | Development | No device access |
| Commissioning | Commissioning | Only within an activity authorization |
| Controlled integrated verification | Operational, D2 | Only in a mode the PQR version in force authorizes |
| Operational release | Operational, D3 | Only as PQR v3 authorizes |

Installing or launching an operational profile authorizes nothing: with no valid matching PQR the
supervisor grants no mode.

### 15.4 Commissioning tools

The architecture of #103 and SW §23.10 is kept: host-specific tools (`sensor_tests_jetson`,
`sensor_tests_pi`) that use the production drivers and parser libraries, in their own profile,
with an advisory device lock, mutually exclusive with the operational entry points, refusing to
start without a matching activity authorization, logging every command, with explicit capture to
a separate directory, low-bandwidth visualization, and evidence records generated automatically
(§18.3).

| Tool capability | Needed by | Delivered in |
|---|---|---|
| Motor Nano tool: `b`, `e`, `r`; then `o`; then `m`; `u` if authorized; command log; per-activity envelope | CB-2, CB-5, CB-6, CB-7 | INC-6 |
| Sensor Nano tool: raw counts, record timing, static IMU attitude | CB-3 | INC-6 |
| Load-scenario launcher | CB-4 | INC-6 |
| Lidar tool | CB-8 | INC-8 |
| RGB-D tool with explicit capture | CB-9 | INC-8 |
| Thermal and audio tools with explicit capture | CB-10 | INC-8 |

Unpowered inspection and independently authorized electrical work (Campaign A, CB-0, CB-1) need no
commissioning tool. Every activity that commands a device waits for its tool (§12.1).

---

## 16. Integrated verification

### 16.1 Environments and their limits

The environments are those of SW §31.2, used as defined, each for the cheapest legitimate claim:
E1 establishes logic, not integration or physical behaviour; E2 establishes integration against
simulators, not device behaviour; E3 establishes navigation and mission logic, not sensing, motor
response or low-obstacle behaviour; E4 establishes behaviour only for recorded conditions; E5
establishes a subsystem, not the system; E6 does not replace E7.

### 16.2 Allocation of the prescribed physical pairs

The verification matrix prescribes 44 physical pairs for 43 requirements (E5: 12, E6: 27, E7: 5).
Each is owned by one issue and allocated to one activity:

| Issue | Pairs | Objective → activity |
|---|---|---|
| #66 | 2 | SVO-MOB-007 (E5), SVO-DEP-010 (E5) → CB-2 |
| #80 | 7 | SVO-PER-001, -002, -005, -007, -008 (E5) → CB-9 · SVO-COG-008, SVO-COG-016 (E6) → CC-4 |
| #81 | 4 | SVO-PER-010, -022, -023, SVO-COG-005 (E5) → CB-10 |
| #57 | 4 | SVO-NAV-001 (E6) → CC-2 · SVO-NAV-004, -012, -017 (E6) → CC-3 |
| #99 | 4 | SVO-DEP-004, SVO-DEP-011, SVO-SYS-011 (E6) → CC-1 · SVO-OPS-011 (E6) → CC-1 and CC-3 |
| #101 | 1 | SVO-OPS-006 (E6) → CC-1 |
| #105 | 17 | SVO-MOB-006 (E5) → CB-2 · SVO-OPS-001, SVO-HMI-001, SVO-IF-004, SVO-PWR-011 (E6) → CC-1 · SVO-SYS-009, SVO-SAF-004, -008, -009, -012, -019, SVO-MOB-010, -014 (E6) → CC-2 · SVO-SYS-001, SVO-MSN-012 (E6) → CC-3 · SVO-OPS-003 (E6) → CC-1 (static rows) and CC-3 (motion rows) · SVO-MSN-015 (E7) → CD-2 |
| #106 | 5 | SVO-SYS-003 (E6, E7), SVO-SYS-007, SVO-MSN-004, SVO-MSN-005 (E7) → CD-2 |

**SVO-NAV-013.** The matrix prescribes E1 and E2 (#9, #76). SW §32.6 adds physical confirmation at
E5 and E6, owned by #57: the blind regions of AN-11 against objects of known height at known
positions (CB-8), and the presence and effect of restrictions R-1 to R-7 with keep-out removal at
expiry on the robot (CC-3). No protection criterion is proposed, because none is claimed.

### 16.3 Coverage preservation

The 330 offline pairs (E1: 141, E2: 154, E3: 21, E4: 14) are evidenced by the test tiers in the
increment that implements their issue, and reported per SVO (§8.4). The plan relies on the issue
allocations and does not reproduce the matrix. Appendix B records the extraction check: every one
of the 374 pairs is claimed by an issue, every issue is in a work package and an increment or
activity, and no pair is assigned to a cheaper environment than the matrix prescribes.

### 16.4 Regression

A change to a requalification-required or engineering-authorized parameter, or to an allocated
component, returns the dependent objectives to *not verified* (SW §32.8). The offline tiers re-run
automatically. Physical objectives are re-evidenced to the extent the change affects them; the
owner decides the extent, and the decision is recorded on the issue.

---

## 17. Operational qualification and MV-01

### 17.1 Six distinct states

| # | State | Established by | Does not establish |
|---|---|---|---|
| 1 | PQR mechanism implemented and verified | #91, INC-5 (E1, E2) | Any physical qualification |
| 2 | Commissioning work authorized | Activity authorization and PQR activity entry | Any operational mode; any DD-01 prerequisite |
| 3 | Physical prerequisite evidence accepted | Owner acceptance of evidence in the physical issues | Authorization to move |
| 4 | Restricted operational qualification | Owner-accepted PQR version naming the mode, envelope, restrictions and identities | Mission validation |
| 5 | End-to-end operational validation | Physical MV-01 and the owner's disposition | A wider envelope |
| 6 | Expansion of the envelope | A later owner-accepted PQR version | — |

A missing, invalid or mismatched PQR authorizes nothing. Successful start-up, plausible readings,
a passing simulation or the absence of faults are never qualification.

### 17.2 PQR stages (OD-01)

The PQR is one versioned file. Each version is a pull request accepted by the owner, cites its
evidence element by element, names the firmware, hardware and configuration identities it applies
to, and authorizes only what that evidence supports.

| Stage | Authorizes | Relies on (evidence then existing) | Restrictions recorded | Accepted at |
|---|---|---|---|---|
| **v0** (several versions) | **No operational mode.** Commissioning activity entries only, added as their hold points pass: read-only and Sensor Nano entries; the open-loop entry for CB-5; the closed-loop entry for CB-6 after H-4; the floor entry for CB-7 | The preconditions stated in each entry | Per entry | H-3, H-4 and as needed |
| **v1** | `MANUAL` only | VO-01, VO-03, VO-04, VO-06, VO-07, VO-09 accepted; F1 and F2 verified; VO-14, VO-15 conclusions; VO-24 arrangement; battery calibration and thresholds accepted; envelope from SC-03; SC-12 and SC-16 results; D2 identity; CC-1 evidence | Billie not in the operating area; named rooms; envelope; F3 status stated | H-7 |
| **v2** | `MISSION` **for integrated verification only** | v1 evidence plus CC-2 evidence (lease, stop and supervision timing on the robot), SC-05, a map with identity and validated routes | Billie not in the operating area (R-7); named routes; verification envelope; owner within reach of switch A | H-8 |
| **v3** | `MISSION`, restricted operational, for MV-01 | v2 evidence plus CC-3 and CC-4 evidence, the perception evidence of #80 and #81, #99 evidence, VO-21; D3 identity | R-1 to R-7; arrangement for Billie per §17.5; envelope; rooms and routes | H-9, **before** physical MV-01 |

No stage authorizes unrestricted autonomous operation. F3 is required before that and is outside
every MVP stage (OD-03).

### 17.3 Evidence required before PQR v3 (#106 step 1)

| Source | Evidence that must exist and be accepted |
|---|---|
| #65 | F1 and F2 verified; F3 status recorded as OD-03 decides |
| #45, #52, #64, #53, #69, #68, #67, #70 | Their VO and SC items as allocated in §13, with accepted calibration |
| #105 | SVO-MOB-006 (E5) and its 15 E6 objectives (§16.2). **Not** SVO-MSN-015 (E7) |
| #57 | SVO-NAV-001, -004, -012, -017 (E6); SC-05, SC-06; SVO-NAV-013 confirmation |
| #80 | Its five E5 and two E6 objectives; SC-07 to SC-09; detection thresholds set from E4 |
| #81 | Its four E5 objectives; SC-10, SC-11 |
| #99 | Its four E6 objectives; SC-01, SC-13, SC-15 |
| #101, #92 | SVO-OPS-006; SC-12, SC-14, SC-16 |
| #106 | SVO-SYS-003 at E3 (simulated MV-01) |
| Offline | Every E1–E4 objective of the 55 issues passing at the D3 tag |

### 17.4 Binding MV-01 sequence (#106)

1. Physical prerequisites, characterization, calibration and subsystem verification complete (§17.3; CC-5).
2. PQR v3 accepted, restricted and configuration-matched, authorizing `MISSION` (CD-1, H-9).
3. MV-01 activity authorization; physical MV-01 inside the accepted envelope and restrictions, owner nearby throughout (CD-2).
4. Results recorded against the SW §32.6 criteria; owner's operational validation disposition recorded (CD-3, H-10). A deficiency keeps or adds a restriction and its corrective work is tracked in the issues.
5. Any expansion only by a later owner-accepted PQR version.

The simulated E3 portion is independent of this sequence and precedes it (INC-13).

### 17.5 Billie and MV-01 (OD-05)

MV-01 includes steps in which the dog is in view or is encountered (steps 2, 4, 6, 11). R-7
forbids exposing Billie to an unqualified motion system, and "any operation with Billie free in
the area being considered for the PQR" is the promotion trigger of DFR-03. Detection of Billie by
the perception system is not qualification of motion near her (AN-11).

Recommended compliant arrangement, to be stated as the PQR v3 environmental restriction:

- During every MV-01 step with the motor branch closed, Billie is **present but not free in the
  operating area**: she is on the far side of a physical barrier that she cannot cross and through
  or over which the camera can see her, or she is held by a second person outside the route. The
  barrier's distance from every route and scan position is not less than a value the PQR states,
  derived from the accepted stopping data (SC-03) and the minimum observation standoff.
- Steps without motion (2 and 11) may be run with switch A open and verified open; she may then
  be free.
- She is not called, startled or provoked to create a test condition. Step 6 (framing becomes
  inadequate) uses her ordinary movement behind the barrier, or is repeated another day.

Under this arrangement the DFR-03 trigger is not reached and MV-01 demonstrates the mission with
the real dog. Operation with Billie free in the area stays unauthorized until DFR-03 is promoted
through the requirement-change process and the resulting work is evidenced.

### 17.6 Restrictions that stay in force

R-1 to R-7 (SW §17.7) are present in every operational PQR stage: supervised operation with the
owner nearby; low speed envelope and the lower near-dog envelope; no autonomous reversing;
dog-proximity inhibit and its hold; scan rotations only at validated waypoints; keep-out disc;
Billie not exposed to an unqualified motion system. The small-animal sensing limits of AN-11 are
stated on the console and in the PQR and no protection is claimed.

### 17.7 Operator supervision

The approved, relatively relaxed contract is kept: the owner is physically nearby and may use the
MacBook Pro, the local console, Foxglove and direct observation. Kept: the connectivity heartbeat
and its time-out; inhibit and latch on connection loss; no resumption on reconnection; fault
latching; hold-to-run for manual motion; explicit re-authorization. **Not introduced:** continuous
operator-attention confirmation; continuous hold-to-enable for autonomous operation; any
supervision requirement the owner previously rejected (OQ-02).

---

## 18. Evidence management, execution workflow and issue closure

### 18.1 Assignment lifecycle

1. The owner authorizes one coherent assignment (an increment, GOV-A, a procedure-preparation task, or a commissioning session).
2. Claude Code does the authorized repository work and its verification; before any pull request it runs the CAD guard as CLAUDE.md prescribes.
3. Claude Code submits a pull request, or an evidence record for a physical session the owner performed.
4. ChatGPT reviews independently.
5. The owner resolves consequential findings and authorizes acceptance.
6. The authorized merge takes place; evidence links are added to the issues; the owner updates issue status.
7. The next activity starts when its own prerequisites are met.

Physical activities are always separately authorized (§12.1). During a commissioning session the
owner operates the robot; Claude Code prepares the procedure beforehand and processes the data
afterwards, and commands a device only if the authorization for that session says so.

### 18.2 Review focus

Independent review concentrates on: physical safety and authorization defects; architecture or
interface nonconformance; functional defects in required behaviour; missing mandatory evidence;
consequential configuration-management deficiencies; material integration risks. Cosmetic and
optimization comments do not gate acceptance. No review gate is added beyond steps 4 and 5.
Owner decisions are consolidated at the hold points of §7.5.

### 18.3 Common evidence record

One lightweight format for software and physical evidence: a small header followed by results.
Fields marked *auto* are produced by the test tiers or commissioning tools; a person does not type
them.

| Field | Source |
|---|---|
| Procedure or test identifier | *auto* (tool) or procedure |
| GitHub issue(s) | Procedure |
| Requirement, SVO, VO, SC identifiers | *auto* from the test's declared objectives, or procedure |
| Verification environment (E1–E7) | *auto* |
| Date and time (UTC) | *auto* |
| Software commit and tag; tree clean or modified | *auto* |
| Deployment profile | *auto* |
| Configuration identity | *auto* (resolver) |
| Hardware identity (robot, PCB revision, harness identity, DD-01 state) | Procedure; constant between hardware changes |
| Firmware identity, or *not established* | *auto* from the deployment record |
| Calibration identity and PQR version | *auto* |
| Equipment and measurement configuration | Owner, physical records only |
| Raw data reference (manifest name and hash) and derived results | *auto* where a tool measured; owner for manual readings |
| Acceptance criterion and its basis | Procedure |
| Disposition per identifier: pass, fail, inconclusive | *auto* for binary criteria; owner otherwise |
| Anomalies and limitations | Owner or author |
| Owner acceptance, where required | Owner |

One record may support several issues where it genuinely meets each one's criterion. Issues link
to the record; they do not copy it.

### 18.4 Storage

| Content | Location | Naming |
|---|---|---|
| Reusable procedures | `docs/procedures/` | `PROC-<activity>-<short-name>.md`, for example `PROC-CB-5-motor-safety-direction.md` |
| Accepted physical verification records | `docs/engineering_records/evidence/` | `<YYYY-MM-DD>_<activity>_<short-name>.md` |
| DD-01 design record; governance and close-out records | `docs/engineering_records/` | Descriptive name |
| Accepted calibration | `hardware/calibration/accepted_calibration.yaml` | As SW §26 and `tools/calibration` |
| Physical qualification record | `hardware/calibration/physical_qualification.yaml` | As SW §23.9; versions are its Git history |
| Automated verification summaries | CI artifacts linked from the issues; the summary for a deployed tag is attached to that tag's release | Not committed |
| Raw data, captures, labelled data sets, instrument exports, photographs | Owner-held store outside the repository, one directory per session with a manifest of file names and SHA-256 hashes | The evidence record cites the manifest hash |

Two directories are new (`docs/procedures/`, `docs/engineering_records/evidence/`);
`hardware/calibration/` is the location the designs already propose. No other hierarchy is
created. None of this is deployed to the targets. Temporary overrides stay outside the repository.
No credential, token, passphrase or private key is ever committed.

### 18.5 Issue completion and partial evidence

| Event | Meaning | Recorded as |
|---|---|---|
| Implementation pull request accepted | The issue's code exists | Link in the issue's completion-evidence section |
| A dependency satisfied | The named deliverable or evidence exists (§7.1) | Nothing extra: the downstream authorization cites it |
| Offline verification complete | E1–E4 objectives pass at a commit | Link to the per-SVO report |
| Physical verification complete | E5–E7, VO, SC items evidenced and accepted | Links to the evidence records |
| Eligible for closure | Every acceptance criterion is evidenced | The owner closes the issue |

Partial evidence is recorded only in the issue it belongs to, as links under "Completion
evidence" and ticked criteria. No other list of partial progress is kept anywhere. An issue is not
closed early to let downstream work start, and is never described as complete while a mandatory
criterion or evidence item is outstanding. Issues, labels, milestones and dependencies are changed
only by the owner or at the owner's request.

### 18.6 Historical evidence

The records in `docs/historical_bench_testing/` inform test design and expected magnitudes. They
are cited with their configuration and are never V2 evidence: the motor direction and encoder
results predate the J4 correction; the battery results were taken on a bench host; some original
records, including IMU evidence, were not recovered. Missing provenance is stated as missing.
Nothing is inferred from it.

---

## 19. V2 MVP acceptance

### 19.1 Completion state

The V2 MVP is complete when all of the following are true and evidenced under the issues:

| # | Element | Objective criterion |
|---|---|---|
| 1 | Implementation complete | INC-1 to INC-13 merged; each open implementation gap of the 55 issues has its merged change |
| 2 | Offline verification complete | Every prescribed E1–E4 pair (330) passes at the D3 tag; the per-SVO report shows none without evidence |
| 3 | Physical subsystem verification | VO-01 to VO-29 evidenced as allocated; the 12 E5 pairs pass |
| 4 | Characterization and calibration accepted | SC-01 to SC-17 recorded; dependent provisional parameters accepted or revised by the owner; accepted calibration records in place |
| 5 | Target deployment qualified | The six profiles qualified (§15.1); SC-15 evidenced |
| 6 | Integrated physical verification | The 27 E6 pairs pass; SVO-NAV-013 confirmation recorded |
| 7 | Restricted operational qualification | PQR v3 accepted and matching the D3 system |
| 8 | Physical MV-01 | The 5 E7 pairs pass; each of the thirteen steps meets its criterion, or its deficiency has a restriction and tracked corrective work accepted by the owner |
| 9 | Owner operational validation disposition | Recorded on #106 |
| 10 | Formal closure | The 55 required issues closed by the owner on their own criteria |
| 11 | Deferred work and residual restrictions stated | A short close-out record lists the PQR version in force, its restrictions, the deferred refinements with their triggers, and any accepted deficiency |

### 19.2 What MVP acceptance does not require

Unrestricted autonomous operation; operation with Billie free in the operating area; any deferred
refinement (DFR-01 to DFR-09) that was not promoted; a new PCB revision; firmware changes FW-1 to
FW-7; detection, thermal or acoustic performance beyond the targets set from the labelled data.

### 19.3 What MVP acceptance may not omit

Any of the 228 requirements, the 374 prescribed pairs, the 29 VO, the 17 SC, the SVO-NAV-013
confirmation, or any DD-01 prerequisite applicable to the modes the PQR authorizes. An item that
cannot be met is not dropped: it is reported to the owner, who decides by the approved
requirement-change process.

### 19.4 Deferred refinements

#107–#111 (DFR-01 to DFR-09) keep their deferred status, residual limitations and promotion
triggers. They are not MVP work. The plan provides the observations on which a trigger is judged:

| Refinement | Trigger (SW §36.9) | Observed in |
|---|---|---|
| DFR-01 lease hardening | Lease delivery delay comparable to its validity; a stale or out-of-order authorization | SC-01 (CC-2, CC-3) |
| DFR-02 timing optimization | Responses materially above the estimates; stop-confirmation failures | SC-01, SC-03; CC-2 |
| DFR-03 small-animal sensing | Any operation with Billie free in the area considered for the PQR; near-miss or contact | Any PQR proposal; any campaign |
| DFR-04 observation-pose planning | High rate of failed or useless repositionings | CD-2 |
| DFR-05 network hardening | Change of network exposure or of AS-08 | Owner |
| DFR-06, -07, -08 reporting and data | Misleading reports; unexplained gaps; storage pressure | CD-2, CD-3 |
| DFR-09 optional perception | Owner request after validation | After MVP |

Promotion is only by a requirement change record and a new implementation gap. A deferred
refinement never defers a physical prerequisite. The measurements SC-01 and SC-03 are not
deferred.

---

## 20. Consequential owner decisions, equipment questions and execution blockers

Ordinary planning choices have been made in this document. The following need the owner.

### 20.1 Decisions

**OD-01 — Progressive PQR versions**
- *Decision:* accept that the PQR advances through owner-accepted stages v0 → v1 (`MANUAL`) → v2 (`MISSION` for verification, Billie excluded) → v3 (restricted operational, before MV-01), as §17.2.
- *Why it matters:* E6 is defined under the operational profile, where motion requires a PQR-authorized mode. Without earlier restricted versions, the E6 evidence that the MV-01 PQR depends on cannot be obtained (§7.4 b).
- *Alternatives:* (a) progressive versions; (b) one PQR immediately before MV-01, with motion-related E6 objectives evidenced only in commissioning tools; (c) a design change adding a verification mode.
- *Trade-offs:* (a) three additional owner acceptances, each small and evidence-based. (b) does not satisfy the definition of E6 and would under-evidence the operational motion chain. (c) reopens an approved design.
- *Recommendation:* (a). *Evidence:* SW §23.4, §23.9, §31.2; #105, #106.
- *Latest point:* ICP approval. **Blocks ICP acceptance** (it shapes Campaigns C and D).

**OD-02 — DD-01 route as the planning basis**
- *Decision:* accept route A + D with the branch-fuse position (§10.3) as the basis for the design record, with the stated fallbacks.
- *Why:* it determines procurement, the harness change and the first powered motor work.
- *Alternatives and trade-offs:* §10.2.
- *Recommendation:* A + D. *Evidence:* HW §19.2–19.5; firmware README; RevB source; PCB RevA netlist.
- *Latest point:* the planning basis at ICP approval; the specific parts and values at H-2, after VO-10 and VO-13. **Does not block ICP acceptance** if the owner prefers to decide at H-2; it blocks CA-4.

**OD-03 — Emergency-stop qualification within the MVP**
- *Decision:* whether F3 is qualified during the MVP, and for what scope.
- *Why:* HW §19.4 requires F3 before unrestricted autonomous operation, which the MVP does not include. #65 is a required MVP issue whose criterion on F3 is conditional.
- *Alternatives:* (a) qualify switch A as the emergency stop **for supervised, restricted operation** in CB-5 and CB-7, record that scope, and close #65 at the MVP; (b) leave F3 unqualified at the MVP and keep #65 open afterwards; (c) require a stop that does not need the operator to reach the robot (route B with a second stop control) before MV-01.
- *Trade-offs:* (a) small added effort, uses data already collected; the stop still requires reaching a slow robot. (b) leaves a required issue open at MVP acceptance. (c) more hardware and verification; stronger function.
- *Recommendation:* (a), with the statement that any later proposal for unrestricted autonomous operation re-evaluates F3.
- *Latest point:* H-2 (it affects the choice of switch). **Does not block ICP acceptance.**

**OD-04 — Establishing Motor Nano firmware identity (VO-01)**
- *Decision:* (a) read-back and comparison with a reproducible build; or (b) controlled installation of RevB from a recorded commit.
- *Why:* no powered motor test may take place without it; the firmware has no identity command.
- *Trade-offs:* (a) changes nothing on the device but depends on a reproducible build and may be inconclusive. (b) is certain and produces the deployment record the PQR needs, but replaces whatever is installed and is a flashing activity.
- *Recommendation:* (b), preceded by (a) only if it proves trivial. *Evidence:* firmware README check 2; #45; SW §23.9.
- *Latest point:* before CB-1. **Does not block ICP acceptance.**

**OD-05 — Arrangement for Billie in MV-01**
- *Decision:* accept the arrangement of §17.5 (present, not free in the operating area, behind a barrier or held) as the PQR v3 restriction.
- *Why:* MV-01 involves the dog; R-7 and the DFR-03 trigger are binding.
- *Alternatives:* (a) the barrier arrangement; (b) Billie free in the area, which triggers DFR-03 promotion and new required work before MV-01; (c) a surrogate target for the motion steps.
- *Trade-offs:* (a) validates detection and mission behaviour on the real dog without exposing her. (b) enlarges the MVP substantially. (c) weakens the validation of V2-SYS-003.
- *Recommendation:* (a). *Evidence:* SW §17.7, §32.6, §36.9; #106.
- *Latest point:* before the PQR v3 proposal (CC-5); recommended at ICP approval because it defines what the MVP demonstrates. **Does not block ICP acceptance.**

**OD-06 — Method for the CAD governance transition**
- *Decision:* accept procedure GOV-A, including the temporary pull-request-only administrator bypass that the owner adds and removes (§9.4).
- *Why:* the required check has no bypass, so the mode cannot change without an explicit owner action on the ruleset.
- *Alternatives and trade-offs:* §9.4.
- *Recommendation:* GOV-A as written; scheduled after INC-2.
- *Latest point:* before INC-3 as planned; at the latest before INC-11. **Does not block ICP acceptance**; approving the ICP approves the procedure, not its execution.

### 20.2 Equipment-availability questions

Availability is not assumed. Each answer shapes a procedure; none blocks ICP acceptance.

| ID | Equipment | Needed for | If not available |
|---|---|---|---|
| EQ-1 | Current-limited laboratory supply covering the pack voltage range and the computers' consumption plus a limited motor current | CB-0 to CB-3, CB-5, CB-6 (§10.6) | Procure, or run those activities on the battery after H-1 with the lowest command limits. The VO-24 evaluation is then made by analysis and by measurement on the Sensor Nano assembly alone before the first integrated battery session; battery-measurement points are taken at states of charge |
| EQ-2 | Reference voltmeter with known accuracy | CB-3, CB-4 | Required; the battery acceptance cannot be better than the reference |
| EQ-3 | Oscilloscope or logic analyser | F2 input states during reset (CB-5); timing (SC-02) | F2 is evidenced by motor current and motion only, which is weaker; the owner decides whether that suffices |
| EQ-4 | DC current measurement suitable for the motor branch and the battery lead | VO-09, VO-16, VO-20 | Required for VO-09 |
| EQ-5 | Temperature measurement for the bridge module | VO-09 | Required for VO-09 |
| EQ-6 | Stand to hold the wheels off the floor; barrier for §17.5; measured floor course; objects of known height | CB-5, CB-6, CB-7, CB-8, CD-2 | Improvised with recorded dimensions |

### 20.3 Execution blockers

| Blocker | Blocks | Cleared by |
|---|---|---|
| ICP not approved | Everything | Owner approval of #63 |
| OD-01 undecided | Campaigns C and D as planned | Owner decision |
| GOV-A not executed | Any Tier 2 edit (INC-11 at the latest) | §9.4 |
| DD-01 hardware not installed and verified | Any powered motor activity | CA-4, CB-5 |
| Fuse or switch unsuitable or undocumented | Any battery-powered activity | Replacement after H-1 |
| Firmware identity not established | Any powered motor test | CB-1 |
| Commissioning tools not deployed | Any device-commanding activity | D1a, D1b |
| No accepted battery calibration and thresholds | Any operational motion | CB-3, CB-4, H-5 |
| Container engine not running on the development host | All offline verification | Owner starts it; no change needed |

---

## 21. Recommended first implementation assignment

| Item | Recommendation |
|---|---|
| Name | **INC-1 — V2 interfaces, configuration core and ROS build tier** |
| Issues | #94 (all); #95 (all); #96 (record format, validation, override handling; the records themselves come from Campaign B, so the issue stays open); #104 (portion: ROS workspace build and E1 unit tier in CI) |
| Objective | Fix the contracts every later increment builds on: the V2 messages with a version constant, a single configuration resolver with schemas and identity, and a CI tier that builds and tests the ROS workspace |
| Entry criteria | ICP approved and merged; owner authorization of the assignment, **explicitly including the CI workflow addition**; development container running; guard passing on `main` |
| Principal deliverables | V2 `billiebot_interfaces` (SW Appendix A) with version constant; `billiebot_common` with the resolver (launch-time overlay generation, configuration identity), parameter schemas and single-owner checks, site-configuration layer with an untracked secrets file, accepted-calibration and temporary-override handling built on `tools/calibration`; a new CI job, separate from `guard`, that builds the workspace in the development image and runs the unit tests. The existing workspace still builds |
| Pull requests | Two inside the one assignment: (1) interfaces and build tier; (2) configuration core |
| Environments | E1. E2 objectives of these issues that need the simulators are evidenced in INC-2 |
| Completion evidence | Merged pull requests; CI runs; per-issue list of objectives passing, bound to commit and configuration identity; guard PASS in `ebr-strict` |
| CAD protection | **None affected.** The resolver reads `geometry.yaml` and `base_driver.yaml` and writes neither. `ebr-strict` remains enforced |
| Hardware | None |
| Unlocks | INC-2 and, through it, every other increment |

**CAD governance transition:** not needed before INC-1 or INC-2. It is scheduled as GOV-A
immediately before INC-3.

**In parallel, at the owner's choice:** authorize Campaign A session S-1 (CA-1, CA-2, CA-3:
unpowered inspection and documentation). It needs no software, it starts the longest-lead items
(DD-01 parts, any fuse or switch replacement), and its findings are needed before the DD-01 design
record. A small preparation assignment produces its three data sheets.

---

## Appendix A — How the plan meets the planning obligations

This appendix is a reading aid for review. It is not a register and is not maintained.

| ID | Obligation | Addressed in |
|---|---|---|
| PO-01 | Dependency-respecting sequence distinguishing the dependency types | §7.1 (model and satisfaction of each consequential dependency), §7.2 (roadmap), §7.3 (critical path), §12.2 (physical ladder) |
| PO-02 | Reuse, restructuring and foundational work | §5 |
| PO-03 | CAD governance transition including `GOV-01` | §9.3, §9.4, §9.5, §9.6 |
| PO-04 | DD-01 route with inspection dependencies and hold points | §10; CA-1, CA-4, CB-5, CB-7; H-1 to H-5 |
| PO-05 | All 29 VO and 17 SC allocated with required-before conditions | §13; ladder §12.2 |
| PO-06 | Environments, issue criteria and traceability preserved | §6.1, §16, §18.5, Appendix B |
| PO-07 | Non-circular commissioning, verification, PQR and MV-01 sequence | §7.4, §17 |
| PO-08 | Optimized assignments, campaigns, deployments, owner involvement and automated evidence | §6.4, §6.5, §11.4, §15.2, §7.5, §18.3 |

## Appendix B — Consistency checks performed for Revision 0

Performed on 2026-12-06 with temporary scripts that are not part of the repository.

| Check | Method | Result |
|---|---|---|
| 55 required issues each in one work package | Milestone list against §6.2 | 55 of 55 |
| Each of the 54 issues other than #63 in an increment or a campaign activity | §6.4, §11.3 against the list | 54 of 54 |
| 374 requirement–environment pairs each claimed by an issue | Extraction from SW §32.4 and from the issue acceptance criteria | 374 of 374; none missing, none extra |
| Physical pairs | Same extraction | 44 pairs (E5 12, E6 27, E7 5) over 43 requirements, in 8 issues; all in §16.2 |
| VO-01 to VO-29, SC-01 to SC-17 | Issue criteria against §13 | 29 of 29; 17 of 17; each with its required-before condition |
| DD-01 prerequisites of HW §19.4 | Against §12.2 | Seven rows, each tied to the activities it gates |
| SVO-NAV-013 additional confirmation | SW §32.6 against §16.2 | E5 → CB-8; E6 → CC-3; owner #57 |
| CAD guard | Repository-prescribed invocation | PASS, `ebr-strict` |
| Offline tool suites | pytest | All pass (§3) |
| ROS workspace build and tests | — | **Not run**: container engine not running. Last recorded result cited in §3 |
