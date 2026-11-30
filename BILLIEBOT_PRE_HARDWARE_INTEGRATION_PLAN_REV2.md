# BillieBot — Phase −1 Software & Integration Readiness and Commissioning Plan

**Revision:** 2.0
**Status:** Revised Draft — Pending Final Engineering Approval
**Date:** 2026-11-26
**Repository baseline:** `sean-mackenzie/billie-bot-claude`, branch `main`, commit `3292ff070f7f43ae5a4e8363a47b3cd5f0357415`. Remote `main` was re-checked on 2026-11-26 and has no newer commits; the working tree is clean.
**Supersedes:** Revision 1 audit (same date). Revision 1 is preserved **unchanged** as *Appendix R1* at the end of this file.
**File:** `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md` (repository root; uncommitted working copy, pending WP-00).

> **Reading guide.** Identifiers are carried over from Revision 1: F-xx findings, AD-xx decisions, N-xx proposed issues, WP-xx work packages, BB-INT-xx tests, and requirement IDs. New items in this revision are:
> - findings **F-44…F-55**;
> - proposed issues **N-15** and **HA-01…HA-06** (hardware-acceptance issues split out from software issues);
> - work package **WP-00B**;
> - tests **BB-INT-03a.1/03a.2** and **BB-INT-05b**;
> - acceptance thresholds **Q-01…Q-43**;
> - proposed engineering changes **EC-01…EC-03**;
> - owner decisions **OD-01…OD-07**.
>
> Evidence classes: **SA** static analysis · **SD** as-designed hardware record (KiCad, drawings) · **UT** unit test · **MK** mock/simulated system · **CP** component-level physical · **IS** installed-subsystem physical · **CS** complete-system physical.

---

## 1. Executive Summary

### 1.1 Readiness verdict

**Not ready for physical commissioning.** You've chosen a strictly sequential strategy (R-10): all of Phase −1 is completed, reviewed and frozen as `commissioning-v0.1.0` before Phase 0 mechanical assembly begins. Nothing in this plan recommends starting assembly, flashing or motor tests earlier.

Component quality is uneven but often high:
- The Sensor Nano firmware and protocol, the audio stack and the OAK-D detector are production-grade.
- What is missing is the **integration safety layer**: firmware hardening, runtime motion authorization, battery safety logic, device identity, modular launch profiles and integration test tooling.
- Hardware configuration records for the Motor Interconnect PCB **exist locally but outside the repository**.

### 1.2 Principal findings

Earlier IDs are unchanged; new IDs are marked *new*.

1. **The motor/encoder mapping corrected in `3292ff0` is now corroborated by two independent sources.** One is your physical observations. The other is the as-designed KiCad netlist of the Motor Interconnect PCB RevA: D3→IN1, D9→IN2, D10→IN3, D11→IN4; left motor on OUT1/OUT2; right motor on OUT3/OUT4; left encoder A4/A5; right encoder D6/D7; D12/D13 not routed. **Post-correction physical verification is still outstanding.** (F-01, SD)
2. **Motor Nano firmware P0 defects:**
   - F-02: stale PID output survives a watchdog stop.
   - F-03: non-atomic encoder access and undefined counter rollover.
   - F-04: undriven IN pins through reset and bootloader.
   - F-05: unsafe inherited command surface, including a loop-blocking `p`.
   - F-06: parser buffer overflow.
   - F-07 and F-45 (new): range and missing-argument handling.
   - F-44 (new): a serial flood can starve the PID and watchdog indefinitely.
   - F-50 (new): on reversal, the opposite input is driven before the active one is cleared.
   - F-09: no firmware identity.
   - F-46: watchdog timing (item 3).
3. **Watchdog timing can't meet the approved criterion as implemented** (F-46, *new*). The bench criterion is a heartbeat cutoff **< 500 ms** (System Design build plan stage 0; MBSE TC-29 ≤ 500 ms). The firmware stops at **> 500 ms** (`(millis()-lastMotorCommand) > 500`). Also, the documented watchdog test ("unplug USB with wheels spinning") tests **power loss**, not the watchdog, because the Motor Nano *and* the L298N logic supply are both USB-powered (SD).
4. **The PCB has no pull-down resistors on IN1–IN4 and no encoder pull-ups**, even though the design baseline recommended R1–R4 pull-ups. ENA/ENB are jumpered high on the L298N module. Firmware can't control the IN-pin state during reset or bootloader, or while the Nano is unpowered and VMOT is live. Safe states must be proven with an oscilloscope and mitigated in hardware if needed (F-04, F-42, F-47 new).
5. **No command-source protection.** Any ROS process can drive the wheels through `/cmd_vel`. Launch exclusivity isn't sufficient. A **session-bound, source-bound commissioning command path** with runtime graph monitoring is now required (F-25, F-26; R-02).
6. **Battery safety fails open** (F-20/F-21/F-22). Two further problems:
   - Even after the fix, a ±0.20 V measurement tolerance means a nominal 10.5 V software trip can occur at 10.3 V actual. A threshold margin is proposed as an engineering change (EC-02).
   - Pack-voltage monitoring can't detect per-cell imbalance, and **no independent LiPo protection is evidenced** (F-52, *new*).
7. **The legacy Motor Nano battery path reads an unconnected pin** (F-13). The characterized divider and AVcc values exist only in issue #44 (F-35).
8. **The two CH340 Nanos are indistinguishable by by-id path** (F-15). Sensor Nano boot output is discarded by the bridge's settle flush, so any identity record must be **periodic** (F-53, *new*).
9. **The launch ladder can't express commissioning configurations** (F-27).
10. **Hardware design records are outside version control.** All reference wiring documents predate the two-Nano architecture: the master wiring schematic shows one Nano, a 10 k/3.3 k divider on A7 and `192.168.8.x` addressing (F-48, F-49, *new*; N-15).

### 1.3 Changes resulting from the independent review

| Review item | Effect on the plan |
|---|---|
| R-01 | Seven additional P0 firmware items; implementation-level firmware tests via a **host-compiled "virtual Motor Nano"** (actual firmware sources plus Arduino shim plus pty); separate commissioning and production firmware builds |
| R-02 | Dedicated typed commissioning command topic; session and source binding; base_bridge-instance and serial-link epochs; single serial I/O owner with stop priority |
| R-03 | Mandatory physical cutoff, current-limited PSU, oscilloscope safe-state verification, and a staged BB-INT-03a.1 → 03a.2 → 03b sequence |
| R-04 | Existing ADC architecture kept; #44 values adopted as provisional with provenance; dynamic AVcc deferred; identity record coordinated with the parser in WP-04 |
| R-05 | New battery state machine (fast critical path, latching, re-arm, calibration gate); independent LiPo monitoring required; new BB-INT-05b actuator-inhibition test |
| R-06 | Consolidated register of 43 thresholds. Watchdog, e-stop, PWM, counts-per-frame, publisher-count and PID-tracking criteria reconciled |
| R-07 | Optional passive `state_fusion` profile at BB-INT-14 (feasible without map localization; room attribution unavailable) |
| R-08 | New WP-00B regression baseline; progressive `phase_minus1_check.sh`; basic GitHub CI required |
| R-09 | N-15 hardware configuration baseline. Most artifacts **already exist locally** (§16) |
| R-10 | Sequential roadmap; every early-parallel physical recommendation from Revision 1 withdrawn |

### 1.4 Revised strategy

```text
WP-00 ─► WP-00B ─► WP-01 ─► WP-02 ─► WP-03 ─► WP-04 ─► WP-05 ─► WP-06 ─► WP-07 ─► WP-08
  (each with regression; independent reviews after WP-01, 04, 05, 06, 08)
        ─► Software readiness review ─► freeze commissioning-v0.1.0
        ─► Phase 0 (assembly + electrical) ─► Phase 1 ─► Phase 2 ─► BB-INT-11T ─► BB-INT-11G
        ─► Phase 3 ─► Phase 4 (floor)
```

**First authorization requested: WP-00 only.**

---

## 2. Revision History and Review Disposition

| Rev | Date | Description |
|---|---|---|
| 1.0 | 2026-11-26 | Read-only audit (Appendix R1) |
| 2.0 | 2026-11-26 | Incorporates independent review R-01…R-10; resolves AD-01…AD-15; adds targeted hardware-record inspection |

| Revision ID | Review recommendation | Disposition | Affected findings | Affected issues | Affected WPs | Affected tests | Report sections |
|---|---|---|---|---|---|---|---|
| R-01 | Expand P0 Motor Nano firmware hardening; implementation-level tests | **Accepted**. Plus new F-44 (flood starvation), F-45 (missing arguments), F-46 (watchdog timing); a reversal-ordering defect found in `setMotorSpeed` | F-02…F-09, F-11, F-12, F-44, F-45, F-46 | N-02, #45, HA-02 | WP-00B, WP-01, WP-02 | BB-INT-03a/b, Q-01, Q-28, Q-29, Q-40 | §6, 8.2, 10, 13, 14, 18, 19 |
| R-02 | Runtime command-source protection; session-bound authorization | **Accepted**. Per-message publisher GIDs aren't relied on (rclpy Humble); session token + source binding + graph-endpoint binding instead. **Not authentication** | F-14, F-16, F-17, F-21, F-24, F-25, F-26 | #7, #46, N-04, N-06, N-08 | WP-03, WP-05, WP-06 | BB-INT-03c, 15; SEC-xx tests | §7 AD-05, 8.4–8.6, 12, 14 |
| R-03 | Mandatory physical motor-safety requirements | **Accepted**. KiCad netlist shows **no** IN pull-downs on the PCB; L298N module input circuitry unknown; EN-based alternative evaluated (D13 must never be used) | F-04, F-10, F-42, F-47, F-55 | AD-08, N-15, HA-01 | WP-00B, WP-07 | BB-INT-01, 03a.1, 03a.2, 03b | §7, 8.3, 11, 12, 16 |
| R-04 | Minimize Sensor Nano firmware changes | **Accepted**. USB power for both Nanos is corroborated by the master wiring schematic note; the Design §4.2 buck→Nano entry is stale | F-22, F-23, F-35, F-53 | #44, #43, N-07 | WP-04 | BB-INT-05 | §7 AD-09, 8.8, 16, 18 |
| R-05 | Refine battery safety logic; independent LiPo protection | **Accepted**. EC-02 threshold margin proposed (requirement not silently changed); F-52 per-cell limitation | F-20, F-21, F-22, F-52 | #44, N-07, HA-03 | WP-05, WP-07 | BB-INT-05, **05b**, 06b, 11 | §8.8, 12, 13, 17, 18, 20 |
| R-06 | Reconcile verification criteria | **Accepted**. Watchdog met by an **implementation** change (EC-01), not relaxation; e-stop measured at PWM; limits derived from one configuration | F-08, F-46, F-51 | N-02, N-03, N-08 | WP-01–WP-07 | All | §8.13, 12, **13** |
| R-07 | Optional passive state fusion | **Accepted**. Fusion needs no map; pose and room unavailable without localization | F-54 | #14 | WP-06, WP-07 | BB-INT-14 (optional) | §7 AD-13, 8.9, 12 |
| R-08 | Earlier regression infrastructure; basic CI | **Accepted**. Qualification: the CI image must avoid the full depthai/tflite dev image cost, or cache it | F-36 | N-13 | **WP-00B**, all | Regression | §14, 15 |
| R-09 | Hardware configuration baseline (N-15) | **Accepted**. Artifacts found locally (KiCad 10 project, Gerbers, drill, BOM, cable drawings) | F-40, F-47, F-48, F-49 | **N-15**, #53 | WP-00B | BB-INT-01 | §10, 16 |
| R-10 | Sequential software → hardware | **Accepted**. Revision 1 §10.4/§15/§16 early-start statements withdrawn | — | N-01 | All | All | §1, 11, 14, 19, 21 |

---

## 3. Audit Scope and Repository Baseline

- **Original audit:** see Appendix R1 §2. Same commit, same tracker state (24 open issues; last tracker activity 2026-08-25).
- **Additional targeted inspection for Revision 2:**

| Source | Purpose | Result |
|---|---|---|
| `gh api …/commits`, `git status` | Drift check | No new commits after `3292ff0`; clean tree |
| `docs/md/BillieBot_System_Design.md:89, :314, :387` | Watchdog, e-stop, LiPo alarm, tracking criteria | SYS-PLT-5; "LiPo alarm/telemetry"; stage-0 bench "±10 %" and "heartbeat cutoff < 500 ms" |
| `docs/md/MBSE_SYSTEM_DECOMPOSITION.md:198-202, :1076` | MOB-03/05/07, TC-29 | TC-29 "motors stop ≤ 500 ms; e-stop PWM cut ≤ 200 ms" |
| `../to-be-moved-to-git-at-some-point/pcb/motor_interconnect/kicad/BillieBot_Motor_Interconnect_RevA.kicad_sch` (KiCad 10) | As-designed netlist | Exported with `kicad-cli sch export netlist --output /dev/stdout`. **No files were created or modified**, but KiCad created and removed a transient lock, which updated the directory's mtime. A directory listing was written to the session scratchpad for that comparison. |
| `…/pcb/motor_interconnect/docs/README.md`, `…/docs/paper_trail/02-Claude__…Layout_Baseline.md` | Design intent | Owner note: "**KiCad files are the only source of truth; the supporting documentation is only for reference**"; baseline recommended encoder pull-ups R1–R4 (absent from the final schematic); "REMOVE 5V-EN JUMPER, KEEP ENA + ENB" |
| `../reference-only/docs/pdf/BillieBot Master Wiring Schematic.pdf` (Rev A, 2026-07-12) | Power and wiring intent | One-Nano era (stale), but states: Nano powered **only** via Jetson USB; L298N onboard-5V jumper removed with logic 5 V from Nano; ENA/ENB jumpers on; first power-up on a 0.5 A-limited bench PSU; master switch (whole robot); watchdog test "unplug conn D3 … < 500 ms" |
| Other `reference-only/docs/pdf/*` | Currency | All dated 2026-07-01 … 08-02, i.e. before the two-Nano architecture |
| `billiebot_cognition/state_fusion.py:75-200`, `cognition.launch.py` | R-07 feasibility | Fusion uses detections, blobs and audio; `/dog/pose_map` only feeds position and room; the launch bundles logger, report and server |
| `billiebot_sensor_tests/.../protocol.py:64, :228-284` | Identity compatibility | Unknown record types are counted as malformed |

**Limitations (unchanged from Revision 1 unless noted):**
- The L298N module variant and its input circuitry are **undocumented**; no datasheet or schematic was found locally.
- As-built jumper state, cutoff wiring and harness pinouts are unverified.
- UT-IMU-01/02 and UT-BAT-01/02 result records are still absent from the repo.
- No firmware was compiled during this revision. Compilation is a WP-00B deliverable.

---

## 4. Current As-Implemented Architecture

Appendix R1 §3.1–3.4 remain valid: allocation, launch inclusion graph, motion command paths M1–M7 and serial interfaces. They are summarized here with additions.

### 4.1 Allocation (intended vs as-implemented)

| Aspect | Intended | As-implemented | Status |
|---|---|---|---|
| Motor Nano | Jetson USB; RevB firmware | `base_bridge`, generic by-id path | Identity ambiguous (F-15) |
| Sensor Nano | Jetson USB; production | Bench-only bridge (#43) | Not integrated |
| Battery measurement | Sensor Nano A0 | `base_bridge` reads Motor Nano A0, which is unconnected on the PCB (SD: J7 pin 4 unconnected) | Wrong owner, floating input (F-13) |
| IMU/baro | Sensor Nano → `/imu/data` | Bench-only; URDF `use_imu=false`; EKF odometry-only | Not integrated |
| OAK-D, MLX90640, XVF3800, RPLidar | Per prompt §4.3 | Production nodes exist | See §5 |
| NoIR, speaker, treat, cognition | Out of scope (passive fusion optional) | Always launched by `pi.launch.py` / rung 14 | Exclude by profile |
| Nano power | USB only | Master schematic: USB only. Design §4.2: buck → "Arduino VIN (5V pin)" | **Design §4.2 stale**; USB selected (AD-09) |

### 4.2 Launch inclusion graph and motion paths

These are unchanged from Appendix R1 §3.2–3.3. Every Jetson launch above rung 02 pulls in lidar, AMCL, Nav2 and mission action servers. Motion paths:
- **M1:** any `/cmd_vel` publisher.
- **M2/M3:** Nav2 controller and behaviors.
- **M4:** `retreat_server`.
- **M5:** CLI.
- **M6:** direct serial (`o`, `m`, `x/w/c/p`).
- **M7:** electrical reset and power sequencing.

### 4.3 Motor Interconnect PCB RevA — as-designed netlist (SD, new)

| Net | Nano pin (header) | PCB connector | Function | Firmware (HEAD) |
|---|---|---|---|---|
| IN1 | D3 (J8.10) | J3.1, TP8 | L298N IN1 → OUT1 | `LEFT_MOTOR_FORWARD 3` ✔ |
| IN2 | D9 (J8.4) | J3.2, TP9 | L298N IN2 → OUT2 | `LEFT_MOTOR_BACKWARD 9` ✔ |
| IN3 | D10 (J8.3) | J3.3, TP10 | L298N IN3 → OUT3 | `RIGHT_MOTOR_BACKWARD 10` ✔ |
| IN4 | D11 (J8.2) | J3.4, TP11 | L298N IN4 → OUT4 | `RIGHT_MOTOR_FORWARD 11` ✔ |
| OUT1/OUT2 | — | J4.4/J4.2 → J1.6/J1.1 | **Left** motor | ✔ |
| OUT3/OUT4 | — | J4.1/J4.3 → J2.6/J2.1 | **Right** motor | ✔ |
| ENC_L_A / ENC_L_B | A4 / A5 (J7.8/J7.9) | J1.3/J1.4, TP4/TP5 | Left encoder | `PC4/PC5`, negated ✔ |
| ENC_R_A / ENC_R_B | D6 / D7 (J8.7/J8.6) | J2.3/J2.4, TP6/TP7 | Right encoder | `PD6/PD7` ✔ |
| +5V_LOGIC | Nano 5V (J7.12) via **F1 RXEF050** (0.5 A hold) | J6.1 (L298N 5V), J1.5/J2.5 (encoder VCC), TP2 | L298N logic + encoders powered **from the Motor Nano** | — |
| +12V | — | J5.1 → J6.3, TP1; C5 470 µF + C6 100 nF | L298N VMOT | — |
| D12, D13, A0–A3, A6, A7 | — | Unconnected | ENA/ENB not routed (jumpers on module) | Vestigial enables harmless |

**Not on the PCB:** pull-downs on IN1–IN4; pull-ups on encoder lines; any ENA/ENB control. **Behavioural consequence:** the RevB README pin table (right motor on channel A) contradicts the schematic; HEAD firmware matches the schematic. The schematic is as-designed evidence only. The **as-built** harness (J3→L298N, J4→L298N), the L298N jumper state and the motor lead polarity still need physical confirmation.

### 4.4 As-designed power topology relevant to motor safety

```mermaid
flowchart LR
  BAT[3S LiPo] --> MF[20 A main fuse] --> MS[Master switch<br/>whole robot] --> BUS[+12 V bus]
  BUS -->|P5 10 A| VM[L298N VMOT via PCB J5→J6]
  BUS -->|P6 10 A| JET[Jetson barrel]
  JET -->|USB| MN[Motor Nano 5V rail]
  MN -->|F1 0.5 A| L5[+5V_LOGIC → L298N 5V input<br/>+ encoder VCC]
  JET -->|USB| SN[Sensor Nano]
  X[[No independent motor-only cutoff in any document]]
```

If the L298N 5V-EN jumper were **installed**, the module's regulator would drive +5V_LOGIC from VMOT and back-feed the Motor Nano's 5 V rail. The design says it is removed; as-built is unverified.

---

## 5. Subsystem Readiness Assessment

| Subsystem | Firmware | Production SW | Mock / UT | Component HW evidence | Installed evidence | Blockers | Next steps |
|---|---|---|---|---|---|---|---|
| Motor Nano firmware | RevB + mapping fix (SA + SD consistent); 9 P0 defects | — | None (no firmware tests) | Pre-fix direction/encoder table (CP) | None | F-02–F-09, F-44–F-46 | WP-01 |
| Motor PCB / L298N / power path | — | — | — | None for safe states | None | F-04, F-42, F-47, F-52; cutoff absent | N-15, HA-01, AD-08 |
| `base_bridge` | — | No gate, clamp, identity or session; legacy battery | `MockSerial` | — | None | F-13–F-17, F-19 | WP-03 |
| Sensor Nano | Production-grade; no identity | Bench-only | 425 UT (2026-08-20) | UT-BAT-02B FAIL recorded; other results only in issue text | None | F-23, F-34, F-35, F-53 | WP-04 |
| Battery safety + LiPo protection | — | Fails open; no independent protection evidenced | UT-BAT-02B FAIL | Divider/AVcc in #44 only | None | F-20–F-22, F-52 | WP-05, OD-01 |
| Motion authorization | Watchdog only | None | None | GAP-14 TC-29 (RevA-era image) | None | F-21, F-24–F-26 | WP-03, WP-05, WP-06 |
| IMU/EKF | — | EKF odometry-only | Bench EKF config | Claimed, not recorded | None | BLK-12…15, F-30 | WP-04 (SW); P2 |
| OAK-D | — | Production | 10 UT | UT-OAK-01 PASS, UT-OAK-02 qualified, DT-OAK-01 smoke | None | F-33, #14 | Profiles; BB-INT-07 |
| MLX90640 | — | Params ignored; silent failure | MK | UT-THM-01 PASS; DT-THM-01 FAIL | None | #47, F-32 | WP-06; BB-INT-09 |
| RPLidar | — | `rplidar_ros` | Mock scan | None | None | Roof cable route | BB-INT-11T/12 |
| XVF3800 | — | Mature | 61 UT | UT-AUD-01 FAIL (clipping) | None | Speaker launched | Profiles; BB-INT-13 |
| Passive fusion (optional) | — | `state_fusion` exists | — | — | None | Bundled launch | Profile flag |
| Distributed DDS | — | Static peers, autodetect NIC, no time sync | Single-container mock | Not acceptance-tested | None | F-28, F-37, F-49 | WP-07; BB-INT-10 |
| Launch / config | — | Cumulative ladder | Mock ladder | — | — | F-27, F-29 | WP-06 |
| Regression / CI | — | None | Stale pytest XML | — | — | F-36 | WP-00B |
| Hardware records | — | — | — | Local, outside repo | — | F-40, F-48 | N-15 / WP-00B |

---

## 6. Technical Findings Register

Severity: **S1** safety or invalidates commissioning · **S2** major · **S3** minor · **D** documentation.

Priority:
- **P0**: pre-hardware blocker.
- **P1**: recommended pre-hardware, with a latest gate if deferred.
- **P2**: hardware-dependent commissioning.
- **P3**: floor validation.
- **P4**: autonomy or future.

The full Revision 1 wording of F-01…F-43 is in Appendix R1 §5.2. The summaries below carry the Revision 2 priorities and any new evidence.

### 6.1 Motor Nano firmware (`firmware/motor_nano/RevB/ROSArduinoBridge/`)

| ID | Sev | Pri | Finding (summary) | Evidence | HW-dependent | Disposition |
|---|---|---|---|---|---|---|
| F-01 | D/S2 | P0 (doc) / P2 (verify) | HEAD `3292ff0` mapping (L: D3 fwd / D9 back; R: D11 fwd / D10 back; left encoder negated) matches the bench observations **and** the KiCad netlist. The RevB README pin table and "fix encoder in wiring" guidance contradict it. No post-fix physical test is recorded | SA + SD + CP (pre-fix) | Re-verification | WP-01 README; HA-02 |
| F-02 | **S1** | **P0** | Stale PID output persists across a watchdog stop when both wheels were stationary; the next `m` resumes at saturated duty (`ROSArduinoBridge.ino:344-347`, `diff_controller.h:88, :112-121`) | SA | Burst magnitude | WP-01 |
| F-03 | S1 | **P0** | Non-atomic 32-bit encoder read and reset (`encoder_driver.ino:56-70`). Signed `long` counter overflow is undefined behaviour; the host computes deltas without wrap awareness (`base_bridge.py:420-421`) | SA | No | WP-01 (`ATOMIC_BLOCK`, `uint32_t` wrap), WP-03 (wrap-aware delta) |
| F-04 | **S1** | **P0** (firmware) + HW gate | IN1–IN4 are high-Z from reset through the bootloader and `setup()`. The first drive happens in the first `loop()` via an implicit `millis()` wrap. **Firmware can't cover the bootloader window** | SA + SD (no pull-downs) | **Yes** | WP-01 (drive LOW first; explicit zeroing); AD-08, HA-01 |
| F-05 | S1 | **P0** | Inherited `a b c d p w x s t` surface. `p` blocks the loop for up to ≈1 s via `pulseIn` and floats the pin. `x/w/c` manipulate motor pins. `u` uses uninitialized arguments and allows `Ko=0` (divide by zero) | SA | No | WP-01 command-set builds (§8.2) |
| F-06 | **S1** | **P0** | `argv1/argv2[16]` written with an unbounded index (`:319-332`) | SA | No | WP-01 |
| F-07 | S1 | **P0** | 16-bit `atoi` wrap reverses direction beyond ±32767; no `MAX_CPL`; `o` accepts ±255 | SA | No | WP-01 limits (Q-28/29/31) |
| F-08 | S3 | P1 | `PID_INTERVAL` = 33 ms (30.30 Hz vs host 30.0, about 1 % speed scale); catch-up bursts; `nextPID` wrap. **Not needed for watchdog timing**, which uses `lastMotorCommand`, independent of the PID schedule. Latest gate: BB-INT-03b | SA | Rate measurement | WP-01 (`v` reports rate) |
| F-09 | S2 | **P0** (SW prep) | No identity, version or build provenance. The `b` reply is diagnostic only and **insufficient to authorize motion** | SA | Flashed-hash record | WP-00B/WP-01 |
| F-10 | S3 | P1 | Vestigial D12/D13 enables. **Resolved as-designed:** the KiCad netlist shows D12/D13 unrouted. Remove the dead code; never use D13 for any future enable (bootloader LED blink) | SD | No | WP-01 cleanup |
| F-11 | S3 | P1 | Compile hygiene: `runCommand` has no return; `cmd = NULL`; pointer-vs-char compare. Latest gate: WP-01 exit (warning-free build is cheap) | SA | No | WP-01 |
| F-12 | S3 | Deferred evaluation **before floor testing** | No AVR hardware watchdog; MCU hang latches PWM. Depends on bootloader WDT compatibility | SA | Yes | Phase 4 entry gate (§17) |
| **F-44** *new* | **S1** | **P0** | **Serial flood starves PID and watchdog.** `while (Serial.available() > 0)` (`:296`) runs PID and the auto-stop check only after RX drains. Each invalid command prints a blocking reply (`Serial.println`, e.g. 17 bytes for 2 received). Under continuous traffic the RX buffer never empties, so the loop never exits and the **last PWM persists indefinitely** | SA | Confirm with virtual Nano | WP-01: bounded RX bytes per iteration; safety checks every iteration; non-blocking replies |
| **F-45** *new* | S1 | **P0** | **Missing or malformed arguments accepted as commands.** `m 50` is treated as `m 50 0` (motion on one wheel). Non-numeric arguments become 0. Extra tokens are concatenated into `argv2`. Invalid commands correctly do **not** refresh the watchdog, but malformed `m`/`o` do | SA | No | WP-01: exactly two signed integers, else `ERR` and no watchdog refresh |
| **F-46** *new* | **S1** | **P0** | **Watchdog timing vs criterion.** The approved criterion is PWM cessation **< 500 ms** after heartbeat loss (Design stage-0 bench; TC-29 ≤ 500 ms; MOB-05 "within 500 ms"). The firmware stops only when `(millis()-lastMotorCommand) > 500`, i.e. at ≥ 501 ms plus loop latency, so it can't meet the criterion deterministically. Separately, the documented test ("unplug USB with wheels spinning") removes Motor Nano **and** L298N logic power (both USB-derived; SD), so it doesn't exercise the watchdog | SA + SD | Timing on scope | EC-01: `AUTO_STOP_INTERVAL` 400 ms with `>=`; watchdog test by halting host traffic with USB power maintained |
| **F-50** *new* | S2 | **P0** (R-01 item 8) | **Reversal ordering.** `setMotorSpeed` writes the new direction's PWM before zeroing the opposite input (`motor_driver.ino:76-81`), so both INs are briefly HIGH. With EN high that's a short brake, not shoot-through, but it's an unintended state. Write the inactive side to 0 first | SA | Scope | WP-01 |

### 6.2 Motor PCB, power and electrical safety

| ID | Sev | Pri | Finding | Evidence | HW-dependent | Disposition |
|---|---|---|---|---|---|---|
| F-42 | **S1** | **P0** (gate) / P2 (verify) | Power sequencing: Nano and L298N logic are USB-powered while VMOT is on the battery bus. When the Jetson is off, booting or resetting the Nano, the IN pins are undriven and ENA/ENB are high | SD + SA | **Yes** | HA-01; AD-08 |
| **F-47** *new* | **S1** | **P0** (gate) / P2 | **As-designed PCB:** no IN1–IN4 pull-downs. No encoder pull-ups, although the design baseline (MF-3) recommended 10 kΩ R1–R4; firmware relies on 20–50 kΩ internal pull-ups and the encoder output type (open-collector vs push-pull) is unverified. +5V_LOGIC (L298N logic + encoders) is fed from the Motor Nano 5V through F1 0.5 A, which **requires the L298N 5V-EN jumper removed**. Test points TP1–TP11 exist for scope verification | SD | **Yes** | HA-01; AD-08; N-15 |
| **F-52** *new* | **S1** | **P0** (battery-power gate) | **Pack voltage only.** SYS-PLT-2 is stated per cell, but only total pack voltage is measured, so imbalance is undetectable. **No independent LiPo protection or monitor is evidenced** (Design §4 mentions a "LiPo alarm/telemetry"; nothing installed is recorded). Motion inhibition doesn't stop compute drain: at the documented 1.5–2.5 A idle draw, a pack at ≈3.5 V/cell (≈10–15 % SoC, ≈0.4–0.6 Ah) reaches deep discharge in roughly 10–20 min | Design §4, master schematic budget | **Yes** | OD-01; G4 gate; procedural shutdown |
| **F-55** *new* | Info | P0 (verification definition) | Stop semantics. Firmware PWM cessation with ENA/ENB high means IN1=IN2=LOW, which is **dynamic braking**. Motor-power cutoff means **coasting**. Mechanical stop follows either, with a delay. These are three different events and are measured separately (Q-01, Q-02) | SD + L298N behaviour | Yes | §8.3, §13 |

### 6.3 Host drive interface (`billiebot_base`)

| ID | Sev | Pri | Finding | Disposition |
|---|---|---|---|---|
| F-13 | **S1** | **P0** | Legacy battery path: `a 0` on the Motor Nano. A0 is unconnected per the SD netlist (J7.4). Also a 5.0 V literal, `HEALTH_COLD`, and fabricated cell voltages | WP-03 (remove) |
| F-14 | **S1** | **P0** | No velocity validation or clamp; NaN/Inf crash the node | WP-03 |
| F-15 | **S1** | **P0** | Two CH340 Nanos share one by-id name; no exclusive open | WP-03/04/06 (N-05) |
| F-16 | **S1** | **P0** | Blocking serial in the single-threaded executor (≤ 0.75 s); silent comm failure; e-stop latency at risk | WP-03 single I/O owner (§8.6) |
| F-17 | S1 | **P0** | E-stop state unpublished; release lets an active source resume | WP-03/05 session model |
| F-18 | S3 | P3 | Zero odometry covariances; EKF fuses absolute odometry pose | Phase 4 |
| F-19 | S2 | **P0** | No DTR settle or identity handshake | WP-03 |

### 6.4 Battery and Sensor Nano

| ID | Sev | Pri | Finding | Disposition |
|---|---|---|---|---|
| F-20 | **S1** | **P0** | Mission battery logic fails open (initial 12.6 V, no staleness or NaN handling, strict `<`; BLK-05 confirmed by UT-BAT-02B FAIL). Four disagreeing threshold implementations | WP-05 |
| F-21 | **S1** | **P0** | SAFE doesn't inhibit motion; `/set_mode` leaves SAFE unconditionally | WP-05 |
| F-22 | **S1** | **P0** | Nominal 6.0 / 5.0 V calibration reads ×1.151 against #44 values, so SAFE would occur at ≈ 9.13 V true | WP-04/05 (provisional #44 values) |
| F-23 | S2 | P2 (characterize) | AVcc depends on supply path and load. **Decision AD-09:** USB power, characterize at BB-INT-05/11, dynamic AVcc deferred | HA-03 |
| F-34 | S2 | **P0** (package, identity, exclusive) / P1 (reconnect, recency diagnostics; latest gate BB-INT-04) | Bench-only bridge; cumulative diagnostic level; no reconnect; imports bench modules | WP-04 |
| F-35 | S2 | **P0** | Divider and AVcc values and UT-BAT-01/02, UT-IMU-01/02 outcomes exist only in issue text | WP-00B transcription (owner-supplied raw data) |
| **F-53** *new* | S2 | **P0** (within identity work) | The bridge discards the first 2.5 s after open (DTR settle + flush, `sensor_nano_bridge.py:217-223`), so boot-time output (initial `S`, `E,crc16…`) is never seen. An identity record **must be periodic**. The parser counts unknown types as malformed (`protocol.py:259-260`), so firmware and parser must change in one PR | WP-04 |

### 6.5 Safety, mission and command sources

| ID | Sev | Pri | Finding | Disposition |
|---|---|---|---|---|
| F-24 | S2 | **P0** (exclude) / P3 (fix) | `retreat_server`: direct `/cmd_vel`, open-loop; `asyncio.sleep` in an rclpy coroutine is expected to raise after the first Twist (to be confirmed by test) | Excluded; P3 redesign (#46) |
| F-25 | **S1** | **P0** | No `/cmd_vel` arbitration or ownership; any process can command motion | WP-03/05/06 (§8.5) |
| F-26 | **S1** | **P0** | Nav2 and mission action servers are reachable on the domain in every Jetson launch; `approach_dog.max_speed` is unused | Commissioning profiles exclude them; #11 description update |
| F-51 *new* | S2 | P3 | Nav2 limits (0.3 m/s + 1.0 rad/s, so 0.449 m/s worst wheel speed) equal the JGA25-371's **12 V no-load** maximum (126 rpm × 0.2136 m = 0.449 m/s). Loaded, and after L298N drop (~2 V), they're unattainable, so the PID saturates | Phase 4 limit review |

### 6.6 Launch, configuration, perception, distributed and verification

| ID | Sev | Pri | Finding | Disposition |
|---|---|---|---|---|
| F-27 | **S1** | **P0** | Cumulative ladder can't express commissioning; lidar and Nav2 always included | WP-06 |
| F-28 | S2 | P1 (latest gate BB-INT-10) / P2 (measure NIC) | CycloneDDS NIC autodetect; peers exclude the operator host; RMW not set by launches | WP-07 |
| F-29 | S2 | **P0** (coupled to F-13) | Verify scripts check existence only; `verify_rung_02.sh` and mock TC-05 **require** `/battery_state` from `base_bridge` | WP-03 |
| F-30 | S2 | P1 (latest gate BB-INT-06) | URDF lacks `imu_link` by default; mount placeholders; stale A4/A5 comments | WP-04 |
| F-31 | S3 | P4 | `dog_locator` map-only, silent; excluded from commissioning | — |
| F-32 | S2 | P1 (latest gate BB-INT-09) | Thermal/NoIR silent init failure; #47 parameters ignored; I²C clock unrecorded | WP-06 |
| F-33 | S2 | P1 (latest gate BB-INT-07) | OAK-D blocking `get()`; host-time stamps; axis convention; hard-coded model path | WP-06 |
| F-36 | S2 | **P0** | No CI; stale test evidence; no base/mission/bringup/firmware tests | **WP-00B** + all WPs |
| F-37 | S2 | P1 (latest gate BB-INT-10) | No Jetson↔Pi time sync | WP-07 |
| F-38 | S3 | Resolved by profiles (P0) | `speaker_node` always launched | WP-06 |
| F-39 | D | P0 (docs touched by P0 WPs) / P1 (rest) | Stale docs (see §14 WP-08 table) | All WPs |
| F-40 | S2 | Superseded by F-48 | PCB data absent from repo | N-15 |
| F-41 | S3 | P4 | DT-THM-01 baseline false positives (7.84 %) | — |
| F-43 | S2 | P1 (latest gate: Phase 4 entry) | No deadman teleop (#51) | Phase 4 prerequisite |
| **F-48** *new* | S2 | **P0** (collect) | Hardware design records (KiCad 10 project, Gerbers, drill files, BOM, cable drawings) exist only at `../to-be-moved-to-git-at-some-point/`. Every wiring/hardware PDF predates the two-Nano architecture (one Nano, divider 10 k/3.3 k → A7, BNO055 on the motor Nano). No current as-built wiring record exists | WP-00B / N-15 |
| **F-49** *new* | S3 | P1 / P2 | Addressing conflict: repo `cyclonedds.xml` uses 192.168.42.100/.101 (PR #23); master schematic uses DHCP leases 192.168.8.10/.11/.20. Actual addresses must be measured | WP-07; BB-INT-02/10 |
| **F-54** *new* | Info | P1 (optional) | `state_fusion` classifies from detections, blobs and audio without `/dog/pose_map`; pose and room are unavailable without localization. `cognition.launch.py` bundles logger, report and server, so the profile must start `state_fusion` alone | WP-06/07 optional |

---

## 7. Architecture Decision Register

Status vocabulary: **Selected — pending final plan approval** · **Selected with implementation conditions** · **Deferred pending physical characterization** · **Additional owner decision required**.

**AD-01 — Revised physical integration sequence.**
- *Problem:* first spin had no battery chain; roof-closure risk; layered faults couldn't be isolated.
- *Selected:* the §11 sequence (BB-INT-03a.1/03a.2/03b/03c, 05b, 06b, 11T, 11G). Executed only after Phase −1 completes (R-10).
- *Rationale:* each layer is verified before the next; the roof is inaccessible after closure.
- *Rejected:* the original 00–15 linear sequence; parallel early motor tests.
- *Consequences:* about 7 extra procedures.
- *Packages:* `billiebot_integration_tests`.
- *WPs:* WP-07.
- *Issues:* N-01, N-14, HA-01…06.
- *Verification:* procedures dry-run in mock.
- *Physical dependencies:* all BB-INT tests.
- *Status:* **Selected — pending final plan approval.**

**AD-02 — Sensor Nano production package.**
- *Selected:* new `billiebot_platform_sensors`, containing the protocol, helpers, bridge, config and launch. `billiebot_sensor_tests` imports from it.
- *Rationale:* tests → production dependency direction; the drive bridge stays separate.
- *Rejected:* merging into `billiebot_base`; leaving it in the test package.
- *Consequences:* bench launch and imports change; one more package.
- *Packages:* `billiebot_platform_sensors`, `billiebot_sensor_tests`.
- *WP:* WP-04.
- *Issues:* #43, #19 (superseded).
- *Verification:* the existing 425 tests unchanged in count; new bridge pty tests.
- *Physical:* BB-INT-04.
- *Status:* **Selected — pending final plan approval.**

**AD-03 — Battery-state ownership.**
- *Selected:* `sensor_nano_bridge` is the sole `/battery_state` publisher. The `base_bridge` legacy path is removed (A0 is unconnected per SD). The supervisor accepts battery data only from the registered bridge endpoint.
- *Rejected:* Motor Nano source.
- *Consequences:* `verify_rung_02.sh` and mock TC-05 change in WP-03. From WP-03 until WP-06 (when the Sensor Nano leaf is added to production launches), production launches have no battery source. That is fail-closed, because motion stays inhibited.
- *Packages:* `billiebot_base`, `billiebot_platform_sensors`, `billiebot_tests`, `billiebot_bringup`.
- *WPs:* WP-03, WP-04, WP-05.
- *Issues:* #44, #15.
- *Verification:* per-profile publisher-ownership contracts (§8.9).
- *Physical:* BB-INT-05.
- *Status:* **Selected — pending final plan approval.**

**AD-04 — Motor and encoder polarity ownership.**
- *Selected:* firmware owns polarity, with the HEAD mapping preserved: L fwd D3 / back D9; R fwd D11 / back D10; left encoder A4/A5 negated; right D6/D7. Expressed as named constants. Positive argument = forward = positive counts.
- ROS sign parameters are fixed at +1 and validated (`motor_sign == encoder_sign`). They are documented as odometry-only diagnostics.
- *Rejected:* harness rewiring; ROS-side correction (can't fix the in-firmware PID).
- *Consequences:* `MEASURE_ME.md` motor-sign procedure rewritten.
- *Packages:* `firmware/`, `billiebot_base`.
- *WPs:* WP-01, WP-03.
- *Issues:* N-02, #52.
- *Verification:* virtual-Nano sign tests; BB-INT-03a.1/03b.
- *Physical:* as-built harness polarity.
- *Status:* **Selected with implementation conditions:** mapping changes only on verified electrical evidence; no PID gain changes.

**AD-05 — Motion authorization and command-source protection (revised per R-02).**
- *Selected:*
  - (i) a safety supervisor issues **sessions**;
  - (ii) `base_bridge` is the final software gate;
  - (iii) in commissioning mode, `base_bridge` **does not subscribe to `/cmd_vel`**. It accepts only the typed topic `/commissioning/motion_command` (`AuthorizedMotionCommand`) carrying `session_id`, `source_id` and a monotonic `seq`;
  - (iv) the authorized source's **publisher endpoint GID is bound** at arming, and runtime graph monitoring at ≥ 5 Hz revokes on any additional or replacement publisher on either `/commissioning/motion_command` or `/cmd_vel`;
  - (v) authorization is bound to the `base_bridge` instance ID, the supervisor instance ID and the serial link epoch;
  - (vi) a single serial I/O owner with stop priority (§8.4–8.6).
- *Rationale:* launch exclusivity and publisher counts can't detect replacement or late-arriving publishers.
- *Rejected:* `twist_mux` locks only; launch-time contracts only; Bool gate only.
- *Explicit limitation:* topic names, graph inspection and session tokens protect against **accidental or misconfigured** sources only. They are **not authentication**; malicious DDS participants are out of scope.
- *Consequences:* three new interfaces (`SafetyStatus`, `BaseStatus`, `AuthorizedMotionCommand`). Production (navigation) mode stays inhibited until a Phase 4 design.
- *Packages:* `billiebot_interfaces`, `billiebot_base`, `billiebot_integration_tests`.
- *WPs:* WP-03, WP-05, WP-06.
- *Issues:* #7, #46, N-04, N-06, N-08.
- *Verification:* SEC-01…SEC-12 (§15).
- *Physical:* BB-INT-03c, 15.
- *Status:* **Selected with implementation conditions:** Nav2 arbitration and collision-aware retreat remain Phase 4/5.

**AD-06 — Safety interface and GAP-3.**
- *Selected:* add `SafetyStatus.msg`. Retire `BatteryStatus.msg` after a dependency review (only `test_interfaces.py` and docs reference it).
- **Sponsor decision D-2 is recorded as "delete `BatteryStatus.msg`"**, the recommended option in DISCREPANCY §5.2. Closing #15 follows the GAP three-doc rule (DISCREPANCY §2 + sheet, MBSE §5.4, BRINGUP App. B).
- *Rejected:* repurposing `BatteryStatus`; a Bool topic.
- *WP:* WP-03 (add interfaces), WP-05 (retire).
- *Issues:* #15.
- *Verification:* interface tests.
- *Status:* **Selected — pending final plan approval.**

**AD-07 — Nano device identification.**
- *Selected:* udev symlinks keyed to the **physical USB port path** (`/dev/billiebot/motor_nano`, `/dev/billiebot/sensor_nano`, values measured at BB-INT-02/04), plus **protocol identity** (Motor `v`, Sensor periodic `V`), plus `exclusive=True`, plus an identity re-check on every reconnect. `b` is diagnostic only.
- *Rejected:* by-id names; `ttyUSBn`; a hardware USB-UART swap (optional later).
- *WPs:* WP-01, WP-03, WP-04, WP-06.
- *Issues:* N-05.
- *Physical:* port paths; 10 reboots + 5 swaps.
- *Status:* **Selected — pending final plan approval.**

**AD-08 — Motor-input hardware safety (revised per R-03).**
- *Selected (mandatory before the first powered rotation):*
  - an operator-accessible **independent motor-power cutoff**, separate from the whole-robot master switch (OD-02);
  - a current-limited bench PSU for initial motor tests;
  - the robot secured with wheels suspended;
  - **defined safe L298N input states** during reset, bootloader, DTR, USB loss, Jetson power loss and Nano-unpowered-with-VMOT;
  - oscilloscope verification at TP8–TP11 and the L298N outputs;
  - VMOT disabled during the initial reset characterization (BB-INT-03a.1).
- External pull-downs (10 kΩ is a **candidate**, not a final value) or an equivalent mitigation are **required if** characterization shows unsafe or undefined states. The SD shows no pull-downs on the PCB; the module circuitry is unknown.
- A **default-disabled enable** arrangement is evaluated as an alternative: remove the ENA/ENB jumpers, drive EN from spare Nano pins (D2/D4/D5/D8/D12 — **never D13**) with pull-downs at the module. It is not authorized here.
- *Rejected:* firmware-only mitigation.
- *Consequences:* possible harness or module modification (owner decision OD-03 after HA-01 data).
- *WPs:* WP-00B (records), WP-07 (procedures).
- *Issues:* HA-01, N-15.
- *Physical:* all of the above.
- *Status:* **Deferred pending physical characterization** for the mitigation choice; **mandatory requirements selected.**

**AD-09 — Battery ADC reference and Nano supply (revised per R-04).**
- *Selected:* keep the existing raw-ADC protocol. Initial provisional calibration from **issue #44**: high-side 46.73 kΩ, low-side 9.94 kΩ, ratio 5.7012, Sensor Nano AVcc 4.573 V. These are tagged *provisional, source: GitHub #44 comment of 2026-08-21, bench, not installed-system verified*.
- Both Nanos are USB-powered from the Jetson, with no simultaneous external 5 V (this matches the master schematic note; Design §4.2 is stale).
- Re-characterize AVcc on the final installed USB configuration under minimum and maximum Jetson USB load (BB-INT-05, 11).
- Dynamic bandgap AVcc measurement and a divider redesign are **deferred**.
- *Consequences:* calibration status gates battery-powered motion (§8.8).
- *WP:* WP-04.
- *Issues:* #44.
- *Status:* **Selected with implementation conditions** (provenance tagging; calibration gate).

**AD-10 — Integration verification package.**
- *Selected:* `billiebot_integration_tests`, reusing `billiebot_sensor_tests.common` (manifest, result_dir, rate_monitor, bag_reader, report, ground_truth_marker, preview) and the orchestrator pattern. It also hosts the motor harness and the virtual-Nano pty adapter.
- *WPs:* WP-02, WP-07.
- *Status:* **Selected — pending final plan approval.**

**AD-11 — Commissioning launch architecture.**
- *Selected:* `jetson_commissioning.launch.py`, `pi_commissioning.launch.py` and `_profile_loader.py`, plus validated per-host YAML profiles. They reuse leaf launches. Nav2, mission, NoIR, speaker and `dog_locator` are refused. Production launches change in only two ways: fail-closed motion (WP-03), and the Sensor Nano leaf launch added as the battery owner (WP-06). See §14.2.
- *WP:* WP-06.
- *Status:* **Selected — pending final plan approval.**

**AD-12 — BNO055 NDOF vs IMUPLUS.**
- *Selected:* **no selection now.** The existing validated firmware configuration (`OPERATION_MODE_NDOF`) is retained. The mode is reported in every `S` record. BB-INT-06b provides the data, and the decision is taken before any EKF IMU fusion (P3).
- *Status:* **Deferred pending physical characterization.**

**AD-13 — Commissioning scope exclusions (revised per R-07).**
- *Selected:* exclude Nav2, AMCL, SLAM, mission controller and action servers, `dog_locator`, NoIR, speaker, treat dispenser, logger, daily report and report server.
- **Optional** Pi profile flag `passive_fusion: true` starts `state_fusion` **alone** at BB-INT-14. Limitations: no `/dog/pose_map`, so position and room are empty; no fictitious map.
- #14 stays deferred, because only `oakd_dog_detector` publishes `/dog/found` in commissioning profiles.
- *WPs:* WP-06/07.
- *Status:* **Selected — pending final plan approval.**

**AD-14 — Regression infrastructure and CI (revised per R-08).**
- *Selected:*
  - WP-00B baseline;
  - progressive `phase_minus1_check.sh`;
  - **basic GitHub Actions CI**: `ros:humble` container colcon build + tests; `arduino-cli` compile of both firmwares with pinned core and libraries; virtual-Nano firmware tests; launch and contract tests.
- Mock CI is **not** evidence of ARM64 target compatibility. Target build and test on the Jetson and in the Pi container are separate evidence (BB-INT-02/08).
- Exception path: if a CI limitation blocks a job, record a controlled exception for approval (e.g. depthai/tflite wheels → a slim CI image without hardware SDKs).
- *Status:* **Selected with implementation conditions.**

**AD-15 — Commissioning software baseline.**
- *Selected:* annotated tag `commissioning-v0.1.0` after the §19 gate. The tag message records the firmware hex SHA-256 (both builds of each Nano), build manifests, configuration versions, CI run ID and known deviations.
- Re-baselines during physical commissioning use `commissioning-v0.1.N` for fixes and calibration updates, and `v0.2.0` for architectural change.
- *Status:* **Selected — pending final plan approval.**

---

## 8. Proposed Commissioning Architecture

### 8.1 Production package organization

| Concern | Location | Notes |
|---|---|---|
| Motor Nano firmware | `firmware/motor_nano/RevB/` (firmware revision; the PCB is RevA — see N-15 naming note) | Thin `.ino`, plus testable core units (§8.2) |
| Firmware build and provenance | `firmware/BUILD.md`, `firmware/build_firmware.sh`, `firmware/manifest/*.json` | Pinned `arduino-cli 1.5.1`, `arduino:avr 1.8.8`, Adafruit libraries as installed |
| Virtual Motor Nano (host-compiled firmware + Arduino shim + pty) | `firmware/motor_nano/RevB/test/` (shim, unit tests) + `billiebot_integration_tests/virtual_nano/` (pty adapter, plant model) | Implementation-level evidence |
| Drive bridge, motion gate, supervisor | `billiebot_base` (`base_bridge.py`, `safety_supervisor.py`) | Platform layer, independent of mission |
| Sensor Nano bridge and protocol | **`billiebot_platform_sensors`** (AD-02) | `billiebot_sensor_tests` imports it |
| Interfaces | `billiebot_interfaces/msg/{SafetyStatus, BaseStatus, AuthorizedMotionCommand}.msg`; `srv/{Arm, Disarm}.srv` (or one `ArmControl.srv`); retire `BatteryStatus.msg` | Added in WP-03 PR (a) so the gate can be built fail-closed before the supervisor exists |
| Commissioning launch | `billiebot_bringup/launch/{jetson,pi}_commissioning.launch.py`, `_profile_loader.py`, `config/commissioning/**` | AD-11 |
| Integration tests and harness | **`billiebot_integration_tests`** | AD-10 |
| Hardware configuration | `hardware/` (proposed; N-15) | Location and deployment exclusion: OD-04 |

### 8.2 Firmware architecture

**Testability refactor (minimal).** Move the existing logic, without changing behaviour except for the fixes listed, from `ROSArduinoBridge.ino` into units callable from a host test binary:
- `command_parser`: tokenizer and validation;
- `bridge_core`: dispatch, watchdog and loop step;
- `diff_controller` (existing PID);
- `motor_output`;
- `encoders`.

An `arduino_shim` supplies `millis/micros`, `analogWrite/digitalWrite/pinMode` (recorded), fake `PINC/PIND`, `ISR()`, `ATOMIC_BLOCK`, and a `Serial` with bounded RX/TX buffers. A pty adapter turns the host binary into a **virtual Motor Nano** for harness and `base_bridge` tests. A first-order motor and encoder plant model includes a "VMOT off" mode, used for F-02 tests.

**Build variants** (compile-time `BB_BUILD_COMMISSIONING` / `BB_BUILD_PRODUCTION`; reported by `v`):

| Command | Function | Commissioning build | Production build | Validation |
|---|---|---|---|---|
| `e` | Read encoders (wrap-defined `uint32`, reported as signed 32-bit) | ✓ | ✓ | — |
| `r` | Reset encoders and PID | ✓ (only when stopped, else `ERR`) | ✓ (same) | — |
| `m L R` | Closed-loop counts/frame | ✓, \|cpl\| ≤ **50** | ✓, \|cpl\| ≤ **150** | Exactly 2 signed ints; else `ERR`, no watchdog refresh |
| `o L R` | Raw PWM (PID bypass) | ✓, \|pwm\| ≤ **150** | **✗ compiled out** | As `m` |
| `u Kp:Kd:Ki:Ko` | Volatile PID gains | ✓ (exactly 4 ints, `Ko>0`, bounded; reported by `v`; reset on boot) | **✗** | — |
| `v` | Identity / version / limits / diagnostics | ✓ | ✓ | — |
| `b` | Baud (diagnostic only) | ✓ | ✓ | Not an identity proof |
| `a c d p w x s t` | Inherited generic I/O, ping, servo | ✗ | ✗ | Compiled out |

**`v` reply (single line, proposed):**
`V,BILLIEBOT_MOTOR_NANO,fw=<semver>,git=<sha7>[+dirty],build=<commissioning|production>,wd_ms=400,pid_hz=30.30,max_cpl=<n>,pid_limit=<n>,raw_limit=<n|0>,gains=<Kp:Kd:Ki:Ko>,uptime_ms=<n>,loop_max_us=<n>,rx_overflow=<n>,tx_drops=<n>`
- `uptime_ms` regression reveals a Nano reset.
- `loop_max_us` evidences Q-40.

**Behavioural fixes (WP-01):**

| Item | Fix |
|---|---|
| Init (F-04) | IN pins `OUTPUT`+`LOW` as the first statements; explicit stopped state; no reliance on `millis()` wrap |
| Watchdog (F-46, EC-01) | `AUTO_STOP_INTERVAL` 400 ms, compared with `>=`. Only a **valid** `m`/`o` refreshes it. Checked every loop iteration |
| Stop semantics (F-02) | Every stop path (watchdog, `m 0 0`, init, `ERR` on a motion command) calls `resetPID()` and clears `output` |
| Loop protection (F-44) | ≤ 16 RX bytes per iteration; PID and watchdog evaluated every iteration; replies dropped (counted) if the TX buffer lacks room; loop time tracked |
| Parser (F-06, F-45) | Bounded buffers; exactly the expected argument count; strict integer parse (no `atoi`) with range check; over-long line → `ERR`, discarded to CR |
| Limits (F-07) | `MAX_CPL`, `MAX_RAW_PWM`, `PID_OUTPUT_LIMIT` (150 commissioning / 255 production) |
| Encoders (F-03) | `ATOMIC_BLOCK` read and reset; `uint32_t` counters with defined wrap |
| Reversal (F-50) | Zero the inactive input before driving the active input |
| Raw→PID transitions | `o` → `m` and `m` → `o` always pass through `resetPID()` |
| Polarity (AD-04) | Named constants; HEAD mapping preserved |
| Dead code (F-10) | Remove the D12/D13 enable writes |

**Not changed:** PID gains (MOB-03 delivered gains), PWM frequency (≈490 Hz, Timer1/Timer2), pin map, hardware WDT (F-12 deferred).

**Sensor Nano firmware (WP-04 only):** one change. A periodic identity record, e.g. `V,<seq>,<t_us>,BILLIEBOT_SENSOR_NANO,<fw>,<git>*CRC` every 2 s (about 25 B/s, inside link margin). It is added to `protocol.py`'s schema **in the same PR**, and the fixtures and the existing 425 tests are preserved. No other protocol change, and no AVcc field (AD-09).

### 8.3 Runtime safety architecture

| Layer | Mechanism | Acts on | Covers | Not a substitute for |
|---|---|---|---|---|
| L0a Motor power interruption | Independent, operator-accessible motor-rail cutoff (OD-02) + master switch; current-limited PSU in early tests | VMOT (motors **coast**) | Every software and electrical fault | — |
| L0b Input safe state | Verified L298N input states; pull-downs or EN mitigation if required (AD-08) | IN/EN levels | Reset, bootloader, unpowered Nano | L0a |
| L1 Firmware | Safe init, 400 ms watchdog, PID reset, limits, flood protection | PWM (IN LOW → **brake**) | Host or USB data loss | L0 (MCU hang) |
| L2 `base_bridge` gate | Session/instance/epoch-bound authorization; 0.5 s command timeout; clamps; stop-priority serial | Serial command stream | Software faults upstream | L1 |
| L3 Software e-stop | `/e_stop` latched; revokes session; state published | L2 | Operator stop | **L0** (not a power interruption) |
| L4 Safety supervisor | Battery, e-stop, base and link health, profile policy → session issue/revoke | L2 | Battery, stale and invalid data | L2 enforcement |
| L5 Command-source protection | Typed commissioning topic, source and endpoint binding, graph monitor | L4/L2 revoke | Unexpected or replacement publishers | L2 |
| L6 Mission SAFE | Status consumer only; excluded from commissioning profiles | — | Reporting | L4 |
| Independent battery protection | Per-cell monitor/alarm (OD-01), procedural shutdown | Operator / (future) power path | Over-discharge from **compute** load | L4 (motion only) |

**Distinctions** (per R-03; see Q-01/Q-02):
1. **PWM cessation:** all IN pins LOW (TP8–TP11). This is the acceptance event for the watchdog and e-stop requirements.
2. **Motor power interruption:** VMOT removed (TP1/J5).
3. **Mechanical stop:** wheel speed reaches zero (encoders), recorded as characterization.

### 8.4 Motion authorization state machine

```mermaid
stateDiagram-v2
  [*] --> INHIBITED_BOOT
  INHIBITED_BOOT --> READY_UNARMED: base link up + identity OK + supervisor status fresh + no unexpected publishers
  READY_UNARMED --> ARMED_AWAIT_ZERO: operator Arm(profile, source_id) accepted → new session_id
  ARMED_AWAIT_ZERO --> ARMED_IDLE: ≥1 zero command from bound source (seq>last)
  ARMED_IDLE --> MOTION_PERMITTED: fresh valid non-zero command
  MOTION_PERMITTED --> ARMED_IDLE: command gap > 0.5 s (output zero; resume needs a zero command first)
  ARMED_IDLE --> REVOKED: gap > 5 s or arm expiry (10 min)
  MOTION_PERMITTED --> REVOKED: any fault
  ARMED_IDLE --> REVOKED: any fault
  ARMED_AWAIT_ZERO --> REVOKED: any fault
  READY_UNARMED --> ESTOP_LATCHED: e-stop
  REVOKED --> ESTOP_LATCHED: e-stop
  ARMED_IDLE --> ESTOP_LATCHED: e-stop
  MOTION_PERMITTED --> ESTOP_LATCHED: e-stop
  ESTOP_LATCHED --> READY_UNARMED: release (session stays burned)
  REVOKED --> READY_UNARMED: fault cleared (new Arm required)
```

**Faults** that cause REVOKED:
- e-stop;
- battery not OK (UNKNOWN, STALE, INVALID, LOW, CRITICAL), or calibration gate unmet;
- `SafetyStatus` gap > 0.3 s;
- supervisor instance change;
- `base_bridge` instance change;
- serial link epoch change (Nano reset detected by `uptime_ms` regression or reopen; identity failure; write timeout);
- unexpected or replacement publisher on `/commissioning/motion_command` or `/cmd_vel`;
- bound source endpoint lost;
- non-finite or over-limit command;
- profile mismatch.

**Session binding** (prevents reuse of old authorization):

| Event | Mechanism | Result |
|---|---|---|
| `base_bridge` restart | New `base_instance_id` (UUID at start); authorization valid only if `SafetyStatus.base_instance_id` matches | Old authorization ignored; supervisor sees a new instance → revokes the session |
| Supervisor restart | New `supervisor_instance_id`; `base_bridge` burns its current session on any instance change or status gap | New Arm required |
| Motor Nano reset | `uptime_ms` regression (1 Hz `v` poll) or reopen → `link_epoch++` | Revoked |
| Serial disconnect/reconnect | Reopen + DTR settle + identity → `link_epoch++` | Revoked |
| Command source disappears | Endpoint GID gone or gap > 5 s | Revoked |
| E-stop release | Session burned at engage | New Arm required |
| Safety-status timeout | > 0.3 s; that `session_id` is never accepted again | New Arm required |
| Profile transition | Relaunch → new instance IDs; `SafetyStatus.profile` must equal `BaseStatus.profile` | New Arm required |

`session_id` values are random 64-bit and never reused. Freshness and timeouts use **monotonic** clocks (`time.monotonic()` / steady clock), never ROS time.

### 8.5 Command-source ownership

- **Commissioning mode** (`base_bridge` `command_mode: commissioning`): there is **no `/cmd_vel` subscription**. Accepted input is `/commissioning/motion_command` of type `AuthorizedMotionCommand`:
  - `header`, `session_id` (uint64), `source_id` (string), `seq` (uint32), `linear_x`, `angular_z`;
  - QoS: reliable, KEEP_LAST 1, volatile.
  - Because the type differs from `Twist`, a mis-remapped Nav2 or teleop `Twist` publisher can't connect at all.
- **Acceptance checks per message:** session state permits it; `session_id` and `source_id` match; `seq` > last (replay rejection); receipt within freshness; finite; within derived limits (§8.13).
- **Graph monitor** (`base_bridge` and supervisor, ≥ 5 Hz):
  - The publisher set on `/commissioning/motion_command` must equal **{bound endpoint GID}**. Any addition or replacement → revoke within ≤ 0.5 s (Q-07).
  - **Any** publisher on `/cmd_vel` in commissioning mode → revoke.
  - Per-message publisher GID isn't relied on: rclpy Humble subscription callbacks don't reliably expose it.
- **Authorized source:** `commissioning_drive` (operator CLI in `billiebot_integration_tests`). It calls `Arm`, receives the `session_id` in the response, publishes bounded profiles at 20 Hz, and on exit sends zeros, then `Disarm`.
  - A second instance calling `Arm` is refused while a session is active.
  - A second publisher process is caught by the graph monitor.
- **Direct-serial harness (WP-02):** bypasses L2–L5 by design (no ROS). It is therefore restricted to the **motor bench PSU** with wheels suspended (G2/G3, BB-INT-03a/03b, 06b part A), relies on L0/L1 plus its own interlocks, and is **never** used on LiPo power.
- **Production / navigation mode:** stays **inhibited** (no authorization source exists) until the Phase 4 design (teleop deadman, `twist_mux`, Nav2 arbitration). This is fail-closed by construction.
- **Limitation:** not authentication. A deliberately malicious participant could forge messages. That is out of scope.

### 8.6 Serial communication safety (`base_bridge`)

- A **single I/O owner thread** holds the Motor Nano port (`exclusive=True`). Executor callbacks never touch the port.
- The motion slot holds the **latest value only** (no queue) plus a `generation` counter. Revocation bumps the generation and clears the slot, so a pending non-zero command can't be written after disarm.
- A **stop-priority flag** is checked before every write. When set, `m 0 0` goes out next, the slot is cleared, and nothing non-zero follows until a new session plus a fresh command.
- `write_timeout` 50 ms and read timeout 20 ms. A timeout or N=3 consecutive missing replies → link fault → revoke, then reconnect with backoff.
- On every (re)open: DTR settle 2.5 s, flush, `v` identity (must report `BILLIEBOT_MOTOR_NANO`, the expected build and limits), `r`, `m 0 0`, `link_epoch++`. Identity failure → no motion and exit non-zero (production) or retry (diagnostics).
- While not authorized, it sends `m 0 0` at 30 Hz. This keeps the firmware PID reset and the watchdog fed **with zero**.
- Encoder deltas are computed **wrap-aware** (int32 difference).

### 8.7 Serial device identification

Per AD-07:
1. **Measure**, during BB-INT-02/04, each Nano's `ID_PATH` in its assigned, labelled Jetson USB port.
2. Render `99-billiebot-serial.rules` from those measurements → `/dev/billiebot/{motor_nano,sensor_nano}`.
3. Configs reference only these symlinks.
4. Protocol identity check on every open.
5. Exclusive open for bridges, harness and bench tools.
6. `check_devices.sh` checks both Nanos, the lidar and identities.

Wrong firmware on either board, swapped ports or a hub inserted → **refusal**, never mis-drive.

### 8.8 Battery safety state machine (`safety_supervisor`)

```mermaid
stateDiagram-v2
  [*] --> UNKNOWN
  UNKNOWN --> OK: 5 consecutive valid samples
  OK --> LOW_LATCHED: 1 s median ≤ V_trip
  OK --> CRITICAL_LATCHED: any single valid sample ≤ V_crit_trip
  LOW_LATCHED --> CRITICAL_LATCHED: single valid sample ≤ V_crit_trip
  OK --> INVALID: non-finite / <1.0 V / >13.5 V / wrong source
  OK --> STALE: no valid sample > 1.0 s
  INVALID --> UNKNOWN: valid samples resume
  STALE --> UNKNOWN: valid samples resume
  LOW_LATCHED --> OK: ≥ V_trip+0.3 V for 5 s AND operator reset
  CRITICAL_LATCHED --> OK: ≥ V_trip+0.3 V for 10 s AND operator reset
```

- **Motion permission requires `OK`.** Every other state inhibits immediately. Leaving any latched or invalid state never re-enables motion by itself; a new Arm is required.
- **Inclusive comparisons** (`≤`) at all thresholds (fixes BLK-05). The comparator boundary tests use the configured threshold ± 0.0001 V.
- **Fast critical path:** a single valid sample at or below `V_crit_trip` inhibits without waiting for the median.
- **Battery-source identity:** only the registered `sensor_nano_bridge` endpoint is accepted, and only when its identity is verified. A second publisher → INVALID.
- **Calibration gate:** the profile declares `motor_power_source: bench_psu | battery`. Arming with `battery` is refused unless `battery_calibration_status: verified` in the versioned config. That flag is set only after BB-INT-05/05b PASS, via a new baseline.
- **No synthesized cell voltages.** `cell_voltage` stays empty and `power_supply_health` is `UNKNOWN`. Classification is published in `SafetyStatus`.

**Uncertainty and trip criterion (EC-02 — proposed; requires approval; the existing requirement isn't changed):**
- SYS-PLT-2 requires SAFE at ≤ 3.5 V/cell, i.e. ≤ 10.5 V pack (PLT-03).
- The UT-BAT-01 tolerance (threshold-region error ≤ 0.20 V) means a software trip at a *measured* 10.5 V can occur at 10.30 V *actual*.
- Pack-referred contributions:

| Contribution | Size |
|---|---|
| ADC quantization (25.5 mV/LSB at the pack; reduced by averaging hundreds of samples per record) | ≈ ±0.013 V |
| Divider ratio (DMM-measured resistors) | ≈ ±0.5 % → ±0.05 V |
| AVcc drift on Jetson USB under load | **unknown**, characterized at BB-INT-05/11 |
| ADC gain/offset | ≈ ±2 LSB → ±0.05 V |

- Proposal: `V_trip = 10.5 V + U_meas`, `V_crit_trip = 9.9 V + U_meas`, where `U_meas` is the **demonstrated** worst-case error in the 9.5–11.0 V region at BB-INT-05, including the AVcc load swing. **Provisional `U_meas` = 0.20 V**, giving `V_trip` = 10.70 V and `V_crit_trip` = 10.10 V until characterized.
- Load-dependent sag makes trips earlier, which is conservative. Filtering latency (≤ 1 s median) is acceptable for slow discharge and bypassed for critical. Nuisance critical trips under stall transients are possible and fail safe; they are characterized at 06b/11.

**Operator notification and compute shutdown (Phases 0–3):**
- `SafetyStatus` + dashboard + `base_bridge` WARN logs.
- **Manual controlled shutdown within 5 min of LOW/CRITICAL** (procedure), because compute keeps draining the pack (F-52).
- Automated shutdown is deferred (OD-06).

**Independent LiPo protection (required for any battery-powered test, OD-01):**
- A per-cell monitor/alarm on the balance lead, set to ≥ 3.5 V/cell;
- attended operation only;
- a session time limit;
- external voltmeter check before each session;
- master switch off after sessions.

Not assumed to exist; purchase or installation is an owner decision.

### 8.9 Commissioning launch profiles

Profiles (per host):
- **Jetson:** `jetson_only`, `drive_only`, `sensor_nano`, `drive_sensor_nano`, `oakd`, `bottom_platform`, `full_robot_bench`.
- **Pi:** `pi_only`, `thermal`, `audio`, `bottom_platform`, `full_robot_bench` (option `passive_fusion: true`).

The loader rejects unknown subsystems, Nav2, AMCL, SLAM, mission, `dog_locator`, NoIR, speaker and cognition other than `state_fusion`. It also rejects `require_battery: false` outside `drive_only` and `drive_sensor_nano` with `motor_power_source: bench_psu`.

**Publisher-ownership contract** (corrects Revision 1's "one publisher everywhere"):

| Interface | Disabled subsystem | Enabled subsystem | Notes |
|---|---|---|---|
| `/cmd_vel` | 0 | **0 in all commissioning profiles** | Any publisher → revoke (runtime) |
| `/commissioning/motion_command` | 0 | 0 unarmed; exactly 1 bound endpoint when armed | Runtime-monitored |
| `/battery_state` | 0 | 1 (`sensor_nano_bridge`) | — |
| `/imu/data`, `/imu/mag`, `/barometer/*` | 0 | 1 each | — |
| `/odom`, `/joint_states` | 0 | 1 (`base_bridge`) | — |
| `/odometry/filtered` | 0 | 1 (EKF) | — |
| TF `odom→base_link` | none | **exactly one broadcaster**: `base_bridge` (no EKF) **or** EKF | Checked per transform, not per `/tf` topic |
| Static TFs (`/tf_static`) | — | `robot_state_publisher` only | — |
| `/safety/status`, `/base/status` | 0 | 1 each | — |
| `/diagnostics` | — | ≥ 1, multiple allowed | Shared |
| `/scan`, `/thermal/*`, `/audio/*`, `/dog/detections_3d`, `/dog/found` | 0 | 1 each (detector only for `/dog/found`) | — |
| `/billie/state` | 0 | 1 only with `passive_fusion` | — |
| Nav2 actions, `/approach_dog`, `/retreat`, `/set_mode`, `/speak` | 0 | 0 | Always |

### 8.10 Configuration authority (one source of truth)

| Parameter / interface | Authority |
|---|---|
| Pin map, polarity, firmware limits, watchdog | Firmware headers (+ `v` reply). README tables are checked against headers by test |
| Electrical interface (PCB) | KiCad RevA project in `hardware/` (N-15). Supporting docs are reference only (owner rule) |
| Wheel geometry, ticks/rev, PID rate, **motion limits** | `billiebot_base/config/base_driver.yaml`. Harness, profile and firmware limits are **derived and consistency-tested** (§8.13) |
| Battery calibration + provenance + status | `billiebot_platform_sensors/config/sensor_nano.yaml` |
| Battery thresholds, `U_meas`, staleness | `billiebot_base/config/safety.yaml` |
| USB device paths | Rendered udev rules from measurement records |
| DDS peers and interfaces | `cyclonedds.xml` (per host if needed) |
| Topic ownership | Launch contract tests + interface table in `COMMISSIONING_PLAN.md` |
| Thresholds | §13 register (copied into `COMMISSIONING_PLAN.md`) |
| Results | `COMMISSIONING_RESULTS.md` + result directories |

### 8.11 Distributed ROS 2 communication

Unchanged from Appendix R1 §8.7, with these additions:
- **Addresses are unmeasured and documents disagree** (F-49: repo `.100/.101` vs schematic `192.168.8.10/.11`). Measure them at BB-INT-02/08.
- Pin the DDS interface by measured name.
- Set `RMW_IMPLEMENTATION`/`CYCLONEDDS_URI` in the commissioning launches.
- chrony time sync.
- Optional operator-host peer.
- Pi container `--network host` verified.

A two-container mock test proves configuration only. BB-INT-10 proves the real network.

### 8.12 Operator visualization

Unchanged from Appendix R1 §8.6:
- Reuse `bench_preview_node` and the existing preview utilities.
- A commissioning layout and per-profile `foxglove_bridge` whitelist.
- Raw data is recorded locally only.

New panels: `SafetyStatus`, `BaseStatus` (session and epoch), battery state machine. Desirable (latest gate BB-INT-11).

### 8.13 Derived motion limits (consistency-tested)

Inputs (provisional, `base_driver.yaml`):
- r = 0.034 m (circumference 0.2136 m);
- b = 0.298 m;
- ticks/rev = 2000 (bench hint ≈ 1970);
- firmware frame rate = 1000/33 = 30.30 Hz.

Conversion: **cpl = v_wheel × 2000 / 0.2136 / 30.30 = 309 × v_wheel** (1 cpl ≈ 3.24 mm/s).

| Context | Wheel-rim speed | cpl | Raw / PID output bound | Status |
|---|---|---|---|---|
| Harness closed-loop default | ≤ 0.049 m/s | ≤ 15 | PID output ≤ 150 (commissioning build) | Proposed |
| Harness closed-loop extended (`--extended`, operator confirmation) | ≤ 0.15 m/s | ≤ 46 | ≤ 150 | Proposed |
| Harness raw PWM default / absolute | — | — | ≤ 80 / ≤ 150 (firmware-enforced) | Proposed |
| ROS commissioning (`drive_only`, 03c) | ≤ 0.15 m/s per wheel; \|v\| ≤ 0.15 m/s; \|ω\| ≤ 1.0 rad/s; if \|v\| + \|ω\|·b/2 > 0.15, scale both (preserving curvature) | ≤ 46 | ≤ 150 | Proposed |
| Firmware commissioning ceiling | ≤ 0.162 m/s | `MAX_CPL` 50 | `PID_OUTPUT_LIMIT` 150, `MAX_RAW_PWM` 150 | Proposed |
| Production (Phase 4) | Nav2 0.3 m/s + 1.0 rad/s → 0.449 m/s | 139 | `MAX_CPL` 150, PID 255 | Existing config; F-51 review at Phase 4 |
| Motor capability (12 V, no load) | 0.449 m/s (126 rpm) | 139 | — | Datasheet |

**Consistency test (WP-06/WP-08):** derived host cpl limit ≤ firmware `MAX_CPL` reported by `v` for the declared build; harness ceilings ≤ firmware ceilings; the closed-loop PID output bound is recorded **separately** from the setpoint, because a low setpoint can still saturate the PID output against a stalled wheel, which is why `PID_OUTPUT_LIMIT` exists.

---

## 9. GitHub Issue Disposition Matrix

All 24 open issues were re-verified against the tracker (unchanged since 2026-08-25) and the code. Issue descriptions are **not** treated as proof of physical verification.

| # | Title (short) | Status | Actual implementation | Validity | Req IDs | BB-INT | Comm. label | Pri | HW dep | Action | Deps | Closure criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7 | GAP-8 mission never learns e-stop | Open | Unchanged | Valid; understated (SAFE doesn't stop motion) | MSN-02, SYS-PLT-5, MOB-06 | 03c, 15 | pre-hardware + blocker | **P0** | Split | **Resolve before Phase 0** (WP-05); update description; physical part in HA-06 | N-06 | Mock: e-stop → `MissionStatus.estopped` within ≤ 0.5 s; session burned; no resume without Arm. GAP three-doc PR |
| 8 | GAP-7 Nav2 goal dispatch | Open | Unchanged | Valid | MSN-05, NAV-14 | — | autonomy | P4 | Floor | Defer; note exclusion from commissioning | D-5, D-6 | DISCREPANCY sheet |
| 9 | GAP-10 patrol executor | Open | Unchanged | Valid | MSN-06/14 | — | autonomy | P4 | Floor | Defer (D-3) | #8 | Sheet |
| 10 | GAP-15 DoA response | Open | Unchanged | Valid; DT-AUD-02 deferred | MSN-04 | — | autonomy | P4 | Floor | Defer | #8 | Sheet |
| 11 | GAP-13 near-dog speed | Open | Unchanged; `approach_dog.max_speed` unused | Premise partly inaccurate | NAV-12, SYS-NAV-5 | — | autonomy | P4 (safety prerequisite before operating near Billie) | Floor | Update description; defer | #46, #8 | Speed-filter sim + floor test |
| 13 | GAP-9 logger gaps | Open | Unchanged | Valid | STL-12/13/14 | — | autonomy | P4 | No | Defer | #20 | Sheet |
| 14 | GAP-12 `/dog/found` duplicates | Open | Unchanged | Valid | PER-04 | 07 | deferred | P4 | No | Retain; mitigated (no `dog_locator` in profiles) | — | Publisher contract = 1 |
| 15 | GAP-3 `BatteryStatus.msg` | Open | Unchanged | Valid | IFC-06 | — | pre-hardware | P1 (in WP-05) | No | **D-2 recorded: delete** (AD-06) after dependency review | AD-06 | Removed; `test_interfaces.py` updated; three-doc PR |
| 17 | GAP-17 Speak naming | Open | Unchanged | Valid | AUD-06 | — | deferred | P4 | No | Defer (speaker out of scope) | — | Sheet |
| 18 | GAP-1 BT vs SM | Open | Unchanged | Valid | SYS-EXT-2 | — | autonomy | P4 | No | Decision D-1 before Phase 5 | — | Decision recorded |
| 19 | GAP-2 A4/A5 IMU conflict | Open | Superseded (two-Nano; A4/A5 = left encoder, also per SD) | Obsolete | NAV-06 | 06 | pre-hardware | P1 | — | **Close as superseded by #43** (three-doc PR in WP-00) | #43 | Superseded status in three docs |
| 20 | GAP-18 `/oak/rgb/preview` | Open | Code done, off by default | Valid as a decision | SYS-PLT-4 | 07 | pre-hardware | P1 (latest gate BB-INT-07) | No | Update description: compressed preview in commissioning profiles only; D-4 → #49 | WP-06/07 | Preview ≤ 1 Mbit/s in profile; production default documented |
| 35 | Raw vs viz bandwidth | Open | OAK-D done | Valid | SYS-PLT-4 | 07, 09, 11 | bench | P1/P2 | Partly | Retain; NoIR migration deferred; thermal decision in WP-07 | — | Live link < 5 Mbit/s at BB-INT-11 |
| 43 | Sensor Nano bench-only | Open | Unchanged | Valid | NAV-06, SYS-PLT-2 | 04–06b | pre-hardware / bench | **P0** SW / P2 HW | Split | **Split:** SW → WP-04 (N-05/N-07 links); HW → **HA-03** | AD-02 | SW: package + identity + contracts. HW: HA-03 |
| 44 | `/battery_state` ownership | Open | Unchanged | Valid; add AVcc and USB dependence, values only in issue | SYS-PLT-2, PLT-03/04 | 05, 05b, 11 | pre-hardware / bench | **P0** | Split | **Split:** SW (sole owner, provisional #44 values with provenance, remove legacy path) → WP-03/04/05; HW calibration → HA-03 | AD-03, AD-09 | Contract tests; calibration verified at BB-INT-05 |
| 45 | Motor Nano provenance | Open | Partially addressed (source in `firmware/`); no identity or manifest | Paths obsolete (`reference_my_bot` deleted) | MOB-02/03/05, SYS-PLT-5 | 00, 03 | pre-hardware / bench | **P0** SW | Split | **Update + split:** SW → N-02/WP-01 (identity, manifest, hashes); measurements → HA-02 | WP-00B | Reproducible hex hash; `v` matches manifest; scope measurements recorded |
| 46 | `retreat_server` `/cmd_vel` | Open | Unchanged; probable `asyncio` defect | Valid | NAV-12, SYS-PLT-5 | 03c, 11 | pre-hardware / floor | **P0** (exclusion + runtime protection) / P3 (fix) | No | **Split:** P0 handled by AD-05 (no `/cmd_vel` in commissioning; runtime revoke on any `/cmd_vel` publisher); P3 redesign | AD-05 | SEC tests; later Nav2-routed retreat |
| 47 | Thermal I²C params ignored | Open | Unchanged | Valid | PER-03 | 09 | pre-hardware | P1 (latest gate BB-INT-09) | No | Resolve in WP-06 | — | Unit test; fail-loud |
| 48 | NoIR diagnostics collision | Open | Unchanged | Latent | — | — | deferred | P4 | No | Defer | — | As issue |
| 49 | `/noir/image` no consumer | Open | Unchanged | Valid | PER-06, SYS-PER-5 | — | deferred | P4 | No | Decision D-4 later; excluded by profiles | — | Decision |
| 50 | Architecture docs stale | Open | Unchanged | Valid; add master schematic and hardware PDFs stale (F-48) | — | — | pre-hardware (partial) | P1 / P4 | No | Split: two-Nano, power and `/imu/data` corrections in WP-08; MBSE refresh P4 | N-15 | Corrected sections |
| 51 | No teleop | Open | Unchanged | Valid | SYS-PLT-4 | — | floor | P1 (latest gate: Phase 4 entry) | No | Retain; must use the AD-05 session model | AD-05 | Deadman teleop, ≥ 10 Hz refresh, release → PWM cessation ≤ 200 ms (proposed) |
| 52 | Physical calibration backlog | Open | Unchanged | Valid | NAV-01, SYS-NAV-2 | 03a, 06, 07, 09, 12, 13 | bench / floor | P2 / P3 | Yes | Split: stationary (mounts, ticks/rev by marked rotation, signs) → HA-02/03/04; floor → Phase 4 | WP-04 URDF args | Measured values with method |
| 53 | As-built power verification | Open | Unchanged | Valid; add independent motor cutoff, L298N jumper state, LiPo monitor | SYS-PLT-3, PLT-08 | 01 | bench + blocker | P2 | Yes | Retain; checklist prepared in WP-00B/WP-07; links N-15, HA-01; **before roof closure** | N-15 | As-built diagram + photos; PASS or deviation |

**Closed issues reconfirmed:** #4/#5/#6 (TF/EKF), #12 (OAK-D fail-loud), #16 (mock scan), #24 (lidar by-id); GAP-14 via PR #3 (watchdog value, but see F-46).

**Labels and milestones (unchanged strategy, refined):**
- Commissioning labels: `commissioning:pre-hardware|bench|floor|autonomy|deferred`, plus the orthogonal `commissioning:blocker`.
- Existing `phase-a…d`, `gap`, `severity:*`, `decision-needed` and `hardware-blocked` are preserved. GAP issues keep their Phase A–D milestones (GitHub allows one milestone per issue).
- New software issues → milestone **"Phase −1 — Software & Integration Readiness"**. New hardware-acceptance issues (HA-xx, N-14) → **"Integrated Robot — Bench Acceptance"**.
- The Phase −1 milestone can therefore close without closing any hardware verification work.
- GAP three-doc rule applies to #7, #15, #19; check the issue↔GAP offset.

---

## 10. Proposed New GitHub Issues (drafts — not submitted)

None of these is a GAP, so the GAP three-doc rule doesn't apply; each references related GAP issues. Software issues close on software evidence (UT/MK/SD). Their physical verification is tracked in the linked HA issue.

### 10.1 Software and planning issues — milestone "Phase −1"

**N-01 — Integrated robot commissioning master plan.**
- *Labels:* `commissioning:pre-hardware`, `documentation`. *Priority:* P0. *HW for closure:* No (the plan); HA issues track execution.
- *Problem:* no authoritative commissioning plan, gates or evidence rules.
- *Scope:* `docs/md/COMMISSIONING_PLAN.md` (procedures index, gates G0–G6, the §13 threshold register, decision log incl. AD-01…15, EC-01…03, OD-01…07) and a `COMMISSIONING_RESULTS.md` template; a tracking checklist linking WP-00…08, N-02…N-15 and HA-01…06.
- *Out of scope:* autonomy.
- *Acceptance:* merged and reviewed. Every BB-INT test has a procedure, profile, script or manual step, thresholds with status, and an evidence class. The results template can't record PASS without artifacts.

**N-02 — Motor Nano firmware hardening: software implementation.**
- *Labels:* `bug`, `commissioning:pre-hardware`, `commissioning:blocker`. *Priority:* **P0**. *HW for closure:* No (physical acceptance → HA-02).
- *Problem:* F-02…F-07, F-09, F-44, F-45, F-46, F-50 (P0); F-08, F-10, F-11 (P1).
- *Affected:* `firmware/motor_nano/RevB/**`.
- *Requirements:* MOB-02/03/05, SYS-PLT-5.
- *Scope:* §8.2: testability refactor, variant builds, command set, limits, identity `v`, EC-01 watchdog, flood protection, strict parser, atomic and wrap-defined encoders, reversal ordering, PID reset on all stop paths, polarity constants, README; virtual Motor Nano.
- *Out of scope:* gains, pin changes, PWM frequency, hardware WDT.
- *Dependencies:* WP-00B, EC-01 approval.
- *Acceptance* (host-compiled tests on **actual firmware sources**, each named):
  - FW-01 serial flood (invalid and valid traffic at line rate for 60 s): `loop_max_us` ≤ 5000, watchdog still fires < 500 ms;
  - FW-02 overlong arguments;
  - FW-03 missing, extra or malformed arguments;
  - FW-04 numeric overflow and invalid conversion;
  - FW-05 invalid `u`;
  - FW-06 invalid commands don't refresh the watchdog;
  - FW-07 `o`↔`m` transitions reset PID;
  - FW-08 reversal clears the active input before driving the opposite;
  - FW-09 watchdog expiry with stalled plant / VMOT off;
  - FW-10 restart after expiry without stale PID output;
  - FW-11 encoder read/reset atomicity and `uint32` rollover;
  - FW-12 explicit zero output from the first instruction of `setup()`;
  - FW-13 limits per build;
  - FW-14 `v` content;
  - FW-15 both FQBNs × both builds compile with zero warnings;
  - FW-16 production build rejects `o`/`u`.

**N-03 — Automated Motor Nano verification harness.**
- *Labels:* `enhancement`, `commissioning:pre-hardware`. *Priority:* P0 core / P1 metrics. *HW for closure:* No (execution → HA-02).
- *Scope:* `billiebot_integration_tests/motor_harness` (direct serial, no ROS).
  - Subcommands: `identify` (requires `v`; refuses `b`-only devices), `encoders` (marked-rotation ticks/rev), `pwm` (commissioning build only), `step`, `reverse`, `watchdog` (stops refreshing while USB power is kept; records timestamps for scope correlation), `report`.
  - Limits derived from §8.13; refresh 50 ms.
  - Interlocks (unchanged from Rev 1): no motion on launch; `--wheels-suspended` plus per-session phrase; one wheel by default; abort on sign disagreement (> 3 frames after 200 ms), overspeed (> 2× target), no-motion (1 s), serial error or key/signal; cleanup `m 0 0`, `o 0 0` (if commissioning build), `r`, verify zero deltas; exclusive open.
  - Additional for Rev 2: refuses when the `v` build/limits differ from the harness config; records firmware identity in every result; a separately authorized high-duty configuration is **not** provided in Phase −1 (§13 Q-28).
  - Motion subcommands require the operator acknowledgement `--motor-power bench_psu`. The harness sits outside the ROS supervisor's battery and session protection, so direct-serial motion on LiPo power is **prohibited**. Battery-powered motion uses only the ROS session path.
- *Acceptance:* all abort paths and the "no motion on launch" test pass against the **virtual Motor Nano** (actual firmware), not only a Python model.

**N-04 — `base_bridge` hardening.**
- *Labels:* `bug`, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No (→ HA-02).
- *Scope:* F-13, F-14, F-16, F-17, F-19, F-29, F-03 (host side):
  - remove the legacy battery path;
  - `command_mode: commissioning|navigation` (navigation inhibited until Phase 4);
  - typed commissioning input and acceptance checks (§8.5);
  - derived clamps;
  - single serial I/O owner (§8.6);
  - identity and `link_epoch`;
  - `BaseStatus` (instance ID, link epoch, identity, e-stop latch, gate state);
  - e-stop service revokes and burns the session;
  - graph monitor;
  - wrap-aware deltas;
  - sign validation;
  - update `verify_rung_02.sh` and mock TC-05.
- *Acceptance:* `billiebot_base/test/` against the virtual Motor Nano: kinematics, clamps, NaN, e-stop (request → serial stop ≤ 50 ms with the Nano unresponsive), timeout zero, identity refusal, link loss → revoke, wrap, SEC-01…SEC-12 (with N-06).

**N-05 — Two-Nano device identity and exclusive serial ownership.**
- *Labels:* bug, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No (port measurement → HA-02/HA-03).
- *Scope:* AD-07: udev template (values filled from measurement), `check_devices.sh`, identity checks in both bridges and the harness, exclusive open, reconnection.
- *Acceptance:* mock swapped-symlink tests → refusal with zero motor writes; wrong-firmware simulations refused.

**N-06 — Safety supervisor, session-bound motion authorization and command-source protection.**
- *Labels:* enhancement, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No (→ HA-02/HA-06).
- *Scope:* §8.4/§8.5: `SafetyStatus`, Arm/Disarm, instance and epoch binding, graph monitor, `commissioning_drive` source tool, mission consumes the supervisor (#7), `/set_mode` can't leave SAFE while latched.
- *Acceptance:* named tests (§15 SEC-01…SEC-12) prove **actual motion inhibition**: the virtual Nano's recorded IN-pin outputs go to zero and no non-zero frame follows. Log messages or publisher counts alone don't count.

**N-07 — Battery safety chain.**
- *Labels:* bug, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No (→ HA-03).
- *Scope:* §8.8 state machine; inclusive thresholds; fast critical path; staleness; startup; latching and re-arm; source identity; calibration gate; provisional #44 constants with provenance; EC-02 margin parameterized (`U_meas`); remove `base_bridge` and mission thresholds; UT-BAT-02B updated to the supervisor.
- *Acceptance:* BAT-01…BAT-10 tests (§15), including UT-BAT-02B PASS at the configured threshold ± 0.0001 V.

**N-08 — Modular commissioning launch architecture and profiles.**
- *Labels:* enhancement, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No.
- *Scope:* AD-11; profiles (§8.9); loader validation; per-profile ownership contracts; DDS environment; recorder; Foxglove whitelist hook; `passive_fusion` option.
- *Acceptance:* launch tests per profile (node set; §8.9 ownership incl. per-transform TF uniqueness; zero Nav2/mission servers; refusal of forbidden subsystems); mock start ≤ 15 s; existing mock ladder still passes.

**N-09 — Integration verification framework and BB-INT procedures.**
- *Labels:* enhancement, pre-hardware. *Priority:* **P0** (all procedures prepared; scripts for 00–06b) / P1 (scripts 07–15). *HW for closure:* No.
- *Scope:* AD-10 registry, analyzers, procedures for all BB-INT tests including 03a.1/03a.2/05b; evidence-class field; PASS impossible without artifacts.
- *Acceptance:* dry runs against mock profiles produce complete manifests.

**N-10 — Distributed ROS 2 communication verification.**
- *Labels:* enhancement, pre-hardware. *Priority:* P1 (latest gate BB-INT-10). *HW for closure:* No (→ HA-05).
- *Scope:* two-container mock (`.100`/`.101`), netem loss/latency/outage, interface pinning, chrony templates, RMW in launches, operator-host peer option.
- *Acceptance:* Q-34/Q-35 mock halves.

**N-11 — Resource monitoring and soak tooling.**
- *Labels:* enhancement, pre-hardware. *Priority:* P1 (latest gate BB-INT-11). *HW for closure:* No (→ HA-06).
- *Scope:* per-host `resource_monitor` (CPU, RAM, temperatures, throttling, USB re-enumerations, disk, network) and soak procedure.
- *Acceptance:* unit tests and mock run.

**N-12 — Commissioning Foxglove dashboard.**
- *Labels:* enhancement, pre-hardware. *Priority:* P1 (latest gate BB-INT-11). *HW for closure:* No (live measurement → HA-06).
- *Scope:* §8.12.
- *Acceptance:* layout and whitelist contract test (no raw image or point-cloud topics).

**N-13 — Regression baseline, CI and deployment reproducibility.**
- *Labels:* enhancement, pre-hardware, blocker. *Priority:* **P0**. *HW for closure:* No.
- *Scope:* WP-00B baseline report; progressive `phase_minus1_check.sh`; GitHub Actions (§15); firmware build manifests; version capture in result manifests; pip constraints; tag procedure (AD-15).
- *Acceptance:* clean-clone reproduction of firmware hashes and a green regression run; CI green or an approved exception.

**N-15 — Hardware configuration baseline and electrical interface traceability** (*new*, R-09).
- *Labels:* `documentation`, `commissioning:pre-hardware`, `commissioning:blocker`. *Priority:* **P0** (collection and traceability); final as-built reconciliation is P2 (→ HA-01). *HW for closure:* No for the baseline; as-built deviations are closed in HA-01.
- *Problem:* the Motor Interconnect PCB design files and cable drawings are outside version control (F-48). Every wiring and hardware document predates the two-Nano architecture. Firmware "RevB" vs PCB "RevA" naming invites confusion. Safety-relevant configuration (L298N jumpers, independent motor cutoff, Nano power, LiPo monitor) is unrecorded.
- *Evidence:* the KiCad 10 project, Gerbers, drill files, fab README, BOM and cable drawings found at `../to-be-moved-to-git-at-some-point/pcb/motor_interconnect/`; owner README "KiCad files are the only source of truth".
- *Scope:*
  - import into `hardware/motor_interconnect/RevA/` (KiCad project, `BillieBot.pretty`, 3D models, Gerbers/drill as sent and as received, fab parameters, BOM, cable drawings);
  - generate a **schematic PDF and netlist** with `kicad-cli`;
  - verify the Gerbers regenerated from `.kicad_pcb` match the zip **sent** to JLCPCB;
  - connector pinout tables and cable tables (J1–J8);
  - a hardware configuration record: PCB revision marking, firmware↔PCB compatibility (firmware RevB ⇔ PCB RevA), L298N jumpers (5V-EN, ENA/ENB), Nano power sources, fuse ratings, motor-cutoff configuration, LiPo monitor, as-designed vs as-built deviation log;
  - two-Nano power and wiring diagram (replacing the 2026-07-12 master schematic for current use; the old one archived as historical);
  - Sensor Nano board records (currently images only);
  - datasheet references (L298N module — **missing**).
- *Out of scope:* PCB redesign; inventing schematics for undocumented modules.
- *Dependencies:* owner supply and decision OD-04 (repo location / LFS / deployment exclusion).
- *Acceptance:* artifacts committed with checksums; the generated netlist matches the §4.3 table; Gerber equivalence recorded or the deviation explained; missing items listed explicitly as owner dependencies.

### 10.2 Hardware acceptance issues — milestone "Integrated Robot — Bench Acceptance" (`commissioning:bench`)

| ID | Title | BB-INT | Linked SW issues | Closure (physical evidence) |
|---|---|---|---|---|
| **HA-01** | Motor-input safe states, power path and motor cutoff verification | 01, 03a.1, 03a.2 | N-02, N-15, #53, AD-08 | Scope captures of TP8–TP11 and L298N OUT1–4 (dummy load) for: power-up, reset, DTR, USB disconnect, Jetson power loss, Nano unpowered with VMOT; back-feed measurements (TP2 with USB off/VMOT on; TP1 with VMOT off/USB on); cutoff operation; mitigation decision OD-03 recorded and re-verified |
| **HA-02** | Motor drive installed acceptance | 03a.1 (identity, encoders), 03b, 03c | N-02, N-03, N-04, N-05, N-06, #45, #52 | Q-01, Q-02, Q-25…Q-27, Q-40 evidence; ticks/rev measured; harness reports archived |
| **HA-03** | Sensor Nano, battery safety and IMU installed acceptance | 04, 05, 05b, 06, 06b | WP-04/05 issues, #43, #44, #52 | Q-08…Q-19; calibration verified flag set via a new baseline; AD-12 data collected |
| **HA-04** | Perception and audio installed acceptance | 07, 09, 12, 13 | #20, #35, #47 | Q-20…Q-23 |
| **HA-05** | Compute hosts and distributed communication acceptance | 02, 08, 10 | N-10, N-11 | Q-33…Q-35; measured addresses and NICs; target ARM64 build and test evidence |
| **HA-06** | Integrated bottom platform, top-platform dry fit and complete-system acceptance | 11, 11T, 14, 15 | N-06, N-11, N-12, #7 | Q-36…Q-38; fault injection; soak |
| N-14 | Roof-closure readiness gate (as in Rev 1, now hardware-only) | 11G | HA-01…HA-06 | Signed checklist (§12 card) |

---

## 11. Revised Physical Integration Sequence

### 11.1 Roadmap (sequential, per R-10)

```mermaid
flowchart TD
  P1[Phase −1: WP-00 → WP-00B → WP-01 … WP-08] --> RR{{Software readiness review}} --> FZ[Freeze commissioning-v0.1.0]
  FZ --> PH0[Phase 0: BB-INT-00, 01 · mechanical assembly · electrical verification]
  PH0 --> PH1[Phase 1: BB-INT-02, 03a.1, 03a.2, 03b, 03c, 04, 05, 05b, 06, 06b, 07, 08, 09]
  PH1 --> PH2[Phase 2: BB-INT-10, 11]
  PH2 --> T11T[BB-INT-11T roof-off dry fit] --> G11{{BB-INT-11G roof-closure gate}}
  G11 --> PH3[Phase 3: BB-INT-12, 13, 14, 15]
  PH3 --> PH4[Phase 4: controlled floor-driving validation]
```

### 11.2 Test dependency graph

```mermaid
flowchart LR
  I00[00 preflight] --> I01[01 power, cutoff, jumpers, back-feed] --> I02[02 Jetson + udev + chrony]
  I02 --> I03a1[03a.1 Motor Nano signals, VMOT OFF] --> I03a2[03a.2 VMOT ON, motors disconnected, dummy load] --> MIT{{AD-08 mitigation if required → re-test 03a.2}} --> I03b[03b first rotation: PSU, harness, suspended] --> I03c[03c ROS drive_only]
  I02 --> I04[04 Sensor Nano] --> I05[05 battery calibration, drive disabled] --> I05b[05b battery-safety PWM inhibition, isolated stimulus]
  I03c --> I05b
  I04 --> I06[06 IMU/baro + TF]
  I05b --> I06b[06b motor interference, PSU → battery]
  I06 --> I06b
  I02 --> I07[07 OAK-D]
  I01 --> I08[08 Pi] --> I09[09 MLX90640]
  I02 --> I10[10 DDS]
  I08 --> I10
  I06b --> I11[11 bottom platform + 30 min soak]
  I07 --> I11
  I09 --> I11
  I10 --> I11
  I11 --> I11T[11T roof-off lidar + XVF3800] --> I11G{{11G}} --> I12[12 RPLidar] --> I13[13 XVF3800] --> I14[14 complete system ± passive fusion] --> I15[15 acceptance + faults + 60 min soak]
```

### 11.3 Gates and prerequisite types

| Gate | Point | Technical prerequisites | Type |
|---|---|---|---|
| **G0** | Before Phase 0 | §19 mandatory criteria; readiness review; tag `commissioning-v0.1.0` | **Owner decision** (sequential strategy). Technically, mechanical assembly needs only G1 items |
| **G1** | Mechanical assembly | N-15 records reviewed; mounting plan for an operator-reachable **independent motor cutoff**; USB port allocation and labels; roof cable routes planned; OD-01 LiPo monitor procured (needed by G5) | Technical (safe assembly) |
| **G2** | First VMOT application (03a.2) | Cutoff installed and tested (BB-INT-01); current-limited PSU (≤ 0.5 A initially, per master schematic); robot secured, wheels suspended; motors **disconnected** (dummy load); scope ready; commissioning firmware flashed with its hash matching the manifest; 03a.1 PASS | Technical (motor energization) |
| **G3** | First powered rotation (03b) | 03a.2 shows defined safe output states in all reset and power scenarios, or the mitigation is installed and re-verified; PSU current limit raised only as required (stall ≤ 2 A per motor) | Technical (motor energization) |
| **G4** | Integrated ROS motion (03c) | Identity verified; frozen baseline in use | Technical (integrated operation) |
| **G5** | Battery-powered motor operation (06b part B, 11+) | 05 and 05b PASS; calibration verified and committed as `commissioning-v0.1.N`; independent per-cell LiPo monitor installed; shutdown procedure rehearsed; motion only via the ROS session path (no direct-serial harness motion on battery) | Technical (safety) |
| **G6** | Roof closure | 11G checklist | Technical + owner sign-off |
| **G7** | Floor (Phase 4) | §17 prerequisites | Technical |

**Software defects found during physical commissioning:**
1. Stop the affected test.
2. Fix through branch → PR → regression run (`phase_minus1_check.sh` + CI).
3. Tag `commissioning-v0.1.N`.
4. Re-run the affected BB-INT tests and any upstream tests whose evidence depended on the changed code.
5. Record the change in `COMMISSIONING_RESULTS.md`.

---

## 12. BB-INT Verification Readiness Matrix and Test Cards

### 12.1 Matrix

| Test | Objective | Profile | Motion | Key thresholds | SW prerequisites | Evidence | Linked issue |
|---|---|---|---|---|---|---|---|
| 00 | Preflight and baseline | scripts | none | hashes match | N-13, N-01 | SA/UT | HA-05 |
| 01 | Power, cutoff, jumpers, back-feed | — | none | as-built vs design | N-15 checklist | IS | HA-01, #53 |
| 02 | Jetson standalone | `jetson_only` | none | Q-36 | N-11, N-05 template | IS | HA-05 |
| 03a.1 | Motor Nano signals, VMOT off | harness | none | Q-41, safe-state capture | N-02, N-03, N-05 | IS | HA-01/02 |
| 03a.2 | VMOT on, motors disconnected | harness | none (dummy load) | output states defined | N-03 | IS | HA-01 |
| 03b | First powered rotation | harness | harness-bounded | Q-01, Q-25…Q-29, Q-32, Q-40 | N-02, N-03 | IS | HA-02 |
| 03c | ROS drive path | `drive_only` | session-armed | Q-02…Q-07, Q-30 | N-04, N-06, N-08 | IS | HA-02 |
| 04 | Sensor Nano | `sensor_nano` | none | Q-16, Q-17, Q-41, Q-43 | WP-04 | IS | HA-03 |
| 05 | Battery calibration (drive disabled) | `sensor_nano` | none | Q-14, Q-16 | N-07 | IS | HA-03 |
| 05b | Battery safety → PWM inhibition | `drive_sensor_nano` (PSU motors) | session-armed | Q-08…Q-12, Q-15 | N-06, N-07 | IS | HA-03 |
| 06 | IMU/baro + TF | `sensor_nano` + bench EKF | none | Q-17…Q-19 | WP-04 | IS | HA-03 |
| 06b | Motor interference | A: `sensor_nano` + harness (PSU only). B: `drive_sensor_nano` (battery, after G5) | A: harness-bounded. B: session-armed | Q-28 (≤ 150 raw), Q-29/30 | WP-07 analyzer | IS | HA-03 |
| 07 | OAK-D | `oakd` | none | Q-20, Q-38 | F-33 fix (P1) | IS | HA-04 |
| 08 | Pi standalone | `pi_only` | — | Q-36 | N-11 | IS | HA-05 |
| 09 | MLX90640 | `thermal` | — | Q-21 | #47 fix | IS | HA-04 |
| 10 | Jetson↔Pi DDS | `jetson_only` + `thermal` | none | Q-33…Q-35 | N-10 | CS | HA-05 |
| 11 | Bottom platform simultaneous | `bottom_platform` ×2 | session-armed bursts | all above + Q-36…Q-38 | all P0 | CS | HA-06 |
| 11T | Roof-off top-platform dry fit | `full_robot_bench` ×2 | bursts | Q-22, Q-23 | profiles | CS | HA-06 |
| 11G | Roof-closure gate | — | — | checklist | N-14 | review | N-14 |
| 12/13 | Roof devices installed | `full_robot_bench` | bursts | Q-22, Q-23 | — | CS | HA-04 |
| 14 | Complete system (± passive fusion) | `full_robot_bench` (+`passive_fusion`) | bursts | all | optional fusion flag | CS | HA-06 |
| 15 | Stationary acceptance | `full_robot_bench` | session-armed | Q-01, Q-02, Q-37 + faults | fault injector | CS | HA-06 |

### 12.2 Test cards

**Common to all cards:**
- **Artifacts:** `manifest.json` (git SHA and dirty flag, tag, firmware `v` lines for both Nanos, profile, operator, hardware IDs, instrument IDs), bag (local), `exports/*.json`, `report.md`, scope captures and photos where noted.
- **Cleanup:** stop the command source → Disarm → `m 0 0` verified → motor cutoff OFF → stop launches → archive results.
- **Regression:** `phase_minus1_check.sh --target` (build and unit tests on the target host) before the first test of each session.
- No PASS without artifacts. Hardware evidence is recorded only in `COMMISSIONING_RESULTS.md`.

**BB-INT-00 — Preflight.**
- *Objective:* the correct baseline and firmware are on the hardware.
- *Procedure:* check out the tag on both hosts; compare built hex hashes to the manifest; mechanical checklist (secured, suspended, clearances, cutoff reachable).
- *Pass:* hashes match; script green; checklist signed.
- *Fail:* any mismatch.
- *SW:* N-13, N-01.

**BB-INT-01 — Power distribution, cutoff and back-feed.**
- *Requirements:* SYS-PLT-3, PLT-08.
- *Stimuli:* battery or bench PSU at 12.0 V with loads disconnected, then connected one by one.
- *Measure:*
  - branch fuses vs design (resolve the Pi-fuse discrepancy, #53);
  - L298N jumpers (5V-EN **removed**, ENA/ENB on) by inspection;
  - independent motor cutoff isolates VMOT (TP1 < 0.1 V) without affecting compute;
  - **back-feed:** USB off + VMOT on → TP2 (+5V_LOGIC) and Nano 5V < 0.5 V; VMOT off + USB on → TP1 < 0.1 V; Jetson off + VMOT on → Jetson USB VBUS ≈ 0 V;
  - Nano supply path (USB only); AVcc not measured here (05).
- *Pass:* matches the as-designed record or a deviation is accepted.
- *Artifacts:* as-built diagram and photos (N-15).
- *Evidence:* IS.

**BB-INT-02 — Jetson standalone.**
- *Profile:* `jetson_only`.
- *Measure:* boot; target build and tests; `udevadm` `ID_PATH` per labelled port (recorded); chrony; DDS NIC name; measured IP (F-49); 10 min idle resources.
- *Pass:* Q-36 (no throttling); records complete.

**BB-INT-03a.1 — Motor Nano signal-level characterization (VMOT OFF, motor cutoff open, J5 unpowered).**
- *Stimuli:* Nano USB plug-in (power-up); reset button; DTR (port open); USB unplug; Jetson power cycle.
- *Measure:* scope TP8–TP11 (IN1–IN4) and TP2 throughout; `motor_harness identify` (`v` must match the manifest; `b`-only devices refused); `encoders`: each wheel turned forward by hand through exactly 10 marked revolutions, ×3.
- *Pass:*
  - IN levels documented for every scenario;
  - LOW within ≤ 5 ms of application start (FW-12 on hardware);
  - forward = positive counts on both wheels (Q-26);
  - ticks/rev repeatability (Q-27);
  - identity binding (Q-41).
- *Fail:* wrong sign → stop; firmware constants change via a new baseline.
- *Evidence:* IS.

**BB-INT-03a.2 — Output safe states with VMOT (motors disconnected).**
- *Configuration:* current-limited PSU (≤ 0.5 A) on J5; J4 to a resistive dummy load (or motors unplugged, outputs probed); wheels suspended anyway.
- *Stimuli:* the same reset and power scenarios as 03a.1, **plus Nano unpowered with VMOT on** and cutoff operation.
- *Measure:* L298N OUT1–4 differential voltage across the dummy load; IN levels.
- *Pass:* no differential output (< 0.5 V, PROPOSED) in any scenario, and the cutoff removes VMOT.
- *Fail:* any non-zero differential → **AD-08 mitigation required** (OD-03), then repeat 03a.2. **No 03b before PASS.**

**BB-INT-03b — First powered rotation (harness, PSU, wheels suspended).**
- *Stimuli:*
  - `pwm` ±40/±80 per wheel (≤ 150);
  - `step` closed-loop at 10/20/30/46 cpl, both directions (≥ 2 s steady windows);
  - `reverse`;
  - `watchdog`: stop host traffic with USB power **maintained**, 20 trials;
  - VMOT-off saturation, then watchdog, then VMOT-on resume (F-02 regression);
  - powered reset (3 trials).
- *Measure:* scope TP8–TP11 (watchdog: last command's CR at Nano RX to all IN LOW); PWM carrier (≈490 Hz expected); PID frame rate (`v`); encoder edges TP4–TP7 for noise under PWM (F-47).
- *Pass:*
  - Q-01 (all 20 trials < 500 ms);
  - Q-25 (±10 % within 10–46 cpl), Q-26, Q-40;
  - no motion on powered reset;
  - F-02 regression: no burst > 2× steady-state PWM.
- *Characterization only:* < 10 cpl behaviour, overshoot, rise and settling, mechanical stop time.
- *Fail:* any abort trigger. **No gain changes in this test.**

**BB-INT-03c — ROS drive path (`drive_only`, PSU).**
- *Stimuli:*
  - `commissioning_drive` bounded profiles at 20 Hz;
  - command gaps of 0.6 s and 6 s;
  - e-stop engage and release (20 trials);
  - a second publisher on `/commissioning/motion_command` and on `/cmd_vel` (SEC-01/02 physical repeats);
  - restart `base_bridge`; restart the supervisor;
  - unplug and replug the Motor Nano USB;
  - non-finite and over-limit commands.
- *Measure:*
  - e-stop: operator request timestamp (client on Jetson), callback, revocation, serial stop frame (sniffer/log), **PWM cessation on the scope**;
  - timeout zero; revocation latencies.
- *Pass:* Q-02 (≤ 200 ms PWM cessation, all 20 trials), Q-03, Q-05, Q-07, Q-30; no motion resumes without a new Arm (all fault cases).

**BB-INT-04 — Sensor Nano.**
- *Profile:* `sensor_nano` (Motor Nano also connected).
- *Pass:* Q-17 (UT-IMU-01 required gates), Q-16, identity `V` seen within Q-43; both Nanos bound correctly across 10 reboots and 5 cable swaps (Q-41).

**BB-INT-05 — Battery calibration and safety decisions (drive disabled: Motor Nano disconnected or cutoff open).**
- *Stimulus:* bench PSU sweep 12.6 → 9.6 V into the divider (PSU− to the robot GND star point; never to 5V/VIN), at minimum and maximum Jetson USB load (OAK-D streaming, both Nanos).
- *Measure:* `/bench/battery/adc`, `/battery_state` against a reference DMM; supervisor states.
- *Pass:*
  - Q-14 (ratio error ≤ 2 %; threshold-region error ≤ 0.20 V);
  - `U_meas` determined (EC-02);
  - supervisor transitions at the configured thresholds;
  - STALE on USB unplug ≤ 1.5 s (Q-08).
- *Result:* calibration constants and `U_meas` committed → `commissioning-v0.1.N` with `battery_calibration_status: verified` **only if** 05b also passes.

**BB-INT-05b — Battery safety actually inhibits PWM (isolated stimulus; *new*).**
- *Configuration:* motors on the current-limited **motor PSU**, wheels suspended. The divider input fed from a **separate adjustable PSU** (not the LiPo). Profile `drive_sensor_nano`, `require_battery: true`.
- *Stimuli* (while armed and rotating slowly via `commissioning_drive`):
  - sweep the divider PSU down through `V_trip`;
  - step it below `V_crit_trip`;
  - unplug the Sensor Nano USB (STALE);
  - set the divider PSU to 0 V (INVALID / absent);
  - recover the voltage.
- *Measure:* IN-pin PWM cessation on the scope relative to stimulus time; supervisor state; no resumption on recovery without re-arm.
- *Pass:* Q-10/Q-15 (LOW → PWM ceases ≤ 2.0 s), Q-11 (CRITICAL ≤ 0.5 s), Q-08 (STALE ≤ 1.5 s), Q-12 (INVALID ≤ 0.5 s); motion stays inhibited after recovery until re-arm.
- **The real LiPo is never deliberately discharged.**

**BB-INT-06 — IMU/baro + TF.**
- *Stimuli:* UT-IMU-01/02 rotation sequence on the **installed** mount; 10 min stationary capture.
- *Pass:* Q-17…Q-19; orientation convention established (BLK-14); `imu_link` in TF with the measured mount (#52); covariance data captured (BLK-15).
- **No EKF IMU fusion enabled.**

**BB-INT-06b — Motor interference.**
- **Part A (motor bench PSU):** profile `sensor_nano` (no `base_bridge`, so the harness can own the Motor Nano port). Harness raw PWM 0/60/100/150 (≈ 0/24/39/59 % duty) per wheel and both, 60 s each, both directions.
- **Part B (LiPo, only after G5):** profile `drive_sensor_nano`. Motion only through `commissioning_drive` closed-loop (≤ 46 cpl) under an armed session, so the supervisor's battery protection is active.
- Harness direct-serial motion sits **outside** ROS authorization, so it is **never** used on battery power (N-03 interlock).
- *Measure:* magnetometer deviation vs motors-off; BNO055 heading drift in the current mode (data for AD-12); battery-reading ripple and sag; encoder glitches; USB resets.
- *Pass (PROPOSED):* zero USB resets; no false SAFE above the true `V_trip`; data recorded.
- Higher duty (> 150) and loaded-current characterization are **deferred to Phase 4** (floor contact is needed for representative current).

**BB-INT-07 — OAK-D.**
- *Pass:* Q-20; concurrent USB with both Nanos, zero resets; preview ≤ 1 Mbit/s.
- A missing detection during a no-dog interval is **not** a failure (event semantics).

**BB-INT-08 — Pi standalone.** `pi_only`; container `--network host`; I²C clock recorded (MLX ≥ 400 kHz per master schematic); target build and tests; measured IP; Q-36.

**BB-INT-09 — MLX90640.** Q-21; configured bus and address honoured; init failure exits non-zero. Blob false positives recorded (characterization; DT-THM-01 is not required).

**BB-INT-10 — DDS.** Prerequisite: the mock two-container test PASS. Pass: Q-33…Q-35; measured NIC and IPs recorded.

**BB-INT-11 — Bottom platform simultaneous (G5 required for battery).**
- 30 min soak, with periodic armed bursts via `commissioning_drive`.
- *Pass:* all individual gates concurrently; Q-36…Q-38; correct supervisor transitions; zero USB re-enumerations.

**BB-INT-11T — Roof-off dry fit.** RPLidar and XVF3800 on their **final cable routes**, ≥ 10 min with all bottom subsystems. Pass: Q-23, XVF3800 power policy verified, audio status cadence (Q-22b), bottom streams unaffected.

**BB-INT-11G — Roof-closure gate (N-14).** All of BB-INT-00…11T PASS or deviations accepted; #53 photos; mount measurements needing bottom access (IMU, OAK-D, thermal); calibration verified; USB map; strain relief; owner sign-off. **No roof without it.**

**BB-INT-12/13 — Roof devices installed.** Repeat the 11T checks; lidar and mic mount TFs; UT-AUD-01 re-run on the installed array (Q-22, clipping ≤ 0.1 %).

**BB-INT-14 — Complete system.** `full_robot_bench` on both hosts for 30 min.
- *Optional* `passive_fusion: true`: verify `/billie/state` updates from OAK-D, thermal and audio evidence (rate = `state_fusion` `publish_rate`). The **documented limitation** is no `/dog/pose_map` → position and room empty. No map is fabricated. Passive fusion isn't required for PASS.

**BB-INT-15 — Stationary acceptance.**
- 60 min soak. This is **not** SYS-PLT-1 verification; power draw is recorded.
- *Fault injection:* unplug each Nano (inhibit ≤ 1 s); kill `base_bridge` (Q-01 watchdog path); kill the supervisor (Q-04); Wi-Fi drop (Q-34); e-stop ×20 (Q-02); unexpected publisher (Q-07).
- *Pass:* all → G7 eligibility.

---

## 13. Consolidated Quantitative Acceptance Criteria Register

Status codes:
- **ER**: existing approved requirement.
- **EC**: existing component acceptance criterion (bench plans).
- **DC**: derived engineering constraint.
- **PN**: proposed new criterion (needs approval).
- **CH**: characterization only.

| ID | Threshold | Applies to | Source | Status | Measurement |
|---|---|---|---|---|---|
| Q-01 | PWM cessation (all IN LOW) **< 500 ms** after the last valid motion command, 20/20 trials. Implementation: `AUTO_STOP_INTERVAL` 400 ms (EC-01) | 03b, 15 | SYS-PLT-5; Design stage-0 "< 500 ms"; MBSE TC-29; MOB-05 | **ER** (implementation change EC-01) | Scope TP8–11 vs RX CR; USB power maintained |
| Q-02 | E-stop request → PWM cessation **≤ 200 ms**, 20/20 | 03c, 15 | SYS-PLT-5 (MOB-07 serial-frame budget is an intermediate check) | **ER** | Client timestamp + scope; intermediates logged |
| Q-02a | Callback → serial stop frame ≤ 50 ms | 03c (and mock) | MOB-07 decomposition | DC | Logs/sniffer |
| Q-03 | No valid command for 0.5 s → stop frame within 0.5 s + one frame (33 ms); PWM cessation ≤ 0.6 s | 03c | MOB-04 (0.5 s) | ER + DC (latency interpretation) | Scope |
| Q-04 | `SafetyStatus` gap > 0.3 s → revoke | 03c, 15, mock | — | DC (3 × 10 Hz periods) | Mock + scope |
| Q-05 | Command gap > 5 s or source endpoint lost → session revoked | 03c, mock | — | PN | Logs |
| Q-06 | Host motion frames ≥ 30 Hz (MOB-02); harness refresh ≤ 50 ms; any refresh ≤ watchdog/4 | All motion | MOB-02 | ER + DC | Logs |
| Q-07 | Unexpected or replacement publisher → revoke and stop frame ≤ 0.5 s | 03c, 15, mock | — | PN | Logs/scope |
| Q-08 | Battery STALE (> 1.0 s without valid sample) → PWM cessation ≤ 1.5 s | 05, 05b | — | PN | Scope |
| Q-09 | Battery UNKNOWN until 5 consecutive valid samples | mock, 05 | — | PN | Logs |
| Q-10 | LOW: 1 s median ≤ `V_trip` = 10.5 V + `U_meas` (provisional 10.70 V), inclusive | 05, 05b | SYS-PLT-2, PLT-03 + **EC-02** | ER + **PN margin** | Stimulus sweep |
| Q-11 | CRITICAL: single valid sample ≤ 9.9 V + `U_meas` (provisional 10.10 V) → PWM cessation ≤ 0.5 s | 05b | PLT-03 + EC-02 | ER + PN | Scope |
| Q-12 | INVALID (non-finite, < 1.0 V, > 13.5 V, wrong source) → PWM cessation ≤ 0.5 s | 05b, mock | — | PN | Scope |
| Q-13 | Recovery: ≥ `V_trip` + 0.3 V for 5 s (LOW) or 10 s (CRITICAL) **and** operator reset, then a new Arm | mock, 05b | — | PN | Logs |
| Q-14 | Divider ratio relative error ≤ 2 %; threshold-region error ≤ 0.20 V; (abs ≤ 0.20 V, RMSE ≤ 0.15 V, R² ≥ 0.999 provisional) | 05 | UT-BAT-01 | EC | DMM sweep |
| Q-15 | LOW → PWM cessation ≤ 2.0 s | 05b | UT-BAT-02 propagation (provisional) | EC | Scope |
| Q-16 | Battery rate ≥ 4.0 Hz; gap ≤ 0.5 s | 04, 05 | UT-BAT-01 | EC | Rate monitor |
| Q-17 | IMU ≥ 45 Hz; gap ≤ 0.10 s; finite ≥ 0.999; quaternion norm 0.98–1.02 for ≥ 99 %; parse error ≤ 0.001; sequence discontinuity ≤ 0.001 | 04, 06 | UT-IMU-01 | EC | Analyzer |
| Q-18 | Stationary accel 8.5–11.2 m/s²; gyro ≤ 0.10 rad/s | 06 | UT-IMU-01 (provisional) | EC | Analyzer |
| Q-19 | Pressure 30–110 kPa | 04, 06 | UT-IMU-01 | EC | Analyzer |
| Q-20 | OAK-D RGB/depth ≥ 4.5 Hz, gap ≤ 1.0 s; `/dog/found` 4.5–5.5 Hz | 07, 11 | UT-OAK-01, DT-OAK-01 | EC | Rate monitor |
| Q-21 | Thermal 3.6–4.4 Hz; finite ≥ 0.999 | 09, 11 | UT-THM-01 | EC | Rate monitor |
| Q-22 | Audio clipping ≤ 0.1 % (currently FAIL); Q-22b audio status ≥ 1.8 Hz | 13 / 11T | UT-AUD-01 / DT-AUD-01 cadence | EC / PN | Analyzer |
| Q-23 | Lidar `/scan` ≥ 5.0 Hz | 11T, 12 | — | PN | Rate monitor |
| Q-24 | `/odom`, `/joint_states` mean ≥ 27 Hz (30 Hz nominal) | 03c, 11 | MOB-09 + tolerance | ER + PN tolerance | Rate monitor |
| Q-25 | Steady-state wheel speed within **±10 %** of setpoint, mean over ≥ 2 s (≥ 60 frames) after a 1 s settle, setpoints **10–46 cpl**, suspended wheels; < 10 cpl characterization only; loaded verification in Phase 4 | 03b | Design stage-0 "±10 %" + **EC-03** range clarification | ER + PN clarification | Harness |
| Q-26 | Direction and encoder-sign agreement 100 % | 03a.1, 03b | — | DC | Harness |
| Q-27 | Ticks/rev repeatability ≤ 0.5 % (3 × 10 revolutions) | 03a.1 | — | PN | Harness |
| Q-28 | Raw PWM default ≤ 80; absolute ≤ 150 (firmware-enforced, commissioning build); PID output ≤ 150 (commissioning); no high-duty test in Phases 0–3 | 03b, 06b | — | PN | `v` + harness config |
| Q-29 | Harness closed-loop ≤ 15 cpl default; ≤ 46 cpl extended; firmware `MAX_CPL` 50 (commissioning) / 150 (production) | 03b | §8.13 | PN/DC | `v` + test |
| Q-30 | ROS commissioning: wheel ≤ 0.15 m/s; \|v\| ≤ 0.15 m/s; \|ω\| ≤ 1.0 rad/s; combined scaling | 03c, 11 | §8.13 | PN | Unit + 03c |
| Q-31 | Production limits: Nav2 0.3 m/s, 1.0 rad/s (139 cpl worst wheel) | Phase 4 | Existing config | Existing (review F-51) | — |
| Q-32 | Harness aborts: sign disagreement > 3 frames after 200 ms; > 2× target; no counts for 1 s | 03b | — | PN | Virtual Nano + 03b |
| Q-33 | Jetson↔Pi clock offset ≤ 10 ms | 10 | — | PN | chrony |
| Q-34 | Recovery ≤ 10 s after a 30 s outage; STALE reported during outage | 10, 15 (mock first) | — | PN | Analyzer |
| Q-35 | Cross-host rate ≥ 95 % of local (mock); thermal on Jetson ≥ 3.6 Hz (physical) | 10 | UT-THM-01 + PN | EC/PN | Rate monitor |
| Q-36 | Zero thermal-throttling events, zero USB re-enumerations, zero node restarts; CPU and temperatures recorded | 02, 08, 11, 15 | — | PN (+ CH temps) | Resource monitor |
| Q-37 | Soak 30 min (11), 60 min (15); not SYS-PLT-1 | 11, 15 | — | PN | Timer |
| Q-38 | Remote visualization ≤ 5 Mbit/s total; each preview ≤ 1 Mbit/s | 07, 11 | #35 rule + PN | PN | Bridge stats |
| Q-39 | Mock profile start ≤ 15 s | Mock | — | PN | Launch test |
| Q-40 | Firmware `loop_max_us` ≤ 5 ms, including under a serial flood | 03b, FW-01 | Derived to protect Q-01 | DC | `v` + virtual Nano |
| Q-41 | Device binding: 100 % correct binding or refusal across 10 reboots + 5 swaps | 03a.1, 04 | — | PN | Script |
| Q-42 | Arm expiry 10 min | Commissioning | — | PN | Unit |
| Q-43 | Sensor Nano identity confirmed ≤ 5 s after the settle period (`V` every 2 s) | 04 | Existing `status_wait_sec` 5.0 | DC | Bridge log |

**Conflicts resolved in this register:**
- *Watchdog:* the 550 ms figure from Revision 1 is withdrawn. Q-01 keeps < 500 ms and EC-01 changes the implementation.
- *E-stop:* now measured at PWM cessation.
- *PWM:* 06b is capped at 150, which corrects the earlier 75 %.
- *Counts vs ROS speed:* reconciled (§8.13).
- *Publisher contracts:* per profile (§8.9).
- *PID:* ±10 % with a valid-range clarification (EC-03).

---

## 14. Phase −1 Implementation Work Packages

### 14.1 Sequence, dependencies and critical path

```mermaid
flowchart LR
  WP00[WP-00 decisions + tracker] --> WP00B[WP-00B regression + hardware baseline]
  WP00B --> WP01[WP-01 Motor FW hardening + builds] -->|review gate| WP02[WP-02 harness]
  WP02 --> WP03[WP-03 base_bridge + interfaces] --> WP04[WP-04 Sensor Nano production] -->|review gate| WP05[WP-05 supervisor + auth + battery]
  WP05 -->|review gate| WP06[WP-06 commissioning launch + identity] -->|review gate| WP07[WP-07 integration suite, DDS, monitor, dashboard] --> WP08[WP-08 docs, acceptance, freeze] -->|review gate| RR{{Readiness review → tag}}
```

- **Preferred execution is sequential** (owner decision). The critical path is therefore the whole chain.
- The longest technical dependency chain, if parallelism were allowed, is WP-00 → WP-00B → WP-01 → WP-03 → WP-05 → WP-06 → WP-07 → WP-08. WP-04 depends only on WP-00B for its first PR.

**Smallest sequence adjustments (technical):**
1. The three new interfaces (`SafetyStatus`, `BaseStatus`, `AuthorizedMotionCommand` + Arm/Disarm) move from WP-05 into **WP-03 PR (a)**. This lets `base_bridge` implement and test the gate fail-closed against a test-double supervisor, so WP-03 doesn't depend on a later WP.
2. The **Sensor Nano identity record** lands in WP-04, **not** WP-01. That keeps firmware and parser in one PR (F-53). WP-01's build script compiles the *unchanged* Sensor Nano firmware.

**Independent coding-agent review gates:** after WP-01, WP-04, WP-05, WP-06 and WP-08. **Also recommended after WP-03**, because the serial I/O owner and gate are safety-critical.

### 14.2 Intermediate states (fail-closed at every step)

| After | Production launches (`jetson.launch.py`, `14_full`) | Motion | `/battery_state` | Mock / regression |
|---|---|---|---|---|
| WP-00B | Unchanged | Unchanged (no hardware used) | Legacy | Baseline recorded incl. known failures |
| WP-01 | Unchanged | Firmware hardened (virtual Nano only) | Legacy | + firmware tests |
| WP-02 | Unchanged | — | Legacy | + harness tests |
| WP-03 | `base_bridge` default `command_mode: navigation`, which **stays inhibited** (no authorization source exists until Phase 4); commissioning mode testable | **Inhibited everywhere** | **Absent** (legacy removed); mock TC-05 and `verify_rung_02.sh` updated to assert no `base_bridge` publisher | + base tests; mock ladder still passes (presence checks) |
| WP-04 | Sensor Nano leaf launch available (not yet in production launches) | Inhibited | Available from `billiebot_platform_sensors` (+ pty mock source) | Bench tests repointed; 425 + new |
| WP-05 | Supervisor available; mission consumes it | Inhibited in production; session-armed only in tests | Supervisor owns thresholds | + SEC/BAT tests |
| WP-06 | Commissioning profiles. Sensor Nano leaf **added to `jetson.launch.py`/`14_full`** so production has its battery owner. Production still motion-inhibited | Session-armed only in commissioning profiles | Present in production and profiles | + profile, contract and config-consistency tests |
| WP-07/08 | No production changes | — | — | Full suite + CI |

At no intermediate state can any launch produce unauthorized motion. Production autonomy remains **intentionally non-functional for motion** until the Phase 4 design. This is documented in WP-03 and WP-08.

### 14.3 Work packages

**WP-00 — Architecture decisions and GitHub reconciliation.** · Effort **S** (Rev 1: XS) · P0
- *Scope:* record AD-01…15, EC-01…03 and OD-01…07 outcomes; labels and milestones (§9); update issue descriptions (#7, #11, #20, #43, #44, #45, #46, #50, #51, #52, #53); create N-01…N-15 and HA-01…HA-06; close #19 as superseded (three-doc PR); record D-2.
- *Deps:* final approval of this plan.
- *Tasks:* tracker edits; one docs PR (DISCREPANCY §2/§4/§5.2, MBSE §5.4, BRINGUP App. B; `COMMISSIONING_PLAN.md` skeleton with the decision log).
- *Files:* the docs named; new `docs/md/COMMISSIONING_PLAN.md`.
- *Regression:* none.
- *Acceptance:* tracker matches §9/§10; decision log merged.
- *HW remaining:* none.
- *Risks:* duplicate issues → search first.

**WP-00B — Initial regression and hardware configuration baseline.** · Effort **S–M** (*new*) · P0
- *Scope:*
  - baseline report: SHA and tree status; dev image digest; `colcon build` results; existing unit tests (counts and failures); mock ladder (`run_all_mock_tests.sh`, verify scripts); firmware toolchain identification; compile of both **unchanged** firmwares (all FQBNs) with hex SHA-256; known pre-existing failures;
  - minimal `scripts/phase_minus1_check.sh` (build + existing tests + firmware compile);
  - basic CI workflow running it;
  - **N-15 hardware baseline** import and records (§16);
  - transcription of the #44 values and the UT-BAT-01/02 and UT-IMU-01/02 outcomes, with provenance (F-35).
- *Deps:* WP-00; owner artifacts (§16); OD-04.
- *Files:* `scripts/phase_minus1_check.sh`, `.github/workflows/ci.yml`, `docs/md/REGRESSION_BASELINE.md`, `hardware/**`, `docs/md/HARDWARE_CONFIGURATION.md`, IMU/battery plan §21 update.
- *Regression:* this **is** the baseline. Known failures are listed, not fixed.
- *Acceptance:* baseline report merged; CI green on the existing suite, or failures recorded as known; KiCad-generated netlist matches §4.3; Gerber equivalence recorded.
- *Risks:* repository size → OD-04 (LFS or sparse deployment).
- *PRs:* (a) regression script + CI + report; (b) hardware records; (c) evidence transcription.

**WP-01 — Motor Nano firmware hardening and reproducible builds.** · Effort **L** (Rev 1: M) · P0 (F-02…F-07, F-09, F-44, F-45, F-46, F-50); P1 (F-08, F-10, F-11)
- *Scope:* N-02 / §8.2. Virtual Motor Nano; commissioning and production builds; `build_firmware.sh` and manifest; README.
- *Deps:* WP-00B; EC-01.
- *Tasks:* (1) Arduino shim + testability refactor with no behaviour change (tests pin current behaviour first); (2) P0 fixes, each with its FW test; (3) build variants and limits; (4) `v` identity + build script + manifests; (5) P1 items; (6) README / BUILD.md.
- *Files:* `firmware/motor_nano/RevB/ROSArduinoBridge/*`, new `firmware/motor_nano/RevB/test/**`, `firmware/BUILD.md`, `firmware/build_firmware.sh`, `firmware/manifest/`.
- *Regression:* FW-01…FW-16; compile matrix; hash reproducibility; `phase_minus1_check.sh` extended.
- *Docs:* RevB README (pin table = HEAD = SD netlist; harness bring-up; command set; builds); RevA README "not for PCB RevA wiring".
- *PRs:* (a) shim + refactor + characterization tests (no behaviour change); (b) F-02/F-04/F-44/F-46/F-50 safety fixes; (c) parser/limits F-05/F-06/F-07/F-45 + build variants; (d) F-03 encoders; (e) identity + build script; (f) P1 + docs.
- *Acceptance:* N-02 criteria.
- *HW remaining:* HA-01/HA-02.
- *Risks:* the refactor changes behaviour → characterization tests before the refactor; diffs reviewed at the gate.

**WP-02 — Automated Motor Nano verification harness.** · Effort **M** · P0 core / P1 metrics
- *Scope:* N-03, run against the virtual Nano (pty) built in WP-01.
- *Deps:* WP-01.
- *Files:* `billiebot_integration_tests/` skeleton, `motor_harness/**`, `virtual_nano/` pty adapter + plant model, `config/motor_harness.yaml` (limits derived from `base_driver.yaml`).
- *Regression:* abort paths, "no motion on launch", refresh ≤ 50 ms, cleanup on SIGINT/SIGTERM, identity refusal, limit consistency against `v`.
- *PRs:* (a) package + pty adapter + link/safety core; (b) subcommands + metrics + report.
- *HW remaining:* HA-02.
- *Risks:* plant-model fidelity → used only for logic, not for performance claims.

**WP-03 — `base_bridge` hardening and motion-gate interfaces.** · Effort **L** (Rev 1: M) · P0
- *Scope:* N-04 + interface definitions (§14.1 adjustment) + gate with a test-double supervisor + legacy battery removal + script updates.
- *Deps:* WP-01/02 (virtual Nano), AD-03/05/06.
- *Files:* `billiebot_interfaces/{msg,srv}/*` + `CMakeLists.txt`; `billiebot_base/billiebot_base/base_bridge.py`; `config/base_driver.yaml`; `launch/base.launch.py`; `package.xml`; `billiebot_base/test/**`; `billiebot_bringup/scripts/verify_rung_02.sh`; `billiebot_tests/scripts/run_all_mock_tests.sh`; `billiebot_tests/test/test_interfaces.py`.
- *Regression:* SEC-01…SEC-14 (with test-double supervisor), kinematics, clamps, wrap, e-stop ≤ 50 ms to the serial stop frame, mock ladder.
- *PRs:* (a) interfaces; (b) legacy battery removal + script updates; (c) serial I/O owner + identity + epochs; (d) commissioning input + gate + graph monitor; (e) e-stop/session semantics + clamps.
- *HW remaining:* HA-02.
- *Risks:* threading races → single-owner design, stress tests.

**WP-04 — Sensor Nano production integration.** · Effort **L** · P0
- *Scope:* AD-02/AD-09; package; pure-move PR first; production bridge improvements (exclusive, reconnect, recency diagnostics, identity); **paired firmware + parser `V` record**; provisional calibration with provenance; URDF `use_imu` args + `imu.xacro` comment; prepared (unused) `ekf_imu.yaml`; pty mock Sensor Nano source.
- *Deps:* WP-03 (contract tooling, interfaces).
- *Files:* new `billiebot_platform_sensors/**`; `billiebot_sensor_tests/{setup.py, package.xml, sensor_nano/*, launch/sensor_nano_*.launch.py, launch_common.py, config/sensor_bench.yaml}`; `firmware/sensor_nano/{sensor_nano.ino, README.md}`; `billiebot_description/{urdf/billiebot.urdf.xacro, urdf/imu.xacro, launch/description.launch.py}`; `billiebot_navigation/config/ekf_imu.yaml`.
- *Regression:* 425 existing tests (count unchanged after the move); new bridge pty tests (CRC, malformed, disconnect/reconnect, stale diagnostics, identity mismatch, old-firmware-without-`V` refusal); firmware compile (static_asserts).
- *PRs:* (a) pure move; (b) bridge improvements; (c) firmware + parser identity (one PR); (d) bench repointing; (e) URDF/EKF prep.
- *HW remaining:* HA-03.
- *Risks:* protocol drift → single PR for firmware + parser; compatibility tests.

**WP-05 — Safety supervisor, runtime authorization and battery safety.** · Effort **L** (Rev 1: M/L) · P0
- *Scope:* N-06 + N-07; mission consumption (#7); retire `BatteryStatus.msg` (#15/D-2); UT-BAT-02B update.
- *Deps:* WP-03, WP-04; EC-02 (`U_meas` parameterized either way).
- *Files:* `billiebot_base/billiebot_base/safety_supervisor.py`, `config/safety.yaml`, tests; `billiebot_mission/billiebot_mission/mission_controller.py`, `config/mission.yaml`; `billiebot_interfaces/msg/BatteryStatus.msg` (delete), `CMakeLists.txt`; `billiebot_sensor_tests/.../battery_threshold_test.py`, launch files; new `billiebot_integration_tests/commissioning_drive/**`.
- *Regression:* SEC-01…14 (real supervisor), BAT-01…12, full prior suite.
- *Docs:* GAP-8 and GAP-3 three-doc updates; MBSE MSN-02, PLT-03/04; IMU/battery plan §18 (BLK-05 resolved).
- *PRs:* (a) supervisor battery state machine; (b) sessions, Arm/Disarm, graph monitor; (c) `commissioning_drive`; (d) mission consumption + #7 closure docs; (e) `BatteryStatus` retirement + #15 docs.
- *HW remaining:* HA-02, HA-03, HA-06.
- *Risks:* over-inhibition → explicit `reasons[]` in `SafetyStatus`.

**WP-06 — Modular commissioning launch architecture and device identity.** · Effort **M** · P0
- *Scope:* N-08 + N-05; profiles; loader; ownership contracts; config-consistency test (§8.13); DDS environment; recorder; whitelist hook; `passive_fusion` flag (optional); Sensor Nano leaf into production launches; #47 and F-32/F-33 P1 fixes (latest gates BB-INT-07/09; recommended here).
- *Deps:* WP-03/04/05.
- *Files:* `billiebot_bringup/{launch/*_commissioning.launch.py, launch/_profile_loader.py, config/commissioning/**, udev/99-billiebot-serial.rules.in, scripts/check_devices.sh, scripts/install_udev_rules.sh, CMakeLists.txt, package.xml, test/**}`, `launch/jetson.launch.py`, `launch/14_full_bringup.launch.py`; `billiebot_audio/launch/audio.launch.py` (speaker toggle); `billiebot_perception/billiebot_perception/{thermal_node.py, oakd_dog_detector.py}`.
- *Regression:* LCH-01…08; CFG-01; prior suite.
- *PRs:* (a) loader + profiles + contracts; (b) identity/udev/`check_devices`; (c) production Sensor Nano leaf; (d) perception P1 fixes.
- *HW remaining:* port measurement (HA-02/03).
- *Risks:* profile drift → the loader restricts to existing leaf launches and parameters.

**WP-07 — Integration verification, distributed communication, diagnostics and visualization.** · Effort **L** · P0 (all procedures; scripts 00–06b) / P1 (scripts 07–15, distributed mock, monitor, dashboard)
- *Scope:* N-09…N-12, N-14 checklist; procedures for every BB-INT incl. 03a.1/03a.2/05b/06b/11T/11G; fault injector; HA issue templates.
- *Deps:* WP-02, WP-06.
- *Files:* `billiebot_integration_tests/{registry.py, analyzers/**, procedures/**, fault_inject/**, resource_monitor/**}`; `billiebot_bringup/foxglove/commissioning.json`; `docker/compose.distributed-mock.yml`; chrony templates; `COMMISSIONING_PLAN.md` procedures; `COMMISSIONING_RESULTS.md` template.
- *Regression:* registry dry runs; PASS-without-artifacts impossible; distributed mock (Q-34/35); layout contract.
- *PRs:* (a) registry + analyzers + procedures 00–06b; (b) procedures 07–15 + fault injection; (c) distributed mock; (d) monitor + dashboard.
- *Risks:* scope creep → registry limited to BB-INT IDs.

**WP-08 — Documentation reconciliation, final software acceptance and baseline freeze.** · Effort **S–M** · P0 (freeze), P1 (remaining docs)
- *Scope:* final doc reconciliation (table below); complete regression run (local + CI + `--target` instructions); §19 checklist evidence; readiness review package; tag procedure (AD-15, tag created by the owner after approval).
- *Deps:* WP-00…07.
- *Acceptance:* §19 mandatory items checked with evidence.

**Documentation updates across WPs:**

| Document | Update | WP |
|---|---|---|
| RevB / RevA READMEs, `firmware/BUILD.md` | Pin table = HEAD = SD; commands; builds; provenance | 01 |
| `firmware/sensor_nano/README.md` | Paths; `V` record | 04 |
| `MEASURE_ME.md` | Remove A4/A5 rewire and ROS sign flipping; battery → Sensor Nano config; ticks/rev marked rotation; stationary vs floor | 04/08 |
| `INSTALLATION_AND_SETUP.md` | Two Nanos, udev template, chrony, NIC pinning, RMW in launch, measured IPs | 06/07 |
| `VERIFICATION.md`, `BRINGUP_LADDER_ANALYSIS.md` | Commissioning profiles; rung-02 battery; App. B GAP-2/8/3 | 00/03/05/06 |
| `BillieBot_System_Design.md` §4.1/§4.2/§5.2 | Two Nanos; USB-powered Nanos; `/imu/data` owner; base control; LiPo monitor; independent motor cutoff | 08 |
| `MBSE_SYSTEM_DECOMPOSITION.md` | MOB-05 value (EC-01); MSN-02; PLT-03 (EC-02 if approved); §5.4 GAPs | 00/05/08 |
| `DISCREPANCY_RESOLUTION_PLAN.md` | GAP-2 superseded; GAP-8 resolved; GAP-3 / D-2 | 00/05 |
| `BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md` §18/§21 | BLK statuses; transcribed results | 00B/05 |
| `HARDWARE_CONFIGURATION.md`, `COMMISSIONING_PLAN.md`, `COMMISSIONING_RESULTS.md`, `REGRESSION_BASELINE.md` | New | 00/00B/07 |

**Effort changes vs Revision 1:** WP-00 XS→S; **WP-00B new S–M**; **WP-01 M→L**; WP-02 M; **WP-03 M→L**; WP-04 L; **WP-05 M/L→L**; WP-06 M; WP-07 L; WP-08 S–M.

---

## 15. Hardware-Independent Verification and CI Strategy

### 15.1 Progressive regression coverage (`scripts/phase_minus1_check.sh`)

| WP | Coverage added |
|---|---|
| WP-00B | Baseline: colcon build; existing unit tests; mock ladder + verify scripts; existing firmware compile (both Nanos, all FQBNs) + hashes; known-failure list |
| WP-01 | Firmware host tests FW-01…16 (actual sources + shim); compile matrix (2 FQBNs × motor commissioning/production + Sensor Nano); hash reproducibility |
| WP-02 | Harness tests against the virtual Nano |
| WP-03 | `base_bridge` tests; SEC-01…14 (test-double supervisor); interface tests |
| WP-04 | Sensor Nano package tests (425 + new); firmware/parser compatibility |
| WP-05 | Supervisor SEC (real) + BAT-01…12; UT-BAT-02B (mock) PASS |
| WP-06 | LCH-01…08 (profile node sets, ownership per §8.9, per-transform TF uniqueness, forbidden subsystems, start ≤ 15 s); CFG-01 (derived-limit consistency); TF structure (xacro per profile) |
| WP-07 | Registry dry runs; fault injection (mock); distributed two-container test; layout contract |
| WP-08 | Complete regression execution; baseline freeze evidence |

### 15.2 Named safety tests (must show actual inhibition on the virtual Nano's recorded IN-pin outputs)

| ID | Scenario | Pass condition |
|---|---|---|
| SEC-01 | Unexpected publisher appears on `/commissioning/motion_command` after arming | Revoke ≤ 0.5 s; IN outputs → 0; no non-zero frame afterwards |
| SEC-02 | Bound publisher replaced by another process (same `source_id`) | GID mismatch → revoke; new messages rejected |
| SEC-03 | Any `/cmd_vel` publisher in commissioning mode | Revoke |
| SEC-04 | `base_bridge` restart while the supervisor is armed | New instance inhibited; supervisor revokes; Arm required |
| SEC-05 | Supervisor restart while a source is active | `base_bridge` revokes; same `session_id` never accepted again |
| SEC-06 | Stale, replayed or delayed commands after re-arm | Rejected (`seq` / session) |
| SEC-07 | Motor Nano removal and reconnect; virtual reset (`uptime_ms` regression) | Revoke; identity re-check; Arm required |
| SEC-08 | `SafetyStatus` loss > 0.3 s | Revoke; resumed status with the same session rejected |
| SEC-09 | Non-zero command queued when e-stop is asserted; Nano unresponsive | Stop frame next; zero non-zero frames after; request → stop frame ≤ 50 ms |
| SEC-10 | Recovery after each fault class | Requires a new Arm + zero command + fresh command |
| SEC-11 | Startup; Arm with non-zero command present | Inhibited; Arm refused |
| SEC-12 | Command gaps of 0.6 s and 6 s | Zero, then resume only after a zero command; revoke at 6 s |
| SEC-13 | Non-finite or over-limit command | Revoke; node survives |
| SEC-14 | Profile mismatch or forbidden profile bypass | Arm refused |

Battery tests BAT-01…BAT-12 and firmware tests FW-01…FW-16 are listed in N-07 and N-02.

### 15.3 CI (AD-14)

GitHub Actions on `ubuntu-latest`:
1. `ros:humble` container, colcon build + tests. Uses a slim CI image **without** depthai/tflite/picamera2; tests that need them are explicitly marked and skipped, with the skip count reported.
2. `arduino-cli` 1.5.1, core `arduino:avr` 1.8.8, pinned libraries → compile matrix + hash check.
3. g++ host firmware tests.
4. Launch, contract and config-consistency tests.
5. *Desirable:* distributed two-container test (docker compose).

**Exception path:** any job that can't run is listed with its reason in `REGRESSION_BASELINE.md` and needs approval.

**Evidence separation:**
- CI and mock give **amd64 software evidence** only.
- `phase_minus1_check.sh --target` on the Jetson (native arm64) and in the Pi container (arm64) at BB-INT-02/08 gives **target build evidence**.
- Physical BB-INT tests give **hardware evidence**.

---

## 16. Hardware Configuration and Owner-Supplied Dependencies

### 16.1 Found locally, outside the repository (to be imported in WP-00B / N-15 after owner confirmation)

| Artifact | Location (relative to repo parent) | Notes |
|---|---|---|
| KiCad 10 project: `.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `.kicad_prl`, `fp-lib-table`, `BillieBot.pretty/` (2 footprints), `3dmodels/Molex` | `to-be-moved-to-git-at-some-point/pcb/motor_interconnect/kicad/` | Owner-declared source of truth; netlist summarized in §4.3 |
| Gerbers + drill (sent and received zips, extracted layers, PTH/NPTH), board renders | `…/manufacturing/RevA/` | Equivalence with `.kicad_pcb` to be checked |
| Fabrication parameters | `…/manufacturing/RevA/README.md` | JLCPCB, 2-layer, 1.6 mm, HASL, qty 5 |
| BOM (DigiKey order + BOM PDFs); cable drawings J1+J2, J3, J4, J5, J6; Molex datasheet | `…/docs/bom/`, `datasheets/Motor PCB-related/` | Cable drawings flagged by the owner as "reference only" |
| Design paper trail | `…/docs/paper_trail/` | **Not authoritative** (owner README) |
| Sensor Nano board images (wiring, soldering, labelled top view) | `reference-only/archives/sensor-nano-pcb/` | Images only; no design files |
| Datasheets (Nano V3 + electrical drawing, JGA25-371, MLX90640, RPLidar, Jetson, Pi 5, OAK-D, SEN0253, ReSpeaker, GeeekPi) | `to-be-moved-to-git-at-some-point/datasheets/` | Reference |
| Master wiring and physical layout schematics, hardware report, build manual (2026-07) | `reference-only/docs/pdf/` | **Historical** (one-Nano era); to be archived, not used as current |

### 16.2 Missing — must be supplied or created by the owner

| # | Item | Needed for | Blocking? |
|---|---|---|---|
| 1 | **L298N module identification** (vendor/variant, photos of both sides) and schematic or datasheet; whether IN1–IN4 have pull-downs | AD-08, HA-01 | Blocks G3 (first powered rotation) unless 03a.2 shows safe states |
| 2 | As-built L298N jumper state (5V-EN removed? ENA/ENB fitted?) — photo | BB-INT-01, F-47 | Blocks G2 |
| 3 | **Independent motor-power cutoff** design and installation (OD-02) | G2 | **Yes** |
| 4 | **Independent per-cell LiPo monitor/alarm** (OD-01) | G5 | **Yes** for battery-powered tests |
| 5 | As-built harness pinouts (J3→IN order, J4→OUT, motor lead polarity, encoder cables): photos or continuity table | N-15, HA-01/02 | Blocks G2 (record) |
| 6 | Installed PCB identity (which of the 5 boards; rework or added parts) | N-15 | No (record) |
| 7 | Sensor Nano as-built wiring + raw divider measurement record (DMM model, readings, date) behind the #44 values | AD-09 provenance | No (provisional allowed); needed for G5 |
| 8 | UT-BAT-01/02 and UT-IMU-01/02 result directories or reports; any post-`3292ff0` motor test record | F-35 | WP-00B transcription (owner-supplied) |
| 9 | Jetson USB port allocation plan (and hub use, if any) | AD-07, BB-INT-02 | Before Phase 0 assembly |
| 10 | Router and network actual configuration (IPs, leases) | F-49, BB-INT-02/10 | No (measured at BB-INT-02) |
| 11 | As-built power distribution (fuse ratings, Pi branch fuse) | #53, BB-INT-01 | Physical (Phase 0) |
| 12 | Test equipment: oscilloscope (≥ 4 channels preferred for TP8–TP11), current-limited bench PSU(s) (05b needs a motor supply **and** a separate divider stimulus), DMM | G2, 05b | **Yes** for G2/05b |
| 13 | Repository placement and deployment rules for hardware files (the "Optimize Repository Deployment" notes) | OD-04, WP-00B | Blocks WP-00B PR (b) |

Complete historical manufacturing-document recovery is **not** a blocker. Items 1–4 and 12 are safety blockers at the gates named.

---

## 17. Deferred Hardware, Mobile and Autonomous Verification

| Item | Why deferred | Phase / test | Pri |
|---|---|---|---|
| All §12 physical tests | Needs hardware | Phases 0–3 (HA-01…06) | P2 |
| Loaded PID response, ±10 % under load, F-51 limit review | Needs floor contact | Phase 4 | P3 |
| Effective wheel radius, separation, UMBmark | Floor | Phase 4 | P3 |
| EKF IMU fusion; AD-12 selection | BB-INT-06b data + floor A/B | Phase 4 | P3 |
| High-duty (> 150) or loaded-current interference characterization | Representative current needs load | Phase 4 | P3 |
| Teleop with deadman under the session model (#51) | Phase 4 entry | Phase 4 | P1 → P3 |
| Navigation-mode authorization (`twist_mux`, Nav2 arbitration, collision monitor); collision-aware retreat (#46) | Autonomy | Phase 4/5 | P3/P4 |
| AVR hardware watchdog evaluation (F-12) | Bootloader compatibility | **Before floor testing** | P3 gate |
| Automatic hardware motor-power interlock (e.g. supervisor-heartbeat relay or remote kill) | Not justified for an attended bench | Consider before unattended or floor operation | P3/P4 |
| Independent LiPo low-voltage cutoff/BMS on the main path; automated compute shutdown (OD-06) | Attended bench uses a monitor + manual procedure | Before unattended operation | P3/P4 |
| Dynamic AVcc measurement; divider redesign | Only if physical evidence requires (AD-09) | — | P4 |
| Patrol, DoA response, near-dog speed (#11), logging/reporting, NoIR/illuminator, speaker, treat | Autonomy / out of scope | Phase 5 | P4 |

**Floor-phase safety prerequisites (G7)** — explicit, even though implementation is deferred:
- production firmware build flashed and Q-01/Q-02 re-verified;
- independent motor cutoff reachable while the robot moves (remote or tethered);
- deadman teleop;
- navigation-mode authorization design approved;
- velocity limits reviewed against drivetrain capability;
- F-12 decision;
- LiPo protection for the operating mode.

**Operation near Billie (Phase 5)** additionally requires #11, #46 and the SYS-PLT-6 acoustic constraints.

---

## 18. Updated Risk Register

L = likelihood, S = severity (H/M/L).

| ID | Description | Cause | Consequence | L | S | Mitigation | Subsystem | Phase | Residual |
|---|---|---|---|---|---|---|---|---|---|
| R-01 | Uncommanded motion at reset or power-up | Undriven IN pins (F-04); no PCB pull-downs (F-47); ENA/ENB high | Wheel spin | M | H | Mandatory cutoff, PSU, suspension; 03a.1/03a.2 before rotation; AD-08 mitigation; firmware safe init | Drive | 0–1 | L |
| R-02 | Full-duty burst on resume | F-02 | Sudden spin | M | H | Firmware fix FW-09/10; harness `r`; procedure | Drive | 1 | L |
| R-03 | Wrong Nano opened | F-15 | Invalid data, mis-command | H | H | AD-07 identity + exclusive + by-path | Platform | 1 | L |
| R-04 | SAFE too late | Calibration, AVcc, ±0.2 V tolerance (F-22, F-23) | Over-discharge | M | H | EC-02 margin; calibration gate; 05/05b; provisional values | Battery | 1–3 | L–M |
| R-05 | Positive-feedback runaway | Polarity mismatch | Saturated motor | L | M | Sign abort; constants; 03a.1 | Drive | 1 | L |
| R-06 | Hidden or unexpected motion source | Nav2, retreat, CLI, accidental node | Motion | M | H | AD-05 runtime protection; profiles | Safety | 1–3 | L |
| R-07 | E-stop latency > 200 ms | Blocking I/O (F-16) | SYS-PLT-5 violation | M | M | Single I/O owner, stop priority; Q-02 | Drive | 1 | L |
| R-08 | Roof closed over a defect | Sequencing | Disassembly | M | M | 11T + 11G | Mechanical | 2–3 | L |
| R-09 | USB instability (4 Jetson USB devices + PWM EMI) | Hub, routing | Resets | M | M | 06b/11 monitoring; ferrites; powered hub | Jetson I/O | 1–2 | M |
| R-10 | Compute brownout on motor transients | Shared bus | Reset | L–M | H | #53; bulk cap; sag at 06b | Power | 1 | M |
| R-11 | Evidence not attributable | No provenance | Invalid results | M | M | `v`, manifests, tag | All | All | L |
| R-12 | Bench/production divergence | Duplicate bridge | False PASS | M | M | WP-04 move with identical tests | Sensor Nano | 1 | L |
| R-13 | Unsynchronized clocks | No chrony | Bad timing data | H | M | chrony + Q-33 | Distributed | 2 | L |
| R-14 | Wrong DDS NIC | Autodetect | No comms | M | M | Pin NIC | Distributed | 2 | L |
| R-15 | Visualization saturates Wi-Fi | Raw topics | Laggy UI | M | L | Whitelist + previews | Viz | 2–3 | L |
| R-16 | Calibration lost or duplicated | Values only in #44 | Wrong constants | H | M | Versioned YAML + provenance | Battery | −1 | L |
| R-17 | Scope creep into autonomy | Backlog pressure | Delay | M | M | P4 labels; registry scope | Program | −1 | L |
| R-18 | `retreat_server` invoked | F-24 | Reverse pulse | L | M | Excluded; P3 redesign | Mission | — | L |
| **R-19** | Serial flood starves watchdog | F-44 | Latched PWM | M | H | WP-01 loop protection; FW-01 | Firmware | 1 | L |
| **R-20** | Watchdog criterion unmet or tested wrongly | F-46 | False assurance | H (now) | H | EC-01; data-loss test with power maintained | Firmware | 1 | L |
| **R-21** | Over-discharge from compute after SAFE | F-52 | Pack damage or fire risk | M | H | LiPo monitor (OD-01); 5-min shutdown procedure; attended ops | Battery | 1–3 | M |
| **R-22** | Per-cell imbalance undetected | Pack-only measurement | Cell over-discharge | M | H | Per-cell monitor | Battery | 1–3 | M |
| **R-23** | AVcc drift under USB load (dynamic AVcc deferred) | AD-09 | Threshold error | M | M | Characterize min/max load; `U_meas` margin; revisit if > 0.1 V | Battery | 1–2 | M |
| **R-24** | Undefined L298N state with Nano unpowered | F-42/F-47 | Motion with Jetson off | M | H | 03a.2; mitigation OD-03; cutoff | Electrical | 0–1 | L (after mitigation) |
| **R-25** | Encoder noise (no pull-ups) | F-47 | Odometry/PID glitches | M | M | Scope TP4–TP7 at 03b; glitch counter; hardware pull-ups if needed | Drive | 1 | M |
| **R-26** | Hardware-record import errors | F-48 | Wrong as-designed baseline | L | M | Gerber equivalence; netlist diff | Config | −1 | L |
| **R-27** | Testability refactor changes firmware behaviour | WP-01 | Regression | M | M | Characterization tests first; review gate | Firmware | −1 | L |
| **R-28** | Production motion intentionally inhibited is mistaken for a defect and bypassed | WP-03 design | Unsafe workaround | L | H | Documentation; tests asserting inhibition; Phase 4 design | Safety | −1–4 | L |
| **R-29** | Session tokens mistaken for security | AD-05 | False confidence | M | M | Documented limitation; malicious actors out of scope | Safety | All | M (accepted) |
| **R-30** | Critical fast-path nuisance trips under stall transients | R-05 design | Interrupted tests | M | L | Fail-safe; characterize at 06b | Battery | 1 | L |
| **R-31** | Commissioning firmware (`o`/`u`) left in place for floor | Variant builds | Unrestricted raw PWM | L | H | `v` reports build; navigation mode requires production build; G7 check | Firmware | 4 | L |

---

## 19. Phase −1 Exit Criteria

**M** = mandatory for G0. **D** = desirable, with the latest physical gate by which it must exist. No hardware-dependent test is marked PASS in Phase −1.

| # | Criterion | M/D | Evidence | Latest gate (if D) |
|---|---|---|---|---|
| 1 | Revised plan formally approved | M | Approval record | — |
| 2 | AD-01…AD-15 dispositions recorded (and EC-01…03, OD-01…07 decided or explicitly deferred) | M | Decision log | — |
| 3 | Issue reconciliation complete (§9) | M | Tracker | — |
| 4 | Software and hardware verification issues separated (N-xx vs HA-xx; #43/#44/#45/#46/#52 splits) | M | Tracker | — |
| 5 | Initial regression baseline established (WP-00B) | M | `REGRESSION_BASELINE.md` | — |
| 6 | Hardware design records imported, or missing evidence listed (N-15, §16) | M | `hardware/`, `HARDWARE_CONFIGURATION.md` | — |
| 7 | All P0 Motor Nano defects addressed (F-02…F-07, F-09, F-44, F-45, F-46, F-50) | M | FW-01…FW-16 | — |
| 8 | Both Nano builds reproducible; pinned toolchain; checksums recorded | M | Build manifests; two-clean-build hash match | — |
| 9 | Firmware identity and protocol compatibility tested (Motor `v`; Sensor `V` + parser) | M | Tests | — |
| 10 | Harness implemented with bounded motion, aborts and safe cleanup | M | Virtual-Nano tests | — |
| 11 | `base_bridge` hardened | M | Tests | — |
| 12 | Production Sensor Nano package | M | Tests (≥ 425 + new) | — |
| 13 | Sole authoritative `/battery_state` ownership | M | Contract tests | — |
| 14 | Battery calibration values versioned with provenance (provisional) | M | Config + source citation | — |
| 15 | Battery safety logic verified hardware-independently (BAT-01…12; UT-BAT-02B PASS) | M | Tests | — |
| 16 | Runtime authorization and command-source protection verified (SEC-01…14) | M | Tests | — |
| 17 | Restart, reconnect, stale-command and re-arm behaviour verified (SEC-04…10) | M | Tests | — |
| 18 | Commissioning profiles implemented and tested | M | LCH tests | — |
| 19 | Interface and publisher-ownership contracts verified (§8.9; per-transform TF) | M | LCH tests | — |
| 20 | All physical commissioning procedures prepared (all BB-INT incl. 03a.1/03a.2/05b/06b/11T/11G) | M | `COMMISSIONING_PLAN.md` | — |
| 21 | Integration scripts implemented and dry-run: 00–06b | M | Registry dry runs | — |
| 21b | Integration scripts 07–15 | D | Dry runs | BB-INT-07 (each script before its test) |
| 22 | Quantitative criteria reconciled (§13). EC-01 and EC-03 decided. EC-02 decided, or explicitly deferred with `U_meas` parameterized at the provisional 0.20 V | M | Register in the plan | — |
| 23 | Hardware-independent regression suite passing | M | `phase_minus1_check.sh` | — |
| 24 | Basic CI passing, or an approved exception | M | CI run ID | — |
| 25 | Safety-critical hardware dependencies and gates documented (§11.3, §16) | M | Plan | — |
| 26 | Architecture and configuration docs updated (docs touched by P0 WPs; System Design two-Nano/power corrections) | M | PRs | — |
| 26b | Remaining docs (#50 MBSE refresh) | D | — | Phase 4 |
| 27 | Reproducible commissioning baseline (tag procedure ready; tag created by the owner after the review) | M | Tag | — |
| D-1 | Distributed two-container mock test | D (strongly recommended under the sequential strategy) | Test | BB-INT-10 |
| D-2 | Resource monitor | D | Tool | BB-INT-11 (manual tools acceptable at 02/08) |
| D-3 | Commissioning Foxglove dashboard | D | Layout + contract | BB-INT-11 |
| D-4 | Passive state-fusion profile | D (optional) | Profile flag | BB-INT-14 (optional) |
| D-5 | P1 perception fixes (#47, F-32, F-33) | D | Tests | BB-INT-07 / 09 |
| D-6 | URDF `imu_link` + mount args (F-30) | D | Tests | BB-INT-06 |
| D-7 | chrony and NIC pinning (F-37, F-28) | D | Config | BB-INT-10 |
| D-8 | Deadman teleop (#51) | D | — | Phase 4 entry |

A deferred desirable item delivered during physical commissioning produces a new baseline (`commissioning-v0.1.N`) and a regression run.

**Baseline freeze (AD-15).** After the readiness review, you create the annotated tag `commissioning-v0.1.0` on the reviewed commit. Its message lists:
- git SHA;
- Motor Nano commissioning and production hex SHA-256 + FQBN + core/library versions;
- Sensor Nano hex SHA-256;
- configuration file hashes (`base_driver.yaml`, `safety.yaml`, `sensor_nano.yaml`, profiles);
- calibration status (provisional);
- CI run ID;
- known deviations and open EC/OD items.

**Re-baselines:**
- `v0.1.N`: fixes or calibration updates found in physical commissioning, each with regression + CI + a re-run of the affected BB-INT tests.
- `v0.2.0`: architectural change.

---

## 20. Remaining Decisions and Open Questions

Only items that the provided dispositions don't resolve are listed.

| ID | Decision | Recommendation | Why it needs you |
|---|---|---|---|
| **EC-01** | Meet the < 500 ms watchdog criterion by setting `AUTO_STOP_INTERVAL` to **400 ms** with `>=`, and update MOB-05's stated value (500 → 400; the requirement "within 500 ms" is unchanged) | Approve | Changes a documented L2 parameter (a tightening) |
| **EC-02** | Battery trip margin: `V_trip` = 10.5 V + `U_meas`; `V_crit_trip` = 9.9 V + `U_meas`; provisional `U_meas` 0.20 V (10.70 / 10.10 V) until BB-INT-05. Clarify PLT-03 as "actual pack voltage" | Approve | Changes the implemented threshold relative to the PLT-03 literal; doesn't relax SYS-PLT-2 |
| **EC-03** | ±10 % velocity tracking (Design stage 0) applies to 10–46 cpl on suspended wheels with ≥ 2 s averaging; < 10 cpl characterization only; loaded verification in Phase 4 | Approve | Clarifies an existing criterion's operating range |
| **OD-01** | Independent per-cell LiPo monitor/alarm (and later BMS or low-voltage cutoff) | Procure before G5 | Purchase and hardware |
| **OD-02** | Independent motor-power cutoff: switch, contactor or latching E-stop on the P5 branch; location and rating | Operator-reachable latching switch on the motor branch, before G2 | Hardware |
| **OD-03** | Motor-input mitigation if 03a.2 fails: input pull-downs vs default-disabled EN (never D13) | Decide on 03a.2 data | Hardware change |
| **OD-04** | Hardware files: `hardware/` in this repo (Git LFS for zips/3D/STEP, excluded from robot deployment via sparse checkout) vs a separate repository | `hardware/` + LFS + sparse deployment | Repository policy (your "Optimize Repository Deployment" notes) |
| **OD-05** | Commissioning motion limits (Q-28…Q-30) | Approve as proposed | Proposed engineering limits |
| **OD-06** | Manual controlled-shutdown procedure (within 5 min of LOW/CRITICAL) in Phases 0–3; automation deferred | Approve | Operational procedure |
| **OD-07** | Test equipment (≥ 4-channel scope; two current-limited supplies for 05b) | Confirm availability | Equipment |

**Disagreements and qualifications with the review** (none block approval; all are visible):
- *R-06 9.1:* I did not change the requirement. The implementation change (EC-01) is the minimal resolution. The previously documented "unplug USB" watchdog test is technically invalid for this power topology, and is replaced.
- *R-02:* graph monitoring plus session tokens can't detect a publisher that never appears in the graph (a malicious participant). This is accepted as out of scope and documented (R-29).
- *R-05:* the critical fast path can cause nuisance trips under motor-load sag. This is accepted as fail-safe and will be characterized.
- *R-08:* CI needs a slim image. The full dev image (depthai/tflite) would make CI slow or brittle; hardware-SDK tests are explicitly skipped in CI and run in the dev image locally.
- *R-07:* passive fusion yields state but no location without localization; documented rather than worked around.

---

## 21. Recommended Next Actions

1. **Final engineering review** of this Revision 2.
2. **Your decisions:** EC-01, EC-02, EC-03, OD-04 and OD-05 (needed during Phase −1). OD-01, OD-02 and OD-07 can be decided now but are needed only before G2/G5. OD-03 waits for BB-INT-03a.2 data.
3. **Approve the plan** and save it as `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`. It can be committed through the WP-00 docs PR.
4. **Authorize WP-00 only.** Instructions:
   - apply §9 issue updates;
   - create N-01…N-15 and HA-01…HA-06 from §10;
   - create labels and milestones;
   - one docs PR (GAP-2 supersession via the three-doc rule; D-2 decision; `COMMISSIONING_PLAN.md` skeleton with the decision log).
   - No code changes.
5. **In parallel (your activity, not implementation):** gather §16.2 items 1–13, especially the L298N module identification, harness pinout photos, and the raw evidence for #44 and UT-BAT/UT-IMU.
6. After WP-00 review → **authorize WP-00B** (baseline, CI, hardware records, evidence transcription).
7. Then authorize WP-01 … WP-08 **one at a time**, each with its own implementation instructions, `phase_minus1_check.sh` + CI green, and the independent review gates (after WP-01, WP-03 recommended, WP-04, WP-05, WP-06, WP-08).
8. After WP-08: readiness review against §19 → you tag `commissioning-v0.1.0` → Phase 0 (BB-INT-00, 01) under the gates in §11.3.

**Recommendation:** WP-00 is ready to authorize once this revision is approved. It changes only the tracker and documentation, and it records the decisions every later package depends on.

---

*End of Revision 2.0. Appendix R1 (the superseded Revision 1 audit) follows unchanged.*

---

> **Appendix R1 — Revision 1 audit (superseded; preserved unchanged for traceability).** Everything below this line is the original Revision 1 text exactly as reviewed.

# BillieBot — Phase −1 Software & Integration Readiness Audit

**Audit date:** 2026-11-26 · **Repository:** `sean-mackenzie/billie-bot-claude` · **Branch:** `main` · **Commit:** `3292ff070f7f43ae5a4e8363a47b3cd5f0357415` ("fixed firmware code issues to match PCB and wiring on actual BillieBot", 2026-11-25) · **Working tree:** clean · **Auditor posture:** read-only (no source, config, doc, issue, branch, tag, flash or hardware actions were taken).

> **Context.** BillieBot is about to be physically assembled for the first time. Subsystems have been bench-tested in isolation, but have not yet run together on the assembled vehicle with the production software. This report establishes what must be done in software, firmware, configuration, documentation and test tooling before assembly (Phase −1). It is meant to be reviewed and approved before coding agents implement anything. The question it answers: **what exactly has to be finished, in what order, and with what evidence, before BillieBot is assembled and integrated?**

---

## 1. Executive Summary

**Readiness verdict: not ready for integrated commissioning. Mechanical assembly can start now.** The parts are better than the whole. The Sensor Nano firmware and its bridge, the audio stack and the OAK-D detector are high-quality, well-tested components. The production *integration* layer is what's missing: there is no safety chain, no motion authorization, no way to tell the two Nanos apart, and no modular launch path. The ROS-side drive path also has defects that make an integrated test unsafe or meaningless as the code stands today.

**What is already in good shape (verified in code):**
- **Motor Nano RevB firmware at HEAD (`3292ff0`) already contains corrections** to the motor channel mapping, motor polarity and left-encoder polarity. I checked them against the bench results you supplied (§9.1 of the prompt), and they produce exactly the desired contract (arg1 = left, arg2 = right, positive = forward, forward = positive counts). **They have not been re-verified on hardware**: the repo holds no evidence of a post-fix test, and the RevB README still documents the old, contradictory pin map.
- The Sensor Nano firmware (`firmware/sensor_nano/sensor_nano.ino`) is production-grade. It has CRC-16 framing, transaction-checked BNO055 reads, bounded I²C recovery and no calibration constants embedded in firmware.
- The GAP-5/6/4/11/14/16/20 fixes are present in code: the EKF is the sole `odom→base_link` owner, there is a single EKF, Nav2 uses `/odometry/filtered`, the OAK-D fails loud, the watchdog is 500 ms, mock `/scan` exists and the lidar uses its by-id path.

**Most significant blockers (P0), with what each would make unsafe or invalid:**

| # | Blocker | Consequence if not fixed |
|---|---|---|
| 1 | **Firmware: stale PID output survives a watchdog stop** (`diff_controller.h:112-121`). If the wheels didn't move while commanded (VMOT off, stall), the next `m` command resumes at the saturated duty (up to 255). | Full-duty burst at the next command after motor power is switched on during BB-INT-03. **Unsafe.** |
| 2 | **Firmware: motor IN pins are undriven (high-Z) from reset through the whole bootloader interval and `setup()`.** They are first driven LOW in the first `loop()` iteration, and only because of an implicit unsigned wrap in the auto-stop test. Every host port open triggers a DTR auto-reset. ENA/ENB are jumpered permanently high. | Whether the motors twitch on reset, DTR auto-reset or power-up depends on the L298N input circuitry, which hasn't been measured. Firmware can't cover the bootloader window; only pull-downs or a motor-rail switch can. **Unsafe until measured or mitigated.** |
| 3 | **Firmware: serial parser buffer overflow** (`argv1/argv2[16]`, index unbounded). | A malformed line from a typed or scripted test corrupts RAM on the motor controller. **Unsafe.** |
| 4 | **`base_bridge` reads a now-unconnected pin as battery voltage.** It polls Motor Nano A0, which RevB lists as *free*, and publishes `/battery_state` at 1 Hz. | Floating-pin garbage feeds the SAFE input and competes with the Sensor Nano. **Invalid and unsafe.** |
| 5 | **Battery chain fails open.** The mission starts with an assumed 12.6 V, has no staleness check, NaN never trips it, and the comparison at exactly 10.5 V is a strict `<` (BLK-05, **confirmed FAIL by UT-BAT-02B, 2026-08-14**). The production calibration is the nominal 6.0 / 5.0 V. | With the characterized divider (5.7012) and AVcc (4.573 V), the nominal constants read **15 % high**, so SAFE would trip at a true **≈ 9.13 V**. That is below the 9.9 V critical cutoff. **Unsafe.** |
| 6 | **SAFE mode does not stop anything.** `mission_controller` has no path to the base. E-stop state is private to `base_bridge` (#7), and `base_bridge` accepts any `/cmd_vel` with no velocity clamp and no motion-authorization gate. | Every required behaviour in prompt §14 (startup inhibit, stale-battery inhibit, unauthorized-source prevention, etc.) is currently unmet. **Unsafe.** |
| 7 | **The two Nanos can't be told apart.** Both are CH340 chips with no serial number, so both get the same by-id path `usb-1a86_USB_Serial-if00-port0` (`base_driver.yaml:4`). Neither bridge opens its port exclusively or checks firmware identity. | The motor driver can open the Sensor Nano or vice versa; two processes can share one tty. **Invalid, and potentially unsafe.** |
| 8 | **Launch architecture is a cumulative ladder.** `jetson.launch.py` always pulls in Nav2 → AMCL → **lidar** (roof hardware) plus all mission action servers (including `retreat_server`, which writes `/cmd_vel` directly). No profile can start "bottom platform only, motion restricted". There is no Sensor Nano rung. | BB-INT-03…11 can't be run with production drivers without ad-hoc commands. Autonomous command sources would be live. **Impossible or invalid.** |
| 9 | **No firmware provenance or identity.** No build manifest, no hex checksum, no version query (#45). | BB-INT results can't be tied to a specific firmware image. **Invalid evidence.** |

**Recommended strategy:**
1. Approve the decisions in §14 first.
2. Land small, independently reviewable PRs in this order: firmware hardening + provenance → motor test harness → `base_bridge` hardening → Sensor Nano production package → safety supervisor / motion gate → commissioning launch profiles + device identity → integration verification suite → docs/config freeze + tag `commissioning-v0.1.0`.
3. Change the physical sequence in three ways:
   - Split BB-INT-03 into **03a** (encoders and identity, motor power OFF), **03b** (first spin on a *current-limited bench PSU*, through the harness) and **03c** (ROS path).
   - Add **BB-INT-06b** (motor-induced magnetometer and battery-sense interference).
   - Add a **roof-closure gate** (BB-INT-11G) and a **roof-off top-platform dry fit** (BB-INT-11T) before the roof goes on.
4. Exclude Nav2, mission action servers, NoIR, speaker and cognition from every commissioning profile.

**Selective P0 count:** 9 blocker themes (above). About 25 further items are P1, and the physical calibration and characterization backlog is P2. Autonomy issues (#8, #9, #10, #11, #13, #17, #18) are **P4** and must not be pulled into Phase −1.

---

## 2. Audit Scope and Source Baseline

| Item | Value |
|---|---|
| Branch / SHA | `main` / `3292ff070f7f43ae5a4e8363a47b3cd5f0357415` (84 commits) |
| Most recent relevant commits | `3292ff0` RevB motor pin + left-encoder polarity fix (2026-11-25); `60b416d` deleted signal-catalog CSVs; `8bab531`/`d3224f0` PR #54 RevB pin reassignment; `f36ed64` firmware moved to `firmware/`, `reference_my_bot/` deleted |
| Issue tracker | **Accessible** via `gh api` (`gh issue view` printed nothing in this environment; REST worked). 24 open issues with comments, 6 closed issues, and 24 merged PRs (titles and history) reviewed. Milestones: Phase A–D (#1–#4). |
| Files reviewed in full | All Motor Nano RevB sources + README; RevA diff; Sensor Nano `.ino` + README; `base_bridge.py`, `base_driver.yaml`, `base.launch.py`; all `billiebot_bringup` launch files, udev, scripts, `cyclonedds.xml`, `lidar.yaml`; `mission_controller.py`, `retreat_server.py`, `approach_dog_server.py`, `dispense_treat_server.py`, `mission.yaml`, `mission.launch.py`, interfaces (`srv/*`, `MissionStatus`, `BatteryStatus`); `thermal_node.py`, `oakd_dog_detector.py` (pipeline + detect), `dog_locator.py`, `perception.yaml`; `audio_classifier.py` (header/params), `audio.yaml`, `audio.launch.py`; `sensor_nano_bridge.py`, `launch_common.py`, relevant `sensor_bench.yaml` sections, `battery_threshold_test.py` header, test registry, contract-test list; URDF top-level + `imu.xacro` + `robot_core.xacro` joints; `ekf.yaml`, Nav2 velocity/behaviour sections; Dockerfile, devcontainer, mock test script, `test_interfaces.py` |
| Docs reviewed | `MEASURE_ME.md` (full); `DISCREPANCY_RESOLUTION_PLAN.md` §1–3; `BillieBot_Sensor_Bench_Test_Results.md` (summary, DoA, NoIR, follow-ups); `BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md` (outline, §18.3, §20.3, §21); `BillieBot_System_Design.md` (requirements, §4.1–4.2); `MBSE_SYSTEM_DECOMPOSITION.md` (MOB/NAV/PER/MSN/IFC/PLT rows); `INSTALLATION_AND_SETUP.md` (network, device, DDS sections); `VERIFICATION.md` (outline, TC list); `BRINGUP_LADDER_ANALYSIS.md` (outline); signal-catalog reviews (outline + findings via issues) |
| Prior evidence on disk (untracked) | `billiebot_ws/build/*/pytest.xml`: sensor_tests **425/425 pass** (2026-08-20), audio **61/61** (2026-08-20), perception **10/10** (2026-08-12). **All of these predate** `f36ed64`, `d3224f0` and `3292ff0`. No base, mission or bringup unit tests exist. |
| Toolchain present (inspected, not used) | `arduino-cli 1.5.1`, `arduino:avr 1.8.8`, Adafruit BNO055 1.6.4 / BMP280 3.0.0 / BusIO 1.17.4 / Unified Sensor 1.1.15. **I did not compile firmware**, to keep the audit strictly read-only. Compilation is an exit criterion. |

**Limitations:**
- **No KiCad/PCB/netlist files are in the repository.** The motor interconnect PCB can only be inferred from the RevB README and your bench observations. I could not check pull-downs on IN1–IN4, D12/D13 routing to ENA/ENB, or connector pinouts.
- The signal-catalog CSVs were deleted (`60b416d`), but the review documents still cite them.
- The characterized divider and AVcc values (46.73 kΩ / 9.94 kΩ / 5.7012 / 4.573 V) **exist only in issue #44**, nowhere in the repo.
- **No UT-IMU-01/02 or UT-BAT-01/02 result records are in the repo.** The only recorded Sensor Nano result is UT-BAT-02B (§18.3, FAIL). UT-BAT-02's success is asserted only in issue #44's text.
- No GitHub Actions or CI exist.
- The network values (`192.168.42.1/.100/.101`) are **configured or documented values**, not measurements. `192.168.42.1` (the router) appears only in the prompt.

---

## 3. Current As-Implemented Architecture

### 3.1 Intended vs as-implemented allocation

```mermaid
flowchart LR
  subgraph Jetson["Jetson Orin Nano (native ROS 2 Humble)"]
    BB[base_bridge<br/>/cmd_vel→'m L R'<br/>publishes /odom /joint_states<br/>/battery_state ⚠ legacy A0]
    EKF[ekf_filter_node<br/>odom only]
    NAV[Nav2 + AMCL + map_server]
    LID[rplidar_node]
    OAK[oakd_dog_detector]
    LOC[dog_locator]
    MIS[mission_controller<br/>+ approach/retreat/speak/treat servers]
    SNB[(sensor_nano_bridge<br/>BENCH PACKAGE ONLY)]
  end
  subgraph Pi["Raspberry Pi 5 (Docker)"]
    THM[thermal_node]
    NIR[noir_cam_node ⚠ out of scope]
    AUD[audio_classifier + speaker_node ⚠]
    COG[state_fusion, dog_logger, daily_report, report_server]
  end
  MN[[Motor Nano RevB<br/>57600, ROSArduinoBridge]]
  SN[[Sensor Nano<br/>115200, CRC records]]
  BB -->|USB by-id 1a86 - ambiguous| MN
  SNB -.->|not launched in production| SN
  LID -->|USB CP2102 by-id| RPL[[RPLidar A1 - ROOF]]
  OAK -->|USB3| OAKD[[OAK-D Lite]]
  THM -->|I2C bus1 0x33 - board.I2C default| MLX[[MLX90640]]
  AUD -->|USB| XVF[[XVF3800 - ROOF]]
  Jetson <-->|CycloneDDS unicast peers .100 / .101| Pi
```

| Aspect | Intended (prompt §4) | As implemented | Discrepancy |
|---|---|---|---|
| Motor Nano | Jetson USB | `base_bridge`, port `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` | by-id isn't unique with two CH340s (F-15) |
| Sensor Nano | Jetson USB; production | Bridge exists **only** in `billiebot_sensor_tests`; no production rung (#43) | Not integrated |
| Battery measurement | Sensor Nano A0 | Production publisher = `base_bridge` via Motor Nano A0 (**unconnected in RevB**) | Wrong owner, floating input (F-13) |
| IMU / barometer | Sensor Nano I²C → `/imu/data` | Bench-only; URDF `use_imu` default false; EKF `imu0` commented out | Not integrated |
| OAK-D | Jetson USB3 | `07_oakd`; production detector, no preview by default | OK |
| RPLidar | Jetson USB, **roof** | Pulled in transitively by every Jetson launch above rung 03 | Can't run bottom platform without the lidar (F-27) |
| MLX90640 | Pi I²C | `09_thermal`; `i2c_bus/i2c_address` ignored (#47) | Minor |
| XVF3800 | Pi USB, **roof** | `11_audio` (+ `speaker_node`) | Speaker out of scope but launched |
| NoIR | Excluded | Always launched by `pi.launch.py` / `14_full_bringup` | Must be excluded by profile |
| Docs | Two-Nano | System Design §4.1 / BDD-02 still single Nano carrying BNO055 + ADC (#50) | Stale |
| Power for Nanos | — | Sensor Nano README: USB-powered from Jetson; Design §4.2: GS2678 buck → "Arduino VIN(5V pin)" | **Contradiction**; changes AVcc and therefore battery calibration (F-23) |

### 3.2 Current launch inclusion graph

```mermaid
flowchart TD
  J[jetson.launch.py] --> R06[06_nav2] & R07[07_oakd] & R08[08_dog_locator] & R13[13_mission]
  F14[14_full_bringup] --> R06 & R07 & R08 & R09[09_thermal] & R10[10_noir] & R11[11_audio] & R12[12_cognition] & R13
  P[pi.launch.py] --> R09 & R10 & R11 & R12
  R06 --> R05[05_amcl] --> R01[01_lidar] & R03[03_ekf] & LOCZ[localization: map_server+amcl]
  R06 --> NAVL[navigation: controller, planner, behavior(spin/backup), bt_navigator]
  R03 --> R02[02_base] --> DESC[description: robot_state_publisher] & BASE[base_bridge]
  R13 --> MC[mission_controller] & AD[approach_dog_server] & RT[retreat_server ⚠ /cmd_vel] & SP[speak_server] & DT[dispense_treat]
  R11 --> AC[audio_classifier] & SPK[speaker_node]
```

### 3.3 Motion command paths (every route by which software can turn a wheel)

| # | Path | Production? | Gate today |
|---|---|---|---|
| M1 | Any `/cmd_vel` publisher → `base_bridge.cmd_callback` → `m L R` @30 Hz | Yes | `_estopped` flag; 0.5 s timeout. **No clamp, no authorization, no arbitration** |
| M2 | Nav2 `controller_server` → `/cmd_vel` (on any `navigate_to_pose` goal from anyone on the domain: Foxglove, RViz, `approach_dog_server`) | Yes (rung 06) | None beyond M1 |
| M3 | Nav2 `behavior_server` spin/backup → `/cmd_vel` | Yes | None beyond M1 |
| M4 | `retreat_server` `/retreat` action → raw reverse `Twist` on `/cmd_vel` (#46) | Yes (rung 13) | None beyond M1 |
| M5 | `ros2 topic pub /cmd_vel …` (documented in `MEASURE_ME.md:62`) | Operator | None beyond M1 |
| M6 | Direct serial `o` (raw PWM ±255, bypasses PID), `m`, `x` (analogWrite any pin), `w`/`c` (digital/pinMode any pin), `p` (blocks loop ≈1 s) | Firmware | Only the 500 ms firmware watchdog (and `p` suspends it) |
| M7 | Electrical: reset, DTR auto-reset, power sequencing with ENA/ENB jumpered high | Hardware | Unknown, unmeasured (F-04, F-42) |
| Stop paths | `/e_stop` service (`base_bridge`) → `m 0 0`; `base_bridge` timeout → `m 0 0`; firmware `AUTO_STOP_INTERVAL` 500 ms; `destroy_node()` → `m 0 0`; **physical motor-power switch (must be provided — no software substitute)** | | |

### 3.4 Firmware serial interfaces

| Link | Baud / framing | Direction | Identity | Reset behaviour |
|---|---|---|---|---|
| Motor Nano | 57600, ASCII, CR-terminated, single-letter commands, `OK` / values replies, no CRC | Request/response | None (only `b` → `57600`) | DTR reset on open; `base_bridge` sends `r` immediately (lost in bootloader); no settle |
| Sensor Nano | 115200, `TYPE,seq,t_us,…*CRC16\n`, unprompted stream | Device → host only | Implicit (record grammar + CRC) | Bridge waits 2.5 s, flushes |

---

## 4. Subsystem Readiness Assessment

Evidence classes: **SA** static analysis · **UT** unit test · **MK** mock system · **CP** component-level physical · **IS** installed-subsystem physical · **CS** complete-system physical.

| Subsystem | Firmware | Production SW | Mock verification | Component HW verification | Installed verification | Identified blockers | Next steps |
|---|---|---|---|---|---|---|---|
| Motor Nano + PCB + L298N + motors | RevB with HEAD fix; hazards F-02/F-04/F-06; no identity or provenance | `base_bridge`: no clamp, legacy battery, silent comm failure | MK: `MockSerial` (no DTR, watchdog or polarity modelling) | **CP (pre-fix only):** direction and encoder table showing the mismatch; post-fix untested | None | F-01…F-09, F-13…F-17, #45, #46 | WP-01, WP-02, WP-03; BB-INT-03a/b/c |
| Sensor Nano + divider + SEN0253 | Production-grade; no identity record; AVcc-dependent | Bench-only bridge (#43); diagnostics don't detect loss; no reconnect | UT: 425 sensor_tests (protocol, CRC, metrics) as of 2026-08-20 | CP: UT-BAT-02B FAIL (recorded); UT-BAT-02 "success" and the divider/AVcc characterization are **only in #44's text**; UT-IMU-01/02 results not recorded in repo | None | F-23, F-34, F-35, BLK-05/09/13/14/15 | WP-04, WP-05; BB-INT-04/05/06/06b |
| Battery safety chain | n/a | Fails open; `<`; no stale/NaN handling; SAFE has no effect on motion | UT-BAT-02B (software) FAIL at 10.5000 V | See above | None | F-20, F-21, F-22, F-23, #44 | WP-05 |
| IMU / EKF | — | EKF odometry-only; URDF lacks `imu_link` by default | Bench `ekf_imu_bench.yaml` | UT-IMU-01/02 claimed complete in #19/#43, no report in repo | None | BLK-12/13/14/15, F-30 | WP-04 (software); P2 characterization |
| OAK-D Lite | n/a | Production detector OK; blocking `get()`; `/dog/found` duplicated | MK + UT (10) | UT-OAK-01 **PASS**, UT-OAK-02 **QUALIFIED PASS**, DT-OAK-01 smoke only | None | F-33, #14, #20 | Profile-scoped preview; BB-INT-07 |
| MLX90640 | n/a | Ignores I²C params; init failure silent | MK | UT-THM-01 **PASS** (3.932 Hz), UT-THM-02 characterization, **DT-THM-01 FAIL** (7.84 % baseline FP) | None | #47, F-32 | WP-06 (fail-loud); BB-INT-09 |
| RPLidar A1 | n/a | `rplidar_ros` via by-id CP2102 "0001" | MK (`mock_scan` 10 Hz) | None recorded in the bench report | None | Roof-mounted; cable routing | BB-INT-11T / 12 |
| XVF3800 | n/a | Mature; power policy enforced | UT 61 pass | **UT-AUD-01 FAIL** (clipping), DT-AUD-01 smoke, DT-AUD-02 deferred | None | Clipping; speaker in launch | Profile excludes speaker; BB-INT-13 |
| Distributed DDS | n/a | Static peers; interface autodetect; no time sync | MK (single container with `.100`) | Jetson↔Pi exchanged topics in the past (per docs); not as an acceptance test | None | F-28, F-37 | WP-07 two-container test; BB-INT-10 |
| Motion safety / authorization | Watchdog only | None | None | GAP-14 watchdog bench-measured (TC-29, RevA-era image) | None | F-21, F-24, F-25, F-26, #7, #46 | WP-05, WP-06 |
| Launch / config | — | Cumulative ladder; no profiles | Mock ladder runs | — | — | F-27, F-29 | WP-06 |
| Operator visualization | — | Two bench Foxglove layouts only | — | #35 bench previews verified in container only | — | No commissioning layout | WP-07 |

---

## 5. Technical Findings

Severity: **S1** safety / invalidates commissioning · **S2** major functional or integration · **S3** minor / quality · **D** documentation. "Verified" means confirmed by reading the code at `3292ff0`. "Hardware-dependent" means the conclusion needs physical measurement.

### 5.1 Motor Nano drive interface — interpretation of the bench observations

**Firmware under test (pre-`3292ff0`, i.e. `d3224f0`):** `LEFT_FWD=D10, LEFT_BACK=D11, RIGHT_FWD=D3, RIGHT_BACK=D9`. Left encoder ISR `left_enc_pos += …`. `o`/`m` call `setMotorSpeeds(arg1, arg2)` = `(left, right)` (`ROSArduinoBridge.ino:218-219, 227`). `e` prints `left right` (`:199-202`).

| Stimulus | Pins driven (pre-fix) | Observed | Deduction |
|---|---|---|---|
| `o 100 0` | D10 = 100 | Right wheel **backward** | D10 drives the physical **right** motor, in the backward sense |
| `o -100 0` | D11 = 100 | Right wheel forward | D11 = right forward |
| `o 0 100` | D3 = 100 | Left wheel forward | D3 = left forward |
| `o 0 -100` | D9 = 100 | Left wheel backward | D9 = left backward |
| Left wheel turned forward by hand | — | `-1969 0` | Encoder **channel** correct (field 1 = left); **polarity inverted** |
| Right wheel turned forward by hand | — | `0 1970` | Right channel and polarity correct |

**Conclusions (verified by SA against your observations; the post-fix behaviour still needs hardware confirmation):**
- **Motor channel assignment was swapped.** The left motor is on L298N channel A (D3/D9 → IN1/IN2 → OUT1/OUT2); the right motor is on channel B (D10/D11 → IN3/IN4 → OUT3/OUT4).
- **Motor polarity:** the right motor's forward direction is IN4 (D11), not IN3. The observations can't tell "channel swap plus polarity" apart from any other D-pin→IN-pin routing. Only the *behavioural* mapping is established; the IN-pin labels in the HEAD comments are inferred.
- **HEAD `3292ff0` implements exactly the required mapping:** `motor_driver.h:6-12` → `RIGHT_FWD 11, RIGHT_BACK 10, LEFT_FWD 3, LEFT_BACK 9`, and `encoder_driver.ino:42` → `left_enc_pos -= …`. Applying the observation table to HEAD gives: arg1 → left, arg2 → right, positive = forward, forward rotation = positive counts on both wheels. **The desired interface contract is met in source.**
- **Where encoder polarity correction belongs: firmware (as done), not ROS.** The PID closes inside the Nano on raw counts (`diff_controller.h:74-75`). With the old firmware the left loop had **positive feedback**: a positive `m` drove the left motor backward from the left loop's point of view, the counts went negative, error grew, and output saturated at ±255. ROS sign parameters cannot fix that. Firmware is preferable to a harness rewire (A/B swap) because the PCB is fixed, and the correction is versioned and reviewable. **Recommended refinement:** replace the bare `-=` with named constants (`LEFT_ENC_DIR -1`, `RIGHT_ENC_DIR +1`, `LEFT/RIGHT_MOTOR_INVERT`) in one header, with a comment citing the bench test, so a future rewire is a single obvious edit.
- **ROS sign parameters (`base_driver.yaml:20-23`, all +1.0) are now a source of ambiguity.** With HEAD firmware they must all stay +1. `MEASURE_ME.md:53-63` still tells operators to flip them. Flipping a motor sign without the matching encoder sign gives command/odometry disagreement; flipping both re-defines "forward" behind the firmware's back. **Recommendation:** treat firmware as the sole owner of polarity. Keep the parameters only for odometry, reject `motor_sign != encoder_sign` at startup, and document that values ≠ +1 are diagnostics-only.
- **Host and firmware command semantics agree:** `base_bridge` sends `m {left_cpl} {right_cpl}` (`base_bridge.py:282-285`). No host change is needed for the mapping fix.
- **Hint, not measurement:** ≈1970 counts for a "manual forward rotation" matches the `MEASURE_ME` alternative of 1974.7 ticks/rev if exactly one wheel revolution was made. `encoder_ticks_per_rev: 2000.0` should be replaced by a marked-rotation measurement (stationary, BB-INT-03a).

### 5.2 Findings register

| ID | Sev | Finding | Evidence | Hardware-dependent? |
|---|---|---|---|---|
| **F-01** | D/S2 | HEAD firmware fix is not reflected in the RevB README. The pin table still says right = channel A on D3/D9 and left = channel B on D10/D11 (`README.md:18-31`), and advises fixing encoder direction "in the wiring" (`:110-115`). There is no record that the fix was re-tested. | `git show 3292ff0`; README | Re-verification is |
| **F-02** | **S1** | **Stale PID output persists across a watchdog stop.** The auto-stop sets `moving=0` but doesn't reset the PID (`ROSArduinoBridge.ino:344-347`). `updatePID()` resets only if `PrevInput != 0` (`diff_controller.h:119`). If the wheels didn't move while commanded (VMOT off, stall, held wheel), `output` stays saturated and the next `m` resumes from it (`output += p->output`, `:88`). A host `m 0 0` or `r` clears it (`:212-216`, `:204-207`), so the production `base_bridge` usually masks it, but manual and harness use do not. **Fix:** call `resetPID()` in the auto-stop branch on the stop transition, and reset unconditionally in the `!moving` branch when `output != 0`. | SA | The burst magnitude needs physical confirmation |
| **F-03** | S2 | **Non-atomic 32-bit encoder reads and resets.** `readEncoder()` returns `volatile long` without disabling interrupts (`encoder_driver.ino:56-59, 62-70`). On the 8-bit AVR a PCINT can tear the read, producing ±256-count glitches in both the PID and odometry. **Fix:** `ATOMIC_BLOCK(ATOMIC_RESTORESTATE)` in read and reset. | SA | No |
| **F-04** | **S1** | **Undefined motor-pin state during reset, bootloader and `setup()`.** `setup()` never drives D3/D9/D10/D11 (`:249-289`). They are high-Z inputs from reset, through the bootloader (entered on every DTR auto-reset, i.e. every host port open; typically ≈0.5–2 s depending on the bootloader variant) and through `setup()`. The first drive (LOW, via `analogWrite(pin,0)` in `setMotorSpeeds(0,0)`) happens in the **first `loop()` iteration**. That works only because `millis() − lastMotorCommand` (`unsigned long − long`, with `lastMotorCommand = 500`, `:118, :344`) wraps to a huge value while `millis() < 500`, so the auto-stop condition is true at boot. That's an implicit, fragile dependency. ENA/ENB are jumpered high (`README:74-83`), so the L298N's behaviour with floating IN pins decides whether the motors move. The same applies whenever the Nano is unpowered while VMOT is live (F-42). **Fix (firmware, P0):** `pinMode(OUTPUT)` + `digitalWrite(LOW)` on all four IN pins as the first statements in `setup()`, and make the boot-time zeroing explicit rather than wrap-dependent. **This cannot cover the bootloader window.** **Hardware (AD-08):** 10 kΩ pull-downs on IN1–IN4 and/or a motor-rail switch are the only full mitigation. | SA; no PCB files | **Yes**: scope the IN pins and observe the wheels across reset, DTR open and power sequencing |
| **F-05** | S2 | **Unaudited inherited command surface.** `x` (analogWrite any pin), `w`/`c` (digitalWrite/pinMode any pin), `a`, `d`, and `p` all remain. `p <pin>` makes the pin an OUTPUT, pulses it, sets it INPUT, then blocks in `pulseIn()` for up to ≈1 s (`sensors.h:11-33`). That **suspends the PID and the watchdog check** and leaves the pin floating. `u` with fewer than 4 fields uses uninitialized `pid_args`, more than 4 overflows the stack array, and `Ko=0` divides by zero (`:230-240`, `diff_controller.h:85`). **Fix:** a production build flag that compiles out `a b c d p w x s t` (keep `e r m o u` plus a new `v`); validate `u` (exactly 4 fields, `Ko>0`, bounded). | SA | No |
| **F-06** | **S1** | **Parser buffer overflow.** `argv1[16]`/`argv2[16]` are written with an unbounded `index` (`:319-332`), so an argument longer than 15 characters overwrites adjacent globals. Extra spaces beyond `arg==2` are also silently merged. **Fix:** bound `index < sizeof(argv)-1` and discard over-long lines with an `ERR` reply. | SA | No |
| **F-07** | S3 | Range handling. `atoi()` returns a 16-bit int: counts-per-loop beyond ±32767 wrap and reverse direction. `o` accepts ±255 with no cap. Neither host nor firmware bounds `m` targets. **Fix:** firmware `MAX_CPL` clamp (reply `ERR` on violation) plus a host clamp (F-14). | SA | No |
| **F-08** | S3 | PID rate is 1000/33 = **30.30 Hz**, not 30 (`:107-110`), so all commanded speeds are about 1.0 % high relative to `pid_rate_hz: 30.0`. The `nextPID += 33` catch-up runs back-to-back PIDs after loop stalls (e.g. `p`). `millis()` wrap at 49.7 days isn't handled for `nextPID`. **Fix:** host `pid_rate_hz: 30.303`, or micros-based scheduling with resync. | SA | The rate needs measuring (#45) |
| **F-09** | S2 | **No firmware identity or provenance.** No version command, no build manifest (FQBN, core, git SHA), no hex SHA-256, no flash log. RevA is described as the "known-good fallback" (`README:14`), but RevA's pin map no longer matches the RevB PCB wiring, so flashing it would be wrong. The existing `b` → `57600` is usable as an interim identity probe. | SA; #45 | Recording what's on the board is |
| **F-10** | S3 | Vestigial D12/D13 "enables": `digitalWrite(HIGH)` on inputs enables pull-ups (`motor_driver.ino:59-62`); D13 is the LED/bootloader-blink pin. Harmless *if* the PCB doesn't route D12/D13 to ENA/ENB while the jumpers are fitted. That **can't be verified without PCB files**. | SA | **Yes** |
| **F-11** | S3 | Compile hygiene: `runCommand()` is declared `int` and never returns; `cmd = NULL`; `strtok_r(...) != '\0'` compares a pointer to a char. Clean up so the build is warning-free with `--warnings all`, matching the Sensor Nano's standard. | SA | No |
| **F-12** | S3 | No AVR hardware watchdog: a hung MCU (e.g. an ISR storm from a noisy encoder line) latches the last PWM. Enabling the WDT needs a WDT-safe bootloader (the old Nano bootloader can boot-loop). **Defer (P2/P4)**; rely on the physical motor-power switch. | SA | Yes |
| **F-13** | **S1** | **Legacy battery path reads an unconnected pin.** `base_bridge` polls `a 0` at 1 Hz and publishes `/battery_state` (`base_bridge.py:157, 196-200, 313-344`). RevB lists A0 as **free** (`README:136`). The conversion also hard-codes 5.0 V (`:321`), maps low voltage to `HEALTH_COLD` (`:339`) and fabricates per-cell voltages (`:331`). | SA | No |
| **F-14** | **S1** | **No velocity validation in `base_bridge`.** No clamp on `v`/`ω`/wheel rate. NaN or Inf makes `int(round())` raise inside the timer, which kills the node; the 500 ms watchdog then stops the motors (fail-safe by accident). Any publisher can command full PWM. | `base_bridge.py:268-285` | No |
| **F-15** | **S1** | **Two-Nano identity collision.** Both Nanos map to `usb-1a86_USB_Serial-if00-port0` (`base_driver.yaml:4`). The udev and installation docs assume "exactly one of each chip" (`99-billiebot.rules:9-18`, `INSTALLATION_AND_SETUP.md:675`). `check_devices.sh:95-101` checks one Nano. Neither bridge passes `exclusive=True` (`base_bridge.py:212`, `sensor_nano_bridge.py:204`), so two processes can open one tty (e.g. a bench script alongside production). | SA | Measuring the actual by-path paths is |
| **F-16** | S2 | **Silent serial failure and executor blocking in `base_bridge`.** If `read_encoders()` returns `None`, `update()` returns with no log, no diagnostic and no odometry (`:402-404`). Serial reads block the single-threaded executor for up to 10×50 ms (encoders) plus 5×50 ms (battery). That can delay `/e_stop` service handling, and **SYS-PLT-5 / MOB-07 (≤ 200 ms)** is then at risk when the Nano is unresponsive. | SA | Latency needs measuring |
| **F-17** | S2 | **E-stop semantics are incomplete.** State isn't published (#7), isn't persisted across restart, and has no authentication. Release (`:304-308`) immediately lets any *continuously* publishing source resume motion. There's no "re-arm requires a zero command / operator action". | SA | No |
| **F-18** | S3 | `/odom` covariances are all zero, and the EKF fuses absolute x/y/yaw from wheel odometry, non-differentially (`ekf.yaml:17-24`). Floor-phase tuning item. | SA | Floor (P3) |
| **F-19** | S2 | `base_bridge` sends `r` right after opening the port, without waiting for the DTR auto-reset/bootloader. The reset is lost or ignored, and nothing waits for or verifies the boot. The mock doesn't model DTR. The two bridges are asymmetric (the Sensor Nano bridge waits 2.5 s). | `base_bridge.py:207-214, 242-249` | No |
| **F-20** | **S1** | **Mission battery logic fails open.** Initial `_battery_voltage = 12.6` (`mission_controller.py:65`); no staleness, NaN or validity handling (`:109-110`); strict `<` at `:147` (**BLK-05, UT-BAT-02B FAIL 2026-08-14**). Four independent threshold implementations disagree: `base_bridge` (`<=` for health), `sensor_nano_bridge` (declared but unused), `mission_controller` (`<`), BT `BatteryGuard` (`<`, unused, `battery_guard_node.cpp:30`). | SA + UT-BAT-02B | No |
| **F-21** | **S1** | **SAFE doesn't inhibit motion.** `mission_controller` publishes a mode label only. `EStop` is imported but never used; there are no outputs to the base. `/set_mode` can leave SAFE unconditionally and unauthenticated (`:123-139`). | SA | No |
| **F-22** | **S1** | **Nominal battery calibration is non-conservative.** If the #44 characterization holds for the installed path (divider 5.7012, AVcc 4.573 V), the production defaults (ratio 6.0, ref 5.0: `base_driver.yaml:37`, `sensor_bench.yaml:210-211`, `launch_common.py:64-68`, bridge defaults `:69-70`) compute V = 1.151 × V_true. **SAFE (10.5 V reading) would occur at V_true ≈ 9.13 V (3.04 V/cell), below the 9.9 V critical cutoff.** The characterized values exist only in issue #44. | Arithmetic from #44 values | Re-measure on the installed power path |
| **F-23** | S2 | **AVcc depends on how the Nano is powered.** The bench measured 4.573 V, consistent with USB VBUS minus the Nano's input Schottky diode. Design §4.2:307 feeds "Arduino VIN(5V pin)" from the GS2678 buck. If the installed Sensor Nano is buck-fed (~5.0 V), the reading drops by about 8.5 % (conservative). The reverse case is non-conservative. Jetson USB VBUS also sags with load. **Mitigation options:** firmware measures AVcc against the internal 1.1 V bandgap and reports it in the `B` record (protocol change); per-installation calibration; or a hardware change to the internal 1.1 V reference with a re-scaled divider (AD-09). | SA + design doc | **Yes** |
| **F-24** | S2 | **`retreat_server` is unsafe and probably broken.** It writes `/cmd_vel` directly, open-loop and time-based (#46). It also `await`s `asyncio.sleep()` inside an rclpy executor coroutine (`retreat_server.py:68, 78-80`). rclpy's executor isn't an asyncio loop, so this is expected to raise `RuntimeError: no running event loop` after the **first** reverse `Twist`, leaving a ~0.5 s reverse pulse until `base_bridge` times out. `create_rate(10)` is created and never used (`:47`). **Needs a mock/unit test to confirm.** Either way, exclude it from commissioning. | SA | No |
| **F-25** | S2 | **`/cmd_vel` has no arbitration or single-writer contract.** Nav2 controller, Nav2 behaviors, `retreat_server` and CLI/teleop all write the same topic (`twist_mux`, `velocity_smoother`, `collision_monitor`: 0 matches). | `git grep` | No |
| **F-26** | S2 | **Every Jetson launch exposes autonomous motion sources.** `navigate_to_pose` (Nav2) plus `/approach_dog` and `/retreat` are reachable by anyone on the DDS domain, including a Foxglove "2D goal". `approach_dog_server` ignores its own `max_speed` (declared at `:26/29`, never used). That makes #11's premise ("only approach_dog's goals cap speed") inaccurate. It also computes the approach pose along map −x and reports success without checking the Nav2 result. | SA | No |
| **F-27** | **S1** | **The launch ladder can't express commissioning configurations.** `05_amcl` includes `01_lidar` (roof hardware) and `03_ekf → 02_base`. `jetson.launch.py` always includes `06_nav2` (needs a map and lidar), `08_dog_locator` and `13_mission`. `pi.launch.py` always includes NoIR, speaker and cognition. There's no Sensor Nano rung, no per-subsystem enable flags, and `description.launch.py` isn't driven by hardware presence (lidar and mic frames are always present; `use_imu=false`). | Launch files | No |
| **F-28** | S2 | **CycloneDDS configuration.** `NetworkInterface autodetermine="true"` (`cyclonedds.xml:11`) on a Jetson with several interfaces (wlan/eth/`l4tbr0`/`docker0`) can bind the wrong NIC. The peer list has only the Jetson and Pi, so a host laptop using raw DDS (teleop, `ros2` CLI) won't be discovered. `RMW_IMPLEMENTATION` isn't set by any launch (`INSTALLATION` App. D). `14_full_bringup` doesn't set `CYCLONEDDS_URI`. `MaxAutoParticipantIndex 32` vs about 20–25 Jetson processes in the full stack leaves thin margin. | Config | Interface names need measuring |
| **F-29** | S2 | **Verification scripts check existence, not behaviour.** `verify_rung_*.sh` use `ros2 topic info` (rung 01 only loosely checks `hz`). No publisher counts, no rates, no QoS. `verify_rung_02.sh` and `run_all_mock_tests.sh` TC-05 **require** `/battery_state` from `base_bridge`, which would enforce the defect in F-13. | Scripts | No |
| **F-30** | S2 | **URDF/TF for the IMU.** `use_imu` defaults false (`billiebot.urdf.xacro:11`), so production has no `imu_link` while the Sensor Nano bridge stamps `/imu/data` with `imu_link`. Sensor mounts are placeholders (#52). Stale A4/A5 comments remain (`:63-64`, `imu.xacro:6`). | SA | Mount measurement is |
| **F-31** | S3 | `dog_locator` transforms only into `map` (`:21, :50-52`) and logs TF failures at DEBUG (`:66`). With no AMCL on the bench it publishes nothing, silently. `08_dog_locator.launch.py` doesn't load `perception.yaml` (the defaults happen to match). | SA | No |
| **F-32** | S2 | Thermal and NoIR init failures leave the nodes alive and silent (`thermal_node.py:63-68`, `noir_cam_node.py:115-121`), unlike the OAK-D's fail-loud GAP-11 fix. Thermal ignores `i2c_bus`/`i2c_address` (#47). The MLX90640 I²C bus clock is owned by the Pi kernel config (`dtparam`), and nothing records it. | SA | The bus clock is |
| **F-33** | S2 | **OAK-D robustness.** `real_detect()` calls the blocking `self._det_queue.get()` in a timer (`oakd_dog_detector.py:223`), so a device stall wedges the executor. Detections are stamped with host publish time, not device capture time. The DepthAI spatial-coordinate axis convention vs the REP-103 optical frame `oakd_link_optical` should be verified (affects height sign only for 2-D use). `model_path` is hard-coded to `/home/sean/...` (vs `/var/lib/billiebot/models` for YAMNet). | SA | The axis convention is |
| **F-34** | S2 | **Sensor Nano bridge production gaps.** Link diagnostic level is `OK` once `records_ok > 0` **cumulatively** (`sensor_nano_bridge.py:453-455`), so it stays OK after the link dies. The reader thread retries forever on a dead port and never reopens it (`:241-254`). No battery staleness output. The node imports bench modules (`battery_metrics`, `imu_metrics`) and is installed only by `billiebot_sensor_tests`. | SA | No |
| **F-35** | S2 | **Evidence gaps.** The divider and AVcc characterization and the UT-BAT-01/02 and UT-IMU-01/02 outcomes aren't recorded in the repo (only in issue text). The sensor bench report omits the Sensor Nano campaign. NoIR was not evaluated, UT-AUD-01 FAILed (clipping), DT-THM-01 FAILed (baseline false positives). | Docs, issues | — |
| **F-36** | S2 | **No CI and stale test evidence.** The last pytest runs predate the firmware move and the RevB changes. `billiebot_base`, `billiebot_mission` and `billiebot_bringup` have **no** unit or launch tests. No firmware compile check. | build/ | No |
| **F-37** | S2 | **No time synchronization** between Jetson and Pi is configured or documented. Cross-host stamps (thermal, audio, TF lookups in `state_fusion`) assume synchronized clocks. | `INSTALLATION` grep | Measuring clock offset is |
| **F-38** | S3 | `speaker_node` (out of scope) is always launched with `aplay -D plughw:0,0`. Without the I²S DAC, card 0 may be another device, such as the XVF3800. | `speaker_node.py:107` | Yes |
| **F-39** | D | **Stale documents** (update plan in §10.3): `MEASURE_ME.md` (A4/A5 rewire, ROS sign flipping, Motor-Nano battery), `base_driver.yaml` comments, `imu.xacro`, RevB README, Sensor Nano README (stale compile path, says "not yet revised"), `billiebot_sensor_tests/README.md` (firmware link), System Design §4.1 / BDD-02 / §5.2 (#50), `INSTALLATION_AND_SETUP.md:668-675` (one-Nano by-id), #45 (cites the deleted `reference_my_bot/`), #19 comment (cites the old firmware path), signal-catalog reviews (cite deleted CSVs). | — | No |
| **F-40** | S2 | **PCB design data is absent from the repo.** The only electrical interface definition for the Motor PCB is the README pin table, which is now stale (F-01). | — | — |
| **F-41** | S3 | Thermal blob detector: the empty-baseline false-positive rate is 7.84 % (DT-THM-01). Event semantics: `/thermal/blob` publishes only when warm pixels ≥ `min_blob_area`, so an absent blob in a negative interval is **not** an acquisition failure. | Bench report | — |
| **F-42** | **S1** (HW) | **Power sequencing.** The Motor Nano is powered from Jetson USB, while L298N VMOT comes from the battery bus. Whenever the Jetson is off, booting, or the Nano is resetting, the IN pins are undriven and ENA/ENB are high. Requires a **physical motor-rail switch** and a procedure of "VMOT on only after `base_bridge` reports healthy" until F-04 and the pull-downs (AD-08) are verified. | Design §4.2 + SA | **Yes** |
| **F-43** | S3 | No teleoperation with deadman (#51). The `MEASURE_ME` CLI command at 1 Hz produces stop/start motion against the 500 ms watchdog. Not needed on the bench if the harness exists (F-02-safe), but needed before Phase 4. | #51 | — |

---

## 6. GitHub Issue Disposition Matrix

All 24 open issues, verified against the live tracker and current code. "Comm. phase" uses the proposed commissioning labels (§6.2), **not** the existing Phase A–D labels. P-levels follow §22 of the prompt.

| # | Title (short) | Status | Actual implementation status | Technical validity | Req IDs | BB-INT | Comm. phase | Pri | HW dep | Recommended action | Deps | Proposed closure criteria |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7 | GAP-8 mission never learns of e-stop | Open | Unchanged: `_estopped` never set (`mission_controller.py:64,144`) | Valid; **understated**: SAFE also doesn't inhibit motion (F-21) | MSN-02, SYS-PLT-5, MOB-06 | 03c, 11, 14, 15 | pre-hardware | **P0** | No | **Resolve before Phase 0** (WP-05). Update the description to cover SAFE→motion inhibition and e-stop state publication | N-06 (supervisor) | Unit/launch test: e-stop engage → `MissionStatus.estopped=true` within 1 tick (≤ 0.5 s) and `motion_authorized=false`; release doesn't resume motion without re-arm. Physical latency confirmed at BB-INT-15. Three-doc GAP update |
| 8 | GAP-7 no Nav2 goal dispatch | Open | Unchanged (client unused) | Valid | MSN-05, NAV-14, SYS-NAV-4/6 | — | autonomy | P4 | Floor | **Defer to autonomous mission development**. Add a note: commissioning profiles must not launch it | D-5, D-6 | As in DISCREPANCY §GAP-7 |
| 9 | GAP-10 no patrol executor | Open | Unchanged | Valid | MSN-06/14 | — | autonomy | P4 | Floor | **Defer**; D-3 decision | #8 | As in sheet |
| 10 | GAP-15 DoA → INVESTIGATE | Open | Unchanged (log line) | Valid; DT-AUD-02 DoA accuracy is **deferred** | MSN-04, SYS-FND-2 | — | autonomy | P4 | Floor | **Defer** | #8, DT-AUD-02 | As in sheet |
| 11 | GAP-13 near-dog speed limit | Open | Unchanged; also `approach_dog_server.max_speed` is **unused** (F-26) | Partially inaccurate premise | NAV-12, SYS-NAV-5 | — | autonomy | P4 | Floor | **Update description** (approach cap absent; retreat bypass #46), then defer | #46, #8 | Speed-filter test in sim, then floor |
| 13 | GAP-9 logger gaps | Open | Unchanged | Valid | STL-12/13/14, RPT-02 | — | autonomy | P4 | No | **Defer** (Phase C) | #20 | As in sheet |
| 14 | GAP-12 `/dog/found` two publishers | Open | Unchanged (`oakd_dog_detector.py:64`, `dog_locator.py:35`) | Valid | PER-04 | 07 (indirect) | autonomy | P4 | No | **Retain; mitigate in commissioning** by excluding `dog_locator` from bench profiles (no map). Fix later | — | Publisher-count contract test = 1 |
| 15 | GAP-3 `BatteryStatus.msg` unused | Open | Unchanged | Valid | IFC-06 | 05 | pre-hardware | P1 | No | **Require an architecture decision** (AD-06): recommend deleting it and adding `SafetyStatus.msg` | AD-06 | Message removed or adopted; `test_interfaces.py` updated; three-doc GAP update |
| 17 | GAP-17 Speak naming | Open | Unchanged | Valid | AUD-06 | — | deferred | P4 | No | **Defer** (speaker out of scope) | — | As in sheet |
| 18 | GAP-1 BT vs Python SM | Open | Unchanged; only 3 of ~16 BT leaves exist | Valid | SYS-EXT-2 | — | autonomy | P4 | No | **Require an architecture decision** (D-1) before Phase 5; not commissioning | — | Decision recorded; orphaned assets removed or labelled |
| 19 | GAP-2 IMU blocked by A4/A5 | Open | **Superseded:** two-Nano architecture; Motor Nano A4/A5 now hold the left encoder (RevB README:138-141) | Obsolete premise | NAV-06 | 06 | pre-hardware | P1 | — | **Close as superseded by #43**, using the GAP three-doc rule (mark GAP-2 "Superseded" in DISCREPANCY §2/sheet, MBSE §5.4, BRINGUP App. B in the same PR) | #43 | Superseded status recorded in all three docs |
| 20 | GAP-18 `/oak/rgb/preview` | Open | Code done (gated `publish_preview`, default off) | Valid as a decision | SYS-PLT-4 | 07, dashboard | pre-hardware | P1 | No | **Update description**: enable a *compressed* preview in **commissioning profiles only** (via `bench_preview_node` pattern); production default unchanged pending decision; D-4 belongs to #49 | WP-07 | Commissioning profile publishes ≤ 1 Mbit/s preview; production default documented |
| 35 | Raw vs viz bandwidth | Open | OAK-D done; NoIR/thermal/audio pending | Valid | SYS-PLT-4 | 07, 09, dashboard | bench | P2 | Partly | **Retain**; mark NoIR migration deferred (out of scope); take the thermal decision in WP-07 | — | Live Foxglove link measured during BB-INT-11 at < 5 Mbit/s total |
| 43 | Sensor Nano bench-only | Open | Unchanged | Valid, central | NAV-06, SYS-PLT-2 | 04, 05, 06, 06b | pre-hardware (SW) / bench (HW) | **P0** (SW) / P2 (HW) | Split | **Split into software and hardware verification tasks**: SW = production package, rung/profile, identity, diagnostics, URDF `imu_link`; HW = BLK-13/14/15 characterization | N-08, AD-02 | SW: package builds, contract tests (single publishers), mock-serial integration test pass. HW: BB-INT-04/05/06/06b PASS |
| 44 | `/battery_state` two publishers | Open | Unchanged (F-13, F-22) | Valid; **add** AVcc power-path dependence (F-23) and the fact that values live only in the issue | SYS-PLT-2, PLT-03/04, IFC-06 | 05, 11, 15 | pre-hardware (SW) / bench (cal) | **P0** | Split | **Split**: SW (sole owner, semantics, remove legacy path, contract test) before Phase 0; calibration on the installed power path at BB-INT-05 | AD-03, AD-09, #43 | Single publisher in every profile (contract test); calibration constants in a versioned config with provenance; BB-INT-05 divider error ≤ 2 % and threshold-region error ≤ 0.20 V (existing UT-BAT-01 gates) |
| 45 | Motor Nano provenance | Open | Partially addressed: deployable source now in `firmware/motor_nano/RevB` (`reference_my_bot/` deleted); no build or flash record, no identity | Description paths obsolete | MOB-02/03/05, SYS-PLT-5 | 00, 03 | pre-hardware (SW) / bench (meas.) | **P0** (SW) | Split | **Update description** and **split**: SW = build manifest, hex SHA-256, `v` identity, warning-free build; HW = measured PID rate, PWM carrier, watchdog timing, D13 reset behaviour at BB-INT-03 | N-05 | Build reproducible from tag; flashed hash recorded; `v` reply matches manifest; scope measurements recorded |
| 46 | `retreat_server` direct `/cmd_vel` | Open | Unchanged; plus likely `asyncio.sleep` runtime defect (F-24) | Valid | NAV-12, SYS-PLT-5 | 03c, 11, 14 | pre-hardware (exclusion) / floor (fix) | **P0** (exclusion) / P3 | No | **Split**: P0 = exclude from commissioning profiles plus a single-writer `/cmd_vel` contract test; P3 = architectural fix (Nav2 BackUp or arbitration) | AD-05 | No commissioning profile launches it (launch test); later Nav2-routed retreat with obstacle check |
| 47 | thermal ignores I²C params | Open | Unchanged | Valid | PER-03 | 09 | pre-hardware | P1 | No | **Resolve before Phase 0** (honour params with `busio.I2C`/`I2C(bus)` and address; fail loud) | — | Unit test: params passed to the driver; init failure exits non-zero |
| 48 | `/bench/noir/diagnostics` collision | Open | Unchanged | Valid, latent | — | — | deferred | P4 | No | **Defer** (NoIR out of scope) | — | As in issue |
| 49 | `/noir/image` no consumer | Open | Unchanged | Valid | PER-06, SYS-PER-5 | — | deferred | P4 | No | **Require an architecture decision** (D-4/PROP-07). Commissioning profiles exclude NoIR | — | Decision recorded |
| 50 | Architecture docs stale | Open | Unchanged | Valid | — | — | pre-hardware (partial) | P1 | No | **Split**: P1 = correct the two-Nano model, `/imu/data` owner, base-control description, power-tree contradiction (WP-08); bulk MBSE/IBD refresh P4 | — | Design §4.1/§5.2 and MBSE BDD reflect two Nanos; no false attributions |
| 51 | No teleop | Open | Unchanged (Dockerfile installs `teleop_twist_keyboard` only) | Valid | SYS-PLT-4, PLT-05 | (03c via harness) | floor | P1 | No | **Retain**; required before Phase 4. The bench uses the harness and the ROS-path test node instead | AD-05 | Deadman teleop at ≥ 10 Hz refresh; release → zero in ≤ 200 ms (proposed) |
| 52 | Physical calibration backlog | Open | Unchanged | Valid | NAV-01, SYS-NAV-2 | 03a, 06, 07, 09, 12, 13 | bench (stationary) / floor | P2 / P3 | Yes | **Split**: stationary (mount TFs, IMU mount, ticks/rev by marked rotation, signs) vs floor (loaded radius, separation, UMBmark) | WP-06 URDF args | Measured values with method recorded; floor items closed in Phase 4 |
| 53 | As-built power verification | Open | Unchanged | Valid; also must settle the Nano power source (F-23) | SYS-PLT-3, PLT-08 | 01 | bench | P2 | Yes | **Retain pending hardware verification**; prepare the inspection checklist now (P1 doc). **Must complete before roof closure** | N-14 | As-built diagram + photos; PASS or deviation per branch |

**Closed issues reviewed as evidence:**
- PR #3, GAP-14 (it had no separate issue): the watchdog is 500 ms in RevB (`:117`). TC-29 bench evidence predates the RevB image, so it must be re-verified.
- #4/#5/#6 GAP-5/6/4: `publish_tf: false`, single EKF, `/odometry/filtered`. All confirmed.
- #12 GAP-11: `sys.exit(1)` paths confirmed.
- #16 GAP-16: `mock_scan` confirmed.
- #24 GAP-20: lidar by-id confirmed. Unique only while there is a single CP2102.

### 6.1 Missing coverage in the tracker

No issue exists for:
- BLK-05 (the strict `<`) as a standalone defect.
- The Motor Nano firmware hazards F-02 to F-07.
- Two-Nano USB identity (BLK-09 appears only as #43 item 3).
- Motion authorization and the commissioning safety architecture.
- Commissioning launch profiles.
- The integration test suite.
- The motor test harness.
- Time sync and DDS interface pinning.
- Resource monitoring and soak testing.
- The commissioning dashboard.
- Deployment reproducibility and CI.
- The roof-closure gate.

See §7.

### 6.2 Labels and milestones

- **Adopt** six orthogonal labels:
  - `commissioning:pre-hardware`, `commissioning:bench`, `commissioning:floor`, `commissioning:autonomy`.
  - `commissioning:blocker`: an orthogonal flag that, combined with a phase label, means "gates that phase".
  - `commissioning:deferred`: explicitly *outside* commissioning scope, e.g. NoIR and speaker, which are neither floor nor autonomy work.
- **Keep** `phase-a…d`, `gap`, `severity:*`, `decision-needed` and `hardware-blocked` unchanged. They describe the DISCREPANCY plan, which is a different axis.
- **Milestones.** GitHub allows **one milestone per issue**, and the GAP issues already carry Phase A–D milestones. Re-milestoning them would destroy that information. Therefore:
  - Create **"Phase −1 — Software & Integration Readiness"** and **"Integrated Robot — Bench Acceptance"** milestones for **new** issues (§7).
  - Track pre-existing GAP issues by `commissioning:*` labels only.
  - For the non-GAP issues #43–#53, which have no milestone, assign the commissioning milestone that matches their software or hardware half after splitting.
- The GAP three-doc rule applies to #7, #15, #19 and #20 when they're closed or superseded. Check the issue↔GAP number offset (e.g. GAP-8 = #7).

---

## 7. Proposed New GitHub Issues (drafts — not submitted)

These are written to be pasted into GitHub after review. Each states the evidence class needed for closure. None of these is a GAP from `DISCREPANCY_RESOLUTION_PLAN.md`, so the GAP three-doc rule does not apply. Each references the related GAP issue instead.

#### N-01 — Integrated robot commissioning master plan (Phase −1 → Phase 3)
**Labels:** `commissioning:pre-hardware`, `documentation` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** Yes (closes at BB-INT-15)
**Problem.** No single tracking artifact defines the commissioning sequence, gates, profiles and evidence rules. Component bench tests exist, but nothing integrates them.
**Scope.** Tracking issue with:
- A checklist of WP-00…WP-08 and BB-INT-00…15 (including the 03a/b/c, 06b, 11T and 11G additions).
- Links to N-02…N-14 and to the split halves of #43, #44, #45, #46, #52 and #53.
- A gate table with mandatory and desirable criteria (report §15).

Add `docs/md/COMMISSIONING_PLAN.md` as the authoritative procedure index. Results go to a separate `COMMISSIONING_RESULTS.md`.
**Out of scope.** Autonomy work (#8–#11, #13, #18).
**Acceptance.** The plan is merged. Every BB-INT test has a procedure, a profile, a script (or explicit manual step) and acceptance criteria. Gate reviews are recorded. No hardware test is marked PASS without recorded artifacts.

#### N-02 — Motor Nano RevB firmware hardening for commissioning
**Labels:** `bug`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 (items 1–3, 7, 8), P1 (rest) · **HW for closure:** Yes (BB-INT-03a/b)
**Problem.** Static analysis of `firmware/motor_nano/RevB` at `3292ff0` finds hazards that matter during first energization:
- Stale PID output survives the watchdog stop (F-02).
- IN1–IN4 are undriven through reset, bootloader and `setup()` (F-04).
- Parser buffer overflow (F-06).
- Plus non-atomic encoder reads (F-03), a loop-blocking `p` and unrestricted `x/w/c` commands (F-05), unvalidated `u` and divide-by-zero (F-05), 16-bit `atoi` wrap (F-07), and an undocumented polarity fix (F-01).

**Affected.** `ROSArduinoBridge.ino`, `diff_controller.h`, `encoder_driver.ino`, `motor_driver.h/.ino`, `commands.h`, `firmware/motor_nano/RevB/README.md`.
**Requirements.** MOB-02/03/05, SYS-PLT-5. **BB-INT.** 03a, 03b, 03c.
**Scope.**
1. Drive IN pins LOW first thing in `setup()`, and make boot zeroing explicit (not reliant on the `millis()` unsigned wrap).
2. `resetPID()` on watchdog stop, plus an unconditional reset when stopped with non-zero output.
3. Bounded argument buffers; `ERR` reply on overflow or unknown argument count.
4. `ATOMIC_BLOCK` for encoder reads and resets.
5. `PRODUCTION_COMMAND_SET` build flag compiling out `a b c d p w x s t`.
6. `u` validation; `Ko>0`.
7. `MAX_CPL` and `MAX_RAW_PWM` limits with an `ERR` reply.
8. `v` command → `BILLIEBOT_MOTOR_NANO,RevB,<FW_VERSION>,<GIT_SHA>` (SHA injected by the build script).
9. Polarity expressed as named constants (`LEFT_ENC_DIR` etc.).
10. A README pin table and bring-up procedure matching HEAD.
11. Warning-free `--warnings all` build.

**Out of scope.** PID gain changes (no physical response data yet); hardware WDT (F-12); PWM frequency changes.
**Dependencies.** AD-04, AD-08 (hardware pull-downs decision).
**Acceptance.**
- Both FQBNs (`atmega328`, `atmega328old`) compile with zero warnings.
- A host-side unit-test suite of the parser (compiled with g++ against a stubbed Arduino API, or an equivalent Python model) covers overflow, unknown commands, `u` edge cases and range limits.
- **Hardware (BB-INT-03a/b):** scope shows IN1–IN4 LOW within ≤ 5 ms of the application starting. The IN-pin state **during the bootloader window** is recorded, and decides AD-08. No wheel motion across 20 reset/DTR cycles with VMOT on (current-limited PSU). After a VMOT-off saturation then a watchdog stop, the next `m 2 2` produces no PWM > `2×steady-state`.

#### N-03 — Automated Motor Nano verification harness (direct serial, interlocked)
**Labels:** `enhancement`, `commissioning:pre-hardware` · **Milestone:** Phase −1 · **Priority:** P0 (core) / P1 (metrics, plots) · **HW for closure:** Yes (BB-INT-03b)
**Problem.** No tooling exists for motor verification. The documented procedures are hand-typed serial commands or a 1 Hz `ros2 topic pub` that fights the 500 ms watchdog (#51).
**Scope.** `billiebot_integration_tests/motor_harness` (CLI, no ROS dependency for the direct mode). Subcommands:
- `identify`: open with DTR settle, `v`/`b` identity, refuse on mismatch or Sensor-Nano-like stream.
- `encoders`: read-only, with a marked-rotation ticks/rev helper.
- `pwm`: open-loop, one wheel, bounded duty.
- `step`: closed-loop `m`.
- `reverse`.
- `watchdog`: stop refreshing; measure stop.
- `report`.

It refreshes commands every 50 ms (≥ 10× margin against the 500 ms watchdog) and logs every TX/RX with monotonic timestamps. Exports: CSV, JSON metrics, PNG plots, Markdown report, and a manifest with firmware identity, git SHA, operator and conditions.

Metrics:
- Rise time 10–90 %.
- Settling to ±10 % (PROPOSED).
- Overshoot.
- Steady-state error (mean of the last 50 % of the step).
- Oscillation (error zero-crossings per second, peak-to-peak).
- Reversal time.
- Watchdog stop latency (upper bound from encoder deltas; scope for the authoritative value).

**Safety interlocks (all mandatory):**
1. No motion on launch: the default subcommand is `identify`, and motion subcommands require `--wheels-suspended` **and** typing a per-session confirmation phrase.
2. Hard ceilings in config: |PWM| ≤ 80 by default (absolute max 150), |cpl| ≤ 15, step ≤ 5 s, session ≤ 10 min.
3. One wheel at a time unless `--both`.
4. Auto-abort on:
   - encoder sign disagreeing with the command for > 3 consecutive 50 ms frames after a 200 ms grace period (positive-feedback detector);
   - |measured| > 2× target;
   - no counts for 1 s while commanded (power off or stall);
   - serial error;
   - any keypress, SIGINT or SIGTERM.
5. Every exit path sends `m 0 0`, `o 0 0`, `r` (clears stale PID state, F-02) and verifies `e` deltas reach 0. Implemented via `try/finally`, signal handlers and `atexit`.
6. Exclusive port open; refuse if `base_bridge` is running.
7. Optional battery-voltage precondition when the Sensor Nano is available.

**Acceptance.**
- Unit tests against a simulated Nano (a Python model of the firmware command set, watchdog and PID) cover every abort path.
- Launching with no arguments sends **no** motor command (asserted by the simulator log).
- Hardware: BB-INT-03b executed with artifacts.

#### N-04 — `base_bridge` hardening: remove legacy battery path, validate commands, serial health, boot handshake
**Labels:** `bug`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** Yes (BB-INT-03c)
**Problem.** F-13 (legacy A0 battery publisher on an unconnected pin), F-14 (no velocity validation), F-16 (silent serial failure, executor blocking), F-19 (no boot settle or identity check), F-17 (e-stop semantics).
**Scope.**
- `battery_source` parameter defaulting to `none`. Remove `read_battery` from production and keep it only behind an explicit legacy flag, or delete it.
- Clamp `|v| ≤ max_linear_mps`, `|ω| ≤ max_angular_rps`, `|wheel| ≤ max_wheel_rad_s`. Commissioning defaults (PROPOSED): 0.15 m/s, 0.8 rad/s. Reject non-finite values.
- 2.5 s DTR settle; identity probe (`v` or interim `b`); exit non-zero on mismatch.
- `exclusive=True` open.
- Non-blocking serial I/O (reader thread like `sensor_nano_bridge`), so `/e_stop` handling is ≤ 50 ms.
- `/diagnostics` with link health (consecutive failures, last-reply age) and odometry stall flag.
- Publish e-stop state (transient-local) and require a zero command or explicit re-arm after release.
- Motion inhibited at startup until authorized (with N-06).
- Startup check that `motor_sign == encoder_sign` per wheel.
- Update `MockSerial` to model DTR delay, identity, watchdog and malformed replies.

**Acceptance.**
- New `billiebot_base/test/` passes (kinematics, clamp, NaN, timeout, e-stop, re-arm, identity mismatch, comm-loss).
- Launch contract test: `/battery_state` publisher count = 0 from `base_bridge` in every profile.
- `/e_stop` engage-to-`m 0 0` written in ≤ 50 ms in mock with the Nano unresponsive.
- Hardware latency confirmed at BB-INT-03c (≤ 200 ms, SYS-PLT-5).

#### N-05 — Two-Nano USB device identity and exclusive serial ownership
**Labels:** `bug`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** Yes (BB-INT-02/04)
**Problem.** Both CH340 Nanos map to `usb-1a86_USB_Serial-if00-port0` (F-15). The configs, udev comments, `check_devices.sh` and the docs assume one Nano. There's no exclusive open.
**Scope.**
- A udev rule **template**, `99-billiebot-serial.rules.in`, matching `SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", KERNELS=="<measured-port-path>"` → `SYMLINK+="billiebot/motor_nano"` / `billiebot/sensor_nano`. The port paths are **filled in from measurement** at BB-INT-02, not invented.
- `check_devices.sh` extended to both Nanos plus an identity probe.
- Both bridges verify protocol identity after open:
  - Motor: `v` (or `b` → `57600`).
  - Sensor: an `S` record with valid CRC within 5 s, plus a new `V` identity record from firmware.
- `exclusive=True` in both.
- Reconnection handling: the Sensor bridge re-opens with backoff. `base_bridge` latches motion-inhibit until re-armed.
- Physically label the USB ports and cables.

**Acceptance.**
- Mock test: swapped symlinks → both bridges refuse to start (exit ≠ 0) and nothing writes motor commands.
- Hardware: 10 reboots plus 5 cable swaps give correct binding or a refusal every time.

#### N-06 — Safe startup, motion authorization and safety supervisor
**Labels:** `enhancement`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** Yes (BB-INT-03c, 11, 15)
**Problem.** No layer turns safety state into motion inhibition (F-21, F-25, F-26, #7, #46).
**Scope.** `safety_supervisor` node (AD-05). Inputs: e-stop state (`base_bridge`), battery (`/battery_state`), operator arm/disarm service, commissioning-profile policy. Output: `SafetyStatus` (AD-06) at 10 Hz on `/safety/status`, carrying `motion_authorized`, `estop`, `battery_level` (`UNKNOWN`/`OK`/`LOW`/`CRITICAL`/`STALE`/`INVALID`), `reasons[]`, `profile`.
- `base_bridge` drives non-zero only if `motion_authorized` is true **and** fresh (≤ 0.3 s, PROPOSED). Otherwise it sends `m 0 0`.
- Startup and restart → not authorized, and arm is required.
- Arming requires the current command to be zero.
- `drive_only` profile policy: `require_battery: false` is allowed only with an operator arm that auto-expires after 10 min, a 1 Hz WARN log, and `reasons` containing `BATTERY_CHECK_BYPASSED`. The launch test asserts every other profile has `require_battery: true`.
- `mission_controller` consumes `/safety/status` for `estopped` and SAFE, instead of its own comparison.

**Out of scope.** Collision avoidance, Nav2 speed filters, retreat redesign.
**Acceptance.** Unit and launch tests for every row of the prompt §14 behaviour table (startup, restart, sensor-only, no battery, SAFE, stale, e-stop, release without re-arm, source loss, Nano comm loss, unexpected source, autonomy launched accidentally). Each row has a named test.

#### N-07 — Battery safety chain: validity, staleness, inclusive threshold, latch and hysteresis (BLK-05)
**Labels:** `bug`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** Yes (BB-INT-05, 11)
**Problem.** F-20, F-22 and BLK-05 (UT-BAT-02B FAIL at 10.5000 V).
**Scope.** In the supervisor:
- `LOW` when the 1 s median is ≤ 10.5 V (inclusive); `CRITICAL` when ≤ 9.9 V.
- `INVALID` if non-finite, < 1.0 V or > 13.5 V (PROPOSED).
- `STALE` if no valid sample for > 1.0 s (PROPOSED; 5 Hz nominal).
- `UNKNOWN` until 5 consecutive valid samples.
- `LOW` latches. Recovery requires ≥ 10.8 V for ≥ 5 s **and** an operator reset (PROPOSED hysteresis).
- Remove threshold logic from `base_bridge` and `mission_controller`.
- Move the calibration constants (divider ratio and AVcc, with provenance date, method and installed power path) into the production Sensor Nano config, marked **provisional until BB-INT-05**.

**Acceptance.**
- UT-BAT-02B re-run → **PASS** on all three cases.
- New unit tests for NaN, stale, startup, invalid range, latch and recovery.
- BB-INT-05 physical sweep meets the UT-BAT-01 gates (divider ratio error ≤ 2 %, threshold-region error ≤ 0.20 V).

#### N-08 — Modular commissioning launch architecture and profiles
**Labels:** `enhancement`, `commissioning:pre-hardware`, `commissioning:blocker` · **Milestone:** Phase −1 · **Priority:** P0 · **HW for closure:** No (software contract) / used by every BB-INT
**Problem.** F-27. The cumulative ladder can't express single-subsystem, bottom-platform-only or motion-restricted configurations.
**Scope.** See §8.2: `jetson_commissioning.launch.py`, `pi_commissioning.launch.py`, `config/commissioning/*.yaml` profiles; description args driven by the profile; no Nav2, mission action servers, NoIR, speaker or cognition; local bag recorder and Foxglove whitelist per profile. Production `jetson.launch.py`/`pi.launch.py` are untouched.
**Acceptance.** A `launch_testing` suite per profile asserts:
- the expected node set;
- **publisher count = 1** on `/cmd_vel`, `/battery_state`, `/imu/data`, `/odom`, `/tf` (`odom→base_link`);
- **0** on Nav2 action servers;
- that each profile starts in mock mode in the `billiebot-dev` container within 15 s.

#### N-09 — Integrated verification framework and BB-INT procedures
**Labels:** `enhancement`, `commissioning:pre-hardware` · **Milestone:** Phase −1 · **Priority:** P0 (procedures 00–05) / P1 (rest) · **HW for closure:** Yes
**Scope.** New `billiebot_integration_tests` (AD-10). It reuses `billiebot_sensor_tests.common` (manifest, result_dir, rate_monitor, bag_reader, report, ground_truth_marker, preview) and the orchestrator pattern. Contents:
- A registry of BB-INT-xx tests.
- An evidence-class field on every result (SA/UT/MK/CP/IS/CS).
- Analyzers for rates, gaps, publisher counts, latency and diagnostics.
- A procedure document per test (§9).
- A result schema that cannot produce PASS without required artifacts.

**Acceptance.** Every BB-INT test has a registry entry, procedure, profile and analyzer (or a documented manual measurement). Dry runs pass against mock profiles and produce complete manifests.

#### N-10 — Distributed ROS 2 communication verification
**Labels:** `enhancement`, `commissioning:pre-hardware` · **Milestone:** Phase −1 · **Priority:** P1 · **HW for closure:** Yes (BB-INT-10)
**Problem.** F-28 and F-37. There's no simulated two-host test, no interface pinning and no time sync.
**Scope.**
- A two-container mock test: a Docker bridge network `192.168.42.0/24` with containers at `.100`/`.101` using the unmodified `cyclonedds.xml`. It asserts cross-host topics, rates and QoS compatibility, and runs `tc netem` loss/latency and disconnect/reconnect cases that verify staleness detection.
- Per-host DDS interface selection, either `<NetworkInterface name=…>` from measured names or by address.
- `RMW_IMPLEMENTATION` set in the commissioning launches.
- Add an optional operator-host peer.
- chrony configuration (Jetson as server, or router NTP) with an offset check script.
- The BB-INT-10 physical procedure.

**Acceptance.**
- Mock: cross-host topic rates within 5 % of local; reconnect within 10 s after a 30 s outage; supervisor reports `STALE` on loss of cross-host inputs.
- Physical: clock offset ≤ 10 ms (PROPOSED); thermal rate on the Jetson ≥ 3.6 Hz (existing UT-THM-01 gate).

#### N-11 — System resource monitoring and soak testing
**Labels:** `enhancement`, `commissioning:bench` · **Milestone:** Integrated Robot — Bench Acceptance · **Priority:** P1 (tool) / P2 (soak) · **HW for closure:** Yes
**Scope.** `resource_monitor` node per host publishing `/diagnostics` and `/system/<host>/stats` at 1 Hz: CPU, RAM, temperatures (Jetson thermal zones; Pi `vcgencmd`), throttling flags, disk free, USB reset counts from the kernel log, network throughput. Plus a soak procedure (BB-INT-11 30 min, BB-INT-15 60 min).
**Acceptance.** No throttling; SoC temperature < 85 °C (PROPOSED); zero USB re-enumerations; zero node restarts; all topic rates within existing gates for the whole soak.

#### N-12 — Integrated Foxglove commissioning dashboard
**Labels:** `enhancement`, `commissioning:bench` · **Milestone:** Phase −1 · **Priority:** P1 · **HW for closure:** Yes (live link)
**Scope.** `billiebot_bringup/foxglove/commissioning.json`:
- Panels for battery voltage, age and level; e-stop and motion authorization; commanded vs measured wheel velocity; Motor and Sensor Nano link health; IMU orientation and calibration; OAK-D compressed preview and detections; thermal colorized preview and blobs; scan; audio status and events; mission and safety state; per-host resources.
- `foxglove_bridge` with a topic whitelist (preview and low-rate topics only).
- Reuse `bench_preview_node`.
- Raw data stays in local bags.

**Acceptance.**
- A layout contract test (no raw image or point-cloud topic in the layout or whitelist), in the style of `test_bench_topic_contracts.py`.
- Live link < 5 Mbit/s total (PROPOSED) during BB-INT-11.

#### N-13 — Deployment reproducibility, CI and configuration manifests
**Labels:** `enhancement`, `commissioning:pre-hardware` · **Milestone:** Phase −1 · **Priority:** P1 (CI) / P0 (manifest + local check script) · **HW for closure:** No
**Scope.**
- `scripts/phase_minus1_check.sh`, run in `billiebot-dev`: colcon build and test, launch tests, `arduino-cli compile` for both firmwares with pinned core and libraries, SHA-256 of the hexes.
- `firmware/BUILD.md` and a build manifest.
- Version capture (git SHA, dirty flag, firmware identities, pip and apt versions) written into every BB-INT result manifest.
- An optional GitHub Actions workflow running the same script.
- A `requirements.txt` / constraints file for pip pins.
- A tag after the gate passes.

**Acceptance.** A clean clone reproduces identical firmware hex hashes and a green test suite.

#### N-14 — Roof-closure readiness gate and roof-off top-platform dry fit
**Labels:** `commissioning:bench`, `commissioning:blocker` · **Milestone:** Integrated Robot — Bench Acceptance · **Priority:** P2 · **HW for closure:** Yes
**Problem.** Once the roof is installed, bottom-platform access is very difficult.
**Scope.** A checklist that must be signed off **before** the roof goes on:
- BB-INT-00…11 PASS, or deviations accepted.
- #53 power inspection with photos.
- IMU, OAK-D and thermal mount measurements (#52 stationary half).
- Divider and AVcc calibration on the installed power path.
- USB port map and udev paths recorded.
- Cable strain relief.
- The roof-off dry fit (BB-INT-11T): RPLidar and XVF3800 connected through their **final cable routes**, operated simultaneously with all bottom subsystems for ≥ 10 min.

**Acceptance.** Checklist complete with artifacts; dry-fit rates within gates; zero USB resets.

---

## 8. Proposed Commissioning Architecture

### 8.1 Production integration and package structure

| Concern | Recommendation | Rationale |
|---|---|---|
| Sensor Nano production code | **New `billiebot_platform_sensors`** (ament_python): `protocol.py`, the conversion helpers (`adc_to_volts`, orientation conventions, quaternion normalization) extracted from `battery_metrics`/`imu_metrics`, `sensor_nano_bridge` node, `config/sensor_nano.yaml`, `launch/sensor_nano.launch.py` (AD-02) | Dependency direction becomes tests → production. `billiebot_base` stays the drive bridge with its own failure modes. The protocol and its 425 existing tests move intact |
| Bench reuse | `billiebot_sensor_tests` keeps analyzers and bench launches but **imports** protocol and bridge from `billiebot_platform_sensors`. The `sensor_nano_bridge` executable is removed from `billiebot_sensor_tests/setup.py`, and the bench launches point at the production executable | One implementation; bench tests exercise exactly the production code |
| Safety supervisor | `billiebot_base/safety_supervisor.py` (platform layer, independent of mission) | Lowest-level ROS safety logic lives next to the actuator bridge; mission only consumes it |
| Interfaces | Add `billiebot_interfaces/msg/SafetyStatus.msg`; retire `BatteryStatus.msg` (#15, AD-06) | One battery data contract (`BatteryState`) plus one decision contract |
| Integration tests | New `billiebot_integration_tests`, depending on `billiebot_sensor_tests.common` (AD-10) | Different scope (whole robot, multi-host, motor-capable) from the one-sensor bench suite |
| Commissioning launch | `billiebot_bringup` only (no new package) | Keeps all bringup in one place |

### 8.2 Launch architecture

**Recommendation (AD-11):** two host-level launch files plus declarative profile YAML. They **reuse leaf-level launches** (`description.launch.py`, `base.launch.py`, `07_oakd`, `09_thermal`, `audio.launch.py` with a speaker toggle, the `rplidar_node` definition, the new `sensor_nano.launch.py`). They do **not** use the cumulative rungs 03–06. The proposed layout is adopted with three changes:
1. Profiles are **per host**: Jetson and Pi profiles share a name only when meant to run together.
2. Parameter overrides live in the profile, and each override must also exist in the base config (no new parameters invented in profiles).
3. A common `_profile_loader.py` validates profiles, rejecting unknown subsystems and Nav2/mission in commissioning.

```
billiebot_bringup/
├── launch/
│   ├── jetson_commissioning.launch.py   # profile:=<name> [mock:=bool] [record:=bool] [foxglove:=bool]
│   ├── pi_commissioning.launch.py
│   └── _profile_loader.py               # loads + validates config/commissioning/<host>/<profile>.yaml
└── config/commissioning/
    ├── jetson/{jetson_only, drive_only, sensor_nano, drive_sensor_nano, oakd, bottom_platform, full_robot_bench}.yaml
    └── pi/{pi_only, thermal, bottom_platform, audio, full_robot_bench}.yaml
```

Example profile (`jetson/drive_only.yaml`):
```yaml
profile: drive_only
subsystems: {description: true, drive: true, safety_supervisor: true, sensor_nano: false,
             oakd: false, lidar: false, ekf: false, recorder: true, foxglove: true, resource_monitor: true}
description_args: {use_lidar: false, use_oakd: false, use_noir: false, use_thermal: false, use_mic: false, use_imu: false}
safety: {require_battery: false, arm_expiry_sec: 600}   # allowed ONLY in drive_only (launch test enforces)
overrides: {base_bridge: {max_linear_mps: 0.15, max_angular_rps: 0.8, publish_tf: true}}
record_topics: [/cmd_vel, /odom, /joint_states, /safety/status, /diagnostics, /base/estop_state]
```

```mermaid
flowchart TD
  JC[jetson_commissioning.launch.py profile:=X] --> PL[_profile_loader]
  PL -->|description| DESC[description.launch.py use_*:=profile]
  PL -->|drive| BASE[base.launch.py + overrides]
  PL -->|safety_supervisor| SUP[safety_supervisor]
  PL -->|sensor_nano| SN[billiebot_platform_sensors/sensor_nano.launch.py]
  PL -->|oakd| OAK[07_oakd.launch.py + commissioning preview]
  PL -->|lidar| LID[rplidar_node lidar.yaml]
  PL -->|ekf| EKF[ekf_node ekf.yaml (odom-only)]
  PL -->|recorder| REC[ros2 bag record profile topics → local disk]
  PL -->|foxglove| FG[foxglove_bridge whitelist]
  PL -->|resource_monitor| RM[resource_monitor]
  PC[pi_commissioning.launch.py profile:=Y] --> PL2[_profile_loader] --> THM[09_thermal] & AUD[audio.launch.py speaker:=false] & RM2[resource_monitor] & REC2[recorder] 
  X1[[NEVER in commissioning: 06_nav2, 05_amcl, 04_slam, 13_mission action servers, 08_dog_locator, 10_noir, speaker_node, 12_cognition]]
```

**Per-test launch matrix** (J = Jetson profile, P = Pi profile; motion: **INH** inhibited, **ARM-BYP** drive-only arm with battery bypass, **ARM** normal arm):

| BB-INT | Profile(s) | Enabled | Disabled | Key params | HW required | Mock? | Motion | Expected nodes | Key interfaces |
|---|---|---|---|---|---|---|---|---|---|
| 00 | — (scripts) | `phase_minus1_check.sh`, `check_devices.sh` | all | — | none / Jetson | Yes | n/a | — | — |
| 01 | — | DMM / inspection | all | — | power tree | No | n/a | — | — |
| 02 | J `jetson_only` | resource_monitor, recorder, foxglove | everything else | — | Jetson | Yes | INH | `resource_monitor`, `foxglove_bridge` | `/diagnostics` |
| 03a | harness (no ROS) | `motor_harness identify/encoders` | ROS | VMOT **off** | Jetson + Motor Nano + PCB | Sim | none | — | serial |
| 03b | harness | `motor_harness pwm/step/watchdog` | ROS | PSU current-limited | + L298N + motors (suspended) | Sim | harness-bounded | — | serial |
| 03c | J `drive_only` | description, drive, supervisor | sensor_nano, oakd, lidar, ekf | clamps 0.15 m/s / 0.8 rad/s | + PSU | Yes | ARM-BYP | `base_bridge`, `safety_supervisor`, `robot_state_publisher` | `/cmd_vel` (from `drive_test` node), `/odom`, `/joint_states`, `/safety/status` |
| 04 | J `sensor_nano` | description, sensor_nano, supervisor | drive | Sensor Nano port | + Sensor Nano | Yes | INH | `sensor_nano_bridge`, `safety_supervisor` | `/imu/data`, `/battery_state`, `/diagnostics` |
| 05 | J `sensor_nano` | same | drive | calibration constants | + divider + bench PSU | Yes | INH | same | `/battery_state`, `/bench/battery/adc`, `/safety/status` |
| 06 | J `sensor_nano` (+ ekf IMU bench config) | + ekf (bench IMU) | drive | `use_imu:=true` + measured mount | + SEN0253 | Yes | INH | + `ekf_filter_node` | `/imu/data`, `/odometry/filtered`, `/tf` |
| 06b | J `drive_sensor_nano` | drive + sensor_nano | oakd, lidar | — | motors + IMU | Yes | ARM (battery live) | both bridges | `/imu/mag`, `/battery_state`, `/odom` |
| 07 | J `oakd` | oakd (+ commissioning preview) | drive | `model_path` | + OAK-D | Yes | INH | `oakd_dog_detector`, preview node | `/dog/detections_3d`, `/dog/found`, preview |
| 08 | P `pi_only` | resource_monitor | all | — | Pi | Yes | n/a | `resource_monitor` | — |
| 09 | P `thermal` | thermal | audio | `i2c_bus/address` | + MLX90640 | Yes | n/a | `thermal_node` | `/thermal/image`, `/thermal/blob` |
| 10 | J `jetson_only` + P `thermal` | both | — | DDS env | network | 2-container | INH | both sets | cross-host `/thermal/*` |
| 11 | J `bottom_platform` + P `bottom_platform` | drive, sensor_nano, oakd, ekf(odom), supervisor; thermal | lidar, audio | — | full bottom | Yes | ARM (battery live) | all above | all above |
| 11T | J `full_robot_bench` + P `full_robot_bench` (roof **off**) | + lidar, audio (speaker off) | nav/mission | — | + RPLidar + XVF3800 on final cables | Yes | ARM | + `rplidar_node`, `audio_classifier` | `/scan`, `/audio/*` |
| 12–15 | `full_robot_bench` | as 11T | as 11T | — | roof installed | Yes | ARM | as 11T | as 11T |

### 8.3 Safety architecture (bench and initial floor readiness)

```mermaid
flowchart LR
  OP[Operator] -->|physical| KILL[Motor-rail kill switch / PSU off]
  OP -->|/safety/arm, /e_stop| SUP
  SN[sensor_nano_bridge] -->|/battery_state 5 Hz| SUP[safety_supervisor<br/>battery level+freshness<br/>e-stop, arm, profile policy]
  BB -->|/base/estop_state, diag| SUP
  SUP -->|/safety/status 10 Hz| BB[base_bridge gate:<br/>authorized ∧ fresh ∧ clamps]
  SUP --> MC[mission_controller<br/>status only]
  SRC[Single command source per profile<br/>(drive_test / harness / later twist_mux)] -->|/cmd_vel| BB
  BB -->|'m L R' @30 Hz or 'm 0 0'| FW[Motor Nano FW<br/>safe init, 500 ms watchdog,<br/>PID reset on stop, limits]
  FW --> L298N --> M[Motors]
  KILL -.independent.-> L298N
```

| Layer | Mechanism | Covers | Not a substitute for |
|---|---|---|---|
| L0 Hardware power interruption | Operator-reachable motor-rail switch; current-limited PSU for first spin; wheels suspended | Every software fault, MCU hang, floating inputs | — |
| L1 Firmware watchdog | `AUTO_STOP_INTERVAL` 500 ms (existing) + safe init + PID reset (N-02) | Host or USB loss | L0 (MCU hang not covered) |
| L2 ROS command timeout | `base_bridge` `cmd_timeout_sec` 0.5 s (existing) | Command source disappears | L1 |
| L3 Software e-stop | `/e_stop` latched, state published, re-arm required (N-04) | Operator stop | L0. **A software e-stop is not a power interruption** |
| L4 Mission SAFE | Becomes a *consumer* of the supervisor (N-06) | Status and alerting | L5 |
| L5 Motion authorization | Supervisor `motion_authorized` + freshness, enforced in `base_bridge` | Startup, restart, battery invalid/stale/low, e-stop, unarmed | L3 |
| L6 Command-source arbitration | Commissioning: launch exclusivity + publisher-count tests. Phase 4: `twist_mux` (AD-05) | Unexpected sources | L5 |

**Prompt §14 behaviour table, as designed:**

| Condition | Design response |
|---|---|
| Startup, software restart | Supervisor starts not authorized; arm is needed and requires a zero command |
| Sensor-only test | Profile has no drive and no command source; supervisor not authorized |
| No valid battery (integrated) | `UNKNOWN`/`INVALID` → not authorized |
| SAFE threshold | `LOW` latched → not authorized |
| Stale battery | `STALE` (> 1 s) → not authorized |
| E-stop asserted | `base_bridge` latch + `/base/estop_state` → supervisor not authorized |
| E-stop cleared | Stays inhibited until arm with a zero command |
| Command source disappears | 0.5 s ROS timeout → `m 0 0` |
| Motor Nano comm loss | 500 ms firmware watchdog; `base_bridge` diag ERROR, re-arm required |
| Unexpected source | Not launched (launch test); Phase 4 adds `twist_mux` priorities; clamps bound any residual |
| Autonomy accidentally enabled | `_profile_loader` refuses Nav2/mission in commissioning profiles; supervisor `profile` field; Nav2 action server count = 0 test |
| Isolated motor test (BB-INT-03) | Direct-serial harness (no ROS) with its own interlocks, or `drive_only` `ARM-BYP` with 10-min expiry. Not available in other profiles |

**Nav2, retreat and approach:** fully excluded from all Phase 0–3 commissioning launches. Their architectural fixes (#46, #11, #8) are P3/P4.

### 8.4 Deterministic device identification

1. **Measure** at BB-INT-02/04: `udevadm info -q property -n /dev/ttyUSBx` → `ID_PATH` / `DEVPATH` for each Nano in its assigned physical Jetson port. Record them in `COMMISSIONING_RESULTS.md`.
2. Install the rendered `99-billiebot-serial.rules` → `/dev/billiebot/motor_nano`, `/dev/billiebot/sensor_nano` (by physical port).
3. Configs reference only those symlinks. `check_devices.sh` verifies both, plus the lidar.
4. **Protocol identity is the real guard:** both bridges and the harness refuse to operate on an identity mismatch. Wrong firmware on either board → refusal (non-zero exit, no motor writes).
5. `exclusive=True` on every serial open (bridges, harness, bench scripts).
6. Reconnection: the symlink reappears on re-plug. The Sensor bridge re-opens with backoff; `base_bridge` re-opens, re-identifies and stays inhibited until re-armed.
7. Residual risk: by-path changes if a hub is inserted or ports are swapped. Label ports and cables. The identity check turns a mis-binding into a refusal, never a mis-drive.

### 8.5 Configuration authority (one source of truth per parameter)

| Parameter / interface | Authoritative location | Must not be duplicated in |
|---|---|---|
| Motor pin map, polarity | `firmware/motor_nano/RevB/ROSArduinoBridge/motor_driver.h`, `encoder_driver.h` (+ README table generated from or checked against them) | ROS configs, MEASURE_ME |
| Firmware build provenance | `firmware/BUILD.md` + manifest JSON | — |
| Wheel geometry, ticks/rev | `billiebot_base/config/base_driver.yaml` (URDF wheel joints checked by test) | — |
| Battery divider ratio, AVcc, provenance | `billiebot_platform_sensors/config/sensor_nano.yaml` | `sensor_bench.yaml` (bench imports production values or overrides explicitly per run) |
| Battery thresholds (10.5 / 9.9 V) | Supervisor config | `base_driver.yaml`, `mission.yaml`, bridge params |
| Sensor mount transforms | URDF xacro (measured values + method comments) | MEASURE_ME holds the procedure, not the values |
| USB device paths | `99-billiebot-serial.rules` (rendered from measurement) | Configs reference the symlinks only |
| DDS peers/interface | `cyclonedds.xml` (per host if needed) | — |
| ROS topic contracts | Launch contract tests + interface/topic table in `COMMISSIONING_PLAN.md` (§10.3) | Ad-hoc lists in READMEs |
| Verification results | `docs/md/COMMISSIONING_RESULTS.md` + result directories | Issues (link only) |

### 8.6 Operator visualization strategy

- **Exists:**
  - Two bench layouts (`billiebot_sensor_bench.json`, `billiebot_imu_battery_bench.json`).
  - `common/preview.py` and the sensor-agnostic `bench_preview_node` (JPEG previews, about 130× bandwidth reduction for OAK-D, container-measured).
  - `foxglove_bridge` installed in the dev image.
- **Reuse:** `bench_preview_node` for OAK-D RGB/depth and the thermal colorizer pattern; the layout contract-test pattern.
- **New:** commissioning layout (N-12); per-profile `foxglove_bridge` topic whitelist; `resource_monitor`; a `/safety/status` panel; wheel command-vs-measured plots from `/joint_states` and the `drive_test` node's command echo.
- **Rule (from #35):** raw topics are recorded to local NVMe/SD by `ros2 bag record` on the owning host. Remote viewing uses only previews and low-rate topics. A poor Foxglove receipt rate is never evidence of an acquisition failure.

### 8.7 Distributed communication configuration

| Item | Configured value (repo) | Status |
|---|---|---|
| Jetson / Pi IPs | `192.168.42.100` / `.101` (`cyclonedds.xml:17-20`, INSTALLATION §2.1) | Configured only. Router `.1` is not in the repo |
| `ROS_DOMAIN_ID` | 0 (Jetson `.bashrc`, Pi Dockerfile ENV per INSTALLATION) | Documented |
| `RMW_IMPLEMENTATION` | `rmw_cyclonedds_cpp` via environment only | Set it in the commissioning launches too (App. D candidate) |
| `CYCLONEDDS_URI` | Set by `jetson.launch.py`/`pi.launch.py`, not by `14_full` or single rungs | Set in the commissioning launches |
| Interface | `autodetermine="true"` | Pin per host after measuring names (F-28) |
| Multicast | Disabled; static peers | Add an optional operator-host peer for DDS-level teleop/CLI |
| QoS | Defaults (reliable, depth 10) everywhere | Keep reliable for safety/low-rate topics; best-effort for remote previews |
| Clock sync | None | chrony (N-10) |
| Pi container | Host networking expected (INSTALLATION §2.3.3) | Verify `--network host` and device passthrough at BB-INT-08 |

---

## 9. BB-INT Verification Readiness Matrix

### 9.1 Evaluation of the proposed sequence and recommended changes

| Change | Justification |
|---|---|
| **Split BB-INT-03 → 03a / 03b / 03c** | 03a: identity, encoder polarity and ticks/rev with **VMOT off** (no motion possible). 03b: first spin through the direct-serial harness on a **current-limited bench PSU** (not the LiPo), wheels suspended, which isolates firmware from ROS. 03c: the same through `base_bridge` and the supervisor (`drive_only`). Each layer is verified before the next is added, and first energization doesn't depend on the battery chain, which isn't present yet. |
| **Battery-powered motor operation only after BB-INT-05** | The SAFE chain can't protect the LiPo until the Sensor Nano and its calibration are verified. Until then motors run only from the PSU. |
| **Motor Nano on its by-path/udev name from BB-INT-03a** | Plugging the second CH340 in at BB-INT-04 would otherwise silently re-bind the generic by-id path. |
| **Add BB-INT-06b — motor-induced interference** | BLK-13 (magnetometer disturbance), battery-sense noise and sag under PWM load, and USB/encoder EMI require motors **and** the Sensor Nano together. Data from it gates the NDOF vs IMUPLUS decision (AD-12). |
| **Add BB-INT-11T (roof-off top-platform dry fit) and BB-INT-11G (roof-closure gate)** | The RPLidar is a Jetson USB device and the XVF3800 is on the Pi, both routed from the roof. Any cable, power or USB fault found after roof closure means reopening. #53 inspection, mount measurements and calibrations that need bottom access must be closed before the roof goes on. |
| **BB-INT-01 extended** | Add: measure each Nano's actual 5 V/AVcc in the installed supply configuration (F-23); verify L298N logic-supply source; verify the motor-rail kill switch; record the power-on sequence. |
| **BB-INT-02 extended** | Add: install udev rules and record by-path values; chrony; DDS interface names; `phase_minus1_check.sh` re-run on the target. |
| **BB-INT-15 includes fault injection and soak** | Pull USB (each Nano), kill `base_bridge`, drop Wi-Fi, e-stop latency, and a 60 min soak, so "stationary acceptance" covers degraded modes. |

```mermaid
flowchart LR
  I00[00 preflight] --> I01[01 power + AVcc + kill switch] --> I02[02 Jetson + udev + chrony]
  I02 --> I03a[03a Motor Nano id/encoders VMOT off] --> I03b[03b first spin PSU harness] --> I03c[03c ROS drive_only]
  I02 --> I04[04 Sensor Nano serial] --> I05[05 battery divider/SAFE]
  I04 --> I06[06 IMU/baro + TF]
  I03c --> I06b[06b motor interference]
  I05 --> I06b
  I06 --> I06b
  I02 --> I07[07 OAK-D]
  I01 --> I08[08 Pi] --> I09[09 MLX90640]
  I02 --> I10[10 Jetson↔Pi DDS]
  I08 --> I10
  I06b --> I11[11 bottom platform simultaneous + 30 min soak]
  I07 --> I11
  I09 --> I11
  I10 --> I11
  I11 --> I11T[11T roof-off lidar+XVF3800 dry fit] --> I11G{{11G roof-closure gate}} --> I12[12 roof + RPLidar] --> I13[13 XVF3800] --> I14[14 complete system] --> I15[15 stationary acceptance + faults + 60 min soak]
```

### 9.2 Readiness summary

| Test | Objective | Requirements | SW prerequisites (Phase −1) | Existing coverage | Missing tooling | Evidence class | Ready now? |
|---|---|---|---|---|---|---|---|
| 00 | Mechanical/electrical/software preflight | — | Tagged baseline; `phase_minus1_check.sh`; firmware hashes; procedure doc | `check_devices.sh` (one Nano) | Two-Nano check, baseline script | SA/UT | No |
| 01 | Power distribution | SYS-PLT-3, PLT-08 | Inspection checklist (#53) | None | Checklist + recording template | IS | No (doc only) |
| 02 | Jetson standalone | PLT-01/02 | `jetson_only` profile, resource monitor, udev template, chrony doc | INSTALLATION §2.2 | Profile, monitor | IS | No |
| 03a | Motor Nano comms, identity, encoders (no motion) | MOB-02/08 | N-02 (`v`, safe init), N-03 `identify`/`encoders`, N-05 | RevB README manual steps | Harness | IS | No |
| 03b | Open/closed-loop motor function, watchdog | MOB-03/05, SYS-PLT-5 | N-02 P0 items, N-03 full | None | Harness, metrics | IS | No |
| 03c | ROS drive path, e-stop, timeout, clamps | MOB-01/04/06/07/09 | N-04, N-06, N-08 `drive_only`, `drive_test` node | Mock rung 02 | Profile, test node, analyzer | IS | No |
| 04 | Sensor Nano serial + identity | — | WP-04 package, N-05, `sensor_nano` profile | Bench UT-IMU-01 tooling | Profile; identity | IS | Partial |
| 05 | Battery divider + SAFE propagation | SYS-PLT-2, PLT-03/04 | N-07, N-06, calibration config | UT-BAT-01/02/02B tooling | Supervisor-based scorer | IS | Partial |
| 06 | IMU/baro acquisition, frames, TF | NAV-06 | URDF `use_imu`, mount args, EKF bench config | UT-IMU-01/02 tooling | Orientation/TF sign test procedure | IS | Partial |
| 06b | Motor-induced interference | NAV-06 (BLK-13), SYS-PLT-2 | `drive_sensor_nano` profile; harness ROS mode | None | Interference analyzer | IS | No |
| 07 | OAK-D on installed Jetson | SYS-PER-1/2 | `oakd` profile + commissioning preview; `tryGet` fix (P1) | UT-OAK-01 tooling | Profile | IS | Partial |
| 08 | Pi standalone | PLT-01 | `pi_only` profile, resource monitor | INSTALLATION §2.3 | Profile, monitor | IS | No |
| 09 | MLX90640 on installed Pi | SYS-PER-3 | #47 fix, fail-loud, `thermal` profile | UT-THM-01 tooling | Profile | IS | Partial |
| 10 | Jetson↔Pi DDS | PLT-02 | N-10 (mock + procedure), chrony | Single-container mock | Two-container test, analyzer | CS | No |
| 11 | All bottom subsystems simultaneously | multiple | All P0 WPs; N-11 monitor; N-12 dashboard (P1) | — | Integrated analyzer | CS | No |
| 11T | Roof-off lidar + XVF3800 dry fit | NAV-03, SYS-PER-4 | `full_robot_bench` profiles | UT-AUD tooling; mock scan | Profile | CS | No |
| 11G | Roof-closure gate | — | N-14 checklist | — | Checklist | Review | No |
| 12 | RPLidar installed | NAV-03 | as 11T | Rung 01 verify | Scan analyzer | CS | No |
| 13 | XVF3800 installed | SYS-PER-4 | as 11T | UT-AUD-01, DT-AUD-01 tooling | Profile | CS | Partial |
| 14 | Complete-system integration | all | as 11T | — | Integrated analyzer | CS | No |
| 15 | Final stationary acceptance | SYS-PLT-1/2/5 | Fault-injection scripts, soak | — | Fault injector | CS | No |

### 9.3 Test cards

Common to every card:
- **Cleanup:** stop command sources; `m 0 0`; VMOT off; stop launches; copy the results directory; record the firmware/software manifest.
- **Artifacts:** `manifest.json` (git SHA, dirty flag, firmware identities, profile, operator, hardware serials), bag, `exports/*.json`, `report.md`, photos where noted.
- **Regression:** re-run `phase_minus1_check.sh` on target first.
- "PROPOSED" marks new engineering thresholds. All others are existing repo thresholds or requirements.

**BB-INT-00 — Preflight.**
- Procedure:
  - Confirm the tag `commissioning-v0.1.0` is checked out on both hosts.
  - Compile both firmwares and compare hex SHA-256 with the manifest.
  - Mechanical checklist: wheels suspended, clearance, fasteners.
  - Confirm the kill switch is reachable.
- Pass: hashes match; script green; checklist signed.
- Fail: any mismatch. SW required: N-13, N-01.

**BB-INT-01 — Power distribution.**
- Stimulus: battery connected, no compute loads, then loads one by one.
- Measure: branch fuses vs design §4.2/IBD-02 (and resolve the Pi-fuse discrepancy, #53); rail voltages; kill-switch interrupts VMOT only; L298N logic supply source; **Nano 5 V/AVcc in the installed supply mode** (F-23).
- Pass: each branch matches design or a documented deviation is accepted; kill switch removes VMOT (< 0.1 V); AVcc recorded.
- Artifacts: as-built diagram + photos. Evidence: IS.

**BB-INT-02 — Jetson standalone.**
- Profile `jetson_only`.
- Measure: boot; `check_devices`; `udevadm` by-path for each port (record); `chronyc tracking`; DDS interface name; CPU/temperature idle for 10 min.
- Pass: no throttling; temperature recorded; udev and chrony configured. SW: N-05, N-10 doc, N-11.

**BB-INT-03a — Motor Nano without motion (VMOT off).**
- Procedure: `motor_harness identify` → `v` matches manifest. `encoders`: rotate each wheel forward exactly N=10 marked revolutions by hand.
- Pass:
  - forward = positive counts on both wheels (100 %);
  - counts/rev recorded (replaces 2000.0 after 3 repeats agree within 0.5 %, PROPOSED);
  - IN1–IN4 state across 20 DTR resets recorded on the scope: the bootloader-window level decides AD-08, and pins must be LOW within ≤ 5 ms of the application starting (F-04);
  - D12/D13 behaviour recorded.
- Fail: wrong sign → stop; firmware polarity constants. SW: N-02, N-03, N-05.

**BB-INT-03b — First energization (PSU current-limited, e.g. 12 V / 2 A PROPOSED; wheels suspended).**
- Stimuli: `pwm` ±40, ±80 per wheel; `step` cpl 5, 10, −10; `reverse`; `watchdog`; reset with VMOT on; VMOT-off saturation followed by watchdog then VMOT-on (F-02 regression).
- Measure: direction, encoder agreement, rise/settle/overshoot/steady-state error/oscillation; scope on IN pins for watchdog (authoritative) and PWM carrier (#45: expect ≈ 490 Hz on all four, per RevB README); PID loop rate (toggle a spare pin in a test build, or infer from the `e` delta cadence).
- Pass:
  - direction and sign 100 %;
  - **watchdog: PWM off ≤ 550 ms after the last command** (500 ms + loop margin; PROPOSED tolerance on SYS-PLT-5/MOB-05);
  - no motion on reset;
  - F-02 regression: no PWM burst > 2× steady-state on resume;
  - steady-state error and overshoot **recorded** (characterization; no gain change without data).
- Fail: any abort trigger. Evidence: IS.

**BB-INT-03c — ROS drive path (`drive_only`, PSU).**
- Stimuli: `drive_test` node publishes bounded `/cmd_vel` profiles at 20 Hz; stop publisher; `/e_stop` engage/release; publish NaN and over-limit; start a second `/cmd_vel` publisher (should be detected by the contract check / supervisor diag).
- Measure: odometry sign; `cmd_timeout` → zero ≤ 0.6 s (MOB-04 + margin); e-stop service → `m 0 0` ≤ 200 ms (**SYS-PLT-5 / MOB-07**, via serial sniff timestamp); release doesn't resume without re-arm; clamps enforced; NaN rejected without node death.
- Pass: all of the above. SW: N-04, N-06, N-08.

**BB-INT-04 — Sensor Nano serial.**
- Profile `sensor_nano`.
- Pass (reuse UT-IMU-01 gates): IMU ≥ 45 Hz, max gap ≤ 0.10 s, parse error ≤ 0.001, sequence discontinuity ≤ 0.001, `bno_ok`=`bmp_ok`=1, identity record present; **both Nanos connected, each bridge binds the correct device across 10 reboots**.
- SW: WP-04, N-05.

**BB-INT-05 — Battery divider and SAFE.**
- Stimulus: bench PSU sweep 12.6 → 9.6 V through the divider (UT-BAT-01 procedure) **on the installed power configuration**.
- Pass (existing gates): battery ≥ 4.0 Hz, gap ≤ 0.5 s, divider ratio relative error ≤ 2 %, threshold-region error ≤ 0.20 V; supervisor `LOW` at ≤ 10.5 V within ≤ 2.0 s (UT-BAT-02 propagation gate); `STALE` within 1.5 s of unplugging the Sensor Nano (PROPOSED); UT-BAT-02B re-run PASS.
- Update calibration config with provenance. SW: N-07.

**BB-INT-06 — IMU/baro + TF.**
- Stimuli: static tilts ±90° about each axis and ±90° yaw (UT-IMU-01/02 sequence) on the **installed** mount.
- Pass: UT-IMU-01/02 required gates; orientation convention established (BLK-14) — the sign of each commanded rotation matches REP-103 in `base_link` after the URDF mount; `imu_link` present in TF; stationary accel 8.5–11.2 m/s² (provisional); pressure 30–110 kPa.
- Covariance: 10 min stationary capture (BLK-15 input). **No EKF IMU fusion enabled yet.**

**BB-INT-06b — Motor interference (PSU then battery).**
- Stimuli: wheels at 0/25/50/75 % duty, both directions, 60 s each.
- Measure: magnetometer vector change vs motors-off baseline; BNO055 heading drift (NDOF vs IMUPLUS); battery-reading ripple and sag; encoder glitch count (F-03); USB resets.
- Pass (PROPOSED): no USB resets; no encoder glitches > 1 count/s beyond quadrature expectations; battery ripple recorded and SAFE not tripped above 10.5 V true. Magnetometer data recorded → AD-12 decision.

**BB-INT-07 — OAK-D installed.**
- Pass (UT-OAK-01 gates): RGB/depth ≥ 4.5 Hz, gap ≤ 1.0 s; `/dog/found` 4.5–5.5 Hz; detections valid; concurrent USB with both Nanos without resets; preview ≤ 1 Mbit/s.
- **Absence of `/dog/detections_3d` in a no-dog interval is not a failure** (event semantics).

**BB-INT-08 — Pi standalone.**
- Profile `pi_only`; container `--network host` verified; CPU/temperature for 10 min; I²C bus clock recorded.

**BB-INT-09 — MLX90640 installed.**
- Pass (UT-THM-01 gates): 3.6–4.4 Hz, finite ≥ 0.999; configured `i2c_bus`/`address` honoured; init failure exits non-zero.
- Blob baseline false positives recorded. DT-THM-01's 0 % gate is **not** required for commissioning (detector tuning is P4).

**BB-INT-10 — Jetson↔Pi DDS.**
- Measure: discovery time; cross-host rates (thermal on Jetson ≥ 3.6 Hz); latency; clock offset (≤ 10 ms PROPOSED); Wi-Fi drop 30 s → recovery ≤ 10 s and `STALE` reported; bandwidth.
- Prerequisite: the mock two-container test (N-10) passing first.

**BB-INT-11 — Bottom-platform simultaneous (battery power, motors armed in bursts).**
- 30 min soak with periodic bounded wheel motion.
- Pass: every stream meets its individual gate concurrently; zero USB re-enumerations; no throttling; supervisor transitions correct; dashboard live < 5 Mbit/s (PROPOSED).
- Artifacts include resource logs.

**BB-INT-11T — Roof-off dry fit.**
- RPLidar scan rate ≥ 5 Hz (PROPOSED; no repo threshold); XVF3800 power policy verified; audio status 2 Hz; all bottom streams unaffected; final cables used.

**BB-INT-11G — Roof-closure gate.**
- N-14 checklist signed. **No roof installation without it.**

**BB-INT-12/13 — Roof installed.**
- Repeat the 11T checks; mount TFs for lidar and mic measured (#52); scan sanity (static room). Audio: UT-AUD-01 re-run on the installed array (clipping ≤ 0.1 %).

**BB-INT-14 — Complete system.**
- `full_robot_bench` both hosts. All gates concurrently for 30 min.

**BB-INT-15 — Stationary acceptance.**
- 60 min soak (SYS-PLT-1 is not verifiable on the bench; record power draw instead).
- Fault injection: unplug each Nano (inhibit + diag ≤ 1 s), kill `base_bridge` (watchdog ≤ 550 ms), kill supervisor (`base_bridge` inhibits on staleness ≤ 0.3 s), Wi-Fi drop, e-stop latency ≤ 200 ms over 20 trials.
- Pass → ready for Phase 4 floor tests.

### 9.4 Bench scripts that conflict with production nodes

| Bench item | Conflict | Rule |
|---|---|---|
| `sensor_nano_*_bench.launch.py` | Second owner of the Sensor Nano port; second `/battery_state` | Never run with the `sensor_nano` profile; exclusive open enforces it |
| `battery_threshold_test` | Injects `/battery_state` | Software-only; never with a real Sensor Nano bridge or with motors |
| `oakd_unit_bench` (`oakd_bench_publisher`) | Exclusive OAK-D device ownership vs `oakd_dog_detector` | Never concurrent |
| `thermal_unit_bench` | Second I²C reader of the MLX90640 | Never concurrent |
| `audio_capture_bench` | ALSA device and USB control ownership | Never concurrent with `audio_classifier` |
| `run_sensor_test --start-foxglove` | Second `foxglove_bridge` on the same port | One bridge per host |
| Motor harness (direct serial) | Exclusive Motor Nano | Refuses if `base_bridge` holds the port |

---

## 10. Phase −1 Implementation Plan

### 10.1 Revised work-package decomposition

I changed the proposed WP-01…07 as follows:
- The audit/reconciliation package becomes WP-00 and covers only decision capture and tracker updates, because this report is the audit.
- "Motor firmware and drive software" is split into firmware (WP-01), harness (WP-02) and `base_bridge` (WP-03). They have different reviewers, different tests and different hardware gates.
- Safety (WP-05) comes **after** Sensor Nano integration (WP-04), because the supervisor consumes the production battery stream.
- Launch profiles (WP-06) come after the nodes they compose exist, but the loader and contract-test harness can start in parallel.
- The verification suite and visualization become WP-07.
- The freeze becomes WP-08.

```mermaid
flowchart LR
  WP00[WP-00 decisions & tracker] --> WP01[WP-01 Motor FW hardening+provenance]
  WP00 --> WP04[WP-04 Sensor Nano production pkg]
  WP01 --> WP02[WP-02 Motor harness]
  WP01 --> WP03[WP-03 base_bridge hardening]
  WP03 --> WP05[WP-05 Safety supervisor + battery chain]
  WP04 --> WP05
  WP05 --> WP06[WP-06 Commissioning launch + device identity]
  WP03 --> WP06
  WP04 --> WP06
  WP06 --> WP07[WP-07 Integration suite + dashboard + distributed mock]
  WP02 --> WP07
  WP07 --> WP08[WP-08 Docs + config freeze + tag]
```

**Critical path:** WP-00 → WP-04 (L) → WP-05 → WP-06 → WP-07 → WP-08.
**Early hardware gate:** "first motor energization" (BB-INT-03a/b) needs only WP-01 + WP-02 + the N-05 identity subset. It can proceed in parallel with WP-04/05 once those are merged.

### 10.2 Work packages

#### WP-00 — Decisions and tracker reconciliation · Effort XS · P0
1. **Objective.** Record approvals of AD-01…AD-15 and apply the tracker changes.
2. **Rationale.** Several WPs depend on package, ownership and safety decisions.
3. **Scope.** Labels and milestones (§6.2); issue description updates (#7, #11, #20, #43, #44, #45, #46, #50, #51, #52, #53); create N-01…N-14; close #19 as superseded (three-doc rule).
4. **Exclusions.** Any code.
5. **Existing issues.** All of §6.
6. **New issues.** N-01…N-14.
7. **Dependencies.** Your approval.
8. **Files modified.** DISCREPANCY plan, MBSE §5.4 and BRINGUP App. B (GAP-2 superseded only).
9. **New files.** `docs/md/COMMISSIONING_PLAN.md` (skeleton).
10. **Decisions.** All of §14.
11. **Tasks.** As scope.
12. **Regression tests.** None.
13. **Docs.** As above.
14. **Acceptance.** Tracker matches §6/§7; decisions logged in `COMMISSIONING_PLAN.md`.
15. **HW remaining.** None.
16. **Effort.** XS.
17. **PRs.** 1 docs PR (GAP-2 supersession + plan skeleton).
18. **Risks.** Duplicate issues. Mitigation: search before creating.

#### WP-01 — Motor Nano RevB firmware hardening and provenance · Effort M · P0
1. **Objective.** Make the firmware safe for first energization and attributable.
2. **Rationale.** F-02, F-04, F-06 (S1); F-03, F-05, F-07–F-11; #45.
3. **Scope.** N-02 items 1–11; `firmware/BUILD.md`; `firmware/build_firmware.sh` (arduino-cli with pinned FQBN/core/libraries; injects git SHA; outputs hex + SHA-256 + manifest JSON) for **both** Nanos; Sensor Nano `V` identity record (paired `protocol.py` change lands in WP-04).
4. **Exclusions.** PID gains, PWM frequency, hardware WDT.
5. **Existing issues.** #45 (software half).
6. **New issues.** N-02, part of N-13.
7. **Dependencies.** AD-04, AD-08.
8. **Files modified.** `firmware/motor_nano/RevB/ROSArduinoBridge/{ROSArduinoBridge.ino, diff_controller.h, encoder_driver.ino, encoder_driver.h, motor_driver.h, motor_driver.ino, commands.h}`, `firmware/motor_nano/RevB/README.md`, `firmware/sensor_nano/{sensor_nano.ino, README.md}` (identity record + stale path note).
9. **New files.** `firmware/BUILD.md`, `firmware/build_firmware.sh`, `firmware/motor_nano/RevB/test/` (host-compiled parser/PID tests with an Arduino shim).
10. **Decisions.** AD-04 (polarity constants), AD-08.
11. **Tasks.** Safe init → PID reset → parser bounds → atomic reads → command-set flag → `u` validation → limits → `v` → constants → README → warnings → build script.
12. **Regression tests.** Host-side C++ tests (parser overflow, unknown command, `u` edge cases, limits, PID reset-on-stop, encoder sign constants). Compile both FQBNs warning-free. Sensor Nano static_asserts still compile. CRC self-check unchanged.
13. **Docs.** RevB README (pin table = HEAD; bring-up uses the harness), RevA README note "not compatible with RevB PCB".
14. **Acceptance.** All tests green; hashes reproducible from a clean clone.
15. **HW remaining.** BB-INT-03a/b (scope IN pins, watchdog ≤ 550 ms, PWM carrier, PID rate, D13 reset behaviour).
16. **Effort.** M.
17. **PRs.** (a) safety fixes F-02/F-04/F-06 + tests; (b) F-03/F-05/F-07/F-11 + command-set flag; (c) identity + build script + README; (d) Sensor Nano `V` record (paired with WP-04 protocol PR).
18. **Risks.** A behaviour change in PID reset alters the bench feel. Mitigation: tests, plus a 03b comparison against recorded pre-fix data.

#### WP-02 — Motor verification harness · Effort M · P0 (core) / P1 (metrics)
1. **Objective.** Safe, repeatable, evidence-producing motor tests.
2. **Rationale.** F-02, F-43, #51; BB-INT-03a/b need it.
3. **Scope.** N-03 (direct-serial harness + simulated Nano model + metrics + report).
4. **Exclusions.** ROS-path tests (WP-07 `drive_test`).
5. **Existing issues.** #51 (bench half), #45 (measurement tooling).
6. **New issues.** N-03.
7. **Dependencies.** WP-01 PR (c) for `v` (interim `b`).
8. **Files modified.** None.
9. **New files.** `billiebot_integration_tests/` package skeleton + `motor_harness/{cli.py, link.py, safety.py, metrics.py, report.py, sim_nano.py}` + config `motor_harness.yaml` + tests.
10. **Decisions.** AD-10.
11. **Tasks.** Simulated Nano → link (DTR settle, identity, exclusive) → safety/abort engine → subcommands → metrics → report.
12. **Regression tests.** Abort paths; "launch sends no motion"; refresh period ≤ 100 ms; cleanup sequence on SIGINT; refusal on identity mismatch.
13. **Docs.** Harness README; BB-INT-03a/b procedure.
14. **Acceptance.** N-03 criteria.
15. **HW remaining.** BB-INT-03a/b execution.
16. **Effort.** M.
17. **PRs.** (a) package skeleton + sim + link + safety; (b) subcommands + metrics + report.
18. **Risks.** Simulation fidelity. Mitigation: model the firmware from source, including the F-02 behaviour.

#### WP-03 — `base_bridge` hardening · Effort M · P0
1. **Objective.** A trustworthy ROS drive interface.
2. **Rationale.** F-13, F-14, F-16, F-17, F-19, #44 (legacy half).
3. **Scope.** N-04.
4. **Exclusions.** Supervisor logic (WP-05); `twist_mux` (Phase 4).
5. **Existing issues.** #44, #7 (e-stop state publication), #45.
6. **New issues.** N-04.
7. **Dependencies.** WP-01 (identity), AD-03.
8. **Files modified.** `billiebot_base/billiebot_base/base_bridge.py`, `config/base_driver.yaml` (remove the battery block and `use_imu`; add clamps, identity, `battery_source: none`), `launch/base.launch.py`, `package.xml` (`diagnostic_msgs`), `billiebot_bringup/scripts/verify_rung_02.sh` and `billiebot_tests/scripts/run_all_mock_tests.sh` (stop requiring `/battery_state` from base).
9. **New files.** `billiebot_base/test/test_base_bridge.py`, a `MockSerial` upgrade (or a shared `sim_nano` from WP-02), `billiebot_interfaces/msg/EStopState.msg` (or reuse `SafetyStatus` per AD-06).
10. **Decisions.** AD-03, AD-05, AD-06.
11. **Tasks.** Battery removal → clamps/NaN → serial reader thread + diagnostics → DTR settle + identity → exclusive → e-stop state + re-arm → sign validation → tests.
12. **Regression tests.** Kinematics round-trip; clamp; NaN/Inf; timeout zero ≤ 0.6 s; e-stop ≤ 50 ms (mock); re-arm; identity refusal; comm loss → diag ERROR; no `/battery_state` publisher; mock ladder rungs 02/03/06 still pass (GAP-5/6/4 regressions: `publish_tf` false, single EKF).
13. **Docs.** BRINGUP rung 02, VERIFICATION rung 02/TC-05/TC-06 updates.
14. **Acceptance.** N-04 criteria.
15. **HW remaining.** BB-INT-03c latency.
16. **Effort.** M.
17. **PRs.** (a) battery removal + script updates; (b) clamps/NaN + tests; (c) serial thread/identity/diagnostics; (d) e-stop state/re-arm.
18. **Risks.** A threading change introduces races. Mitigation: a single serial-owner thread with a queue, as in `sensor_nano_bridge`.

#### WP-04 — Sensor Nano production integration · Effort L · P0
1. **Objective.** Production-grade Sensor Nano in the robot stack.
2. **Rationale.** #43, #44, F-34, F-23, BLK-01/03/09.
3. **Scope.**
   - New `billiebot_platform_sensors`: move `protocol.py`; extract conversion helpers; production `sensor_nano_bridge`.
   - Diagnostics based on recent rate (≤ 1 s window), not cumulative counts.
   - Reconnect with backoff; exclusive open; identity (`V` record / `S` stream).
   - Battery publication only voltage + NaN fields + `present`.
   - Calibration constants from #44 with provenance comments, marked provisional.
   - Optional AVcc field per AD-09.
   - `sensor_nano.launch.py`.
   - Bench package imports the production modules; bench launches use the production executable.
   - URDF `use_imu` driven by launch args; `imu.xacro` comment fix.
   - `ekf_imu.yaml` (disabled, prepared; not referenced by production).
4. **Exclusions.** EKF IMU fusion enablement; mag/baro consumers.
5. **Existing issues.** #43 (software), #44 (Sensor Nano half), #19 (superseded).
6. **New issues.** Part of N-05.
7. **Dependencies.** AD-02, AD-03, AD-09; WP-01 PR (d).
8. **Files modified.** `billiebot_sensor_tests/{setup.py, package.xml, sensor_nano/*.py imports, launch/sensor_nano_*.launch.py, launch_common.py, config/sensor_bench.yaml}`, `billiebot_description/urdf/{billiebot.urdf.xacro, imu.xacro}`, `billiebot_description/launch/description.launch.py`.
9. **New files.** `billiebot_ws/src/billiebot_platform_sensors/**`, `billiebot_navigation/config/ekf_imu.yaml`.
10. **Decisions.** AD-02, AD-09, AD-12 (defer).
11. **Tasks.** Package scaffold → move protocol + tests (keep 425 tests green) → bridge with recency diagnostics, reconnect, identity → bench rewiring → URDF args → EKF config prepared.
12. **Regression tests.** All existing sensor_tests (count ≥ 425, 0 failures); new bridge tests (pseudo-tty fixture: CRC, malformed lines, disconnect/reconnect, stale diagnostics, identity mismatch); contract test of a single `/battery_state` and `/imu/data` publisher.
13. **Docs.** Sensor Nano README (path fix); sensor_tests README; IMU/battery plan §21 BLK statuses.
14. **Acceptance.** As above + mock profile `sensor_nano` launches.
15. **HW remaining.** BB-INT-04/05/06/06b.
16. **Effort.** L.
17. **PRs.** (a) package + moved protocol/helpers with tests (no behaviour change); (b) production bridge improvements; (c) bench repointing; (d) URDF/EKF prep.
18. **Risks.** Breaking bench reproducibility. Mitigation: PR (a) is a pure move, with identical test counts.

#### WP-05 — Safety supervisor, motion authorization, battery chain · Effort M/L · P0
1. **Objective.** Implement §8.3.
2. **Rationale.** F-20, F-21, F-22, F-25, F-26, BLK-05, #7, #44.
3. **Scope.** N-06 + N-07; `SafetyStatus.msg`; `mission_controller` consumes the supervisor (remove its own threshold; `estopped` from the supervisor; `/set_mode` cannot leave SAFE while `LOW` is latched); `base_bridge` gate.
4. **Exclusions.** Nav2 speed filters; retreat redesign; alert channel (D-6).
5. **Existing issues.** #7, #15, #44, #46 (exclusion half).
6. **New issues.** N-06, N-07.
7. **Dependencies.** WP-03, WP-04, AD-05, AD-06.
8. **Files modified.** `billiebot_interfaces/{CMakeLists.txt, msg/SafetyStatus.msg}` (and remove `BatteryStatus.msg` per AD-06), `billiebot_tests/test/test_interfaces.py`, `billiebot_mission/billiebot_mission/mission_controller.py`, `billiebot_mission/config/mission.yaml`, `billiebot_base/base_bridge.py` (gate), `billiebot_sensor_tests/.../battery_threshold_test.py` (expects supervisor/mission status).
9. **New files.** `billiebot_base/billiebot_base/safety_supervisor.py`, `config/safety.yaml`, tests.
10. **Decisions.** AD-05, AD-06.
11. **Tasks.** Message → supervisor state machine → gate in `base_bridge` → mission consumption → UT-BAT-02B update → tests.
12. **Regression tests.** Every row of the §8.3 behaviour table; boundary 10.5001/10.5000/10.4999; NaN; stale; startup; latch and recovery; profile bypass only in `drive_only`.
13. **Docs.** DISCREPANCY GAP-8 sheet (three-doc rule when closing #7); MBSE MSN-02, PLT-03/04 rows; IMU/battery plan §18 (BLK-05 resolved).
14. **Acceptance.** UT-BAT-02B PASS; all behaviour tests pass in mock.
15. **HW remaining.** BB-INT-03c, 05, 11, 15.
16. **Effort.** M/L.
17. **PRs.** (a) interface; (b) supervisor + tests; (c) `base_bridge` gate; (d) mission consumption + #7 closure docs.
18. **Risks.** Over-inhibition blocks testing. Mitigation: explicit reasons in `SafetyStatus` plus the `drive_only` arm.

#### WP-06 — Commissioning launch architecture and device identity · Effort M · P0
1. **Objective.** Deterministic, minimal, profile-based bring-up.
2. **Rationale.** F-27, F-15, F-28, F-29.
3. **Scope.** N-08 + N-05 (udev template, `check_devices` both Nanos) + commissioning-launch DDS env (`RMW_IMPLEMENTATION`, `CYCLONEDDS_URI`) + recorder + Foxglove whitelist + `drive_test` node.
4. **Exclusions.** Changing production `jetson.launch.py`/`pi.launch.py`/`14_full` (later, after autonomy decisions).
5. **Existing issues.** #46 (exclusion), #49/#17 (excluded), #14 (mitigated).
6. **New issues.** N-05, N-08.
7. **Dependencies.** WP-03/04/05 nodes (the loader can start earlier).
8. **Files modified.** `billiebot_bringup/{CMakeLists.txt, package.xml, udev/, scripts/check_devices.sh, scripts/install_udev_rules.sh}`.
9. **New files.** `launch/{jetson,pi}_commissioning.launch.py`, `launch/_profile_loader.py`, `config/commissioning/**`, `udev/99-billiebot-serial.rules.in`, `test/test_commissioning_launch.py`.
10. **Decisions.** AD-07, AD-11, AD-13.
11. **Tasks.** Loader + schema → profiles → contract tests → udev template → scripts.
12. **Regression tests.** Per-profile node set; single publishers; zero Nav2/mission servers; `require_battery` only in `drive_only`; mock start ≤ 15 s; existing rung verify scripts still pass.
13. **Docs.** VERIFICATION/BRINGUP commissioning section; INSTALLATION §2.2.4 two-Nano update.
14. **Acceptance.** N-08 criteria.
15. **HW remaining.** udev paths measured at BB-INT-02/04.
16. **Effort.** M.
17. **PRs.** (a) loader + profiles + tests; (b) udev template + `check_devices`; (c) recorder/Foxglove hooks.
18. **Risks.** Profile drift from production. Mitigation: profiles may only include existing leaf launches and existing parameters (loader validation).

#### WP-07 — Integration verification suite, distributed mock test, resource monitor, dashboard · Effort L · P0 (00–05 procedures) / P1 (rest)
1. **Objective.** Every BB-INT test executable with scored evidence.
2. **Rationale.** §9; F-29, F-35, F-36, F-37.
3. **Scope.** N-09, N-10, N-11, N-12; procedures in `COMMISSIONING_PLAN.md`; result template `COMMISSIONING_RESULTS.md`.
4. **Exclusions.** Floor/mobile tests.
5. **Existing issues.** #35 (dashboard thermal decision), #20 (commissioning preview), #53 (checklist).
6. **New issues.** N-09…N-12, N-14.
7. **Dependencies.** WP-02, WP-06.
8. **Files modified.** `billiebot_sensor_tests/common/*` (only if small hooks are needed).
9. **New files.** `billiebot_integration_tests/{registry.py, analyzers/*, procedures/*, fault_inject/*}`, `billiebot_base/billiebot_base/resource_monitor.py` (or in integration tests), `billiebot_bringup/foxglove/commissioning.json`, `docker/compose.distributed-mock.yml`, `billiebot_bringup/config/chrony/*.conf` (template).
10. **Decisions.** AD-10.
11. **Tasks.** Registry → analyzers → procedures 00–05 (P0) → 06–15 → distributed mock → monitor → dashboard.
12. **Regression tests.** Dry run of every registry entry against mock profiles; a manifest contains required fields; PASS impossible without artifacts; the layout contract test; two-container DDS test.
13. **Docs.** Procedures; FOXGLOVE_GUIDE commissioning section.
14. **Acceptance.** N-09…N-12 criteria (mock halves).
15. **HW remaining.** All BB-INT executions.
16. **Effort.** L.
17. **PRs.** (a) registry + analyzers + 00–05 procedures; (b) 06–15 procedures + fault injection; (c) distributed mock; (d) monitor + dashboard.
18. **Risks.** Scope creep into autonomy. Mitigation: registry restricted to BB-INT IDs.

#### WP-08 — Documentation, configuration freeze, baseline tag · Effort S/M · P0 (freeze) / P1 (docs)
1. **Objective.** A reproducible, documented baseline.
2. **Rationale.** F-39, F-36, #50.
3. **Scope.** N-13 (`phase_minus1_check.sh`, optional CI workflow, pip constraints); documentation updates (table below); tag `commissioning-v0.1.0` after the §15 gate.
4. **Exclusions.** Bulk MBSE/IBD refresh (P4).
5. **Existing issues.** #50 (P1 half), #45 (provenance docs).
6. **New issues.** N-13.
7. **Dependencies.** WP-01…07.
8. **Files modified.** See the table below.
9. **New files.** `scripts/phase_minus1_check.sh`, `.github/workflows/ci.yml` (optional), `billiebot_ws/constraints.txt`.
10. **Decisions.** AD-14, AD-15.
11. **Tasks.** As scope.
12. **Regression tests.** Full suite in a clean container.
13. **Docs.** See table.
14. **Acceptance.** §15 mandatory items checked.
15. **HW remaining.** All P2.
16. **Effort.** S/M.
17. **PRs.** (a) check script/CI; (b) docs; (c) tag (manual, after review).
18. **Risks.** Docs lag code. Mitigation: each earlier WP PR carries its own doc delta; WP-08 is reconciliation only.

### 10.3 Documentation update plan

| Document | Update | WP |
|---|---|---|
| `firmware/motor_nano/RevB/README.md` | Pin table = HEAD; polarity in firmware; harness procedure; identity/build | 01 |
| `firmware/motor_nano/RevA/README.md` | "Not compatible with RevB PCB wiring" | 01 |
| `firmware/sensor_nano/README.md` | Paths after the move; identity record; AVcc note | 01/04 |
| `firmware/BUILD.md` (new) | Toolchain pins, build, flash, record hash | 01 |
| `MEASURE_ME.md` | Remove the A4/A5 rewire and ROS-sign flipping; battery section → Sensor Nano config + BB-INT-05; add ticks/rev marked-rotation; separate stationary vs floor items | 04/08 |
| `billiebot_base/config/base_driver.yaml` comments | Remove one-Nano text | 03 |
| `billiebot_description/urdf/*.xacro` | Remove A4/A5 comments; `use_imu` meaning | 04 |
| `INSTALLATION_AND_SETUP.md` §2.2.4, App. A/D | Two Nanos, udev template, chrony, interface pinning, RMW in launch | 06/07 |
| `VERIFICATION.md`, `BRINGUP_LADDER_ANALYSIS.md` | Commissioning profiles section; rung 02 battery removal; App. B GAP-2 superseded | 00/03/06 |
| `BillieBot_System_Design.md` §4.1, §4.2, §5.2 | Two Nanos, `/imu/data` owner, plain rclpy base bridge, Nano power source resolved | 08 (#50) |
| `MBSE_SYSTEM_DECOMPOSITION.md` | MOB/PLT/MSN rows; two-Nano blocks; §5.4 GAP-2 | 00/05/08 |
| `DISCREPANCY_RESOLUTION_PLAN.md` | GAP-2 superseded; GAP-8 resolved (at WP-05); GAP-3 per AD-06 | 00/05 |
| `BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md` §21 | BLK statuses; record the #44 calibration values and UT-BAT-01/02, UT-IMU-01/02 outcomes (from your records) | 04 |
| `COMMISSIONING_PLAN.md`, `COMMISSIONING_RESULTS.md` (new) | Authoritative procedures / results | 00/07 |

**Authoritative sources:**

| Concern | Authority |
|---|---|
| System requirements | `BillieBot_System_Design.md` §2 (SYS-*), plus MBSE §2.3 (L2) |
| Hardware architecture | System Design §3–4 (after #50), plus the as-built record from #53 |
| Software architecture | MBSE IBD-03 (after refresh); in the interim, the commissioning launch contract tests |
| Electrical interfaces | Firmware headers + README pin tables; PCB files (to be added to the repo — recommended) |
| ROS interfaces | `billiebot_interfaces` + launch contract tests |
| Firmware config | `firmware/` + `BUILD.md` manifest |
| Verification procedures | `COMMISSIONING_PLAN.md` (BB-INT); bench plans (UT/DT) |
| Calibration parameters | Production YAML (§8.5) with provenance comments |
| Verification results | `COMMISSIONING_RESULTS.md` + result directories |
| Issue tracking | GitHub |

### 10.4 Prioritization summary

| Priority | Items |
|---|---|
| **P0** | F-02, F-04, F-06 firmware fixes; firmware build provenance (#45 SW); harness core (N-03); `base_bridge` legacy battery removal, clamps, identity, exclusive open (N-04); two-Nano identity (N-05); supervisor + motion gate + e-stop state + re-arm (N-06, #7); battery chain incl. BLK-05 and calibration propagation (N-07, #44); Sensor Nano production bridge (#43 SW); commissioning profiles excluding autonomy (N-08, #46 exclusion); BB-INT-00…05 procedures; hardware-independent suite green; baseline tag |
| **P1** | F-03, F-05, F-07, F-08, F-11; Sensor Nano diagnostics recency, reconnect, AVcc self-measure (AD-09); OAK-D `tryGet` and capture timestamps; thermal #47 + fail-loud; URDF `use_imu`/mount args; `ekf_imu.yaml` prepared; DDS interface pinning, RMW in launch, chrony (N-10); distributed mock test; resource monitor; commissioning dashboard (N-12, #20); CI (N-13); BB-INT-06…15 procedures; docs (#50 P1 half, #15 decision); teleop with deadman design (#51) |
| **P2** | All physical measurements: #53, AVcc/divider on the installed path, IN-pin behaviour/pull-downs, watchdog/PWM/PID-rate scope, ticks/rev, IMU convention/covariance/mag interference, USB paths, network performance, soak, fault recovery, mount TFs (stationary #52) |
| **P3** | Loaded wheel radius/separation, EKF IMU fusion enablement, odometry covariance/EKF tuning, teleop driving, `retreat_server` redesign (#46 fix), Nav2 tuning, OAK-D latency compensation |
| **P4** | #8, #9, #10, #11, #13, #14 (fix), #17, #18, #48, #49, DT-THM-01 detector tuning, DT-OAK-01/DT-AUD-01 formal acceptance, DT-AUD-02, NoIR, speaker, cognition/reporting |

**What each P0 protects:**
- *Firmware fixes:* first energization (unsafe).
- *Provenance:* attributing all motor evidence (invalid otherwise).
- *Harness:* BB-INT-03b (unsafe and unmeasurable without it).
- *Base hardening:* BB-INT-03c (unsafe); battery data validity (invalid).
- *Identity:* BB-INT-04 onward (invalid or unsafe).
- *Supervisor/battery:* any battery-powered motion (BB-INT-06b/11+), unsafe.
- *Profiles:* BB-INT-03c…15 (impossible with production launches; unsafe because autonomy sources would be live).

**Gates by milestone:**
- **Mechanical assembly:** no software P0 blocks it. Hardware *decisions* AD-08 (IN-pin pull-downs / motor-rail switch) and AD-09 (Nano power source) must be made **before wiring the harness**. Plan cable routes for the roof devices (BB-INT-11T).
- **First motor energization (BB-INT-03b):** WP-01 PR (a)+(c), WP-02, the motor half of N-05, a current-limited PSU and a kill switch.
- **First integrated software test (BB-INT-03c/04):** WP-03, WP-04, WP-05, WP-06.
- **Battery-powered motion (BB-INT-06b/11):** BB-INT-05 PASS.

---

## 11. Hardware-Independent Verification Plan

All of this runs in the `billiebot-dev` image with `billiebot_ws` mounted at `/ws` (the existing convention). Results are written to a mounted volume. Every result is labelled with its evidence class. **None of it marks a hardware requirement as verified.**

| Layer | Tests | Tooling | Evidence |
|---|---|---|---|
| 1 Build | `colcon build` all packages (11 today; 13 after WP-02/04); `arduino-cli compile` both firmwares × both FQBNs, warnings-as-errors; hex SHA-256 stable across two clean builds | `phase_minus1_check.sh` | UT |
| 1 Unit | Firmware parser/PID host tests; Sensor Nano protocol (existing 425 tests, moved); `base_bridge` kinematics/clamp/NaN/timeout/e-stop/re-arm/identity; supervisor state machine (all §8.3 rows, 10.5 V boundaries, NaN, stale, startup, latch, hysteresis); harness abort engine; profile loader schema | pytest, g++ shim | UT |
| 2 Simulated serial | `sim_nano` (firmware model incl. DTR delay, watchdog, F-02 behaviour) behind a pty for `base_bridge` and the harness; Sensor Nano pty stream with CRC errors, truncation, disconnect/reconnect, wrong-device stream | `pty` fixtures | MK |
| 2 Launch contracts | Per profile: node set; **publisher count = 1** on `/cmd_vel`, `/battery_state`, `/imu/data`, `/odom`; one `odom→base_link` broadcaster; 0 Nav2/mission action servers; `require_battery` policy; DDS env set | `launch_testing` | MK |
| 2 Interface contracts | `SafetyStatus` fields/constants; `test_interfaces.py` updated (`BatteryStatus` removed or kept per AD-06) | pytest | UT |
| 2 TF structure | xacro render for each profile's `use_*` args → `check_urdf`; required frames present (`imu_link` when the Sensor Nano is enabled; no `laser_frame` when the lidar is absent); frame IDs used by nodes ∈ URDF | pytest + `xacro` | UT |
| 2 Fault injection (mock) | Kill `base_bridge` (sim watchdog stops); kill supervisor (gate inhibits ≤ 0.3 s); unplug pty (diag ERROR, inhibit, reconnect); stale battery; second `/cmd_vel` publisher (contract test fails) | pytest + launch | MK |
| 3 Distributed mock | Two containers `.100`/`.101` on a bridge network; unmodified `cyclonedds.xml`; Jetson `bottom_platform` (mock) + Pi `thermal` (mock); cross-host rate ≥ 95 % of local; netem 5 % loss / 100 ms; 30 s disconnect → recovery ≤ 10 s; `STALE` reported | docker compose + analyzer | MK |
| 3 Full mock integration | `full_robot_bench` mock on both containers, 15 min; all registry dry-runs produce manifests; dashboard whitelist contract | integration suite | MK |
| Regression | Existing mock ladder (rungs 01–14) and `run_all_mock_tests.sh` (after the TC-05 update); GAP-5/6/4/11/16/20 closure checks re-run | existing scripts | MK |

**Distinction from physical acceptance:**
- The two-container test proves configuration, discovery, QoS and staleness logic.
- It does **not** prove Wi-Fi throughput, router behaviour, interface selection on the real Jetson (`l4tbr0`, etc.) or clock sync. Those are BB-INT-10.

---

## 12. Deferred Hardware and Mobile Verification

| Item | Why it can't be done pre-hardware | Phase / test | Priority |
|---|---|---|---|
| IN-pin state across reset, DTR and power sequencing; need for pull-downs | Depends on L298N module input circuitry and PCB | 03a/03b | P2 |
| Watchdog PWM-off latency, PWM carrier, actual PID rate, D13 reset behaviour | Needs scope / logic analyzer | 03b | P2 |
| Motor direction and encoder polarity with HEAD firmware | Physical | 03a/03b | P2 |
| PID response (rise/settle/overshoot/steady-state error) on suspended wheels; no gain changes without this data | Physical | 03b | P2 |
| Encoder ticks/rev (marked rotation; stationary) | Physical | 03a | P2 |
| Divider ratio and **AVcc on the installed power path**; SAFE propagation | Physical; power-path dependent (F-23) | 01/05 | P2 |
| USB by-path values, enumeration and reconnection | Physical topology | 02/04 | P2 |
| IMU mount transform; orientation convention (BLK-14); stationary covariance (BLK-15) | Installed mount | 06 | P2 |
| Magnetometer and battery-sense interference from motors (BLK-13) | Motors + IMU | 06b | P2 |
| Sensor mount TFs (OAK-D, thermal incl. tilt, lidar, mic) | Installed geometry | 07/09/12/13 | P2 |
| Cross-host network performance, clock offset | Real network | 10 | P2 |
| Power/thermal stability, USB stability under load, soak | Real system | 11/14/15 | P2 |
| Physical fault recovery (unplug, kill, Wi-Fi drop) | Real system | 15 | P2 |
| As-built power inspection (#53) | Physical | 01 (before 11G) | P2 |
| **Effective** wheel radius under load, wheel separation (contact patches), UMBmark/straight-line calibration | Needs floor contact | Phase 4 | P3 |
| EKF IMU fusion enablement | Needs BLK-13/14/15 data + floor validation | Phase 4 | P3 |
| Odometry covariance, EKF tuning, AMCL convergence | Floor | Phase 4 | P3 |
| Teleop smoothness (SYS-PLT-4 "smooth teleop 15 min") | Floor | Phase 4 | P3 |
| Nav2, retreat, approach, near-dog speed, patrol, DoA response | Autonomy | Phase 5 | P4 |

**Conditions for enabling production IMU fusion (P3):**
1. BLK-14 convention determined on the installed robot, and a REP-103 sign test passes for roll, pitch and yaw.
2. Mount TF measured.
3. Covariances from ≥ 10 min stationary data plus a motion test.
4. BLK-13 data shows heading disturbance within the bound chosen in AD-12. Otherwise use `IMUPLUS` and fuse only `vyaw` (angular velocity z) initially.
5. Floor A/B test: yaw drift over a measured loop improves vs odometry-only.

---

## 13. Risk Register

| ID | Description | Cause | Consequence | L | S | Mitigation | Subsystem | Phase | Residual |
|---|---|---|---|---|---|---|---|---|---|
| R-01 | Uncommanded motion at reset or power-up | IN pins undriven (F-04), ENA jumpered | Wheel spin, finger/cable hazard | M | H | Firmware safe init; pull-downs (AD-08); kill switch; VMOT on only after bridge healthy; wheels suspended | Drive | 03 | L |
| R-02 | Full-duty burst on resume | Stale PID output (F-02) | Sudden spin | M | H | Firmware fix; harness sends `r`; procedure: never apply VMOT with an active command | Drive | 03 | L |
| R-03 | Motor driver opens the Sensor Nano or vice versa | Identical CH340 by-id (F-15) | Garbage odometry/battery; wrong device reset | H | H | udev by-path + protocol identity + exclusive open | Platform | 04+ | L |
| R-04 | SAFE trips far too late | Nominal calibration (F-22) / AVcc shift (F-23) | Over-discharge below 9.9 V | H (if not fixed) | H | N-07 + BB-INT-05 on the installed path; AVcc self-measure | Battery | 05, 11 | L-M |
| R-05 | Positive-feedback runaway | Encoder/motor polarity mismatch after any rewire | Saturated motor | L (fixed in HEAD) | M | Harness sign-agreement abort; polarity constants | Drive | 03 | L |
| R-06 | Hidden motion source active during bench | Nav2/retreat launched; Foxglove goal | Unexpected motion | M | H | Profiles exclude; launch tests; supervisor | Safety | 03c+ | L |
| R-07 | E-stop latency > 200 ms | Serial reads block the executor (F-16) | SYS-PLT-5 violated | M | M | Serial reader thread; measure at 03c/15 | Drive | 03c | L |
| R-08 | Roof closed with an unresolved bottom-platform fault | Sequencing | Costly disassembly | M | M | BB-INT-11T dry fit + 11G gate | Mechanical | 11–12 | L |
| R-09 | USB instability with 4 Jetson USB devices + motor EMI | Shared hub, cable routing, PWM noise | Device resets, data loss | M | M | 06b/11 monitoring of kernel USB resets; ferrites/routing; powered hub for OAK-D if needed (design §4.1) | Jetson I/O | 07, 11 | M |
| R-10 | Brownout of compute on motor transients | Shared bus impedance (#53) | Jetson/Pi reset | L-M | H | As-built inspection; bulk cap; record sag at 06b | Power | 01, 06b | M |
| R-11 | Evidence not attributable | No firmware provenance (F-09) | Invalid results | H (now) | M | Build manifest + `v` identity + manifest in every result | All | All | L |
| R-12 | Bench and production divergence | Bridge duplicated across packages | Bench PASS ≠ production | M | M | WP-04 move with identical tests | Sensor Nano | 04+ | L |
| R-13 | Cross-host stamps inconsistent | No clock sync (F-37) | Bad fusion/TF, misleading latency | H | M | chrony + offset check | Distributed | 10 | L |
| R-14 | DDS binds the wrong interface | `autodetermine` (F-28) | No cross-host comms | M | M | Pin the interface; BB-INT-10 | Distributed | 10 | L |
| R-15 | Remote visualization bandwidth saturates Wi-Fi | Raw topics to Foxglove | Laggy UI, DDS congestion | M | L | Whitelist + previews (#35 rule) | Viz | 11+ | L |
| R-16 | Calibration lost or duplicated | Values only in #44 | Wrong constants reused | H | M | Single authoritative YAML with provenance | Battery | 05 | L |
| R-17 | Scope creep into autonomy | Many open autonomy GAPs | Delay | M | M | P4 labelling; registry limited to BB-INT | Program | −1 | L |
| R-18 | `retreat_server` crash or motion if invoked | `asyncio.sleep` + direct `/cmd_vel` (F-24) | Short reverse pulse; misleading result | L (excluded) | M | Excluded; P3 redesign | Mission | — | L |

L = likelihood, S = severity (H/M/L).

---

## 14. Architecture Decisions Requiring Your Approval

| ID | Problem | Alternatives | Pros / cons | **Recommendation** | Rationale | Consequences | WPs |
|---|---|---|---|---|---|---|---|
| **AD-01** | Physical sequence | (a) as proposed; (b) split 03 into a/b/c, PSU first spin, add 06b, 11T, 11G | (a) simpler, but first spin with no battery chain and roof-closure risk; (b) more steps, each layer isolated | **(b)** | Safety layering; roof inaccessibility | Procedures for 7 extra steps | 07 |
| **AD-02** | Sensor Nano production home | (a) `billiebot_base`; (b) new `billiebot_platform_sensors`; (c) leave in sensor_tests | (a) no new package, but couples two devices; (b) clean dependency direction, one more package; (c) production depends on the test package (worst) | **(b)** | Cohesion, testability, tests → production direction | Bench imports change | 04 |
| **AD-03** | `/battery_state` owner | (a) Sensor Nano sole; (b) Motor Nano | (b) A0 unconnected on RevB; no AVcc data | **(a)**; delete the legacy Motor Nano path | Intended architecture; evidence exists only for (a) | Rung-02 verify and mock TC-05 change | 03, 04 |
| **AD-04** | Polarity ownership | (a) firmware constants (HEAD approach); (b) harness rewiring; (c) ROS signs | (c) can't fix the internal PID; (b) PCB rework | **(a)**, with named constants; ROS signs fixed at +1 and validated | PID closes in firmware | MEASURE_ME rewrite | 01, 03 |
| **AD-05** | Motion authorization and arbitration | (a) supervisor + `base_bridge` gate, launch exclusivity now, `twist_mux` in Phase 4; (b) `twist_mux` locks only; (c) gate only in `base_bridge` params | (b) lock-timeout semantics need verification and don't cover the battery cleanly; (c) no single safety view | **(a)** | Last software stage enforces; minimal for the bench | New node + message | 03, 05, 06 |
| **AD-06** | Safety interface / GAP-3 | (a) new `SafetyStatus.msg`, delete `BatteryStatus.msg`; (b) repurpose `BatteryStatus.msg`; (c) Bool topic only | (c) no reasons; (b) misnamed | **(a)** | One data contract + one decision contract | #15 closed via the three-doc rule | 05 |
| **AD-07** | Nano identity | (a) udev by-path symlinks + protocol identity + exclusive; (b) replace one Nano with a serial-numbered USB-UART; (c) by-path only | (b) hardware change; (c) no wrong-firmware protection | **(a)**; (b) optional later | Turns mis-binding into refusal | Port labelling discipline | 01, 03, 04, 06 |
| **AD-08** | Motor-input hardware safety | (a) add 10 kΩ pull-downs on IN1–IN4 + motor-rail switch; (b) switch only; (c) neither | (a) covers bootloader and unpowered states | **(a)**, if the PCB permits; at minimum (b), before 03b | F-04/F-42 can't be fully fixed in firmware | PCB rework or harness mod | 01 / HW |
| **AD-09** | Battery ADC reference and Nano supply | (a) calibrate per installed path; (b) firmware bandgap AVcc measurement reported in the `B` record; (c) internal 1.1 V reference + new divider (HW) | (a) fragile to supply changes; (b) protocol change, ~1–2 % residual after one-time bandgap calibration; (c) hardware change | **(a) now + (b) in WP-04**, and decide the Nano power source (USB vs buck) explicitly | AVcc depends on the supply path (F-23) | `protocol.py` and firmware change together | 01, 04 |
| **AD-10** | Integration test home | (a) new `billiebot_integration_tests` reusing `sensor_tests.common`; (b) extend sensor_tests; (c) extract `billiebot_test_common` first | (b) breaks its one-sensor scope; (c) extra churn | **(a)**; (c) later only if needed | Scope separation, motor-capable code isolated | New package | 02, 07 |
| **AD-11** | Launch architecture | (a) two commissioning launches + profile YAML; (b) add flags to `jetson.launch.py`/`pi.launch.py`; (c) one launch per profile | (b) risks production regressions; (c) duplication | **(a)** | Reuses leaf launches; production untouched | Loader to maintain | 06 |
| **AD-12** | BNO055 fusion mode | NDOF vs IMUPLUS | NDOF needs a clean magnetic environment | **Defer** to BB-INT-06b data; default proposal IMUPLUS for production | Motor/speaker magnetics (BLK-13) | Firmware define + status check | 04 / P2 |
| **AD-13** | Out-of-scope hardware in launches | (a) exclude via commissioning profiles, production untouched; (b) remove from production launches now | (b) pre-empts decisions D-4 and #49 | **(a)** | Avoids premature architecture changes | — | 06 |
| **AD-14** | CI | (a) local script mandatory + GitHub Actions optional; (b) CI mandatory | (b) cost/maintenance, and arm64 not needed | **(a)**, recommend enabling CI | Reproducibility with low overhead | — | 08 |
| **AD-15** | Baseline tag | `commissioning-v0.1.0` annotated tag after the §15 gate vs none | Tag gives traceability | **Tag** (annotated, with the firmware hashes in its message); bump the minor version for each re-baseline during Phases 0–3 | Ties evidence to code | Release discipline | 08 |

Pending sponsor decisions carried from DISCREPANCY §5.2: **D-1** (#18), **D-2** (#15, see AD-06), **D-3** (#9), **D-4** (#20/#49), **D-5/D-6** (#8). Only D-2 is needed for Phase −1.

---

## 15. Phase −1 Exit Criteria (Phase 0 entry gate)

**Mandatory (M)** items must all be checked. **Desirable (D)** items are recommended. No hardware-dependent item may be marked PASS here.

| # | Criterion | M/D | Evidence |
|---|---|---|---|
| 1 | This audit approved; AD-01…AD-15 decided and recorded | M | `COMMISSIONING_PLAN.md` decision log |
| 2 | Commissioning scope documented (in/out: NoIR, speaker, treat, cognition out) | M | Plan |
| 3 | Existing issues reconciled per §6 (descriptions updated, splits created, #19 superseded via the three-doc rule) | M | Tracker |
| 4 | New issues N-01…N-14 created (or merged into equivalents); labels and milestones created | M | Tracker |
| 5 | Motor Nano P0 firmware fixes (F-02, F-04, F-06) + identity `v` + polarity constants merged; README matches HEAD | M | PR + host tests |
| 6 | Both firmware images compile warning-free from a clean clone with pinned toolchain; SHA-256 recorded; build reproducible twice | M | `phase_minus1_check.sh` output |
| 7 | Motor harness core (identify, encoders, bounded pwm/step, all aborts, safe cleanup) with simulator tests; "no motion on launch" proven | M | Tests |
| 8 | `base_bridge`: legacy battery removed, clamps + NaN rejection, identity + DTR settle, exclusive open, e-stop state + re-arm, serial diagnostics | M | Tests |
| 9 | Sensor Nano production package; bench uses it; ≥ 425 prior tests still pass; recency diagnostics; reconnect | M | Tests |
| 10 | Single authoritative `/battery_state` publisher in every profile (contract test); calibration constants in production YAML with provenance, marked provisional | M | Launch tests |
| 11 | Supervisor + gate implement every §8.3 row; UT-BAT-02B **PASS** (mock); mission consumes the supervisor (#7) | M | Tests |
| 12 | Commissioning profiles for every BB-INT test; Nav2/mission/NoIR/speaker excluded; publisher-count contracts pass | M | Launch tests |
| 13 | Two-Nano udev template + `check_devices.sh` covering both Nanos + lidar | M | Script tests (mock) |
| 14 | BB-INT-00…05 procedures, scripts and analyzers complete and dry-run against mock | M | Registry dry-run |
| 15 | BB-INT-06…15 procedures complete (scripts may be partial for 12–15) | D (M before Phase 1 ends) | Plan |
| 16 | All hardware-independent tests (§11 layers 1–2) passing in `billiebot-dev` | M | Script output |
| 17 | Distributed two-container mock test passing | D (M before BB-INT-10) | Output |
| 18 | Commissioning Foxglove layout + whitelist contract test | D | Test |
| 19 | Resource monitor | D (M before BB-INT-11) | Test |
| 20 | Known physical verification dependencies documented (§12) | M | Plan |
| 21 | Architecture/config docs updated per §10.3 (System Design two-Nano corrections; MEASURE_ME; READMEs) | M (items touched by P0 WPs); D (the rest) | PRs |
| 22 | #44 calibration values and UT-BAT-01/02, UT-IMU-01/02 outcomes transcribed into the repo with their provenance | M | Doc PR |
| 23 | CI workflow | D | Workflow run |
| 24 | Reproducible software baseline: annotated tag `commissioning-v0.1.0` on the commit that passed items 5–16, with firmware hashes in the tag message | M | Tag |
| 25 | Hardware decisions AD-08 (pull-downs/kill switch) and AD-09 (Nano supply) made before harness wiring | M (for mechanical wiring) | Decision log |

**Sub-gates:**
- **Mechanical assembly may start once items 1, 2 and 25 are done.**
- First motor energization (BB-INT-03b) needs items 5, 6, 7, the motor half of 13, plus a PSU and kill switch.
- Integrated tests (BB-INT-03c+) need the full gate.

---

## 16. Recommended Immediate Next Actions

1. **Review this report and decide AD-01…AD-15** (especially AD-02, AD-03, AD-05, AD-06, AD-08, AD-09). Record the decisions.
2. **Hardware decisions before wiring:** confirm whether the motor PCB has, or can take, IN1–IN4 pull-downs. Fit an operator-reachable motor-rail switch. Choose the USB or buck supply for each Nano. Assign and label the Jetson USB ports. Plan the roof cable routes. Add the KiCad files to the repo if possible.
3. **Transcribe the evidence that currently lives outside the repo:**
   - #44 divider/AVcc values;
   - UT-BAT-01/02 and UT-IMU-01/02 outcomes;
   - the post-`3292ff0` motor test, if one was done. If it wasn't, plan it as BB-INT-03a/b.
4. **WP-00:**
   - create labels and milestones;
   - update the descriptions of #7, #11, #20, #43, #44, #45, #46, #50, #51, #52, #53;
   - create N-01…N-14;
   - supersede #19 (three-doc PR).
5. **Authorize coding agents for WP-01 PR (a)** (F-02/F-04/F-06 + host tests) and **WP-04 PR (a)** (pure move of the Sensor Nano protocol into `billiebot_platform_sensors`, identical test count) in parallel. Both are small, isolated and have objective acceptance.
6. Then WP-02 and WP-03 in parallel → WP-05 → WP-06 → WP-07 → WP-08, one PR per listed boundary. Each PR runs `phase_minus1_check.sh` in `billiebot-dev` and follows the branch → PR → merge workflow.
7. After WP-01 + WP-02 merge, you may start **BB-INT-00 → 01 → 02 → 03a → 03b** on the bench (PSU, wheels suspended) while WP-03…07 continue.
8. Hold the full Phase 0 gate review against §15. Tag `commissioning-v0.1.0`. Proceed to BB-INT-03c onward.

