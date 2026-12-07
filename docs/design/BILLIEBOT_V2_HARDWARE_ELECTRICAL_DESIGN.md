# BillieBot V2 — Hardware and Electrical Design

**Status: Revision 2 — Approved Hardware and Electrical Design** (owner approval of the Revision 2 errata, 2026-12-06; PR #62. Revision 1 approved 2026-12-05; PR #61), with **Revision 2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline** (accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113)

> **Revision 2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline**
> (prepared in EBR Prompt 5; accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113). It changes only references to
> documents that were removed from the repository or relocated during the EBR documentation cleanup
> (§1.6). No requirement, decision, value, verification obligation or design content is changed.

> **Revision 2** is a limited documentation correction of the approved Revision 1. It applies
> ERR-HW-01 (Figure 18 connector-handling correction), ERR-HW-02 (battery measurement evidence and
> ADC reference provenance) and SRB-02 (logic supply voltage interpretation), with the associated
> consistency and document-control updates. The approved hardware architecture, the as-built
> configuration and the DD-01 disposition are **unchanged**; Revision 2 is not a new architecture
> approval and not a physical qualification event.
>
> Revision 1 was approved by the owner as the authoritative description of the BillieBot V2 hardware
> and electrical design, following resolution of the final independent engineering review actions
> HRF-01 through HRF-06. Approval establishes the documented hardware baseline and authorizes its use
> as the basis for the V2 system and software design. It does **not** establish physical
> verification, electrical qualification, commissioning approval or authorization to energize or
> operate the hardware. Outstanding verification obligations (Appendix A) and applicable safety
> prerequisites (§19.4) remain binding.
>
> Revision 1 integrates the owner-confirmed as-built configuration, the owner's disposition of the
> Revision 0 findings, design decision **DD-01** and the independent review actions HR-01 to HR-12
> and HRF-01 to HRF-06. The owner has decided to **retain the as-built V2 hardware**; this document
> describes it, records its limitations and lists the verification that remains. It is not a
> redesign. Nothing here authorizes energizing hardware, flashing firmware, changing configuration
> or modifying the PCB. The **Motor power isolation rule** in
> [`firmware/README.md`](../../firmware/README.md#motor-power-isolation-rule) remains in force.

---

## Contents

1. [Document control and scope](#1-document-control-and-scope)
2. [System overview](#2-system-overview)
3. [Hardware inventory and V2 scope](#3-hardware-inventory-and-v2-scope)
4. [Mechanical arrangement and coordinate frames](#4-mechanical-arrangement-and-coordinate-frames)
5. [System electrical architecture](#5-system-electrical-architecture)
6. [Power distribution, power budget and protection](#6-power-distribution-power-budget-and-protection)
7. [Compute and microcontrollers](#7-compute-and-microcontrollers)
8. [Motor drive](#8-motor-drive)
9. [Motor Interconnect PCB RevA](#9-motor-interconnect-pcb-reva)
10. [Motor Nano pin allocation](#10-motor-nano-pin-allocation)
11. [Sensor Nano assembly](#11-sensor-nano-assembly)
12. [Battery voltage measurement](#12-battery-voltage-measurement)
13. [IMU and barometer](#13-imu-and-barometer)
14. [Perception sensors](#14-perception-sensors)
15. [Audio](#15-audio)
16. [Network](#16-network)
17. [Master connectivity table](#17-master-connectivity-table)
18. [Cables and harnesses](#18-cables-and-harnesses)
19. [Electrical safety](#19-electrical-safety)
20. [Configuration and calibration parameters](#20-configuration-and-calibration-parameters)
21. [Verification evidence](#21-verification-evidence)
22. [Discrepancies](#22-discrepancies)
23. [References](#23-references)
24. [Hardware facts the software design must accommodate](#24-hardware-facts-the-software-design-must-accommodate)
25. [Internal consistency review](#25-internal-consistency-review)
26. [Disposition of the Revision 0 findings and review actions](#26-disposition-of-the-revision-0-findings-and-review-actions)
- [Appendix A — Verification obligations and questionnaire disposition](#appendix-a--verification-obligations-and-questionnaire-disposition)
- [Appendix B — Figure index](#appendix-b--figure-index)
- [Appendix C — Derivations](#appendix-c--derivations)

---

## 1. Document control and scope

### 1.1 Identification

| Field | Value |
|---|---|
| Document | `docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md` |
| Revision | **2 — Approved Hardware and Electrical Design** (limited errata revision of Revision 1); **2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline** (reference updates only; accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113) |
| Date | 2026-12-06 (Revision 2 approved; Revision 2.1 administrative amendment accepted); Revision 1 approved 2026-12-05 |
| Repository baseline | `main` at `284df1e` (PR #60 merged); Revision 0 at `d532584` |
| CAD-to-ROS baseline | tag `billiebot-cad-ros-baseline-v1.0.0` → `96348de`; Onshape "BillieBot – ROS Geometry Mass Baseline V2.1"; guard mode `ebr-strict` (all unchanged) |
| PCB | Motor Interconnect PCB **RevA** (KiCad 10.0.5 source in [`hardware/electrical/motor_interconnect_pcb/RevA/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md)); owner-confirmed installed |
| Firmware | Motor Nano **RevB** family ([`firmware/motor_nano/RevB/`](../../firmware/motor_nano/RevB/README.md)); Sensor Nano [`firmware/sensor_nano/sensor_nano.ino`](../../firmware/sensor_nano/README.md) |
| Supersedes | Revision 1 (and Revision 0). The V1 documents (`docs/md/BillieBot_System_Design.md`, the V1 wiring PDFs) remain **Historical** inputs; they are neither archived nor modified by this design. *Revision 2.1:* `docs/md/BillieBot_System_Design.md` was later removed from the active repository by EBR Prompt 5 and is cited as a historical reference at commit `30073c4` (§23) |
| Approval | Revision 1: **approved by the owner on 2026-12-05**, under the owner's conditional authorization (Prompt 2C), after resolution of the final independent review actions HRF-01 to HRF-06; merged through PR #61. Revision 2: the errata ERR-HW-01 and ERR-HW-02 and the review correction SRB-02, **approved by the owner on 2026-12-06** under the Prompt 3C authorization, merged with the approved V2 System and Software Design through PR #62. Revision 2.1: administrative amendment accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113, after independent review; it is not a substantive revision. These are the owner's document approvals, not independent GitHub reviewer approvals |
| Approval scope | The authoritative description of the V2 hardware and electrical design and the basis for the V2 system and software design. **Not** physical verification, electrical qualification, commissioning approval, or authorization to energize or operate the hardware. Appendix A obligations and the §19.4 prerequisites remain open and binding |

### 1.2 Scope

In scope: the installed BillieBot V2 electrical and electromechanical hardware as confirmed by the
owner (§3): power, distribution and protection, compute, both microcontrollers, the motor drive, the
Motor Interconnect PCB, the Sensor Nano, sensors, audio input, harnesses, electrical safety, and the
hardware facts the software must accommodate.

Out of scope: the V2 system/software design (Prompt 3), issue reconciliation, documentation
archival or restructuring, a new Integration Plan, implementation, commissioning, PCB redesign,
firmware or configuration changes, and any physical test. Potential improvements are recorded as
**Proposed** or **future options**; none is selected or authorized.

Explicitly excluded hardware (owner decision): Raspberry Pi Camera Module 3 NoIR, speaker, external
speaker amplifier, treat dispenser, separate accessory 5 V regulator, and any other historical
(V1) or previously proposed electrical hardware that is not in the owner-confirmed configuration.
The router is external infrastructure (§16).

### 1.3 Status vocabulary

Every item, connection and value carries one of these statuses. Revision 1 adds
**Owner-confirmed as-built** for the owner's description of the installed configuration
(2026-12, Prompt 2B).

| Status | Meaning | Typical evidence |
|---|---|---|
| **As-designed** | Defined by an engineering design artifact | KiCad netlist, firmware source, approved CAD |
| **As-fabricated** | Manufactured to the design | Fabrication record, archive equivalence |
| **Owner-confirmed as-built** | Described by the owner as installed. Sufficient for the design description; **not** an independent physical verification (no continuity or measurement record) | Owner statement (Prompt 2B, RQ-01 to RQ-07) |
| **As-configured** | Set in a committed configuration file or code default | `*.yaml`, code literals |
| **Experimentally verified** | Shown by a recorded test on the real hardware | Bench logs, issue records |
| **Historical** | From a superseded record or an earlier hardware configuration; not evidence of the present V2 state | V1 documents, the 2026-08-25 test with the previous J4 wiring |
| **Proposed** | A possible future improvement or option; not selected, not approved, not implemented | This document |
| **Unresolved** | Evidence missing or conflicting; a verification obligation exists | Appendix A |

Manufacturer specifications are cited as such. They describe a part, not the measured performance of
the installed unit.

### 1.4 Evidence hierarchy

When sources conflict, this order decides what is recorded. A conflict is never resolved silently;
it becomes a discrepancy (§22).

1. KiCad RevA source (netlist exported with `kicad-cli` 10.0.5) — authoritative for PCB copper
   connectivity. The J4 silkscreen legend is a known artwork defect (§9.5) and is **not** evidence.
2. Firmware source (Motor Nano RevB; Sensor Nano).
3. Approved CAD-to-ROS baseline (`geometry.yaml`, `hardware/geometry/*`).
4. Owner-confirmed as-built description (Prompt 2B, 2026-12): installed parts, wiring, terminal
   assignments, jumper states, labels.
5. Committed configuration (`base_driver.yaml`, `lidar.yaml`, `perception.yaml`, `audio.yaml`, …).
6. Recorded bench evidence (issues #44 and #53, the 2026-08-25 motor test — **Historical** for
   motor direction, §8.3).
7. Manufacturer datasheets, drawings and reference schematics (cited in §23; held outside Git).
8. Owner parameter spreadsheet and assembly images (outside Git).
9. Historical V1 documents and interim CAD renders.

### 1.5 Conventions

- `Jn.p` is pin *p* of PCB connector *Jn*. `TPn` is a PCB test point.
- Terminal-block positions are written `#b.pS`: block *b*, position *p*, side *S* (A or B); for
  example `#3.12A`. At each position the A and B terminals are one electrical node. No
  cross-position connection exists except the drawn jumpers.
- Net names are in code font. `VBAT_SW` is the system net for the **switched, unregulated battery
  voltage** on Block #3 (owner name "12 V bus"); it is **not a regulated 12 V rail**. `+12V`,
  `+5V_LOGIC`, `NANO_5V_RAW` and `GND` are Motor Interconnect PCB KiCad net names and are kept.
  `BAT_SENSE` is the divider midpoint (Sensor Nano A0).
- Perfboard rows of the battery divider are the owner's logical **rows 1–5**; the divider resistors are R1 (upper) and R2 (lower) (§11.2).
- Coordinates are in the ROS `base_link` frame (x forward, y left, z up), metres unless stated.
- Numbers derived in this document are reproduced in Appendix C. Planning values are marked
  **assumption** or **est.**; they are not measurements.
- Private data is excluded: no network addresses, credentials, account names, purchase records or
  personal paths.

### 1.6 Revision history

| Rev | Date | Change |
|---|---|---|
| 0 | 2026-12-01 | First draft for owner review (`d532584`) |
| 1 (draft) | 2026-12-05 | Revised draft for final owner review (`d8012d7`). Owner-confirmed as-built configuration integrated: battery, three-block power distribution (`VBAT_SW`), fuse and switch, Jetson and GeeekPi supplies, host allocation (both Nanos on the Jetson), Sensor Nano circuit (rows 1–5, schematic, 30-pin table), corrected J4 harness, L298N reference module and jumper states, motor identification (JGA25-371 DC12V130RPM). DD-01 applied. Power budget rebuilt per branch with scenarios and cumulative bus-jumper currents. HR-01 to HR-12 addressed. Appendix A questionnaire replaced by verification obligations. Out-of-scope hardware removed. New figures E1 (power distribution) and E2 (Sensor Nano schematic); S3 (J4) revised |
| 1 (approved) | 2026-12-05 | Final independent review actions HRF-01 to HRF-06 resolved: motor-isolation and connector-handling instructions (Figure 18 revised); protection prerequisites apply to battery-powered bench tests; F1 current excludes the Motor Nano's own consumption; combined stress scenario S7 and switch-lamp current; Sensor Nano partial-power and fault-detection limits; inventory, battery-voltage, ERC/DRC, internal-reference, §24 and firmware README consistency corrections. **Approved by the owner** (PR #61). The revision number is retained: these corrections complete the first approved release |
| 2 (approved) | 2026-12-06 | Limited errata revision, approved by the owner (Prompt 3C; PR #62). **ERR-HW-01:** Figure 18, its caption and the associated §19.2 and §9.8 wording corrected so that no figure or text presents battery, J5 or J6 disconnection, or the master switch, as a hazard response or emergency stop; the software stop, the required but unavailable independent physical response, the de-energized safe state and connector handling are shown as distinct states. **ERR-HW-02:** battery evidence reconciled (§6.10, §11.3, §12.2 to §12.5, SH-09, CP-05, EV-05, EV-06, EV-09, DX-05, HF-10, §25.2, §26.1, VO-19, Appendix C): the measured historical error (≈ +0.19 V, +1.7 %) distinguished from the hypothetical nominal-configuration bias (≈ +15.1 %), and the measured rail (≈ 4.650 V) from the inferred effective ADC reference (≈ 4.573 V). **SRB-02:** 4.573 V is no longer presented as a supply measurement or bound; `+5V_LOGIC` calculations are labelled illustrative. Hardware architecture, as-built configuration, DD-01, HF and VO obligations and all safety prerequisites unchanged |
| 2.1 (accepted administrative amendment) | 2026-12-06 | EBR Prompt 5 documentation cleanup; accepted by the owner on 2026-12-06 in EBR Prompt 5B, PR #113. The substantive Revision 2 design is unchanged. References to `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md` and `docs/md/BillieBot_System_Design.md` (removed from the active repository) converted to commit-pinned historical references at `30073c4`; bench-record paths updated to `docs/historical_bench_testing/` (§8.3, §21 EV-04 and EV-07, §23). No requirement, decision, value or verification obligation changed |

---

## 2. System overview

BillieBot V2 is a two-wheel differential-drive indoor robot with a front caster (x = +0.24 m), two
companion computers and two Arduino Nano microcontrollers (all **Owner-confirmed as-built**):

- an **NVIDIA Jetson Orin Nano Super Developer Kit** in a Waveshare aluminium case with two
  ≈ 170 mm antennas. It hosts, over USB, the **Motor Nano**, the **Sensor Nano**, the **OAK-D Lite**
  and the **RPLidar A1** (through its USB-to-UART adapter). It is supplied directly from `VBAT_SW`;
- a **Raspberry Pi 5**, supplied through a **GeeekPi PD expansion board** from `VBAT_SW`. It hosts
  the **ReSpeaker XVF3800** (USB) and the **MLX90640** thermal camera (I²C, through an Adafruit 6365
  STEMMA QT breakout);
- the **Motor Nano** on the **Motor Interconnect PCB RevA**, driving an **L298N** module (Handson
  Technology MDU-1049 reference documentation) and two **JGA25-371 DC12V130RPM** gearmotors with
  Hall encoders;
- the **Sensor Nano** on a screw-terminal adapter, reading the **DFRobot BNO055/BMP280 module** over
  I²C and the **battery-voltage divider** on A0 — the sole authoritative battery measurement;
- an **OVONIC 3S 5000 mAh LiPo** (XT60) feeding Block #1 → 12 A main fuse → Block #2 → illuminated
  master switch → Block #3 distribution bus.

Software host allocation follows the launch files (`jetson.launch.py`, `pi.launch.py`). Production
integration of the Sensor Nano on the Jetson is a software-design input (§24).

**Figure 1 — System electrical architecture (installed V2).** Thick red = battery-derived power;
blue = data, communication and control; green = sensing; dashed = wireless link to external
infrastructure. The detailed wiring is Figure E1 (§6.3).

```mermaid
flowchart LR
  subgraph PWR["Power distribution"]
    BAT["OVONIC 3S LiPo<br/>5000 mAh, XT60"]
    B1["Block #1<br/>2-pos"]
    FU["Main fuse<br/>12 A fast-blow"]
    B2["Block #2<br/>4-pos"]
    SW["Master switch<br/>illuminated, + only"]
    B3["Block #3 bus<br/>VBAT_SW / GND"]
  end
  subgraph JET["Jetson Orin Nano Super dev kit<br/>Waveshare case, 2 antennas"]
    J["Jetson carrier"]
  end
  subgraph PISTACK["Pi stack"]
    GP["GeeekPi PD board"]
    PI["Raspberry Pi 5"]
  end
  subgraph MOT["Motor Nano stack"]
    MN["Motor Nano<br/>RevB"]
    PCB["Motor Interconnect<br/>PCB RevA"]
    L298["L298N module"]
    ML["Left motor + encoder"]
    MR["Right motor + encoder"]
  end
  subgraph SNS["Sensor Nano stack"]
    DIV["Divider perfboard"]
    SN["Sensor Nano<br/>on terminal adapter"]
    IMU["DFRobot BNO055/BMP280"]
  end
  OAK["OAK-D Lite"]
  LID["RPLidar A1<br/>+ USB-UART adapter"]
  STQ["Adafruit 6365<br/>STEMMA QT"]
  MLX["MLX90640"]
  MIC["ReSpeaker XVF3800"]
  RTR["GL.iNet router<br/>EXTERNAL"]

  BAT ==> B1 ==> FU ==> B2 ==> SW ==> B2
  B2 ==>|"VBAT_SW"| B3
  B3 ==>|"#3.3/3.4"| J
  B3 ==>|"#3.5/3.6"| GP
  GP ==>|"USB-C 5 V"| PI
  B3 ==>|"#3.11/3.12 to J5"| PCB
  PCB ==>|"J6"| L298
  L298 ==>|"J4 OUT1-4"| PCB
  PCB ==>|"J1 / J2"| ML
  PCB ==>|"J1 / J2"| MR
  B3 ==>|"#3.7/3.8"| DIV
  J -->|"USB"| MN
  MN ---|"J7/J8"| PCB
  PCB -->|"J3 IN1-IN4"| L298
  ML -->|"encoder"| PCB
  MR -->|"encoder"| PCB
  J -->|"USB"| SN
  DIV -->|"A0"| SN
  IMU -->|"I2C"| SN
  J -->|"USB 3"| OAK
  J -->|"USB"| LID
  PI -->|"GPIO header"| STQ
  STQ -->|"I2C"| MLX
  PI -->|"USB"| MIC
  J -.-|"Wi-Fi"| RTR
  PI -.-|"Wi-Fi"| RTR

  linkStyle 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14 stroke:#c0392b,stroke-width:3px
  linkStyle 15,16,17,20,23,24,25,26,27 stroke:#2471a3
  linkStyle 18,19,21,22 stroke:#1e8449,stroke-width:2px
  linkStyle 28,29 stroke:#7f8c8d,stroke-dasharray:4 4
```

USB VBUS from the Jetson powers both Nanos, the OAK-D Lite and the lidar; the Motor Nano's 5 V pin
then supplies `+5V_LOGIC` (L298N logic, encoders), and the Sensor Nano's 5 V pin supplies the IMU
module (§5). Ground connections are shown in Figure 5 (§6.11).

---

## 3. Hardware inventory and V2 scope

The active V2 scope is the owner-confirmed as-built hardware. Dimensions are L × W × H in mm.
"CAD" is the approved V2.1 component list
([`hardware/geometry/component_geometry.csv`](../../hardware/geometry/component_geometry.csv));
"Sheet" is the owner parameter spreadsheet (outside Git). No purchasing information is reproduced.

| ID | Item | Manufacturer / model | Qty | Function | Electrical interface | Dimensions / mass | In CAD | Status | Source |
|---|---|---|---|---|---|---|---|---|---|
| HW-01 | Jetson Orin Nano Super Developer Kit | NVIDIA (module SKU not recorded) | 1 | Base control, lidar, Nav2, OAK-D, mission; host of both Nanos | DC barrel jack 5.5 × 2.5 mm from `VBAT_SW`; USB-A × 4 used for peripherals | Sheet 100 × 79 × 21; 0.174 kg | Yes (with case) | Owner-confirmed as-built | CAD; module datasheet DS-11105-001 v1.7; NVIDIA user guide |
| HW-02 | Jetson case with two antennas | Waveshare aluminium alloy case (CAD: JETSON-ORIN-CASE-A); antennas ≈ 170 mm | 1 | Enclosure; Wi-Fi antennas | Antenna connectors to the Jetson wireless module | CAD 122 × 102 × 45 (Sheet 122 × 95 × 45); 0.574 kg (case + Jetson) | Case yes; **antennas no** | Owner-confirmed as-built | CAD; owner |
| HW-03 | Raspberry Pi 5 | Raspberry Pi (RAM not recorded) | 1 | Thermal, audio, cognition | USB-C power from HW-04; USB-A; GPIO header | CAD 89 × 57 × 19.5; 0.046 kg | Yes | Owner-confirmed as-built | CAD; Pi 5 documentation |
| HW-04 | PD power board | GeeekPi / 52Pi EP-0225 (model per CAD and Sheet; owner: "GeeekPi PD expansion board") | 1 | 5 V supply for the Pi 5 | DC jack 3.5 × 1.35 mm, 9–24 V (mfr); USB-C out 5.1 V / 5 A rating | CAD 86.5 × 56.5 × 9; 0.060 kg | Yes | Owner-confirmed as-built; exact model to be verified | CAD; Sheet P02; 52Pi EP-0225 wiki |
| HW-05 | Motor Nano | Arduino Nano V3 clone, CH340, ATmega328P 16 MHz | 1 | Motor PWM, encoders, PID (RevB) | Mini-USB to Jetson; J7/J8 sockets | 45 × 18; 0.007 kg | In PCB envelope | Owner-confirmed as-built; flashed firmware unrecorded | Firmware RevB; KiCad |
| HW-06 | Sensor Nano | Arduino Nano V3 clone, CH340 | 1 | IMU/barometer, battery ADC | Mini-USB to Jetson; screw terminals via HW-07 | 45 × 18; 0.007 kg | **No** | Owner-confirmed as-built | Owner; Sensor Nano README |
| HW-07 | Nano screw-terminal adapter | Owner: "Nano V3.0 Screw Controller Terminal Adapter Expansion Board"; Sheet: PTSolns NTEA-SM | 1 | Carrier for HW-06 | Screw terminals | Sheet 40.2 × 33.2 × 1.6; 0.014 kg | **No** | Owner-confirmed as-built; exact product identity unverified (DX-32) | Owner; Sheet N02 |
| HW-08 | Battery divider perfboard | Owner-built: R1 46.73 kΩ, R2 9.94 kΩ (measured), three two-pin screw terminals | 1 | Divides `VBAT_SW` to Sensor Nano A0 | `#3.7A/#3.8A`, 18 AWG 220 mm | Sheet 45.72 × 33.02 × 1.59; 0.0045 kg | **No** | Owner-confirmed as-built; resistances Experimentally verified (#44) | Owner; issue #44 |
| HW-09 | IMU + barometer module | DFRobot SEN0253 (Gravity BNO055 + BMP280), drawing V1.0; with Gravity 4-pin I²C/UART sensor cable | 1 | Orientation, rates, pressure | VCC from Sensor Nano 5V; I²C to A4/A5; GND to perfboard R5 | 32 × 27 × 7.2; 0.005 kg | Yes (`imu_link`) | Owner-confirmed as-built; orientation Unresolved | CAD; SEN0253 drawing |
| HW-10 | Motor Interconnect PCB | Owner design, RevA ("REQUIRES FIRMWARE: REV B") | 1 | Nano socket, L298N, motor/encoder interconnect | J1–J8 | 95 × 65 × 1.6 (envelope 95.5 × 65.5 × 21.6); 0.150 kg envelope | Yes | As-designed; As-fabricated; Owner-confirmed installed (no added leads) | KiCad RevA; PCB README |
| HW-11 | Dual H-bridge module | "L298N Dual H-Bridge Motor Driver"; reference documentation Handson Technology MDU-1049 | 1 | Motor drive, 2 channels | Screw terminals VS/GND/+5V, OUT1–4; IN1–4 header; ENA/ENB, 5V_Enable jumpers | Reference 43 × 43 × 27 (Sheet); 0.03 kg | **No** | Owner-confirmed as-built; equivalence to the reference schematic unverified | Owner; Handsontec datasheet |
| HW-12 | Left gearmotor with Hall encoder | JGA25-371, label "DC12V130RPM", SKU-GS20179-04 | 1 | Left drive | 6-lead JST PH to J1 | CAD 25 × 27.5 × 74.8; 0.099 kg | Yes | Owner-confirmed as-built (label) | Owner label photo; CAD |
| HW-13 | Right gearmotor with Hall encoder | as HW-12 | 1 | Right drive | to J2 | as HW-12 | Yes | as HW-12 | as HW-12 |
| HW-14 | Drive wheels | Ø 68 × 26 | 2 | Traction | — | 0.034 kg each | Yes | As-designed (CAD) | CAD |
| HW-15 | Caster | Luomorgo 1-inch swivel plate caster | 1 | Front support | — | CAD 24 × 24 × 22; 0.018 kg | Yes | As-designed (CAD) | CAD; Sheet M02 |
| HW-16 | Battery | OVONIC LiPo 3S 5000 mAh, 120C (advertised), XT60 | 1 | Energy source; 11.1 V nominal, 12.6 V full, 55.5 Wh | XT60 | CAD 187 × 46 × 26.25; Sheet 154 × 43 × 26 (conflict, DX-03); 0.356 kg | Yes | Owner-confirmed as-built (RQ-01) | Owner; CAD |
| HW-17 | Battery lead | XT60 cable assembly, red/black 14 AWG | 1 | Battery to Block #1 | XT60 ↔ `#1.1A/#1.2A` | — | No | Owner-confirmed as-built | Owner |
| HW-18 | Terminal block #1 | 2-position dual-row screw terminal strip (part number unknown) | 1 | Battery input | §6.3 | — | No | Owner-confirmed as-built; rating unknown | Owner |
| HW-19 | Main fuse and holder | 12 A fast-blow 5 × 20 mm glass cartridge, owner-reported 250 VDC; inline screw-type holder (makes unknown) | 1 | Overcurrent protection | `#1.1B` → fuse → `#2.1A`, red 16 AWG | — | No | Owner-confirmed as-built; breaking capacity, curve and holder rating unknown | Owner (RQ-06) |
| HW-20 | Terminal block #2 | 4-position dual-row screw terminal strip | 1 | Master-switch interface | §6.3 | — | No | Owner-confirmed as-built; rating unknown | Owner |
| HW-21 | Master switch | Illuminated toggle, supplier rating 12 VDC / 20 A (model unknown); soldered connections | 1 | Switches the positive supply | `#2.1B` in, `#2.3B` out, lamp ground `#2.2B` | — | No | Owner-confirmed as-built; internal lamp circuit unverified | Owner |
| HW-22 | Terminal block #3 | 12-position dual-row screw terminal strip, 18 AWG side-B jumpers | 1 | `VBAT_SW` / GND distribution | §6.3 | — | No | Owner-confirmed as-built; rating unknown | Owner |
| HW-23 | Lidar | Slamtec RPLidar A1M8 with dev-kit USB-to-UART adapter (CP2102) | 1 | 2-D scan | USB to Jetson | CAD 70 × 99.75 × 54.5; 0.170 kg | Yes | Owner-confirmed as-built | CAD; `lidar.yaml`; A1M8 datasheet |
| HW-24 | Stereo/RGB AI camera | Luxonis OAK-D Lite (AF) | 1 | Dog detection, depth | USB-C (USB 3) to Jetson | 91 × 28 × 17.5; 0.061 kg | Yes | Owner-confirmed as-built | CAD; Luxonis datasheet |
| HW-25 | Thermal camera | Adafruit MLX90640 breakout, 55° (product 4407) | 1 | Thermal detection | STEMMA QT (I²C 0x33) via HW-26 | 25.7 × 17.7 × 16; 0.0035 kg | Yes | Owner-confirmed as-built | CAD; `perception.yaml`; Adafruit |
| HW-26 | Pi STEMMA QT breakout | Adafruit product 6365 | 1 | Pi GPIO header → STEMMA QT (power + I²C) | 2 × 3 socket on Pi header pins 1–6 (inferred); JST SH 4-pin | 15.2 × 15.0 × 5.5; 1.1 g (retailer listings, not in the guide) | **No** | Owner-confirmed as-built | Owner; Adafruit learn guide (§14.2) |
| HW-27 | Microphone array | Seeed ReSpeaker XVF3800 USB 4-mic array; provisional: standalone variant without XIAO ESP32S3 | 1 | Audio capture, DoA | USB-A (Pi) to USB-C (array) | CAD 107 × 107 × 18.5; 0.178 kg | Yes | Owner-confirmed connection; variant unverified (RQ-07) | Owner; `audio.yaml` |
| HW-28 | Cables and harnesses | Motor-PCB set H-J1 to H-J6, distribution wiring, USB cables (§18) | — | Interconnect | — | — | No | Owner-confirmed as-built (selection, mapping); continuity not recorded | §18 |
| HW-29 | Chassis and structure | Base, mid and top plates; 4 × M5 spacer posts (120 mm); motor brackets; camera frame; lidar mount | — | Structure | — | Base 270 × 320 × 4; mid 253.5 × 138.25 × 5 @ z 84; top 245 × 232.5 × 4 @ z 146 | Yes | As-designed (CAD) | CAD |

**External (not on the robot):** GL.iNet GL-SFT1200 (Opal) router — Wi-Fi infrastructure, not
connected to the onboard battery distribution and not an onboard load (§16).

**Excluded from active V2 (owner decision):** Pi Camera Module 3 NoIR, speaker, external speaker
amplifier, treat dispenser, separate accessory 5 V regulator, V1 branch fuses and V1 distribution
items. Software that still references excluded hardware (for example `noir_cam_node` in
`perception.yaml`, the amplifier note in `audio.yaml`) is an input to the software design (§24), not
evidence that the hardware is installed.

**Installed items not represented in CAD** (recorded for later authorized CAD review; no protected
geometry changed): HW-02 antennas, HW-06 to HW-08 (Sensor Nano stack), HW-11 (L298N), HW-17 to
HW-22 (battery lead, fuse, switch, terminal blocks), HW-26 (STEMMA QT breakout) and HW-28
(harnesses). See DX-26 and DX-33.

---

## 4. Mechanical arrangement and coordinate frames

### 4.1 Drive geometry (approved baseline)

| Quantity | Value | Status | Owner file |
|---|---|---|---|
| Wheel radius *r* | **0.034 m** | As-designed (CAD) | `geometry.yaml` |
| Wheel separation (track) *b* | **0.310 m** | As-designed (CAD) | `geometry.yaml` (copied to `base_driver.yaml` as 0.31) |
| Wheel width | 0.026 m | As-designed (CAD) | `geometry.yaml` |
| Axle height | 0.034 m (= *r*) | As-designed (CAD) | `geometry.yaml` |
| Caster contact | x = +0.24 m; caster radius 0.012 m, width 0.022 m | As-designed (CAD) | `geometry.yaml` |

The value **0.298 m is superseded** and must not be used. It survives only as the code default of
`wheel_separation` in `base_bridge.py` (DX-07, §22); the committed configuration overrides it with 0.31.

### 4.2 Frames

From the protected `geometry.yaml` (values unchanged; listed for reference).

| Frame | Parent | xyz (m) | rpy (rad) | Hardware |
|---|---|---|---|---|
| `base_footprint` | — | `base_link` at z = +0.034 above it | 0 | Ground contact plane |
| `left_wheel` | `base_link` | (0, +0.155, 0) | 0 | HW-12 / HW-14 |
| `right_wheel` | `base_link` | (0, −0.155, 0) | 0 | HW-13 / HW-14 |
| `caster` | `base_link` | (0.24, 0, −0.022) | 0 | HW-15 |
| `laser_frame` | `base_link` | (0.134, 0, 0.218) | 0 | HW-23 |
| `oakd_link` | `base_link` | (0.26387, 0, 0.11980) | pitch 0.0873 (5°) | HW-24 (stereo baseline ± 0.0375) |
| `thermal_link` | `base_link` | (0.26160, 0, 0.14785) | pitch 0.0873 (5°) | HW-25 |
| `imu_link` | `base_link` | (0.1615, −0.099, 0.0256) | yaw −π/2 | HW-09 |
| `mic_link` | `base_link` | (0.09733, 0.00018, 0.1665) | 0 | HW-27 (4 mics at about ± 0.0325) |

**Figure 2 — Frame tree (approved CAD baseline).**

```mermaid
flowchart TB
  FP["base_footprint"] --> BL["base_link<br/>z +0.034 m"]
  BL --> LW["left_wheel<br/>y +0.155"]
  BL --> RW["right_wheel<br/>y -0.155"]
  BL --> CA["caster<br/>x 0.24, z -0.022"]
  BL --> LA["laser_frame<br/>0.134, 0, 0.218"]
  BL --> OA["oakd_link<br/>pitch 5 deg"]
  BL --> TH["thermal_link<br/>pitch 5 deg"]
  BL --> IM["imu_link<br/>yaw -90 deg"]
  BL --> MI["mic_link"]
  OA --> OAO["oakd_link_optical"]
  TH --> THO["thermal_link_optical"]
```

### 4.3 Component placement

Positions are CAD component centres in mm in `base_link` (from `component_geometry.csv`).

| Component | Position (mm) | Plate / level | Electrical relevance |
|---|---|---|---|
| Motor Interconnect PCB (envelope) | (−0.25, 0, 40.8) | On base plate, between the motors | Short motor and encoder leads; J5/J6 at the board edge |
| Jetson in case | (230, −52, 46.5) | Base plate, front right | USB to both Nanos, lidar adapter, OAK-D; ≈ 170 mm antennas on the case (not in CAD) |
| Raspberry Pi 5 | (235, 56, 37.75) | Base plate, front left | Under the GeeekPi board; STEMMA QT breakout on its GPIO header |
| GeeekPi EP-0225 | (235.75, 55.75, 55.975) | Above the Pi | DC input from `#3.5A/#3.6A` (100 mm leads) |
| IMU (SEN0253) | (161.5, −99, 27.6) | Base plate | Gravity cable to the Sensor Nano stack (stack location not in CAD) |
| Battery | (18.75, 15, 185.1) | Top plate | XT60 lead to Block #1 (block locations not in CAD) |
| JGA25-371 motors | (0, ±106.9, ∓1.25) | Under the base plate | J1/J2 leads to the PCB |

### 4.4 Mass and placement gaps

The approved mass properties do not include the L298N module, the Sensor Nano stack (Nano, adapter,
divider perfboard), the STEMMA QT breakout, the three terminal blocks, the fuse and holder, the
master switch, the Jetson antennas or the harnesses. Their combined mass and positions are not
recorded. This is a **design-information** gap (DX-26) recorded for a later, separately authorized
CAD review; the protected CAD files are not changed.

The ≈ 170 mm Jetson antennas are absent from CAD. Whether they intrude into the lidar scan plane
(z = 0.218 m in `base_link`) or interfere with the plates is **Unresolved** (DX-33).

---

## 5. System electrical architecture

**Figure 3 — Electrical domains and their boundaries.**

```mermaid
flowchart LR
  subgraph VB["VBAT_SW domain: switched, unregulated battery voltage, 9.0-12.6 V class"]
    BAT["OVONIC 3S"] ==> F["Main fuse 12 A"]
    F ==> S["Master switch<br/>positive conductor"]
    S ==> BUS["Block #3"]
    BUS ==> JB["Jetson barrel input"]
    BUS ==> GPI["GeeekPi DC input"]
    BUS ==> J5["PCB J5.1 net +12V"]
    BUS ==> DV["Divider R1"]
    J5 ==> VS["L298N VS via J6.3"]
  end
  subgraph JU["Jetson USB 5 V domain"]
    JV["Jetson USB VBUS"] ==> MN5["Motor Nano 5 V pin"]
    MN5 ==> F1["F1 RXEF050"]
    F1 ==> L5["+5V_LOGIC: L298N +5V terminal<br/>both encoders"]
    JV ==> SN5["Sensor Nano 5 V pin"]
    SN5 ==> IMU5["IMU module VCC"]
    JV ==> OAK5["OAK-D Lite"]
    JV ==> LID5["Lidar adapter and lidar"]
  end
  subgraph PI5["Pi 5 V domain"]
    GPO["GeeekPi USB-C 5.1 V"] ==> PIV["Pi 5"]
    PIV ==> MIC5["ReSpeaker USB"]
    PIV ==> Q3["Pi 3V3 or 5V header pins<br/>to STEMMA QT 3.3 V"]
  end
  JB ==> JV
  GPI ==> GPO
```

| Domain | Source | Consumers | Boundary devices | Status |
|---|---|---|---|---|
| `VBAT_SW` (switched battery, **unregulated**; 12.6 V full, 11.1 V nominal; lower operating limit not yet established) | OVONIC 3S via fuse and switch | Jetson carrier, GeeekPi, PCB J5 → L298N VS, divider | 12 A main fuse; master switch (positive only); no branch fuses | Owner-confirmed as-built |
| PCB `+12V` (motor supply) | `VBAT_SW` via `#3.12A` → J5.1 | L298N VS → motors | J5, J6 connectors; no fuse, switch or cutoff on the branch | As-designed (PCB); Owner-confirmed wiring |
| Jetson internal and USB VBUS | Jetson carrier from `VBAT_SW` | Motor Nano, Sensor Nano, OAK-D Lite, lidar adapter | Carrier regulation and USB current limits (§6.8) | Owner-confirmed allocation |
| `NANO_5V_RAW` / `+5V_LOGIC` | Motor Nano 5 V pin (from Jetson USB through the Nano's USB input circuit) | L298N logic supply, both encoders, module power LED | F1 RXEF050 (0.5 A hold / 1.0 A trip) | As-designed; 5V_Enable jumper removed (owner) |
| Sensor Nano 5 V | Sensor Nano 5 V pin (Jetson USB) | Nano, IMU module | Nano USB input circuit (clone-dependent) | Owner-confirmed as-built |
| Pi 5 V | GeeekPi USB-C output (5.1 V / 5 A rating) | Pi 5, ReSpeaker, STEMMA QT → MLX90640 | GeeekPi; Pi USB current limiting | Owner-confirmed as-built |

There is **no separate 5 V accessory regulator** and **no separate Jetson regulator** in V2.

---

## 6. Power distribution, power budget and protection

### 6.1 Evidence position and net naming

The V2 power distribution is **Owner-confirmed as-built** (Prompt 2B §6, RQ-01, RQ-05, RQ-06).
It replaces the V1-derived provisional description of Revision 0, which is withdrawn. There are no
continuity, voltage-drop or current measurements of the distribution; every rating marked
"unknown" below is a verification obligation (Appendix A), not an owner question.

| Name | Meaning |
|---|---|
| `VBAT_SW` | Switched, **unregulated** battery voltage on the even positions of Block #3 (owner name "12 V bus"). Follows the pack: ≈ 12.6 V full, 11.1 V nominal, lower under load and at end of discharge. It is **not** a regulated 12 V rail |
| `VBAT_UNSW` | Fused, unswitched battery positive between the fuse and the switch (`#2.1A/B`). Name used only in this document |
| `BAT+` | Battery positive before the fuse (`#1.1A/B`) |
| `GND` (system) | Battery negative and everything tied to it: `#1.2`, `#2.2`, `#2.4`, Block #3 odd positions, PCB `GND`, Nano grounds, USB grounds |
| `+12V` | Motor Interconnect PCB KiCad net fed from `VBAT_SW` through J5.1. The name is kept; electrically it is `VBAT_SW` |

### 6.2 Battery

| Property | Value | Status / source |
|---|---|---|
| Manufacturer / type | OVONIC, lithium polymer, 3S | Owner-confirmed as-built (RQ-01) |
| Capacity | 5000 mAh | Owner-confirmed |
| Voltage | 12.6 V full (4.20 V/cell); 11.1 V nominal | Owner-confirmed; chemistry |
| Nominal stored energy | 11.1 V × 5 Ah = **55.5 Wh** | Derived |
| Advertised discharge rating | 120C ⇒ 5 Ah × 120 = **600 A advertised discharge-current equivalent** | Owner-confirmed (advertised) |
| Main connector | XT60 | Owner-confirmed |
| Configured thresholds | low 10.5 V; critical 9.9 V (`base_driver.yaml`) — measurement-path dependent, not approved discharge limits (§12.4) | As-configured |
| Dimensions | CAD 187 × 46 × 26.25 mm vs Sheet 154 × 43 × 26 mm | Conflict recorded for CAD review (DX-03) |
| Mass | 0.356 kg | CAD |

The 600 A figure is an **advertised discharge capability**. It is not a measured prospective
short-circuit current, not a guaranteed short-circuit current and not an upper bound on fault
current. The actual fault current depends on the battery's condition and internal impedance, the
wiring and connection resistance, and the fault impedance. It is not determined here, and no
short-circuit test is proposed. The engineering consequence is that the main fuse's **DC
interrupting capability** must be established from documentation for the specific fuse (§6.12).
This document uses 9.0 V (3.0 V/cell) only as an **analytical comparison point** for low-voltage
behaviour. It is **not** an approved minimum operating voltage, discharge limit or shutdown
threshold. The following are kept distinct (HRF-06b):

| Voltage | Meaning | Status |
|---|---|---|
| 12.6 V | Fully charged pack (4.20 V/cell) | Chemistry; owner-confirmed |
| 11.1 V | Nominal pack voltage | Chemistry; owner-confirmed |
| 9.0 V | Analytical comparison point used in this document's calculations | Analysis only |
| Allowable battery operating limits | From the battery manufacturer's data | **To be established** |
| Converter input-voltage constraints | Jetson carrier and GeeekPi minimum input voltages (§6.8) | **Not confirmed** (VO-17, VO-18) |
| Battery warning and shutdown thresholds | Future software policy from a calibrated measurement | **Not established** (§12.4, §24) |

### 6.3 As-built distribution topology

**Figure E1 — As-built power distribution wiring diagram** (owner-confirmed; conventional wiring
diagram with terminal-block positions and sides, conductors, gauges, colours, known lengths, fuse,
switch, all bus jumpers and every outgoing branch).

![BillieBot V2 as-built power distribution](figures/hardware_v2/power_distribution_as_built.svg)

**Positive path:** BAT+ → XT60 → red 14 AWG → `#1.1A` = `#1.1B` → red 16 AWG → main fuse (12 A) →
red 16 AWG → `#2.1A` = `#2.1B` → red 14 AWG → master switch → red 14 AWG → `#2.3B` = `#2.3A` → red
14 AWG → `#3.2A` = `#3.2B` → red 18 AWG jumpers `#3.2B → #3.4B → #3.6B → #3.8B → #3.10B → #3.12B`.

**Ground path:** BAT− → XT60 → black 14 AWG → `#1.2A` = `#1.2B` → black 14 AWG → `#2.2A` = `#2.2B` →
black 14 AWG jumper → `#2.4B` = `#2.4A` → black 14 AWG → `#3.1A` = `#3.1B` → black 18 AWG jumpers
`#3.1B → #3.3B → #3.5B → #3.7B → #3.9B → #3.11B`. The ground return bypasses both the fuse and the
switch contact.

**Block #1 — battery input** (2-position, dual row)

| Position | Side A | Side B | Net |
|---|---|---|---|
| 1 | Battery positive, red 14 AWG (XT60 lead) | Main fuse input, red 16 AWG | `BAT+` |
| 2 | Battery negative, black 14 AWG (XT60 lead) | Ground to `#2.2A`, black 14 AWG | `GND` |

**Main fuse** — inline screw-type holder between `#1.1B` and `#2.1A`, red 16 AWG each side.

| Parameter | Value | Status |
|---|---|---|
| Rated current | 12 A | Owner-confirmed |
| Voltage rating | 250 VDC | **Owner-reported**; not independently established from manufacturer documentation |
| Size / construction / characteristic | 5 × 20 mm, glass cartridge, fast-blow | Owner-confirmed |
| Manufacturer / model | Unknown | Unresolved |
| DC breaking capacity | Unknown | Unresolved (VO-14) |
| Time-current curve | Unknown | Unresolved |
| Holder current rating | Unknown | Unresolved |

**Block #2 — master-switch interface** (4-position, dual row)

| Position | Side A | Side B | Net |
|---|---|---|---|
| 1 | Main fuse output, red 16 AWG | Switch positive input, red 14 AWG | `VBAT_UNSW` |
| 2 | Battery ground from `#1.2B`, black 14 AWG | Two black 14 AWG: switch lamp ground; jumper to `#2.4B` | `GND` |
| 3 | Switched positive to `#3.2A`, red 14 AWG | Switch output, red 14 AWG | `VBAT_SW` |
| 4 | Ground to `#3.1A`, black 14 AWG | Ground jumper from `#2.2B` | `GND` |

**Master switch** — illuminated toggle, supplier rating 12 VDC / 20 A, connections soldered
(owner). It interrupts the **positive** conductor only; its ground terminal serves the illumination
circuit. It is drawn as a single-pole switch. The part number and the internal lamp circuit are
unverified; the lamp draws a small, unmeasured current from `VBAT_SW`/`VBAT_UNSW` (depending on the
internal circuit) to ground.

**Block #3 — main distribution bus** (12-position, dual row). Side B carries the daisy-chained
jumpers (all 18 AWG): black `1 → 3 → 5 → 7 → 9 → 11`; red `2 → 4 → 6 → 8 → 10 → 12`. The jumpers form
a chain, not independent star branches.

| Position | Net | Side A connection | Side A wire | Side B |
|---|---|---|---|---|
| 1 | `GND` | Incoming ground from `#2.4A` | Black 14 AWG | Jumper to 3 |
| 2 | `VBAT_SW` | Incoming switched positive from `#2.3A` | Red 14 AWG | Jumper to 4 |
| 3 | `GND` | Jetson barrel plug return | 16 AWG | Jumpers from 1, to 5 |
| 4 | `VBAT_SW` | Jetson barrel plug positive | 16 AWG | Jumpers from 2, to 6 |
| 5 | `GND` | GeeekPi DC jack return | Black 18 AWG, 100 mm | Jumpers from 3, to 7 |
| 6 | `VBAT_SW` | GeeekPi DC jack positive | Red 18 AWG, 100 mm | Jumpers from 4, to 8 |
| 7 | `GND` | Divider perfboard ground input (row 2) | Black 18 AWG, 220 mm | Jumpers from 5, to 9 |
| 8 | `VBAT_SW` | Divider perfboard positive input (row 1) | Red 18 AWG, 220 mm | Jumpers from 6, to 10 |
| 9 | `GND` | Unused | — | Jumpers from 7, to 11 |
| 10 | `VBAT_SW` | Unused | — | Jumpers from 8, to 12 |
| 11 | `GND` | PCB J5.2 (`GND`) | **Black** 18 AWG | Jumper from 9 |
| 12 | `VBAT_SW` | PCB J5.1 (`+12V`) | **Black** 18 AWG | Jumper from 10 |

Both J5 conductors are black 18 AWG: their polarity is defined by the connector pin (J5.1 = `+12V`,
J5.2 = `GND`), **not by colour**. The owner identifies the mating connector as a Molex Micro-Fit 3.0
"214750"; the selection record names **Molex 2147501021** (Micro-Fit 3.0 SR, 2-circuit, 150 mm,
receptacle–receptacle). Whether the cable was cut and which end is used is not recorded. Labelling or
coloured heat-shrink on the positive conductor is a **future harness improvement** (§6.12).

### 6.4 Power tree

**Figure 4 — Power tree (as built).** Ratings in brackets are manufacturer ratings, not
consumption.

```mermaid
flowchart TB
  BAT["OVONIC 3S LiPo<br/>9.0-12.6 V, XT60"] ==> B1["Block #1.1"]
  B1 ==> FU["Main fuse 12 A<br/>only overcurrent device"]
  FU ==> B21["Block #2.1"]
  B21 ==> SW["Master switch<br/>positive only"]
  SW ==> B23["Block #2.3"]
  B23 ==> B3["Block #3 VBAT_SW<br/>daisy-chained 18 AWG"]
  B3 ==>|"#3.4A 16 AWG"| JET["Jetson dev kit barrel"]
  B3 ==>|"#3.6A 18 AWG"| GP["GeeekPi DC jack<br/>(9-24 V in)"]
  B3 ==>|"#3.8A 18 AWG"| DIV["Divider R1 + R2<br/>0.16-0.22 mA"]
  B3 ==>|"#3.12A 18 AWG"| J5["PCB J5.1 +12V<br/>C5 470 uF, C6 100 nF"]
  J5 ==> L298VS["J6.3 to L298N VS<br/>module C1 220 uF"]
  L298VS ==> MOT["Two motors"]
  GP ==>|"USB-C (5.1 V / 5 A)"| PI["Raspberry Pi 5"]
  PI ==> MIC["ReSpeaker XVF3800 USB"]
  PI ==> STQ["STEMMA QT 6365 3.3 V"]
  STQ ==> MLX["MLX90640 breakout"]
  JET ==> JUSB["Jetson USB VBUS"]
  JUSB ==> OAK["OAK-D Lite"]
  JUSB ==> LID["Lidar adapter + A1M8"]
  JUSB ==> MN["Motor Nano"]
  JUSB ==> SN["Sensor Nano"]
  MN ==> F1["F1 RXEF050"]
  F1 ==> L5["+5V_LOGIC: L298N +5V,<br/>encoders, module LED"]
  SN ==> IMU["IMU module"]
```

### 6.5 Branch definitions

| Branch | From | Conductors | Load | Protection | Status |
|---|---|---|---|---|---|
| B-01 Battery main | Battery | 14 AWG (XT60 lead), 16 AWG through the fuse, 14 AWG to Block #3 | Everything | 12 A main fuse | Owner-confirmed |
| B-02 Jetson | `#3.3A/#3.4A` | 16 AWG, ≈ 0.8 ft (0.24 m), DC5525 male plug | Jetson carrier and its USB peripherals | Main fuse only | Owner-confirmed |
| B-03 GeeekPi / Pi | `#3.5A/#3.6A` | 18 AWG, 100 mm, 3.5 × 1.35 mm male plug | GeeekPi → Pi 5 → ReSpeaker, STEMMA QT, MLX90640 | Main fuse only | Owner-confirmed |
| B-04 Divider | `#3.7A/#3.8A` | 18 AWG, 220 mm | Divider (46.73 kΩ + 9.94 kΩ) | Main fuse; current limited by R1 | Owner-confirmed |
| B-05 Motor | `#3.11A/#3.12A` | 18 AWG (both black), Micro-Fit 3.0 J5 | PCB `+12V` → J6.3 → L298N VS → motors | Main fuse only; no switch or cutoff | Owner-confirmed |
| B-06 Switch lamp | `#2.2B` (ground) | 14 AWG | Lamp (unverified circuit) | Main fuse | Owner-confirmed; circuit unverified |
| B-07 Jetson USB | Jetson carrier | USB cables | OAK-D Lite, lidar adapter, Motor Nano (+ `+5V_LOGIC`), Sensor Nano (+ IMU) | Carrier USB limits (user guide: each Type-A stack VBUS limited to 3 A) | Owner-confirmed allocation |
| B-08 Pi USB / header | Pi 5 | USB-A to USB-C; GPIO header | ReSpeaker; STEMMA QT → MLX90640 | Pi USB current limiting | Owner-confirmed |

There are **no branch fuses**. Positions `#3.9` and `#3.10` are unused.

### 6.6 Cumulative bus jumper currents

Because the side-B jumpers are daisy-chained, each positive jumper carries the supply current of
every branch downstream of it (normal operation, no back-feeding):

| Jumper (18 AWG, red) | Current |
|---|---|
| `#3.2B → #3.4B` | I<sub>2→4</sub> = I<sub>Jetson</sub> + I<sub>GeeekPi</sub> + I<sub>divider</sub> + I<sub>motor</sub> — **the whole bus load** |
| `#3.4B → #3.6B` | I<sub>4→6</sub> = I<sub>GeeekPi</sub> + I<sub>divider</sub> + I<sub>motor</sub> |
| `#3.6B → #3.8B` | I<sub>6→8</sub> = I<sub>divider</sub> + I<sub>motor</sub> |
| `#3.8B → #3.10B` | I<sub>8→10</sub> = I<sub>motor</sub> |
| `#3.10B → #3.12B` | I<sub>10→12</sub> = I<sub>motor</sub> |

The ground jumpers carry the analogous **nominal** return currents (`#3.1B ↔ #3.3B` the whole load;
`#3.3B ↔ #3.5B` GeeekPi + divider + motor; …; `#3.9B ↔ #3.11B` motor). The actual return currents
can differ, because USB cables and the Sensor Nano perfboard create **parallel ground paths** between
branches (§6.11).

The switch-lamp circuit (B-06) is an **additional upstream load**: it is fed through the fuse but not
through Block #3. Under the stated normal-operation assumptions:

```text
I_first_bus_jumper (#3.2B → #3.4B) = I_Jetson + I_GeeekPi + I_divider + I_motor
I_battery = I_fuse                  = I_first_bus_jumper + I_switch_lamp
```

The current through the switch contact depends on the internal lamp-circuit topology, which is
unverified, so it is not claimed to equal either value exactly. The lamp current is small and is
**neglected in the rounded planning tables** (Table 6-3), where I<sub>battery</sub> ≈ I<sub>fuse</sub>
≈ I<sub>2→4</sub>.

Planning values for these currents are in §6.7 (Table 6-3).

### 6.7 Power budget

**Method (HR-01).** The budget is organized by battery-side branch. USB-powered devices are counted
inside the branch that powers them (Jetson or Pi), and the logic loads fed from the Motor Nano
(`+5V_LOGIC`) are counted in the Jetson branch, not in the motor branch. Ratings (what a supply can
deliver) are kept separate from consumption (what a load draws). **No branch input power is measured;
every figure below is a manufacturer figure, a derived figure or an assumption, and the result is a
planning estimate, not a verified worst case.** The router is not an onboard load.

**Table 6-1 — Load data: consumption versus rating.**

| Load | Branch | Typical / nominal consumption | Maximum specified or transient | Supply capacity (rating, not consumption) | Measured | Basis |
|---|---|---|---|---|---|---|
| Jetson module + carrier (without USB loads) | Jetson | **Assumption:** 4–8 W idle; 9–18 W with perception | Module power-mode caps 7 / 15 / 25 W (MAXN_SUPER); a mode is a module budget, not carrier input power; carrier allowance 1–3 W assumed | Barrel input range reported as 9–20 V (§6.8) | No | DS-11105-001 v1.7; assumption |
| OAK-D Lite | Jetson USB | 2.5 W idle; 4–6 W typical | 7.5 W (1.5 A at 5 V, datasheet max) | Jetson Type-A stack VBUS limit 3 A | No | Luxonis datasheet |
| RPLidar A1 + adapter | Jetson USB | ≈ 2.0–2.25 W (core 300–350 mA + motor ≈ 100 mA at 5 V) | ≈ 3–3.5 W at start (core 500–600 mA) | — | No | A1M8 datasheet |
| Motor Nano + `+5V_LOGIC` | Jetson USB | ≈ 0.4 W (Nano ≈ 30 mA est.; L298 ISS 24 mA typ; encoders ≤ 2 × 20 mA allowance; module LED ≈ 2.6 mA) | ≈ 0.55 W (ISS 36 mA max) | F1 0.5 A hold | No | ST L298 datasheet; MDU-1049 schematic; allowance |
| Sensor Nano + IMU module | Jetson USB | ≈ 0.2–0.3 W | ≈ 0.3 W | — | No | Estimate (BNO055 fusion ≈ 12 mA; BMP280 < 1 mA) |
| Raspberry Pi 5 | GeeekPi | **Assumption:** 2.5–4 W idle; 4–6 W active | 6–10 W high load (assumption); the 5 V / 5 A PSU class is a rating | GeeekPi USB-C 5.1 V / 5 A (25 W) rating | No | Raspberry Pi documentation; assumption |
| ReSpeaker XVF3800 | Pi USB | **Allowance** 0.5–1.5 W (no manufacturer figure found) | 2.5 W ceiling (500 mA at 5 V, allowance) | Pi USB 600 mA total unless the supply is recognized as 5 A | No | Allowance |
| MLX90640 + STEMMA QT 6365 | Pi header | < 0.15 W (< 23 mA MLX90640 board) | < 0.15 W | 6365 3.3 V regulator (rating not stated) | No | Adafruit |
| GeeekPi conversion loss | GeeekPi | Efficiency **assumed** η<sub>G</sub> = 0.85–0.92 | — | Not stated by the manufacturer | No | Assumption |
| Jetson carrier conversion loss (USB 5 V) | Jetson | Efficiency **assumed** η<sub>J</sub> = 0.85–0.90, applied to the whole 5 V-side Jetson load | — | — | No | Assumption |
| Divider | Divider | 159–222 µA (1.4–2.8 mW) from the 9.0 V analysis point to 12.6 V | — | — | Resistances measured (#44) | §12.2 |
| L298N quiescent (VS) | Motor | 13–22 mA (EN high, inputs low) | 50–70 mA (inputs high) | — | No | ST L298 datasheet |
| Motors (two) | Motor | **Unknown.** Parametric I<sub>M</sub> per motor; illustrative 0.25 / 0.5 / 1.0 A | Stall/rated current **unknown** for SKU-GS20179-04; analysis uses the L298 absolute-maximum 2 A DC per bridge as a stress point, not as a motor property | L298 absolute maximum 2 A DC per bridge (§8.4) | No | §8.2 |
| Switch lamp | Main | Small, unknown | — | — | No | — |

**Table 6-2 — Scenarios (planning envelopes, low–high).** Battery-side branch current I = P<sub>in</sub> / V<sub>bat</sub>;
P<sub>in</sub> = (5 V-side load) / η. The motor branch is parametric in I<sub>M</sub> (both motors, plus L298
quiescent current), taken as independent of battery voltage for this estimate.

| Scenario | Purpose | Jetson branch input | GeeekPi branch input | Motor branch current | Battery power | Battery current at 11.1 V |
|---|---|---|---|---|---|---|
| S1 Compute idle | Stationary baseline | 10–16 W | 3.4–6.8 W | 0.013–0.022 A (L298 quiescent) | 14–23 W | 1.2–2.1 A |
| S2 Sensors active, motors stationary | Perception and monitoring | 17–32 W | 5.0–9.0 W | 0.013–0.022 A | 23–41 W | 2.0–3.7 A |
| S3 Representative mobile | Expected operation | 17–32 W | 5.0–9.0 W | 0.5–1.3 A (I<sub>M</sub> ≈ 0.25–0.6 A per motor, **assumption**) | 28–55 W | 2.5–5.0 A |
| S4 High compute and motor load | Upper design assessment | 29–47 W (25 W module mode, OAK-D 6–7.5 W, lidar start) | 8.3–14.9 W | 1.3–2.1 A (≈ 0.6–1.0 A per motor, **assumption**) | 51–85 W | 4.6–7.6 A |
| S5 Startup / transient | Distribution and protection assessment | Inrush into the carrier input capacitance; lidar start current (≈ +1 W) | Inrush into the GeeekPi input | Motor starting current approaches stall current (**unknown**); C5 470 µF on the PCB and C1 220 µF on the module charge when the switch closes | **Not quantified** | Not quantified |
| S6 Motor stall / fault | Protection assessment | as S2 | as S2 | ≈ 4.1 A if both bridges reach the L298 2 A DC absolute maximum (stress point; actual stall current unknown and may be higher or lower) | 68–86 W | 6.1–7.8 A |
| S7 Combined high-compute and motor stress | Simultaneous-load and protection-coordination assessment | 47.0 W (S4 high end) | 14.9 W (S4 high end) | ≈ 4.1 A (the S6 stress point) | 107.4 W (113.6 W at 12.6 V; 98.8 W at 9.0 V) | 9.7 A (9.0 A at 12.6 V; 11.0 A at 9.0 V) |

**Table 6-3 — Battery-side currents at three pack voltages (high end of each envelope).**

| Scenario | V<sub>bat</sub> | I<sub>Jetson</sub> | I<sub>GeeekPi</sub> | I<sub>motor</sub> | I<sub>2→4</sub> (≈ battery and fuse; lamp neglected) | I<sub>4→6</sub> | I<sub>6→8</sub> | I<sub>8→10</sub>, I<sub>10→12</sub> |
|---|---|---|---|---|---|---|---|---|
| S2 | 12.6 V | 2.5 A | 0.7 A | 0.02 A | 3.3 A | 0.7 A | 0.02 A | 0.02 A |
| S2 | 9.0 V | 3.5 A | 1.0 A | 0.02 A | 4.6 A | 1.0 A | 0.02 A | 0.02 A |
| S3 | 11.1 V | 2.9 A | 0.8 A | 1.3 A | 5.0 A | 2.1 A | 1.3 A | 1.3 A |
| S3 | 9.0 V | 3.5 A | 1.0 A | 1.3 A | 5.8 A | 2.3 A | 1.3 A | 1.3 A |
| S4 | 12.6 V | 3.7 A | 1.2 A | 2.1 A | 7.0 A | 3.3 A | 2.1 A | 2.1 A |
| S4 | 11.1 V | 4.2 A | 1.3 A | 2.1 A | 7.6 A | 3.4 A | 2.1 A | 2.1 A |
| S4 | 9.0 V | 5.2 A | 1.7 A | 2.1 A | **8.9 A** | 3.7 A | 2.1 A | 2.1 A |
| S6 | 11.1 V | 2.9 A | 0.8 A | 4.1 A | 7.8 A | 4.9 A | 4.1 A | 4.1 A |
| S6 | 9.0 V | 3.5 A | 1.0 A | 4.1 A | 8.6 A | 5.1 A | 4.1 A | 4.1 A |
| S7 | 12.6 V | 3.7 A | 1.2 A | 4.1 A | 9.0 A | 5.3 A | 4.1 A | 4.1 A |
| S7 | 11.1 V | 4.2 A | 1.3 A | 4.1 A | 9.7 A | 5.4 A | 4.1 A | 4.1 A |
| S7 | 9.0 V | 5.2 A | 1.7 A | 4.1 A | **11.0 A** | 5.8 A | 4.1 A | 4.1 A |

Rows at 9.0 V use the analytical comparison point, not an approved minimum operating voltage (§6.2).

Interpretation: constant-power loads (the Jetson and the Pi behind their converters) draw **more
current as the pack discharges**. Among S1–S6 the highest planning current is ≈ 8.9 A (S4 at the
9.0 V analysis point). Because high compute demand and a motor obstruction can coincide, **S7**
combines the S4 high-end compute loads with the S6 motor stress point (HRF-04):
I = (47.0 + 14.9) W / V<sub>bat</sub> + 4.1 A ≈ 9.0 A at 12.6 V, 9.7 A at 11.1 V and 11.0 A at
9.0 V, i.e. 75–91 % of the 12 A fuse rating from simultaneous loads alone (divider and lamp
neglected). The 4.1 A motor figure is an illustrative stress point derived from the L298 absolute
maximum; it is **not** an established motor stall current, a verified worst case, a safe continuous
condition, an approved commissioning condition or an instruction to operate the motors at that
current. **S7 is not an upper bound** on system current: actual stall current, inrush, fault current,
converter behaviour and several component ratings are unknown. It shows the importance of
simultaneous loads and how little information is available for protection coordination. The first
jumper `#3.2B → #3.4B` carries the whole Block #3 load in every scenario; the battery and fuse
currents also include the small switch-lamp current (§6.6). Positive-side currents are nominal;
ground-return currents can differ because of the parallel USB and sensor ground paths (§6.11). The Revision 0 peak of "70–80 W" did not reconcile with its own line items;
it is withdrawn and replaced by this table (HR-01).

### 6.8 Distribution current and voltage assessment

All conductor resistances below are **wire only**, for annealed copper at 20 °C (14 AWG 8.29 mΩ/m,
16 AWG 13.2 mΩ/m, 18 AWG 20.9 mΩ/m). Lengths not given by the owner are **assumptions** (main path
≈ 0.9 m positive / 0.5 m ground; each bus jumper ≈ 30 mm; J5 lead ≈ 150 mm from the H-J5 selection).
Contact, terminal, fuse, fuse-holder and switch resistances are **unknown** and are excluded; each
additional 10 mΩ of series resistance adds ≈ 90–110 mV at 9–11 A.

| Item | Planning current | Assessment | Status |
|---|---|---|---|
| Main fuse (12 A, fast-blow) | ≈ 7.6 A (S4, 11.1 V) to ≈ 8.9 A (S4, 9.0 V analysis point); **S7 combined stress ≈ 9.0–11.0 A** | S4 uses ≈ 63–74 % of the rating and S7 ≈ 75–91 %. Continuous-current derating, ambient and holder heating depend on unknown manufacturer data; nuisance opening under combined compute and motor loads cannot be excluded. Conversely, a 12 A fuse may not open promptly on a motor stall or on an overload of the smaller conductors. Coordination with the smallest conductors is **not established**: the fuse is the only device protecting the 18 AWG jumpers, the J5 leads and the GeeekPi leads (see below) | Unresolved (VO-14, VO-15) |
| Fuse DC voltage rating and interrupting capability | Fault | The owner-reported 250 VDC rating does **not** establish adequate DC breaking capacity. Glass-bodied 5 × 20 mm cartridges are commonly low-breaking-capacity types (IEC 60127-2 class, rated breaking capacity specified at AC). The advertised 120C discharge rating does **not** establish the battery's prospective short-circuit current (§6.2). Whether this fuse can safely interrupt a DC fault from this battery is **not established**. Its DC voltage rating, DC interrupting capability, time-current characteristic, holder rating and coordination with the conductors and downstream components must be established **before any battery-powered test that relies on this arrangement, including bench tests** (§19.4) | Unresolved (VO-14) |
| Fuse holder | ≤ ≈ 11 A (S7) | Current rating unknown; an inline screw holder can be the limiting component | Unresolved (VO-14, VO-15) |
| Master switch (12 VDC / 20 A, supplier) | ≤ ≈ 11 A (S7) | Current rating has margin if the supplier rating is genuine for DC. The fully charged pack (12.6 V) is **5 % above the stated 12 VDC rating**; suitability at 12.6 V DC, its DC breaking behaviour and the contact rating are **not established**. It should not be relied on to break motor stall current and is not a qualified emergency stop (§19.2). Suitability is required before tests that rely on it | Unresolved (VO-15) |
| 18 AWG bus jumpers | First jumper ≈ 3.3–8.9 A across S2–S6 and **≈ 9.0–11.0 A in S7**; later positive jumpers ≤ ≈ 5.8 A (`#3.4B → #3.6B`, S7) | AWG alone does not decide suitability: conductor construction, insulation temperature rating, bundling, terminal quality, allowable drop and protection coordination all matter. As a **reference only** (flexible cord, NEC Table 400.5(A)(1)): 18 AWG 7 A / 10 A, 16 AWG 10 A / 13 A, 14 AWG 15 A / 18 A (three / two current-carrying conductors). The first jumper's S4 and S7 currents are in or above the range where that reference would call for scrutiny, and the 12 A fuse exceeds the reference value for 18 AWG, so an overload between the conductor's capability and the fuse's actual opening characteristic is not covered. I²R in the first jumper ≈ 50 mW at 8.9 A and ≈ 76 mW at 11.0 A (30 mm assumed) | Not established; VO-15 |
| 18 AWG motor-branch leads (J5) | ≤ ≈ 2.1 A planning; ≈ 4.1 A S6/S7 stress point | Within the reference values; protected only by the 12 A main fuse | VO-15 |
| Terminal strips (Blocks #1–#3) | ≤ ≈ 11 A (S7) | Current and voltage ratings unknown; to be addressed before tests that rely on them | Unresolved (VO-15) |
| Distribution voltage drop (wire only) | S4 and S7 | S4 at 9.0 V: ≈ 0.16 V battery → Jetson plug; ≈ 0.14 V → GeeekPi plug; ≈ 0.15 V → J5, plus ≈ 15 mV on the PCB `+12V` trace (38 mm × 2.5 mm, 1 oz). **S7** (12.6 V → 9.0 V): ≈ 0.15–0.19 V → Jetson plug; ≈ 0.14–0.17 V → GeeekPi plug; ≈ 0.18–0.21 V → J5, plus ≈ 31 mV on the PCB trace at 4.1 A. At S3 / 11.1 V ≈ 0.08–0.09 V. Contact, terminal, fuse, holder and switch resistances add to these | Analysis; measurement VO-16 |
| Jetson input margin | — | NVIDIA developer-forum answers citing the carrier specification SP-11324-001 report a 9–20 V input range; the official user guide gives the 5.5 × 2.5 mm jack and a 3 A VBUS limit per Type-A stack but does not state the range or the centre polarity. The range and polarity are therefore **not confirmed** from official documentation. A future warning/shutdown policy must keep the voltage **at the carrier input** above its confirmed minimum, allowing for distribution drop (≈ 0.15–0.19 V wire-only at high load, plus contacts), battery sag under load steps (ΔV = ΔI × (R<sub>battery</sub> + R<sub>distribution</sub>), R<sub>battery</sub> unknown), load transients and battery-measurement uncertainty (§12.5). No threshold is set here from the unconfirmed figure | Unresolved (VO-17) |
| GeeekPi input margin | — | Manufacturer wiki input range 9–24 V for EP-0225; the exact installed model is to be confirmed. The same considerations apply at the GeeekPi input (≈ 0.14–0.17 V wire-only drop at high load). Output 5.1 V / 5 A (25 W), USB PD 3.0 5.15 V / 5 A; the Pi's load (≈ 3–10 W est.) is well below the rating. Whether the Pi recognizes the supply as 5 A-capable (which sets its USB current limit, 600 mA vs 1.6 A) is not verified; efficiency is not stated | Unresolved (VO-18) |
| Motor supply voltage | — | Equals `VBAT_SW` minus distribution drop (≤ 12.6 V; lower operating limit not established). The motor sees a further 1.8–3.2 V less across the L298 at 1 A (§8.4) | Analysis |
| Logic power margin | — | §6.10 | VO-19 |

### 6.9 Battery endurance

E<sub>nominal</sub> = 11.1 V × 5 Ah = **55.5 Wh** (nominal stored energy). Illustrative runtime
t = E<sub>usable</sub> / P<sub>battery, average</sub>, with an **assumed** usable fraction of 80 %
(44.4 Wh). The 80 % fraction is an illustration only; it is **not** an approved LiPo discharge
policy, and the actual usable energy depends on the discharge limit chosen later, temperature, age and
load.

| Scenario | Average battery power (planning) | Runtime at 80 % usable (illustrative) | Runtime at 100 % (bound) |
|---|---|---|---|
| S1 Compute idle | 14–23 W | ≈ 1.9–3.3 h | ≈ 2.4–4.1 h |
| S2 Sensors active, stationary | 23–41 W | ≈ 1.1–2.0 h | ≈ 1.3–2.5 h |
| S3 Representative mobile | 28–55 W | ≈ 0.8–1.6 h | ≈ 1.0–2.0 h |

No runtime has been measured. Battery-side power and endurance are verification obligations
(VO-20, VO-21).

### 6.10 `+5V_LOGIC` voltage margin (DX-12)

`+5V_LOGIC` is not a regulated 5 V rail. It is the Motor Nano's 5 V pin (`NANO_5V_RAW`, J7.12) —
Jetson USB VBUS after the Nano's USB input circuit — passed through F1 (RXEF050). With the module's
**5V_Enable jumper removed** (owner-confirmed), the L298N module takes its logic supply from
`+5V_LOGIC` through J6.1; its onboard regulator is not fed.

- The owner has reported Nano 5 V rail figures of ≈ 4.573 V to 4.8 V on previously tested Nano
  boards, and has observed no L298N operational problem in earlier testing. The directly measured
  historical value is **≈ 4.650 V** (DMM, Sensor Nano powered from the bench host's USB port;
  owner-reported) (ERR-HW-02, SRB-02).
- The **≈ 4.573 V** figure (#44) is **not a supply measurement**. It is an effective ADC conversion
  reference inferred from historical A0 voltages and ADC counts (§12.2). It is not a measured AVcc,
  not a verified minimum Nano supply voltage, not a lower bound on the Motor Nano rail and not an
  established L298N logic-supply condition. Neither 4.650 V nor 4.573 V establishes the **Motor Nano**
  rail on the installed PCB under load (VO-19).
- Clone USB input circuits vary (the Arduino reference design uses a 500 mA PTC and a Schottky
  "auto-selector" diode; CH340 clones are unverified — HR-04).
- **F1 carries only the downstream `+5V_LOGIC` loads (HRF-03).** The Motor Nano's own operating
  current is drawn from `NANO_5V_RAW` upstream of F1 and does not pass through it. It remains part of
  the Jetson USB branch budget (Table 6-1).

  ```text
  Jetson USB VBUS → Motor Nano USB input circuit → NANO_5V_RAW
      ├── Motor Nano internal consumption            (not through F1)
      └── F1 → +5V_LOGIC → L298N logic supply (VSS), left and right encoder supplies, module power LED
  ```

- I<sub>F1</sub> = I<sub>L298 logic</sub> + I<sub>encoders</sub> + I<sub>LED</sub> = 24–36 mA + 2 × 20 mA
  (allowance) + ≈ 2.6 mA ≈ **67–79 mA**. The L298 figure is the DS0218 I<sub>SS</sub> with the bridges
  enabled and the inputs low; it is lower with inputs high or the bridges disabled. The encoder figure
  is an allowance, not a measurement (motor data unknown, VO-13).
- F1 drop = I<sub>F1</sub> × R<sub>F1</sub>, with the Littelfuse RXEF050 resistance range 0.50 Ω
  (minimum) to 1.17 Ω (maximum, one hour after a trip; provisional, to be confirmed against the current
  datasheet): ≈ **33–92 mV**. R<sub>F1</sub> depends on the device's history and temperature.
- **Illustrative calculations, not measured or established bounds.** With the directly measured
  historical 4.650 V rail (Sensor Nano, bench-host USB) the F1 drop would give ≈ **4.56–4.62 V** at
  `+5V_LOGIC`; with the reported upper figure of 4.8 V, ≈ 4.71–4.77 V; together ≈ **4.56–4.77 V**.
  *If* the supply were assumed to be 4.573 V, the calculated value would be ≈ 4.48 V; that is a
  conditional illustration only, because 4.573 V is a conversion parameter, not a supply voltage.
  The actual Motor Nano supply voltage is unverified, capacitor charging (C3 and the module's C2)
  draws additional transient current at power-up, and PCB trace, connector and harness drops are not
  included.
- The ST L298 logic supply V<sub>SS</sub> is specified **4.5 V minimum**, 5 V typical, 7 V maximum
  (DS0218 electrical characteristics).

**Disposition.** The illustrative values lie within about 0.06–0.27 V of the L298 V<sub>SS</sub>
minimum of 4.5 V (and would be below it under the conditional 4.573 V assumption); the excluded drops
or a lower Motor Nano rail could take the actual value below it.
This is a **potential margin concern, not a demonstrated failure**. The input thresholds
(V<sub>IH</sub> ≥ 2.3 V) are not at risk. The architecture is retained (owner decision).
Measurement of `+5V_LOGIC` at TP2 under representative operating conditions is carried forward
(VO-19). No redesign is proposed in this revision.

The MDU-1049 reference schematic places C2 (220 µF) and the power LED (R1 1 kΩ + D9) on the module
+5V net. With 5V_Enable removed these load `+5V_LOGIC` (≈ 2.6 mA LED; C2 adds inrush when the Nano
powers up), in addition to PCB C3 (10 µF) and C1, C2, C4 (100 nF).

### 6.11 Grounding (DX-22)

**Figure 5 — Ground topology (owner-confirmed as built).** All nodes are one electrical ground;
the figure shows which conductors can carry return current. Nothing here has been measured.

```mermaid
flowchart TB
  BN["Battery negative"] -->|"14 AWG"| G12["#1.2"]
  G12 -->|"14 AWG"| G22["#2.2"]
  G22 -->|"14 AWG jumper"| G24["#2.4"]
  G22 -->|"lamp return"| LAMP["Switch lamp"]
  G24 -->|"14 AWG"| G31["#3.1"]
  G31 -->|"18 AWG jumper"| G33["#3.3"]
  G33 -->|"18 AWG"| G35["#3.5"]
  G35 -->|"18 AWG"| G37["#3.7"]
  G37 -->|"18 AWG"| G39["#3.9"]
  G39 -->|"18 AWG"| G311["#3.11"]
  G33 -->|"16 AWG barrel return"| JG["Jetson ground"]
  G35 -->|"18 AWG"| GPG["GeeekPi / Pi ground"]
  G37 -->|"18 AWG 220 mm"| PR2["Perfboard row 2"]
  G311 -->|"18 AWG J5.2"| PCBG["PCB GND pour"]
  PCBG -->|"J6.2"| LG["L298N GND<br/>motor return"]
  PCBG -->|"J1.2 / J2.2"| EG["Encoder grounds"]
  PCBG -->|"J7.14 / J8.12"| MNG["Motor Nano GND"]
  MNG -->|"USB cable ground"| JG
  PR2 -->|"jumper"| PR4["Row 4: R2 lower end"]
  PR2 -->|"jumper"| PR5["Row 5"]
  PR4 -->|"terminal"| SNG["Sensor Nano GND"]
  PR5 -->|"Gravity cable"| IG["IMU module GND"]
  SNG -->|"USB cable ground"| JG
  JG -->|"USB grounds"| UG["OAK-D, lidar adapter grounds"]
  GPG --> PIP["Pi: ReSpeaker, STEMMA QT, MLX90640 grounds"]
```

**Parallel return paths (as built):**

1. **Motor return.** L298N GND → J6.2 → PCB pour → J5.2 → `#3.11` → jumpers → `#3.3`/`#3.1`. In
   parallel: PCB pour → Motor Nano GND → USB ground → Jetson → 16 AWG barrel return → `#3.3`. Part of
   the motor return current can flow through the Motor Nano USB cable and the Jetson.
2. **Jetson return.** Jetson → barrel return → `#3.3`. In parallel: Jetson USB ground → Motor Nano →
   PCB → J5.2 → `#3.11` → jumpers back to `#3.3`; and Jetson USB ground → Sensor Nano → perfboard row 4 →
   row 2 → 220 mm lead → `#3.7` → jumpers to `#3.3`.
3. **IMU return.** IMU GND → Gravity cable → perfboard row 5 → row 2 → row 4 → Sensor Nano GND (and row 2
   → `#3.7`). The IMU's ground is connected to the Sensor Nano ground only **through the perfboard
   jumpers via row 2** (owner-confirmed).
4. **Pi branch.** The Pi, GeeekPi, ReSpeaker and MLX90640 share the GeeekPi return to `#3.5`. No
   wired link to the Jetson exists other than the bus (the network is Wi-Fi), so the Pi branch has no
   parallel path in the evidence.

**Consequences (design information).** Parallel paths share current in inverse proportion to their
resistance. As an **illustration only** (assumed ≈ 0.2 Ω for a USB cable ground conductor), a few
per cent of the motor return could flow through the Motor Nano USB ground — of the order of tens to
a hundred milliamperes at 1–4 A motor current — and a similar order of the Jetson's return through
each Nano's USB ground. The effects to expect are shared-impedance coupling (motor current
transients appearing as ground offsets at the Motor Nano, the encoders and the Sensor Nano), offset
and noise in the battery ADC reading (A0 is referenced to Sensor Nano ground, which is connected to
the bus at `#3.7` but also to the Jetson through USB), I²C noise margin, and current in thin USB
conductors. **No undesirable ground current has been measured**; magnitudes depend on actual
conductor and contact resistances (VO-22).

**Potential future improvements (not selected):** a deliberate common ground distribution (a
defined star or ground bar) with each branch returning on its own conductor; separation of the
high-current motor return from sensor and logic returns; keeping the divider reference at a point
that carries no load current. The as-built ground topology is retained (owner decision).

### 6.12 Protection: existing state and potential future improvements

| Function | Existing (as built) | Status |
|---|---|---|
| Overcurrent protection | One 12 A fast-blow glass fuse between `#1.1B` and `#2.1A`; protects everything downstream | Owner-confirmed; DC breaking capacity, curve and holder rating unknown |
| Branch overcurrent protection | **None** (no branch fuses) | Owner-confirmed |
| Switching | Master switch on the positive conductor; removes `VBAT_SW` from **all** loads, including both computers; not a qualified emergency stop | Owner-confirmed; 12.6 V suitability unknown |
| Motor isolation | **None independent** of the master switch (§19.2) | Owner-confirmed; DD-01 |
| PCB `+12V` protection | No fuse, reverse-polarity device or TVS on PCB RevA; J5 keyed Micro-Fit (mechanical protection only) | As-designed |
| PCB `+12V` bulk / decoupling | C5 470 µF 25 V, C6 100 nF 50 V; module C1 220 µF / 35 V (reference schematic) | As-designed / reference |
| `+5V_LOGIC` | F1 RXEF050, 0.5 A hold / 1.0 A trip | As-designed |
| Nano USB input protection | Clone-dependent; reference design has a 500 mA PTC and a Schottky diode — **unverified on the installed clones** (HR-04) | Unresolved |
| Motor suppression capacitors | Design BOM notes call for 100 nF across each motor; presence not recorded | Unresolved (VO-08) |
| Polarity identification | J5 leads both black; polarity by pin only | Owner-confirmed |

**Potential future improvements** (recorded only; not selected or authorized; separate from the
as-built baseline): individual branch fuses coordinated with branch conductors; a main fuse with a
documented DC interrupting rating adequate for the battery; higher-current distribution jumpers or a
different distribution arrangement (for example feeding the bus at its centre or using a bus bar);
independent motor-power isolation (§19.4); a deliberate ground distribution topology (§6.11);
positive-conductor identification on the J5 harness; defined electrical startup/reset states for the
L298N inputs; improved current and voltage monitoring.

---

## 7. Compute and microcontrollers

### 7.1 Computers

| Item | Role (launch files) | Power | Interfaces used | Status |
|---|---|---|---|---|
| Jetson Orin Nano Super dev kit, in Waveshare aluminium case with two ≈ 170 mm antennas | `billiebot_base` (Motor Nano bridge), lidar, Nav2/SLAM/EKF, OAK-D detector, `dog_locator`, mission; host of the Sensor Nano (production integration is a software-design input) | Directly from `VBAT_SW` (`#3.3A/#3.4A`), 16 AWG, DC5525 plug; no separate regulator | USB: Motor Nano, Sensor Nano, OAK-D Lite, lidar adapter; Wi-Fi | Owner-confirmed as-built |
| Raspberry Pi 5 | Thermal node, audio classifier, cognition/report server | GeeekPi PD board USB-C output (GeeekPi DC input from `#3.5A/#3.6A`) | USB: ReSpeaker; GPIO header: STEMMA QT 6365 → MLX90640 (I²C bus 1); Wi-Fi | Owner-confirmed as-built |

### 7.2 Microcontrollers

| Item | MCU | Firmware | Serial | Pins used | Power | Status |
|---|---|---|---|---|---|---|
| Motor Nano | ATmega328P, 16 MHz; CH340 | ROSArduinoBridge **RevB** family (L298 driver, Arduino encoder counter, servos disabled) | USB to **Jetson**, **57600** baud | D3, D9, D10, D11 (PWM out); A4, A5, D6, D7 (encoder in). **A0 has no external connection** (owner) | Jetson USB | Owner-confirmed installed on PCB RevA with no added leads (RQ-04); flashed build unrecorded (VO-01) |
| Sensor Nano | ATmega328P, 16 MHz; CH340 | `sensor_nano.ino` | USB to **Jetson**, **115200** baud, CRC-framed records | A0 (battery), A4/A5 (I²C); 5V and GND to the IMU and perfboard | Jetson USB | Owner-confirmed as-built |

Both Nanos are CH340 clones on the Jetson. Toolchain: `arduino:avr` 1.8.8, FQBN
`arduino:avr:nano:cpu=atmega328` or `atmega328old` (bootloader-dependent).

### 7.3 Host-to-peripheral table

| Peripheral | Host | Physical link | Device / bus identifier (as configured) | Protocol / rate | Configuration source | Status |
|---|---|---|---|---|---|---|
| Motor Nano | Jetson | USB (CH340, VID 1a86), Mini-USB | `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` | 57600 baud, ROSArduinoBridge | `base_driver.yaml` | Owner-confirmed host; **ambiguous by-id** with two CH340 devices on the same host (DX-14) |
| Sensor Nano | Jetson | USB (CH340), Mini-USB | Bench configuration only | 115200 baud | `billiebot_sensor_tests` | Owner-confirmed host; production node and device naming are software-design inputs |
| RPLidar A1 | Jetson | USB via CP2102 adapter + 7-pin dev-kit cable | `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0` | 115200 baud, `Standard` mode | `lidar.yaml` | Owner-confirmed; As-configured |
| OAK-D Lite | Jetson | USB-C (USB 3) | depthai discovery | USB 3 | `perception.yaml` | Owner-confirmed; cable and power suitability to verify (VO-12) |
| MLX90640 | Pi | GPIO header → Adafruit 6365 → STEMMA QT cable → MLX90640 breakout | I²C bus 1, 0x33 | I²C; refresh 8 Hz, publish 4 Hz | `perception.yaml` | Owner-confirmed |
| ReSpeaker XVF3800 | Pi | USB-A (Pi) to USB-C (array), direct, no hub | ALSA name substring `XVF3800` | UAC 2.0, 16 kHz, 2 channels used | `audio.yaml` | Owner-confirmed (RQ-07) |
| Jetson ↔ Pi | both | Wi-Fi through the external router | CycloneDDS static peers, multicast disabled (addresses not reproduced) | DDS | `cyclonedds.xml` | As-configured |

Physical USB port numbering and persistent Linux device naming (for example `/dev/serial/by-path`)
remain software-integration activities (VO-11).

**Figure 6 — Host-to-peripheral topology (as built).**

```mermaid
flowchart LR
  subgraph JETSON["Jetson Orin Nano Super"]
    JU["USB host ports<br/>port allocation to be recorded"]
    JW["Wi-Fi + 2 antennas"]
  end
  subgraph PI5["Raspberry Pi 5"]
    PU["USB-A"]
    PH["GPIO header pins 1-6"]
    PW["Wi-Fi"]
  end
  MN["Motor Nano CH340<br/>57600"] --> JU
  SN["Sensor Nano CH340<br/>115200"] --> JU
  LD["CP2102 adapter to A1M8<br/>115200"] --> JU
  OK["OAK-D Lite<br/>USB 3"] --> JU
  XV["ReSpeaker XVF3800<br/>USB-C, direct"] --> PU
  PH --> STQ["Adafruit 6365<br/>STEMMA QT"]
  STQ --> TH["MLX90640 at 0x33"]
  JW -.-|"Wi-Fi"| RT["External router"]
  PW -.-|"Wi-Fi"| RT
```

---

## 8. Motor drive

### 8.1 Drive chain

**Figure 7 — Motor-drive signal chain (as built; harness mappings owner-confirmed).**

```mermaid
flowchart LR
  subgraph NANO["Motor Nano RevB"]
    D3["D3 PWM - IN1"]
    D9["D9 PWM - IN2"]
    D10["D10 PWM - IN3"]
    D11["D11 PWM - IN4"]
    ENCIN["A4 A5 left / D6 D7 right<br/>PCINT, 4x decode"]
  end
  subgraph PCB["PCB RevA"]
    J8["J8.10 / J8.4 / J8.3 / J8.2"]
    J3["J3.1-J3.4"]
    J4["J4.1-J4.4"]
    J1["J1 left motor"]
    J2["J2 right motor"]
  end
  subgraph DRV["L298N module<br/>ENA, ENB jumpers installed"]
    INH["IN1-IN4 header"]
    BR["Bridge A: OUT1/OUT2<br/>Bridge B: OUT3/OUT4"]
  end
  D3 --> J8
  D9 --> J8
  D10 --> J8
  D11 --> J8
  J8 --> J3
  J3 -->|"H-J3: J3.n to INn"| INH
  INH --> BR
  BR ==>|"H-J4 corrected:<br/>OUT3, OUT2, OUT4, OUT1<br/>to J4.1-J4.4"| J4
  J4 ==> J1
  J4 ==> J2
  J1 -->|"encoder A/B"| ENCIN
  J2 -->|"encoder A/B"| ENCIN
```

Channel assignment (As-designed; consistent with the historical 2026-08-25 test):
**bridge A (IN1/IN2, OUT1/OUT2) = left motor; bridge B (IN3/IN4, OUT3/OUT4) = right motor.**

### 8.2 Motors and encoders

| Property | Value | Status |
|---|---|---|
| Family / label | JGA25-371, label **"DC12V130RPM"** | Owner-confirmed (motor label, RQ-02) |
| SKU | **SKU-GS20179-04** | Owner-confirmed (label) |
| Quantity | Two (left and right) | Owner-confirmed |
| Nominal voltage | 12 V DC | Label |
| Labelled output speed | 130 rpm | Label |
| Gear ratio | **Unresolved** | No manufacturer datasheet for this SKU was found |
| Encoder pulses per motor revolution | **Unresolved** | — |
| Encoder output type (open collector, push-pull, pull-up value) | **Unresolved** (F-47) | — |
| Rated load current, stall current, stall torque | **Unresolved** | — |
| Lead colour order at the motor connector | Red, black, yellow, green, blue, white | Owner photograph; the function of each lead for this SKU is not documented (the common JGA25-371 convention is motor +, encoder GND, A, B, encoder VCC, motor −) |
| Mass | 0.099 kg | CAD |

Online listings associated with "GS20179" are marketplace pages covering several speed and voltage
variants (including 24 V listings); no authoritative datasheet was found. The physical label takes
precedence. Datasheets held in the owner archive describe **other** JGA25-371 variants (a 126 rpm
1:34 variant and the Seeed 114090047 350 rpm variant); they are **not** substituted for the
installed motor, and Revision 0 figures derived from them (126 rpm, 1 A stall, 12 counts per
revolution, 1:34) are withdrawn.

**Encoder counts per wheel revolution.** The configured `encoder_ticks_per_rev: 2000.0` is a
**historical empirical V1 value** (BillieBot V1 prototype), retained as a provisional nominal
reference. It is not an accepted V2 calibration. The 2026-08-25 hand-turn counts (−1969 / 1970,
§8.3) are a **hint** only: the record does not establish that exactly one wheel revolution was made.
The V2 value is to be established by calibration under Option C+ (§20, VO-07).

**Nominal kinematics** (r = 0.034 m; firmware PID frame 33 ms ⇒ 30.303 Hz):

| Quantity | Value | Note |
|---|---|---|
| Rim speed at the labelled 130 rpm | v = 2π × 0.034 × 130 / 60 ≈ **0.463 m/s** | Nominal kinematic conversion of a label value; **not** a verified maximum robot speed |
| Wheel speed at the configured Nav2 limit 0.3 m/s | ≈ 84 rpm | — |
| Outer-wheel speed at v<sub>x</sub> 0.3 m/s with ω<sub>z</sub> 1.0 rad/s (b = 0.310 m) | 0.455 m/s ≈ 98 % of the 130 rpm rim speed | Parameter-dependent; the combined limits leave little or no margin at nominal values |
| 1 count per PID frame (cpl) at cpr 2000 | 3.237 mm/s | Integer cpl quantization |
| Counts per PID frame at 130 rpm, cpr 2000 | ≈ 143 | — |
| Encoder edge rate per wheel at 130 rpm, cpr 2000 | ≈ 4330 counts/s | — |

Actual speed depends on battery voltage, the L298 voltage drop, mechanical load and the motor's
characteristics. As an illustration only, if speed scaled with applied voltage, an L298 drop of
1.8–3.2 V would leave ≈ 7.9–10.8 V at the motor for an 11.1–12.6 V pack, i.e. roughly 85–115 rpm
(≈ 0.30–0.42 m/s) unloaded, and less at 9 V. Low robot speed does not imply low motor current:
load, obstruction, starting, stall and closed-loop PWM demand can all draw substantial current.

### 8.3 Historical bench evidence (2026-08-25, firmware `d3224f0`, previous J4 wiring)

From `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md` §5.1 (historical reference, at commit `30073c4`; verbatim excerpt in [`docs/historical_bench_testing/MOTOR_DRIVE_BENCH_OBSERVATIONS_2026-08-25.md`](../historical_bench_testing/MOTOR_DRIVE_BENCH_OBSERVATIONS_2026-08-25.md)). **Historical:** the test was performed
with the **previous J4 harness**, which the owner wired from the erroneous silkscreen legend
(§9.5). In `d3224f0`, L_FWD = D10, L_BACK = D11, R_FWD = D3, R_BACK = D9 (a mapping later found to
be wrong for the PCB).

| Stimulus | Pin driven | PCB net | Observed (previous wiring) |
|---|---|---|---|
| `o 100 0` | D10 | IN3 | Right wheel backward |
| `o -100 0` | D11 | IN4 | Right wheel forward |
| `o 0 100` | D3 | IN1 | Left wheel forward |
| `o 0 -100` | D9 | IN2 | Left wheel backward |
| Left wheel turned by hand (direction not recorded) | — | ENC_L | `e` → `-1969 0` |
| Right wheel turned by hand (direction not recorded) | — | ENC_R | `e` → `0 1970` |

What this evidence still establishes: IN1/IN2 move the left wheel and IN3/IN4 the right wheel
(bridge-to-wheel assignment is independent of the J4 pair polarity), and both encoders produce
counts. RevB (`3292ff0`) set LEFT_FORWARD = D3 (IN1), RIGHT_FORWARD = D11 (IN4) and negated the left
encoder **to match this wiring**.

**Predicted effect of the J4 correction (an engineering prediction, not a fact).** Tracing the
previous harness (L298N OUT1 → J4.2 → J1.1; OUT4 → J4.1 → J2.6), IN1 high put J1.1 positive and the
left wheel turned forward; IN4 high put J2.6 positive and the right wheel turned forward. With the
corrected harness (OUT1 → J4.4 → J1.6; OUT4 → J4.3 → J2.1) the polarity at each motor is reversed.
**If nothing else in the motor path changed, RevB "forward" commands would now turn both wheels
backward.** The encoder signals do not pass through J4, so the encoder signs are unchanged. Under
closed-loop `m` commands, sign(PWM) would then oppose sign(Δcount): a positive-feedback runaway to
`MAX_PWM`. The final direction conventions must be **determined experimentally** (VO-06); encoder
signs must **not** be reversed automatically because the motor wires were corrected, and firmware is
changed later only if the test results require it. Until then:

- `m` (closed-loop) commands are **not authorized**; wheel identity, physical direction and count
  sign are to be checked first with open-loop `o` commands at low PWM, in a future, separately
  authorized test performed under the Motor power isolation rule and only after the applicable
  electrical safety prerequisites (§19.4) are met. Nothing here authorizes running the motors now;
- the conditions of DD-01 (§19.4) apply before closed-loop operation.

### 8.4 L298N module and L298 limits

**Identification.** The owner identifies the installed module as the "L298N Dual H-Bridge Motor
Driver" and provides the Handson Technology datasheet (module **MDU-1049**) as its reference
documentation. Exact manufacturing equivalence of the installed module to that reference schematic is
**unverified** (VO-10).

**Reference schematic review (MDU-1049).** Each statement was checked against the reference
schematic:

| Feature | Reference schematic | Disposition |
|---|---|---|
| Separate motor and logic supplies | VS (L298 pin 4) on VCC; VSS (pin 9) on the module +5V net | Confirmed |
| Onboard regulator | 78M05 fed from VCC through jumper J8 ("5V Enable"); output on +5V with C2 220 µF / 35 V | Confirmed |
| Regulator-enable jumper | J8, "5V Enable" | Confirmed |
| ENA / ENB jumpers | EN A and EN B brought to header J3; adjacent single pins J5 and J7 on +5V (the enable jumper positions — inferred from the drawing) | Confirmed (pin function partly inferred) |
| Flyback diodes | Eight: D1–D4 from the outputs to VCC, D5–D8 from GND to the outputs | Confirmed |
| IN1–IN4 pull-downs | **None shown**: IN1–IN4 go from header J1 directly to L298 pins 5, 7, 10, 12 | Confirmed (absence) |
| Current-sense pins | SENSE A (pin 1) and SENSE B (pin 15) tied to GND | Confirmed |
| Active current limiting | **None shown** | Confirmed (absence) |
| Other | C1 220 µF / 35 V on VCC; power LED (R1 1 kΩ + D9) on +5V; power terminal 1 = VCC, 2 = GND, 3 = +5V | Recorded |
| Brief data | Input 3.2–40 V; supply 5–35 V; "peak current 2 A"; logic current 0–36 mA; maximum power 20 W (75 °C); size given as 3.4 × 4.3 × 2.7 cm in text but 43 × 43 mm in the drawing (internal inconsistency) | Manufacturer statements; not measured |

**Jumper configuration (Owner-confirmed as-built):**

| Jumper | State | Consequence |
|---|---|---|
| ENA | **Installed** | Bridge A permanently enabled; not controllable by the Nano |
| ENB | **Installed** | Bridge B permanently enabled |
| 5V_Enable | **Removed** | The 78M05 is not fed; the module logic is supplied from `+5V_LOGIC` via J6.1 |

This settles the intended configuration. The Revision 0 back-feed concern is **not** an established
wiring fault. Back-feeding remains a **hazard** if the 5V_Enable jumper is ever installed: the
78M05 output would then drive `+5V_LOGIC`, the encoders and, through F1, the Motor Nano's 5 V rail
(§19.3, SH-08). The absence of defined input states during MCU reset remains a concern under DD-01.

**Module interface (as built):**

| Module terminal | Function | Connects to | Status |
|---|---|---|---|
| VCC / +12V (VS) screw terminal | Motor supply | PCB J6.3 (`+12V` = `VBAT_SW`) via H-J6 | Owner-confirmed (RQ-05) |
| GND screw terminal | Common ground | PCB J6.2 via H-J6 | Owner-confirmed |
| +5V screw terminal | Logic supply input | PCB J6.1 (`+5V_LOGIC`) via H-J6 | Owner-confirmed |
| IN1–IN4 header | Bridge inputs | PCB J3.1–J3.4 via H-J3 (J3.n → INn) | Owner-confirmed |
| OUT1 / OUT2 | Bridge A | J4.4 / J4.2 → J1.6 / J1.1 (left) | Owner-confirmed (corrected) |
| OUT3 / OUT4 | Bridge B | J4.1 / J4.3 → J2.6 / J2.1 (right) | Owner-confirmed (corrected) |

**L298 IC limits (ST DS0218), kept distinct:**

| Category | Values |
|---|---|
| **Absolute maximum ratings** | V<sub>S</sub> 50 V; V<sub>SS</sub> 7 V; input and enable voltage −0.3 to 7 V; output current per channel **2 A DC**, 2.5 A repetitive (80 % on / 20 % off, t<sub>on</sub> = 10 ms), 3 A non-repetitive (t = 100 ms, as printed in DS0218 Rev 5); sensing voltage −1 to 2.3 V; P<sub>tot</sub> 25 W at T<sub>case</sub> = 75 °C; junction operating −25 to 130 °C |
| **Specified operating conditions / characteristics** (V<sub>S</sub> = 42 V, V<sub>SS</sub> = 5 V, T<sub>j</sub> = 25 °C) | V<sub>S</sub> from V<sub>IH</sub> + 2.5 V to 46 V; V<sub>SS</sub> 4.5 / 5 / 7 V (min / typ / max); I<sub>SS</sub> 24 / 36 mA (inputs low), 7 / 12 mA (inputs high), 6 mA (EN low); I<sub>S</sub> 13 / 22 mA (inputs low), 50 / 70 mA (inputs high); V<sub>IL</sub> −0.3 to 1.5 V; V<sub>IH</sub> 2.3 V to V<sub>SS</sub>; total drop (source + sink) 1.80 V typ / 3.2 V max at 1 A, 4.9 V max at 2 A; 100 nF required at the V<sub>S</sub> and V<sub>SS</sub> pins |
| **Thermal data** | Multiwatt15: R<sub>th j-case</sub> 3 °C/W, R<sub>th j-amb</sub> 35 °C/W (IC without heat sink) |
| **Module thermal capability** | Not specified beyond the module brief (20 W at 75 °C); heat-sink size and airflow in the robot unknown |
| **Experimentally verified operating current** | **None** |

The **2 A DC per bridge is an absolute maximum**, not a guaranteed continuous operating capability
of the installed module (HR-03). Detailed thermal modelling is deferred (owner direction).
Indicatively, the bridge dissipation is the total drop times the current: at 1 A per bridge,
≈ 1.8–3.2 W per bridge (≈ 3.6–6.4 W for both); at 2 A, up to ≈ 9.8 W per bridge from the maximum drop
— plus ≈ 0.9 W quiescent V<sub>S</sub> dissipation (70 mA max at 12.6 V, inputs high). Motor current,
module temperature and the L298 voltage drop are to be characterized (VO-09).

**Firmware drive behaviour (RevB, As-designed):**

- Sign-magnitude PWM: `analogWrite` on the "forward" pin and 0 on the "backward" pin (and vice
  versa). D3/D11 Timer2, D9/D10 Timer1, both ≈ 490 Hz (audible).
- Speed 0 writes 0 to both pins: with EN jumpered high, that is **brake** (fast motor stop), not
  coast.
- `MAX_PWM` 255; PID frame 33 ms (≈ 30.3 Hz); auto-stop 500 ms after the last motor command.
- `initMotorController()` writes D12/D13 HIGH; these pins are unrouted on PCB RevA (vestigial;
  DX-20).

**Figure 8 — L298N interface (as built).**

```mermaid
flowchart LR
  subgraph PCBSIDE["PCB RevA side"]
    J63["J6.3 +12V"]
    J62["J6.2 GND"]
    J61["J6.1 +5V_LOGIC"]
    J3x["J3.1-J3.4 IN1-IN4"]
    J4x["J4.1-J4.4"]
  end
  subgraph MOD["L298N module, MDU-1049 reference"]
    VS["VCC terminal (VS)"]
    G["GND terminal"]
    V5["+5V terminal"]
    REG["78M05<br/>5V_Enable REMOVED"]
    EN["ENA / ENB jumpers<br/>INSTALLED"]
    INP["IN1-IN4 header<br/>no pull-downs"]
    OA["OUT1 / OUT2"]
    OB["OUT3 / OUT4"]
  end
  J63 ==> VS
  J62 --- G
  J61 ==> V5
  VS -.-x|"not connected: jumper removed"| REG
  V5 --> EN
  J3x --> INP
  OA ==>|"OUT1 to J4.4, OUT2 to J4.2"| J4x
  OB ==>|"OUT3 to J4.1, OUT4 to J4.3"| J4x
```

---

## 9. Motor Interconnect PCB RevA

### 9.1 Identity and validation

| Property | Value | Status |
|---|---|---|
| Source | KiCad 10.0.5 project in [`hardware/electrical/motor_interconnect_pcb/RevA/kicad/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md) | As-designed |
| Fabrication data | Gerbers, drill files and job file in `RevA/manufacturing/`, plus the archive that was sent for fabrication; archive equivalence and `SHA256SUMS` recorded in the PCB README | As-fabricated (bare boards) |
| Board | 95 × 65 mm, 2-layer, 1.6 mm FR-4, 1 oz copper, HASL; edge (0, 0)–(95, 65) mm | As-designed / As-fabricated |
| Silkscreen | "BILLIEBOT MOTOR INTERCONNECT REV A", "REQUIRES FIRMWARE: REV B", "MOTOR NANO / USB ^ JETSON", "MOTOR NANO BODY NO TALL COMPONENTS", connector labels. **The J4 output legend is erroneous** (known artwork defect, §9.5); the other legends agree with the netlist | As-designed |
| Design checks | ERC 0 errors / 0 warnings, **with 4 checks ignored by the project settings**; DRC 0 errors, 20 silkscreen-to-edge warnings, 0 unconnected pads, **with 5 checks ignored by the project settings** (EV-01). Rule checks of the design files only: not electrical validation or assembly qualification | As-designed (rule-checked in T02) |
| Assembly | 5 SMD 1206 capacitors hand-soldered; THT parts as per BOM (PCB README) | As-fabricated; **the installed board's assembly and inspection are not recorded** (VO-03) |
| Installation | RevA installed in the robot with the Motor Nano and the L298N stack; no additional leads or jumpers to the Nano | Owner-confirmed (RQ-04) |
| Mounting | 4 × M3: H1 (7, 58), H2 (88, 58), H3 (7, 7), H4 (88, 7) mm, each with a copper keepout | As-designed |
| Copper | GND pour on top (`GND_TOP`) and bottom (`GND_BOT`); 40 vias | As-designed |

**Figure S1 — Schematic (exported from the KiCad source with `kicad-cli`, unmodified).**

![Motor Interconnect PCB RevA schematic](figures/hardware_v2/motor_interconnect_reva_schematic.svg)

**Figure S2 — PCB top view (F.Cu, F.Silkscreen, Edge.Cuts; exported from the KiCad source).**

![Motor Interconnect PCB RevA top view](figures/hardware_v2/motor_interconnect_reva_pcb_top.svg)

**Figure 9 — PCB RevA connector-level block diagram.**

```mermaid
flowchart LR
  J5["J5 12V IN<br/>1 +12V, 2 GND"] ==>|"+12V 2.5 mm"| J6["J6 L298 PWR<br/>1 +5V_LOGIC, 2 GND, 3 +12V"]
  J5 ==> C56["C5 470 uF, C6 100 nF<br/>TP1"]
  J7["J7 Motor Nano left row<br/>12 = 5V, 14 = GND<br/>8 = A4, 9 = A5"] -->|"NANO_5V_RAW"| F1["F1 RXEF050"]
  F1 ==>|"+5V_LOGIC 0.6 mm"| J6
  F1 ==> C14["C1-C4, TP2"]
  F1 ==>|"J1.5 / J2.5"| ENCV["Encoder VCC"]
  J8["J8 Motor Nano right row<br/>10 = D3, 4 = D9, 3 = D10, 2 = D11<br/>7 = D6, 6 = D7, 12 = GND"] -->|"IN1-IN4 0.3 mm"| J3["J3 L298 CTRL<br/>1 IN1, 2 IN2, 3 IN3, 4 IN4"]
  J4["J4 L298 OUT 2x2<br/>1 OUT3, 2 OUT2, 3 OUT4, 4 OUT1"] ==>|"OUT1 / OUT2 1.5 mm"| J1["J1 LEFT MOTOR<br/>6 OUT1, 1 OUT2"]
  J4 ==>|"OUT3 / OUT4 1.5 mm"| J2["J2 RIGHT MOTOR<br/>6 OUT3, 1 OUT4"]
  J1 -->|"ENC_L_A / B"| J7
  J2 -->|"ENC_R_A / B"| J8
```

### 9.2 Bill of materials (populated)

| Ref | Value / part | Footprint | Function | Status |
|---|---|---|---|---|
| J1, J2 | JST PH S6B-PH-K-S, 6-pos, 2.0 mm, side entry | `JST_PH_S6B-PH-K_1x06_P2.00mm_Horizontal` | Left / right motor + encoder | As-designed |
| J3 | JST XH S4B-XH-A, 4-pos, 2.5 mm, side entry | `JST_XH_S4B-XH-A-1_1x04_P2.50mm_Horizontal` | L298N IN1–IN4 | As-designed |
| J4 | Molex Micro-Fit 3.0 43045-0400, 2 × 2, 3.0 mm, right angle | `Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal` | L298N OUT1–OUT4 | As-designed |
| J5 | Molex Micro-Fit 3.0 43650-0200, 1 × 2, right angle | 43650-0200 | 12 V input | As-designed |
| J6 | Molex Micro-Fit 3.0 43650-0300, 1 × 3, right angle | 43650-0300 | L298N power (+5V_LOGIC, GND, +12V) | As-designed |
| J7, J8 | 1 × 15 female socket, 2.54 mm (design BOM notes: Samtec SSQ-115-01-T-S) | `PinSocket_1x15_P2.54mm_Vertical` | Motor Nano | As-designed |
| F1 | Littelfuse RXEF050, PTC, 0.5 A hold / 1.0 A trip | P5.08 mm (custom footprint) | `+5V_LOGIC` protection | As-designed |
| C1, C2 | 100 nF (design BOM notes: 50 V X7R 1206) | 1206 | Encoder supply decoupling at J1 / J2 | As-designed |
| C3 | 10 µF 16 V X7R | 1206 | `+5V_LOGIC` bulk | As-designed |
| C4 | 100 nF 16 V (50 V part per BOM notes) | 1206 | `+5V_LOGIC` decoupling | As-designed |
| C5 | 470 µF 25 V electrolytic (Panasonic EEU-FR1E471 per BOM notes) | Radial D10, P5 | +12 V bulk | As-designed |
| C6 | 100 nF 50 V | 1206 | +12 V decoupling | As-designed |
| TP1–TP11 | Bare plated through-hole pads, Ø 2.5 mm, drill 1.0 mm | `TestPoint_THT_D2.5_Drill1.0` | Probe points | As-designed |
| H1–H4 | M3 mounting holes | — | Mounting | As-designed |

### 9.3 Nets

| Net | Members (from the exported netlist) | Trace width | Notes |
|---|---|---|---|
| `+12V` | J5.1, J6.3, C5.1, C6.1, TP1 | 2.5 mm (F.Cu) | Motor supply; no fuse on board |
| `GND` | J5.2, J6.2, J7.14, J8.12, J1.2, J2.2, C1.2–C6.2, TP3 | Pour (top and bottom) | Single ground for logic and motor return |
| `NANO_5V_RAW` | J7.12, F1.1 | 0.6 mm | Nano 5 V pin to F1 |
| `+5V_LOGIC` | F1.2, J6.1, J1.5, J2.5, C1.1, C2.1, C3.1, C4.1, TP2 | 0.6 mm (both layers) | L298N VSS, encoder VCC |
| `IN1` | J8.10, J3.1, TP8 | 0.3 mm | D3 |
| `IN2` | J8.4, J3.2, TP9 | 0.3 mm | D9 |
| `IN3` | J8.3, J3.3, TP10 | 0.3 mm | D10 |
| `IN4` | J8.2, J3.4, TP11 | 0.3 mm | D11 |
| `OUT1` | J4.4, J1.6 | 1.5 mm | Bridge A |
| `OUT2` | J4.2, J1.1 | 1.5 mm | Bridge A |
| `OUT3` | J4.1, J2.6 | 1.5 mm | Bridge B |
| `OUT4` | J4.3, J2.1 | 1.5 mm | Bridge B |
| `ENC_L_A` | J1.3, J7.8, TP4 | 0.3 mm | A4 |
| `ENC_L_B` | J1.4, J7.9, TP5 | 0.3 mm | A5 |
| `ENC_R_A` | J2.3, J8.7, TP6 | 0.3 mm | D6 |
| `ENC_R_B` | J2.4, J8.6, TP7 | 0.3 mm | D7 |

Unconnected pins: J7.1, .2, .3, .4, .5, .6, .7, .10, .11, .13, .15 and J8.1, .5, .8, .9, .11, .13, .14, .15.

**Current capacity (IPC-2221 external layer, 1 oz, estimate):** 2.5 mm ≈ 4.7 A, 1.5 mm ≈ 3.2 A,
0.6 mm ≈ 1.65 A at a 10 °C rise. These exceed the planning currents (motor branch ≤ ≈ 2.1 A in
scenario S4, §6.7; ≈ 0.08 A on `+5V_LOGIC`). The motor stall current is unknown (§8.2); at the L298
absolute maximum of 2 A per bridge, the `+12V` trace would carry ≈ 4 A, close to its estimated
10 °C-rise capacity. Micro-Fit 3.0 contacts are rated up to 5 A per circuit with 20 AWG (harness
drawing H-J4).

### 9.4 Connector definitions (every pin)

Pin numbers are the manufacturer's numbers as used by the KiCad footprint. For harness numbering on
the cable side, see §18.2.

**J1 — LEFT MOTOR** (JST PH 6-pos, 2.0 mm, side entry; footprint at (6.25, 17) mm, rotated −90°)

| Pin | Net | Function | Motor lead colour if the cable is pin-1-to-pin-1 (order observed at the motor connector; function per the common convention, unverified for this SKU) | Status |
|---|---|---|---|---|
| 1 | `OUT2` | Motor terminal | Red (motor +) | As-designed; colour Unresolved |
| 2 | `GND` | Encoder ground | Black | As-designed |
| 3 | `ENC_L_A` | Encoder channel A → A4 | Yellow | As-designed; A/B colour assignment Unresolved |
| 4 | `ENC_L_B` | Encoder channel B → A5 | Green | As-designed |
| 5 | `+5V_LOGIC` | Encoder VCC | Blue | As-designed |
| 6 | `OUT1` | Motor terminal | White (motor −) | As-designed |

**J2 — RIGHT MOTOR** (JST PH 6-pos; at (88.75, 27) mm, rotated 90°)

| Pin | Net | Function | Expected colour (as J1) | Status |
|---|---|---|---|---|
| 1 | `OUT4` | Motor terminal | Red | As-designed |
| 2 | `GND` | Encoder ground | Black | As-designed |
| 3 | `ENC_R_A` | Encoder A → D6 | Yellow | As-designed |
| 4 | `ENC_R_B` | Encoder B → D7 | Green | As-designed |
| 5 | `+5V_LOGIC` | Encoder VCC | Blue | As-designed |
| 6 | `OUT3` | Motor terminal | White | As-designed |

The common JGA25-371 lead convention (motor +, encoder GND, A, B, encoder VCC, motor −) matches
J1/J2 **only if** the Pololu JST-PH cable connects pin *n* to pin *n*. A cable that reverses the
order (1↔6) would put `+5V_LOGIC` on the encoder ground and GND on its VCC. The historical 2026-08-25 bench
test read sensible counts on both wheels, which **indicates** (but does not prove) a pin-*n*-to-pin-*n*
cable as installed then (DX-27).

**J3 — L298 CTRL** (JST XH 4-pos, 2.5 mm, side entry; pin 1 at (67.75, 57.4) mm, marked ▽)

| Pin | Net | Nano pin | L298N header pin (as designed; owner-confirmed) | Test point |
|---|---|---|---|---|
| 1 | `IN1` | D3 (J8.10) | IN1 | TP8 |
| 2 | `IN2` | D9 (J8.4) | IN2 | TP9 |
| 3 | `IN3` | D10 (J8.3) | IN3 | TP10 |
| 4 | `IN4` | D11 (J8.2) | IN4 | TP11 |

**J4 — L298 OUT** (Molex Micro-Fit 3.0 43045-0400, 2 × 2, right angle; see §9.5)

| Pin | Pad position, top view (mm) | Row | Net | PCB destination | L298N terminal (as designed; corrected harness owner-confirmed) |
|---|---|---|---|---|---|
| 1 | (53.5, 56.08) | Edge row, right | `OUT3` | J2.6 (right motor) | OUT3 |
| 2 | (50.5, 56.08) | Edge row, left | `OUT2` | J1.1 (left motor) | OUT2 |
| 3 | (53.5, 53.08) | Inner row, right | `OUT4` | J2.1 (right motor) | OUT4 |
| 4 | (50.5, 53.08) | Inner row, left | `OUT1` | J1.6 (left motor) | OUT1 |

**J5 — 12V IN** (Micro-Fit 3.0 43650-0200, 1 × 2; pin 1 at (20, 56.08) mm)

| Pin | Net | Silkscreen | Function |
|---|---|---|---|
| 1 | `+12V` | "+12V" | `VBAT_SW` from `#3.12A` (black 18 AWG) |
| 2 | `GND` | "GND" | Return to `#3.11A` (black 18 AWG) |

**J6 — L298 PWR** (Micro-Fit 3.0 43650-0300, 1 × 3; pin 1 at (37.5, 56.08) mm, square pad)

| Pin | Net | Silkscreen | L298N terminal (as designed; owner-confirmed) |
|---|---|---|---|
| 1 | `+5V_LOGIC` | "+5V LOGIC" | +5V |
| 2 | `GND` | "GND" | GND |
| 3 | `+12V` | "+12V" | VCC / +12V (VS) |

Silkscreen reads, left to right, "+12V GND +5V LOGIC", which is pins 3, 2, 1.

**J7 — MOTOR NANO LEFT** (1 × 15 socket; pin 1 at (39.88, 4.22) mm, pitch 2.54 mm toward +y)

| Pin | Nano pin | Net | Pin | Nano pin | Net |
|---|---|---|---|---|---|
| 1 | D13 | — (NC) | 9 | A5 | `ENC_L_B` |
| 2 | 3V3 | — (NC) | 10 | A6 | — (NC) |
| 3 | AREF | — (NC) | 11 | A7 | — (NC) |
| 4 | A0 | — (**NC**; see §12) | 12 | 5V | `NANO_5V_RAW` |
| 5 | A1 | — (NC) | 13 | RST | — (NC) |
| 6 | A2 | — (NC) | 14 | GND | `GND` |
| 7 | A3 | — (NC) | 15 | VIN | — (NC) |
| 8 | A4 | `ENC_L_A` | | | |

**J8 — MOTOR NANO RIGHT** (1 × 15 socket; pin 1 at (55.12, 4.22) mm; rows 15.24 mm apart)

| Pin | Nano pin | Net | Pin | Nano pin | Net |
|---|---|---|---|---|---|
| 1 | D12 | — (NC) | 9 | D4 | — (NC) |
| 2 | D11 | `IN4` | 10 | D3 | `IN1` |
| 3 | D10 | `IN3` | 11 | D2 | — (NC) |
| 4 | D9 | `IN2` | 12 | GND | `GND` |
| 5 | D8 | — (NC) | 13 | RST | — (NC) |
| 6 | D7 | `ENC_R_B` | 14 | D0/RX | — (NC) |
| 7 | D6 | `ENC_R_A` | 15 | D1/TX | — (NC) |
| 8 | D5 | — (NC) | | | |

Pin 1 of both sockets is at the "USB ^ JETSON" end. Correct seating (USB toward that marking, no pin
offset, not reversed) is physical check 3 of [`firmware/README.md`](../../firmware/README.md); a
reversed Nano puts 5 V and GND on signal pins.

### 9.5 J4 — copper, erroneous legend, previous and corrected harness (DX-01/DX-02)

**Disposition (owner-approved).** PCB RevA is retained. The J4 silkscreen legend is a **known
manufacturing artwork defect**. The **KiCad copper connectivity is the authoritative J4 mapping**.
The owner wired the earlier harness from the legend; that harness was used in the earlier motor tests
that informed the RevB changes. The owner has since **rewired the J4 harness to agree with the
KiCad copper** (Owner-confirmed as-built). The earlier test results are kept as **Historical**
evidence for the previous wiring (§8.3). Correction of the J4 legend is a potential improvement for a
future PCB revision; RevA is not redesigned. Only the J4 output legend is implicated: the other
silkscreen legends checked against the netlist (J1–J3, J5–J8, test points) agree with it (§25.1).

**The four records:**

| Record | J4.1 | J4.2 | J4.3 | J4.4 | Status |
|---|---|---|---|---|---|
| 1. KiCad netlist and copper (fabricated) | `OUT3` | `OUT2` | `OUT4` | `OUT1` | **As-designed / As-fabricated — authoritative** |
| 2. Silkscreen legend read as a pad map | OUT4 | OUT1 | OUT3 | OUT2 | **Erroneous** (legend rows inverted relative to the pads) |
| 3. Previous harness (wired from the legend; used in the 2026-08-25 test) | L298N OUT4 | L298N OUT1 | L298N OUT3 | L298N OUT2 | **Historical** — no longer installed |
| 4. Corrected harness | L298N **OUT3** (brown) | L298N **OUT2** (yellow) | L298N **OUT4** (white) | L298N **OUT1** (green) | **Owner-confirmed as-built**; continuity not recorded (VO-03) |

The colours are those of the Molex drawing 2014400088 for cable 2451320405 (circuit 1 brown, 2
yellow, 3 white, 4 green, 1:1 end to end). The drawing identifies circuits; it is **not** a continuity
measurement of the installed cable.

**Why the legend is wrong.** The legend printed next to J4 is a 2 × 2 block, "OUT2 OUT3" on the upper
line and "OUT1 OUT4" on the lower line (text at y = 50.5 and 51.5 mm). On the copper, seen from the
top, the inner row (y = 53.08 mm) carries `OUT1` (pad 4, left) and `OUT4` (pad 3, right); the edge
row (y = 56.08 mm) carries `OUT2` (pad 2, left) and `OUT3` (pad 1, right). The legend's rows are
inverted relative to the pads, and reading it as a pad map gives record 2.

**Effect of the previous wiring.** The previous harness kept each motor on its own bridge but
**reversed the output pair polarity within each channel** relative to the copper-consistent wiring
(OUT1 ↔ OUT2 at J4.4/J4.2; OUT3 ↔ OUT4 at J4.1/J4.3). No short circuit and no bridge mixing resulted.
If nothing else changed, the correction reverses both motors' rotation for a given command; the
consequences for RevB are set out in §8.3. Direction conventions are to be established
experimentally (VO-06).

**Figure S3 — J4: copper pads, erroneous legend, previous harness and corrected harness.**

![J4 pad, legend and harness mapping](figures/hardware_v2/j4_mapping.svg)

**Figure 10 — J4 mapping: corrected (solid) and previous (dashed, historical).**

```mermaid
flowchart LR
  subgraph L298["L298N terminals"]
    O1["OUT1"]
    O2["OUT2"]
    O3["OUT3"]
    O4["OUT4"]
  end
  subgraph COPPER["PCB copper - authoritative"]
    P1["J4.1 net OUT3 to J2.6"]
    P2["J4.2 net OUT2 to J1.1"]
    P3["J4.3 net OUT4 to J2.1"]
    P4["J4.4 net OUT1 to J1.6"]
  end
  O3 ==>|"corrected, brown"| P1
  O2 ==>|"corrected, yellow"| P2
  O4 ==>|"corrected, white"| P3
  O1 ==>|"corrected, green"| P4
  O4 -.->|"previous"| P1
  O1 -.->|"previous"| P2
  O3 -.->|"previous"| P3
  O2 -.->|"previous"| P4
```

### 9.6 Power circuits

**+12 V path.** J5.1 (`VBAT_SW` from `#3.12A`) → 2.5 mm top-layer trace (38 mm total) → C5 (470 µF bulk) and C6 (100 nF)
near J5/J6, TP1 → J6.3 → L298N VS. Return: L298N GND → J6.2 → ground pour → J5.2. There is no fuse,
reverse-polarity device, switch or TVS on the board. C5's 25 V rating gives about 2 × margin over a
full 3S pack (12.6 V); motor back-EMF and regenerative pumping during braking can raise the bus, and
C5 with the battery absorbs it (DX-11 records the dependency on upstream protection, which as built is the 12 A main fuse only, §6.12).

**+5 V path.** Nano 5V pin (J7.12, `NANO_5V_RAW`) → F1 RXEF050 → `+5V_LOGIC` → C3 (10 µF) and C4
(100 nF) near F1 → TP2 → J6.1 (L298N +5V) and, via C1/C2 at the motor connectors, J1.5 / J2.5
(encoder VCC). F1 protects the Nano's 5 V rail (and therefore the Jetson USB port) from a fault in the
harnesses or on the L298N module. Hold current is 0.5 A; trip current is 1.0 A. Because the reference Nano
design limits its USB supply with a 500 mA PTC (clone circuitry unverified), F1 protects against hard
shorts rather than moderate overloads.

**Direction of 5 V.** `+5V_LOGIC` is *sourced* by the Nano. The L298N module's 5V_Enable jumper is
**removed** (owner-confirmed), so the module's 78M05 is not fed and the module takes its logic supply
from J6.1. If the jumper were ever installed, the regulator (≈ 5.0 V) would drive `+5V_LOGIC`, the
encoders and, through F1, the Nano's 5 V rail, which sits lower (≈ 4.6 V). Whether the clone's USB
input circuit then blocks back-feed into the Jetson's VBUS is unverified (HR-04). This is retained
as a hazard (SH-08), not an established fault.

### 9.7 Test points

Positions are pad centres in board coordinates (mm, origin at the top-left corner as drawn in
Figure S2, y downward). The "nominal value" column is the as-designed expectation, for use in a
future, separately authorized commissioning procedure; **it is not a request to measure anything**.

| TP | Net | Silk label | Position (mm) | Nominal value when powered (as designed) | Use |
|---|---|---|---|---|---|
| TP1 | `+12V` | "+12V" | (13.5, 45.5) | `VBAT_SW` (≤ 12.6 V; lower limit not established) | Motor-power presence and isolation |
| TP2 | `+5V_LOGIC` | "+5V" | (32.5, 37) | ≈ 4.56–4.77 V est., illustrative, unverified (USB-derived; §6.10) | Logic supply margin (DX-12) |
| TP3 | `GND` | "GND" | (13.5, 40.5) | 0 V reference | Probe ground |
| TP4 | `ENC_L_A` | "L_A" | (24.5, 15.5) | 0 / ≈ 4.6 V square wave | Left encoder A |
| TP5 | `ENC_L_B` | "L_B" | (24.5, 22) | 0 / ≈ 4.6 V, 90° from A | Left encoder B |
| TP6 | `ENC_R_A` | "R_A" | (73, 26.5) | as TP4 | Right encoder A |
| TP7 | `ENC_R_B` | "R_B" | (73, 18.5) | as TP5 | Right encoder B |
| TP8 | `IN1` | "IN1" | (66, 41) | LOW at idle under RevB; ≈ 490 Hz PWM when commanded | Input state during reset (DX-10) |
| TP9 | `IN2` | "IN2" | (70, 41) | as TP8 | |
| TP10 | `IN3` | "IN3" | (74, 41) | as TP8 | |
| TP11 | `IN4` | "IN4" | (78, 41) | as TP8 | |

There are no test points on `OUT1`–`OUT4` (accessible at J4 / the L298N terminals) or on
`NANO_5V_RAW` (accessible at F1 pin 1).

### 9.8 What the RevA board does not provide

Recorded as facts of the as-designed board (not as redesign requests):

| Absent function | Consequence | Reference |
|---|---|---|
| Pull-downs on IN1–IN4 | Inputs float whenever the Nano is not running RevB `setup()` (unpowered, reset, bootloader, USB enumeration, flashing). With ENA/ENB jumpered, a floating input may move a motor. The MDU-1049 reference module shows none either | CD-023, F-47, DX-10; DD-01 |
| Firmware-controlled enable (ENA/ENB) | Bridges cannot be disabled by the Nano; "stop" is brake via IN pins | DX-10 |
| Independent motor-power cutoff | No independent means: motor power is removed only by opening the master switch, which removes all battery-derived power (the battery connector is handled only after that, de-energized, §19.2). J5/J6 are not load-break devices and are handled only de-energized | DD-01, §19.2 |
| 12 V fuse / reverse polarity | Upstream protection is the 12 A main fuse only (§6.12) | DX-11 |
| Battery divider | Motor Nano A0 (J7.4) is unconnected; the divider is on the Sensor Nano | §12, DX-04 |
| External encoder pull-ups | Relies on the encoder's own output stage (type unverified for SKU-GS20179-04) and the Nano internal pull-ups (≈ 20–50 kΩ) | F-47 (design baseline MF-3 recommended 10 kΩ); VO-13 |
| Motor suppression capacitors | Design BOM notes place 100 nF off board, across each motor | VO-08 |

---

## 10. Motor Nano pin allocation

All 30 Nano pins. "Socket" is the PCB socket pin (J7.*k* = Nano header pin 15 + *k*; J8.*k* = header
pin 16 − *k*); "Net" is the PCB net; "RevB" is the firmware use. The owner confirms that no flying
lead or jumper connects directly to any Motor Nano pin.

| Nano pin | ATmega328P | Socket | Net | PCB destination | RevB firmware use | Direction | Electrical | Status / note |
|---|---|---|---|---|---|---|---|---|
| D13 | PB5 / SCK | J7.1 | — | — | `LEFT_MOTOR_ENABLE`, written HIGH (vestigial) | (input + pull-up) | On-board LED | Unrouted; vestigial write (DX-20) |
| 3V3 | — | J7.2 | — | — | — | — | Clone-dependent 3.3 V source, low current | Unused |
| AREF | AREF | J7.3 | — | — | — (DEFAULT reference = AVcc) | — | — | Unused |
| A0 | PC0 / ADC0 | J7.4 | — | — | `a 0` reads it on request from `base_bridge` | Input | **Floating** | **Unconnected (owner-confirmed); not battery voltage** (DX-04) |
| A1 | PC1 / ADC1 | J7.5 | — | — | — | — | — | Spare |
| A2 | PC2 / ADC2 | J7.6 | — | — | — | — | — | Spare |
| A3 | PC3 / ADC3 | J7.7 | — | — | — | — | — | Spare |
| A4 | PC4 / PCINT12 (SDA) | J7.8 | `ENC_L_A` | J1.3, TP4 | Left encoder A, `PCINT1_vect` | Input, pull-up | 5 V logic | As-designed. I²C unavailable on this Nano |
| A5 | PC5 / PCINT13 (SCL) | J7.9 | `ENC_L_B` | J1.4, TP5 | Left encoder B; **count negated** | Input, pull-up | 5 V logic | As-designed |
| A6 | ADC6 (analog only) | J7.10 | — | — | — | — | — | Spare (analog input only) |
| A7 | ADC7 (analog only) | J7.11 | — | — | — | — | — | Spare (analog input only) |
| 5V | +5 V rail | J7.12 | `NANO_5V_RAW` | F1 → `+5V_LOGIC` | — | Output (source) | ≈ 4.6 V from USB | As-designed |
| RST | PC6 / RESET | J7.13 | — | — | — | — | — | Unused |
| GND | GND | J7.14 | `GND` | Ground pour | — | — | — | As-designed |
| VIN | Regulator input | J7.15 | — | — | — | — | — | Unused; the Nano is USB-powered by design |
| D12 | PB4 / MISO | J8.1 | — | — | `RIGHT_MOTOR_ENABLE`, written HIGH (vestigial) | (input + pull-up) | — | Unrouted (DX-20); spare |
| D11 | PB3 / OC2A / MOSI | J8.2 | `IN4` | J3.4, TP11 | `RIGHT_MOTOR_FORWARD` | Output, PWM Timer2 ≈ 490 Hz | 5 V logic | As-designed. Toggled by ICSP programming |
| D10 | PB2 / OC1B | J8.3 | `IN3` | J3.3, TP10 | `RIGHT_MOTOR_BACKWARD` | Output, PWM Timer1 ≈ 490 Hz | 5 V logic | As-designed |
| D9 | PB1 / OC1A | J8.4 | `IN2` | J3.2, TP9 | `LEFT_MOTOR_BACKWARD` | Output, PWM Timer1 ≈ 490 Hz | 5 V logic | As-designed |
| D8 | PB0 | J8.5 | — | — | — | — | — | Spare |
| D7 | PD7 / PCINT23 | J8.6 | `ENC_R_B` | J2.4, TP7 | Right encoder B, `PCINT2_vect` | Input, pull-up | 5 V logic | As-designed |
| D6 | PD6 / PCINT22 | J8.7 | `ENC_R_A` | J2.3, TP6 | Right encoder A | Input, pull-up | 5 V logic | As-designed |
| D5 | PD5 / OC0B | J8.8 | — | — | — | — | — | Spare |
| D4 | PD4 | J8.9 | — | — | — | — | — | Spare |
| D3 | PD3 / OC2B | J8.10 | `IN1` | J3.1, TP8 | `LEFT_MOTOR_FORWARD` | Output, PWM Timer2 ≈ 490 Hz | 5 V logic | As-designed |
| D2 | PD2 / INT0 | J8.11 | — | — | — | — | — | Spare |
| GND | GND | J8.12 | `GND` | Ground pour | — | — | — | As-designed |
| RST | PC6 | J8.13 | — | — | — | — | — | Unused |
| D0/RX | PD0 / RXD | J8.14 | — | — | USB serial (on-board CH340) | — | — | Unrouted (in use on the Nano itself) |
| D1/TX | PD1 / TXD | J8.15 | — | — | USB serial | — | — | Unrouted (in use on the Nano itself) |

Interrupt and timer usage: Timer0 (millis), Timer1 (D9/D10 PWM), Timer2 (D3/D11 PWM); `PCINT1`
(left encoder), `PCINT2` (right encoder). 4× quadrature decoding via a lookup table. RevB enables the
internal pull-ups on all four encoder inputs.

**Future option (not selected; DD-01):** if integration planning chooses controlled enables, two
spare pins from D2, D4, D5, D8, D12 (never D13, which the bootloader toggles), with external
pull-downs, could drive ENA/ENB so that the bridges are disabled whenever RevB is not running.

---

## 11. Sensor Nano assembly

### 11.1 Composition

The Sensor Nano subsystem is **Owner-confirmed as-built** and is retained unchanged.

| Element | Item | Status |
|---|---|---|
| MCU | Arduino Nano V3 clone (CH340), `sensor_nano.ino` | Owner-confirmed |
| Carrier | Nano V3.0 screw-terminal adapter expansion board (owner); Sheet names PTSolns NTEA-SM — product identity unverified (DX-32) | Owner-confirmed |
| Divider | Hand-built perfboard: R1 46.73 kΩ (upper), R2 9.94 kΩ (lower), three two-pin screw-terminal connectors (TB-IN, TB-OUT, TB-IMU) | Owner-confirmed; resistances Experimentally verified (#44) |
| IMU | DFRobot SEN0253 with Gravity 4-pin I²C/UART sensor cable | Owner-confirmed |
| Host link | USB to the **Jetson** | Owner-confirmed (OQ-03) |
| Supply inputs | `VBAT_SW` from `#3.8A` and GND from `#3.7A`, 18 AWG, 220 mm, to the perfboard only (not to the Nano's VIN or 5V) | Owner-confirmed |

The Nano is powered only through USB.

### 11.2 Divider perfboard — logical rows 1–5

The owner describes the perfboard by five logical rows. They identify electrical nodes, not
physical row positions.

| Row | Members | Node |
|---|---|---|
| Row 1 | Positive input from `#3.8A`; TB-IN terminal 1; upper end of R1 (46.73 kΩ) | `VBAT_SW` |
| Row 2 | Ground input from `#3.7A`; TB-IN terminal 2; jumper to row 4; jumper to row 5 | `GND` (perfboard) |
| Row 3 | Lower end of R1; upper end of R2 (9.94 kΩ); TB-OUT sense terminal → Sensor Nano A0 | `BAT_SENSE` |
| Row 4 | Lower end of R2; TB-OUT ground terminal → Sensor Nano GND; jumper to row 2 | `GND` |
| Row 5 | IMU ground conductor; TB-IMU terminal; jumper to row 2 | `GND` |

There is **no direct row 4 ↔ row 5 jumper**: the IMU ground reaches the Sensor Nano ground through
row 2. The other terminal of TB-IMU and the screw-terminal part numbers are unverified.

```text
#3.8A (VBAT_SW) ── Row 1 ── R1 46.73 kΩ ── Row 3 ──────────────── Sensor Nano A0
                                              │
                                         R2 9.94 kΩ
                                              │
                                            Row 4 ──────────────── Sensor Nano GND
                                              │ (jumper)
#3.7A (GND) ────── Row 2 ─────────────────────┘
                     │ (jumper)
                   Row 5 ──────────────────────────────────────── IMU GND
```

**Reconciliation with Revision 0.** Revision 0 derived a perfboard layout from the owner's soldering
guide. Mapping its coordinates to the owner's rows: row 1 = pb row 6 right, row 2 = pb row 8 right,
row 3 = pb row 6 left, row 4 = pb row 10 left, row 5 = pb row 12 left. The topology is identical. The
terminal assignment differs slightly: Revision 0 placed the Sensor Nano GND lead on the third
terminal block; the owner places it on the outgoing (TB-OUT) connector with A0. The owner's
description is adopted. Revision 0 Figure 11 is withdrawn.

**Figure E2 — Sensor Nano assembly electrical schematic** (conventional schematic; installed
components only; module boundaries dashed).

![Sensor Nano assembly electrical schematic](figures/hardware_v2/sensor_nano_schematic.svg)

### 11.3 Sensor Nano pin table (all 30 pins)

Physical header numbering (Arduino Nano V3): pins 1–15 run D1/TX, D0/RX, RST, GND, D2 … D12 on one
row; pins 16–30 run D13, 3V3, AREF, A0 … A7, +5V, RST, GND, VIN on the other. "External" is wiring
added by the owner through the screw-terminal adapter; "internal" is the Nano board's own circuit.
The firmware configures no pin other than A0 (analog) and A4/A5 (`Wire`); all others stay at their
reset state (input, high impedance).

| Header pin | Arduino pin | ATmega328P function | External connection | Internal (Nano board) | Firmware use | Direction | Signal | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | D1 / TX | PD1 / TXD | None | CH340 RXD (USB serial) | Serial TX 115200 | Out | 5 V UART | Used internally |
| 2 | D0 / RX | PD0 / RXD | None | CH340 TXD | Serial RX | In | 5 V UART | Used internally |
| 3 | RST | PC6 / RESET | None | Reset button; CH340 DTR via 100 nF (auto-reset on port open) | — | In | Active low | Used internally |
| 4 | GND | GND | One of pins 4 / 29 to TB-OUT ground (row 4) — **which one is not established** | Ground | — | — | 0 V | Connected (header position unresolved) |
| 5 | D2 | PD2 / INT0 | None | — | — | (input) | — | Unused |
| 6 | D3 | PD3 / OC2B | None | — | — | (input) | — | Unused |
| 7 | D4 | PD4 | None | — | — | (input) | — | Unused |
| 8 | D5 | PD5 / OC0B | None | — | — | (input) | — | Unused |
| 9 | D6 | PD6 / OC0A | None | — | — | (input) | — | Unused |
| 10 | D7 | PD7 | None | — | — | (input) | — | Unused |
| 11 | D8 | PB0 | None | — | — | (input) | — | Unused |
| 12 | D9 | PB1 / OC1A | None | — | — | (input) | — | Unused |
| 13 | D10 | PB2 / SS | None | — | — | (input) | — | Unused |
| 14 | D11 | PB3 / MOSI | None | ICSP header | — | (input) | — | Unused (ICSP) |
| 15 | D12 | PB4 / MISO | None | ICSP header | — | (input) | — | Unused (ICSP) |
| 16 | D13 | PB5 / SCK | None | On-board LED (bootloader flashes it); ICSP | — | (input) | — | Used internally (LED) |
| 17 | 3V3 | — | None | 3.3 V output of the USB-serial circuit (clone-dependent, low current) | — | Out | 3.3 V | Unused |
| 18 | AREF | AREF | None | 100 nF to GND (reference design) | `analogReference` not called ⇒ DEFAULT (AVcc) | — | — | Unused externally |
| 19 | A0 | PC0 / ADC0 | **Row 3 (`BAT_SENSE`) via TB-OUT** | — | `analogRead(A0)` (`BATTERY_ADC_PIN`), averaged, `B` record 5 Hz | Analog in | 1.58 V (9.0 V analysis point) to 2.21 V (12.6 V); R<sub>TH</sub> 8.20 kΩ | Connected |
| 20 | A1 | PC1 / ADC1 | None | — | — | (input) | — | Unused |
| 21 | A2 | PC2 / ADC2 | None | — | — | (input) | — | Unused |
| 22 | A3 | PC3 / ADC3 | None | — | — | (input) | — | Unused |
| 23 | A4 | PC4 / SDA | **IMU SDA** (Gravity P1 pin 1) | — | `Wire` SDA, 100 kHz, 25 ms timeout | Bidirectional | I²C, pulled up to the module VCC (10 kΩ, module) | Connected |
| 24 | A5 | PC5 / SCL | **IMU SCL** (Gravity P1 pin 2) | — | `Wire` SCL | Out (master) | I²C | Connected |
| 25 | A6 | ADC6 (analog only) | None | — | — | — | — | Unused |
| 26 | A7 | ADC7 (analog only) | None | — | — | — | — | Unused |
| 27 | +5V | 5 V rail (= AVcc) | **IMU VCC** (Gravity P1 pin 4) | USB VBUS through the board's USB input circuit (clone-dependent) | ADC reference (AVcc) | Out (source) | ≈ 4.6 V (4.650 V measured on the bench host; ≈ 4.573 V is the inferred effective ADC reference, not a supply measurement, #44) | Connected |
| 28 | RST | PC6 / RESET | None | As pin 3 | — | In | — | Used internally |
| 29 | GND | GND | One of pins 4 / 29 (see pin 4) | Ground | — | — | 0 V | Connected (header position unresolved) |
| 30 | VIN | Regulator input | **None** — `VBAT_SW` is not connected here | On-board regulator input | — | — | — | Unused |
| USB | Mini-B | — | **Jetson** USB host port | CH340; VBUS powers the board | 115200 serial | ↔ | USB 2.0 full speed | Connected |

The IMU ground is not connected to a Nano header pin directly; it goes to perfboard row 5 (§11.2).

### 11.4 Firmware facts (As-designed, `sensor_nano.ino`)

| Item | Value |
|---|---|
| Serial | 115200 baud; ASCII records with CRC framing |
| Records | `I` IMU 50 Hz; `M` magnetometer 10 Hz; `B` battery (raw averaged ADC count) 5 Hz; `P` pressure 2 Hz; `S` status 1 Hz |
| I²C | 100 kHz, 25 ms timeout |
| BNO055 | 0x28, NDOF fusion mode, default axis map (P1); no remap in firmware |
| BMP280 | 0x76, normal mode, oversampling ×2 (temperature) / ×16 (pressure), IIR filter ×16, standby 63 ms |
| Battery ADC | One `analogRead(A0)` per loop (≈ 112 µs), averaged over the record period; **no `analogReference()` call ⇒ reference = AVcc** |
| Conversion to volts | Not in firmware: the host applies the divider ratio and the ADC reference |

---

## 12. Battery voltage measurement

### 12.1 Architecture (DX-04/DX-05 disposition)

The owner has approved the **Sensor Nano as the sole authoritative battery measurement subsystem**
for V2. The existing divider is retained and is not redesigned.

```text
VBAT_SW (Block #3.8A) → divider perfboard (R1 46.73 kΩ / R2 9.94 kΩ) → Sensor Nano A0
  → 10-bit ADC (reference AVcc) → `B` record over USB serial → Jetson
```

| Path | Hardware | Software today | Disposition |
|---|---|---|---|
| **Sensor Nano A0** | Divider on the perfboard → A0 | `sensor_nano.ino` `B` record; host conversion exists only in the bench package (`sensor_bench.yaml`: ratio 6.0, reference 5.0) | **Authoritative** (owner decision). Production publisher, calibration and fault handling are software-design inputs |
| Motor Nano A0 | **None.** J7.4 is unconnected on PCB RevA and the owner confirms no off-board wiring | `base_bridge.py` requests `a 0` and converts with ratio 6.0 and a hard-coded 5.0 V reference; operational in `jetson.launch.py` | **Invalid physical measurement** (a floating input). It cannot be assigned a calibration error. To be removed in the software design |
| V1 single-Nano A7 | 10 kΩ / 3.3 kΩ divider (V1) | — | Historical; not present |

**Figure 12 — Battery measurement paths.**

```mermaid
flowchart LR
  BUS["VBAT_SW #3.8A"] -->|"18 AWG"| DIV["Divider<br/>46.73 k / 9.94 k"]
  DIV -->|"row 3"| SA0["Sensor Nano A0"]
  SA0 --> SFW["sensor_nano.ino<br/>B record 5 Hz"]
  SFW -->|"USB"| JET["Jetson"]
  JET -.->|"production publisher:<br/>software design"| BS["/battery_state"]
  NC["Nothing connected<br/>J7.4 floating"] --> MA0["Motor Nano A0"]
  MA0 --> BB["base_bridge 'a 0'<br/>ratio 6.0, ref 5.0"]
  BB -.->|"INVALID: to be removed"| BS
```

Requirements carried into the software design (not developed here): a single authoritative
battery-state publisher; validated conversion calibration; detection of missing, corrupted, stale,
out-of-range and implausible readings, recognizing that some electrical faults produce plausible
readings that software cannot reliably detect (§12.5); removal of the Motor Nano A0 path; and the distinction
between pack voltage and cell voltages. The divider measures **total pack voltage only**. Individual
cell voltages are not observable from this circuit; dividing the pack voltage by three is not a
cell measurement (`base_bridge.py` currently fills `cell_voltage` that way — a software input, §24).

### 12.2 Divider calculation (verified)

With R<sub>U</sub> = R1 = 46.73 kΩ and R<sub>L</sub> = R2 = 9.94 kΩ (measured, #44):

| Quantity | Formula | Result |
|---|---|---|
| Divider ratio | k = (R<sub>U</sub> + R<sub>L</sub>) / R<sub>L</sub> = 56.67 / 9.94 | **5.7012** |
| Thevenin source resistance at A0 | R<sub>TH</sub> = R<sub>U</sub> R<sub>L</sub> / (R<sub>U</sub> + R<sub>L</sub>) | **8.20 kΩ** (8.197 kΩ) |
| Divider current | I = V<sub>BAT</sub> / 56.67 kΩ | 196 µA at 11.1 V; **222 µA** at 12.6 V |
| Dissipation at 12.6 V | I²R | R1 **2.31 mW**; R2 **0.49 mW**; total **2.80 mW** |

| Battery (V) | Context | A0 (V) | Ideal count (effective reference 4.573 V, inferred; ×1024 / V<sub>ref</sub>) | Divider current (µA) |
|---|---|---|---|---|
| 9.0 | Analysis point (3.0 V/cell) | 1.579 | 353.5 | 159 |
| 9.9 | Configured critical | 1.737 | 388.8 | 175 |
| 10.5 | Configured low | 1.842 | 412.4 | 185 |
| 11.1 | Nominal | **1.947** | 436.0 | 196 |
| 12.6 | Full | **2.210** | 494.9 | 222 |

**Quantization.** With the inferred effective conversion reference of ≈ 4.573 V (bench host; the
directly measured rail was ≈ 4.650 V), the ideal 10-bit step is V<sub>LSB</sub> =
4.573 / 1024 = **4.466 mV** at A0, i.e. **25.5 mV** of battery voltage (× 5.7012). The host code
divides by **1023** (an endpoint convention), giving 4.470 mV per count; the difference (0.1 %) is a
conversion-convention choice, not resolution. Resolution (one count), quantization error (±½ count,
reduced by averaging) and absolute accuracy (reference, gain, offset, INL, resistor tolerance) are
different quantities; §12.5 treats accuracy.

The nominal "50 kΩ" marking versus the measured 46.73 kΩ (DX-06) does not matter for calibration:
the measured value is used.

### 12.3 Existing conversion bias (Sensor Nano path)

The committed software defaults are ratio **6.0** and reference **5.0 V**. On the bench host the
Sensor Nano path was characterized as ratio k ≈ 5.7012 (from the measured resistances; with 3.000 V
applied, A0 measured 0.528 V against 0.5262 V calculated) and an effective conversion reference
≈ 4.573 V (**inferred** from measured A0 voltages and ADC counts; the directly measured rail was
≈ 4.650 V). If the nominal constants were used with that hardware, the **predicted** multiplicative
bias would be

gain = (6.0 × 5.0) / (5.7012 × 4.573) = **1.1507** (1024-count convention), or 1.1518 with the host's
1023-count convention,

i.e. a **hypothetical** over-report of ≈ +15.1 % (+15.07 % or +15.18 %). This is a calculated,
configuration-induced bias under the stated assumptions. It is **not** a measured error of the
divider, not the accuracy of the characterized measurement chain, not the UT-BAT-01 result, not an
established error of the installed V2 robot and not an observed threshold crossing.

**Historical accuracy (ERR-HW-02).** In the five recovered UT-BAT-01 points (9.94–12.65 V, run-time
constants apparently k = 5.7012 and V<sub>ref</sub> = 4.650 V; no manifest recovered) the measured
error was **+0.187 V mean (+1.71 %), RMSE ≈ 0.188 V, maximum 0.223 V** [owner-reported data;
statistics derived], consistent with the ratio of the measured rail to the inferred reference
(+1.68 %). No formal UT-BAT-01 verdict was recovered, and the residual error after applying the
inferred 4.573 V reference has not been established. These measurements give no evidence that the
divider needs redesign. The bias belongs to the **Sensor Nano path only**; the Motor Nano A0 reading
has no defined relationship to battery voltage.

### 12.4 Illustrative threshold consequence (not approved thresholds)

| Configured threshold | Actual pack voltage at which it would trip (1024 / 1023 convention) | Average per cell |
|---|---|---|
| 10.5 V ("low") | ≈ **9.13 V** (9.125 / 9.116 V) | ≈ 3.04 V |
| 9.9 V ("critical") | ≈ **8.60 V** (8.604 / 8.595 V) | ≈ 2.87 V |

These figures illustrate the **hypothetical** non-conservative threshold error that the nominal
constants would produce (§12.3); they are not observed trip points. They are **not**
approved battery discharge thresholds and are not claimed to be safe for the installed battery.
Thresholds are to be set in the software design from the manufacturer's limits and a verified,
calibrated measurement path. No candidate value is propagated into configuration (§20).

### 12.5 Accuracy, ADC protection and power sequencing (HR-05, HR-06)

| Limitation | Assessment |
|---|---|
| Source impedance and acquisition | R<sub>TH</sub> = 8.20 kΩ is below the ATmega328P recommendation of ≤ 10 kΩ for the ADC source. The firmware reads only A0 (no multiplexer switching between channels), so sample-capacitor settling is not a concern at the present read rate |
| Reference variation | The reference is AVcc, i.e. the Nano's USB-derived 5 V rail. Any change in USB VBUS, the USB input-circuit drop or the Nano's load changes the reading proportionally. On the bench host the rail measured ≈ 4.650 V and the effective conversion reference was inferred as ≈ 4.573 V; the reference must be characterized on the Jetson port (VO-23) |
| Resistor tolerance and drift | Measured values are used; meter accuracy was not recorded (assumed ± 0.5 % each ⇒ ratio ± ≈ 0.6 %) |
| ADC absolute accuracy | ATmega328P: ± 2 LSB absolute accuracy (≈ ± 0.05 V battery-referred) |
| Ground reference | A0 is referenced to Sensor Nano GND, which connects to `#3.7A` through rows 4 → 2 and also to the Jetson through USB. Return currents in these paths (§6.11) can appear as an offset (unmeasured) |
| Historical accuracy | Five recovered UT-BAT-01 points (9.94–12.65 V): mean error +0.187 V (+1.71 %), RMSE ≈ 0.188 V, maximum 0.223 V [owner-reported data; statistics derived]; no formal verdict recovered; residual accuracy after applying the inferred reference not established (VO-23) |
| Indicative combined uncertainty | ≈ ± 0.15 V (root-sum-square) **only if** AVcc is characterized in situ; up to ≈ ± 0.5 V if USB VBUS drift is not characterized. Estimates for design; not accepted calibration |
| **Bus energized, Sensor Nano unpowered or under-powered** | The divider is fed from `VBAT_SW` directly while the Sensor Nano is powered separately from Jetson USB. A0 can therefore be driven while the Nano's V<sub>CC</sub> is absent or too low: at system start-up (master switch on before the Jetson powers its USB ports), at shutdown (Jetson off, switch still on), on Jetson USB power loss, USB disconnection or port power cycling, and in other partial-power or unexpected sequencing conditions. A0 is then at ≈ 2.2 V at 12.6 V (1.6 V at the 9.0 V analysis point) through 8.2 kΩ, which **exceeds the ATmega328P absolute maximum input voltage (V<sub>CC</sub> + 0.5 V)**. Current flows through the input protection structure into the unpowered rail (≈ 0.2 mA by calculation with an assumed 0.3–0.6 V clamp drop) and can partially power the Nano and the IMU module. The datasheet gives **no permitted injection current** for this condition. The calculated current is **not** evidence of safe operation (HR-05). Disposition below; VO-24 |
| Divider ground open | A0 sees `VBAT_SW` through 46.73 kΩ: input clamped at the supply rail, ≈ 0.16 mA by calculation; reading full scale. Not evidence of safe operation, for the same reason |
| Midpoint lead open (`BAT_SENSE` disconnected) | A0 floats (no pull-down fitted). A floating ADC input can settle at, or drift around, a value that **looks like a plausible battery voltage** (charge left on the sample capacitor, leakage, coupling). Software cannot reliably distinguish it from a valid reading |
| R1 feed open | A0 pulled to ≈ 0 V through R2: the reading looks like an empty battery (conservative direction, but indistinguishable from a real deep discharge by the reading alone) |
| USB disconnected / re-enumerated | No `B` records: the measurement is missing, then stale |

**Disposition of the unpowered-input and partial-power condition (HRF-05).**

1. The existing divider remains the hardware baseline (owner decision); it is not modified here.
2. The unpowered-input and partial-power behaviour must be **evaluated before any integrated
   battery-powered test that exposes the circuit to these conditions**, in practice any test in which
   `VBAT_SW` can be energized with the Sensor Nano connected. It is a pre-test electrical safety
   consideration, not a deferred production item.
3. An appropriately justified **safe power-sequencing arrangement or electrical protection
   arrangement** is required **before the circuit is relied on** under these conditions. Calculated
   clamp or injection currents are not such a justification.
4. Any necessary hardware mitigation is identified and resolved during integration planning. None is
   selected or implemented here.

**Battery-measurement fault classes (HRF-05).** What the existing hardware and firmware allow the
host software to detect:

| Fault or condition | Symptom | Detectability with the existing hardware |
|---|---|---|
| Missing serial records (USB disconnected, Nano reset, port closed) | No `B` records arrive | Detectable (timeout) |
| CRC or framing errors | Record rejected by the framing check | Detectable |
| Stale measurement | No new `B` record within the expected 5 Hz interval | Detectable (age) |
| Out-of-range ADC value | Raw count at 0 or 1023, or outside the range the divider can produce for a 3S pack | Detectable |
| Physically implausible measurement | Voltage outside any possible pack voltage, or a rate of change no real pack can produce | Detectable within limits the software design sets |
| Detectable measurement inconsistency | Disagreement with other information available to the software | Partly detectable; depends on the software design |
| Electrical faults that produce plausible data | Floating A0 (midpoint open), AVcc drift with USB VBUS, ground offsets (§6.11), resistor change, partial-power operation | **Not reliably detectable** by software alone |
| Faults that need further circuitry | Reliable detection of the previous class | Would need additional diagnostic or protection circuitry (for example a defined input bias, a reference channel or a redundant measurement): a possible future improvement only |

Software can detect the first five classes and some inconsistencies. It **cannot guarantee**
detection of every divider, wiring or ADC fault with the existing hardware, and no software
requirement may promise that (§24, HF-10a).

**Possible future improvements (not approved; the installed divider is retained):** an RC filter
at A0; a series resistor or clamp arrangement that limits injection current to a documented limit
when the Nano is unpowered; power sequencing that keeps the divider unpowered until the Nano is;
a defined input bias so that an open midpoint reads out of range; a buffered or isolated
measurement; a fixed reference instead of AVcc.

**Internal 1.1 V reference (HR-06, HRF-06d).** The existing divider produces 2.21 V at A0 at 12.6 V
(1.58 V at the 9.0 V analysis point), above the internal reference over the whole range: with the
internal reference this divider could measure only ≈ 5.7–6.8 V of battery (1.0–1.2 V × 5.70). Using
the internal reference would therefore **require a redesigned divider**. The ATmega328P internal
reference is specified at **1.0 V minimum, 1.1 V typical, 1.2 V maximum**, so such a divider must be
sized for the **minimum** reference: k<sub>min</sub> = V<sub>battery,max</sub> / V<sub>ref,min</sub> =
12.6 / 1.0 = **12.6**. That is the ideal mathematical minimum, before headroom for component
tolerance, measurement range, transient voltage and other design considerations. At k = 12.6 the
battery-referred resolution would be ≈ 12.3–14.8 mV per count (for a 1.0–1.2 V reference) against
25.5 mV now, and the dependence on USB VBUS would be removed; the reference would still need
per-unit calibration and settling time after switching. **No divider ratio or resistor value is
selected**, the installed divider is unchanged, and this is **not** an approved future
implementation.

---

## 13. IMU and barometer

### 13.1 Module (DFRobot SEN0253, electrical drawing V1.0, 2018-09-26)

| Item | Value | Status |
|---|---|---|
| Sensors | Bosch BNO055 (9-axis with fusion) at **0x28**; Bosch BMP280 (pressure/temperature) at **0x76** | As-designed (drawing; firmware) |
| Supply | VCC → LP5907 3.3 V LDO; 3.6 V zener on the 3.3 V rail | As-designed (drawing) |
| Address straps | BNO055 COM3/I2C_ADDR pulled down by 10 kΩ ⇒ 0x28; BMP280 SDO pulled down by 10 kΩ ⇒ 0x76 | As-designed |
| Protocol straps | PS1 / PS2 pulled down by 10 kΩ ⇒ I²C mode | As-designed |
| Other | nBOOT pulled up 10 kΩ; RST pulled up 10 kΩ with 100 nF; 32.768 kHz crystal | As-designed |
| Level shifting | Two SI2302 MOSFET shifters; 10 kΩ pull-ups to 3.3 V on the sensor side and **10 kΩ to VCC on the host side** ⇒ compatible with a 5 V Nano | As-designed |
| Connectors | P1 Gravity I²C: 1 SDA, 2 SCL, 3 GND, 4 VCC (**P1 is used**, owner-confirmed). P2 9-pin header (via 220 Ω): GND, VCC, nBOOT, RST, INT, I2C_ADDR, PS2, PS1, BL_IND (order as read from the drawing; to be confirmed) | As-designed |
| Owner guidance | Leave NBOOT, RST, INT, I2C_ADDR, PS1, PS2, BL_IND at their defaults (unconnected) | Owner-confirmed |
| Datasheet folder | Contains a "BMP388" datasheet, but the module carries a BMP280 | Documentation discrepancy (DX-19) |

### 13.2 Wiring

**Figure 13 — IMU wiring (owner-confirmed as built).**

```mermaid
flowchart LR
  subgraph SN["Sensor Nano"]
    V5["5V"]
    SDA["A4 SDA"]
    SCL["A5 SCL"]
    GN["GND"]
  end
  subgraph PB["Divider perfboard"]
    R5["Row 5"]
    R2["Row 2"]
    R4["Row 4"]
  end
  subgraph IMU["SEN0253 module boundary"]
    VCC["P1-4 VCC to LP5907 3.3 V"]
    D["P1-1 SDA"]
    C["P1-2 SCL"]
    G["P1-3 GND"]
    BNO["BNO055 at 0x28"]
    BMP["BMP280 at 0x76"]
  end
  V5 -->|"Gravity cable"| VCC
  SDA <-->|"Gravity cable"| D
  SCL -->|"Gravity cable"| C
  G -->|"Gravity cable"| R5
  R5 ---|"jumper"| R2
  R2 ---|"jumper"| R4
  R4 --- GN
  D --- BNO
  D --- BMP
  C --- BNO
  C --- BMP
```

| Gravity signal (P1) | Connection | Status |
|---|---|---|
| 4 VCC | Sensor Nano 5V (≈ 4.6 V) | Owner-confirmed |
| 3 GND | Divider perfboard row 5 (→ row 2 → row 4 → Sensor Nano GND) | Owner-confirmed |
| 2 SCL | Sensor Nano A5 | Owner-confirmed |
| 1 SDA | Sensor Nano A4 | Owner-confirmed |

The connection uses the Gravity 4-pin I²C/UART sensor cable on P1 (Revision 0 question OQ-23,
closed). The module-level characteristics above (supply via the LP5907 LDO, SI2302 level shifting,
10 kΩ host-side pull-ups to VCC) are those of the SEN0253 drawing; they are not the raw BNO055/BMP280
IC specifications. The I²C bus has one master (Sensor Nano) and two targets (0x28, 0x76); the
firmware runs it at 100 kHz with a 25 ms timeout.

### 13.3 Mounting and frames

- CAD `imu_link`: (0.1615, −0.099, 0.0256) m, yaw −π/2 (As-designed, protected).
- The firmware applies no axis remap (BNO055 default P1). `sensor_bench.yaml` uses
  `frame_convention: bno055_native`; the fusion world frame is not yet verified (BLK-14).
- The physical orientation of the module relative to the chassis is a **future verification
  activity** (VO-25; DX-30). It determines whether the CAD yaw of −π/2 describes the real sensor axes.
- `use_imu: false` in `base_driver.yaml` (As-configured).

---

## 14. Perception sensors

### 14.1 Sensors

| Sensor | Host / interface | Power | Frame (CAD) | Configured | Status |
|---|---|---|---|---|---|
| RPLidar A1M8 | Jetson, USB via the dev-kit CP2102 adapter and 7-pin cable; UART 115200 (3.3 V logic inside) | 5 V from USB: scanner 300–350 mA working, 500–600 mA start; motor ≈ 100 mA at 5 V | `laser_frame` (0.134, 0, 0.218) | `lidar.yaml`: by-id CP2102 path (serial "0001" unique only while one CP2102 is present), 115200, `Standard` mode | Owner-confirmed; As-configured |
| OAK-D Lite (AF) | Jetson, USB-C (USB 3) | VBUS 5 V (recommended max 5.25 V; absolute 3.5–5.5 V); 2.5 W idle, 4–6 W typical, ≤ 1.5 A. The manufacturer advises a Y-adapter when a host port supplies only 900 mA | `oakd_link` (0.26387, 0, 0.11980), pitch 5° | `perception.yaml`: on-camera YOLOv8n, 5 Hz, confidence 0.5 | Owner-confirmed; As-configured; cable/power suitability VO-12 |
| MLX90640 55° (Adafruit 4407) | Pi, I²C bus 1, 0x33, through the Adafruit 6365 STEMMA QT breakout | 3.3–5 V in, regulated to 3.3 V on the breakout, level-shifted; < 23 mA | `thermal_link` (0.26160, 0, 0.14785), pitch 5° | `perception.yaml`: refresh 8 Hz, publish 4 Hz | Owner-confirmed; As-configured |

The Pi Camera Module 3 NoIR is excluded from V2; `noir_cam_node` remaining in `perception.yaml` is a
software input (DX-17).

### 14.2 Adafruit 6365 STEMMA QT breakout and the thermal I²C bus

Verified against the Adafruit learn guide for product 6365 where possible:

| Item | Finding | Basis |
|---|---|---|
| Connection to the Pi | A 2 × 3 socket that plugs onto the Pi GPIO header and carries "power and I²C pins". Because I²C bus 1 is GPIO2/GPIO3 (header pins 3 and 5), the socket occupies **header pins 1–6** (3V3, 5V, SDA1, 5V, SCL1, GND) | Guide (socket and function); pin range inferred |
| Supply / logic | 3.3 V regulator on the board; STEMMA QT VCC is 3.3 V; logic 3.3 V. Which header pin feeds the regulator is not stated | Guide |
| Pull-ups | Two 10 kΩ pull-ups on SDA/SCL; the pull-up voltage is not stated (3.3 V presumed from the 3.3 V logic) | Guide; presumption marked |
| Connector | JST SH 4-pin STEMMA QT (GND, VCC, SDA, SCL) | Guide |
| Indicator | Green power LED with a cut-trace jumper | Guide |
| Dimensions / mass | 15.2 × 15.0 × 5.5 mm, 1.1 g | Retailer listings (not stated in the guide) |
| Relationship to the MLX90640 | STEMMA QT cable from the 6365 to the MLX90640 breakout's STEMMA QT connector | Owner-confirmed |

**Combined I²C topology (bus 1).** Pull-ups in parallel on SDA and SCL: the Pi 5's fixed 1.8 kΩ to
3.3 V, the 6365's two 10 kΩ, and any pull-ups on the MLX90640 breakout (values not stated in the
available documentation; not assumed). Pi + 6365 alone give ≈ 1.53 kΩ (≈ 2.2 mA sink at 3.3 V), within
the I²C standard-mode 3 mA limit; any MLX90640-board pull-ups reduce this further. The breakout's own
level shifter separates its sensor side. Bus loading is to be confirmed at integration (VO-26).

**Figure 14 — Perception sensor attachment.**

```mermaid
flowchart LR
  LIDAR["RPLidar A1M8<br/>UART 3.3 V"] -->|"7-pin cable"| CP["CP2102 adapter"]
  CP -->|"USB 115200"| J["Jetson"]
  OAK["OAK-D Lite"] -->|"USB-C USB 3<br/>up to 1.5 A"| J
  MLX["MLX90640 55 deg<br/>0x33"] -->|"STEMMA QT cable"| STQ["Adafruit 6365<br/>10 k pull-ups, 3.3 V reg"]
  STQ -->|"GPIO header pins 1-6<br/>I2C bus 1, Pi 1.8 k pull-ups"| P["Pi 5"]
```

Electrical points: the OAK-D Lite (≤ 1.5 A), the lidar (≈ 0.45 A working, ≈ 0.7 A at start), both
Nanos and `+5V_LOGIC` share the Jetson's USB supply; the user guide limits each Type-A stack's VBUS to
3 A. A Jetson USB brown-out would reset the Motor Nano and leave the L298N inputs undriven (§19).

---

## 15. Audio

| Item | Evidence | Status |
|---|---|---|
| ReSpeaker XVF3800 USB 4-mic array, on the Pi | `audio.yaml` (device name substring `XVF3800`, 16 kHz, 2 input channels); `mic_link` in CAD | Owner-confirmed; As-configured |
| Connection | **Direct** USB, Pi USB-A to array USB-C (UAC 2.0); no hub | Owner-confirmed (RQ-07) |
| Variant | Provisionally the standalone array **without** the XIAO ESP32S3 module (USB firmware by default); exact SKU and daughterboard presence unverified — not design-blocking | Unverified (VO-27) |
| XVF3800 power policy | `audio.yaml`: LED ring and on-board amplifier not used | As-configured |
| Audio output | **None.** No speaker or external amplifier is part of V2. The amplifier note in `audio.yaml` is a software input (DX-18) | Owner decision |

**Figure 15 — Audio chain.**

```mermaid
flowchart LR
  MICS["4 PDM MEMS mics"] --> XVF["XVF3800 DSP<br/>AEC, beamforming, DoA"]
  XVF -->|"USB-C to USB-A, direct<br/>UAC 2.0"| PI["Raspberry Pi 5"]
```

---

## 16. Network

| Item | Evidence | Status |
|---|---|---|
| Router | GL.iNet GL-SFT1200 (Opal): **external** supporting infrastructure, Wi-Fi only; not connected to the onboard battery distribution; not an onboard load | Owner-confirmed |
| Jetson radio | Developer-kit wireless module with the case's two ≈ 170 mm antennas | Owner-confirmed |
| Pi radio | On-board Wi-Fi | As-designed |
| Middleware | CycloneDDS with a static peer list and multicast disabled (`cyclonedds.xml`) | As-configured |
| Wired link Jetson ↔ Pi | None | Owner-confirmed (none described) |

No network credentials, addresses or site-specific details are recorded.

**Figure 16 — Network.**

```mermaid
flowchart LR
  J["Jetson<br/>Wi-Fi, 2 antennas"] -.->|"Wi-Fi"| R["External router<br/>GL-SFT1200, off-robot"]
  P["Pi 5<br/>Wi-Fi"] -.->|"Wi-Fi"| R
  J <-.->|"CycloneDDS static peers"| P
```

---

## 17. Master connectivity table

One row per conductor-level connection, followed end to end. Columns: **Dir.** is the direction of
signal or conventional power flow (A → B, B → A, ↔); **Status** uses §1.3. "Owner-confirmed" means
the owner described the connection; it is not a continuity record (continuity is VO-03/VO-04/VO-05).
Ground connections are listed explicitly, including those drawn with a common symbol in figures.

### 17.1 Motor control (IN1–IN4) and enables

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-001 | Motor Nano | D3 | PCB socket | J8.10 | `IN1` | A → B | 5 V logic, PWM ≈ 490 Hz (Timer2 OC2B) | As-designed | RevB `motor_driver.h`; KiCad |
| C-002 | PCB | J8.10 | PCB | J3.1, TP8 | `IN1` | A → B | 0.3 mm trace | As-designed | KiCad |
| C-003 | PCB | J3.1 | L298N | IN1 (H-J3 lead 1) | `IN1` | A → B | — | Owner-confirmed (RQ-05) | Owner |
| C-005 | Motor Nano | D9 | PCB socket | J8.4 | `IN2` | A → B | PWM (Timer1 OC1A) | As-designed | RevB; KiCad |
| C-006 | PCB | J8.4 | PCB | J3.2, TP9 | `IN2` | A → B | 0.3 mm | As-designed | KiCad |
| C-007 | PCB | J3.2 | L298N | IN2 (H-J3) | `IN2` | A → B | — | Owner-confirmed | Owner |
| C-008 | Motor Nano | D10 | PCB socket | J8.3 | `IN3` | A → B | PWM (Timer1 OC1B) | As-designed | RevB; KiCad |
| C-009 | PCB | J8.3 | PCB | J3.3, TP10 | `IN3` | A → B | 0.3 mm | As-designed | KiCad |
| C-010 | PCB | J3.3 | L298N | IN3 (H-J3) | `IN3` | A → B | — | Owner-confirmed | Owner |
| C-011 | Motor Nano | D11 | PCB socket | J8.2 | `IN4` | A → B | PWM (Timer2 OC2A) | As-designed | RevB; KiCad |
| C-012 | PCB | J8.2 | PCB | J3.4, TP11 | `IN4` | A → B | 0.3 mm | As-designed | KiCad |
| C-013 | PCB | J3.4 | L298N | IN4 (H-J3) | `IN4` | A → B | — | Owner-confirmed | Owner |
| C-014 | L298N | ENA, ENB | L298N | module +5V | Enable | — | Jumpers **installed** (bridges permanently enabled) | Owner-confirmed | Owner |
| C-015 | L298N | 78M05 input | L298N | VCC (VS) | 5V_Enable | — | Jumper **removed** (regulator unfed) | Owner-confirmed | Owner |

Chain: **D3 → J8.10 → `IN1` (TP8) → J3.1 → H-J3 → L298N IN1**. No pull-down exists on IN1–IN4 on the
PCB or (per the reference schematic) on the module.

### 17.2 Motor outputs

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-020 | L298N | OUT1 | PCB | J4.4 (H-J4 circuit 4, green) | `OUT1` | ↔ | Motor current (unmeasured) | Owner-confirmed (corrected) | Owner; Molex 2014400088 |
| C-021 | L298N | OUT2 | PCB | J4.2 (H-J4 circuit 2, yellow) | `OUT2` | ↔ | as C-020 | Owner-confirmed (corrected) | as C-020 |
| C-022 | L298N | OUT3 | PCB | J4.1 (H-J4 circuit 1, brown) | `OUT3` | ↔ | as C-020 | Owner-confirmed (corrected) | as C-020 |
| C-023 | L298N | OUT4 | PCB | J4.3 (H-J4 circuit 3, white) | `OUT4` | ↔ | as C-020 | Owner-confirmed (corrected) | as C-020 |
| C-024 | PCB | J4.4 | PCB | J1.6 | `OUT1` | ↔ | 1.5 mm trace | As-designed | KiCad |
| C-025 | PCB | J4.2 | PCB | J1.1 | `OUT2` | ↔ | 1.5 mm | As-designed | KiCad |
| C-026 | PCB | J4.1 | PCB | J2.6 | `OUT3` | ↔ | 1.5 mm | As-designed | KiCad |
| C-027 | PCB | J4.3 | PCB | J2.1 | `OUT4` | ↔ | 1.5 mm | As-designed | KiCad |
| C-028 | PCB | J1.6 | Left motor | motor lead (H-J1 pin 6) | `OUT1` | ↔ | Motor | As-designed; cable pin mapping unverified (DX-27) | KiCad |
| C-029 | PCB | J1.1 | Left motor | motor lead (H-J1 pin 1) | `OUT2` | ↔ | Motor | as C-028 | KiCad |
| C-030 | PCB | J2.6 | Right motor | motor lead (H-J2 pin 6) | `OUT3` | ↔ | Motor | as C-028 | KiCad |
| C-031 | PCB | J2.1 | Right motor | motor lead (H-J2 pin 1) | `OUT4` | ↔ | Motor | as C-028 | KiCad |
| C-032 | Left / right motor | terminals | Suppression capacitor | 100 nF | — | — | — | Presence unrecorded (VO-08) | Design BOM notes |

Chain: **L298N OUT1 → H-J4 green → J4.4 → `OUT1` → J1.6 → H-J1 pin 6 → left motor**. The previous
(historical) chain was OUT2 → J4.4 (§9.5).

### 17.3 Encoders

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-040 | Left encoder | channel A | PCB | J1.3 (H-J1 pin 3) | `ENC_L_A` | A → B | 0 / ≈ 4.6 V; output type unresolved | As-designed; cable and output type unverified | KiCad; F-47 |
| C-041 | PCB | J1.3 | Motor Nano | A4 (J7.8), TP4 | `ENC_L_A` | A → B | PCINT1; internal pull-up | As-designed | KiCad; RevB |
| C-042 | Left encoder | channel B | PCB | J1.4 | `ENC_L_B` | A → B | as C-040 | as C-040 | KiCad |
| C-043 | PCB | J1.4 | Motor Nano | A5 (J7.9), TP5 | `ENC_L_B` | A → B | PCINT1 | As-designed | KiCad; RevB |
| C-044 | Right encoder | channel A | PCB | J2.3 | `ENC_R_A` | A → B | as C-040 | as C-040 | KiCad |
| C-045 | PCB | J2.3 | Motor Nano | D6 (J8.7), TP6 | `ENC_R_A` | A → B | PCINT2 | As-designed | KiCad; RevB |
| C-046 | Right encoder | channel B | PCB | J2.4 | `ENC_R_B` | A → B | as C-040 | as C-040 | KiCad |
| C-047 | PCB | J2.4 | Motor Nano | D7 (J8.6), TP7 | `ENC_R_B` | A → B | PCINT2 | As-designed | KiCad; RevB |
| C-048 | PCB | J1.5 / J2.5 | Encoders | VCC | `+5V_LOGIC` | A → B | ≈ 4.56–4.77 V est. (illustrative, §6.10) | As-designed | KiCad |
| C-049 | PCB | J1.2 / J2.2 | Encoders | GND | `GND` | B → A | Encoder return | As-designed | KiCad |

### 17.4 PCB power and ground

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-060 | Block #3 | `#3.12A` | PCB | J5.1 (H-J5, **black** 18 AWG) | `VBAT_SW` → `+12V` | A → B | ≤ ≈ 2.1 A planning; 4.1 A stress point | Owner-confirmed | Owner (RQ-05) |
| C-061 | PCB | J5.1 | PCB | J6.3, C5.1, C6.1, TP1 | `+12V` | A → B | 2.5 mm trace | As-designed | KiCad |
| C-062 | PCB | J6.3 | L298N | VCC (VS) via H-J6 | `+12V` | A → B | Motor supply | Owner-confirmed | KiCad; owner |
| C-064 | PCB | J5.2 (H-J5, black 18 AWG) | Block #3 | `#3.11A` | `GND` | A → B (return) | Motor branch return | Owner-confirmed | Owner |
| C-065 | L298N | GND | PCB | J6.2 via H-J6 | `GND` | A → B (return) | Motor and logic return | Owner-confirmed | KiCad; owner |
| C-066 | Jetson | USB host port (port not recorded) | Motor Nano | Mini-USB | VBUS, D+, D−, GND | ↔ | 5 V; USB 2.0 full speed | Owner-confirmed host | Owner |
| C-067 | Motor Nano | 5V | PCB | J7.12 → F1.1 | `NANO_5V_RAW` | A → B | ≈ 67–79 mA est. (`+5V_LOGIC` loads only; the Nano's own current does not leave through J7.12) | As-designed | KiCad |
| C-068 | PCB | F1.2 | PCB | J6.1, J1.5, J2.5, C1–C4, TP2 | `+5V_LOGIC` | A → B | 0.6 mm trace | As-designed | KiCad |
| C-069 | PCB | J6.1 | L298N | +5V terminal via H-J6 | `+5V_LOGIC` | A → B | L298 I<sub>SS</sub> 24–36 mA + module LED ≈ 2.6 mA | Owner-confirmed (5V_Enable removed) | KiCad; owner |
| C-070 | Motor Nano | GND | PCB | J7.14, J8.12 (pour, TP3) | `GND` | — | Logic ground; also bonds USB ground to PCB ground | As-designed | KiCad |

Chain: **Jetson USB VBUS → Nano USB input circuit → Nano 5V → J7.12 → F1 → `+5V_LOGIC` (TP2) → J6.1 →
H-J6 → L298N +5V**.

### 17.5 Battery, power distribution and computers

| ID | A | Pin A | B | Pin B | Net | Dir. | Conductor | Status |
|---|---|---|---|---|---|---|---|---|
| D-001 | Battery | XT60 + | Block #1 | `#1.1A` | `BAT+` | A → B | Red 14 AWG (XT60 lead) | Owner-confirmed |
| D-002 | Battery | XT60 − | Block #1 | `#1.2A` | `GND` | B → A | Black 14 AWG | Owner-confirmed |
| D-003 | Block #1 | `#1.1B` | Main fuse | input | `BAT+` | A → B | Red 16 AWG | Owner-confirmed |
| D-004 | Main fuse | output | Block #2 | `#2.1A` | `VBAT_UNSW` | A → B | Red 16 AWG | Owner-confirmed |
| D-005 | Block #1 | `#1.2B` | Block #2 | `#2.2A` | `GND` | — | Black 14 AWG | Owner-confirmed |
| D-006 | Block #2 | `#2.1B` | Master switch | positive input (soldered) | `VBAT_UNSW` | A → B | Red 14 AWG | Owner-confirmed |
| D-007 | Master switch | output (soldered) | Block #2 | `#2.3B` | `VBAT_SW` | A → B | Red 14 AWG | Owner-confirmed |
| D-008 | Master switch | lamp ground (soldered) | Block #2 | `#2.2B` | `GND` | — | Black 14 AWG | Owner-confirmed; lamp circuit unverified |
| D-009 | Block #2 | `#2.2B` | Block #2 | `#2.4B` | `GND` | — | Black 14 AWG jumper | Owner-confirmed |
| D-010 | Block #2 | `#2.3A` | Block #3 | `#3.2A` | `VBAT_SW` | A → B | Red 14 AWG | Owner-confirmed |
| D-011 | Block #2 | `#2.4A` | Block #3 | `#3.1A` | `GND` | — | Black 14 AWG | Owner-confirmed |
| D-012 | Block #3 | `#3.2B` | Block #3 | `#3.4B` | `VBAT_SW` | A → B | Red 18 AWG jumper (whole bus load) | Owner-confirmed |
| D-013 | Block #3 | `#3.4B` | Block #3 | `#3.6B` | `VBAT_SW` | A → B | Red 18 AWG jumper | Owner-confirmed |
| D-014 | Block #3 | `#3.6B` | Block #3 | `#3.8B` | `VBAT_SW` | A → B | Red 18 AWG jumper | Owner-confirmed |
| D-015 | Block #3 | `#3.8B` | Block #3 | `#3.10B` | `VBAT_SW` | A → B | Red 18 AWG jumper | Owner-confirmed |
| D-016 | Block #3 | `#3.10B` | Block #3 | `#3.12B` | `VBAT_SW` | A → B | Red 18 AWG jumper | Owner-confirmed |
| D-017 | Block #3 | `#3.1B` | Block #3 | `#3.3B` | `GND` | — | Black 18 AWG jumper (whole bus return, nominal) | Owner-confirmed |
| D-018 | Block #3 | `#3.3B` | Block #3 | `#3.5B` | `GND` | — | Black 18 AWG jumper | Owner-confirmed |
| D-019 | Block #3 | `#3.5B` | Block #3 | `#3.7B` | `GND` | — | Black 18 AWG jumper | Owner-confirmed |
| D-020 | Block #3 | `#3.7B` | Block #3 | `#3.9B` | `GND` | — | Black 18 AWG jumper | Owner-confirmed |
| D-021 | Block #3 | `#3.9B` | Block #3 | `#3.11B` | `GND` | — | Black 18 AWG jumper | Owner-confirmed |
| D-022 | Block #3 | `#3.4A` | Jetson | barrel plug positive (DC5525, male) | `VBAT_SW` | A → B | 16 AWG, ≈ 0.24 m | Owner-confirmed; carrier polarity per official documentation to be confirmed (VO-17) |
| D-023 | Block #3 | `#3.3A` | Jetson | barrel plug return | `GND` | B → A | 16 AWG | Owner-confirmed |
| D-024 | Block #3 | `#3.6A` | GeeekPi | DC jack positive (3.5 × 1.35 mm male; centre positive per manufacturer) | `VBAT_SW` | A → B | Red 18 AWG, 100 mm | Owner-confirmed |
| D-025 | Block #3 | `#3.5A` | GeeekPi | DC jack return | `GND` | B → A | Black 18 AWG, 100 mm | Owner-confirmed |
| D-026 | GeeekPi | USB-C output | Raspberry Pi 5 | USB-C power input | 5.1 V | A → B | USB-C to USB-C cable | Owner-confirmed |
| D-027 | Block #3 | `#3.8A` | Divider perfboard | TB-IN 1 (row 1) | `VBAT_SW` | A → B | Red 18 AWG, 220 mm | Owner-confirmed |
| D-028 | Block #3 | `#3.7A` | Divider perfboard | TB-IN 2 (row 2) | `GND` | — | Black 18 AWG, 220 mm | Owner-confirmed |
| D-029 | Block #3 | `#3.9A`, `#3.10A` | — | — | `GND`, `VBAT_SW` | — | Unused | Owner-confirmed |

The PCB motor-branch conductors (`#3.12A` → J5.1, `#3.11A` ← J5.2) are C-060 and C-064 in §17.4.

### 17.6 Sensor Nano

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-100 | Perfboard | row 1 | Perfboard | row 3 | via R1 46.73 kΩ | A → B | Divider upper | Owner-confirmed | Owner; #44 |
| C-101 | Perfboard | row 3 | Perfboard | row 4 | via R2 9.94 kΩ | A → B | Divider lower | Owner-confirmed | Owner; #44 |
| C-102 | Perfboard | row 3 (TB-OUT sense) | Sensor Nano | A0 (pin 19), adapter terminal | `BAT_SENSE` | A → B | 1.58–2.21 V; R<sub>TH</sub> 8.20 kΩ | Owner-confirmed | Owner |
| C-103 | Perfboard | row 4 (TB-OUT ground) | Sensor Nano | GND (pin 4 or 29), adapter terminal | `GND` | — | Divider and Nano ground | Owner-confirmed; header position unresolved | Owner |
| C-104 | Perfboard | row 2 | Perfboard | row 4 | jumper | — | Ground | Owner-confirmed | Owner |
| C-105 | Perfboard | row 2 | Perfboard | row 5 | jumper | — | Ground | Owner-confirmed | Owner |
| C-106 | Perfboard | row 5 (TB-IMU) | IMU module | Gravity P1-3 GND | `GND` | — | IMU return | Owner-confirmed | Owner |
| C-107 | Sensor Nano | 5V (pin 27) | IMU module | Gravity P1-4 VCC | +5 V | A → B | ≈ 4.6 V, ≈ 15 mA est. | Owner-confirmed | Owner |
| C-108 | Sensor Nano | A4 (pin 23) | IMU module | Gravity P1-1 SDA | SDA | ↔ | I²C 100 kHz | Owner-confirmed | Owner |
| C-109 | Sensor Nano | A5 (pin 24) | IMU module | Gravity P1-2 SCL | SCL | A → B | I²C 100 kHz | Owner-confirmed | Owner |
| C-110 | Jetson | USB host port | Sensor Nano | Mini-USB | VBUS, D+, D−, GND | ↔ | 115200 baud; powers the Nano | Owner-confirmed host | Owner (OQ-03) |

The supply conductors into the perfboard are D-027 and D-028 (§17.5).

### 17.7 Perception, audio and network

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-120 | RPLidar A1 | 7-pin interface | CP2102 adapter | 7-pin | UART, 5 V, motor, GND | ↔ | 115200; 5 V | As-designed (dev kit); Owner-confirmed | A1M8 datasheet |
| C-121 | CP2102 adapter | USB | Jetson | USB host port | USB (VBUS, GND) | ↔ | ≈ 0.45–0.7 A | Owner-confirmed; As-configured | `lidar.yaml` |
| C-122 | OAK-D Lite | USB-C | Jetson | USB 3 port | USB 3 (VBUS, GND) | ↔ | ≤ 1.5 A | Owner-confirmed; cable/power VO-12 | `perception.yaml` |
| C-123 | Raspberry Pi 5 | GPIO header pins 1–6 (inferred) | Adafruit 6365 | 2 × 3 socket | 3V3 / 5V, SDA1, SCL1, GND | ↔ | I²C bus 1 | Owner-confirmed; pin range inferred | Owner; Adafruit guide |
| C-124 | Adafruit 6365 | STEMMA QT (JST SH 4) | MLX90640 breakout | STEMMA QT | 3.3 V, SDA, SCL, GND | ↔ | 0x33 | Owner-confirmed | Owner |
| C-125 | Raspberry Pi 5 | USB-A | ReSpeaker XVF3800 | USB-C | USB audio, VBUS, GND | ↔ | UAC 2.0 | Owner-confirmed (direct) | Owner (RQ-07) |
| C-126 | Jetson | Wi-Fi + antennas | External router | Wi-Fi | DDS | ↔ | — | Owner-confirmed; As-configured | `cyclonedds.xml` |
| C-127 | Pi 5 | Wi-Fi | External router | Wi-Fi | DDS | ↔ | — | Owner-confirmed; As-configured | `cyclonedds.xml` |

Revision 0 rows for the speaker amplifier and speaker (C-128, C-129) are deleted: the hardware is
excluded from V2.

### 17.8 Completeness check

| Check | Result |
|---|---|
| Every PCB RevA net (16) appears in §17 | **Yes**: `+12V` (C-060–C-062), `GND` (C-064, C-065, C-049, C-070), `NANO_5V_RAW` (C-067), `+5V_LOGIC` (C-068, C-069, C-048), `IN1`–`IN4` (C-001–C-013), `OUT1`–`OUT4` (C-020–C-031), `ENC_*` (C-040–C-047) |
| Every connected PCB connector pin (J1 6, J2 6, J3 4, J4 4, J5 2, J6 3, J7 4, J8 7 = 36) and test point (TP1–TP11) | **36 / 36** and **11 / 11** |
| Every terminal-block position (Block #1: 2, Block #2: 4, Block #3: 12; sides A and B) | **Yes**: D-001–D-029, C-060, C-064 (unused `#3.9A`, `#3.10A` listed) |
| Every Motor Nano pin used by RevB | D3, D9, D10, D11, A4, A5, D6, D7: **8 / 8**. A0: no connection (owner-confirmed) |
| Every Sensor Nano pin used by the firmware or wired by the owner | A0, A4, A5, 5V, GND, USB: **6 / 6** (§11.3 lists all 30) |
| Every installed device in §3 has a power source, a ground reference and an interface | **Yes**. Power: battery-derived (Jetson, GeeekPi, PCB, divider), USB-derived (Nanos, OAK-D, lidar, ReSpeaker), header-derived (6365 → MLX90640). Ground: §6.11. Mechanical items (HW-14, HW-15, HW-29) have no electrical connection |
| Rows | **95**: C-rows 66 (C-001…C-127, numbered in blocks), D-rows 29 |
| …fully established as designed, configured or owner-confirmed | **All** have an owner-confirmed or as-designed status for topology |
| …with an unverified attribute | 15: J4/H-J1/H-J2 continuity (C-020–C-023, C-028–C-031), encoder output type (C-040, C-042, C-044, C-046), suppression capacitors (C-032), Sensor Nano GND header position (C-103), 6365 pin range (C-123). Verification obligations, not topology unknowns |

---

## 18. Cables and harnesses

### 18.1 Harness list

| ID | From | To | Cable (selection record) | Conductors | Length | Status |
|---|---|---|---|---|---|---|
| H-J1 | PCB J1 | Left motor 6-pin JST PH | Pololu #5644, JST PH 6-pin female–female, 24 AWG | 6 | 16 cm | Selection As-designed; pin-*n*-to-pin-*n* unverified (DX-27) |
| H-J2 | PCB J2 | Right motor | as H-J1 | 6 | 16 cm | as H-J1 |
| H-J3 | PCB J3 | L298N IN1–IN4 header | AndyMark am-2993, JST XHP-4 to split 0.1" female leads | 4 | Not recorded | Owner-confirmed: J3.n → INn (RQ-05); colours not recorded |
| H-J4 | PCB J4 | L298N OUT1–OUT4 terminals | Molex 2451320405 (drawing 2014400088): circuit 1 brown, 2 yellow, 3 white, 4 green; 20 AWG | 4 | 500 mm before cutting | **Corrected**, owner-confirmed: brown → OUT3, yellow → OUT2, white → OUT4, green → OUT1 |
| H-J5 | PCB J5 | `#3.11A` / `#3.12A` | Molex 2147501021 (Micro-Fit 3.0 SR, 2-circuit, 150 mm) per selection record; owner: "Micro-Fit 3.0 214750" | 2 | ≈ 150 mm (selection) | Owner-confirmed: J5.1 → `#3.12A`, J5.2 → `#3.11A`; **both conductors black 18 AWG** |
| H-J6 | PCB J6 | L298N +5V / GND / VCC | Molex 2147501031, 3-circuit | 3 | 150 mm | Owner-confirmed: J6.1 → +5V, J6.2 → GND, J6.3 → VCC (motor supply) |
| H-BAT | Battery | Block #1 | XT60 lead, red/black 14 AWG | 2 | — | Owner-confirmed |
| H-DIST | Blocks #1–#3, fuse, switch | — | 14 AWG and 16 AWG conductors; 18 AWG bus jumpers (§6.3) | — | — | Owner-confirmed |
| H-JET | `#3.3A/#3.4A` | Jetson | 16 AWG, DC5525 male | 2 | ≈ 0.24 m | Owner-confirmed |
| H-GP | `#3.5A/#3.6A` | GeeekPi | 18 AWG red/black, 3.5 × 1.35 mm male | 2 | 100 mm | Owner-confirmed |
| H-PI | GeeekPi USB-C | Pi 5 USB-C | USB-C to USB-C | — | — | Owner-confirmed |
| H-DIV | `#3.7A/#3.8A` | Perfboard TB-IN | 18 AWG red/black | 2 | 220 mm | Owner-confirmed |
| H-SN | Perfboard, Sensor Nano adapter | — | Loose wires on screw terminals (TB-OUT → A0/GND) | — | — | Owner-confirmed; colours not recorded |
| H-IMU | Sensor Nano / perfboard | IMU module P1 | DFRobot Gravity 4-pin I²C/UART sensor cable | 4 | — | Owner-confirmed |
| H-USB-MN | Jetson | Motor Nano | USB A to Mini-B | 4 + shield | — | Owner-confirmed host; port not recorded |
| H-USB-SN | Jetson | Sensor Nano | USB A to Mini-B | 4 + shield | — | Owner-confirmed host; port not recorded |
| H-USB-LID | Jetson | CP2102 adapter | USB | — | — | Owner-confirmed |
| H-USB-OAK | Jetson | OAK-D Lite | USB-C (USB 3) | — | — | Owner-confirmed; Y-adapter not described (VO-12) |
| H-USB-MIC | Pi 5 USB-A | ReSpeaker USB-C | USB-A to USB-C | — | — | Owner-confirmed |
| H-QT | Adafruit 6365 | MLX90640 breakout | STEMMA QT (JST SH 4-pin) | 4 | — | Owner-confirmed |

### 18.2 Mating-face and wire-side numbering

This document always uses the **manufacturer's circuit number**, which is the same on the PCB header
and the mating receptacle.

| Connector | Rule | Notes |
|---|---|---|
| J4 / H-J4 (Micro-Fit 3.0, 2 × 2) | Receptacle **mating-face** view (latch at the bottom): circuit 2 top-left, 1 top-right, 4 bottom-left, 3 bottom-right. From the **wire side**, left and right swap | Colours identify circuits: brown 1, yellow 2, white 3, green 4. The **PCB legend next to J4 must not be used** (§9.5) |
| J5 / J6 (Micro-Fit 3.0, 1 row) | Circuit 1 is the square pad; the PCB silkscreen gives each pad's function (J6 reads "+12V GND +5V LOGIC" left to right = circuits 3, 2, 1) | J5 leads are both black: identify `+12V` by circuit 1 |
| J3 / H-J3 (JST XH) | PCB pin 1 is marked ▽; the cable housing has a moulded pin-1 mark | Split leads carry no numbers at the far end |
| J1, J2 / H-J1, H-J2 (JST PH) | Both ends are female housings; pin 1 → pin 1 depends on how the cable was made | Safety-relevant (encoder VCC/GND), DX-27 |

**Corrected J4 terminations (Owner-confirmed as-built):**

| H-J4 colour | J4 circuit | PCB net | L298N terminal (corrected) | Previous (historical) |
|---|---|---|---|---|
| Brown | 1 | `OUT3` | **OUT3** | OUT4 |
| Yellow | 2 | `OUT2` | **OUT2** | OUT1 |
| White | 3 | `OUT4` | **OUT4** | OUT3 |
| Green | 4 | `OUT1` | **OUT1** | OUT2 |

**Figure 17 — Motor-PCB harness set (as built).**

```mermaid
flowchart LR
  subgraph PCB["PCB RevA"]
    J1["J1 PH-6"]
    J2["J2 PH-6"]
    J3["J3 XH-4"]
    J4["J4 Micro-Fit 2x2"]
    J5["J5 Micro-Fit 1x2"]
    J6["J6 Micro-Fit 1x3"]
  end
  J1 ---|"H-J1 Pololu 5644, 16 cm"| ML["Left motor"]
  J2 ---|"H-J2 Pololu 5644, 16 cm"| MR["Right motor"]
  J3 ---|"H-J3 am-2993: J3.n to INn"| LIN["L298N IN header"]
  J4 ---|"H-J4 corrected: brown OUT3,<br/>yellow OUT2, white OUT4, green OUT1"| LOUT["L298N OUT terminals"]
  J5 ---|"H-J5 2 x black 18 AWG:<br/>J5.1 to #3.12A, J5.2 to #3.11A"| BUS["Block #3"]
  J6 ---|"H-J6: J6.1 +5V, J6.2 GND,<br/>J6.3 VCC"| LPWR["L298N power terminals"]
```

---

## 19. Electrical safety

### 19.1 Motor power isolation rule (preserved)

The rule in [`firmware/README.md`](../../firmware/README.md#motor-power-isolation-rule) applies
unchanged in substance and is binding. In summary (the README is authoritative):

1. Motor power (VMOT: the feed to J5/J6 and the L298N) must be **electrically isolated** during any
   unverified startup, reset, bootloader execution, USB enumeration or firmware installation.
   Isolation means the motor supply is disconnected, not just that no command is sent.
2. Suspending the wheels is an additional precaution during an explicitly authorized motor test, not a
   substitute for electrical isolation.
3. Motor power may be applied only after the hardware configuration and the safe electrical states are
   established and recorded under the applicable commissioning procedure.
4. Pin-map compatibility between firmware and schematic is not physical qualification.
5. Connectors are not switches: J5, J6 and other motor-power connectors are connected or
   disconnected only with the circuit de-energized and its safe state established (§19.2).

RevB remains the applicable Motor Nano firmware family for PCB RevA; its direction behaviour is not
requalified with the corrected J4 harness (§8.3). **RevA Motor Nano firmware must never be used on
PCB RevA.**

### 19.2 Distinct safety functions and what the as-built hardware provides

These functions are distinct and must not be conflated (HR-07, HRF-06i):

| Function | Meaning | As built | Assessment |
|---|---|---|---|
| **Main fuse** | Overcurrent protection | One 12 A fast-blow glass fuse for all loads; F1 on `+5V_LOGIC`; no motor-branch fuse | An overcurrent device only, **not** a motor isolation switch or an emergency stop. Suitability unknown (§6.8, VO-14) |
| **Master switch** | Main battery switching | Illuminated toggle on the positive conductor; removes `VBAT_SW` from **all** loads, including both computers | Removes all battery-derived power. **Not** an independently controlled motor-isolation means and **not** a qualified emergency-stop device: its DC breaking capability at motor stall current is unverified (supplier rating 12 VDC, 12.6 V full pack), it was not selected or located as an emergency stop, and it does not act on the motors alone (VO-15) |
| **Firmware-commanded motor stopping** | The host commands zero speed | RevB brakes (EN high, inputs equal) on a zero command | Depends on the Nano running RevB and on a working serial link |
| **Firmware watchdog** | RevB auto-stop 500 ms after the last motor command | Present in RevB | Software only. It does not act while the firmware is not running (power-up, reset, bootloader, enumeration, flashing, unpowered) and cannot stop a closed-loop runaway while commands keep arriving (SH-04) |
| **Independent motor-power isolation** | Removing VMOT from the L298N while the computers and Nanos remain powered | **Not provided.** The motor branch (`#3.11A/#3.12A` → J5) has no switch, relay or fuse of its own. The only existing way to remove motor power is to open the master switch, which de-energizes everything; the battery connector, like J5 and J6, is handled only after the circuit has been de-energized and its safe state established (ERR-HW-01) | Open — DD-01 prerequisite before applicable powered motor commissioning (§19.4) |
| **Defined startup / reset states** | L298N inputs held inactive whenever RevB is not actively driving them | **Not provided.** No IN1–IN4 pull-downs on the PCB, and none shown on the MDU-1049 reference module; ENA/ENB **hard-jumpered**. During Nano power-up, reset (including DTR auto-reset on serial-port open), bootloader, USB enumeration, flashing or unpowered states, the inputs are undriven and their logic state is undefined | Open — DD-01 prerequisite |
| **Qualified independent emergency stop** | A means, independent of software and qualified for the purpose, to stop the motors on demand | **Not provided** | Open — DD-01 prerequisite before unrestricted autonomous operation |

**Connectors are not isolation or emergency-stop devices (HRF-01).** The Micro-Fit 3.0 connectors J5
and J6 are not load-break devices. They must not be used to interrupt energized motor current, as an
emergency stop or as a response to a hazard. A stationary motor does not show that its supply is
de-energized or carrying no current: with ENA/ENB jumpered, the bridges may be braking, or an
undefined input state may be holding current in a stalled motor. J5/J6 (and the other motor-power
connections) are connected or disconnected **only after the relevant circuit has been de-energized**
(master switch open) **and its safe state established**, considering the points below. The battery connector is subject to the same rule: it is disconnected only after the master switch is open and the safe state established, never as a way to remove power from an energized circuit (ERR-HW-01):

- **Stored energy:** PCB C5 (470 µF) and the module's C1 (220 µF, reference schematic) hold
  ≈ 55 mJ at 12.6 V after the switch opens and decay only through the remaining loads (Appendix C).
- **Alternate and back-feed paths:** a back-driven motor (wheel turned by hand or by the robot
  rolling) generates a voltage that the module's flyback diodes rectify onto VS, the PCB `+12V` net
  and, through J5 if connected, the de-energized `VBAT_SW` bus. `+5V_LOGIC` on J6.1 and the encoder
  supplies on J1.5/J2.5 remain live from the Motor Nano's USB supply whenever the Jetson powers it,
  independent of the master switch. The master switch's internal lamp circuit is unverified (§6.3).
- **Residual motion:** the wheels must be stationary and the robot secured.

A J5 or J6 connection opened under these conditions keeps VMOT away from the L298N when the system is
later re-energized for work on the Nanos. It is an existing configuration, not an operator control,
and it cannot be used to stop motion. Because connectors may not be mated while energized, **the
as-built hardware has no means of applying motor power after RevB has started**: the master switch
energizes the computers and the motor branch together. This is why a suitable independent
motor-power isolation method is a prerequisite before applicable powered motor commissioning
(§19.4). Its selection is deferred to integration planning (DD-01); none is selected here.

A firmware watchdog alone does **not** establish safe electrical behaviour during MCU startup, reset
or unpowered conditions, because in those conditions the firmware is not running.

### 19.3 Hazards and controls

**Figure 18 — Motor-power, hazard-response and connector-handling states (as built; corrected in
Revision 2, ERR-HW-01).** A detected hazard leads first to a software stop (zero command, motion
inhibited), which depends on RevB running and a working serial link and is not independent of
software. The independent physical safety response that a hazard requires is **not provided** by the
as-built hardware; it is a DD-01 prerequisite whose selection is deferred to integration planning
(§19.4), and none is shown as existing. Opening the master switch removes all battery-derived power,
the computers included; it is **not** a qualified emergency stop or a motor-isolation means.
Connectors (battery, J5, J6) are handled **only after** the relevant circuit has been de-energized and
its safe state established, considering stored energy and possible back-feed (§19.2). They are never
load-break devices, emergency stops or hazard responses.

```mermaid
stateDiagram-v2
  state "Hazard detected: uncommanded motion or runaway" as HZ
  state "Software stop: zero command, motion inhibited. Needs RevB running and a working link; not independent" as SS
  state "Independent physical safety response: required, NOT provided by the as-built hardware (DD-01 prerequisite, not selected)" as IPR
  state "Power removed: master switch opened (all battery-derived power, computers included; not a qualified emergency stop)" as OFF
  state "De-energized safe state established: stored energy decayed, back-feed considered, wheels stationary" as DE
  state "Connector handling permitted: battery, J5, J6 (only from the safe state)" as CH
  state "VMOT isolated: J5 or J6 left open, system re-energized" as ISO
  state "VMOT present with computers: undefined startup states" as LIVE
  state "Armed: needs an independent isolation method, not yet established (DD-01)" as ARM
  state "Open-loop o test: separately authorized, future" as OL
  state "Closed loop m: only after direction and encoder sign verified" as CL
  [*] --> DE
  DE --> CH: safe state confirmed
  CH --> DE: handling complete
  CH --> ISO: J5 or J6 left open, then re-energized
  ISO --> ISO: Nano reset, bootloader, USB enumeration, flashing
  ISO --> OFF: before reconnecting J5 or J6
  DE --> LIVE: master switch closed with J5 and J6 connected
  LIVE --> HZ: Nano not yet running RevB, inputs undriven
  LIVE --> ARM: not possible with the as-built hardware
  ARM --> OL: recorded checks done, RevB running, inputs LOW
  OL --> CL: direction and sign verified
  OL --> ARM: auto-stop after 500 ms
  CL --> ARM: auto-stop after 500 ms
  CL --> HZ: sign mismatch, runaway to MAX_PWM
  HZ --> SS: software stop requested
  HZ --> IPR: required, unavailable today
  SS --> OFF: operator opens the master switch
  OFF --> DE: safe state established
```


| ID | Hazard | Cause | Existing control | Status | Possible future control (not selected) |
|---|---|---|---|---|---|
| SH-01 | Uncommanded motion at power-up or reset | No IN pull-downs (PCB or reference module); ENA/ENB jumpered; Nano not driving the pins during reset, bootloader (≈ 1–2 s), enumeration or flashing; master switch energizes computers and motors together | Isolation rule (procedural), met today only with VMOT disconnected while de-energized | Open — DD-01 prerequisite | Defined inactive input states; firmware-independent enable; independent motor cutoff |
| SH-02 | Reset on serial-port open | CH340 Nano auto-resets when the host asserts DTR | None in hardware | Software input (§24) | Host keeps the port open; motor power only after RevB runs |
| SH-03 | ICSP programming toggles D11 (`IN4`) and D12/D13 | ICSP uses MOSI/MISO/SCK | Isolation rule | As-designed | Program only with VMOT isolated |
| SH-04 | Runaway under closed loop | Motor direction and encoder sign disagree. **Predicted** for RevB with the corrected J4 harness if nothing else changed (§8.3) | RevB auto-stop stops only when commands stop; the PID drives to `MAX_PWM` | **Prerequisite before closed loop** (VO-06) | Open-loop `o` direction/sign verification first, in a future authorized test; firmware change only if results require |
| SH-05 | Battery fault energy / fire | High-C LiPo; prospective short-circuit current unknown; 12 A glass fuse with unknown DC breaking capacity | 12 A main fuse | Unresolved — protection suitability required **before any battery-powered test relying on it, including bench tests** (VO-14) | Fuse with documented DC interrupting rating; LiPo handling per manufacturer |
| SH-06 | Branch overcurrent | No branch fuses; 18 AWG jumpers and leads protected only by 12 A | Main fuse | Unresolved (VO-15) | Branch fuses coordinated with conductors |
| SH-07 | Encoder reverse supply | JST-PH cable reversed (1 ↔ 6) | Historical bench counts suggest correct as of 2026-08 | Future verification (DX-27) | Continuity record of H-J1/H-J2 |
| SH-08 | Back-feed of `+5V_LOGIC` | 5V_Enable jumper installed in error | Jumper **removed** (owner-confirmed) | Controlled by configuration; keep recorded | Keep removed; inspect before power-up |
| SH-09 | Over-discharge | Predicted ≈ +15.1 % over-read if nominal constants are used (Sensor Nano path; hypothetical, §12.3); Motor Nano A0 path invalid; some measurement faults give plausible readings (§12.5) | None | Software input (DX-04, DX-05) | Calibrated single authoritative path; additional diagnostics if required |
| SH-10 | L298N overheating | Dissipation up to several watts per bridge; module thermal capability unknown | Module heat sink | Future characterization (VO-09) | Current and temperature characterization; stall detection in software |
| SH-11 | Ground-return currents | Parallel paths through USB and perfboard grounds (§6.11) | None | Future verification (VO-22) | Deliberate ground distribution |
| SH-12 | J5 polarity error | Both J5 leads black; polarity identified only by connector pin | Keyed Micro-Fit connector | Owner-confirmed condition | Positive-conductor identification |
| SH-13 | Sensor Nano A0 driven while the Nano is unpowered or under-powered | `VBAT_SW` on the divider during start-up, shutdown, USB loss, disconnection or port power cycling (§12.5) | None | **Pre-test consideration**: evaluate before integrated battery-powered tests that expose it; justified sequencing or protection before relying on the circuit (VO-24) | Sequencing or input protection (integration planning) |
| SH-14 | Arcing, contact damage or uncontrolled motion from handling energized connectors | J5/J6 mated or unmated with VMOT, stored charge or back-driven motor voltage present | Rule 5 (§19.1): connectors handled only de-energized | Procedural | Independent motor isolation (DD-01) |
| SH-15 | Unexpected voltage on a "switched-off" motor circuit | Back-driven motors through the flyback diodes; C5/C1 stored charge; USB-derived `+5V_LOGIC` | Safe-state check before handling (§19.2) | Procedural | — |

### 19.4 DD-01 — retain the as-built design; defer motor-safety improvements

**Owner decision DD-01 (Option A):** retain the as-built design, defer the design of motor safety
improvements to integration planning, and preserve every applicable motor safety prerequisite. This
supersedes the Revision 0 recommendation (OD-02) to design or implement additional motor safety
circuitry within the EBR. A PCB RevB is **not** required to close this documentation activity.

**Binding prerequisites carried into integration planning.** Neither DD-01 nor the approval of this
document authorizes bypassing any of them.

| Activity | Required disposition | Source |
|---|---|---|
| Independent motor-power isolation method | Establish a suitable method **before applicable powered motor commissioning** (J5/J6 are not that method, §19.2) | DD-01 |
| Defined safe startup/reset behaviour | Establish **before applicable powered motor operation** | DD-01 |
| Motor direction and encoder sign verification | Establish **before closed-loop motor operation** | DD-01; VO-06 |
| Power protection suitability: main fuse DC voltage rating, DC interrupting capability and time-current characteristic; fuse-holder rating; coordination with conductors and downstream components | Establish **before any battery-powered test that relies on this arrangement, including bench tests**: a battery-powered bench test exposes the same battery fault energy as normal operation | HRF-02; VO-14 |
| Other distribution components: master switch (DC rating at 12.6 V, breaking behaviour), terminal strips, conductors, L298N | Establish **before tests that rely on those components** | HRF-02; VO-15, VO-09 |
| Sensor Nano unpowered-input and partial-power behaviour | Evaluate **before integrated battery-powered tests that expose those conditions**; a justified safe sequencing or protection arrangement **before relying on the circuit** in those conditions | HRF-05; VO-24 |
| Qualified emergency motor stopping capability | Establish **before unrestricted autonomous operation** | DD-01 |

Bench testing with an appropriately protected, current-limited laboratory supply instead of the
battery may be considered during integration planning as a separately authorized activity. It is
**not** authorized by this document. The owner-reported 250 VDC fuse rating does not establish
adequate DC breaking capacity, and the advertised 120C discharge rating does not establish the
prospective short-circuit current (§6.2, §6.8).

Reasonable future options, recorded without selection: a switched or relay/MOSFET-controlled motor
branch upstream of J5; defined inactive input states (pull-downs on IN1–IN4, or ENA/ENB driven from
spare Nano pins with pull-downs); a firmware-independent emergency-stop path acting on motor power or
enables; branch fuses and a fuse with a documented DC interrupting rating; Sensor Nano input
protection or power sequencing. The specific implementation is selected during integration planning,
informed by the completed hardware and software designs.

### 19.5 Existing versus future safety functions

**Figure 19 — Existing (installed) and future (not installed) electrical safety functions.** Solid
nodes are installed hardware; dashed nodes are potential future functions and are **not installed**.

```mermaid
flowchart LR
  subgraph EXIST["Existing, as built"]
    FUSE["Main fuse 12 A<br/>overcurrent only"]
    MS["Master switch<br/>removes ALL power<br/>not a qualified e-stop"]
    MPA["Motor branch: #3.11/#3.12 to J5<br/>no switch, no fuse"]
    ENJ["ENA / ENB hard-jumpered"]
    RST["IN1-IN4 undriven during reset<br/>startup states UNDEFINED"]
    WD["RevB 500 ms auto-stop<br/>software only"]
  end
  subgraph FUT["Potential future, NOT installed"]
    ISO["Independent motor isolation"]
    DEF["Defined inactive input states"]
    ES["Qualified emergency motor stop"]
    BF["Branch fuses"]
  end
  FUSE --> MS --> MPA
  MPA -.-> ISO
  RST -.-> DEF
  ENJ -.-> DEF
  WD -.-> ES
  FUSE -.-> BF
  style ISO stroke-dasharray: 5 5
  style DEF stroke-dasharray: 5 5
  style ES stroke-dasharray: 5 5
  style BF stroke-dasharray: 5 5
```

| Function | Existing | Future (not selected, not installed) |
|---|---|---|
| Overcurrent protection | 12 A main fuse (ratings partly unknown) | Documented main fuse; branch fuses |
| Main power switching | Master switch (positive conductor, all loads; not a qualified e-stop) | — |
| Motor power arrangement | Unswitched, unfused branch from Block #3 to J5 | Independent motor isolation |
| Bridge enables | ENA/ENB hard-jumpered | Firmware-independent or controlled enables |
| Startup / reset input states | Undefined (no pull-downs) | Defined inactive states |
| Motor stopping | Firmware-commanded stop and RevB 500 ms auto-stop (software only) | Qualified independent emergency motor stop |

---

## 20. Configuration and calibration parameters

The calibration architecture is **Option C+** ([`tools/calibration/README.md`](../../tools/calibration/README.md)):
`temporary_override > accepted_calibration > nominal`, each parameter with a single nominal owner. The
in-file calibration slots in `geometry.yaml` are retained and **must remain `null`**. **No accepted
calibration exists, and this document populates none.** Candidate values are evidence for a future
acceptance procedure; they are **not** propagated into operational configuration.

Parameter categories, kept distinct:

1. **Protected nominal CAD geometry** — wheel radius 0.034 m, wheel separation 0.310 m (verified in
   `geometry.yaml`; unchanged).
2. **Fixed electrical design parameters** — e.g. PCB nets, firmware baud rates, PID frame, divider
   topology.
3. **Accepted, experimentally verified calibration values** — none exist.
4. **Temporary local experimental overrides** — outside Git, must expire; none recorded.
5. **General software tuning parameters** — e.g. Nav2 limits, PID gains, thresholds.

**Figure 20 — Calibration precedence (Option C+).**

```mermaid
flowchart LR
  OV["temporary_override<br/>outside Git, must expire"] -->|"highest"| EFF["Effective value<br/>runtime integration deferred"]
  AC["accepted_calibration<br/>none accepted yet"] --> EFF
  NOM["nominal<br/>single owner file"] -->|"lowest"| EFF
  GEO["geometry.yaml calibration slots"] -.->|"must stay null"| X["not used"]
```

| ID | Parameter | Category | Nominal owner (file / key) | Nominal | Candidate evidence (not accepted) | Status |
|---|---|---|---|---|---|---|
| CP-01 | Wheel radius | 1 | `geometry.yaml` | 0.034 m | — | As-designed |
| CP-02 | Wheel separation | 1 | `geometry.yaml` (copy in `base_driver.yaml` 0.31) | 0.310 m | — (`base_bridge.py` code default 0.298 is superseded) | As-designed; DX-07 |
| CP-03 | Encoder counts per wheel revolution | 3 (to be established) | `base_driver.yaml` `encoder_ticks_per_rev` | 2000.0 — **historical empirical V1 value** | ≈ 1970 hand-turn hint (count basis unrecorded) | As-configured; V2 recharacterization required (DX-08, VO-07) |
| CP-04 | Battery divider ratio (Sensor Nano path) | 3 | `sensor_bench.yaml` `divider_ratio`; also `base_driver.yaml` `battery_divider_ratio` (invalid Motor Nano path) | 6.0 | 5.7012 (measured resistances, #44) | As-configured; DX-05 |
| CP-05 | ADC reference voltage (Sensor Nano path) | 3 | `sensor_bench.yaml` `adc_reference_voltage`; code literal 5.0 in `base_bridge.py` | 5.0 V | ≈ 4.573 V inferred effective reference (bench host; rail measured ≈ 4.650 V; host-port dependent) | As-configured; DX-05 |
| CP-06 | IMU mounting orientation | 1 / 3 | `geometry.yaml` `imu_link` | rpy (0, 0, −π/2) | — (physical orientation unverified) | As-designed; DX-30 |
| CP-07 | Per-wheel motor and encoder signs | 5 | `base_driver.yaml` (4 signs) | all +1.0 | RevB negates the left encoder internally; direction with the corrected J4 harness **unverified** (§8.3) | As-configured |
| CP-08 | Host PID rate | 5 | `base_driver.yaml` `pid_rate_hz` | 30 Hz | Firmware frame 33 ms ⇒ 30.303 Hz (+1.01 % speed bias) | As-configured; DX-09 |
| CP-09 | Motor Nano serial port | 5 | `base_driver.yaml` | by-id CH340 path, 57600 | by-path needed (two CH340s on the Jetson) | As-configured; DX-14 |
| CP-10 | Lidar serial port | 5 | `lidar.yaml` | by-id CP2102 path, 115200 | — | As-configured |
| CP-11 | Battery cells / thresholds | 5 | `base_driver.yaml` | 3 cells; low 10.5 V; critical 9.9 V | Not approved discharge limits (§12.4) | As-configured |
| CP-12 | Battery analog pin | 5 | `base_driver.yaml` `battery_pin` | 0 (Motor Nano A0) | Motor Nano A0 is unconnected; path to be removed | As-configured; DX-04 |
| CP-13 | IMU use by the base | 5 | `base_driver.yaml` `use_imu` | false | — | As-configured |
| CP-14 | Thermal I²C | 2 | `perception.yaml` | bus 1, 0x33 | — | As-configured |
| CP-15 | Audio device selection | 5 | `audio.yaml` | substring `XVF3800`, 16 kHz, 2 channels | — | As-configured |
| CP-16 | Firmware constants (Motor Nano) | 2 | RevB source | 57600 baud; PID_RATE 30 (33 ms); AUTO_STOP 500 ms; MAX_PWM 255 | — | As-designed |
| CP-17 | Navigation limits | 5 | `nav2_params.yaml` | max_vel_x 0.3 m/s; max_vel_theta 1.0 rad/s | Outer wheel at both limits ≈ 0.455 m/s vs 0.463 m/s nominal at 130 rpm (§8.2) | As-configured |

Rows CP-01 to CP-06 are the calibration-capable parameters in `parameter_registry.yaml`. Prompt 1
findings retained: the host converts with an assumed 30.0 Hz while the firmware frame is ≈ 33 ms
(30.303 Hz); commands are quantized to integer counts per loop (1 cpl ≈ 3.24 mm/s at cpr 2000);
differential-drive conversion and motion limits depend on r, b and cpr; nominal physical geometry is
distinct from effective calibrated kinematic parameters; firmware and electrical safety limits are
independent of software limits. The favourable nominal 0.463 m/s does not show that production
motion limits are safe or achievable.

---

## 21. Verification evidence

| ID | Evidence | What it establishes | Date | Status | Reference |
|---|---|---|---|---|---|
| EV-01 | KiCad ERC / DRC on RevA (KiCad 10.0.5) | **ERC:** 0 errors, 0 warnings; the project ignores 4 checks (global label appearing once, four connection points joined, SPICE model issue, footprint not matching the footprint filters). **DRC:** 20 violations, all `silk_edge_clearance` warnings on the J1–J6 outline silkscreen at the board edge; 0 errors; 0 unconnected pads; 0 footprint (schematic-parity) errors; the project ignores 5 checks (no courtyard, track endpoint not centred on via, tuning-profile track geometries, footprint filter mismatch, footprint component type mismatch). Rule checks only: **not** electrical validation of the circuit or qualification of the assembled board | 2026-12-01 (T02/T10) | As-designed (rule-checked) | PCB README; corrective-actions evidence `T10_erc.rpt`, `T10_drc.rpt` (outside Git) |
| EV-02 | Netlist export (`kicad-cli` 10.0.5) used for §9 and §17 | Pin-level connectivity of RevA | 2026-12-01 | As-designed | This document |
| EV-03 | Fabrication archive equivalence and `SHA256SUMS` | Committed Gerbers equal the archive sent for fabrication | 2026-12 (T02) | As-fabricated | PCB README |
| EV-04 | Motor bench test, firmware `d3224f0` | Bridge-to-wheel assignment; encoder counts on both sides; directions **for the previous J4 wiring** | 2026-08-25 | **Historical** (previous wiring; pre-RevB) | Rev2 plan §5.1 (historical reference at `30073c4`; excerpt in `docs/historical_bench_testing/`) |
| EV-05 | Divider resistance and ADC reference characterization | R1 ≈ 46.73 kΩ, R2 ≈ 9.94 kΩ; 3.000 V applied → A0 0.528 V (0.5262 V calculated); Sensor Nano rail ≈ 4.650 V measured; effective ADC reference ≈ 4.573 V **inferred** from A0 voltages and counts; five UT-BAT-01 points, error ≈ +0.19 V (+1.7 %) | 2026-08 | Experimentally verified; raw data not in the repository | Issue #44 |
| EV-06 | UT-BAT-02 | SAFE-mode propagation from a battery reading (logic, not accuracy). Owner-reported PASS, ≈ 52.55 ms propagation latency; primary record not in the repository. Not measurement-accuracy evidence. The separate exact-threshold test UT-BAT-02B failed at 10.5000 V | 2026-08 | Owner-reported | Issue #44 |
| EV-07 | Sensor bench campaign | Sensor function (OAK-D, thermal, audio), not wiring | 2026-08-14 | Experimentally verified | `docs/historical_bench_testing/BillieBot_Sensor_Bench_Test_Results.md` |
| EV-08 | Owner-confirmed as-built description | Battery; three-block distribution; fuse; switch; branch wiring; host allocation; Sensor Nano rows and pins; harness mappings J3–J6; L298N jumper states; motor label; ReSpeaker and STEMMA QT connections | 2026-12 | **Owner-confirmed as-built** (not a continuity record) | Prompt 2B; RQ-01 to RQ-07 |
| EV-09 | Owner-reported Nano logic supply figures | Reported figures ≈ 4.573–4.8 V on previously tested Nano boards; of these, ≈ 4.650 V was directly measured (DMM) on the USB-powered Sensor Nano at the bench host, and 4.573 V is an inferred ADC conversion reference (EV-05), not a rail measurement. None is the installed Motor Nano rail under load | Before 2026-12 | Owner-reported | Prompt 2B §4.5 |
| EV-10 | Reference documentation review | L298 DS0218 Rev 5; Handson Technology MDU-1049 schematic; 52Pi EP-0225 wiki; Adafruit 6365 guide; Luxonis OAK-D Lite datasheet; NVIDIA DS-11105-001 and user guide; Arduino Nano V3.3 reference schematic; SEN0253 drawing | 2026-12-05 | Manufacturer data (not measurements) | §23 |
| EV-11 | Numerical derivations | Divider, quantization, bias, kinematics, power budget, jumper currents, voltage drops, endurance | 2026-12-05 | Analysis (recomputed by script) | Appendix C |
| EV-12 | RevB firmware on hardware | — | — | **Not performed** | firmware README |
| EV-13 | Harness and distribution continuity | — | — | **Not performed / not recorded** | VO-03 to VO-05 |
| EV-14 | `+5V_LOGIC` under load; distribution drops; currents | — | — | **Not performed** | VO-16, VO-19, VO-20 |
| EV-15 | IMU orientation | — | — | **Not performed** | VO-25 |
| EV-16 | Software regression at the baseline | Repository consistency, not hardware | 2026-12-01 | Verified (software); not rerun for this documentation-only revision | EBR-CA closeout |
| EV-17 | Owner approval of this document | Approval of the design description only (§1.1); not physical verification | 2026-12-05 | Approved (document) | PR #61 |

---

## 22. Discrepancies

Classification: **design info**, **as-built**, **design deficiency** (falls short of a requirement),
**future verification**, **software input**. "Closed" means the Revision 1 owner input resolved the
question; the classification is kept for traceability.

| ID | Discrepancy | Classification | Revision 1 disposition |
|---|---|---|---|
| DX-01 | J4 harness: KiCad vs owner-note mapping | as-built | **Closed.** Owner confirms the previous harness followed the erroneous legend and has been rewired to the KiCad copper (§9.5). Continuity VO-03; direction VO-06 |
| DX-02 | J4 silkscreen legend rows inverted vs pads | design deficiency | **Accepted** as a known artwork defect of RevA; correct in a future PCB revision; do not use the legend |
| DX-03 | Battery identity and size | as-built | Identity **closed** (OVONIC 3S 5000 mAh 120C, XT60). Dimension conflict CAD 187 × 46 × 26.25 vs Sheet 154 × 43 × 26 recorded for CAD review |
| DX-04 | Motor Nano A0 unconnected but read as battery voltage | software input | Sensor Nano is the sole authoritative path (owner); Motor Nano path to be removed in the software design |
| DX-05 | Nominal ratio 6.0 / reference 5.0 vs characterized 5.7012 / inferred 4.573 V: predicted ≈ +15.1 % over-read if nominal constants are used (hypothetical); measured historical error with bench constants ≈ +0.19 V (+1.7 %) | software input | Applies to the Sensor Nano path only (§12.3); calibration under Option C+ (VO-23) |
| DX-06 | R1 marked "50 kΩ" vs measured 46.73 kΩ | design info | Record only |
| DX-07 | `base_bridge.py` default `wheel_separation` 0.298 vs 0.310 | software input | Unchanged |
| DX-08 | Encoder cpr | future verification | 2000 is a historical V1 empirical value; motor SKU identified but gear ratio/PPR unresolved; V2 calibration VO-07 |
| DX-09 | Host 30 Hz vs firmware 30.303 Hz | software input | Unchanged |
| DX-10 | No IN pull-downs, EN hard-jumpered, no independent motor cutoff | design deficiency | **DD-01**: retained; prerequisites carried to integration planning (§19.4) |
| DX-11 | No fuse or reverse-polarity protection on the PCB; upstream protection | as-built | Upstream protection now documented: 12 A main fuse only, no branch fuse (§6.12); suitability VO-14/VO-15 |
| DX-12 | `+5V_LOGIC` margin vs L298 V<sub>SS</sub> 4.5 V minimum | future verification | Potential margin concern, not a demonstrated failure; architecture retained; VO-19 |
| DX-13 | L298N 5V-EN jumper state | as-built | **Closed**: removed (owner). Back-feed remains a hazard if fitted (SH-08) |
| DX-14 | Two CH340 Nanos with the same `by-id` name | software input | Now certain: both on the Jetson. Device naming VO-11 |
| DX-15 | Sensor Nano host | as-built | **Closed**: Jetson |
| DX-16 | Router on or off the robot | as-built | **Closed**: external, Wi-Fi only |
| DX-17 | `noir_cam_node` still configured; NoIR excluded | software input | Unchanged |
| DX-18 | Speaker amplifier referenced by `audio.yaml` | software input | Speaker and amplifier **excluded**; configuration residue is a software input |
| DX-19 | BMP388 datasheet in the archive; module carries BMP280 | design info | Record only |
| DX-20 | RevB writes D12/D13 HIGH (vestigial) | design info | Record only |
| DX-21 | V1 Pi branch fuse conflict | as-built | **Superseded**: V2 has no branch fuses |
| DX-22 | Multiple ground return paths | future verification | Documented as built (§6.11); retained; VO-22; improvements recorded only |
| DX-23 | Hardware records outside Git | design info | **Closed**: lean public repository policy retained; records stay outside Git (HR-12) |
| DX-24 | Jetson case size CAD vs Sheet | design info | Record for CAD review |
| DX-25 | Pi 5 / EP-0225 sizes CAD vs Sheet | design info | Record for CAD review |
| DX-26 | Installed items not in CAD | design info | Updated list in §3 and §4.4; for later authorized CAD review |
| DX-27 | JST-PH motor cables pin mapping unrecorded | future verification | VO-04 |
| DX-28 | Serial-port open resets the Motor Nano | software input | Unchanged; DD-01 startup-state prerequisite |
| DX-29 | Motor suppression capacitors fitted or not | future verification | VO-08 |
| DX-30 | IMU physical orientation vs CAD yaw | future verification | VO-25 |
| DX-31 | Jetson input range/polarity from official documentation | future verification | Official user guide reviewed: jack size and VBUS limits confirmed; range and polarity not stated there; VO-17 |
| DX-32 | Sensor Nano adapter identity: owner "Nano V3.0 Screw Controller Terminal Adapter" vs Sheet "PTSolns NTEA-SM" | design info | Identity unverified; electrically a pass-through; non-blocking |
| DX-33 | Jetson antennas (≈ 170 mm) not in CAD; clearance to the lidar scan plane (z = 0.218 m) and plates unverified | design info | Recorded for CAD review (VO-28) |
| DX-34 | `firmware/README.md` and RevB README stated "as-designed polarity: left forward = J1.6 +, right forward = J2.1 +" and that the pin map agrees with the silkscreen; the historical evidence (previous wiring) indicates the opposite polarity at the motor, and the J4 legend is erroneous | design info | **Corrected in this PR** (documentation only; §8.3) |
| DX-35 | Master switch supplier rating 12 VDC vs 12.6 V full pack | future verification | VO-15 |
| DX-36 | 12 A main fuse vs 18 AWG conductors downstream; no branch fuses | design deficiency (potential) | Coordination not established; first jumper ≈ 9.0–11.0 A in the S7 combined stress scenario; VO-14, VO-15; improvements recorded only |
| DX-37 | `base_bridge.py` synthesizes `cell_voltage` by dividing pack voltage by 3 | software input | Cells are not observable (§12.1) |
| DX-38 | J5 conductors both black | design info | Polarity by connector pin; identification is a future harness improvement |

---

## 23. References

**Repository (at `284df1e` unless stated)**

- [`hardware/electrical/motor_interconnect_pcb/RevA/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md) — KiCad source, fabrication data, README
- [`firmware/README.md`](../../firmware/README.md) — compatibility matrix, physical checks, Motor power isolation rule (J4 notes revised in this PR)
- [`firmware/motor_nano/RevB/`](../../firmware/motor_nano/RevB/README.md) — Motor Nano firmware RevB
- [`firmware/sensor_nano/`](../../firmware/sensor_nano/README.md) — Sensor Nano firmware and wiring notes
- [`hardware/geometry/`](../../hardware/geometry/README.md) — approved CAD-to-ROS geometry, component list, mass properties
- `billiebot_ws/src/billiebot_description/config/geometry.yaml` — protected geometry (read only)
- `billiebot_ws/src/billiebot_base/config/base_driver.yaml`; `billiebot_ws/src/billiebot_base/billiebot_base/base_bridge.py`
- `billiebot_ws/src/billiebot_bringup/config/lidar.yaml`, `cyclonedds.xml`, `nav2_params.yaml`; launch files `jetson.launch.py`, `pi.launch.py`
- `billiebot_ws/src/billiebot_perception/config/perception.yaml`; `billiebot_ws/src/billiebot_audio/config/audio.yaml`
- `billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml`
- [`tools/calibration/README.md`](../../tools/calibration/README.md) — Option C+ calibration layers
- [`tools/deployment/README.md`](../../tools/deployment/README.md), [`tools/deployment/profiles.yaml`](../../tools/deployment/profiles.yaml)
- [`tools/kinematics/README.md`](../../tools/kinematics/README.md) — differential-drive arithmetic
- Historical reference: [`BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`](https://github.com/sean-mackenzie/billie-bot-claude/blob/30073c499be9de9e97968353f82c0afc49ae8648/BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md), originally located at the repository root, at repository commit `30073c4` — §5.1 historical bench evidence; F-, OD-, BLK- items. Superseded by the approved V2 designs and the future V2 Integration and Commissioning Plan (#63); §5.1 is excerpted verbatim in [`docs/historical_bench_testing/`](../historical_bench_testing/README.md)
- Historical reference: [`BillieBot_System_Design.md`](https://github.com/sean-mackenzie/billie-bot-claude/blob/30073c499be9de9e97968353f82c0afc49ae8648/docs/md/BillieBot_System_Design.md), originally located at `docs/md/BillieBot_System_Design.md`, at repository commit `30073c4` — V1 design (Historical). Superseded by this design and the V2 System and Software Design
- [`docs/historical_bench_testing/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md`](../historical_bench_testing/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md); [`docs/historical_bench_testing/BillieBot_Sensor_Bench_Test_Results.md`](../historical_bench_testing/BillieBot_Sensor_Bench_Test_Results.md) (relocated unchanged from `docs/md/` in EBR Prompt 5)
- GitHub issues #43, #44, #53 (read only; not modified)

**Owner records (outside Git; not imported)**

- Owner-confirmed as-built description and questionnaire answers (Prompt 2B, 2026-12)
- Motor-PCB design BOM notes; Molex cable drawings (2014400088 and the J5/J6 cable drawings); Pololu #5644 and AndyMark am-2993 product data
- Motor label photograph; Sensor Nano board images; owner parameter spreadsheet (2026-11-27)
- V1 PDFs and interim CAD renders (Historical)

**Manufacturer documentation**

- STMicroelectronics, *L298 Dual Full-Bridge Driver*, DS0218 Rev 5
- Handson Technology, *L298N Dual H-Bridge Motor Driver* (MDU-1049) datasheet and schematic — https://www.handsontec.com/dataspecs/L298N%20Motor%20Driver.pdf
- Arduino, Nano V3.3 reference schematic; Microchip, *ATmega328P* datasheet
- Littelfuse, RXEF series PTC (RXEF050)
- DFRobot SEN0253 electrical drawing V1.0; Bosch BNO055 and BMP280 datasheets
- NVIDIA, *Jetson Orin Nano Series Modules* DS-11105-001 v1.7; *Jetson Orin Nano Developer Kit User Guide*; carrier specification SP-11324-001 (input range reported in NVIDIA developer-forum answers: [forum thread](https://forums.developer.nvidia.com/t/jetson-orin-nano-input-voltage/298625); to be confirmed)
- 52Pi / GeeekPi EP-0225 product wiki; Raspberry Pi 5 documentation
- Adafruit product 6365 (Raspberry Pi STEMMA QT breakout) — https://www.adafruit.com/product/6365 and learn guide; Adafruit MLX90640 breakout (product 4407)
- Slamtec RPLidar A1M8 datasheet; Luxonis OAK-D Lite datasheet
- Seeed ReSpeaker XVF3800 documentation
- Molex Micro-Fit 3.0 product data (43045, 43650, 214750 series)
- NFPA 70, Table 400.5(A)(1) (flexible-cord ampacity; reference only)

---

## 24. Hardware facts the software design must accommodate

Inputs to the V2 system/software design (Prompt 3), which is **not** developed here.

| ID | Fact | Source | Software consequence |
|---|---|---|---|
| HF-01 | **RevB** is the applicable Motor Nano firmware family for PCB RevA; the committed RevB source (HEAD, including `3292ff0`) runs ROSArduinoBridge at 57600 baud. The historically tested configuration was firmware `d3224f0` with the previous J4 harness (§8.3). **The build actually installed on the Motor Nano is unrecorded and unverified** (VO-01). RevB's generic pin commands (`c`, `w`, `x`) can drive any pin, including IN1–IN4 | RevB source; §8.3 | Do not assume an installed build; firmware identity is established before use. Restrict generic pin commands in the host |
| HF-02 | PID frame 33 ms (30.303 Hz); `m` takes integer counts per frame; auto-stop 500 ms; `MAX_PWM` 255 | RevB source | Host rate parameter (DX-09); keep-alive < 500 ms; cpl quantization |
| HF-03 | Bridge A = left, bridge B = right (PCB labels; wheel identity not yet physically verified). Firmware names such as `LEFT_MOTOR_FORWARD` are symbolic; **the physical direction they produce with the corrected J4 harness is unverified**; the historical evidence predicts RevB "forward" turns both wheels backward if nothing else changed | §8.3, §9.5 | No sign parameter is changed until VO-06; closed-loop use blocked until then |
| HF-04 | Speed 0 = brake (EN high, inputs equal), not coast | L298; RevB | Stop behaviour |
| HF-05 | Encoder cpr 2000 is a historical V1 value; V2 value to be calibrated | §8.2 | Calibration parameter under Option C+ |
| HF-06 | Opening the Motor Nano serial port resets it (≈ 1–2 s); inputs undriven meanwhile | CH340 Nano; KiCad | Open once and keep open; never with VMOT applied before RevB runs |
| HF-07 | Both Nanos are on the **Jetson** and both use CH340 USB-serial interfaces. If they expose identical USB identification strings (CH340 interfaces commonly report no unique serial number), their `/dev/serial/by-id` names can **collide**. This is a **potential** collision inferred from the interface type and the existing configuration; it has **not** been confirmed on the installed Jetson | Owner; BLK-09; `base_driver.yaml` | Deterministic device identification and a verified device-to-role association (Motor Nano vs Sensor Nano) are software-design requirements (VO-11) |
| HF-08 | Motor Nano A0 is unconnected | KiCad; owner | Remove the Motor Nano battery path |
| HF-09 | The Sensor Nano is the sole authoritative battery measurement; the `B` record is a raw averaged count, referenced to AVcc | §12 | Single production publisher on the Jetson; ratio and reference as calibration parameters |
| HF-10 | Nominal constants would over-read the pack by a predicted ≈ 15.1 % on the Sensor Nano path (hypothetical, not measured); the measured historical error with bench constants was ≈ +0.19 V (+1.7 %); thresholds not approved | §12.3–12.4 | Thresholds set from validated measurement |
| HF-10a | Battery-measurement faults differ in detectability (§12.5): missing records, CRC/framing errors, stale data, out-of-range counts and physically implausible values are detectable; some inconsistencies are partly detectable; a floating A0 (midpoint open), AVcc drift, ground offsets and partial-power operation can produce **plausible** readings that software cannot reliably detect | §12.5 | Implement the detectable checks; **do not specify guaranteed detection of all electrical measurement faults** with the existing hardware; any need for further diagnostics is a hardware input to integration planning |
| HF-10b | The divider is energized whenever `VBAT_SW` is on, independent of the Sensor Nano's USB power; start-up, shutdown, USB loss or port power cycling can leave A0 driven while the Nano is unpowered (§12.5) | §12.5; SH-13 | Power sequencing is an integration input; readings during partial-power conditions are invalid |
| HF-11 | Pack voltage only; cells not observable | §12.1 | Do not publish synthesized per-cell voltages as measurements (DX-37) |
| HF-12 | Sensor Nano records `I` 50 Hz, `M` 10 Hz, `B` 5 Hz, `P` 2 Hz, `S` 1 Hz, 115200, CRC framing | `sensor_nano.ino` | Production integration on the Jetson |
| HF-13 | BNO055 NDOF, default axis map; CAD yaw −π/2; orientation unverified | §13 | IMU use waits for VO-25 |
| HF-14 | OAK-D Lite on Jetson USB 3, ≤ 1.5 A; Jetson Type-A stack VBUS limit 3 A | Datasheets | USB brown-out can reset the Motor Nano |
| HF-15 | MLX90640 on Pi I²C bus 1 at 0x33 via STEMMA QT 6365 | Owner; `perception.yaml` | — |
| HF-16 | XVF3800 direct on Pi USB; no speaker or amplifier in V2 | Owner | Remove audio-output assumptions |
| HF-17 | NoIR camera excluded | Owner | Remove or disable `noir_cam_node` |
| HF-18 | Motor power can be absent (master switch open, J5 or J6 disconnected while de-energized, L298N fault) while the Nanos and encoders are powered from USB. **There is no motor-power-present feedback signal** in the as-built hardware. A transmitted or acknowledged motor command therefore does **not** show that motion occurred | §19 | Distinguish command acceptance, command execution, motion authorization, motor-power availability, measured wheel motion (encoder counts) and fault/inhibited states; never treat an accepted command as evidence of motion. Any additional feedback (for example a VMOT sense) is a design input, not an existing capability |
| HF-19 | `VBAT_SW` is unregulated: 12.6 V full, 11.1 V nominal; the allowable lower operating limit is not yet established (9.0 V is only an analysis point). The **Jetson carrier** input range (reportedly 9–20 V) and polarity are not confirmed from official NVIDIA documentation; the **GeeekPi** input range is 9–24 V per the manufacturer wiki for EP-0225, with the exact model to be confirmed | §6.2, §6.8 | The warning/shutdown policy must keep **both** converter inputs above their confirmed minimums, allowing for distribution drop, battery sag, load transients and measurement uncertainty; no threshold is set from an unverified converter minimum (VO-17, VO-18) |
| HF-20 | Existing stopping means: firmware-commanded stop and the RevB 500 ms watchdog (software); master switch (removes all power, computers included; not a qualified emergency stop); main fuse (overcurrent only). Not provided: independent motor-power isolation, defined startup/reset states, a qualified independent emergency stop | §19.2 | Software stop is the only motor-specific stop until the DD-01 prerequisites are met; the software design must not represent the master switch as an emergency stop |
| HF-21 | Nominal 130 rpm ⇒ 0.463 m/s; Nav2 limits use ≈ 98 % of it on the outer wheel at combined limits | §8.2 | Motion limits are parameter-dependent and must be validated |
| HF-22 | Bus energized with the Sensor Nano unpowered is a possible state (Jetson off, switch on) | §12.5 | See HF-10b |

---

## 25. Internal consistency review

### 25.1 Connectivity and topology

| Check | Result |
|---|---|
| Terminal-block numbering identical in §6.3, Figure E1, §17.5 and §18 | **Pass** |
| Positive and ground paths match the owner description; fuse between `#1.1B` and `#2.1A`; switch between `#2.1B` and `#2.3B`; ground bypasses both | **Pass** |
| Block #3 jumper chains (odd: 1→3→5→7→9→11; even: 2→4→6→8→10→12) and side-A assignments | **Pass** |
| `VBAT_SW` never described as a regulated 12 V rail; `+12V` used only as the PCB net | **Pass** |
| Jetson supplied directly from `VBAT_SW`; Pi through the GeeekPi; both Nanos on the Jetson; MLX90640 via the 6365; ReSpeaker on the Pi; router external | **Pass** (Figures 1, 3, 4, 6, 14–16; §7; §17) |
| J4 corrected mapping follows KiCad copper; J5 conductors both black 18 AWG; L298N jumpers ENA/ENB installed, 5V_Enable removed | **Pass** (§8.4, §9.5, §17, §18, Figure S3) |
| Motor Nano A0 unconnected; Sensor Nano A0 on divider row 3 | **Pass** |
| Perfboard ground topology (row 2 ↔ row 4, row 2 ↔ row 5, no direct row 4 ↔ row 5) and IMU wiring | **Pass** (§11.2, Figure E2, Figure 13, §17.6) |
| RevB pin map vs KiCad netlist | **Consistent** (D3/D9/D10/D11 → IN1–IN4; A4/A5 → `ENC_L_*`; D6/D7 → `ENC_R_*`) |
| KiCad netlist vs PCB silkscreen: J7/J8 pin names, J3 pin 1, J5, J6, test-point labels | **Consistent** |
| KiCad netlist vs J4 legend | **Inconsistent** — known artwork defect (DX-02) |
| Every RevA net and connected pin present in §17 | **Yes** (§17.8) |

### 25.2 Numerical (recomputed, Appendix C)

| Check | Result |
|---|---|
| E = 11.1 × 5 = 55.5 Wh; 5 Ah × 120 = 600 A (advertised) | **Pass** |
| k = 5.7012; R<sub>TH</sub> 8.197 kΩ; 1.947 V at 11.1 V; 2.210 V at 12.6 V; 222 µA; 2.31 / 0.49 / 2.80 mW | **Pass** |
| V<sub>LSB</sub> 4.466 mV; 25.46 mV battery-referred | **Pass** |
| Hypothetical nominal-configuration bias 1.1507 (1024) / 1.1518 (1023); 10.5 → 9.125 / 9.116 V; 9.9 → 8.604 / 8.595 V | **Pass** |
| v = 2π × 0.034 × 130 / 60 = 0.4629 m/s; 1 cpl = 3.237 mm/s; 143.0 counts/frame; 4333 counts/s | **Pass** |
| Power scenarios, branch currents and cumulative jumper currents (Tables 6-2, 6-3) sum consistently | **Pass**; withdrawn Rev 0 "70–80 W" |
| Endurance 44.4 Wh / P | **Pass** |
| F1 current excludes the Motor Nano's own consumption: 67–79 mA, 33–92 mV, `+5V_LOGIC` ≈ 4.56–4.77 V illustrative from the reported 4.650–4.8 V rails, 4.48 V only under a conditional 4.573 V assumption (§6.10, §9.7, §17, Appendix C; corrected in Revision 2) | **Pass** |
| S7 = (47.0 + 14.9) / V + 4.1: 9.01 / 9.68 / 10.98 A and 113.6 / 107.4 / 98.8 W at 12.6 / 11.1 / 9.0 V; jumper currents and drops consistent (Tables 6-2, 6-3, §6.8) | **Pass** |
| 1.1 V reference: k<sub>min</sub> = 12.6 / 1.0 = 12.6; existing divider full scale 5.7–6.8 V | **Pass** |
| Stored energy ½ × 690 µF × 12.6² ≈ 55 mJ | **Pass** |

### 25.3 Configuration and safety

| Check | Result |
|---|---|
| No operational configuration, firmware source, ROS node or PCB file changed | **Pass** (documentation only) |
| No calibration populated; `geometry.yaml` slots untouched; candidate values not propagated | **Pass** |
| Motor power isolation rule preserved; RevA warning preserved | **Pass** (§19.1) |
| DD-01 prerequisites stated; future functions not drawn as installed | **Pass** (§19.4, Figure 19) |
| No instruction or figure permits mating or unmating an energized connector, or presents J5/J6 or the master switch as an emergency stop | **Pass** (§19.1–§19.3, Figure 18, E1 note 6, `firmware/README.md`) |
| Protection prerequisites apply to battery-powered bench tests; Sensor Nano partial-power evaluation precedes integrated battery-powered tests | **Pass** (§19.4, VO-14, VO-24) |
| 9.0 V presented only as an analysis point | **Pass** (§6.2 and every 9.0 V table) |
| Inventory identifiers in §4.2 match §3 | **Pass** |
| Owner-confirmed information not presented as experimental verification | **Pass** (§1.3 status; Appendix A) |

---

## 26. Disposition of the Revision 0 findings and review actions

### 26.1 The seven major findings

| Finding | Owner-approved disposition | Where |
|---|---|---|
| DX-01/DX-02 J4 legend vs copper | Legend is a known artwork defect; copper authoritative; harness corrected; previous tests Historical; direction re-verification before `m` | §8.3, §9.5, Figure S3 |
| DX-04/DX-05 Battery measurement | Sensor Nano sole authoritative path; divider retained; Motor Nano path invalid; the predicted +15.1 % nominal-constant bias (hypothetical) belongs to the Sensor Nano path | §12 |
| Power distribution | Owner-confirmed three-block topology integrated and retained | §6, Figure E1 |
| Independent motor cutoff | DD-01: deferred to integration planning with binding prerequisites | §19.4 |
| DX-12 `+5V_LOGIC` margin | Potential concern, not a demonstrated failure; architecture retained; verification carried | §6.10 |
| DX-08 Motor identification | JGA25-371 DC12V130RPM, SKU-GS20179-04; no invented specifications; 2000 cpr historical; 0.463 m/s nominal | §8.2 |
| DX-22 Ground returns | As-built ground topology documented with consequences; no measurement claimed; improvements recorded only | §6.11 |

### 26.2 Independent review actions

| Action | Disposition in Revision 1 |
|---|---|
| HR-01 | Power budget rebuilt per branch without double counting; scenarios S1–S6; cumulative bus-jumper currents (§6.6, §6.7) |
| HR-02 | 600 A stated as advertised capability, not fault current; fuse assessed; breaking capacity and coordination unknown (§6.2, §6.8) |
| HR-03 | 2 A per bridge stated as an absolute maximum; thermal modelling deferred; current/dissipation/temperature verification retained (§8.4, VO-09) |
| HR-04 | Nano USB input circuits qualified as clone-dependent and unverified; back-feed treated as a hazard, not a fact (§6.10, §6.12, SH-08) |
| HR-05 | No claim that injection current is safe; unpowered-ADC condition analysed (§12.5, SH-13) |
| HR-06 | 1.1 V reference discussion corrected: existing divider exceeds it; redesign needed; not approved (§12.5) |
| HR-07 | Isolation, startup/reset states, emergency stopping and overcurrent protection distinguished; DD-01 applied (§19.2, §19.4) |
| HR-08 | Complete 30-pin Sensor Nano table (§11.3) |
| HR-09 | Conventional Sensor Nano schematic (Figure E2) |
| HR-10 | Connectivity completed for the confirmed architecture (§17, 95 rows); out-of-scope hardware removed |
| HR-11 | Inferred or unverified statements corrected; owner-confirmed information applied with its status (§1.3) |
| HR-12 | Record-import questions removed; lean, public repository policy retained (OQ-35 closed) |

### 26.3 Final review actions

| Action | Disposition |
|---|---|
| HRF-01 | Connector handling only de-energized; stored energy and back-feed paths; J5/J6 and master switch not emergency stops; Figure 18 revised; independent isolation required before powered motor commissioning (§19.1–§19.4; firmware README) |
| HRF-02 | Protection suitability required before any battery-powered test relying on it, including bench tests; verification scope defined (§6.8, §19.4, VO-14, VO-15) |
| HRF-03 | F1 current excludes the Motor Nano's own consumption (§6.10, Appendix C) |
| HRF-04 | Combined stress scenario S7; lamp current distinguished from the first-jumper current (§6.6–§6.8, Appendix C) |
| HRF-05 | Sensor Nano partial-power behaviour as a pre-test consideration; fault-detection limits (§12.5, §19.4, §24, VO-24) |
| HRF-06 | Inventory IDs (§4.2), voltage analysis points (§6.2), ERC/DRC qualification (§9.1, EV-01), internal-reference sizing (§12.5), HF-01/07/18/19/20 (§24), firmware README direction language |

---

## Appendix A — Verification obligations and questionnaire disposition

### A.1 Remaining verification and characterization obligations

These are **not owner design questions**. They are physical verification, characterization or
documentation activities for later, separately authorized work (commissioning, integration
planning, CAD review). "Owner-established" means the owner has described the item; it is **not**
equivalent to "experimentally verified". No item here authorizes energizing hardware, and none is
closed by the approval of this document.

| ID | Obligation | Owner-established | Experimentally verified | Needed before |
|---|---|---|---|---|
| VO-01 | Identify the firmware build installed on the Motor Nano (RevB from a recorded commit); the committed source and the historically tested `d3224f0` do not establish it | No (unrecorded) | No | Any powered motor test |
| VO-02 | Motor Nano seating in J7/J8 (USB toward "USB ^ JETSON", no offset) | Yes (installed on RevA) | No | First power-up of the stack |
| VO-03 | PCB assembly inspection and continuity of H-J3, H-J4 (corrected), H-J5, H-J6 | Yes (mappings) | No | Powered motor tests |
| VO-04 | H-J1/H-J2 pin-*n*-to-pin-*n* mapping (encoder VCC/GND polarity) | No | No | Powered motor tests |
| VO-05 | Distribution wiring continuity, terminal tightness and routing (Blocks #1–#3, fuse, switch) | Yes (topology) | No | Integrated power-up |
| VO-06 | Wheel identity, physical motor direction for each command sign, encoder identity, encoder count sign and negative-feedback behaviour with the corrected J4 harness | No | No (previous tests Historical) | **Any closed-loop `m` command** |
| VO-07 | V2 encoder counts per wheel revolution (Option C+ acceptance) | No (2000 historical V1) | No | Odometry use |
| VO-08 | Presence of motor suppression capacitors | No | No | Noise assessment |
| VO-09 | Motor current (running, start, stall), L298N voltage drop and module temperature | No | No | Sustained motor operation |
| VO-10 | Equivalence of the installed L298N module to the MDU-1049 reference (input pull-downs, jumpers, diodes) and jumper inspection | Partly (identity, jumpers) | No | Startup-state assessment |
| VO-11 | USB port allocation on the Jetson; whether the two CH340 Nanos expose identical identification strings; deterministic device identification and device-to-role association | Partly (host) | No | Software integration |
| VO-12 | OAK-D Lite USB cable and power suitability on the Jetson port | No | No | Perception integration |
| VO-13 | Motor data for SKU-GS20179-04: gear ratio, encoder PPR and output type, rated and stall current | Partly (label) | No | Motor-current limits, encoder pull-ups |
| VO-14 | Main fuse identity and documentation: DC voltage rating, **DC interrupting capability** against the battery's prospective short-circuit current (not established by the 250 VDC rating or the 120C advertisement), time-current characteristic, fuse-holder rating, and coordination with the conductors and downstream components | Partly (12 A, 250 VDC reported) | No | **Any battery-powered test that relies on this protection, including bench tests** |
| VO-15 | Suitability of the master switch (DC rating at 12.6 V, breaking behaviour), terminal strips and distribution conductors, including the 18 AWG jumpers at the S4/S7 currents | Partly (gauges) | No | Tests that rely on those components |
| VO-16 | Distribution voltage drops under load, including contact and terminal resistances | No | No | Integration |
| VO-17 | Jetson carrier input range and barrel polarity from official NVIDIA documentation; Jetson input voltage under load | Partly | No | Battery warning/shutdown policy |
| VO-18 | GeeekPi exact model, input range and output capability, USB-PD behaviour with the Pi 5; GeeekPi input voltage under load | Partly | No | Battery warning/shutdown policy; Pi peripheral power budget |
| VO-19 | `+5V_LOGIC` voltage at TP2 under representative conditions (illustrative estimate ≈ 4.56–4.77 V; F1 carries only the downstream loads) | No (≈ 4.650 V measured on the bench-host Sensor Nano and up to 4.8 V reported on other boards; 4.573 V is an inferred ADC reference, not a supply measurement) | No | Powered motor operation |
| VO-20 | Battery-side power consumption per scenario | No | No | Endurance estimate |
| VO-21 | Battery endurance | No | No | Mission planning |
| VO-22 | Ground-return currents and ground offsets (USB, perfboard) | Yes (topology) | No | Battery-measurement acceptance |
| VO-23 | Sensor Nano ADC reference on the Jetson port and divider calibration | Partly (#44 bench) | Partly (bench host) | Battery protection reliance |
| VO-24 | Sensor Nano unpowered-input and partial-power behaviour (start-up, shutdown, USB loss, disconnection, port power cycling) and a justified safe sequencing or protection arrangement | Yes (circuit) | No | **Integrated battery-powered tests that expose these conditions** (evaluation); relying on the circuit in those conditions (arrangement) |
| VO-25 | IMU physical orientation vs CAD `imu_link` | No | No | IMU use |
| VO-26 | Pi I²C bus 1 loading (MLX90640 board pull-ups) | Partly (6365) | No | Thermal integration |
| VO-27 | ReSpeaker variant (XIAO presence) | Partly (provisional) | No | Audio integration (non-blocking) |
| VO-28 | Sensor Nano stack location, unmodelled masses, antenna clearance (CAD review) | Partly | No | Authorized CAD review |
| VO-29 | DD-01 motor safety functions: a suitable independent motor-power isolation method (J5/J6 connectors are not one), defined startup/reset states, a qualified emergency stop | Decision (DD-01) | No | As tabulated in §19.4 |

### A.2 Revision 0 questionnaire disposition (reconciled with the actual Appendix A)

The identifiers below are the Revision 0 Appendix A identifiers. The owner's summary mapping
(OQ-03, 06, 07, 08, 10, 14, 23, 26, 27, 28, 30, 33, 34, 35) was checked against the actual question
subjects: **all match**; no identifier discrepancy was found. OQ-09 was never used.

| OQ | Subject | Disposition |
|---|---|---|
| OQ-01 | PCB identity | Answered (RQ-04): RevA, no added leads → VO-03 |
| OQ-02 | Motor Nano firmware | Unrecorded → VO-01 |
| OQ-03 | Sensor Nano host | Answered: Jetson |
| OQ-04 | Motor Nano seating | → VO-02 |
| OQ-05 | Battery | Answered (RQ-01) |
| OQ-06 | Power distribution | Answered (§6.3; RQ-06) → VO-05, VO-14, VO-15 |
| OQ-07 | Computer supplies | Answered: Jetson direct; GeeekPi → Pi; no accessory regulator |
| OQ-08 | Divider feed | Answered: `#3.7A`/`#3.8A` (downstream of fuse and switch) |
| OQ-10 | Battery authority | Decided: Sensor Nano |
| OQ-11 | Motor Nano extra wiring | Answered (RQ-04): none |
| OQ-12 | L298N identity and jumpers | Answered (RQ-03; jumpers) → VO-10 |
| OQ-13 | IN harness | Answered (RQ-05) → VO-03 |
| OQ-14 | OUT harness | Answered: corrected → VO-03, VO-06 |
| OQ-15 | Power harness | Answered (RQ-05) |
| OQ-16 | Motor variant | Answered (RQ-02) → VO-13 |
| OQ-17 | Motor cables | → VO-04 |
| OQ-18 | Bench count basis | 2000 is V1 empirical; ≈ 1970 remains a hint → VO-07 |
| OQ-19 | Suppression capacitors | → VO-08 |
| OQ-20 | J5/J6 cables | Answered: J5 both black 18 AWG to `#3.11A/#3.12A`; cut-end details not required |
| OQ-21 | Inspection records | None → VO-03 |
| OQ-22 | Wiring overview | → VO-05 |
| OQ-23 | Sensor Nano schematic | Answered (rows 1–5, Gravity cable) |
| OQ-24 | IMU orientation | → VO-25 |
| OQ-25 | Stack location | → VO-28 |
| OQ-26 | IMU ground jumper | Answered: row 5 → row 2 |
| OQ-27 | Router | Answered: external |
| OQ-28 | Speaker | Answered: excluded |
| OQ-29 | Microphone connection | Answered (RQ-07): direct → VO-27 |
| OQ-30 | Thermal wiring | Answered: Adafruit 6365 STEMMA QT |
| OQ-31 | USB port allocation | → VO-11 |
| OQ-32 | OAK-D cable | → VO-12 |
| OQ-33 | Motor-power cutoff | Resolved by DD-01 → VO-29 |
| OQ-34 | Defined input states | Resolved by DD-01 → VO-29 |
| OQ-35 | Hardware records in Git | Resolved: lean public repository policy (HR-12) |

**Consolidated follow-up answers:**

| ID | Owner response |
|---|---|
| RQ-01 | OVONIC 3S 5000 mAh 120C battery, XT60 |
| RQ-02 | Motor label JGA25-371 DC12V130RPM; SKU-GS20179-04 |
| RQ-03 | L298N Dual H-Bridge Motor Driver; Handson Technology reference documentation |
| RQ-04 | PCB RevA confirmed; no additional Motor Nano leads or jumpers |
| RQ-05 | J3, J5 and J6 mappings confirmed; J4 previously corrected; J5 conductors both black 18 AWG |
| RQ-06 | Fuse voltage rating reported as 250 VDC; other supplier characteristics unavailable; all bus jumpers 18 AWG |
| RQ-07 | ReSpeaker directly connected by USB; owner believes no XIAO ESP32S3 module is present; exact variant unverified |

**No material design-blocking owner question remains.**

---

## Appendix B — Figure index

| Figure | Title | Section | Format |
|---|---|---|---|
| 1 | System electrical architecture (installed V2) | §2 | Mermaid |
| 2 | Frame tree | §4.2 | Mermaid |
| 3 | Electrical domains | §5 | Mermaid |
| 4 | Power tree (as built) | §6.4 | Mermaid |
| 5 | Ground topology (as built) | §6.11 | Mermaid |
| 6 | Host-to-peripheral topology | §7.3 | Mermaid |
| 7 | Motor-drive signal chain | §8.1 | Mermaid |
| 8 | L298N interface (as built) | §8.4 | Mermaid |
| 9 | PCB RevA connector-level block diagram | §9.1 | Mermaid |
| 10 | J4 mapping: corrected and previous | §9.5 | Mermaid |
| 12 | Battery measurement paths | §12.1 | Mermaid |
| 13 | IMU wiring | §13.2 | Mermaid |
| 14 | Perception sensor attachment | §14.2 | Mermaid |
| 15 | Audio chain | §15 | Mermaid |
| 16 | Network | §16 | Mermaid |
| 17 | Motor-PCB harness set | §18.2 | Mermaid |
| 18 | Motor-power and input states | §19.3 | Mermaid (state diagram) |
| 19 | Existing versus future safety functions | §19.5 | Mermaid |
| 20 | Calibration precedence | §20 | Mermaid |
| E1 | As-built power distribution wiring diagram | §6.3 | SVG (drawn from the owner description) |
| E2 | Sensor Nano assembly electrical schematic | §11.2 | SVG (drawn from the owner description) |
| S1 | PCB RevA schematic (KiCad export) | §9.1 | SVG |
| S2 | PCB RevA top view (KiCad export) | §9.1 | SVG |
| S3 | J4: pads, erroneous legend, previous and corrected harness | §9.5 | SVG (from KiCad coordinates and the Molex drawing) |

Figure 11 (Revision 0 derived Sensor Nano diagram) is withdrawn and replaced by E2. S1 and S2 are
unchanged KiCad exports (`kicad-cli sch export svg --exclude-drawing-sheet --black-and-white`;
`kicad-cli pcb export svg --layers F.Cu,F.Silkscreen,Edge.Cuts --exclude-drawing-sheet
--fit-page-to-board --mode-single`, KiCad 10.0.5); the only edits are a white background and a
neutral `<title>`. E1, E2 and S3 are hand-built SVGs in [`figures/hardware_v2/`](figures/hardware_v2/).

---

## Appendix C — Derivations

All values recomputed for Revision 1 by script; Revision 2 relabels the battery-reference and `+5V_LOGIC` lines (ERR-HW-02, SRB-02) without changing the arithmetic, and adds the 4.650 V illustration. Planning assumptions are labelled.

**Battery.** E = 11.1 V × 5 Ah = 55.5 Wh. Advertised current equivalent = 5 Ah × 120 h⁻¹ = 600 A.

**Divider.** k = (46.73 + 9.94) / 9.94 = 5.70121. V<sub>A0</sub> = V<sub>BAT</sub> / k: 9.0 → 1.5786 V;
11.1 → 1.9470 V; 12.6 → 2.2101 V. R<sub>TH</sub> = 46.73 × 9.94 / 56.67 = 8.1965 kΩ.
I = V / 56.67 kΩ: 12.6 V → 222.3 µA; P<sub>R1</sub> = I²R1 = 2.310 mW; P<sub>R2</sub> = 0.491 mW;
total 2.801 mW. Ideal count = V<sub>A0</sub> × 1024 / 4.573 (inferred effective reference; ERR-HW-02).

**Quantization.** With the inferred effective reference, V<sub>LSB</sub> = 4.573 / 1024 = 4.4658 mV; × k = 25.46 mV. Host 1023 convention:
4.4702 mV per count.

**Hypothetical nominal-configuration bias (not a measured error).** g = 6.0 × 5.0 / (5.70121 × 4.573) = 1.15068; × 1024 / 1023 = 1.15180. Actual pack voltage at a
configured threshold T: T / g → 10.5 → 9.125 V (1023: 9.116 V); 9.9 → 8.604 V (8.595 V).

**Injection (by calculation; not evidence of safe operation).** Unpowered Nano: (2.210 − V<sub>f</sub>) / 8.197 kΩ
≈ 0.20–0.23 mA for an assumed V<sub>f</sub> = 0.3–0.6 V. Open R2 (illustrative, A0 taken at the 4.573 V inferred reference): (12.6 − 4.573 − 0.5) / 46.73 kΩ ≈
0.16 mA. **Internal reference (1.0 / 1.1 / 1.2 V min / typ / max):** maximum measurable battery voltage
with this divider = V<sub>ref</sub> × 5.70121 = 5.70 / 6.27 / 6.84 V. A redesigned divider needs
k ≥ 12.6 / 1.0 = 12.6 before headroom; at k = 12.6 one count is V<sub>ref</sub> / 1024 × 12.6 =
12.3–14.8 mV.

**Kinematics.** v = 2π r N / 60 = 2π × 0.034 × 130 / 60 = 0.4629 m/s. Firmware frame
f = 1000 / 33 = 30.303 Hz. 1 cpl = f / cpr × 2π r = 30.303 / 2000 × 0.21363 = 3.237 mm/s. Counts per
frame at 130 rpm = (130 / 60) × 2000 / 30.303 = 143.0. Edge rate = 130 / 60 × 2000 = 4333 counts/s.
Wheel rpm at 0.3 m/s = 84.3. Outer wheel at v<sub>x</sub> 0.3, ω<sub>z</sub> 1.0, b = 0.31: 0.3 + 0.155 =
0.455 m/s (98.3 % of 0.463).

**Power budget (assumptions as in Table 6-1).** Jetson branch input = (module + carrier + OAK-D + lidar
+ Motor Nano stack + Sensor Nano stack) / η<sub>J</sub>, η<sub>J</sub> = 0.90 (low envelope) / 0.85 (high).
GeeekPi branch input = (Pi + ReSpeaker + MLX90640/6365) / η<sub>G</sub>, η<sub>G</sub> = 0.92 / 0.85. Motor
branch current = I<sub>M</sub> (both motors) + L298 I<sub>S</sub>. Battery current
I = P<sub>J</sub>/V + P<sub>G</sub>/V + I<sub>motor</sub> + V/56.67 kΩ. Example S4 high, 9.0 V: P<sub>J</sub> =
39.9 / 0.85 = 46.9 W → 5.22 A; P<sub>G</sub> = 12.65 / 0.85 = 14.9 W → 1.65 A; I<sub>motor</sub> = 2.07 A;
total 8.94 A. **S7 combined stress:** I = (47.0 + 14.9) / V + 4.1: 12.6 V → 4.91 + 4.1 = 9.01 A,
P = 61.9 + 4.1 × 12.6 = 113.6 W; 11.1 V → 9.68 A, 107.4 W; 9.0 V → 10.98 A, 98.8 W (divider ≈ 0.2 mA
and lamp neglected).

**Cumulative jumpers.** I<sub>2→4</sub> = I<sub>J</sub> + I<sub>G</sub> + I<sub>D</sub> + I<sub>M</sub>;
I<sub>4→6</sub> = I<sub>G</sub> + I<sub>D</sub> + I<sub>M</sub>; I<sub>6→8</sub> = I<sub>D</sub> + I<sub>M</sub>;
I<sub>8→10</sub> = I<sub>10→12</sub> = I<sub>M</sub>. I<sub>battery</sub> = I<sub>fuse</sub> =
I<sub>2→4</sub> + I<sub>lamp</sub>. S7: I<sub>4→6</sub> = 14.9 / V + 4.1 = 5.28 / 5.44 / 5.76 A at
12.6 / 11.1 / 9.0 V.

**Voltage drop (wire only, assumed lengths).** Resistivity 14 AWG 8.29, 16 AWG 13.17, 18 AWG
20.95 mΩ/m. Main positive ≈ 8.9 mΩ (0.15 m 14 AWG + 0.30 m 16 AWG through the fuse + 0.45 m 14 AWG),
main ground ≈ 4.1 mΩ, each 30 mm jumper 0.63 mΩ, Jetson cable 3.2 mΩ per conductor, GeeekPi lead
2.1 mΩ, J5 lead 3.1 mΩ. PCB `+12V` trace 38 mm × 2.5 mm × 35 µm ≈ 7.5 mΩ. S4 at 9.0 V: ≈ 0.16 V to the
Jetson plug, ≈ 0.14 V to the GeeekPi plug, ≈ 0.15 V to J5. S7, 12.6 → 9.0 V: ≈ 0.153–0.191 V (Jetson), 0.141–0.171 V
(GeeekPi), 0.177–0.206 V (J5), plus 4.1 A × 7.5 mΩ ≈ 31 mV on the PCB trace.

**L298 dissipation.** P ≈ I × V<sub>drop,total</sub>: 1 A → 1.8–3.2 W per bridge; 2 A → ≤ 9.8 W per
bridge (4.9 V max). Quiescent V<sub>S</sub>: 0.070 A × 12.6 V = 0.88 W max.

**`+5V_LOGIC` (HRF-03).** F1 carries only the downstream loads: I<sub>F1</sub> = L298 I<sub>SS</sub>
24–36 mA + encoders 2 × 20 mA allowance + module LED (4.6 − 2.0) V / 1 kΩ ≈ 2.6 mA = 66.6–78.6 mA.
V<sub>F1</sub> = 66.6 mA × 0.50 Ω = 33 mV to 78.6 mA × 1.17 Ω = 92 mV. Illustrative `+5V_LOGIC`
(not a measured or established bound; SRB-02): from the measured historical 4.650 V rail,
4.650 − 0.092 = 4.56 V to 4.650 − 0.033 = 4.62 V; from the reported 4.8 V, 4.71 V to 4.77 V.
Conditional only: *if* the supply were 4.573 V, 4.573 − 0.092 = 4.48 V. The Motor Nano's own ≈ 30 mA (est.) stays in the Jetson USB branch
(≈ 97–109 mA drawn from the Jetson port in total). Trace, connector and transient currents excluded.

**Stored energy.** ½ × (470 + 220) µF × 12.6² ≈ 55 mJ (PCB C5 plus the module's C1).

**Endurance.** t = 0.8 × 55.5 Wh / P; S1 13.6–23.1 W → 1.9–3.3 h; S2 22.5–41.2 W → 1.1–2.0 h; S3
28.1–55.0 W → 0.8–1.6 h.

**I²C pull-ups.** 1.8 kΩ ∥ 10 kΩ = 1.53 kΩ (2.2 mA at 3.3 V).

**Trace capacity (IPC-2221, external, ΔT 10 °C).** 0.3 mm → 1.0 A; 0.6 mm → 1.65 A; 1.5 mm → 3.2 A;
2.5 mm → 4.65 A.

**J4 pad positions.** Footprint origin (53.5, 56.08) mm, rotation 180°: 1 (53.5, 56.08),
2 (50.5, 56.08), 3 (53.5, 53.08), 4 (50.5, 53.08).

---

*End of Revision 2 — Approved Hardware and Electrical Design (with Revision 2.1 administrative amendment).*
