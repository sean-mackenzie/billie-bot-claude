# BillieBot V2 Integration and Commissioning Plan

**Revision 2 — Approved**

| Item | Value |
|---|---|
| Document | BillieBot V2 Integration and Commissioning Plan (ICP) |
| Status | **Revision 2 — Approved** by the owner on 2026-12-07 (ICP Prompt 1C). Effective upon the authorized merge of PR [#114](https://github.com/sean-mackenzie/billie-bot-claude/pull/114) into `main` |
| Date | 2026-12-07 |
| Governing issue and PR | [#63](https://github.com/sean-mackenzie/billie-bot-claude/issues/63); PR [#114](https://github.com/sean-mackenzie/billie-bot-claude/pull/114) |
| Prepared under | ICP Prompt 1 (Revision 0), ICP Prompt 1B (Revision 1) and ICP Prompt 1C (Revision 2, final corrections and approval): planning only; no implementation, no physical activity |
| Baseline | `main` at `270dfc4`; tag `billiebot-v2-ebr-baseline-v1.0.0`; CAD tag `billiebot-cad-ros-baseline-v1.0.0`; CAD protection mode `ebr-strict` (§3) |

---

## 1. Document control and approval status

**1.1 Status.** Revision 2 is approved by the owner (2026-12-07). The approval was supplied
through ICP Prompt 1C, conditional on correcting ICP-F01 to ICP-F03, allocating ICP-F04 and passing
the pre-merge verification. The plan becomes effective upon the authorized merge of PR #114 into
`main` and is then the governing V2 execution plan (#63 acceptance criteria).

Approval establishes the execution plan. It does **not** establish hardware safety qualification,
accepted calibration, instrument suitability, an accepted PQR or an authorized operational mode,
and it does not authorize anyone to energize, flash, modify, deploy to or test hardware. Every
implementation assignment and every physical activity still needs its own owner authorization
(§12.1).

**1.2 What approval of this plan does and does not do.**

| Approval of the ICP establishes | Approval of the ICP does **not** establish |
|---|---|
| The work-package structure, increment sequence, campaigns, gates and procedure frameworks | Authorization of any implementation assignment (each is authorized separately) |
| The planning basis for the DD-01 motor-safety route (§10) | Authorization of any hardware change, purchase, inspection, energization, flashing, deployment or test |
| The CAD governance transition **procedure** (§9) | Execution of the transition, or any change of policy, ruleset or tag |
| The record formats for activity authorization, evidence and calibration acceptance | Any accepted calibration, any physical qualification record content, any operational mode |
| The owner planning decisions OD-01 to OD-06 as the basis of the plan (§4) | Execution of any activity those decisions concern: each keeps its own authorization and hold point |
| The allocation of the owner's commissioning equipment (§12.8) | The suitability, accuracy or calibration status of any instrument, which each procedure establishes |

**1.3 Change control.** The ICP is one permanent document (IP-07). It is revised by pull request
with owner acceptance. It holds no status: current work status, evidence links and closure are
kept only in GitHub Issues. Tables in this document allocate and sequence; none is a progress
register and none is to be updated to record progress.

**1.4 Revision record.**

| Rev. | Date | Change |
|---|---|---|
| 0 | 2026-12-06 | Initial draft for owner review (ICP Prompt 1) |
| 1 | 2026-12-07 | Targeted revision (ICP Prompt 1B): owner decisions OD-01 to OD-06 recorded as approved planning decisions; independent review findings ICP-R01 to ICP-R07 resolved; owner equipment inventory and the measurement, calibration and automated-analysis strategy incorporated. Work packages, issue allocation, increments, campaigns, checkpoints and the two-lane strategy of Revision 0 are retained |
| 2 | 2026-12-07 | **Approved** (ICP Prompt 1C). Final corrections: ICP-F01 (zero command `m 0 0` distinguished from non-zero `m`), ICP-F02 (progressive staging of commissioning-only PQR entries), ICP-F03 (stand-restricted bootstrap of operational restart-prevention evidence). ICP-F04 (instrumentation methodology) allocated as execution-stage procedure requirements. Owner approval supplied through ICP Prompt 1C on 2026-12-07; governing issue #63, PR #114; effective upon the authorized merge into `main` |

Where Revisions 1 and 2 resolve each review finding:

| Finding | Subject | Principal sections |
|---|---|---|
| ICP-R01 | Emergency stopping, motor-power restoration, restart prevention, stop accessibility, abort order | §10.1, §10.3, §10.5, §10.7, §10.8, §12.2, §12.3 |
| ICP-R02 | Motor Nano internal feedback polarity versus host-side calibration | §7.4 (c), §10.9, CB-5, CB-6, §14.2 |
| ICP-R03 | Prerequisite consistency: staged component suitability, distribution prerequisites on any source, F2 evidence, protected first motor energization, safety-function bootstrap, early PQR v0 entries | §7.4 (d)–(g), §10.4, §10.6, §12.2, CB-0 to CB-7 |
| ICP-R04 | PQR stage entry criteria, runtime conditions, preliminary values, D2→D3 regression, identity without circularity | §17.2, §17.3, §17.8, CC-2, CC-5, CD-1 |
| ICP-R05 | Operational-profile isolation; E6 stimuli without mock paths; capture versus operational logging | §8.3, §8.6, §15.1, §16.5, CC-1, CC-3, CC-4 |
| ICP-R06 | MVP acceptance: pass, fail, interim restriction and completion kept apart; F3 within the MVP | §17.4, §19 |
| ICP-R07 | Build integrity across increments; physical characterization no longer gates offline increments | §6.4, §6.5, §7.2 |
| Equipment | Inventory, allocation, instrument readiness, uncertainty, automated analysis | §12.8, CA-5, §20.2 |
| ICP-F01 | Zero command `m 0 0` versus non-zero `m` | §6.4, §7.4 (c), §10.7, §10.9, §12.1, L-13, CB-5, CB-6, §17.2 |
| ICP-F02 | Progressive staging of commissioning-only PQR entries | §7.4 (g), §12.1, CB-4, §17.2 |
| ICP-F03 | Operational restart-prevention bootstrap: stand-restricted v1 before floor | §7.5, §10.7, §10.8, L-10V, L-17, CC-2, §17.2 |
| ICP-F04 | Instrumentation methodology, allocated to PREP-A, CA-5 and procedure preparation | §10.5, §10.6, CB-3, §12.8 |

**1.5 Identifiers used in this plan.** These label plan elements; they are not requirements and
not backlog items.

| Prefix | Meaning | Defined in |
|---|---|---|
| WP-00 … WP-08 | Work packages (capability grouping of the 55 required issues) | §6 |
| INC-1 … INC-13 | Offline implementation increments (the default assignment and PR units) | §6.4 |
| GOV-A | CAD governance transition action | §9 |
| PREP-A | Procedure-preparation assignment for Campaign A | §21 |
| PC-0 … PC-6 | Physical power and motion configurations | §11.2 |
| OC-B, OC-F | Stop operating configurations: bench and floor | §10.8 |
| F1, F2, F3, RP | DD-01 functions (isolation, start-up states, emergency stop) and the restart-prevention property | §10.1 |
| CA-n, CB-n, CC-n, CD-n | Activities of physical campaigns A, B, C and D | §11, §12 |
| L-n | Rows of the physical safety prerequisite ladder | §12.2 |
| D0 … D3 | Deployment checkpoints | §15 |
| PQR v0 … v3 | Stages of the physical qualification record (actual version numbers increase monotonically) | §17 |
| H-n | Owner hold points | §7.5 |
| OD-n | Owner planning decisions (resolved) | §4 |
| EQ-n | Owner commissioning equipment (availability resolved) | §12.8 |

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
| **This plan (approved)** | Execution sequence, campaign structure, procedure frameworks, authorization and evidence formats, commissioning gates |
| Source code and firmware | Implemented behaviour |
| Test and qualification records | Demonstrated behaviour |
| Historical bench records | Configuration-limited historical evidence only (§18.6) |

Where this plan and a design disagree, the design governs and the disagreement is reported to the
owner. The two points where this plan interprets rather than repeats an approved source,
progressive PQR versions (§17.2) and the arrangement for Billie in MV-01 (§17.5), were put to the
owner and approved as OD-01 and OD-05 (§4); neither changes a design.

**2.5 Roles.** The owner is the hardware engineer and the decision authority, and performs or
directly supervises every physical activity. Claude Code performs repository engineering inside
explicitly authorized assignments. ChatGPT performs independent engineering review. No role other
than the owner authorizes a physical activity, accepts a calibration, accepts a PQR version,
changes the CAD governance state or merges.

---

## 3. Accepted execution baseline

Verified on 2026-12-06 by inspection (not a re-audit), and re-checked on 2026-12-07 for
Revision 1 (`origin/main` unchanged at `270dfc4`; Revision 1 changes only this document):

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

**Owner planning decisions approved for Revision 1 (2026-12-07, ICP Prompt 1B).** Each is a
planning basis. None authorizes the activity it concerns: resolution of a planning decision is not
authorization to execute, and each activity keeps its own authorization and hold point (§7.5, §12.1).

| ID | Decision | Realized in | Execution hold points that remain |
|---|---|---|---|
| OD-01 | Progressive PQR: commissioning-only (v0); restricted `MANUAL` (v1); restricted `MISSION` for integrated verification with Billie excluded from the operating area (v2); restricted operational `MISSION` before physical MV-01 (v3). Stages are logical; record version numbers increase monotonically and a stage may hold several versions. All motion authorization conditions, configuration matching, physical prerequisites and evidence acceptance requirements are preserved | §17.2, §17.8 | Owner acceptance of each version (H-3, H-4, H-7, H-8, H-9) |
| OD-02 | DD-01 Route A + D with branch protection as the preferred planning basis: PCB RevA, L298N and existing firmware retained where technically appropriate; external motor-branch isolation and stopping preferred; defined inactive bridge input states; justified fallbacks kept. Topology, parts, values, ratings, protection coordination and mounting remain subject to inspection, analysis and H-2. Authorizes no procurement or installation | §10.3, §10.4 | H-2 (design record); CA-4 (procurement and installation, own authorization) |
| OD-03 | Independent emergency stopping is qualified for the restricted, supervised MVP envelope: electrical suitability, independence from software stopping, stopping time and distance, accessibility, restart prevention, operating restrictions. The motor-branch switch is a candidate, not a qualified stop. Qualification for unrestricted autonomous operation is not part of the MVP | §10.1, §10.7, §10.8, L-17, §17.2, §19 | H-2, H-4, H-5 |
| OD-04 | Motor Nano firmware identity by controlled installation of RevB from a recorded commit with a documented build environment; read-back optional; Sensor Nano identity established before any PQR that depends on it; Motor Nano RevA prohibited on PCB RevA; any RevB correction needed for negative feedback or a safety defect separately authorized and verified. Authorizes no flashing | CB-1, §10.9 | Flashing authorization (CB-1); any correction |
| OD-05 | A physical barrier keeps Billie out of the robot's operating area during initial physical MV-01, preferred over a second person holding her; visibility, standoff and the MV-01 criteria preserved; passive steps with the motor branch isolated and verified may include her; free operation near her stays a future objective (DFR-03) | §17.5, §16.5 | PQR v3 restriction (H-9); MV-01 authorization |
| OD-06 | GOV-A as the method of the transition to `phase-minus-1`, with the added safeguards of §9.4; `ebr-strict` through INC-1 and INC-2; GOV-A executed only in a later, separately authorized governance assignment; superseded protected launch files retained in place under conditions; the manually-dispatched guard matter handled inside a future authorized CI assignment | §9 | GOV-A authorization; ruleset actions by the owner |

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

Firmware (`firmware/motor_nano/RevB`, `firmware/sensor_nano`) is retained (OD-02, OD-04). The
firmware proposals FW-1 to FW-7 (SW §12.5) are not authorized and nothing in this plan depends on
them. A localized RevB correction is planned only as a conditional route, if commissioning shows it
necessary for negative feedback (§10.9) or restart prevention (§10.7); it needs its own owner
authorization and a new firmware identity.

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
certain in INC-11 (`nav2_params.yaml`); at the package split, a check that the OD-06 retention conditions hold (§9.6).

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
| WP-00 | An approved plan | #63 | EBR baseline | — | Owner approval | Review and acceptance (OD-01 to OD-06 resolved, §4) |
| WP-01 | Interfaces, configuration, identity, records, profiles, simulators and test tiers that all other software uses | #13, #82, #94, #95, #96, #97, #98, #101, #102, #104 | Approved ICP; SW §10, §24, §26, §30, §31 | E1, E2; E6 for #101 | GOV-A before Tier 2 edits; H-6 (OD-06 retention conditions checked at the package split) | Ruleset action in GOV-A |
| WP-02 | A motion chain in which no non-zero motor command exists without a valid lease, and the tools to commission it | #43, #44, #71, #72, #73, #88, #89, #90, #91, #100, #103 | INC-1, INC-2; SW §12, §13, §14, §23 | E1, E2 | — | None beyond review |
| WP-03 | Perception back-ends and the authoritative dog state | #77, #78, #79, #83, #84 | #94, #98, #100, #101 deliverables; SW §18–§21 | E1, E2, E4 | — | Labelling of captured data (§8.6) |
| WP-04 | State estimation, navigation chain, routes and dog-aware motion constraints | #9, #11, #74, #75, #76 | Supervisor and lease; estimator output; GOV-A | E1, E2, E3 | GOV-A | Route and zone definition for the home |
| WP-05 | Operator interaction, mission management and reports | #8, #51, #85, #86, #87, #92, #93 | Supervisor, routes, estimator, record store | E1, E2, E3 | — | Console usability feedback |
| WP-06 | Safe hardware, identified firmware, verified wiring and subsystem characterization | #45, #52, #53, #64, #65, #66, #67, #68, #69, #70 | Approved ICP; activity authorization per activity; D1 for device-commanding work | E5 (and E1/E2 for #66) | H-1 to H-5 | Performs every activity; accepts results and calibration |
| WP-07 | Subsystem capability and integrated behaviour evidenced on the robot | #57, #80, #81, #99, #105 | D1 (E5 parts), D2 and PQR v1/v2 (E6 parts) | E5, E6; E7 for one objective of #105 | H-7, H-7F, H-8 | Performs and supervises; accepts PQR versions |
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
| INC-1 | Interfaces, configuration core and build tier | #94 (V2 definitions, added beside the legacy ones); #95; #96; #104 (ROS build and E1 tier in CI) | V2 `billiebot_interfaces` with version constant; `billiebot_common` (resolver, schemas, identity hash, accepted-calibration and override handling); CI job that builds the workspace and runs unit tests | E1 | Everything |
| INC-2 | Simulator infrastructure, mocked-integration tier and runtime identity | #102 (simulators and fault injection); #104 (E2 harness, SVO evidence report); #98 | `billiebot_sim` with Motor Nano and Sensor Nano simulators and fault injection; E2 harness in `billiebot_tests`; per-SVO evidence report; identity publication. Simulator delivery is infrastructure: it verifies no production driver | E1, E2 | Driver and safety E2 evidence |
| **GOV-A** | CAD governance transition | — | `enforced_mode: phase-minus-1` under the procedure of §9.4, in its own authorized assignment | — | Tier 2 edits |
| INC-3 | Base drivers and kinematics | #71, #43, #72 | Protocol and parser libraries; `motor_nano_driver`; `sensor_nano_driver`; `diff_drive`. The motor driver refuses non-zero commands without a valid lease and PQR qualification, which do not yet exist, and no profile manifest includes it (§6.5) | E1, E2 (protocol, parser and driver-state objectives) | Safety core; battery; commissioning tools |
| INC-4 | Safety core | #88, #89, #73 | `safety_supervisor`, `motion_arbiter`, lease and envelopes, base status and motion-consistency faults; E2 evidence of the lease chain end to end | E1, E2 | PQR, operator, navigation, mission |
| INC-5 | Battery, faults and PQR enforcement | #44, #90, #91 | `battery_monitor`; fault classes and latching; PQR schema, resolver match, condition C6 (the PQR file is not an input of the configuration identity it is matched against, §17.8); activity-authorization check with distinct zero (`m 0 0`) and non-zero `m` permissions; E2 evidence of every PQR refusal path | E1, E2 | Commissioning tools; PQR v0 |
| INC-6 | Host package split, profile manifests, device rules, base commissioning tools | #97; #103 (framework, Motor Nano and Sensor Nano tools); #66 (IG-105); #82 (profile exclusions) | `bringup_jetson`, `bringup_pi`; six manifests with closures; device rules by port path and advisory lock; `sensor_tests_jetson` base tools with evidence output; Motor Nano tool stop semantics and re-arm confirmation (§10.7); the tool issues exactly the authorized zero command and refuses every non-zero `m` unless its entry and the PQR VO-06 qualification permit it (§12.1) | E1, E2 | **D1a**; CB-2 to CB-7 |
| INC-7 | Records, readiness and time | #13, #100, #101 (offline part) | `billiebot_reporting` store, forwarder and spool; node status and start-up readiness; degraded-operation handling; clock-offset measurement and freshness checks | E1, E2 | Perception, mission outcomes, reports |
| INC-8 | Perception back-ends and perception commissioning tools | #77, #78, #79; #103 (RGB-D, lidar, thermal and audio tools with explicit capture) | `perception_rgbd`, `perception_thermal`, acoustic monitor; `sensor_tests_pi`; capture manifests | E1, E2, E4 | **D1b**; CB-8 to CB-10; data collection |
| INC-9 | Dog-state estimation and fusion | #83, #84 | `dog_state_estimator` on the Jetson; fusion, tracking, motion classification; replay harness cases on synthetic and historical data (labelled-data E4 evidence follows collection, §8.6) | E1, E2, E4 | Proximity hold; mission |
| INC-10 | Operator gateway, console and supervision session | #51, #92 | `billiebot_operator` gateway and console; session and heartbeat; hold-to-run manual source | E1, E2 | Manual mode; SC-16 preliminary on the workstation |
| INC-11 | State estimation, navigation chain and routes | #74, #75, #9 | Transform ownership and localization validity; smoother and collision monitor; envelope-generated limits; map identity and validated routes; E3 navigation scenarios — all on provisional values | E1, E2, E3 | Navigation in E3 |
| INC-12 | Dog-aware motion constraints and mission core | #11, #76, #85, #8 | Proximity hold; keep-out source; bounded recovery without reversing; request path; `mission_manager` state machine; removal of obsolete mission code | E1, E2, E3 | Missions in E3 |
| INC-13 | Mission completion, reports and simulated MV-01 | #86, #87, #93; #106 (E3 SVO-SYS-003, E1 SVO-SYS-012); #82 (closure); #104 (replay cases) | Outcomes, budgets, cancellation; observation and repositioning; daily report; the MV-01 scenario in Gazebo; complete fault-injection suite | E1–E4 | **D2 candidate**; Campaign C |

Rules for increments:

1. **One assignment at a time**, each explicitly authorized by the owner (CLAUDE.md). The table is
   the default order; the owner may authorize a different order that respects §7.
2. An increment whose pull request would be too large to review well is delivered as two pull
   requests inside the same assignment. Expected for INC-1 (interfaces and build tier; then
   configuration) and INC-8 (Jetson; then Pi).
3. Issues are not split across increments except where the table says "(portion)". #82, #94, #96,
   #102, #103 and #104 span increments or later campaigns because their content follows the code
   or evidence they concern; each stays one issue with its own criteria and stays open until every
   portion is evidenced (§18.5).
4. **No increment needs hardware or waits for physical characterization.** Software is built and
   verified with provisional or synthetic values (§8.5). Measured results enter later as accepted
   calibration or parameter changes (§14) with regression (§16.4); they gate physical activities,
   PQR versions and the E4–E7 evidence that needs them, never the merge of an increment.

### 6.5 Build integrity and avoiding rework

Every accepted merge leaves a workspace that builds, passes its tests and is internally
consistent:

- **New code is written in its target package from the start.** The 19-package structure of SW
  §10.3 is created incrementally: a package appears when its first node is written. No code is
  written in a package that the design removes or splits.
- **The existing workspace keeps building at every merge**, enforced by the CI build job from
  INC-1 onward.
- **Interfaces coexist during replacement.** INC-1 adds every V2 message of SW Appendix A beside
  the legacy definitions; legacy nodes keep compiling against the legacy definitions. A legacy
  definition is deleted only in the increment that removes or migrates its last consumer (expected:
  base in INC-3, perception in INC-8, cognition in INC-9, mission in INC-12 and INC-13). #94 stays
  open until the last deletion. A later change to a V2 message is an interface version change and
  is reviewed as such.
- **Legacy nodes are replaced, then removed, in the same increment** that delivers their successor,
  never before. Legacy packages are never part of a V2 profile and are not used for physical work
  (§12.1).
- **Incomplete code cannot command hardware.** Until INC-6 no V2 package is in any physical-profile
  manifest and no device rule exists, so no V2 node reaches a device. From INC-3 the motor driver
  refuses a physical device path in a non-physical profile (V2-SIM-003), refuses non-zero `m`
  without a valid lease (whose only source arrives in INC-4) and without the PQR direction and
  sign qualification (V2-MOB-016, default refuse). Commissioning tools refuse to start without a
  matching activity authorization (INC-6).
- **Unfinished safety, lease and PQR functions are not represented as complete.** A capability
  whose source does not exist reports *unavailable* in node status and supervisor readiness; issue
  criteria are ticked only with evidence; the per-SVO report lists every objective without evidence.
- **E2 evidence is taken in the increment in which every production interface and enforcement
  mechanism it depends on exists:**

| E2 evidence | Increment |
|---|---|
| Simulator behaviour and fault injection (infrastructure) | INC-2 |
| Protocol, parser and driver-state objectives against the simulators | INC-3 |
| Lease gating end to end; supervisor transitions; arbitration; motion-consistency faults | INC-4 |
| PQR refusal paths (SVO-SAF-022, -023, SVO-MOB-016, SVO-PWR-013); battery policy; fault latching | INC-5 |
| Profile isolation, device rules, tool refusal without authorization; zero versus non-zero `m` permission in the Motor Nano tool | INC-6 |
| Complete fault-injection suite; simulated MV-01 | INC-13 |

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
activities). They meet at the deployment checkpoints. Campaign A needs no software and starts as
soon as the plan is accepted and the activity is authorized.

Solid edges are prerequisites. Dashed edges carry physical results into parameter refinement and
evidence: **physical characterization never gates an offline increment.** INC-9 to INC-13 are
implemented and verified on provisional and synthetic values; accepted measured values refine
parameters afterwards (§14) and are re-verified by regression (§16.4, §17.8).

```mermaid
flowchart TB
  P0["ICP approved (#63)"]

  subgraph SW["Offline software lane (development container, E1–E4)"]
    direction TB
    I1["INC-1 interfaces, configuration, build tier"]
    I2["INC-2 simulators, E2 tier, identity"]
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
    I1 --> I2 --> I3 --> I4 --> I5 --> I6 --> I7 --> I8 --> I9 --> I10 --> I11 --> I12 --> I13
  end

  GA["GOV-A CAD mode transition<br/>(separate governance assignment)"]
  I2 --> GA
  GA -->|"before the first Tier 2 edit:<br/>INC-3 if its optional clean-up is authorized,<br/>INC-11 at the latest"| I11

  subgraph PH["Physical lane (owner; each activity separately authorized)"]
    direction TB
    CA["Campaign A: CA-1 to CA-3 inspection,<br/>CA-5 instrument and supply readiness,<br/>DD-01 design record (H-2), CA-4 installation"]
    CB0["CB-0 target inventory<br/>CB-1 firmware identity"]
    CBa["CB-2 to CB-4 roles, battery,<br/>rails (motor branch open)"]
    CBm["CB-5 to CB-7 motor safety,<br/>polarity, drive characterization"]
    CBb["CB-8 to CB-10 lidar, RGB-D, thermal,<br/>audio; passive data collection"]
    CC["Campaign C integrated verification (E6)"]
    CD["Campaign D PQR v3, physical MV-01 (E7),<br/>owner disposition"]
    CA --> CB0 --> CBa --> CBm
    CBa --> CBb
    CBm --> CC
    CBb --> CC --> CD
  end

  PR["Parameter refinement:<br/>accepted calibration and<br/>parameter changes (§14)"]
  E4["E4 replay evidence on labelled data<br/>(#80, #81, #83, #84)"]

  P0 --> I1
  P0 --> CA
  I6 -->|"D1a + PQR v0 initial<br/>(no motor commands)"| CBa
  CA -->|"H-3"| CBm
  I8 -->|"D1b"| CBb
  I13 -->|"D2 + PQR v1, v2"| CC
  CC -->|"§17.8 review, D3 + PQR v3"| CD
  CBa -.-> PR
  CBm -.-> PR
  CBb -.-> PR
  CC -.-> PR
  CBb -.->|"labelled data"| E4
  PR -.->|"accepted values before<br/>PQR versions and D3"| CC
```

Mapping to the thirteen stages of the assignment:

| Stage | In this plan |
|---|---|
| 1 ICP approval and preparation | #63; OD-01 to OD-06 resolved (§4); equipment availability resolved (§12.8); PREP-A (§21) |
| 2 CAD governance transition | GOV-A, a separately authorized assignment after INC-2 and before the first assignment needing a Tier 2 edit (§9.3) |
| 3 Foundational offline software | INC-1, INC-2 |
| 4 Early hardware inspection and DD-01 preparation | Campaign A, including CA-5, in parallel with INC-1 to INC-5 |
| 5 Offline mobility and safety | INC-3, INC-4, INC-5 |
| 6 Offline perception, navigation, mission | INC-7 to INC-13 |
| 7 Commissioning tools available | INC-6 (D1a), INC-8 (D1b) |
| 8 Subsystem commissioning and characterization | Campaign B |
| 9 Accepted calibration and configuration integration | §14, continuous from CB-3 onward |
| 10 Target deployment qualification | D1 (commissioning profiles), D2 (operational profiles), CC-1 |
| 11 Integrated physical verification | Campaign C |
| 12 Restricted operational qualification | §17.8 review; PQR v3 (CD-1) |
| 13 Physical MV-01 and MVP acceptance | CD-2, CD-3, §19 |

### 7.3 Critical path, parallel work and integration checkpoints

**Critical path to the first motor command:**
INC-1 → INC-2 → INC-3 → INC-4 → INC-5 → INC-6 (D1a) → CB-5, with, in parallel and required before
CB-5: CA-1 and CA-2 (H-1), the DD-01 design record (H-2), CA-4 installation, CA-5 readiness of
the supply and instruments, CB-1 firmware identity and the PQR v0 version carrying the CB-5 entry
(H-3). The commissioning tool, the PQR enforcement and the DD-01 hardware are all prerequisites of
the first powered motor activity; none can be replaced by other software (§12.1).

**Critical path to MV-01:** … → INC-13 (D2) → CC-1 → CC-2 → CC-3 → CC-5 and the §17.8 review →
PQR v3 → CD-2.

**Independent or interleavable:**

- Campaign A needs no software and no power to the robot; CA-5 uses the supply and instruments on
  test loads only.
- CB-0 (target inventory) and CB-1 (firmware identity) need no V2 software.
- INC-7 to INC-13 do not depend on Campaign B results.
- Passive data collection (CB-9, CB-10) runs in the background from D1b while INC-9 to INC-13
  are developed. Naturally occurring barking cannot be scheduled, so this collection starts as
  early as possible. It is the main reason perception (INC-8) is placed before the operator and
  navigation increments.
- SC-16 (console heartbeat with the browser in the background) is first measured on the owner's
  MacBook Pro against the development container (D0) after INC-10, and confirmed on the home
  network in CC-1.

**Hardware procurement and modification dependencies:** the DD-01 parts, including any
floor-configuration stop element (§10.8), after H-2; any fuse or switch replacement that VO-14 or
VO-15 shows to be necessary (H-1). No general equipment procurement is planned (§12.8); an
accessory found necessary is identified at the procedure-preparation or design hold point that
needs it. Campaign A is started first so that the long-lead items are known early.

**Measured parameters needed by downstream physical activities and PQR versions**: §14.3.

**Integration checkpoints:** D1a, D1b, D2, D3 (§15); the simulated MV-01 at the end of INC-13.

**High-risk integration points:**

| Risk | Why | Mitigation in the plan |
|---|---|---|
| Raspberry Pi 5 container platform | Unrecorded host system; device pass-through unevidenced | CB-0 early; Pi commissioning profile qualified at D1b before anything depends on it |
| First closed-loop motion | The corrected J4 may have reversed motor actuation relative to encoder feedback inside the Motor Nano's own PID loop; host-side sign calibration cannot correct that (§10.9) | Open-loop polarity determination in CB-5; no closed-loop command until internal negative feedback is accepted (H-4); correction route separately authorized |
| Motor-power restoration after a stop | The RevB velocity-form PID accumulates output to full PWM while commanded without measured motion and can retain it (§10.7) | Restart-prevention design and verification before relying on F1 or F3 (§10.7, L-10V) |
| Undefined bridge input states at reset | No pull-downs; enables jumpered | F2 evidenced with oscilloscope levels and logic-analyser timing in every state before any motor command (CB-5) |
| Stop accessibility on the floor | A robot-mounted switch may not be reachable without following the robot | Stop operating configurations OC-B and OC-F (§10.8) |
| Timing margins on the Jetson | All AN-08 values are conditional estimates | SC-01 measured in CC-1, CC-2 and CC-3; DFR-01 and DFR-02 promotion triggers apply |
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

**(b) E6 evidence that needs an operational mode.** E6 is "the assembled robot under the
operational profile" (SW §31.2). In the operational profile, motion exists only in `MANUAL` or
`MISSION`, and each requires the PQR to authorize that mode (C6). A commissioning activity
authorization does not help: it covers only commissioning-profile tools. Yet the E6 objectives
of #105, #57 and #99 that involve motion are part of the evidence for the PQR that authorizes
`MISSION` for MV-01. A single PQR acceptance immediately before MV-01 would be circular.
Resolution: progressive PQR versions, each authorizing only what the evidence existing at that
moment supports, with explicit entry criteria (§17.2). Approved by the owner as **OD-01**.

**(c) VO-06, internal feedback polarity and the first closed-loop command.** VO-06 includes
"negative-feedback behaviour" and is required before any non-zero `m` command (V2-MOB-016). The
zero command `m 0 0` (zero output, controller-state reset) is not a motion command and is permitted
wherever an entry lists it (§12.1). The PID loop runs
inside the Motor Nano; whether it is negative depends on the physical pairing and signs of each
firmware motor channel and its encoder channel, not on any host-side value. It is established
from open-loop `o` commands and encoder reads alone (§10.9) in CB-5. If it is positive, closed-loop
commands (non-zero `m`) stay prohibited until a separately authorized hardware or firmware correction is made and
the open-loop determination is repeated; host-side sign calibration is never used to "fix" it. The
first `m` command is a later, separately authorized step (CB-6).

**(d) Component suitability and the current measurements that confirm it.** The DD-01 parts and the
motor path must be suitable before the first motor energization, yet measured motor current (VO-09)
comes from that energization and later tests. Resolution: five stages (§10.4) — preliminary
suitability from documented ratings and analysis (H-2); protected initial energization on the
current-limited supply (CB-5); open-loop current measurements (CB-5, input to H-4); protected
closed-loop characterization (CB-6 on the supply); final measured-load confirmation on the battery
(CB-6, H-5). No stage requires evidence that only a later stage produces, and none starts without
the preliminary suitability and protection of the stage before.

**(e) VO-24 and the distribution on any source.** The partial-power evaluation is required before
integrated battery-powered tests that expose those conditions, and every battery power-up exposes
them; it is therefore done first, on the laboratory supply (CB-3). The supply removes the battery's
fault energy but not the reliance on the fuse holder, switch, terminals, conductors and connectors
that carry the current: their suitability (L-4a, L-5) gates every powered activity through them,
whatever the source (§12.2).

**(f) Verifying a newly installed safety function (bootstrap).** F1 and F2 can only be verified
powered, but no powered motor activity may rely on them before they are verified. Resolution: the
verification activity itself (CB-5) relies on independently established conditions — the
unpowered installation checks (CA-4), preliminary component suitability (L-14a), the supply's
current limit, OVP and output switch, the branch fuse, the robot secured with the wheels off the
floor, the oscilloscope and logic analyser, and its own authorization — and it orders its steps so
that each relies only on what is already verified: input states first with the motor branch open,
then with motor power present and no command, then F1, then open-loop bursts. Activities after
CB-5 rely on the accepted verification (L-10V, L-11).

**(g) Staged commissioning-only entries.** CB-2 and CB-3 command no motor and run with the motor
branch open. Their PQR v0 entries form the first v0 version, accepted once D1a and their own
preconditions exist; they do not wait for DD-01 installation or any motor-safety verification.
CB-4 runs on the battery and depends on the CB-3 partial-power evaluation, so its entry follows in a
later v0 version (or is staged in its authorization) once L-4b and L-8 are accepted. Later entries
follow the same rule (§12.1, §17.2); no activity becomes executable because another one is
authorized in the same version.

**(h) Release identity and PQR acceptance.** The PQR must name the configuration it applies to
before acceptance, yet the release that carries the accepted PQR is a later commit. Resolution:
the PQR names configuration and firmware identities that exclude the PQR file itself; the release
tag differs from the evidenced candidate only by the PQR file and non-deployed documentation,
checked by diff (§17.8).

No inconsistency was found that needs a change to an issue or a design.

### 7.5 Owner hold points

| ID | Hold point | Before |
|---|---|---|
| H-1 | Review of Campaign A findings: VO-14 and VO-15 conclusions; any replacement need | Any powered activity through the distribution components, from any source (L-4a, L-5); for the fuse's DC interrupting capability, any battery-powered activity (L-4b) |
| H-2 | DD-01 design record accepted: F1, F2, restart prevention, F3 candidate for each stop operating configuration (OC-B, OC-F), preliminary component suitability, branch protection, measurement insertion points | Procurement and installation (CA-4) |
| H-3 | DD-01 installation verified unpowered (at least the OC-B elements); CA-5 readiness of the supply and instruments used; PQR v0 version with the CB-5 entry | First energization of the motor branch (CB-5) |
| H-4 | F1 and F2 verified; restart prevention verified for open-loop commands; VO-06 accepted, including internal negative feedback on both channels; open-loop current within preliminary suitability; PQR v0 version with the CB-6 entry | First non-zero `m` command (CB-6) |
| H-5 | VO-09 complete and DD-01 component suitability confirmed at measured load; battery calibration and policy thresholds accepted; drive characterization (VO-07, SC-03, SC-04) accepted; F3 qualified for the restricted, supervised envelope in OC-B and OC-F (OD-03) | PQR v1 |
| H-6 | OD-06 retention conditions verified at the INC-6 review: superseded protected launch files outside every V2 manifest; V2 entry points include the protected description launch | Merge of INC-6 |
| H-7 | First PQR v1 version accepted (`MANUAL`, restricted to PC-4 and OC-B: stage B of §17.2) | CC-2 step 1 |
| H-7F | Operational-profile restart-prevention evidence from CC-2 step 1 accepted; PQR v1 version adding floor operation (OC-F) accepted (stage C of §17.2) | CC-2 floor steps |
| H-8 | PQR v2 accepted (`MISSION`, verification conditions) | CC-3 |
| H-9 | PQR v3 accepted after the §17.8 evidence review | CD-2 |
| H-10 | Owner operational validation disposition | MVP acceptance |

Each PQR version and each activity authorization is also an owner acceptance (§12.1); the table
lists only the points where the plan concentrates owner decisions.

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
- Operational profiles launch physical devices only; a device or its data that is unavailable is
  reported as an explicit unavailable or invalid state. Startup and fault-injection verification
  with simulators belongs to the CI and simulation profile (E2, E3); E6 conditions are created
  physically (§16.5).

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
| Preliminary accepted value | Owner file, accepted through its normal change class on partial evidence and marked *preliminary* in the evidence record | Only within a PQR stage whose restrictions compensate for it; superseded by the final value (§17.2) |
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
never committed (SW §24.10). In an E6 session under the operational profile (CC-4, CD-2) the
reference comes from independent observation — the owner's annotation, made live or from an
external recording made with a separate device and held outside the repository; the operational
profile never enables raw image, audio or thermal recording. Billie is never provoked and no distressing sound is played to her:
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

- `ebr-strict` is retained through INC-1 and INC-2 (OD-06).
- GOV-A is executed only under a **later, separately authorized governance assignment**, as its
  own pull request, after INC-2 and before the first implementation assignment that requires a
  protected Tier 2 change: INC-3 if the owner authorizes its optional `base_driver.yaml` clean-up,
  otherwise INC-11 at the latest.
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

**Steps** (with the safeguards of OD-06).

| # | Actor | Action | Evidence |
|---|---|---|---|
| 1 | Owner | Authorizes the GOV-A governance assignment, separate from any implementation assignment | Recorded authorization (§12.1) |
| 2 | Claude Code | Prepares the pull request with the scope above and nothing else; confirms that the ruleset supports a pull-request-only bypass for the repository administrator role (read-only inspection). If it does not, the procedure stops and the owner decides | Diff limited to the listed files; ruleset inspection |
| 3 | Claude Code | Runs locally and attaches: (a) guard with `--base-ref origin/main` — expected **FAIL with `GOV-01` as the only failed check**, its message naming `enforced_mode` as the only differing key; (b) guard in the new enforced mode without `--base-ref` — PASS; (c) guard with `--mode ebr-strict` — PASS (proves no protected file changed); (d) the guard mutation tests — pass | Command outputs in the PR |
| 4 | CI | `guard` fails on the pull request. The JSON result shows `GOV-01` only. Later steps of the job do not run after the guard step fails; (d) above and step 10 cover them | CI run |
| 5 | ChatGPT | Independent review confirms scope and evidence, naming the reviewed head commit | Review record |
| 6 | Owner | States in the pull request that the change is approved as a CAD governance action, naming the reviewed head commit | Owner comment |
| 7 | Owner | Before touching the ruleset: exports the ruleset configuration as the restoration reference; confirms that no other pull request will be merged until step 10 (no unrelated merge in the window); confirms that the pull request head equals the reviewed commit and that `main` has not moved since the checks of step 3 | Ruleset export; recorded SHAs |
| 8 | Owner | Adds one temporary bypass actor (repository administrator role, **pull requests only**) to "main: CAD baseline guard required" | Ruleset history |
| 9 | Owner | Re-confirms the head commit immediately before merging; merges this pull request using the bypass; **immediately removes the bypass actor**. If the attempt is abandoned at any point after step 8, the bypass is removed at once and nothing is merged | Merge record; rule insights show one bypass |
| 10 | Claude Code or owner | Verifies: the ruleset equals the step 7 export (no bypass actors, active, `guard` required); `main` received only the governance merge during the window; the push run of `guard` on `main` passes in `phase-minus-1` (all steps, including the mutation tests); the complete guard passes locally on the resulting `main` both in `phase-minus-1` and with `--mode ebr-strict`; both CAD tag identities and the anchor are unchanged; the protected semantic fields are unchanged (Tier 2 semantic checks pass); the next ordinary pull request shows `GOV-01` passing | Outputs attached to the merged PR |

**Stop conditions.** Any failed check other than `GOV-01`; any file outside the scope; a `GOV-01`
message naming any key other than `enforced_mode`; a head commit different from the reviewed one;
any other merge pending or performed in the window; a ruleset that cannot express a
pull-request-only bypass. In each case the pull request is not merged and the ruleset is restored
to its export.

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

The method, with these safeguards, is approved as **OD-06**; only the owner changes the ruleset.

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

### 9.6 Superseded protected launch files (OD-06; hold point H-6)

Three Tier 2 launch files (`14_full_bringup.launch.py`, `pi.launch.py`,
`perception.launch.py`) belong to packages that the design splits. The guard's check `ANC-04`
requires the protected inventory to equal the anchored approval record, so removing or moving
them is not a policy edit that GOV-A could cover: it would need a new CAD baseline approval and tag.

Owner decision OD-06 for the MVP:

1. The three files **stay where they are**, superseded and unused, outside every V2 profile
   manifest. Under `phase-minus-1` they may receive non-geometric edits only.
2. Every V2 entry point obtains the robot description by including the protected
   `description.launch.py` (which stays in the retained `billiebot_description` package), so that
   the V2 launch architecture preserves the actual protected runtime geometry under the guard's
   description checks.
3. Re-homing the launch protection to the V2 entry points is an item for the **next CAD baseline
   revision** (a new tag), which the owner schedules; it is not MVP work.

H-6 is the check, at the INC-6 review, that conditions 1 and 2 hold.

### 9.7 Manually dispatched guard runs (OD-06)

The CI workflow passes `--base-ref` only on `pull_request` events. A manually dispatched run on a
branch evaluates no base reference, so it can produce a passing `guard` result that did not
evaluate `GOV-01`. Whether such a run can satisfy the required check for a pull request was not
tested (testing it would be an attempt to bypass the control). Disposition (OD-06): the workflow
is tightened, narrowly, inside INC-1, whose authorization is to cover it explicitly together with
the new ROS build and test job; no standalone assignment is created for it, and nothing is changed
by this plan.

---

## 10. DD-01 motor-safety implementation strategy

### 10.1 Functions and distinctions

DD-01 (Option A) retains the as-built hardware and leaves three functions to this plan. They are
distinct and are verified and qualified one by one; establishing one does not establish another.
Restart prevention (RP) is not a fourth HW function: it is a property that the F1 and F3
arrangements must have, named separately here because it needs its own design and evidence.

| # | Function | As built (HW §19.2) | Required before (HW §19.4, OD-03) |
|---|---|---|---|
| F1 | Independent motor-power isolation | Not provided: the motor branch (`#3.11A/#3.12A` → J5) has no switch or fuse | Installed before the motor branch is first closed (CB-5); verified before any later activity relies on it |
| F2 | Defined start-up and reset states of the bridge inputs | Not provided: no pull-downs on IN1–IN4; ENA/ENB hard-jumpered | Verified in CB-5 before any motor command |
| F3 | Qualified independent emergency stop | Not provided | **Within the MVP (OD-03):** qualified for the restricted, supervised envelope, per stop operating configuration (§10.8), before any operational motion (PQR v1). Qualification for unrestricted autonomous operation remains the HW §19.4 prerequisite and is outside the MVP |
| RP | Restart prevention and re-arm: no motion on restoring motor power or resetting a stop actuator; motion only after explicit re-authorization | Not provided; RevB retains motion state while motor power is absent (§10.7) | Verified with F1 for the command types each activity uses (L-10V); part of the F3 qualification |

Preserved without exception: a software stop is not isolation; the firmware watchdog is not
isolation; the master switch is not a qualified emergency stop; J5, J6 and the battery connector
are never opened or mated energized and are never a hazard response; there is no motor-power
feedback, and motor-power status is never inferred from software state.

### 10.2 Alternatives evaluated

| Alt. | Arrangement | F1 | F2 | F3 and RP | Compatibility and effort | Residual limitations |
|---|---|---|---|---|---|---|
| A | Manually operated, direct-break, DC-rated latching switch in the **positive conductor of the motor branch**, between Block #3 and J5 (in harness H-J5), on the robot | **Yes** | Partly: allows "motor power applied last, removed first"; does not define input states | **Candidate** for the bench configuration: independent of firmware and of both computers. Resetting the actuator *is* restoring motor power, so RP depends on the bridge inputs being at zero at that moment (§10.7) | External harness part; no PCB or firmware change; low part count; simple verification | Position at power-up is procedural; operator must be at the robot; not commandable by software (none is assumed by SW §23.9) |
| B | Relay or contactor in the motor branch with a self-holding arm circuit, stop actuators in series in the coil circuit, a separate momentary arm control; drops out when the battery bus is lost | **Yes** | Stronger: motor branch open after every power-up by hardware | **Candidate**: resetting a stop actuator restores nothing (RP item 2); permits an operator-held stop station on a light, low-current cable (§10.8) | More parts; coil behaviour over the pack voltage range; coil suppression; contact DC rating; more verification. Allows a future auxiliary-contact feedback | Coil and contact failure modes; vibration; cable management |
| C | Solid-state high-side switch in the motor branch | Limited: typical failure is short-circuit; a body diode passes regenerated current back to the bus | No | Not suitable alone | Needs a drive and control design | Not galvanic isolation |
| D | Pull-down resistors on IN1–IN4, fitted outside the PCB (J3 harness or module input header), or at TP8–TP11 if VO-10 shows that is better | No | **Yes**, for every state in which the Nano pins are high-impedance (unpowered, reset, bootloader, enumeration, flashing) | No | Four resistors; no firmware change; values from the device datasheet and the VO-10 finding | Does not help when the Nano actively drives the inputs; that case is covered by F1, F3 and RP |
| E | ENA/ENB driven from spare Nano pins (D2, D4, D5, D8, D12) with pull-downs; jumpers removed | No | Yes, strongest: bridge disabled until firmware enables it | Possible stop on the enables | **Needs a firmware change** (separate authorization) and new wiring | Depends on bridge logic working; not power isolation |
| F | Firmware-independent stop switch acting on ENA/ENB | No | No | Candidate, logic-level | Jumper removal and wiring | Not isolation; depends on the bridge logic |
| G | Fuse in the motor branch; main fuse with a documented DC interrupting rating if VO-14 requires it | Protection only | — | — | One holder in the same harness as A | Protection is not a safety function of this list |
| H | New PCB revision integrating D, E and a branch switch | Yes | Yes | Yes | Design, fabrication, re-verification of the whole board | Unjustified unless A, B and D fail verification |
| I | Wireless stop acting on the motor branch | Via B | No | Only if it opens the branch on loss of signal and is qualified as such | Radio, battery and fail-safe design | Not the planning basis; may be evaluated at H-2 |

Sensor Nano input protection or power sequencing is a separate ladder item (VO-24, CB-3); the
isolation device does not address it.

### 10.3 Planning route (OD-02) and fallbacks

**Route A + D with branch protection (G position), built as one external motor-branch harness
assembly; PCB RevA, the L298N module and the RevB firmware retained.** Elements of B are added
where §10.7 or §10.8 require them for restart prevention or floor-configuration accessibility; they
are external to the PCB and consistent with OD-02. Final topology, parts, values, ratings,
protection coordination and mounting are fixed in the DD-01 design record at H-2.

| Function | Realized by | Verified in |
|---|---|---|
| F1 isolation | Switch A in the motor-branch positive conductor; and the contactor of a B element where adopted | CA-4 (unpowered); CB-5 (powered); each added actuator before the activity that relies on it |
| F2 start-up and reset states | Pull-downs D on IN1–IN4 **and** the operating rule "motor branch closed only after RevB is running and the driver or tool is in its inhibited state; opened before any reset, port open, USB change, flashing or shutdown" | CB-5, with oscilloscope levels and logic-analyser timing (§10.5) |
| RP | §10.7: RP-1 for the bench configuration; RP-2 expected for the floor configuration | CB-5 (open loop), CB-6 step 1 (closed loop), CC-2 step 1 (operational profile) |
| F3 emergency stop | Candidate: switch A for OC-B; the OC-F arrangement of §10.8 | CB-5, CB-6, CB-7; qualification record accepted at H-5 (OD-03) |
| Branch protection | Fuse position in the same harness; positive lead marked (both H-J5 leads are black today); a current-sensor insertion point used only de-energized | CA-4, H-1, H-2 |

Reasons: it satisfies IP-04 and OD-02; it needs no PCB rework and, unless §10.7 or §10.9 shows
otherwise, no firmware change; a direct mechanical break in the positive conductor also blocks
regenerated current from reaching the bus; and each function can be verified with measurements at
existing test points (TP1 for the motor supply, TP8–TP11 for IN1–IN4, TP2 for `+5V_LOGIC`).

**Fallbacks, with their triggers:**

| Trigger (found at) | Fallback |
|---|---|
| With A and D fitted, a non-zero input state, motor current or motion is observed in any start-up, reset or power-transition state, including motor supply present with the logic supply absent (CB-5) | B (motor branch open after every power-up by hardware) |
| RP cannot be demonstrated with RP-1 for a configuration (§10.7) | RP-2 (B element with a separate arm control); RP-3 only if the retained firmware state cannot otherwise be cleared |
| No robot-mounted actuator is reachable as §10.8 requires for a floor configuration | Operator-held stop station (B element) for OC-F |
| No switch or contactor with a documented DC rating suitable for the documented and measured current can be obtained in a mountable form (H-2, H-5) | B with a suitably rated relay or contactor |
| VO-10 shows the installed module's input circuitry prevents pull-downs from holding a valid low level | E, which requires a separately authorized firmware change |
| A, B, D and their fallbacks fail verification | H (new PCB revision), by owner decision |

### 10.4 Open information, staged component suitability and the design record

| Open information | Obtained by | Decision criterion | Hold point |
|---|---|---|---|
| Installed L298N module input circuitry, jumpers, diodes | VO-10 (CA-1) | Pull-down location and value: holds each input below the device's maximum low-level input voltage at the worst-case input current of the datasheet plus whatever the module adds; does not overload the Nano output | H-2 |
| Documented motor stall and rated current | VO-13 (CA-2) | Preliminary ratings of switch, contactor, fuse, conductors, connectors and current-sensor carrier; no rating is assumed here | H-2 |
| Conductor gauges, connectors and branch length | VO-15 (CA-2) | Fuse coordinates with the smallest conductor it protects | H-1, H-2 |
| Mounting positions of every stop actuator | CA-4 with a CAD check; §10.8 | Reachable as §10.8 requires; outside the lidar plane, the camera field and the approved footprint; added mass recorded. If the footprint or a sensor's visibility would change, it is a CAD matter (§9.5) and the position is changed instead | H-2 |
| Bridge behaviour with motor supply present and logic supply absent | CB-5 | Inputs at the inactive level; no motor current; no motion | H-4 |
| Retained firmware motion state at restoration | CB-5, CB-6 step 1 | §10.7 | H-4, H-5 |
| Measured running, start and stall current | VO-09 (CB-5, CB-6) | Stages 3 to 5 below | H-4, H-5 |
| Stopping distance and time when each stop actuator is operated at envelope speed | CB-7 | Recorded; basis of the F3 qualification record and of the PQR restrictions | H-5 |

**Staged component suitability (ICP-R03 A).** Each stage requires only evidence that an earlier
stage produced, and no stage starts without the protection the earlier stage established.

| Stage | Basis | Established in | Gates |
|---|---|---|---|
| 1 Preliminary suitability | Documented ratings (motor rated and stall current, VO-13; L298N datasheet; switch, contactor, fuse, holder, conductor, connector and current-sensor carrier ratings) and analysis (worst-case stall current of both motors at the maximum supply voltage from the documented winding data; closing transient) | DD-01 design record, H-2 | Procurement, installation; first energization (L-14a) |
| 2 Protected initial energization | Supply current limit and OVP below the preliminary rating of every part in the path; branch fuse fitted; wheels off the floor; F2 verified with the branch open first (§7.4 f) | CB-5 | Open-loop bursts |
| 3 Initial open-loop current | Branch current on the oscilloscope through the ±10 A ACS724; supply read-back; heatsink temperature | CB-5 | H-4 |
| 4 Protected closed-loop characterization | Same protection on the supply; lowest speeds first | CB-6 part 1 | Battery-powered motor activity (L-14b) |
| 5 Final measured-load confirmation | VO-09 complete on the battery: running, start and (protected method) stall current; bridge drop; temperature against time; each DD-01 part compared with the measured values | CB-6 part 2 | Sustained motor operation, F3 qualification, PQR v1 (L-14c, H-5) |

**Stop-device selection requirements** (no value is invented; the design record states the actual
figures): documented DC voltage rating at or above the full-pack bus voltage with margin for
regeneration; documented DC breaking current at or above the branch fuse rating and the documented
stall current of both motors together; suitability for inductive load documented, or a recorded
margin rationale; latching actuators that need a deliberate reset; for a B element, coil voltage
range covering the pack range, coil suppression, drop-out on loss of coil supply and an arm control
separate from every stop actuator; terminals suitable for the branch conductor.

**DD-01 design record.** Before H-2 a short design record is prepared (an authorized documentation
assignment under #65, after CA-1 and CA-2): selected parts with their documented ratings,
connection diagram, pull-down values with the calculation, preliminary suitability (stage 1), the
restart-prevention analysis and chosen route (§10.7), the stop operating configurations and
accessibility assessment (§10.8), mounting positions with the CAD check, measurement insertion
points, verification steps, and the owner's approval of the design for each function. It is kept
in `docs/engineering_records/`. Purchase and installation follow H-2 and are performed by the owner
under their own authorization (CA-4); installation may be staged (OC-B elements before CB-5, OC-F
elements before CB-7).

### 10.5 Verification of each function

| Function | Method (finalized in the CB-5, CB-6 and CB-7 procedures) | Evidence |
|---|---|---|
| F1 | With both computers and both Nanos powered: open each stop actuator in turn; measure TP1 decay on the oscilloscope; attempt an authorized open-loop command and observe no branch current; restore by the re-arm sequence (§10.7) and observe restoration. Repeat with motors running at the authorized maximum | Voltage and current records; tool command log |
| F2 | Wheels off the floor, laboratory supply. For each state — logic supply absent with motor supply present, Nano power-up and power-down, reset by port open, manual reset, bootloader interval, USB removal, enumeration and return, host shutdown — first with the motor branch open, then with it closed and no command: the oscilloscope records the actual voltage of each of IN1–IN4, ENA/ENB, `+5V_LOGIC` and TP1 across the transition (the logic analyser's input range, threshold and loading verified first, §12.8.4); the logic analyser records IN1–IN4, reset and the serial lines simultaneously for timing; branch current is recorded; each state is repeated over a number of trials fixed in the procedure. An absence of wheel motion or current alone is **not** accepted as evidence of defined input states | Per-state table of levels, durations and currents; captures; IN1–IN4 at or below the device's low-level maximum; ENA/ENB at the state the bridge configuration and the accepted DD-01 design define (asserted, as jumpered, unless the design changes them — they are not required to be low); no current, no motion |
| RP | §10.7 scenarios, with the logic analyser on IN1–IN4 while motor power is absent, before and during restoration | Per-scenario captures; serial and tool logs |
| F3 | Each stop actuator operated while the firmware continues to receive run commands and, separately, with the serial link removed: motors stop. Stopping time and distance from envelope speed on the floor (CB-7). Electrical suitability against measured current (stage 5). Accessibility per configuration (§10.8). RP evidence. Applicable operating restrictions stated | Qualification record accepted by the owner, stating the configurations and envelope for which it is qualified |

The PQR field "Electrical safety prerequisites" records each function as satisfied or not, with
its evidence reference and scope (SW §23.9). The PQR records status; it satisfies nothing.

### 10.6 Laboratory supply

The NANKADF programmable DC supply, 30 V, 10 A (EQ-1) is the source for initial electrical and
motor bench commissioning. Its ratings and behaviour are confirmed for the actual unit in CA-5;
none is assumed.

| Aspect | Definition |
|---|---|
| Scope | Initial integrated power-up and CB-0 (if not on the computers' own adapters); CB-2; CB-3 (voltage points across the range; partial-power evaluation); CB-5 (all); CB-6 part 1 (first closed-loop commands, counts per revolution, initial step responses) |
| Electrical configuration | Supply connected de-energized at the battery connection point, feeding the master switch, fuse and distribution (PC-2). Voltage within the pack range; OVP set just above the test voltage; current limit set, per procedure, to the lowest value that permits the activity, from the idle consumption measured at the start of the session |
| Range and capacity | CA-5 confirms, into test loads: output at the test voltages and the expected total current (computers plus the limited motor current) without foldback; constant-current transition and recovery; OVP behaviour; read-back against the UT61E+ |
| Current-limit transient | The set limit does not bound instantaneous current: output capacitance and the regulation loop let a transient exceed it. Neither the limit, the OVP setting nor the branch fuse is assumed to bound every short transient: the procedure and the DD-01 design record consider output capacitance, stored energy, current-limit response, fuse time-current behaviour, semiconductor transient limits, reverse current and regeneration, and the suitability of the protected test configuration is established before it is relied on (stage 1). The first closures of the motor branch are recorded on the oscilloscope through the ACS724 |
| Reverse current and regeneration | Not assumed absorbable. A decelerating or back-driven motor returns energy to the bus through the bridge diodes and, with no sink, raises the bus voltage. The procedure assesses the energy at the planned speeds (wheels off the floor, low inertia), records bus voltage during decelerations, and adds a bleed load or clamp under the procedure if the assessment shows a risk. An OVP trip is an abort, not a protection relied on. A zero command brakes the motors (HF-04), dissipating in the windings |
| Stored energy | The supply's output capacitance adds to PCB C5 and module C1; it is included in the discharge step before PC-0 |
| Distribution and connection | L-4a and L-5 apply: fuse, holder, switch, terminals, conductors and connectors carry the current whatever the source. Supply leads and the connection point are rated for the current limit and the transient (L-5S); connections are made de-energized |
| Grounding and measurement | Whether the supply output floats or is earth-referenced is recorded; instrument references are planned so that no ground loop or short is created (§12.8) |
| Isolation | Unchanged: the motor branch is opened and closed only with the DD-01 stop arrangement. The supply's output switch is an additional means of removing all power during the bootstrap (§7.4 f); it is not qualified for anything |
| Prerequisites | Those of the activity on a battery, **except** L-4b: with the battery disconnected its fault energy is absent, so the fuse's DC interrupting capability against the battery is not relied on. L-5S added |
| Authorization | The activity's authorization names the supply, voltage, current limit and OVP setting |
| If the supply cannot support a configuration | A separately justified alternative with its own protection analysis and owner authorization. A battery with a reduced PWM or speed command is **not** such an alternative: a software command limit is not a current limit |
| Limits of the evidence | Says nothing about battery sag, endurance, fuse coordination, battery fault behaviour, or stall behaviour at battery source impedance. SC-03 and VO-09 results on the supply are preliminary; the accepted figures are taken on the battery |

A current-limited supply is **not** an exemption from the isolation rule, from VO-01 to VO-04,
from F1, F2 and RP, or from activity authorization. A supply in current limit can still turn a motor.

### 10.7 Motor-power interruption, restoration and restart prevention (ICP-R01)

**As-built behaviour that governs restoration** (static reading of the committed RevB source;
the installed behaviour is confirmed after CB-1 and measured in CB-6 step 1):

- The PID is in velocity form: every 33 ms frame it adds a correction proportional to
  (target − measured counts) to its previous output. With a non-zero `m` target and no measured
  motion — which is exactly what happens while motor power is interrupted — the output ramps
  towards full PWM (±255) at a rate set by the target and the gains. With the committed default
  gains and integer arithmetic it accumulates for any target of 3 counts per frame or more (about
  1 s to saturate at 20 counts per frame, longer at smaller targets).
- The 500 ms auto-stop sets the bridge outputs to zero when commands stop, but clears the
  accumulated PID output only if the last PID frame measured motion; after an interruption with
  stationary wheels the accumulated value is retained and is applied at the next non-zero `m`.
- `m 0 0`, `r` (reset encoders), `o` and a Motor Nano reset clear the PID state. A raw `o` output
  persists until 500 ms after the last `o`.
- The V2 driver sends one `m 0 0` on entering `INHIBITED` and then no `m` (SW §13.4); a lease
  revocation therefore clears the state when the software path works.
- `FLT-BASE-NOMOTION` latches only for targets of at least 6 counts per frame without measured
  motion for 1.0 s (`P-MOB-18`); below that, nothing in the software observes an interruption.
  `motor_power` is `NOT_SENSED`.

Consequently, if motor power is restored while the host is still commanding, or while a
saturated output is retained, the bridge receives full drive at the instant of restoration. With
switch A, resetting the actuator *is* that restoration.

**What the DD-01 design and verification must demonstrate.** A zero command, a procedural
instruction or a latching actuator is not, by itself, accepted as restart prevention.

| # | Item | What must be shown, and the evidence |
|---|---|---|
| 1 | No unintended restart when motor power is restored | At every restoration the bridge inputs are at the inactive or zero state. Evidence: logic-analyser captures of IN1–IN4 before and during restoration, per scenario |
| 2 | No motion caused solely by resetting a stop actuator | Either the inactive state is established by a confirmed technical state before the reset (RP-1, below) with the analysis showing that it holds in the scenario that caused the stop; or a separate arm control means that resetting a stop actuator restores nothing (RP-2) |
| 3 | An inhibited state established and verified before re-arming | The re-arm sequence below, whose confirmations are technical states, not assumptions |
| 4 | Explicit re-authorization before motion | Operational profile: as designed — a latched fault needs a clear, then a new explicit request (SW §23.7); a mission never resumes. Commissioning profile: the Motor Nano tool requires an explicit operator action to resume after any stop, abort or loss of measured motion (delivered in INC-6). Verified in CB-5, CB-6 and CC-2 |
| 5 | Controller, command and PID state during interruption | The retained-state behaviour above, measured with the motor branch open (CB-6 step 1); the design record names the command that clears it at re-arm; RP-3 if it cannot be cleared reliably |
| 6 | Hosts and Motor Nano remain powered | Scenarios: command source stopped; command source still commanding; serial link lost; Motor Nano reset during the interruption; driver or tool restarted during the interruption; target below the `FLT-BASE-NOMOTION` threshold |
| 7 | No motor-power-present feedback | Nothing relies on software knowing that motor power is absent or present. A sensing signal could be added only as a design change through the places SW §23.9 reserves; none is assumed |

**Re-arm sequence** (all profiles; finalized in the CB-5 procedure and the console text of INC-10):

1. The cause is identified and removed; the area is clear.
2. The command source is stopped and has cleared the firmware state: in the commissioning profile
   the tool is stopped and its log shows `m 0 0` acknowledged (the zero command, permitted in
   every Motor Nano tool entry from CB-5 on; a software state, never isolation); in the operational profile the
   console shows mode `MONITORING` or `FAULT_LATCHED`, no lease, driver `INHIBITED` and "zero
   command acknowledged" (the distinct states of SW §23.5).
3. If step 2 cannot be confirmed, or the software path is suspected of having caused the stop: shut
   down with the motor branch left open and restart through the normal start-up sequence (L-6).
   A fresh Motor Nano start gives a cleared PID state.
4. Only then is the stop actuator reset (RP-1) or the branch armed (RP-2).
5. No motion is observed; on the bench, IN1–IN4 are confirmed at the zero state.
6. Motion resumes only after explicit re-authorization (item 4).

**Routes.**

| Route | Arrangement | Accepted when |
|---|---|---|
| RP-1 | Switch A with latching actuator + the re-arm sequence + the software clearing of item 5 + recovery by restart when the software path is suspect | The design record shows, and CB-5/CB-6/CC-2 evidence confirms, that item 2 holds in every scenario of item 6 for the configuration. Planning basis for OC-B (stand, wheels off the floor, operator at the robot) |
| RP-2 | B element: contactor in the motor branch (with or in place of switch A), stop actuators in its coil circuit, a separate momentary arm control, drop-out on loss of coil supply | When RP-1 cannot show item 2 for a configuration. **Expected for OC-F**, where it also provides the operator-held stop (§10.8); confirmed or rejected at H-2 |
| RP-3 | Localized RevB correction that clears or bounds the accumulated PID output when no measured motion accompanies a non-zero target, or on auto-stop | Only if the retained state cannot be cleared reliably by item 5. Separately authorized (OD-04); new firmware identity; CB-1, F2 and VO-06 repeated as affected; not one of FW-1 to FW-7 |

### 10.8 Stop accessibility and permitted operating configurations

The operator never has to chase a moving robot or reach into its path to operate the independent
stop. Each activity is assigned a stop operating configuration; an activity is not authorized in a
configuration whose stop arrangement is not verified (L-10V), and no operational motion takes place
in a configuration for which F3 is not qualified (L-17).

| Configuration | Physical configurations and activities | Stop actuators | Accessibility condition |
|---|---|---|---|
| **OC-B Bench** | PC-2 and PC-4: CB-5, CB-6, CC-2 step 1 (stage B of §17.2) | Robot-mounted actuator (switch A) | Robot secured on the stand, wheels off the floor; operator at the robot within reach of the actuator without reaching over or near rotating wheels; position checked in CA-4 |
| **OC-F Floor** | PC-5 and PC-6: CB-7, CC-2 floor steps, CC-3, CD-2 | Operator-held stop station acting on the motor branch independently of software (planning basis: a B element on a light, low-current cable), plus the robot-mounted actuator | The stop is in the operator's hand at the supervision position. The cable or link neither crosses nor constrains a route unless the PQR restricts routes accordingly; cable management and maximum separation become PQR restrictions. The DD-01 design record addresses cable routing, management and permitted separation so that the cable introduces no unacceptable entanglement, trip, snagging or navigation hazard |

A robot-mounted actuator alone is accepted for OC-F only if the design record shows that, for the
authorized envelope and routes, it is reachable from a position outside the robot's path without
following the robot. A wireless stop (Alternative I) is considered only if it opens the motor
branch on loss of signal and is qualified as such. If no OC-F arrangement is accepted at H-2, no
floor motion is authorized.

**Operational-profile bootstrap (ICP-F03).** Restart prevention in the operational profile can only
be shown under a PQR that authorizes `MANUAL`. It is therefore collected in CC-2 step 1 under the
first, stand-restricted v1 version (PC-4, OC-B, robot secured, driven wheels off the floor), which
relies on the independently established protection: F1, F2, commissioning-profile restart
prevention, the OC-B actuator and the stand. That evidence is accepted before any v1 version
permits floor operation (§17.2, H-7F).

### 10.9 Motor Nano internal feedback polarity (ICP-R02)

The closed-loop PID runs inside the Motor Nano: for firmware channel *c* it compares the target
with the count change of encoder channel *c* and adjusts the PWM of motor channel *c*. The loop is
negative only if positive PWM on motor channel *c* produces a positive count change on encoder
channel *c*, and only if both act on the same physical wheel. The corrected J4 harness changed the
motor connections and may have reversed that relationship. Six quantities are kept apart:

| Quantity | Meaning | Determined by | Can host-side configuration change it? |
|---|---|---|---|
| Physical wheel identity | Which physical wheel each firmware motor channel drives and each encoder channel measures | CB-5, one channel at a time with `o` | Only a consistent swap (motor and encoder of a channel both on the other wheel) can be remapped on the host. A split pairing (motor channel and encoder channel on different wheels) is internal and needs a correction |
| Motor actuation polarity | Direction of rotation for positive PWM on each motor channel | CB-5 `o` bursts | No (it is inside the loop) |
| Raw encoder feedback polarity | Sign of the count change for a given rotation on each encoder channel | CB-5: `e` counts and logic-analyser quadrature phase | No (it is inside the loop) |
| Internal firmware feedback polarity | The product of the two above, per channel: negative feedback if and only if positive PWM gives positive counts on the paired encoder | Derived from CB-5 | **No.** Only a harness correction (motor leads at the bridge output pair, or encoder A/B) or a localized firmware correction |
| Host-side command and coordinate conventions | Mapping from robot-frame forward and left to firmware target signs per wheel | Derived after the internal loop is accepted | Yes: `P-MOB-04` (accepted calibration) |
| Host-side odometry sign calibration | Sign that turns count changes into wheel motion in `diff_drive` | As above | Yes |

Accepted host-side sign calibration never makes an internally unstable controller stable.

**If CB-5 shows positive feedback or a split pairing on either channel:**

1. Non-zero closed-loop commands stay prohibited, with or without motor power: no PQR entry permits
   non-zero `m`, and the tool and the driver refuse it (V2-MOB-016). The zero command `m 0 0`
   remains permitted for stopping and controller-state reset.
2. The correction is determined: harness (preferred where it restores the pairing and sign without
   firmware change) or a localized RevB correction where a harness change is not appropriate.
3. The correction is separately authorized by the owner (hardware change, or flashing under OD-04).
4. Identities are re-established: harness identity (VO-03 continuity repeated where affected) or
   firmware identity (CB-1 repeated).
5. The open-loop characterization of CB-5 is repeated, including F2 if the firmware changed.
6. The corrected VO-06 evidence is accepted (H-4) before any closed-loop commissioning.

This permits a localized RevB correction when a mandatory requirement needs it; it does not
authorize FW-1 to FW-7 or any wider firmware redesign.

---

## 11. Physical commissioning campaigns

### 11.1 Principles

- Four campaigns (IP-05). A campaign is a grouping of compatible activities; **each activity keeps
  its own authorization gate** (§12.1). Completing a campaign authorizes nothing.
- Activities are grouped by physical configuration, power source, deployment profile and
  equipment, so that the robot is opened, re-cabled, deployed to and instrumented as few times as
  possible.
- Activities with different safety prerequisites are not merged for convenience.
- Billie is never in the operating area during any activity with the motor branch closed (R-7,
  OD-05); where a PQR version states it, she may be behind the barrier of §17.5, outside the
  operating area. Activities with the motor branch open and verified open may take place with her
  present, under their own authorization. No MVP PQR version permits her free in the operating
  area (DFR-03).

### 11.2 Physical configurations

| ID | Configuration | Motor supply | Typical use |
|---|---|---|---|
| PC-0 | De-energized safe state: master switch open, then battery or supply disconnected, capacitors discharged, wheels stationary | Absent | Inspection, continuity, modification |
| PC-1 | USB only: battery disconnected; one Nano powered from a host USB port | Absent | Firmware installation and identity |
| PC-2 | NANKADF laboratory supply in place of the battery (§10.6) | Per activity, through the DD-01 stop arrangement | Initial power-up; battery-measurement sweep; first powered motor work |
| PC-3 | Battery; **motor branch open** (switch A open and verified at TP1; before A is installed: J5 opened in PC-0, an existing configuration under HW §19.2) | Absent | Target, sensor and power work; all passive data collection |
| PC-4 | Supply or battery; motor branch closed; **wheels off the floor**, robot secured on the stand; stop configuration OC-B (§10.8) | Present | Direction, polarity, counts, tracking, restart prevention |
| PC-5 | Battery; on the floor in a cleared area; Billie excluded from the operating area; stop configuration OC-F | Present | Stopping, odometry, manual and autonomous verification |
| PC-6 | Battery; home routes under PQR v3 restrictions; OC-F; Billie behind the barrier of §17.5 | Present | MV-01 |

### 11.3 Campaign overview

| Campaign | Purpose | Activities | Software needed | Authorization form |
|---|---|---|---|---|
| **A** — Electrical inspection and safety preparation | Know the as-built hardware; settle and install DD-01 | CA-1 PCB, harness and module inspection · CA-2 distribution inspection and component documentation · CA-3 sensor, mounting and USB inspection · CA-4 DD-01 installation and unpowered verification (after the design record, H-2) · CA-5 instrument and laboratory-supply readiness (no robot) | None | Activity authorization record |
| **B** — Subsystem bring-up and characterization (E5) | Identify, verify, calibrate and characterize each subsystem | CB-0 target inventory · CB-1 Motor Nano and Sensor Nano firmware identity · CB-2 device roles and boot timing · CB-3 Sensor Nano: battery measurement, partial power, record timing, IMU orientation · CB-4 rails and loads, motors isolated · CB-5 motor-safety verification, internal polarity and direction · CB-6 counts per revolution and drive characterization off the floor · CB-7 drive characterization and stopping on the floor · CB-8 lidar and low-obstacle geometry · CB-9 RGB-D characterization and image data · CB-10 thermal and acoustic characterization and audio data | CB-0, CB-1: none. CB-2 to CB-7: D1a. CB-8 to CB-10: D1b | Activity authorization record; for device-commanding work also a PQR v0 activity entry |
| **C** — Integrated robot verification (E6) | Evidence integrated behaviour under the operational profile | CC-1 deployment qualification and static integrated checks · CC-2 manual-mode verification and supervised mapping · CC-3 autonomous verification, Billie excluded · CC-4 stationary observation session · CC-5 evidence review and PQR v3 proposal | D2 | PQR v0 (CC-1, CC-4), v1 (CC-2), v2 (CC-3), plus an activity authorization record each |
| **D** — Restricted operational mission validation (E7) | Qualify and validate | CD-1 prerequisite review and PQR v3 acceptance · CD-2 physical MV-01 · CD-3 review and owner disposition | D3 | PQR v3 and the MV-01 authorization |

### 11.4 Consolidation of sessions

| Session | Configuration | Activities combined | Why they combine |
|---|---|---|---|
| S-0 Instrument bench | No robot | CA-5 | Supply, meters, oscilloscope, logic analyser and current sensors prepared once, on test loads, before any robot session relies on them |
| S-1 Open robot, unpowered | PC-0 | CA-1, CA-2, CA-3 | One disassembly; meters and camera only |
| S-2 Modification | PC-0 | CA-4 installation and unpowered checks | Same access as S-1 if the parts are available; otherwise a second opening is accepted rather than delaying S-1. OC-F elements may follow in a later S-2 before CB-7 |
| S-3 First power, no motors | PC-1, PC-2 | CB-0, CB-1; then, at D1a, CB-2 and CB-3 | No motor supply and no battery; each Nano flashed once; the partial-power evaluation precedes every battery session |
| S-4 Supply bench session, motors | PC-2, PC-4 | CB-5, CB-6 part 1 | Same supply set-up as S-3; reference meter, oscilloscope, logic analyser and current sensor stay connected |
| S-5 Battery, off the floor | PC-3, PC-4 | CB-4, CB-6 part 2 | Rail and current instrumentation shared between static and running loads |
| S-6 Battery, on the floor | PC-5 | CB-7 | Measured course laid out once; OC-F stop station in use |
| S-7 Sensors | PC-3 | CB-8, CB-9, CB-10; continues unattended as passive collection | Motor branch open; Billie may be present |
| S-8 to S-10 | PC-3, PC-4, PC-5 | CC-1; CC-2; CC-3 with CC-4 | One D2 deployment; PQR versions advance between sessions |
| S-11 | PC-6 | CD-2 | One D3 release |

Each Nano is flashed once, in CB-1 (controlled installation, OD-04); a further installation takes
place only for a separately authorized localized correction (§10.7, §10.9). Targets receive four
planned deployments (D1a, D1b, D2, D3); corrective deployments are permitted when a defect
requires one (§15.2).

---

## 12. Physical procedures and activity gates

### 12.1 Authorization process

Eight events are distinct. None implies another.

| # | Event | Record | Who |
|---|---|---|---|
| 1 | Approval of the ICP | Owner approval (Revision 2, ICP Prompt 1C), recorded on PR #114 and #63 | Owner |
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
- **Zero and non-zero `m` are distinct permissions** (ICP-F01). `m 0 0` sets zero output and
  resets the firmware controller state (§10.7); it is listed in every Motor Nano tool entry from
  CB-5 on, so that the tool can establish a safe controller state. It is a software stop, never
  isolation. Non-zero `m` is listed only after VO-06, including internal negative feedback, is
  accepted (L-13, H-4); until then the tool and the driver refuse it, with or without motor power
  (V2-MOB-016).
- **Commissioning-only PQR entries are staged** (ICP-F02). Each entry is added to a v0 version when
  its own entry evidence exists: CB-2 and CB-3 first (after D1a; independent of DD-01); CB-4 after
  the battery prerequisites, including the CB-3 partial-power evaluation (L-4b, L-8); CB-5, CB-6
  and CB-7 at their hold points; CB-8 to CB-10 after D1b and their own prerequisites. An activity
  whose entry conditions are not established is not executable because another activity is
  authorized in the same version: each entry states its own preconditions, and the activity's
  authorization record confirms them (§7.4 g, §17.2).

### 12.2 Physical safety prerequisite ladder

Each row gates the activities named. No prerequisite is deferred beyond the first activity that
needs it, and no row requires evidence that only a later activity produces (§7.4 d, f).

| # | Prerequisite | Source | Established by | Gates |
|---|---|---|---|---|
| L-1 | Motor Nano correctly seated | VO-02 | CA-1 | First power-up of the stack: CB-1 and everything after |
| L-2 | PCB inspected; H-J3, corrected H-J4, H-J5, H-J6 continuity; H-J1/H-J2 polarity | VO-03, VO-04 | CA-1 | Any powered motor activity: CB-5 onward |
| L-3 | Distribution wiring continuity, terminals, routing | VO-05 | CA-2 | Any integrated power-up through the distribution: CB-0 (unless on the computers' own adapters) onward |
| L-4a | Main fuse and holder: voltage and current ratings, time-current characteristic, coordination with the conductors and downstream components | VO-14 (part); HW §19.4 | CA-2, H-1 | **Every powered activity through the distribution, whatever the source** (PC-2 included) |
| L-4b | Main fuse DC interrupting capability against the battery's prospective fault current | VO-14; HW §19.4 | CA-2, H-1 | **Every battery-powered activity, including bench work** (PC-3 to PC-6 on battery). Not relied on with the laboratory supply (§10.6) |
| L-5 | Master switch, terminal strips, conductors and connectors suitable for the currents of the activity | VO-15; HW §19.4 | CA-2, H-1 | **Every activity in which they carry current, whatever the source** |
| L-5S | Laboratory supply, its leads and connection point suitable; current limit and OVP set; behaviour characterized | §10.6 | CA-5; the activity procedure | Every PC-2 activity |
| L-6 | Motor supply electrically isolated during any unverified start-up, reset, bootloader, USB enumeration or firmware installation | Motor power isolation rule; HW §19.1 | PC-1, or the motor branch open in PC-2 or PC-3 and verified at TP1 | CB-0 to CB-4, CB-8 to CB-10, CC-1, CC-4 and every flashing or deployment step |
| L-7 | Motor Nano firmware identity established | VO-01; OD-04 | CB-1 | Any powered motor activity: CB-5 onward |
| L-7S | Sensor Nano firmware identity established | OD-04; SW §23.9 | CB-1 | Acceptance of the battery calibration (CB-3) and any PQR that relies on the Sensor Nano (v1 onward) |
| L-8 | Sensor Nano partial-power behaviour evaluated | VO-24 (evaluation) | CB-3 step 1, on the supply or on the Sensor Nano assembly alone | **Every integrated battery-powered session** (PC-3 to PC-6 on battery): each exposes these conditions at power-up. CB-0 to CB-3 therefore run in PC-1, PC-2 or on the computers' own adapters until the evaluation is accepted |
| L-9 | Sensor Nano sequencing or protection arrangement justified | VO-24 (arrangement) | CB-3, owner acceptance | Relying on the measurement in those conditions: battery policy, PQR v1 |
| L-10 | Independent motor-power isolation installed and verified unpowered (F1) | DD-01; VO-29 | CA-4 | The first closure of the motor branch (the CB-5 bootstrap, §7.4 f) |
| L-10V | F1 verified powered for each stop actuator in the configuration used; restart prevention verified for the command types the activity uses | DD-01; VO-29; §10.7 | CB-5 (open loop, OC-B), CB-6 step 1 (closed loop); OC-F elements before CB-7; operational profile in CC-2 step 1, collected under the stand-restricted v1 version | Every motor activity after the verifying step; floor motion only with the OC-F arrangement verified. The operational-profile evidence gates floor operation in the operational profile (H-7F), not the stand-restricted activity that collects it |
| L-11 | Defined start-up and reset states verified (F2), with oscilloscope and logic-analyser evidence | DD-01; VO-29 | CB-5 (first steps, before any motor command) | Every motor command |
| L-12 | `+5V_LOGIC` measured at TP2 | VO-19 | CB-2 (first measurement, motor branch open), repeated in CB-4 (load scenarios) and CB-6 (running) | Powered motor operation: CB-5 onward |
| L-13 | Wheel identity, direction, encoder identity and sign, and internal negative feedback per firmware channel, with the corrected harness | VO-06; DD-01; §10.9 | CB-5, accepted at H-4 and recorded in the PQR | **Any non-zero `m` command**, with or without motor power: CB-6 onward. Enforced in software (V2-MOB-016). Does not gate the zero command `m 0 0` (§12.1) |
| L-14a | Preliminary suitability of every part in the motor path (documented ratings and analysis) | VO-13 (documentation); DD-01 design record | H-2 | First energization of the motor branch (CB-5) |
| L-14b | Bench current data within preliminary suitability: open loop (CB-5) and closed loop (CB-6 part 1) | VO-09 (part) | CB-5, CB-6 part 1 | Battery-powered motor activity (CB-6 part 2) |
| L-14c | Motor current (running, start, stall by a protected method), bridge voltage drop and temperature; final measured-load suitability of the DD-01 parts | VO-09 | CB-6 part 2, H-5 | Sustained motor operation: CB-7, Campaign C |
| L-15 | Counts per revolution accepted | VO-07 | CB-6 | Odometry use: CB-7 (SC-04), Campaign C |
| L-16 | Battery calibration accepted; battery policy thresholds accepted | VO-22, VO-23; VO-16 to VO-21 through AN-07 (#44) | CB-3, CB-4, CB-6, H-5 | Battery protection reliance and any operational motion (C5; V2-PWR-013): PQR v1 |
| L-17 | Emergency stop (F3) qualified for the restricted, supervised envelope in each stop operating configuration used, including restart prevention | DD-01; VO-29; OD-03 | Commissioning-profile evidence CB-5 to CB-7, owner acceptance at H-5; operational-profile restart-prevention evidence CC-2 step 1, accepted at H-7F | **Any operational motion: PQR v1 and later** (OD-03): the H-5 qualification gates the stand-restricted v1 version; H-7F gates every version that permits floor operation. Qualification for unrestricted autonomous operation remains a HW §19.4 prerequisite outside the MVP; no MVP PQR version grants that operation |

The battery connector, J5 and J6 are handled only in PC-0. The master switch de-energizes
everything and is not presented as an emergency stop.

### 12.3 Content common to every procedure

Each activity below is a **procedure framework**. The executable procedure (exact tool invocation,
instrument settings, data sheet) is completed by the assignment named in "Finalized by", once the
tool exists or the physical finding is known. No command or instrument setting is invented here.
Procedures are reusable files in `docs/procedures/` (§18.4).

Every executable procedure contains these parts: objective; identifiers served; hardware
configuration and stop operating configuration; software and firmware configuration; equipment and
measurement configuration (instruments with identities, ranges, probe and ground-reference plan,
acquisition settings, synchronization limits; §12.8); instrument readiness reference (CA-5); set-up;
entry conditions; safety prerequisites (ladder rows); authorization; method; expected observations
and data; acceptance criteria or the approved method to derive them, with the measurement
uncertainty; abort conditions; safe termination and restoration; evidence to retain; result
disposition.

**Common abort conditions (all powered activities):** any wheel motion that was not commanded;
smoke, smell or unexpected heat; the supply entering current limit unexpectedly; a voltage or
current outside the values the procedure predicts; a fault report stating that software cannot
stop the robot (`FLT-BASE-UNCMD`); loss of communication with the tool during motion; Billie or a
person entering the area during a motion activity; any observation the procedure does not predict.

**Common operator response (ICP-R01).** The independent stop is never delayed by an attempt to stop
in software.

1. If motion is unexpected, a hazard is imminent, or the software stop is not known to be
   effective: **operate the independent stop at once** — the robot-mounted actuator in OC-B, the
   operator-held station in OC-F. Do not first try the tool or the console.
2. Then stop the command source in software (tool stop or console stop); this also clears the
   firmware's motion state (§10.7).
3. If anything still requires it, open the master switch (it removes all power and is not an
   emergency-stop function); on the laboratory supply, the supply output may also be switched off.
4. Wait for discharge; establish PC-0 before touching any connector. Connectors are never the
   response.
5. The independent stop is reset only through the re-arm sequence of §10.7 and only under a valid
   authorization; an abort ends the authorization (below).

A software stop first is appropriate only for a planned stop with no hazard, such as the end of a
step.

**Common result disposition:** pass, fail or inconclusive, recorded per identifier (§18.3). A fail
or an abort ends the authorization; the finding is recorded on the governing issue and the
corrective route is decided by the owner. Parameters go through §14.

### 12.4 Campaign A procedures

**CA-1 — PCB, harness and bridge-module inspection** (#64)
- *Objective:* establish the as-built motor electronics. *Identifiers:* VO-02, VO-03, VO-04, VO-08, VO-10; firmware README checks 1, 3, 4, 5.
- *Configuration:* PC-0. No software. *Equipment:* AstroAI DM6000AR (continuity, resistance), UT61E+ for the design-critical input-to-ground resistances, camera, KiCad netlist and schematic of PCB RevA.
- *Method:* board identity from silkscreen; Nano seating in J7/J8 against "USB ^ JETSON"; continuity of H-J3 (IN1–IN4), corrected H-J4 against the **copper** mapping (J4.1 OUT3, J4.2 OUT2, J4.3 OUT4, J4.4 OUT1), H-J5, H-J6; pin-to-pin H-J1/H-J2 including encoder supply polarity; suppression capacitors; module compared with the MDU-1049 reference (input pull-downs, input series parts, diodes, ENA/ENB jumpers fitted, 5V_Enable jumper removed), with photographs and resistance from each input to ground; probe access recorded at TP1, TP2, TP8–TP11, the encoder lines and the Nano reset and serial lines, for planning CB-2 and CB-5.
- *Acceptance:* each mapping equals the netlist; deviations recorded as findings. No rework is authorized here.
- *Evidence:* inspection record with photographs and the continuity table. *Finalized by:* PREP-A (§21).

**CA-2 — Distribution inspection and component documentation** (#53, #67, #68)
- *Objective:* suitability conclusions for protection and distribution; documented motor and converter data. *Identifiers:* VO-05, VO-14, VO-15; documentation parts of VO-13, VO-17, VO-18.
- *Configuration:* PC-0. *Equipment:* AstroAI (continuity), camera, torque or tightness check as the terminals require; manufacturers' documentation.
- *Method:* continuity and tightness of Blocks #1–#3, fuse holder and switch wiring; identify fuse, holder, switch, terminals and connectors by marking and obtain their documentation; compare DC voltage rating, DC interrupting capability, time-current characteristic, conductor gauges (including the 18 AWG jumpers) and connector ratings with the S4 and S7 scenario currents of HW §6; record the battery connection point at which the laboratory supply will be connected; motor data for SKU-GS20179-04; Jetson carrier input range and polarity from NVIDIA documentation; GeeekPi model and ratings.
- *Acceptance:* a recorded conclusion per component: suitable, unsuitable, or not established, stated separately for reliance on any source (L-4a, L-5) and against battery fault energy (L-4b). The owner-reported 250 VDC rating and the "120C" figure establish neither interrupting capability nor prospective current. "Not established" is treated as unsuitable for reliance.
- *Disposition:* hold point **H-1**. An unsuitable or undocumented fuse or switch is replaced by a documented part (controlled hardware change, own authorization) before any activity that relies on it.
- *Finalized by:* PREP-A.

**CA-3 — Sensor, mounting and USB inspection** (#70, #66)
- *Identifiers:* VO-25 (physical orientation observed), VO-27, VO-28 (inputs to the CAD review), VO-11 (physical port allocation), VO-12 (cable identification).
- *Configuration:* PC-0. *Method:* photograph and record the IMU board orientation against the CAD `imu_link` axes; ReSpeaker variant and presence of the XIAO; Sensor Nano stack location, unmodelled masses, antenna clearance; which device is cabled to which Jetson port; OAK-D cable type and length.
- *Acceptance:* records complete. VO-25 and VO-11 are completed with powered checks in CB-3 and CB-2. A geometry discrepancy is reported for an authorized CAD review, not corrected. *Finalized by:* PREP-A.

**CA-4 — DD-01 installation and unpowered verification** (#65)
- *Entry:* CA-1 and CA-2 records; DD-01 design record accepted (**H-2**); procurement and installation authorized.
- *Configuration:* PC-0. *Equipment:* as the design record states; AstroAI and UT61E+ for continuity and resistance.
- *Method:* install the motor-branch harness assembly (switch A, branch fuse position, marked positive lead, current-sensor insertion point) between Block #3 and J5, any B element the design record adopts, and the pull-downs; verify continuity through each closed stop actuator and open circuit through each open one, contactor coil and contact continuity where fitted, arm-control isolation from the stop actuators, resistance from each IN line to ground equal to the designed value, no short between motor supply and logic; verify the mounting positions against the CAD check and the §10.8 accessibility condition; inspect the operator-held station and its cable where fitted.
- *Acceptance:* every unpowered check equals the design record. *Disposition:* with CA-5 and the CB-5 PQR entry, hold point **H-3**. Installation may be staged: OC-B elements before CB-5; OC-F elements, with the same checks, before CB-7.
- *Finalized by:* the DD-01 design record.

**CA-5 — Instrument and laboratory-supply readiness** (supports #65, #67, #68, #69)
- *Objective:* establish that each instrument and the supply are suitable and correctly configured for the activities that rely on them (§12.8). Availability is not suitability.
- *Configuration:* bench, no robot; the supply energizes only resistive test loads within their ratings. *Equipment:* EQ-1 to EQ-5 and the test loads.
- *Method:* instrument specifications for the actual variants verified from manufacturer documentation; the supply checks of §10.6 (output, constant-current transition, OVP, read-back against the UT61E+); UT61E+ and AstroAI compared at the same points; ACS724 characterization (§12.8.4); oscilloscope and logic-analyser acquisition verified on the chosen computer (PulseView on the MacBook Pro; the OWON software on the MacBook Pro or the Dell OptiPlex, whichever is verified to work), with probe compensation, trigger and export checked; thermocouple checked against the probe thermometer at ambient. Software is installed by the owner.
- *Acceptance:* one readiness record per instrument and for the supply (identity, configuration, verified specification, limitations). Any genuinely necessary accessory is identified here.
- *Authorization:* activity authorization record (the supply is energized). *Finalized by:* PREP-A.

### 12.5 Campaign B procedures

**CB-0 — Target host inventory (read-only)** (#99, #97)
- *Objective:* record what is installed on the Jetson and the Pi so that the manifests are written against facts. *Identifiers:* inputs to SC-15, SVO-DEP-011; SC-14 (Jetson time across power cycles) may be recorded here.
- *Configuration:* the computers' own mains adapters; or PC-2 after L-3, L-4a, L-5, L-5S; on battery (PC-3) only after L-4b and L-8 as well. Motor branch open (L-6). No V2 software; read-only shell access by the owner. Nothing is installed or changed.
- *Data:* operating system and versions, JetPack, container runtime and images, ROS installation, Python, key libraries, storage and memory, clock state after a power cycle.
- *Acceptance:* record complete; deviations from SW §28.2 listed for INC-6. *Finalized by:* a short checklist with INC-1.

**CB-1 — Motor Nano and Sensor Nano firmware identity** (#45; OD-04)
- *Objective:* a known, recorded firmware on each Nano. *Identifiers:* VO-01; the Sensor Nano identity that the PQR firmware field and the battery calibration rely on.
- *Configuration:* PC-1 (motor supply physically absent; battery disconnected; Nano powered from a host USB port); ladder L-1, L-6. *Equipment:* host with the documented build environment.
- *Method (OD-04):* controlled installation of Motor Nano RevB built from a recorded repository commit with a documented build environment. Recorded: source commit; toolchain, core and library versions and build configuration; image hash; installed hardware identity (board and position, USB serial string); date; installation log with the programmer's write verification; a protocol check (`b`, `e`) with the motor supply absent. A read-back comparison of the existing firmware before installation is optional. The Sensor Nano is identified by the same method before CB-3's calibration is accepted (L-7S). RevA firmware is never installed on PCB RevA.
- *Acceptance:* identity recorded as above, or recorded as not established with the owner's disposition (no powered motor activity then follows).
- *Authorization:* flashing is its own explicit authorization; approval of this plan does not authorize it. A later localized correction (§10.7, §10.9) is a separate authorization and a new identity, by this same procedure. *Evidence:* deployment record consumed by runtime identity (#98) and the PQR firmware field (#91).
- *Finalized by:* the assignment preparing CB-1 (documents the build environment; checks that the build is reproducible).

**CB-2 — Device roles, boot timing and USB suitability** (#66, #45, #105)
- *Identifiers:* VO-11, VO-12; VO-19 (first measurement); SC-02; SVO-MOB-006 (E5), SVO-MOB-007 (E5), SVO-DEP-010 (E5).
- *Configuration:* PC-2 (L-3, L-4a, L-5, L-5S), or PC-3 once L-4b and L-8 are met; motor branch open (L-6); Jetson commissioning profile (D1a); the initial PQR v0 version, whose CB-2 entry permits `b`, `e`, `r` only (no motion command) and does not depend on DD-01 (§7.4 g). Ladder L-1, L-3, L-6.
- *Equipment:* UT61E+ at TP2; logic analyser on the Motor Nano reset (DTR) and serial lines for boot timing, alongside the tool's host-side timestamps; oscilloscope on `+5V_LOGIC` during port opens.
- *Method:* record the identification strings of both CH340 adapters and their port paths; role names across ten restarts and reconnections; exchange the two Nano cables in PC-0 and confirm a role-mismatch fault and no motor command; measure reset-to-ready time over repeated port opens (the logic-analyser interval from reset to the first serial output, and the tool's interval to a valid reply); confirm a single open per driver lifetime and no command before boot wait and role check; OAK-D enumeration speed and stability on its port; `+5V_LOGIC` at TP2 with the Motor Nano powered from its Jetson port.
- *Acceptance:* the SW §32.4 criteria of the three SVOs; `P-MOB-09` accepted or revised from the SC-02 distribution. *Finalized by:* INC-6.

**CB-3 — Sensor Nano: battery measurement, partial power, record timing, IMU orientation** (#69, #70)
- *Identifiers:* VO-22, VO-23, VO-24, SC-17; VO-25 (powered confirmation).
- *Configuration:* PC-2 (voltage set across the operating range), motor branch open; L-7S before the calibration is accepted; Jetson commissioning profile with the production `sensor_nano_driver` reporting raw counts. *Equipment:* UT61E+ (reference), AstroAI (gross-error cross-check), NANKADF supply, oscilloscope and logic analyser (VO-24 transitions).
- *Method:*
  1. **VO-24 first:** circuit analysis of the divider into an unpowered input; then the A0 node voltage and the Nano supply on the oscilloscope, with the USB supply presence on the logic analyser, for start-up, shutdown, USB loss and return, port power cycling and supply ramps; input current derived from the measured node voltages and resistances; propose a sequencing or protection arrangement.
  2. **VO-22:** ground offsets between the measurement points under representative load (UT61E+ millivolt range).
  3. **VO-23:** (a) divider resistors measured unpowered and, powered, the A0 node voltage and the Nano's physical ADC reference rail measured with the UT61E+. Divider ratio, the measured reference rail, the effective reference or conversion gain inferred from ADC behaviour, ground offsets, and residual ADC and model errors are kept as distinct terms: the battery-voltage-versus-count data alone determine only the combined gain, and a measured rail voltage is not equated with the effective ADC reference without supporting evidence; (b) voltage points across the operating range (range and spacing fixed in the procedure from the battery policy of AN-07), swept ascending then descending, several settled readings per point, raw counts from the tool and the UT61E+ reading at the battery connection point; (c) repeated on a second occasion if practical, to expose drift; (d) analysis: fit of the conversion model, residuals, hysteresis between sweeps, settling, ground-offset contribution, and an uncertainty budget (reference specification, resolution, ADC quantization, noise, repeatability, ground offset; §12.8.5); (e) independent confirmation at points not used in the fit, with the AstroAI as a gross-error check.
  4. **SC-17:** `B`-record inter-arrival and gap distribution, including IMU re-initialization pauses.
  5. **VO-25:** gravity vector in several static attitudes against the CA-3 observation.
- *Acceptance:* accuracy is assessed against the AN-06 estimate and the needs of the battery protection policy (AN-07); the accepted figure is the owner's decision on the data (SW §32.6). No new accuracy requirement is set. The historical values (5.7012; 4.650 V rail; 4.573 V inferred reference; the battery-referred ADC step of about 25.5 mV they imply; +0.187 V mean error; the hypothetical +15.1 % nominal-constant bias; UT-BAT-02 as a propagation test only; UT-BAT-02B failed) are planning inputs and expected magnitudes, not calibration.
- *Disposition:* accepted calibration record for the battery constants and, if accepted, IMU orientation (§14); VO-24 arrangement accepted by the owner; `P-PWR-03`, `P-PWR-09` accepted or revised. *Finalized by:* INC-6 and the CB-3 procedure preparation (analysis script, §12.8.7).

**CB-4 — Rails and loads with motors isolated** (#68)
- *Identifiers:* VO-16, VO-17, VO-18, VO-19, VO-20 (non-motion scenarios).
- *Configuration:* PC-3 on battery; ladder L-3 to L-6, L-8; the PQR v0 version that adds the CB-4 entry after L-4b and L-8 are accepted (§12.1). Commissioning profile to place the computers in defined load scenarios. *Equipment:* UT61E+ (voltages), Blomiky analyzer (battery-side current, charge and energy; insertion side recorded), oscilloscope (ripple and sag at TP2 and the computer inputs).
- *Method:* voltage at each distribution point, at the Jetson and GeeekPi inputs and at TP2 per scenario of HW §6; battery-side current per scenario.
- *Acceptance:* values recorded against documented input ranges; the TP2 value replaces the illustrative estimate as evidence. Thresholds are derived in #44 by AN-07, not here. *Finalized by:* INC-6.

**CB-5 — Motor-safety verification, internal polarity and direction** (#65, #52)
- *Identifiers:* VO-29 (F1, F2, RP for open-loop commands; first part of F3), VO-06, VO-09 (initial open-loop current).
- *Entry:* **H-3**; ladder L-1, L-2, L-3, L-4a, L-5, L-5S, L-7, L-10, L-12, L-14a; PQR v0 entry permitting `b`, `e`, `r`, `o` (with a low PWM limit and short burst length stated in the entry) and the zero command `m 0 0`. **No non-zero `m` command**: the tool refuses it.
- *Configuration:* PC-2 only (NANKADF; no battery); PC-4 on the supply; wheels off the floor; robot secured; OC-B; Billie not in the room. Jetson commissioning profile, Motor Nano tool. *Equipment:* supply (limit and OVP per procedure); UT61E+ (TP1, TP2); oscilloscope (TP1, IN-line and enable levels, branch current through the ±10 A ACS724 at the insertion point); logic analyser (IN1–IN4 with reset and serial lines for F2; IN lines with encoder A/B for polarity); thermocouple on the L298N heatsink.
- *Method,* in this order (§7.4 f):
  1. Robot input on the supply with the motor branch open: idle consumption; current limit set.
  2. **F2 with the motor branch open:** every state of §10.5, levels and timing recorded.
  3. **F2 with motor power present and no command:** the same states; branch current recorded. Proceed only if step 2 showed every input inactive.
  4. **F1** per §10.5, including restoration through the re-arm sequence.
  5. **RP for open-loop commands:** with the branch open and the tool streaming a low `o`, the logic analyser shows the commanded drive on the IN lines (the condition in which a reset would apply power); the tool is stopped, `m 0 0` acknowledged, IN lines confirmed at zero, then the actuator is reset: no motion. Resetting while drive is present is not performed.
  6. **VO-06 and internal polarity (§10.9):** one channel at a time, lowest effective PWM, short bursts: which physical wheel turns; direction for each command sign; which encoder counts and with what sign (`e` reply and quadrature phase on the logic analyser); per channel, whether positive PWM gives positive counts on the paired encoder.
  7. **Initial current and temperature:** branch current at each closure and burst (peak, settling, PWM ripple), supply read-back, heatsink temperature.
  8. **F3, first part:** open the actuator during an open-loop run; record branch-current decay and wheel run-down.
- *Acceptance:* F1, F2 and RP as §10.5 and §10.7; VO-06 complete for both channels and both signs, with internal negative feedback shown for each channel; currents within preliminary suitability (stage 3). A positive-feedback or split-pairing result is a **finding** handled by §10.9; signs and direction constants are not edited to make it pass, and host-side calibration is not used to compensate it.
- *Disposition:* hold point **H-4**: VO-06 record accepted, host-side signs entered as accepted calibration, PQR updated with the direction, sign and internal-polarity qualification and with F1, F2 and RP status, and a PQR v0 version with the CB-6 entry. *Finalized by:* INC-6, the DD-01 design record and the CB-5 procedure preparation.

**CB-6 — Counts per revolution and drive characterization off the floor** (#52, #67, #68)
- *Identifiers:* VO-07; VO-09; VO-13 (measured confirmation); SC-03 (tracking part); VO-19 (running); VO-16, VO-20 (motion scenarios); VO-21 (bench discharge run); VO-29 (RP for closed-loop commands).
- *Entry:* **H-4**; ladder L-10V (OC-B), L-11, L-13; PQR entry permitting `m 0 0` and non-zero `m` within a stated speed and duration, and `u` only if gain work is authorized.
- *Configuration:* PC-4, OC-B. Part 1 on the supply (PC-2); part 2 on the battery after L-4b, L-8 and L-14b. *Equipment:* as CB-5; the ±20 A ACS724 where more headroom is needed; Blomiky analyzer on the battery lead in part 2.
- *Method, part 1 (supply):*
  1. **RP for closed-loop commands,** motor branch open: a low `m` target shows the PID output accumulating on the IN lines (logic analyser); stopping the stream without `m 0 0` shows the auto-stop zeroing the outputs and the retained state reappearing at the next low `m` — confirming §10.7 on the installed firmware; then the re-arm sequence with `m 0 0` shows zero drive and no motion on reset.
  2. First closed-loop command at the lowest speed with the current limit set; abort by the independent stop on any growth of tracking error.
  3. Counts over a counted number of wheel revolutions in both directions.
  4. Step responses across the speed range at several supply voltages; branch current and PWM ripple; heatsink temperature against time.
- *Method, part 2 (battery):* running and start current; stall current only by a protected method that the procedure justifies within the bridge's documented limits (short locked-rotor pulses at reduced drive, first on the supply; at battery source impedance only if the design record justifies the protection and the owner authorizes it); bridge voltage drop; temperature against time with current, voltage and load; VO-16, VO-19, VO-20 in motion scenarios; a bench discharge run in a representative load scenario for a first endurance figure (Blomiky charge and energy).
- *Acceptance:* counts per revolution with repeatability stated; no accepted value is assumed to be 2000. RP evidence per §10.7. Current and temperature against the documented ratings of VO-13 and the bridge; the final measured-load comparison for each DD-01 part (stage 5). `P-MOB-10` to `-14` assessed provisionally (final in CB-7).
- *Disposition:* accepted calibration for counts per revolution; inputs to H-5. *Finalized by:* INC-6.

**CB-7 — Drive characterization and stopping on the floor** (#67, #65)
- *Identifiers:* SC-03 (capability under load; stopping distance and time), SC-04; F3 stopping data and accessibility (VO-29).
- *Entry:* ladder L-14c, L-15, L-10V for the OC-F arrangement; PQR entry for closed-loop motion on the floor within the provisional envelope.
- *Configuration:* PC-5, OC-F; commissioning profile; measured course on each floor surface of the home. *Equipment:* measured course and markers; owner video for distance and timing; tool log (encoder data); oscilloscope with the ACS724 for the stopping transient; Blomiky for consumption.
- *Method:* speeds raised from the lowest; straight runs and in-place rotations at envelope speeds; stop by zero command, by the firmware auto-stop (command stream stopped), and by each independent stop actuator; distance and time for each; the re-arm sequence after every independent stop; odometry against the measured course.
- *Acceptance:* data recorded; `P-MOB-10` to `-14`, `P-MOB-17`, `P-SAF-04`, `-06`, `P-NAV-08` accepted or revised by the owner on the data. No limit is invented here. The F3 qualification record is proposed: electrical suitability (stage 5), independence, stopping time and distance, accessibility in OC-B and OC-F, restart prevention, and the operating restrictions under which it holds.
- *Disposition:* hold point **H-5** together with CB-3, CB-4 and CB-6. *Finalized by:* INC-6.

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
- *Identifiers:* SC-15, SC-13 (static), SC-12, SC-14, SC-16 (confirmation), SC-01 (static part); SVO-DEP-004, -011, SVO-SYS-011, SVO-OPS-011 (static part), SVO-OPS-006, SVO-OPS-001, SVO-HMI-001, SVO-IF-004, SVO-PWR-011, and the rows of SVO-OPS-003 that need no motion (all E6).
- *Configuration:* PC-3; operational profiles (D2), physical devices only; the PQR v0 version in force (no mode authorized; the supervisor must report that).
- *Method:* clean-environment install, build and launch of each target profile; identity complete; twenty cold starts ending in `MONITORING` with no lease and no non-zero `m`; device unavailability shown by physically interrupting a sensor's data link or stopping its process with the motor branch open — never by a simulator or mock in the operational profile (§16.5); readiness of C12 (detector available, dog state fresh — `NOT_DETECTED` when Billie is absent) and C14 reported; external network disconnected; clock offset and latency over the home Wi-Fi; heartbeat with the console in the background; scheduling jitter of the driver, arbiter and supervisor loops under representative perception load (SC-01, static); per-process resources; rates against the interface register; ordered shutdown.
- *Acceptance:* SW §32.4 criteria. *Finalized by:* INC-13.

**CC-2 — Manual-mode verification, restart prevention in the operational profile, mapping and preliminary localization** (#105, #57, #99, #9)
- *Entry:* H-5 and **H-7** (first PQR v1 version, restricted to PC-4 and OC-B) for step 1; **H-7F** for steps 2 and 3. *Identifiers:* SVO-SYS-009, SVO-SAF-004, -008, -009, -012, -019, SVO-MOB-010, -014, SVO-NAV-001 (E6); SC-01 (manual load); SC-06 (preliminary); VO-29 (RP, operational profile).
- *Configuration:* operational profile; Billie excluded from the operating area. Step 1 in PC-4, OC-B, robot secured with the driven wheels off the floor; later steps in PC-5, OC-F, after the operational restart-prevention evidence of step 1 is accepted and the v1 version that adds the floor is in force (H-7F).
- *Method:*
  1. **Restart prevention in the operational profile (PC-4):** during hold-to-run motion, operate the independent stop with targets above and below the `FLT-BASE-NOMOTION` threshold; the serial trace shows `m 0 0` on lease loss; perform the re-arm sequence (§10.7); no motion on reset; motion only after the latch is cleared and a new explicit request is made. Time from each triggering event (supervisor stopped, arbiter stopped, software stop, heartbeat stopped, command stale) to zero on the serial line and to wheel cessation, per layer.
  2. **Floor (PC-5):** hold-to-run manual motion; the same timings under manual load; wheel turned by hand while inhibited to confirm the uncommanded-motion fault and its text; stalled-wheel detection; map the home with the manual source and confirm the navigation source is refused in mapping mode.
  3. **Preliminary localization characterization (SC-06, part 1):** covariance at stationary poses across the home and along manually driven paths; displacement test with the robot lifted and moved by hand in `MONITORING` with the motor branch open (an uncommanded-motion latch, if raised, is expected and cleared); loss and recovery of localization validity recorded.
- *Acceptance:* SW §32.4 criteria, with the AN-08 conditional estimates confirmed or revised from the measured jitter. *Output:* the home map with identity; candidate routes for validation (#9); a preliminary `P-NAV-03` proposal for PQR v2 (§17.2).

**CC-3 — Autonomous verification, Billie excluded** (#57, #105, #99, #68)
- *Entry:* **H-8** (PQR v2). *Identifiers:* SVO-NAV-004, -012, -017, SVO-SYS-001, SVO-MSN-012, SVO-OPS-003 (motion rows), SVO-OPS-011 (under load), SVO-NAV-013 (E6 confirmation) (E6); SC-01 (navigation load), SC-06 (autonomous), SC-13 (under load); VO-20 (mission scenarios), VO-21 (confirmation).
- *Configuration:* PC-5, OC-F, on the validated routes; operational profile; Billie excluded from the operating area. Mission states that need a valid dog detection use the stimulus fixed per objective under §16.5.
- *Method:* localization validity including after displacement; scan stopped (lidar data link interrupted or its driver process stopped); obstacle in the stop zone (physical object); cancellation from each mission state; degraded-operation rows by physical or process-level actions on the robot (Pi link interrupted, workstation Wi-Fi off, a node stopped), never by mock or injection code in the operational profile; restrictions R-1 to R-7 present and effective; route validation; consumption and endurance on a representative mission (Blomiky).
- *Acceptance:* SW §32.4 criteria; `P-NAV-03` accepted or revised from the autonomous data.

**CC-4 — Stationary observation session** (#80)
- *Identifiers:* SVO-COG-008, SVO-COG-016 (E6).
- *Configuration:* PC-3, robot localized and stationary, **motor branch open and verified**; Billie present in ordinary activity; operational profile in `MONITORING`.
- *Method:* the robot produces only its operational structured records; no raw image, audio or thermal recording is enabled. The reference is independent: the owner's annotation of moving and stationary intervals, made live or from an external recording made with a separate device and held outside the repository (§8.6). Map-position validity under each stated condition.
- *Acceptance:* agreement rate set with the labelled data (SW §32.6); binary validity criteria.

**CC-5 — Evidence review, regression and PQR v3 proposal** (#106 step 1)
- Each prerequisite the proposed PQR relies on is checked against its evidence in its own issue (§17.3); the D2→D3 regression review of §17.8 is completed; the proposed envelope and restrictions are derived from CB-7, CC-2 and CC-3 data; the D3 candidate is tagged and its identities are entered in the proposal (§17.8).

### 12.7 Campaign D procedures

**CD-1 — Prerequisite review and PQR v3 acceptance** (#106 steps 1 and 2): hold point **H-9**. The record is accepted **before** physical MV-01, with firmware, hardware and configuration identities matching the D3 system as §17.8 defines, and each element citing its evidence.

**CD-2 — Physical MV-01** (#106 step 3; #105)
- *Identifiers:* SVO-SYS-003 (E6, E7), SVO-SYS-007, SVO-MSN-004, SVO-MSN-005 (E7); SVO-MSN-015 (E7, recorded under #105).
- *Configuration:* PC-6, OC-F; D3 release; PQR v3; MV-01 authorization; owner nearby throughout; Billie behind the barrier of §17.5.
- *Method:* the thirteen steps of SW §32.6 with their pass criteria; the owner's annotated timeline as independent reference; the tolerance for step 12 is fixed before the run.
- *Abort:* the common conditions, and any departure from the PQR restrictions.

**CD-3 — Review and owner disposition** (#106 step 4): hold point **H-10**; results and dispositions as §17.4 and §19.

### 12.8 Measurement, instrumentation and automated analysis

This section allocates the owner's equipment within the existing procedure frameworks. It is not a
separate instrumentation programme. The methodology requirements of ICP-F04 (reference-current
method, F2 signal states, logic-analyser suitability, uncertainty propagation, supply transients,
battery ADC terms) are stated here and in §10.5, §10.6 and CB-3; their detailed resolution belongs
to PREP-A, CA-5 and the procedure-preparation assignments of the activities that use them.

**12.8.1 Equipment (owner-confirmed 2026-12-07).** Availability of EQ-1 to EQ-6 is resolved.
Owning an instrument establishes neither its accuracy, its calibration status, its suitability nor
its correct configuration: each is established for the activity that relies on it (CA-5 and the
procedure).

| ID | Equipment | Principal use |
|---|---|---|
| EQ-1 | NANKADF programmable DC power supply, 30 V, 10 A | Source for initial electrical and motor bench commissioning (§10.6) |
| EQ-2 | UNI-T UT61E+ digital multimeter | Preferred precision DC voltage reference (VO-23 and quantitative DC voltage) |
| EQ-2 | AstroAI DM6000AR multimeter with K-type thermocouple | General measurements, continuity, resistance, supplementary voltage, cross-checks, temperature |
| EQ-3 | OWON VDS1022I USB oscilloscope | Voltage levels and analog transients |
| EQ-3 | USB logic analyser, 24 MHz, eight channels, with test hook clips; PulseView 0.4.2 (installed and launched on the MacBook Pro; acquisition not yet verified) | Simultaneous digital states and timing |
| EQ-4 | Blomiky 4.8–60 V, 100 A battery power and consumption analyzer | Average current, power, charge, energy, endurance |
| EQ-4 | Pololu ACS724 ±10 A carrier (#4043) and ±20 A carrier (#4045) | Quantitative transient current with the oscilloscope |
| EQ-5 | Etekcity LaserGrip 1080 IR thermometer; Alpha Grillers probe thermometer; the K-type thermocouple | Temperature |
| EQ-6 | Mechanical commissioning fixtures (stand, barrier, course markers, objects of known height) | Adequacy verified against each procedure |
| — | Miniature grabber probes; MacBook Pro (M4 Pro, 24 GB) as primary workstation; Dell OptiPlex as alternative instrumentation computer | Probing; acquisition and analysis |

**12.8.2 Allocation by measurement.**

| Measurement | Principal instrument | Activities | Configuration and limitations |
|---|---|---|---|
| Precision DC voltage | UT61E+ | CB-2 to CB-6 | Reference for VO-23 and every quantitative DC voltage; the AstroAI is a supplementary and gross-error check |
| Continuity, resistance, supplementary voltage | AstroAI | CA-1 to CA-4 | Design-critical resistances (pull-downs, input to ground) also with the UT61E+ |
| Analog levels and transients: VMOT at TP1, `+5V_LOGIC`, IN-line and enable levels during undefined states, ripple, sag, ACS724 output | OWON VDS1022I | CB-2, CB-3 (VO-24), CB-4 to CB-7 | Two channels with a common reference: USB isolation separates the instrument from the computer, not one channel from the other. The ground clip goes only to logic or power ground, never to an H-bridge output; motor-terminal voltage, if needed, as the difference of two ground-referenced channels. Bandwidth, sample rate and record length are checked against the edge and interval of interest in the procedure |
| Simultaneous digital states and timing: IN1–IN4, reset, serial, encoder A/B | Logic analyser with PulseView | CB-2 (SC-02), CB-5 (F2, polarity), CB-6 (RP, PWM, quadrature) | 5 V logic nodes only. A fixed threshold cannot resolve an undefined analog level: an input between the bridge's low and high thresholds may read either way, so undefined-state evidence always includes the oscilloscope level. Sample rate at least ten times the fastest edge of interest (PWM and encoder edges at maximum speed); record length sufficient for the boot interval; channel loading checked |
| Battery-side current, power, charge, energy, endurance | Blomiky | CB-4, CB-6 part 2, CC-3 | Averaging display; insertion side recorded, because a low-side shunt shifts the ground reference seen by VO-22; export capability to be verified, otherwise readings at fixed intervals |
| Transient and branch current | ACS724 ±10 A preferred; ±20 A where headroom is needed | CB-5 to CB-7 | Inserted only de-energized at the harness insertion point; carrier and terminal current and thermal ratings respected regardless of measurement range; a measurement device, never overcurrent protection |
| Temperature rise | Thermocouple on the L298N heatsink (quantitative); IR thermometer (surveys); probe thermometer only where its conductive probe is safe | CB-5, CB-6 | Electrically insulated, thermally coupled mounting; heatsink or package surface is not junction temperature; IR emissivity, reflected radiation, distance and spot size stated; logged with current, voltage, load and elapsed time against the VO-09 criteria and component ratings |
| Stopping distance and time | Measured course, owner video, tool encoder log, branch-current trigger | CB-7, CC-2 | Video frame period bounds the timing resolution |

**12.8.3 Where current is measured.** Supply or battery current, motor-branch current and the
current in one motor winding or bridge output path are different quantities: PWM operation,
current recirculation in the bridge and stored energy make them unequal. Branch and battery-side
currents are the planned measurements. Winding current is not inferred from branch current; it is
measured in a motor lead only where the procedure justifies it and the design record provides a
de-energized insertion point. Results feed VO-09, VO-13, SC-03, the DD-01 suitability stages
(§10.4) and the power budget.

**12.8.4 Instrument readiness and characterization (CA-5).**

- *Supply:* §10.6, including the transient considerations of its current-limit row.
- *UT61E+:* the specification of the actual variant is verified (range-specific resolution,
  percentage of reading, digit contribution, temperature and environmental conditions, and the
  period over which the specification applies). Planning context, to be verified: about 10–11 mV
  error bound near the 12.6 V full-pack voltage (consistent with ±(0.05 % + 5 digits) at 1 mV
  resolution), against about 119 mV for the AstroAI under the specification previously considered.
  The historical battery-referred ADC step of about 25.5 mV (4.573 V × 5.7012 / 1024; planning
  only, not a V2 result) shows why the UT61E+ is the reference: its bound is below half a step,
  whereas the AstroAI's spans several steps. The UT61E+ is not treated as a traceably calibrated
  standard without supporting evidence, and the uncertainty budget says so. Its suitability as the
  reference does not by itself establish that the total battery calibration uncertainty is
  acceptable; that follows from the full budget (§12.8.5).
- *ACS724:* product identity and transfer function verified from the datasheet and carrier
  documentation (nominal 200 mV/A for ±10 A and 100 mV/A for ±20 A, zero near half the 5 V supply,
  ratiometric); offset and sensitivity against a characterized reference current; supply-voltage
  dependence (the supply is measured); noise; repeatability; warm-up and temperature effect;
  bandwidth with the carrier's filtering; saturation; wiring and terminal ratings; grounding of the
  output into the oscilloscope. The reference-current method accounts for the reference meter's
  current accuracy, range, resolution and burden voltage, its input, fuse and continuous-current
  limits, and the test load's resistance, power rating and temperature dependence, and states the
  reference-current uncertainty. The UT61E+ is not assumed to measure the full ±10 A or ±20 A
  range; beyond its appropriate range a separately characterized reference arrangement is used.
- *Oscilloscope and logic analyser:* acquisition and export verified on the chosen computer before
  any procedure relies on them; probe attenuation and compensation; trigger configuration. Before
  the logic analyser is connected to the robot, its permissible input-voltage range, threshold
  characteristics and loading are verified for the actual unit; its sample rate is set from the
  minimum pulse width, the event frequency and the required timing resolution. Compliance with
  analog input-level requirements is shown with the oscilloscope, never with the logic analyser; repeatability across repeated start-up and reset trials is a
  procedure requirement, not an instrument assumption.
- *Thermocouple:* compared with the probe thermometer at ambient.
- Each result is a readiness record (§18.3) naming the instrument by model and serial number.

**12.8.5 Measurement uncertainty.** Every quantitative result states its uncertainty using a
documented propagation method suited to the measurement and its acceptance criterion. Manufacturer
error bounds, resolution, repeatability, systematic errors (ground offsets, insertion, loading)
and the resulting standard-uncertainty contributions are kept distinct, and correlated
contributions are distinguished from independent ones. Maximum error bounds are not combined by
root-sum-square without a justified statistical interpretation (for example, a stated distribution
converting a bound to a standard uncertainty). Acceptance is
derived from the approved designs and the characterization evidence; no new acceptance threshold
is invented here (SW §32.6).

**12.8.6 Synchronization.** The instruments are not hardware-synchronized. Where results from
different instruments are combined, alignment uses a shared event visible to both (for example a
branch-current step seen by the oscilloscope and the tool log) and its uncertainty is stated; no
alignment better than that is claimed.

**12.8.7 Automated acquisition and analysis.** Computer-based capture and automated analysis are
preferred wherever practical; elaborate instrument-control software is not built where export and
a short script suffice.

| Source | Capture | Status |
|---|---|---|
| Commissioning tools | Command, reply, encoder and timing logs with evidence-record output | INC-6, INC-8 |
| Logic analyser | PulseView or `sigrok-cli` export (CSV or VCD) | Acquisition to be verified in CA-5 |
| Oscilloscope | OWON software waveform export (CSV) | Software and platform to be verified in CA-5 |
| UT61E+ | Computer interface through vendor software or an open-source reader; support for the "+" variant is not assumed; manual readings acceptable | To be verified in CA-5 |
| Blomiky; thermocouple | Readings at fixed intervals (photographed display where useful) unless an export is verified | — |

Lightweight Python analysis turns these files into plots, summary statistics and the §18.3
evidence record: current against time, start-up peak, average and RMS current, voltage sag and
ripple, reset and boot duration distributions, PWM duty and frequency, encoder count and phase
relationships, calibration fit residuals, voltage error against the reference, temperature rise
against time, tracking response, energy and endurance. Workstation-side scripts are written by the
procedure-preparation assignment that first needs them (expected for CB-3 and CB-5), reuse the
existing Python tooling, and are excluded from every target profile. Raw files are stored outside
the repository with a manifest of hashes (§18.4).

**12.8.8 Additional equipment.** None is identified as generally necessary. An accessory that a
procedure genuinely needs (for example a probe adapter, an insertion fixture or a bleed load) is
identified at that procedure's preparation or at H-2.

---
## 13. VO and SC allocation

All 29 hardware verification obligations (HW Appendix A) and all 17 software characterization
obligations (SW §36.5) are allocated. Definitions are the approved ones and are abbreviated here.
"Required before" repeats the approved condition and names the plan gate that preserves it.
Ownership is unchanged from the issues. This table allocates; it carries no status.

### 13.1 Hardware verification obligations

| ID | Objective (abbreviated) | Issue | Activity | Prerequisites | Required before → gate in this plan | Evidence | Downstream input |
|---|---|---|---|---|---|---|---|
| VO-01 | Installed Motor Nano firmware build | #45 | CB-1 (controlled installation, OD-04) | L-1, L-6 | Any powered motor test → L-7, before CB-5 | Firmware identity record | Runtime identity (#98); PQR firmware field |
| VO-02 | Motor Nano seating in J7/J8 | #64 | CA-1 | PC-0 | First power-up of the stack → L-1, before CB-1 | Inspection record | — |
| VO-03 | PCB inspection; continuity of H-J3, corrected H-J4, H-J5, H-J6 | #64 | CA-1 | PC-0 | Powered motor tests → L-2, before CB-5 | Continuity table | Harness identity in the PQR |
| VO-04 | H-J1/H-J2 pin mapping and encoder supply polarity | #64 | CA-1 | PC-0 | Powered motor tests → L-2, before CB-5 | Continuity table | — |
| VO-05 | Distribution wiring continuity, tightness, routing | #53 | CA-2 | PC-0 | Integrated power-up → L-3, before CB-0 | Inspection record | — |
| VO-06 | Wheel identity, direction per command sign, encoder identity and sign, internal negative feedback per firmware channel (corrected J4; §10.9) | #52 | CB-5 (open loop); confirmed at the first closed-loop command in CB-6 | L-1, L-2, L-7, L-10, L-11, L-12; H-3 | **Any closed-loop `m` command** → L-13, H-4, before CB-6; software gate V2-MOB-016 | VO-06 record with the polarity table; accepted host-side sign calibration | `P-MOB-04`; PQR direction and sign field |
| VO-07 | Counts per wheel revolution | #52 | CB-6 | L-13 | Odometry use → L-15, before CB-7 and Campaign C | Accepted calibration record | `P-MOB-03`; `diff_drive`; odometry |
| VO-08 | Motor suppression capacitors present | #64 | CA-1 | PC-0 | Noise assessment → before encoder or interference anomalies are assessed in CB-6 | Inspection record | Interpretation of CB-6 data |
| VO-09 | Motor current (running, start, stall), bridge voltage drop, module temperature | #67 | CB-5 (initial open loop), CB-6 (closed loop; battery; protected stall method) | L-14a; L-11, L-13 | Battery-powered motor activity → L-14b; sustained motor operation → L-14c, before CB-7 | Current and temperature records with uncertainty | Staged component suitability (§10.4); envelope; power budget |
| VO-10 | Installed L298N module against the MDU-1049 reference; jumpers | #64 | CA-1 | PC-0 | Start-up-state assessment → before the DD-01 design record, H-2 | Inspection record with photographs and input resistances | Pull-down design (§10.4) |
| VO-11 | Jetson USB allocation; CH340 identification strings; deterministic role association | #66 | CA-3 (allocation), CB-2 (strings, determinism) | L-6 | Software integration → before any driver relies on a role name on the target (CB-2 is the first use) | Port map; ten-restart record | Site configuration; device rules (INC-6) |
| VO-12 | OAK-D USB cable and power suitability | #66 | CA-3 (cable), CB-2 (enumeration), confirmed under streaming in CB-9 | L-6 | Perception integration → before CB-9 results are relied on | Record | Detector deployment |
| VO-13 | Motor data: gear ratio, encoder PPR and output type, rated and stall current | #67 | CA-2 (documentation), CB-6 (measured confirmation) | — | Motor-current limits, encoder pull-ups → before H-2 (preliminary suitability, L-14a) and before CB-5 | Documentation record | Switch and fuse selection; current limits |
| VO-14 | Main fuse: DC voltage rating, DC interrupting capability, time-current, holder, coordination | #53 | CA-2 | PC-0 | Ratings and coordination for any powered activity through it, from any source → L-4a; **any battery-powered test relying on it, including bench tests** → L-4b; H-1 | Suitability conclusion with documentation | Replacement decision |
| VO-15 | Master switch DC rating and breaking behaviour; terminal strips; conductors | #53 | CA-2 | PC-0 | Tests relying on those components, from any source → L-5, H-1 | Suitability conclusion | Replacement decision |
| VO-16 | Distribution voltage drops under load | #68 | CB-4, CB-6 | L-3 to L-6, L-8 | Integration → before D2 and Campaign C | Voltage records per scenario | Battery thresholds (AN-07, #44) |
| VO-17 | Jetson carrier input range and polarity; input voltage under load | #68 | CA-2 (documentation), CB-4 | as VO-16 | Battery warning and shutdown policy → before threshold acceptance, H-5 | Documentation; voltage record | `P-PWR-05` to `-07` |
| VO-18 | GeeekPi model, range, USB-PD behaviour; input under load | #68 | CA-2 (documentation), CB-4 | as VO-16 | Battery policy; Pi peripheral power budget → H-5 | Documentation; voltage record | `P-PWR-05` to `-07`; Pi budget |
| VO-19 | `+5V_LOGIC` at TP2 under representative conditions | #68 | CB-2 (first measurement), CB-4 (load scenarios), CB-6 (running) | L-6 | Powered motor operation → L-12, before CB-5 | Voltage record | Encoder and bridge logic margin |
| VO-20 | Battery-side consumption per scenario | #68 | CB-4, CB-6; mission scenarios in CC-3 | L-4a, L-4b, L-5, L-8 | Endurance estimate → before VO-21 | Current records | Endurance; power budget |
| VO-21 | Battery endurance | #68 | CB-6 (bench discharge run), confirmed on a representative mission in CC-3 | VO-20 | Mission planning → first figure before H-5; confirmed before MV-01 route and duration planning, CC-5 | Endurance record | Mission duration; PQR restrictions |
| VO-22 | Ground-return currents and offsets | #69 | CB-3 | L-6 | Battery-measurement acceptance → before H-5 | Offset record | Measurement uncertainty |
| VO-23 | Sensor Nano ADC reference on the Jetson port; divider calibration | #69 | CB-3 | L-6, L-7S; D1a | Battery protection reliance → L-16, before PQR v1 | Accepted calibration record with the UT61E+ identity, fit residuals and uncertainty budget | `P-PWR-01`, `-02`; C5 |
| VO-24 | Sensor Nano unpowered-input and partial-power behaviour; sequencing or protection arrangement | #69 | CB-3 | L-6 | Integrated battery-powered tests exposing the conditions (evaluation) → L-8, before CB-4 on battery; relying on the circuit (arrangement) → L-9, before PQR v1 | Evaluation record; accepted arrangement | Power-up procedure; `P-PWR-09` |
| VO-25 | IMU physical orientation against CAD `imu_link` | #70 | CA-3, CB-3 | — | IMU use → the IMU input stays disabled until an accepted record exists (#74) | Accepted calibration record | Optional IMU input |
| VO-26 | Pi I²C bus 1 loading | #70 | CB-10 (first step) | D1b | Thermal integration → before thermal characterization results are relied on | Record | Thermal node reliability |
| VO-27 | ReSpeaker variant | #70 | CA-3 | — | Audio integration (non-blocking) | Record | Audio control configuration |
| VO-28 | Sensor Nano stack location, unmodelled masses, antenna clearance | #70 | CA-3; CAD check of the DD-01 mounting in CA-4 | — | Authorized CAD review | Record | Input to a CAD revision if the owner authorizes one |
| VO-29 | DD-01 functions F1, F2, F3, with restart prevention | #65 | CA-4 (install), CB-5 (F1, F2, RP open loop), CB-6 (RP closed loop), CC-2 step 1 (RP operational), CB-7 (F3 stopping data and accessibility) | H-2, H-3 | F1, F2 → L-10, L-10V, L-11; F3 for the restricted, supervised envelope → L-17, H-5, before PQR v1 (OD-03); F3 for unrestricted autonomous operation → HW §19.4, outside the MVP | Design record; verification records; qualification record | PQR electrical-safety field |

### 13.2 Software characterization obligations

| ID | Measurement (abbreviated) | Issue | Activity | Prerequisites | Needed for → how it is accepted | Evidence |
|---|---|---|---|---|---|---|
| SC-01 | Scheduling jitter of driver, arbiter and supervisor on the Jetson under load; lease delivery delay | #99 | CC-1 (static), CC-2 (manual load), CC-3 (navigation load) | D2; PQR v0, v1, v2 | AN-08; `P-MOB-07`, `P-SAF-02` → confirmed or revised before PQR v3; DFR-01 and DFR-02 triggers evaluated on the data | Timing distributions |
| SC-02 | Motor Nano reset and boot duration after port open | #45 | CB-2 | D1a | `P-MOB-09` → accepted or revised | Distribution over repeated opens |
| SC-03 | Wheel-speed capability and PID tracking against voltage and load; stopping distance and time | #67 | CB-5 (initial current), CB-6 (tracking), CB-7 (load, stopping) | L-13, L-14a–c | `P-MOB-10` to `-14`, `P-SAF-04`, `-06`, `P-NAV-08` → owner accepts at H-5; envelope enters the PQR | Step responses; stop records |
| SC-04 | Odometry error growth on the home's floors | #67 | CB-7 | L-15 | `P-MOB-17`; AN-05 → accepted at H-5 | Course records per surface |
| SC-05 | Lidar scan rate, latency, minimum-range behaviour | #57 | CB-8 | D1b | `P-NAV-04`; AN-09; AN-11 → accepted before PQR v2 | Rate and latency records |
| SC-06 | Localization covariance in the home, including after displacement | #57 | CC-2 (preliminary: stationary, manually driven, displacement); CC-3 (autonomous) | PQR v1 and map (preliminary); PQR v2 (autonomous) | Preliminary `P-NAV-03` → before PQR v2; final `P-NAV-03` → before PQR v3 | Covariance records |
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
  R --> Q["PQR no longer matches<br/>→ evidence review (§17.8)<br/>→ new PQR version"]
```

Nominal values are never edited because a measurement differs from them. `geometry.yaml` and the
in-file calibration slots stay as they are; measured values exist only in the accepted-calibration
layer (SW §26; `tools/calibration`).

### 14.2 Accepted calibration records

| Record | From | Format and provenance | Consumers | Recalibration or requalification trigger |
|---|---|---|---|---|
| Host-side motor direction and encoder signs, with the internal-polarity confirmation they rest on | CB-5; confirmed in CB-6 | Per #96: procedure, measurement time, evidence reference, units, accepted by, accepted time, CAD baseline tag; plus harness identity, firmware identity and the per-channel polarity table (§10.9) | `motor_nano_driver`; PQR | Any change to J1, J2 or J4, motor or encoder wiring, motors, or Motor Nano firmware (including a localized correction) |
| Counts per revolution | CB-6 | As above, with repeatability | `diff_drive`; odometry | Motor or encoder change |
| Effective wheel radius and separation | CB-7 | As above, with uncertainty. The owner accepts an effective value, or records that the nominal value is used with the measured error | `diff_drive`; odometry | Wheel, tyre or chassis change; new CAD baseline tag (record becomes stale) |
| Battery divider ratio and conversion reference | CB-3 | As above, with the reference meter identity (UT61E+), the fit model and residuals, the uncertainty budget and the Sensor Nano firmware identity | `battery_monitor`; C5 | Divider, Sensor Nano, its USB port or its firmware changed; drift against a reference check |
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
| Signs, counts, wheel geometry | CB-5 to CB-7 | Physical odometry evidence (CB-7, Campaign C); INC-11 is verified on simulated values and does not wait | Simulated values in E2 and E3; closed-loop motion refused |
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
| Jetson operational | D2 | Clean install, build, unit tests; launch with the physical devices to `MONITORING`; an absent or disconnected device shown as its explicit unavailable state, by physical disconnection with the motor branch open; identity complete. The operational profile never launches simulators: simulated startup and fault injection are E2 and E3 evidence of the CI and simulation profile |
| Pi operational | D2 | Clean install in the container image; launch with the physical devices; unavailable states as for the Jetson; store integrity; report generated |

### 15.2 Checkpoints

| Checkpoint | Content | Ready when | Enables |
|---|---|---|---|
| D0 — Development | MacBook Pro, `billiebot-dev`; E1–E4 | Now; extended by every increment | All offline work |
| D1a — Base commissioning | Jetson commissioning profile with the Motor Nano and Sensor Nano tools | INC-6 merged and tagged; CB-0 done | CB-2 to CB-7 |
| D1b — Perception commissioning | Jetson commissioning profile with lidar and RGB-D tools; Pi commissioning profile | INC-8 merged and tagged | CB-8 to CB-10; passive collection |
| D2 — Integrated verification | Both operational profiles | INC-13 merged; simulated MV-01 passes; tagged | Campaign C |
| D3 — Qualified operational release | Operational profiles at the release tag defined in §17.8: the evidenced candidate plus the PQR v3 file only, with the identities that PQR v3 names | Campaign C corrections merged; accepted calibration and parameters in place | Campaign D |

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
owner decides the extent, and the decision is recorded on the issue. Between D2 and D3 this is
done by the explicit loop of §17.8.

### 16.5 E6 physical verification without operational mock paths (ICP-R05)

Operational profiles contain no mock device, simulator or synthetic observation path (§8.3,
§15.1). Every condition an E6 objective needs is created physically or at process level on the
real system:

| Condition to exercise | Compliant method | Not permitted |
|---|---|---|
| Device or data unavailable | Interrupting the sensor's data link or stopping its process on the target, motor branch open unless the objective needs motion | A simulator or mock in the operational profile |
| Supervision loss | Workstation Wi-Fi off, or the console closed | An injected heartbeat fault |
| Pi link loss | Network interrupted, or the Pi container stopped | Injection code |
| Lidar stale | Lidar data link interrupted or its driver process stopped | A synthetic scan |
| Obstacle in the stop zone | A physical object | A synthetic scan |
| Mission states that need a valid dog detection (observation, repositioning, proximity hold and cancellation from them) | Per objective, fixed in the CC-3 procedure from the objective's criterion, the PQR restrictions, the perception architecture and the environment: Billie herself behind the §17.5 barrier, outside the operating area and in view, where the PQR v2 version states that arrangement; or, only where the criterion concerns mission-state behaviour and not the dog, a physical surrogate that the unchanged production detector and estimator accept, with the justification recorded | A surrogate as evidence for an objective that requires the real dog (detection, observation quality, dog-state accuracy); any synthetic observation fallback |

If no compliant stimulus exists for an objective within the PQR in force, the objective is
reported to the owner, not evidenced with an unsuitable stimulus. Startup and fault-injection
verification with simulators is E2 and E3 evidence in the CI and simulation profile.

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
to (fixed without circularity, §17.8), and authorizes only what that evidence supports. The stages
are logical: version numbers increase monotonically and a stage may hold several versions (for
example a v1 version limited to the stand, then one that adds the floor).

**Mode authorization is not authorization to move.** A PQR mode field satisfies only condition C6.
At every request and while moving, the supervisor still requires every applicable condition C1–C14
of SW §23.4 with its freshness limit; no stage relaxes, suspends or stands in for any of them.
Evidence that a condition *can* be met (for example an accepted battery calibration) is distinct
from its satisfaction at runtime (a valid, fresh battery state above critical). No activity
bypasses a condition to obtain the evidence that establishes it: evidence that needs motion before
a condition can be met is obtained in a commissioning activity (SW §23.10), not by relaxing the
condition.

| Stage | Authorizes | Entry evidence, accepted before the version | Initial limits and their basis | Restrictions recorded | Accepted at |
|---|---|---|---|---|---|
| **v0** (several versions) | **No operational mode.** Commissioning activity entries only, each executable only when its own preconditions are met | Staged (ICP-F02): (1) initial version: CB-2 and CB-3 entries (no motor commands), once D1a and their preconditions exist (L-1, L-3, L-4a, L-5, L-5S, L-6); independent of DD-01 (§7.4 g); (2) CB-4 entry after the battery and partial-power prerequisites (L-4b, L-8); (3) CB-5 entry (H-3), CB-6 entry (H-4), CB-7 floor entry (L-14c, L-15, L-10V for OC-F); (4) CB-8 to CB-10 entries after D1b and their own prerequisites | Per entry: commands (zero and non-zero `m` listed separately, §12.1), PWM or speed limit, burst length | Per entry | D1a; after L-4b and L-8; H-3; H-4; before CB-7; D1b |
| **v1** | `MANUAL` only | Firmware identities of both Nanos (L-7, L-7S); VO-02 to VO-05, VO-10; VO-14, VO-15 conclusions (H-1); VO-06 with internal negative feedback; VO-07; VO-09 complete; F1 and F2 verified; RP verified in the commissioning profile (CB-5, CB-6); F3 qualified for the restricted, supervised envelope in OC-B and OC-F on commissioning-profile evidence (L-17, H-5); VO-16 to VO-19, VO-22, VO-23 and the VO-24 arrangement; battery calibration and policy thresholds accepted (power-system qualification); SC-02, SC-03, SC-04 and the wheel geometry record; D2 identity; CC-1 evidence including SC-01 (static), SC-12, SC-14, SC-16 | Manual envelope not above the smaller of the design's provisional manual envelope and the speeds characterized in CB-7; timing parameters at the AN-08 conditional estimates, supported by the static jitter of CC-1 and the E2 timing tests; stage B, then stage C (below) | Billie excluded from the operating area; named rooms; stage B: PC-4 and OC-B only; stage C: OC-F with its cable and separation restrictions; F3 scope stated | H-7 (stage B); H-7F (stage C) |
| **v2** | `MISSION` **for integrated verification only** | v1 evidence; CC-2 evidence (lease, stop and supervision timing per layer; SC-01 under manual load; RP in the operational profile); preliminary SC-06 (stationary and manually driven) and a preliminary `P-NAV-03`; SC-05 (CB-8); a map with identity and routes validated against it (#9); navigation readiness: the E3 navigation and mission scenarios passing at the D2 tag, collision-monitor zones and navigation envelope generated from the accepted CB-7 stopping data; C12 and C14 readiness shown in CC-1 (a fresh `NOT_DETECTED` state is a valid dog-awareness input when Billie is absent) | Navigation envelope not above the v1 manual envelope or the limits derived from the stopping data; `P-NAV-03` at its preliminary value, never looser than the design's provisional bound | Billie excluded from the operating area (she may be behind the §17.5 barrier outside it if the version states so, §16.5); named validated routes; verification envelope; owner at the OC-F stop station | H-8 |
| **v3** | `MISSION`, restricted operational, for MV-01 | v2 evidence; CC-3 and CC-4 evidence; the perception evidence of #80 and #81; #99 evidence; SC-06 (autonomous) and the final `P-NAV-03`; SC-01 under navigation load; VO-21; the §17.8 review; D3 identity | Envelope and timing from the accepted CB-7, CC-2 and CC-3 data | R-1 to R-7; Billie behind the barrier of §17.5; envelope; rooms and routes; OC-F | H-9, **before** physical MV-01 |

**PQR v1 bootstrap (ICP-F03).**

| Stage | Content | Relies on |
|---|---|---|
| A — Commissioning-profile qualification | Before the first v1 version: electrical stopping functions (F1, F2); internal feedback qualification (VO-06); commissioning-profile restart prevention (CB-5, CB-6); F3 qualified on commissioning evidence, including floor stopping distance and accessibility (CB-7, H-5); power-system qualification; drive and operating limits | Commissioning activities under their own v0 entries |
| B — Stand-restricted operational verification | First v1 version: `MANUAL` restricted to PC-4 and OC-B, robot securely supported, driven wheels off the floor. CC-2 step 1 collects the operational-profile restart-prevention evidence | The protection established in stage A. The evidence being collected is not a prerequisite of the activity that collects it |
| C — Expansion to floor operation | A later v1 version adds floor operation after the stage B evidence is accepted, with the OC-F arrangement verified (L-10V), floor stopping-distance evidence (CB-7), accessibility and the cable and separation restrictions (§10.8) | H-7F |

All runtime authorization conditions (C1–C14) apply in every stage.

**Preliminary values.** A value used by a v1 or v2 version before its final characterization (for
example the preliminary `P-NAV-03` from CC-2, or timing values before SC-01 under navigation load)
is accepted by the owner as a preliminary value through its normal change class, marked
*preliminary* in the evidence record, and compensated by the restrictions of the stage. It is not a
final characterization result; the final value supersedes it and triggers §17.8. Parameters may be
refined with evidence collected in properly authorized activities; each refinement is a new
configuration identity and, where it is motion-relevant, a new PQR version.

**F3 in every operational stage.** Every operational stage requires F3 qualified for the
restricted, supervised envelope in the stop configurations the version permits (OD-03, L-17). No
stage authorizes unrestricted autonomous operation; F3 qualification for that operation
(HW §19.4) is outside the MVP.

### 17.3 Evidence required before PQR v3 (#106 step 1)

| Source | Evidence that must exist and be accepted |
|---|---|
| #65 | F1, F2 and RP verified; F3 qualified for the restricted, supervised envelope in OC-B and OC-F (OD-03) |
| #45, #52, #64, #53, #69, #68, #67, #70 | Their VO and SC items as allocated in §13, with accepted calibration |
| #105 | SVO-MOB-006 (E5) and its 15 E6 objectives (§16.2). **Not** SVO-MSN-015 (E7) |
| #57 | SVO-NAV-001, -004, -012, -017 (E6); SC-05, SC-06; SVO-NAV-013 confirmation |
| #80 | Its five E5 and two E6 objectives; SC-07 to SC-09; detection thresholds set from E4 |
| #81 | Its four E5 objectives; SC-10, SC-11 |
| #99 | Its four E6 objectives; SC-01, SC-13, SC-15 |
| #101, #92 | SVO-OPS-006; SC-12, SC-14, SC-16 |
| #106 | SVO-SYS-003 at E3 (simulated MV-01) |
| Offline | Every E1–E4 objective of the 55 issues passing at the D3 candidate |
| §17.8 | The D2→D3 regression review complete, every changed item dispositioned |

### 17.4 Binding MV-01 sequence (#106)

1. Physical prerequisites, characterization, calibration and subsystem verification complete (§17.3; CC-5).
2. PQR v3 accepted, restricted and configuration-matched, authorizing `MISSION` (CD-1, H-9).
3. MV-01 activity authorization; physical MV-01 inside the accepted envelope and restrictions, owner nearby throughout (CD-2).
4. Results recorded per step and per objective as pass, fail or inconclusive against the SW §32.6
   criteria; the owner's operational validation disposition recorded (CD-3, H-10). A failed or
   inconclusive step is **not** converted into a pass by a restriction or by documenting the
   deficiency: #106 (and #105 for SVO-MSN-015) stays open with the outstanding evidence
   requirement; the corrective work is tracked in GitHub Issues; operation is restricted as
   necessary by a new PQR version; the affected steps (or MV-01) are repeated after correction; a
   change to the acceptance criterion itself is made only through the approved requirement-change
   process.
5. Any expansion only by a later owner-accepted PQR version.

The simulated E3 portion is independent of this sequence and precedes it (INC-13).

### 17.5 Billie and MV-01 (OD-05)

MV-01 includes steps in which the dog is in view or is encountered (steps 2, 4, 6, 11). R-7
forbids exposing Billie to an unqualified motion system, and "any operation with Billie free in
the area being considered for the PQR" is the promotion trigger of DFR-03. Detection of Billie by
the perception system is not qualification of motion near her (AN-11).

Approved arrangement (OD-05), stated as the PQR v3 environmental restriction:

- During every MV-01 step with the motor branch closed, Billie is behind a **physical barrier**
  that keeps her out of the robot's operating area. A second person holding her is not the
  arrangement.
- The barrier preserves the visibility that the perception and observation steps and the owner's
  observation need (the camera can see her through or over it), and its distance from every route
  and scan position is not less than a value the PQR states, derived from the accepted stopping
  data (SC-03) and the minimum observation standoff.
- The arrangement must let the approved MV-01 criteria be exercised as written; if an arrangement
  cannot, the arrangement is changed, never the criteria.
- Steps without motion (2 and 11) may be run with the motor branch isolated and verified isolated;
  she may then be free, under that activity's authorization.
- She is not called, startled or provoked to create a test condition. Step 6 (framing becomes
  inadequate) uses her ordinary movement behind the barrier, or is repeated another day.

Under this arrangement the DFR-03 trigger is not reached and MV-01 demonstrates the mission with
the real dog. Operation with Billie free in the operating area stays a future qualification
objective, unauthorized until DFR-03 is promoted through the requirement-change process and the
resulting work is evidenced.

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

### 17.8 Evidence regression and configuration matching between D2 and D3 (ICP-R04)

Campaign C produces corrections and parameter acceptances (envelope, timing, `P-NAV-03`, perception
thresholds, calibration). Each changes the configuration identity, so the PQR version in force
stops matching and operational modes become unavailable, as designed (SW §23.9). It may also
invalidate evidence already collected. The loop that keeps evidence and identity consistent:

1. **Change list.** Every change merged after D2 lists its changed items: parameters,
   calibration, envelopes, timing, firmware, hardware and software components.
2. **Impact assessment.** For each item, the dependent objectives are identified from the per-SVO
   report, the parameter register's consumers and the allocations of §13, and classified as
   unaffected (with the reason), re-verified offline (automatic at the new commit), or re-verified
   physically.
3. **Offline re-verification.** The tiers run at the new commit; the per-SVO report is
   regenerated.
4. **Physical re-verification.** Affected E5 or E6 objectives are repeated under a PQR version that
   names the new identity: an interim version within the same stage, with the same or tighter
   restrictions, whose evidence is this assessment.
5. **Disposition.** The owner records the disposition of each changed item on the issues.
6. **Freeze.** The loop repeats until the D3 candidate is frozen. The same loop applies to any
   change of effective calibration, timing, envelope, firmware or hardware at any stage.

**Identity without circularity.**

- The configuration identity is computed by the resolver from the motion-relevant effective
  configuration — calibration, geometry, envelopes, timing (SW §23.9). The PQR file is not one of
  its inputs; INC-5 implements and tests this.
- Firmware identities come from the CB-1 deployment records; the hardware identity (harness,
  DD-01 state) from the procedure records.
- The D3 candidate is an annotated tag on `main` with every motion-relevant change merged. It is
  deployed, and its runtime identity is recorded.
- The PQR v3 pull request names those identities and cites the candidate commit in its evidence.
  It changes only the PQR file and non-deployed documentation.
- After the merge, the D3 release tag is placed on the merge commit. A check shows that the diff
  between candidate and release touches only those files and that the runtime identity at the
  release reports the same configuration and firmware identities, so C6 matches.
- Any other change after the candidate returns to step 1.

The same pattern applies to D2 and the v1 and v2 versions.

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
| 2 | Offline verification complete | Every prescribed E1–E4 pair (330) passes at the D3 release; the per-SVO report shows none without evidence |
| 3 | Physical subsystem verification | VO-01 to VO-29 evidenced as allocated; the 12 E5 pairs pass |
| 4 | DD-01 functions | F1 and F2 verified; restart prevention verified; F3 qualified for the restricted, supervised envelope in OC-B and OC-F (OD-03) |
| 5 | Characterization and calibration accepted | SC-01 to SC-17 recorded; dependent provisional and preliminary parameters accepted or revised by the owner; accepted calibration records in place |
| 6 | Target deployment qualified | The six profiles qualified (§15.1); SC-15 evidenced |
| 7 | Integrated physical verification | The 27 E6 pairs pass; SVO-NAV-013 confirmation recorded |
| 8 | Restricted operational qualification | PQR v3 accepted and matching the D3 system (§17.8) |
| 9 | Physical MV-01 | The 5 E7 pairs pass; each of the thirteen MV-01 steps meets its SW §32.6 criterion |
| 10 | Owner operational validation disposition | Recorded on #106 |
| 11 | Formal closure | The 55 required issues closed by the owner on their own criteria |
| 12 | Deferred work and residual restrictions stated | A short close-out record lists the PQR version in force, its restrictions, the deferred refinements with their triggers, and the scope of the F3 qualification |

**Pass, fail and interim measures (ICP-R06).** Five things are kept apart:

| | Meaning |
|---|---|
| Passing mandatory objective | Its criterion is met, with accepted evidence bound to the configuration |
| Failed or inconclusive objective | Its criterion is not shown to be met; the issue stays open |
| Accepted interim operating restriction | A PQR version that limits operation while a deficiency is corrected |
| Accepted interim operational configuration | The PQR version and release in force at a given time |
| Formal completion of the V2 MVP | Every row of the table above is true |

An interim restriction or configuration never turns a failed objective into a passing one, and
documenting a deficiency does not satisfy its criterion. If a mandatory criterion cannot be met:
the issue stays open with its outstanding evidence requirement; corrective engineering is tracked
in GitHub Issues; operation is restricted as necessary; and only a genuine need to change the
governing criterion goes through the approved requirement-change process. Nothing is waived
silently.

### 19.2 What MVP acceptance does not require

Unrestricted autonomous operation, and F3 qualification for it; operation with Billie free in the
operating area; any deferred refinement (DFR-01 to DFR-09) that was not promoted; a new PCB
revision; firmware changes FW-1 to FW-7 (a localized RevB correction under §10.7 or §10.9 is not
one of them and is in scope only if needed); detection, thermal or acoustic performance beyond the
targets set from the labelled data.

### 19.3 What MVP acceptance may not omit

Any of the 228 requirements, the 374 prescribed pairs, the 29 VO, the 17 SC, the SVO-NAV-013
confirmation, any DD-01 prerequisite applicable to the modes the PQR authorizes, or the F3
qualification for the restricted, supervised envelope (OD-03). An item that cannot be met is not
dropped: it is reported to the owner, who decides by the approved requirement-change process.

**#65 and its conditional criterion.** #65 requires the emergency stopping capability to be
qualified "before any PQR allows unrestricted autonomous operation". The MVP authorizes no such
operation. The restricted qualification of OD-03 is recorded under #65 with its scope and is never
represented as qualification for unrestricted operation; the other #65 criteria (design record,
F1, F2, VO-29) are evidenced in full. How the conditional criterion is recorded at closure is the
owner's decision on #65's own criteria.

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

## 20. Owner decisions, equipment and execution prerequisites

### 20.1 Owner decisions

OD-01 to OD-06 are resolved planning decisions (§4). No owner decision was outstanding for
approval of this plan. The decisions that remain belong to execution and are taken at their hold
points (§7.5): the DD-01 design record including the floor stop arrangement and the
restart-prevention route (H-2); each activity authorization; firmware installation (CB-1) and any
localized correction (§10.9); each accepted calibration and parameter; each PQR version; the GOV-A
assignment and its ruleset actions; the MV-01 disposition.

### 20.2 Equipment

Availability of EQ-1 to EQ-6 is resolved (§12.8.1). Instrument suitability, accuracy and
configuration remain activity-specific obligations, established in CA-5 and in each procedure. No
general procurement is planned.

### 20.3 Execution prerequisites

These are expected prerequisites of execution, not obstacles to the plan's approval.

| Prerequisite | Needed for | Established by |
|---|---|---|
| ICP approved (Revision 2) and merged | Everything | Owner approval through ICP Prompt 1C, recorded on PR #114 and #63 |
| GOV-A executed | Any Tier 2 edit (INC-11 at the latest) | §9.4, separately authorized |
| Fuse, switch and distribution suitable or replaced | Powered activities through them (L-4a, L-5); battery activities (L-4b) | CA-2, H-1 |
| DD-01 design accepted, installed and verified | Any powered motor activity; floor motion needs the OC-F arrangement | H-2, CA-4, CB-5 |
| Supply and instruments ready | CB-2 onward | CA-5 |
| Firmware identities established | Powered motor activity (Motor Nano); battery calibration and PQR v1 (Sensor Nano) | CB-1 |
| Internal negative feedback confirmed | Any non-zero `m` command (`m 0 0` is not gated) | CB-5, H-4 (§10.9) |
| Commissioning tools deployed | Any device-commanding activity | D1a, D1b |
| Accepted battery calibration and thresholds | Any operational motion | CB-3, CB-4, H-5 |
| F3 qualified for the restricted envelope | Any operational motion | CB-5 to CB-7, H-5 |
| Container engine running on the development host | All offline verification | Owner starts it; no change needed |

---

## 21. Execution sequence after approval

Owner-accepted order of the first assignments (one assignment at a time, each separately
authorized):

1. **PREP-A** — Campaign A procedure preparation (below). It precedes INC-1 so that the owner's
   separately authorized inspection and instrument-readiness sessions can run in parallel with
   offline development.
2. **INC-1** — V2 interfaces, configuration core and ROS build tier (below).
3. **INC-2**.
4. **GOV-A**, separately authorized after INC-2 and before the first assignment that needs a
   protected Tier 2 change (§9.3).
5. **INC-3 onward**, as §6.4 and §7 order them.

**PREP-A — Campaign A procedure preparation.** A small documentation assignment:

| Item | Content |
|---|---|
| Deliverables | `docs/procedures/` procedures for CA-1, CA-2 and CA-3 (data sheets, continuity tables, component documentation checklist, photograph list, probe-access record) and for CA-5 (instrument specification verification, supply checks of §10.6, ACS724 reference-current characterization, logic-analyser suitability, acquisition checks, the ICP-F04 requirements of §12.8) |
| Issues | #64, #53, #67, #68, #70, #66 (inspection parts); #65 (inputs to the design record) |
| Prerequisites | This plan merged; owner authorization of PREP-A |
| Excludes | Any physical activity, instrument connection or characterization, software installation or purchase by Claude Code; the DD-01 design record (after CA-1 and CA-2) |
| Enables | Owner authorization of sessions S-0 (CA-5) and S-1 (CA-1 to CA-3) |

**INC-1 — V2 interfaces, configuration core and ROS build tier.**

| Item | Recommendation |
|---|---|
| Issues | #94 (V2 definitions, added beside the legacy ones; deletions follow the last consumers, §6.5); #95 (all); #96 (record format, validation, override handling; the records themselves come from Campaign B, so the issue stays open); #104 (portion: ROS workspace build and E1 unit tier in CI) |
| Objective | Fix the contracts every later increment builds on: the V2 messages with a version constant, a single configuration resolver with schemas and identity, and a CI tier that builds and tests the ROS workspace |
| Entry criteria | PREP-A complete; owner authorization of the assignment, **explicitly covering the new ROS build and test CI job and the narrow §9.7 guard-dispatch correction**; development container running; guard passing on `main` |
| Principal deliverables | V2 `billiebot_interfaces` (SW Appendix A) with version constant, coexisting with the legacy definitions; `billiebot_common` with the resolver (launch-time overlay generation, configuration identity), parameter schemas and single-owner checks, site-configuration layer with an untracked secrets file, accepted-calibration and temporary-override handling built on `tools/calibration`; a new CI job, separate from `guard`, that builds the workspace in the development image and runs the unit tests; the §9.7 correction. The existing workspace still builds and its tests pass |
| Pull requests | Two inside the one assignment: (1) interfaces and build tier; (2) configuration core |
| Environments | E1. E2 objectives of these issues that need the simulators are evidenced in INC-2 |
| Completion evidence | Merged pull requests; CI runs; per-issue list of objectives passing, bound to commit and configuration identity; guard PASS in `ebr-strict` |
| CAD protection | **None affected.** The resolver reads `geometry.yaml` and `base_driver.yaml` and writes neither. `ebr-strict` remains enforced |
| Hardware | None |
| Unlocks | INC-2 and, through it, every other increment |

---

## Appendix A — How the plan meets the planning obligations

This appendix is a reading aid for review. It is not a register and is not maintained.

| ID | Obligation | Addressed in |
|---|---|---|
| PO-01 | Dependency-respecting sequence distinguishing the dependency types | §7.1 (model and satisfaction of each consequential dependency), §7.2 (roadmap), §7.3 (critical path), §12.2 (physical ladder) |
| PO-02 | Reuse, restructuring and foundational work | §5 |
| PO-03 | CAD governance transition including `GOV-01` | §9.3, §9.4, §9.5, §9.6 |
| PO-04 | DD-01 route with inspection dependencies and hold points | §10; CA-1, CA-4, CB-5 to CB-7; H-1 to H-5 |
| PO-05 | All 29 VO and 17 SC allocated with required-before conditions | §13; ladder §12.2 |
| PO-06 | Environments, issue criteria and traceability preserved | §6.1, §16, §18.5, §19, Appendix B |
| PO-07 | Non-circular commissioning, verification, PQR and MV-01 sequence | §7.4, §17 |
| PO-08 | Optimized assignments, campaigns, deployments, owner involvement and automated evidence | §6.4, §6.5, §11.4, §12.8, §15.2, §7.5, §18.3 |

## Appendix B — Consistency checks

Revision 0 checks were performed on 2026-12-06; Revision 1 and Revision 2 checks on 2026-12-07.
All used temporary scripts that are not part of the repository.

| Check | Method | Result |
|---|---|---|
| 55 required issues each in one work package | Milestone list against §6.2 | 55 of 55 (Rev. 0); allocation unchanged in Rev. 1 |
| Each of the 54 issues other than #63 in an increment or a campaign activity | §6.4, §11.3 against the list | 54 of 54 (Rev. 0 and Rev. 1) |
| 374 requirement–environment pairs each claimed by an issue | Extraction from SW §32.4 and from the issue acceptance criteria | 374 of 374 (Rev. 0); no allocation changed in Rev. 1 |
| Physical pairs | Same extraction; §16.2 re-read in Rev. 1 | 44 pairs (E5 12, E6 27, E7 5) over 43 requirements, in 8 issues; all in §16.2 |
| VO-01 to VO-29, SC-01 to SC-17 | §13 against the issue criteria; Rev. 1 re-count | 29 of 29; 17 of 17; each with its required-before condition |
| DD-01 prerequisites of HW §19.4 | Against §12.2 | Each tied to the ladder rows that gate it (L-4a/L-4b, L-5, L-8, L-9, L-10/L-10V, L-11, L-13, L-14a–c, L-17) |
| SVO-NAV-013 additional confirmation | SW §32.6 against §16.2 | E5 → CB-8; E6 → CC-3; owner #57 |
| Rev. 1 cross-references | Every `§n.m`, `H-n`, `L-n`, `OD-n`, `EQ-n`, `CA-n`/`CB-n`/`CC-n`/`CD-n` reference resolves to a defined section or row; table column counts; Mermaid fences | All resolve (23 ladder rows, H-1 to H-10, every activity defined); all tables consistent |
| Rev. 2 focused review (ICP-F01 to ICP-F04) | Every occurrence of `m` permissions, PQR v0 staging, the v1 bootstrap (stages A–C, H-7, H-7F) and the ICP-F04 items re-read in §6.4, §7.4, §7.5, §10.5–§10.8, §12.1, §12.2, §12.8, Campaigns B and C, §17.2, §20, §21; cross-references re-checked | Consistent; H-7F added as the eleventh hold point; no allocation, requirement, VO, SC or physical pair changed |
| CAD guard | Repository-prescribed invocation | PASS, `ebr-strict` (Rev. 0, Rev. 1 and Rev. 2) |
| Offline tool suites | pytest | Rev. 0: all pass (§3). Rev. 1 and Rev. 2 change only documentation; not re-run |
| ROS workspace build and tests | — | **Not run** (documentation-only revisions). Last recorded result cited in §3 |
