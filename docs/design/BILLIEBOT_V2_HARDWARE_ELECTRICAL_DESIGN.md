# BillieBot V2 — Hardware and Electrical Design

**Status: Revision 0 — Draft for Owner Review**

> **This is a draft, not an approved design.** It consolidates the engineering evidence that
> exists for the BillieBot V2 hardware and electrical system, records what the evidence does
> and does not establish, and asks the owner the questions that only the owner can answer
> (Appendix A). Nothing in this document authorizes energizing hardware, flashing firmware,
> changing configuration or modifying the PCB. Until the owner approves a later revision,
> [`firmware/README.md`](../../firmware/README.md) remains the firmware-to-board compatibility
> record and its **Motor power isolation rule** remains in force.

---

## Contents

1. [Document control and scope](#1-document-control-and-scope)
2. [System overview](#2-system-overview)
3. [Hardware inventory (BOM)](#3-hardware-inventory-bom)
4. [Mechanical arrangement and coordinate frames](#4-mechanical-arrangement-and-coordinate-frames)
5. [System electrical architecture](#5-system-electrical-architecture)
6. [Power distribution and protection](#6-power-distribution-and-protection)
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
26. [Coverage of the hardware investigation questions](#26-coverage-of-the-hardware-investigation-questions)
- [Appendix A — Owner questionnaire](#appendix-a--owner-questionnaire)
- [Appendix B — Figure index](#appendix-b--figure-index)
- [Appendix C — Derivations](#appendix-c--derivations)

---

## 1. Document control and scope

### 1.1 Identification

| Field | Value |
|---|---|
| Document | `docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md` |
| Revision | **0 — Draft for Owner Review** (not approved) |
| Date | 2026-12-01 |
| Repository baseline | `main` at `284df1e` (PR #60 merged) |
| CAD-to-ROS baseline | tag `billiebot-cad-ros-baseline-v1.0.0` → `96348de`; Onshape "BillieBot – ROS Geometry Mass Baseline V2.1"; guard mode `ebr-strict` |
| PCB | Motor Interconnect PCB **RevA** (KiCad 10.0.5 source in [`hardware/electrical/motor_interconnect_pcb/RevA/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md)) |
| Firmware | Motor Nano **RevB** ([`firmware/motor_nano/RevB/`](../../firmware/motor_nano/RevB/README.md)); Sensor Nano [`firmware/sensor_nano/sensor_nano.ino`](../../firmware/sensor_nano/README.md) |
| Supersedes | Nothing yet. The V1 documents (`docs/md/BillieBot_System_Design.md`, the V1 wiring PDFs) are **Historical** inputs; they are neither archived nor modified by this draft |
| Approval | **None.** The owner approves a later revision after the questionnaire is answered |

### 1.2 Scope

In scope: every electrical and electromechanical item that is installed on, or is intended to be
installed on, the BillieBot V2 robot. This covers power, protection, compute, microcontrollers, the
motor drive, the Motor Interconnect PCB, the Sensor Nano, sensors, audio, network, harnesses,
electrical safety, and the configuration parameters that describe the hardware to the software.

Out of scope, by instruction: the V2 system/software design, issue reconciliation, documentation
archival or restructuring, a new Integration Plan, implementation, commissioning, PCB redesign,
firmware or configuration changes, and any physical test. Where this document *proposes* a hardware
change, it is marked **Proposed** and is not authorized.

### 1.3 Status vocabulary

Every item, connection and value carries exactly one of these statuses.

| Status | Meaning | Typical evidence |
|---|---|---|
| **As-designed** | Defined by an engineering design artifact | KiCad netlist, firmware source, approved CAD |
| **As-fabricated** | Manufactured to the design (e.g. bare PCB from fabrication data) | Fabrication record, archive equivalence |
| **As-built** | Physically installed or assembled this way, shown by owner records | Owner photos, assembly images, owner statement |
| **As-configured** | Set in a committed configuration file or code default | `*.yaml`, code literals |
| **Experimentally verified** | Shown by a recorded test on the real hardware | Bench test logs, issue records |
| **Proposed** | Recommended by this document; not approved, not implemented | This document |
| **Unresolved** | Evidence missing or conflicting; an owner question exists | Appendix A |
| **Historical** | Taken from a superseded (V1 or interim) record; not evidence of V2 | V1 design documents, interim renders |

### 1.4 Evidence hierarchy

When sources conflict, this order decides what is recorded as **As-designed**. A conflict with an
**As-built** record is never resolved silently; it becomes a discrepancy (§22) and, where needed, an
owner question.

1. KiCad RevA source (netlist exported with `kicad-cli` 10.0.5 for this document) and its silkscreen.
2. Firmware source (Motor Nano RevB; Sensor Nano).
3. Approved CAD-to-ROS baseline (`geometry.yaml`, `hardware/geometry/*`).
4. Committed configuration (`base_driver.yaml`, `lidar.yaml`, `perception.yaml`, `audio.yaml`, …).
5. Recorded bench evidence (bench reports, issues #44 and #53, the 2026-08-25 motor bench test in
   [`BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`](../../BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md) §5.1).
6. Manufacturer datasheets and drawings (held in the owner's local archive, outside Git).
7. Owner parameter spreadsheet (`BillieBot_Gazebo_Component_Parameters.xlsx`, 2026-11-27, outside Git).
8. Owner assembly images (Sensor Nano board guides, bench wiring images, outside Git).
9. Historical V1 documents and interim CAD renders.
10. Owner notes derived from AI-assisted design chats (outside Git). These are used **only** to
    identify a question; they never establish a fact on their own.

### 1.5 Conventions

- `Jn.p` is pin *p* of PCB connector *Jn* (e.g. `J8.10`). `TPn` is a PCB test point.
- Net names are in code font (`+5V_LOGIC`). Nano pins use Arduino names (D3, A4) with the
  ATmega328P port in brackets where it matters (PD3).
- "→" in a chain means "is electrically connected to, in the direction of signal or power flow".
- Coordinates are in the ROS `base_link` frame (x forward, y left, z up), in metres unless stated.
- Numbers derived in this document are reproduced in Appendix C.
- Private data is deliberately excluded: no network addresses, credentials, account names,
  purchase records or personal paths.

### 1.6 Revision history

| Rev | Date | Change |
|---|---|---|
| 0 | 2026-12-01 | First draft, for owner review |

---

## 2. System overview

BillieBot V2 is a two-wheel differential-drive indoor robot with a front caster
(x = +0.24 m), two companion computers and two Arduino Nano microcontrollers:

- an **NVIDIA Jetson Orin Nano Super Developer Kit** (navigation, base control, lidar, OAK-D Lite);
- a **Raspberry Pi 5** (thermal camera, microphone array, audio, cognition);
- a **Motor Nano** on the **Motor Interconnect PCB RevA**, which drives an **L298N** dual H-bridge
  module for two **JGA25-371** gearmotors with Hall encoders;
- a **Sensor Nano** on a terminal adapter, which reads a **BNO055/BMP280** IMU module over I²C and the
  **battery-voltage divider** on A0;
- a **3S LiPo** battery feeding a 12 V-class bus.

Host allocation comes from the launch files: `jetson.launch.py` (base, lidar, Nav2, OAK-D, mission)
and `pi.launch.py` (thermal, audio, cognition), as recorded in
[`tools/deployment/profiles.yaml`](../../tools/deployment/profiles.yaml).

**Figure 1 — System block diagram.** Line types: thick = power; solid = data; dotted = unresolved
(no V2 evidence). Link labels give the class: **P** power, **D** data, **M** motor control,
**S** sensor signal, **G** ground.

```mermaid
flowchart LR
  BAT["3S LiPo battery<br/>identity UNRESOLVED"]
  DIST["Main fuse, switch, distribution<br/>V2 UNRESOLVED"]
  JET["Jetson Orin Nano Super<br/>dev kit"]
  PD["GeeekPi EP-0225<br/>PD power board"]
  PI["Raspberry Pi 5"]
  PCB["Motor Interconnect<br/>PCB RevA"]
  MNANO["Motor Nano<br/>RevB firmware"]
  L298["L298N module<br/>variant UNRESOLVED"]
  ML["Left motor + encoder<br/>JGA25-371"]
  MR["Right motor + encoder<br/>JGA25-371"]
  SNANO["Sensor Nano<br/>sensor_nano.ino"]
  DIV["Battery divider<br/>perfboard"]
  IMU["SEN0253<br/>BNO055 + BMP280"]
  LID["RPLidar A1<br/>+ CP2102 adapter"]
  OAK["OAK-D Lite"]
  THM["MLX90640 55 deg"]
  MIC["ReSpeaker XVF3800"]
  SPK["Speaker amplifier<br/>UNRESOLVED"]
  NET["Wi-Fi / router<br/>UNRESOLVED"]

  BAT ==>|"P"| DIST
  DIST ==>|"P 12 V class"| JET
  DIST ==>|"P 12 V class"| PD
  PD ==>|"P 5.15 V"| PI
  DIST ==>|"P J5"| PCB
  PCB ==>|"P J6 +12V"| L298
  JET -->|"D USB 57600"| MNANO
  MNANO ---|"M J7/J8 socket"| PCB
  PCB -->|"M J3 IN1-IN4"| L298
  L298 ==>|"P J4 OUT1-4"| PCB
  PCB ==>|"P+S J1"| ML
  PCB ==>|"P+S J2"| MR
  DIST -.->|"P divider feed"| DIV
  DIV -->|"S A0"| SNANO
  IMU -->|"D I2C"| SNANO
  SNANO -.->|"D USB 115200<br/>host UNRESOLVED"| JET
  LID -->|"D USB 115200"| JET
  OAK -->|"D USB 3"| JET
  THM -->|"D I2C bus 1"| PI
  MIC -->|"D USB audio"| PI
  PI -.->|"D I2S"| SPK
  JET -.-|"D DDS"| NET
  PI -.-|"D DDS"| NET

  linkStyle 0,1,2,3,4,5,9 stroke:#c0392b,stroke-width:3px
  linkStyle 6,14,16,17,18,19 stroke:#2471a3
  linkStyle 13 stroke:#1e8449,stroke-width:2px
  linkStyle 7,8 stroke:#d68910,stroke-width:2px
  linkStyle 10,11 stroke:#8e44ad,stroke-width:3px
  linkStyle 12,15,20,21,22 stroke:#7f8c8d,stroke-dasharray:4 4
```

Ground connections are drawn separately in Figure 5 (§6.6), because the system has several ground
paths that matter (battery negative, the PCB ground plane, two USB ground paths and the divider
ground).

---

## 3. Hardware inventory (BOM)

The table lists every item that the evidence places on the V2 robot, plus items that V2 software
or V1 records expect but whose V2 installation is not evidenced. Dimensions are L × W × H in mm.
"CAD" means the approved V2.1 component list
([`hardware/geometry/component_geometry.csv`](../../hardware/geometry/component_geometry.csv));
"Sheet" means the owner parameter spreadsheet (outside Git). Where the two differ, both are given.
No purchasing information is reproduced.

| ID | Item | Manufacturer | MPN / model | Qty | Function | Revision / variant | Dimensions (mm) | Mass (kg) | Input voltage | Current / power | Interface | Mounting | Status | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HW-01 | Jetson Orin Nano Super Developer Kit | NVIDIA | Developer kit (module SKU not recorded) | 1 | Main compute: base, lidar, Nav2, OAK-D, mission | Super (MAXN_SUPER capable) | Sheet 100 × 79 × 21 | Sheet 0.174 | DC barrel jack; 9–20 V reported for the carrier (§6.4) | Module modes 7 / 15 / 25 W (8 GB) | USB-A, USB-C (recovery only), GbE, M.2 Key E | In HW-02 case; CAD (230, −52, 46.5) mm | As-designed (CAD); installation Unresolved | CAD; Sheet J01; module datasheet DS-11105-001 v1.7 |
| HW-02 | Jetson case | Waveshare | JETSON-ORIN-CASE-A | 1 | Enclosure | — | CAD 122 × 102 × 45; Sheet 122 × 95 × 45 | CAD 0.574 (case + Jetson) | — | — | — | Base plate | As-designed (CAD) | CAD; Sheet J02 |
| HW-03 | Raspberry Pi 5 | Raspberry Pi | Raspberry Pi 5 (RAM not recorded) | 1 | Thermal, audio, cognition host | — | CAD 89 × 57 × 19.5; Sheet 85 × 56 × 19 | 0.046 | 5 V via HW-04 | 5 V / 5 A supply class | USB, GPIO I²C/I²S, GbE, Wi-Fi | CAD (235, 56, 37.75) mm | As-designed (CAD) | CAD; Sheet P01; Pi 5 datasheet |
| HW-04 | PD power board | GeeekPi / 52Pi | EP-0225 | 1 | Powers the Pi 5 from the DC bus | — | CAD 86.5 × 56.5 × 9; Sheet 65 × 56 (analog) | 0.060 | DC jack 9–24 V (3.5 × 1.35 mm, centre +), or USB-PD 15 V (mutually exclusive) | Output 5.15 V @ 5 A | DC jack in; Pi power out | CAD (235.75, 55.75, 55.975) mm | As-designed (CAD); input wiring Unresolved | CAD; Sheet P02; EP-0225 datasheet |
| HW-05 | Motor Nano | Clone | Arduino Nano V3, CH340 USB, ATmega328P 16 MHz | 1 | Motor PWM, encoders, PID (ROSArduinoBridge RevB) | Firmware RevB required; flashed revision Unresolved | 45 × 18 | 0.007 | USB 5 V from Jetson | See §6.5 | Mini-USB; J7/J8 sockets | Plugged into PCB J7/J8 | As-designed | Firmware RevB; KiCad; Sheet D02 |
| HW-06 | Sensor Nano | Clone | Arduino Nano V3, CH340 | 1 | IMU/barometer and battery ADC (`sensor_nano.ino`) | — | 45 × 18 | 0.007 | USB 5 V from host (host Unresolved) | See §6.5 | Mini-USB; screw terminals via HW-07 | In HW-07 | As-built (owner images) | Sensor Nano README; Sheet N03 |
| HW-07 | Nano terminal adapter | PTSolns | NTEA-SM | 1 | Screw-terminal breakout for the Sensor Nano | — | 40.2 × 33.2 × 1.6 | 0.014 | — | — | Screw terminals | Location Unresolved (not in CAD) | As-built (Sheet) | Sheet N02 |
| HW-08 | Battery divider board | Owner-built | Perfboard, 2 resistors | 1 | Battery voltage divider to Sensor Nano A0 | R_TOP "50 kΩ" (measured 46.73 kΩ), R_BOTTOM 10 kΩ (measured 9.94 kΩ) | 45.72 × 33.02 × 1.59 | 0.0045 | Battery bus | ≈ 0.22 mA at 12.6 V | 3 two-way terminals | Stacked with HW-07 (Unresolved) | As-built (owner images); values Experimentally verified (#44) | Owner board images; issue #44; Sheet N01 |
| HW-09 | IMU + barometer module | DFRobot | SEN0253 (Gravity BNO055 + BMP280), drawing V1.0 | 1 | Orientation, rates, acceleration, pressure | BNO055 @ 0x28, BMP280 @ 0x76 | 32 × 27 × 7.2 | 0.005 | VCC 5 V from Sensor Nano (on-board 3.3 V LDO) | Small (< 20 mA, §6.5) | I²C (Gravity 4-pin) | CAD `imu_link` (0.1615, −0.099, 0.0256), yaw −π/2 | As-designed (CAD); orientation Unresolved | CAD; SEN0253 drawing; Sensor Nano README |
| HW-10 | Motor Interconnect PCB | Owner design (KiCad), fabricated externally | RevA | 1 | Nano socket, L298N, motor and encoder interconnect | RevA, "REQUIRES FIRMWARE: REV B" | 95 × 65 × 1.6 (CAD envelope 95.5 × 65.5 × 21.6) | CAD 0.150 (envelope incl. Nano) | +12 V (J5), 5 V from Nano | §9 | J1–J8 | CAD (−0.25, 0, 40.8) mm; 4 × M3 | As-designed; As-fabricated (bare boards); assembly of the installed board Unresolved | KiCad RevA; PCB README |
| HW-11 | Dual H-bridge module | Unknown | "L298N" module (ST L298 IC) | 1 | Motor drive, 2 channels | Variant Unresolved (jumpers, regulator, pull-downs) | Sheet 43 × 43 × 27 (reference) | Sheet 0.03 | VS from +12 V bus; VSS 5 V | §8.4 | Screw terminals; 2.54 mm IN header | **Not in CAD**; location Unresolved | Unresolved | Sheet D03; firmware README |
| HW-12 | Left gearmotor with Hall encoder | Unknown | JGA25-371 12 V class | 1 | Left drive | Gear ratio / speed / PPR Unresolved | 25 × 27.5 × 74.8 | 0.099 | 12 V nominal (L298N output) | §8.2 | JST PH 6-pin | Bracket; CAD (0, 106.9, −1.25) mm | As-designed (CAD); variant Unresolved | CAD; Sheet M01; motor datasheets |
| HW-13 | Right gearmotor with Hall encoder | Unknown | JGA25-371 12 V class | 1 | Right drive | as HW-12 | 25 × 27.5 × 74.8 | 0.099 | as HW-12 | §8.2 | JST PH 6-pin | CAD (0, −106.9, 1.25) mm | as HW-12 | as HW-12 |
| HW-14 | Drive wheels | Unknown | Ø 68 × 26 | 2 | Traction | — | Ø 68 × 26 | 0.034 each | — | — | Shaft hub | On motor shafts at y = ±0.155 m | As-designed (CAD) | CAD |
| HW-15 | Caster | Luomorgo | 1-inch swivel plate caster | 1 | Front support | — | CAD 24 × 24 × 22 (wheel Ø 25.4 per Sheet) | 0.018 | — | — | — | CAD (240, 0, −22) mm | As-designed (CAD) | CAD; Sheet M02 |
| HW-16 | Battery | Unresolved: **OVONIC** 3S 5000 mAh 120C (CAD, Sheet) **or Venom** 3S 4000 mAh 20C (V1, interim renders) | — | 1 | Energy source | 3S LiPo, 11.1 V nominal | CAD 187 × 46 × 26.25; Sheet 154 × 43 × 26 | 0.356 | — | 9.0–12.6 V | Main connector Unresolved | CAD (18.75, 15, 185.1) mm (top plate) | **Unresolved** | CAD; Sheet B01; V1 design §3.4 |
| HW-17 | Lidar | Slamtec | RPLidar A1M8 + dev-kit USB adapter (CP2102) | 1 | 2-D laser scan | — | Sheet 96.8 × 70.3 × 55; CAD 70 × 99.75 × 54.5 | 0.170 | 5 V (USB) | Core 300–350 mA work, 500–600 mA start; motor ≈ 100 mA | USB (UART 115200 behind CP2102) | `laser_frame` (0.134, 0, 0.218) | As-designed (CAD); As-configured (port) | CAD; `lidar.yaml`; A1M8 datasheet |
| HW-18 | Stereo/RGB AI camera | Luxonis | OAK-D Lite (auto-focus) | 1 | Dog detection (on-camera YOLO), depth | AF | 91 × 28 × 17.5 | 0.061 | 5 V USB VBUS | 2.5 W idle, 4–6 W typ, ≤ 1.5 A | USB-C (USB 3) | `oakd_link` (0.26387, 0, 0.11980), pitch 5° | As-designed (CAD) | CAD; OAK-D Lite datasheet |
| HW-19 | Thermal camera | Adafruit (Melexis sensor) | MLX90640 breakout, 55° | 1 | Thermal dog detection | 55° × 35°, 32 × 24 | 25.7 × 17.7 × 16 | 0.0035 | 3.3–5 V (regulated to 3.3 V on board) | < 23 mA | I²C (STEMMA QT / header), 0x33 | `thermal_link` (0.26160, 0, 0.14785), pitch 5° | As-designed (CAD); As-configured (bus 1, 0x33) | CAD; `perception.yaml`; Adafruit overview |
| HW-20 | Microphone array | Seeed | ReSpeaker XVF3800 USB 4-mic array, with case | 1 | Audio classification, DoA | USB-firmware variant assumed (Unresolved) | Ø 102 × 10 (Sheet); CAD 107 × 107 × 18.5 | 0.178 | 5 V USB | Not specified in available documentation | USB-C (UAC 2.0) | `mic_link` (0.09733, 0.00018, 0.1665) | As-designed (CAD); As-configured (device name) | CAD; `audio.yaml`; ReSpeaker documentation |
| HW-21 | Speaker amplifier and speaker | Unknown (V1: MAX98357A I²S, 3 W speaker) | — | 1 | Audio output | — | — | — | — | — | I²S from Pi | **Not in CAD** | **Unresolved** (V1 Historical; referenced by `audio.yaml`) | V1 design §3.4; `audio.yaml` |
| HW-22 | Main fuse, master switch, distribution bus, branch fuses, converters | Unknown | V1: 20 A main, 10 A L298N, 10 A Jetson, 5 A PD board, 5 A buck | — | Power distribution and protection | — | — | — | Battery | — | — | **Not in CAD** | **Unresolved** (V1 Historical) | V1 design §4.2; issue #53 |
| HW-23 | Travel router | GL.iNet | GL-SFT1200 (Opal) | 1 | Wi-Fi network | — | — | — | 5 V / 3 A USB-C | < 6 W | Wi-Fi, Ethernet | V1: **off-robot** | **Unresolved** (V1 Historical: off-robot) | V1 Master Wiring Schematic; manufacturer specification |
| HW-24 | Motor-PCB harness set | Pololu, AndyMark, Molex | See §18 | 6 | J1–J6 cables | — | — | — | — | — | — | — | As-designed (selection); As-built Unresolved | Owner BOM notes and cable drawings |
| HW-25 | Pi Camera Module 3 NoIR | Raspberry Pi | — | 0 | — | — | — | — | — | — | — | — | **Excluded** (decision D-2, 2026-11-30) | `geometry.yaml` hardware profile |
| HW-26 | Chassis and structure | Owner (CAD) | Base plate, mid plate, top plate, 4 × M5 spacer posts (120 mm), motor brackets, camera frame, lidar mount | — | Structure | V2.1 | Base 270 × 320 × 4; mid 253.5 × 138.25 × 5 @ z 84; top 245 × 232.5 × 4 @ z 146 | 0.300 / 0.045 / 0.079 | — | — | — | — | As-designed (CAD) | CAD |

**Not in CAD:** HW-07, HW-08 (and the Sensor Nano), HW-11, HW-21, HW-22, HW-23 and all harnesses.
Their mass and position are therefore absent from the approved mass properties (§4.4, DX-26 in §22).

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
| `laser_frame` | `base_link` | (0.134, 0, 0.218) | 0 | HW-17 |
| `oakd_link` | `base_link` | (0.26387, 0, 0.11980) | pitch 0.0873 (5°) | HW-18 (stereo baseline ± 0.0375) |
| `thermal_link` | `base_link` | (0.26160, 0, 0.14785) | pitch 0.0873 (5°) | HW-19 |
| `imu_link` | `base_link` | (0.1615, −0.099, 0.0256) | yaw −π/2 | HW-09 |
| `mic_link` | `base_link` | (0.09733, 0.00018, 0.1665) | 0 | HW-20 (4 mics at about ± 0.0325) |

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
| Jetson in case | (230, −52, 46.5) | Base plate, front right | USB to Motor Nano, lidar, OAK-D |
| Raspberry Pi 5 | (235, 56, 37.75) | Base plate, front left | Under the PD board |
| GeeekPi EP-0225 | (235.75, 55.75, 55.975) | Above the Pi | DC input from the bus |
| IMU (SEN0253) | (161.5, −99, 27.6) | Base plate | I²C leads to the Sensor Nano (location Unresolved) |
| Battery | (18.75, 15, 185.1) | Top plate | Battery leads run from the top plate to the distribution (Unresolved) |
| JGA25-371 motors | (0, ±106.9, ∓1.25) | Under the base plate | J1/J2 leads to the PCB |

### 4.4 Mass and placement gaps

The approved mass properties do not include the L298N module, the Sensor Nano stack, the divider board,
the speaker/amplifier, the router (if carried), fuses, switch, distribution and harnesses. Their
combined mass is unknown; a module L298N alone is ≈ 0.03 kg (Sheet). This is a **design-information**
gap (DX-26), not a change request to the protected CAD files.

The interim CAD renders of 2026-09 (owner archive "V2 Robot pics") show a Venom 4000 mAh 20C
battery on the top plate, screw-terminal distribution strips and an L298N-style module on standoffs.
They pre-date the approved V2.1 baseline and are **Historical**; they are used here only to frame
owner questions (OQ-05, OQ-12).

---

## 5. System electrical architecture

**Figure 3 — Electrical architecture: power, ground and signal domains.** Dotted links and nodes
marked UNRESOLVED have no V2 evidence. The V1 design values in brackets are **Historical**.

```mermaid
flowchart LR
  subgraph PWR["12 V class domain: battery 9.0-12.6 V"]
    BAT["3S LiPo"] ==> MF["Main fuse<br/>UNRESOLVED<br/>V1: 20 A"]
    MF ==> SW["Master switch<br/>UNRESOLVED"]
    SW ==> BUS["Distribution bus<br/>UNRESOLVED"]
    BUS ==>|"V1: 10 A"| JB["Jetson barrel jack"]
    BUS ==>|"V1: 5 A"| PDB["EP-0225 DC jack"]
    BUS ==>|"V1: 10 A"| J5["PCB J5 12V IN"]
    BUS -.-> DIVT["Divider terminal 1"]
    J5 ==> J6["PCB J6.3 to L298N VS"]
  end
  subgraph LOGIC5["5 V logic domain: USB derived"]
    JUSB["Jetson USB VBUS"] ==> MN5["Motor Nano 5V<br/>after USB diode"]
    MN5 ==> F1["F1 RXEF050"]
    F1 ==> L5["+5V_LOGIC<br/>L298N VSS, encoders"]
    HUSB["Host USB VBUS<br/>host UNRESOLVED"] ==> SN5["Sensor Nano 5V"]
    SN5 ==> IMU5["SEN0253 VCC"]
  end
  subgraph PI5["Pi 5 domain"]
    PDB ==> PIV["Pi 5 5.15 V"]
    PIV ==> P33["Pi 3V3 to MLX90640"]
  end
  subgraph SIG["Signals"]
    MNS["Motor Nano D3 D9 D10 D11"] --> INS["L298N IN1-IN4"]
    ENC["Encoders A/B"] --> MNI["Motor Nano A4 A5 D6 D7"]
    DIVM["Divider midpoint"] --> SA0["Sensor Nano A0"]
    I2C["BNO055 / BMP280"] --> SA45["Sensor Nano A4 A5"]
  end
  DIVT -.-> DIVM
```

**Domains and their boundaries**

| Domain | Source | Consumers | Boundary devices | Status |
|---|---|---|---|---|
| Battery / 12 V class (9.0–12.6 V) | 3S LiPo | Jetson, EP-0225, PCB J5 → L298N VS, divider | Main fuse, switch, branch fuses (Unresolved) | Unresolved (V2), Historical (V1) |
| Motor power (VMOT) | +12 V net on PCB | L298N VS → motors | J5, J6 connectors; no fuse on the PCB | As-designed (PCB) |
| Motor Nano 5 V / `+5V_LOGIC` | Jetson USB through the Nano's USB diode | Nano, F1 → L298N VSS, both encoders | F1 RXEF050 (0.5 A hold / 1.0 A trip) | As-designed |
| Sensor Nano 5 V | Host USB | Nano, SEN0253 | Nano USB protection (clone-dependent) | As-built (images); host Unresolved |
| Pi 5 V | EP-0225 | Pi 5, its USB and GPIO loads | EP-0225 | As-designed (CAD); input Unresolved |
| Jetson internal | Jetson barrel | Jetson USB ports (OAK-D, lidar, Motor Nano, possibly Sensor Nano) | Carrier-board power and USB limits | As-designed (CAD) |


---

## 6. Power distribution and protection

### 6.1 Evidence position

**No V2 power-distribution record exists.** The only complete power tree on record is the V1
design (`docs/md/BillieBot_System_Design.md` §3.4 / §4.2, **Historical**). Issue #53 (as-built power
verification, open) already records one V1 inconsistency: the Pi branch fuse differs between
design §4.2 and IBD-02. The PCB RevA defines only what happens *after* J5. Everything upstream of J5
(battery connector, main fuse, switch, distribution, branch fuses, wire gauges, converters) is
**Unresolved** and is the subject of OQ-05 to OQ-08.

### 6.2 Battery

| Property | Value | Status / source |
|---|---|---|
| Chemistry / configuration | LiPo, 3S | As-configured (`battery_cell_count: 3`); CAD; V1 |
| Identity | OVONIC 3S 5000 mAh 120C (CAD V2.1, Sheet B01) **or** Venom 3S 4000 mAh 20C (V1 design, 2026-09 renders) | **Unresolved** (DX-03, OQ-05) |
| Voltage | 12.6 V full (4.20 V/cell); 11.1 V nominal; 9.0 V absolute discharge floor (3.0 V/cell, conventional) | Chemistry |
| Configured thresholds | low 10.5 V (3.5 V/cell); critical 9.9 V (3.3 V/cell) | As-configured (`base_driver.yaml`, `sensor_bench.yaml`) |
| Energy | 55.5 Wh (5000 mAh) or 44.4 Wh (4000 mAh), nominal | Derived |
| Dimensions | CAD 187 × 46 × 26.25 mm; Sheet 154 × 43 × 26 mm | **Conflict** (DX-03) |
| Mass | 0.356 kg | CAD, Sheet |
| Main connector | Unresolved. V1: XT60. Sheet name "TRX" suggests a Traxxas-type connector; retail listings for this OVONIC model vary (XT60 or TRX/EC5 variants) | **Unresolved** (OQ-05) |
| Prospective fault current | Very high for either pack (a 120C rating implies hundreds of amperes into a short) | Derived; drives the main-fuse breaking-capacity requirement (§6.7) |

### 6.3 Power tree

**Figure 4 — Power tree.** Solid nodes are evidenced for V2 (PCB, CAD); nodes marked V1 are
**Historical** design values; dotted links are Unresolved.

```mermaid
flowchart TB
  BAT["3S LiPo 9.0-12.6 V<br/>UNRESOLVED identity"] -.-> FUSE["Main fuse<br/>V1: 20 A"]
  FUSE -.-> SW["Master switch<br/>V1: yes"]
  SW -.-> BUS["+12 V bus / terminal strip<br/>V1: star point"]
  BUS -.->|"V1 fuse 10 A"| JET["Jetson dev kit barrel<br/>9-20 V input"]
  BUS -.->|"V1 fuse 5 A"| EP["EP-0225 DC jack<br/>9-24 V input"]
  BUS -.->|"V1 fuse 10 A"| J5["PCB J5.1 +12V"]
  BUS -.->|"no fuse evidenced"| DIV["Divider R_TOP<br/>0.22 mA"]
  BUS -.->|"V1 fuse 5 A"| BUCK["5 V accessory buck<br/>V1: GS2678 - V2 UNRESOLVED"]
  J5 ==> C5["C5 470 uF / C6 100 nF<br/>TP1"]
  J5 ==> J6["J6.3 to L298N VS"]
  J6 ==> MOT["Motors via L298N"]
  EP ==> PI["Pi 5 at 5.15 V / 5 A"]
  JET ==> JUSB["Jetson USB ports"]
  JUSB ==> OAK["OAK-D Lite up to 1.5 A"]
  JUSB ==> LID["RPLidar via CP2102<br/>about 0.45-0.7 A"]
  JUSB ==> MN["Motor Nano USB"]
  MN ==> F1["F1 RXEF050<br/>0.5 A hold / 1.0 A trip"]
  F1 ==> L5["+5V_LOGIC: L298N VSS,<br/>2 encoders"]
  PI ==> PUSB["Pi USB: ReSpeaker"]
  PI ==> P33["Pi 3V3: MLX90640"]
  JUSB -.-> SN["Sensor Nano USB<br/>host UNRESOLVED"]
  PUSB -.-> SN
```

### 6.4 Branch table

| Branch | Source | Load | Nominal voltage | Connector | Protection | Status |
|---|---|---|---|---|---|---|
| B-01 Battery main | Battery | All | 9.0–12.6 V | Battery connector (Unresolved) | Main fuse (Unresolved; V1 20 A) | Unresolved |
| B-02 Jetson | Bus | Jetson dev kit | 9.0–12.6 V into a 9–20 V input (carrier specification as reported by NVIDIA; confirm against SP-11324-001) | DC barrel jack | V1: 10 A fuse | Unresolved |
| B-03 Pi | Bus | EP-0225 → Pi 5 | 9.0–12.6 V into a 9–24 V input | DC jack 3.5 × 1.35 mm | V1: 5 A fuse (#53 records a design/IBD conflict) | Unresolved |
| B-04 Motor | Bus | PCB J5 → J6 → L298N VS | 9.0–12.6 V | Micro-Fit 3.0, 2-circuit | **None on the PCB**; V1: 10 A fuse upstream | PCB As-designed; upstream Unresolved |
| B-05 Divider | Bus | HW-08 | 9.0–12.6 V | Perfboard terminal 1 | None evidenced (current-limited by 46.73 kΩ) | As-built (images) |
| B-06 Accessory 5 V | Bus | V1: Arduino, amplifier, IR, fan | 5 V | — | V1: 5 A fuse | Historical; V2 Unresolved |
| B-07 Motor Nano / `+5V_LOGIC` | Jetson USB | Nano, L298N VSS, encoders | ≈ 4.5–4.7 V (§6.5) | Mini-USB; J7.12 → F1 | Nano USB diode (and PTC on reference designs); F1 | As-designed |
| B-08 Sensor Nano | Host USB | Nano, SEN0253 | ≈ 4.5–4.7 V (4.573 V measured AVcc) | Mini-USB | Nano USB protection | As-built; host Unresolved |
| B-09 Jetson USB peripherals | Jetson | OAK-D Lite, lidar adapter, Motor Nano (and possibly Sensor Nano) | 5 V | USB-A / USB-C | Carrier-board USB current limits (not established) | As-designed (CAD / launch) |
| B-10 Pi peripherals | Pi 5 | ReSpeaker (USB), MLX90640 (3V3), speaker amplifier (Unresolved) | 5 V / 3.3 V | USB, GPIO header / STEMMA QT | Pi | As-configured; Unresolved for the amplifier |

### 6.5 Power budget (indicative)

Values are manufacturer figures where cited; others are **engineering estimates**, marked "est.",
and must be replaced by measurements during commissioning. The budget is a design input, not a
verified figure.

| Load | Supply | Typical | Peak / worst case | Basis |
|---|---|---|---|---|
| Jetson Orin Nano Super (module + carrier, excluding USB loads) | Bus | 10–15 W est. | 25 W module mode (MAXN_SUPER) + carrier est. ≈ 30 W | Module datasheet modes 7 / 15 / 25 W |
| OAK-D Lite | Jetson USB | 4–6 W | 7.5 W (1.5 A at 5 V) | OAK-D Lite datasheet |
| RPLidar A1 (core + motor) | Jetson USB | ≈ 2.0 W (300–350 mA core + ≈ 100 mA motor at 5 V) | ≈ 3.5 W at start (500–600 mA core + motor) | A1M8 datasheet |
| Motor Nano + `+5V_LOGIC` | Jetson USB | ≈ 0.4 W est. (Nano ≈ 25 mA est.; L298 VSS 24 mA typ; encoders 2 × ≤ 20 mA allowance) | ≈ 0.6 W (L298 VSS 36 mA max) | ST L298 datasheet; encoder current not specified in available datasheets (allowance) |
| Sensor Nano + SEN0253 | Host USB | ≈ 0.25 W est. | ≈ 0.3 W est. | BNO055 ≈ 12 mA in fusion mode; BMP280 < 1 mA; Nano est. |
| Raspberry Pi 5 | EP-0225 | 4–7 W est. | 25 W supply class (5 V / 5 A) | Pi 5 datasheet (supply rating) |
| MLX90640 | Pi 3V3 | < 0.1 W | < 0.1 W (< 23 mA) | Adafruit overview |
| ReSpeaker XVF3800 | Pi USB | not specified | 2.5 W allowance (USB 2.0 500 mA) — **allowance only** | ReSpeaker documentation gives no figure; LED ring and amplifier disabled by software policy |
| Speaker amplifier | Pi / accessory | Unresolved | V1: 3 W speaker | V1 design (Historical) |
| Two drive motors | Bus via L298N | ≈ 2 × 0.3 A at 12 V ≈ 7 W (manufacturer load point 300 mA, 1.25 W output each) | 2 × 1.0 A stall ≈ 24 W (126 rpm datasheet variant) | Motor datasheet; motor variant Unresolved |
| L298N losses | Bus | 1.8–3.2 V total drop per bridge at 1 A ⇒ ≈ 0.5–1 W at 0.3 A per motor | ≈ 6 W at 2 × 1 A | ST L298 datasheet |
| Router (only if carried) | — | < 6 W | 15 W (5 V / 3 A input rating) | Manufacturer specification; V1: off-robot |
| **Total from the battery** | | **≈ 30–40 W ⇒ 2.7–3.6 A at 11.1 V** (est.) | **≈ 70–80 W ⇒ 6–7 A at 11.1 V** (est.) | Sum of the above, converter efficiency ≈ 90 % est. |

Indicative endurance: with ≈ 80 % usable energy, a 55.5 Wh pack gives ≈ 1.1–1.5 h at 30–40 W;
a 44.4 Wh pack ≈ 0.9–1.2 h. These are planning figures only.

### 6.5.1 `+5V_LOGIC` voltage margin

`+5V_LOGIC` is not a regulated 5 V rail. It is the Motor Nano's 5 V pin, which is fed from Jetson USB
VBUS through the Nano's USB Schottky diode (the reference Nano V3 schematic shows a Schottky
"+5 V auto-selector" diode from VUSB to +5 V), then through F1.

- The Sensor Nano's characterized AVcc of **4.573 V** (issue #44) is consistent with this
  architecture: ≈ 5.0 V VBUS minus a ≈ 0.3–0.45 V Schottky drop.
- F1 (RXEF050) adds roughly 0.05–0.1 V at 0.1 A (series resistance in the order of 0.5–1 Ω;
  manufacturer figure to be confirmed).
- `+5V_LOGIC` is therefore expected at ≈ 4.4–4.6 V under load.
- The ST L298 logic supply (VSS) is specified at **4.5 V minimum**, 5 V typical, 7 V maximum.

**Finding (DX-12):** the L298 logic supply may sit at or slightly below its minimum. The L298
input thresholds (VIH ≥ 2.3 V) and Hall encoders (typically 3–5.5 V class) are not at risk, but
L298 behaviour below 4.5 V VSS is not guaranteed by the manufacturer. Classification: **design
deficiency (potential)**, to be measured during commissioning (not in this questionnaire). If the
module's 5 V regulator jumper is fitted, the module regulator supplies this rail instead (§8.4,
DX-13).

### 6.6 Grounding

**Figure 5 — Ground topology (as designed plus as-built images).** Every node shown here is tied
together; the question is which conductors carry return current.

```mermaid
flowchart TB
  BN["Battery negative"] -.->|"UNRESOLVED main return"| STAR["Bus ground / star point<br/>UNRESOLVED"]
  STAR -.-> JG["Jetson ground<br/>barrel return"]
  STAR -.-> PG["Pi / EP-0225 ground"]
  STAR -.->|"J5.2"| PCBG["PCB GND planes<br/>top and bottom"]
  PCBG -->|"J6.2 motor return"| LG["L298N GND<br/>motor current"]
  PCBG -->|"J7.14 / J8.12"| MNG["Motor Nano GND"]
  PCBG -->|"J1.2 / J2.2"| EG["Encoder GND"]
  MNG -->|"USB cable shield and GND"| JG
  STAR -.->|"perfboard terminal 1"| DG["Divider ground row"]
  DG -->|"jumper"| SNG["Sensor Nano GND"]
  DG -->|"jumper"| IG["IMU GND"]
  SNG -->|"USB cable GND"| HG["Sensor Nano host ground<br/>Jetson or Pi"]
```

Consequences, all **design information** for commissioning (DX-22):

1. The PCB ties Motor Nano GND to the 12 V return (J5.2) by design, which is required: the L298N logic
   inputs are referenced to its GND. The Motor Nano USB cable therefore forms a **second return path**
   between the Jetson and the battery negative, parallel to the Jetson's barrel-jack return.
2. The divider board ties battery negative directly to Sensor Nano GND and IMU GND (jumpers on the
   perfboard). Its USB cable forms another parallel return path to its host.
3. Parallel paths share return current in inverse proportion to their resistance. A thin USB ground
   or perfboard jumper can carry part of the Jetson's or the motors' return current, and motor current
   transients appear as ground noise at the ADC and I²C. This must be checked during commissioning.
4. **Proposed:** one defined star point on the bus; Jetson, EP-0225 and J5 returns wired to it with
   their own conductors; the divider ground taken from the same star point. (A single-ended divider
   requires a galvanic ground connection; the aim is to keep motor and computer return currents off it.)

### 6.7 Protection

| Protection | Evidence | Status |
|---|---|---|
| Main fuse | V1: 20 A main fuse | Unresolved (V2) |
| Master switch | V1: master switch | Unresolved (V2) |
| Branch fuses | V1: 10 A L298N, 10 A Jetson, 5 A PD board, 5 A buck | Unresolved (V2); #53 |
| PCB +12 V fuse | **None** on PCB RevA. The design BOM notes state that the 12 V feed must be fused upstream | As-designed (absence) |
| PCB reverse-polarity protection | **None**; J5 is a keyed Micro-Fit connector (mechanical protection only) | As-designed (absence) |
| PCB bulk / decoupling on +12 V | C5 470 µF 25 V electrolytic, C6 100 nF 50 V | As-designed |
| `+5V_LOGIC` | F1 Littelfuse RXEF050, 0.5 A hold / 1.0 A trip, between `NANO_5V_RAW` and `+5V_LOGIC` | As-designed |
| USB 5 V on each Nano | Clone-dependent (reference design: Schottky diode and 500 mA PTC on VBUS) | Unresolved (clone population) |
| Motor suppression capacitors | Design BOM notes call for off-board 100 nF across each motor | Unresolved (OQ-19) |

**Requirements carried forward (Proposed):**

- The main fuse must be rated for the battery's prospective short-circuit current (breaking
  capacity), not only for the load current. This matters more with a 120C pack.
- The motor branch needs its own fuse (the PCB has none). V1 used 10 A; with ≤ 2 A expected per
  motor at stall, a lower rating coordinated with the wire gauge is preferable. The value is the
  owner's design decision.
- An **independent motor-power cutoff** is required (§19.3, OD-02).

---

## 7. Compute and microcontrollers

### 7.1 Computers

| Item | Role (from launch files) | Power | Key interfaces used | Status |
|---|---|---|---|---|
| Jetson Orin Nano Super dev kit | `billiebot_base` (Motor Nano bridge), lidar, Nav2/SLAM/EKF, OAK-D detector, `dog_locator`, mission | DC barrel jack from the bus (Unresolved wiring) | USB to Motor Nano, CP2102 lidar adapter, OAK-D Lite (USB 3); network | As-designed (CAD, launch) |
| Raspberry Pi 5 | Thermal node, audio classifier, speaker, cognition/report server | EP-0225 | I²C bus 1 (MLX90640), USB (XVF3800), I²S (amplifier, Unresolved); network | As-designed (CAD, launch) |

### 7.2 Microcontrollers

| Item | MCU | Firmware | Serial | Pins used | Power | Status |
|---|---|---|---|---|---|---|
| Motor Nano | ATmega328P, 16 MHz; CH340 USB-UART | ROSArduinoBridge **RevB** (L298 driver, Arduino encoder counter, servos disabled) | USB, **57600** baud, ASCII commands | D3, D9, D10, D11 (PWM out); A4, A5, D6, D7 (encoder in) | Jetson USB | As-designed; flashed revision **Unresolved** (OQ-02) |
| Sensor Nano | ATmega328P, 16 MHz; CH340 | `sensor_nano.ino` | USB, **115200** baud, CRC-framed ASCII records | A0 (battery ADC), A4/A5 (I²C) | Host USB | As-built (images); host **Unresolved** (OQ-03) |

Both Nanos are CH340 clones. Toolchain: `arduino:avr` 1.8.8, FQBN `arduino:avr:nano:cpu=atmega328`
or `atmega328old` (bootloader-dependent).

### 7.3 Host-to-peripheral table

| Peripheral | Host | Physical link | Device / bus identifier (as configured) | Protocol / rate | Configuration source | Status |
|---|---|---|---|---|---|---|
| Motor Nano | Jetson | USB (CH340, VID 1a86) | `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` | 57600 baud, ROSArduinoBridge | `base_driver.yaml` | As-configured. **Ambiguous** with two CH340 devices (DX-14) |
| Sensor Nano | Jetson **or** Pi | USB (CH340) | Not configured for production; bench configuration only | 115200 baud | `billiebot_sensor_tests` | **Unresolved** (README: "powered from Jetson USB"; deployment profile: host attachment unestablished) |
| RPLidar A1 | Jetson | USB via CP2102 adapter + 7-pin dev-kit cable | `/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0` | 115200 baud, `Standard` scan mode | `lidar.yaml` | As-configured |
| OAK-D Lite | Jetson | USB-C (USB 3) | depthai device discovery | USB 3 | `perception.yaml` (`oakd_dog_detector`) | As-configured |
| MLX90640 | Pi | I²C | bus 1, address 0x33 | I²C; sensor refresh 8 Hz, publish 4 Hz | `perception.yaml` (`thermal_node`) | As-configured; physical connection Unresolved (V1: Pi header pins 1/3/5/6) |
| ReSpeaker XVF3800 | Pi | USB-C (UAC 2.0) | ALSA device by name substring `XVF3800` | 16 kHz, 2 channels used | `audio.yaml` | As-configured; direct or via hub Unresolved |
| Speaker amplifier | Pi | I²S (V1: MAX98357A) | — | — | `audio.yaml` comment | **Unresolved** |
| Pi Camera 3 NoIR | — | — | `noir_cam_node` still in `perception.yaml` | — | — | **Excluded** (D-2); configuration residue is a software input (DX-17) |
| Jetson ↔ Pi | both | Network (Wi-Fi; router location Unresolved) | CycloneDDS static peers, multicast disabled (addresses not reproduced) | DDS | `cyclonedds.xml` | As-configured |

**Figure 6 — Host-to-peripheral data topology.**

```mermaid
flowchart LR
  subgraph JETSON["Jetson Orin Nano Super"]
    JU1["USB port: Motor Nano<br/>port assignment UNRESOLVED"]
    JU2["USB port: lidar adapter"]
    JU3["USB 3 port: OAK-D Lite"]
    JW["Wi-Fi"]
  end
  subgraph PI5["Raspberry Pi 5"]
    PU["USB: XVF3800"]
    PI2C["I2C bus 1"]
    PI2S["I2S"]
    PW["Wi-Fi"]
  end
  MN["Motor Nano CH340<br/>57600"] --> JU1
  LD["CP2102 to RPLidar UART<br/>115200"] --> JU2
  OK["OAK-D Lite"] --> JU3
  SN["Sensor Nano CH340<br/>115200"] -.->|"UNRESOLVED host"| JETSON
  SN -.->|"UNRESOLVED host"| PI5
  XV["ReSpeaker XVF3800"] --> PU
  TH["MLX90640 at 0x33"] --> PI2C
  PI2S -.-> AMP["Amplifier<br/>UNRESOLVED"]
  JW -.-|"CycloneDDS static peers"| PW
```

---

## 8. Motor drive

### 8.1 Drive chain

**Figure 7 — Motor-drive signal chain (one channel shown per motor).**

```mermaid
flowchart LR
  subgraph NANO["Motor Nano RevB"]
    D3["D3 PWM<br/>LEFT_FORWARD"]
    D9["D9 PWM<br/>LEFT_BACKWARD"]
    D10["D10 PWM<br/>RIGHT_BACKWARD"]
    D11["D11 PWM<br/>RIGHT_FORWARD"]
    ENCIN["A4 A5 left / D6 D7 right<br/>PCINT, 4x decode"]
  end
  subgraph PCB["PCB RevA"]
    J8["J8.10 / J8.4 / J8.3 / J8.2"]
    J3["J3.1-J3.4<br/>IN1-IN4"]
    J4["J4 OUT1-OUT4"]
    J1["J1 left motor"]
    J2["J2 right motor"]
  end
  subgraph DRV["L298N module"]
    INH["IN1-IN4 header"]
    BR["Bridge A: OUT1/OUT2<br/>Bridge B: OUT3/OUT4"]
  end
  D3 --> J8
  D9 --> J8
  D10 --> J8
  D11 --> J8
  J8 --> J3
  J3 -.->|"H-J3 harness<br/>as-built UNRESOLVED"| INH
  INH --> BR
  BR -.->|"H-J4 harness<br/>as-built UNRESOLVED"| J4
  J4 --> J1
  J4 --> J2
  J1 -->|"encoder A/B"| ENCIN
  J2 -->|"encoder A/B"| ENCIN
```

Channel assignment (As-designed, and consistent with the 2026-08-25 bench test, §8.3):
**L298N bridge A (IN1/IN2, OUT1/OUT2) = left motor; bridge B (IN3/IN4, OUT3/OUT4) = right motor.**

### 8.2 Motors and encoders

| Property | Datasheet A: "JGA25-371 DC gearmotor with encoder — 126 RPM at 12 V" | Datasheet B: Seeed 114090047 (different variant) | Owner Sheet M01 | Status |
|---|---|---|---|---|
| Rated voltage | 12 V nominal (6–24 V) | 12 V | 12 V | — |
| No-load speed | 126 rpm, 46 mA | 350 rpm | 130 rpm (name) | **Unresolved** (which variant is installed) |
| Gear ratio | 1:34 | — | 34 (reference value, "analog") | Unresolved |
| Stall | 1 A, 4.2 kg·cm | 2.2 A | 4.2 kgf·cm (reference) | Unresolved |
| Load point | 100 rpm, 300 mA, 0.85 kg·cm, 1.25 W | — | — | — |
| Encoder | "12 counts per revolution" (basis not stated) | Hall, VCC 2.7–5.5 V, NPN open collector **with 1 kΩ pull-up to VCC**, 90° ± 1/6 T phase | — | Output stage of the installed encoder Unresolved (F-47) |
| Mass | 99 g | — | 99 g | As-designed (CAD) |
| Connector | 6-pin: red motor +, black encoder GND, yellow signal, green signal, blue encoder VCC, white motor − | — | — | Pin order matches PCB J1/J2 (§9.4) |

**Encoder counts per wheel revolution (cpr).** Configured `encoder_ticks_per_rev: 2000.0`
(As-configured, nominal). Evidence and hypotheses:

| Hypothesis | Counts per wheel revolution (4× decoding) | Agreement with bench hint ≈ 1970 |
|---|---|---|
| 11 PPR × 1:34 × 4 | 1496 | No |
| 12 PPR × 1:34 × 4 | 1632 | No |
| 11 PPR × 1:45 × 4 (lower-speed variant, ≈ 95 rpm class) | 1980 | Yes (0.5 %) |
| Configured nominal | 2000 | Close (1.5 %) |
| Bench hint (2026-08-25, hand turn, firmware `d3224f0`) | 1969 (left, sign negative) / 1970 (right) | — |

The bench figure is a **hint**, not a measurement: the record does not establish that exactly one
wheel revolution was made. It matches the V1 configuration comment "1974.7 # 1779.0" (unknown
provenance) only approximately. **The installed motor variant and its cpr are Unresolved**
(DX-08, OQ-16, OQ-18). The 126 rpm / 1:34 datasheet does not explain ≈ 1970 counts.

Derived kinematics (r = 0.034 m; firmware PID frame 33 ms ⇒ 30.303 Hz):

| Quantity | Value |
|---|---|
| Rim speed at 126 / 130 rpm (no load, 12 V) | 0.449 / 0.463 m/s |
| Rim speed at 95 rpm (if the 1:45 variant) | 0.338 m/s |
| 1 count per PID frame (cpl) at cpr 2000 | 3.237 mm/s |
| Counts per PID frame at 126 rpm, cpr 2000 | 138.6 |
| Encoder edge rate per wheel at 126 rpm, cpr 2000 | 4200 counts/s |

Effective motor voltage is lower than the battery voltage: the L298 drops 1.8–3.2 V at 1 A
(total, both switches), so a 11.1 V pack delivers ≈ 8–9.5 V to the motor under load. Achievable
speed is correspondingly lower than the 12 V no-load figure.

### 8.3 Bench evidence (2026-08-25, firmware `d3224f0`, robot with PCB)

From `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md` §5.1 (**Experimentally verified**, pre-RevB
firmware). In `d3224f0`, L_FWD = D10, L_BACK = D11, R_FWD = D3, R_BACK = D9 (a mapping later found to
be wrong for the PCB).

| Stimulus | Pin driven | PCB net | Observed |
|---|---|---|---|
| `o 100 0` | D10 | IN3 | Right wheel backward |
| `o -100 0` | D11 | IN4 | Right wheel forward |
| `o 0 100` | D3 | IN1 | Left wheel forward |
| `o 0 -100` | D9 | IN2 | Left wheel backward |
| Left wheel turned by hand | — | ENC_L | `e` → `-1969 0` |
| Right wheel turned by hand | — | ENC_R | `e` → `0 1970` |

Conclusions:

1. IN1/IN2 move the left wheel and IN3/IN4 the right wheel. This agrees with the PCB netlist
   (D3/D9 → bridge A → J4.4/J4.2 → J1 left; D10/D11 → bridge B → J4.1/J4.3 → J2 right).
2. RevB (`3292ff0`) sets LEFT_FORWARD = D3 (IN1), LEFT_BACKWARD = D9 (IN2), RIGHT_FORWARD = D11 (IN4),
   RIGHT_BACKWARD = D10 (IN3). This is consistent with the observed directions **for the harness
   that was installed on 2026-08-25**.
3. The observation is equally consistent with either J4 harness variant (§9.5): with mirror-mounted
   motors, both variants give "IN1 → one wheel forward, IN3 → the other wheel backward", and the
   motor's intrinsic polarity is not recorded. The bench test therefore **does not identify** the
   J4 as-built mapping; it calibrates RevB to whatever was installed.
4. **Consequence:** the J4 harness must not be rebuilt or re-terminated before commissioning without
   re-verifying direction and encoder sign. A changed J4 mapping inverts the motor direction relative
   to the encoder sign, and under closed-loop `m` commands that is a positive-feedback runaway.
5. RevB has **not** been verified on hardware since the correction (firmware README).

### 8.4 L298N module — provisional interface definition

The installed module's manufacturer and variant are **Unresolved** (OQ-12). The definition below
is **Proposed** and provisional: it describes the common "L298N dual H-bridge" module layout that the
PCB design assumed, and the facts that the ST L298 datasheet guarantees for the IC itself.

**L298 IC (ST datasheet), relevant limits**

| Parameter | Value |
|---|---|
| Supply VS (motor) | up to 46 V |
| Logic supply VSS | 4.5 V min, 5 V typ, 7 V max |
| Logic supply current ISS (EN high, IL = 0) | 24 mA typ / 36 mA max (inputs low); 7 mA typ / 12 mA max (inputs high) |
| Input low / high | VIL −0.3 to 1.5 V; VIH 2.3 V to VSS |
| Total saturation drop (source + sink) | 1.80 V typ / 3.2 V max at 1 A; 4.9 V max at 2 A |
| Continuous current | 2 A per bridge (DC) |
| Truth table (EN high) | IN1 = H, IN2 = L → forward; IN1 = L, IN2 = H → reverse; IN1 = IN2 → **fast motor stop** (brake) |
| EN low | Free-running motor stop (coast) |

**Module terminals (provisional)**

| Module terminal | Function | Connects to (as designed) | Electrical | Status |
|---|---|---|---|---|
| +12V (VS) screw terminal | Motor supply | PCB J6.3 (`+12V`) via H-J6 | 9.0–12.6 V, up to ≈ 2 A (motors) | As-designed (PCB); harness Unresolved |
| GND screw terminal | Common ground | PCB J6.2 (`GND`) via H-J6 | Motor and logic return | As-designed; harness Unresolved |
| +5V screw terminal | Logic supply input (or regulator output if 5V-EN is fitted) | PCB J6.1 (`+5V_LOGIC`) via H-J6 | ≈ 4.4–4.6 V from the Nano (§6.5.1) | As-designed; regulator jumper state **Unresolved** |
| 5V-EN (regulator) jumper | Enables the module's 78M05-class regulator from VS | — | If fitted: module drives +5V terminal, back-feeding `+5V_LOGIC` and the Nano 5 V pin | **Unresolved** (DX-13); V1 record: removed |
| ENA / ENB jumpers | Tie EN A / EN B to module 5 V | — | Bridges permanently enabled | RevB assumes **fitted**; as-built Unresolved |
| IN1–IN4 header (2.54 mm) | Bridge inputs | PCB J3.1–J3.4 via H-J3 | 5 V logic, ≈ 490 Hz PWM | As-designed; harness Unresolved |
| Input pull-downs | Defined state when undriven | — | Not on the PCB; module-dependent | **Unresolved** (CD-023, DX-10) |
| OUT1 / OUT2 screw terminals | Bridge A outputs | PCB J4 via H-J4 → J1 (left) | Motor current | As-designed; harness mapping **Unresolved** (DX-01) |
| OUT3 / OUT4 screw terminals | Bridge B outputs | PCB J4 via H-J4 → J2 (right) | Motor current | as above |
| Flyback diodes | Clamp inductive kick | — | Module-dependent (commonly 8 discrete diodes) | Unresolved |
| Heat sink | L298 dissipation | — | ≈ 0.5–1 W typical, ≈ 6 W at double stall | Module-dependent |

**Firmware drive behaviour (RevB, As-designed):**

- `analogWrite` on the "forward" pin, 0 on the "backward" pin (and vice versa). D3/D11 use Timer2,
  D9/D10 Timer1; both run at the Arduino default ≈ 490 Hz, in the audible range.
- Speed 0 writes 0 to both pins: with EN jumpered high, that is **brake** (fast motor stop), not coast.
- `MAX_PWM` 255; PID at 30 Hz nominal (33 ms integer frame); auto-stop after 500 ms without a command.
- `initMotorController()` writes D12/D13 HIGH. These pins are not routed on PCB RevA (vestigial);
  without `pinMode(OUTPUT)` the writes only enable the internal pull-ups (D13 also drives the on-board
  LED weakly). Harmless on RevA; recorded as DX-20 (no firmware change proposed here).

**Figure 8 — L298N provisional interface (module side).**

```mermaid
flowchart LR
  subgraph PCBSIDE["PCB RevA side"]
    J63["J6.3 +12V"]
    J62["J6.2 GND"]
    J61["J6.1 +5V_LOGIC"]
    J3x["J3.1-J3.4 IN1-IN4"]
    J4x["J4.1-J4.4"]
  end
  subgraph MOD["L298N module - variant UNRESOLVED"]
    VS["VS +12V terminal"]
    G["GND terminal"]
    V5["+5V terminal"]
    REG["78M05-class regulator<br/>5V-EN jumper UNRESOLVED"]
    EN["ENA / ENB jumpers<br/>assumed fitted"]
    INP["IN1-IN4 header<br/>pull-downs UNRESOLVED"]
    OA["OUT1 / OUT2"]
    OB["OUT3 / OUT4"]
  end
  J63 ==> VS
  J62 --- G
  J61 --- V5
  VS -.-> REG
  REG -.->|"only if jumper fitted"| V5
  V5 --> EN
  J3x --> INP
  OA ==>|"H-J4 mapping UNRESOLVED"| J4x
  OB ==>|"H-J4 mapping UNRESOLVED"| J4x
```


---

## 9. Motor Interconnect PCB RevA

### 9.1 Identity and validation

| Property | Value | Status |
|---|---|---|
| Source | KiCad 10.0.5 project in [`hardware/electrical/motor_interconnect_pcb/RevA/kicad/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md) | As-designed |
| Fabrication data | Gerbers, drill files and job file in `RevA/manufacturing/`, plus the archive that was sent for fabrication; archive equivalence and `SHA256SUMS` recorded in the PCB README | As-fabricated (bare boards) |
| Board | 95 × 65 mm, 2-layer, 1.6 mm FR-4, 1 oz copper, HASL; edge (0, 0)–(95, 65) mm | As-designed / As-fabricated |
| Silkscreen | "BILLIEBOT MOTOR INTERCONNECT REV A", "REQUIRES FIRMWARE: REV B", "MOTOR NANO / USB ^ JETSON", "MOTOR NANO BODY NO TALL COMPONENTS", connector labels | As-designed |
| Design checks | ERC 0 errors / 0 warnings; DRC 0 errors, 20 silkscreen-to-edge warnings (PCB README) | As-designed (verified in T02) |
| Assembly | 5 SMD 1206 capacitors hand-soldered; THT parts as per BOM (PCB README) | As-fabricated; **the installed board's assembly and inspection are not recorded** |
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
0.6 mm ≈ 1.65 A at a 10 °C rise. All exceed the expected currents (≤ 1 A per motor at the 126 rpm
datasheet stall; < 0.1 A on `+5V_LOGIC`). Micro-Fit 3.0 contacts are rated up to 5 A per circuit with
20 AWG (harness drawing H-J4). If the installed motor is a higher-current variant (datasheet B:
2.2 A stall), J6 and the `+12V` trace still have margin, but the L298 is then at its per-bridge limit.

### 9.4 Connector definitions (every pin)

Pin numbers are the manufacturer's numbers as used by the KiCad footprint. For harness numbering on
the cable side, see §18.2.

**J1 — LEFT MOTOR** (JST PH 6-pos, 2.0 mm, side entry; footprint at (6.25, 17) mm, rotated −90°)

| Pin | Net | Function | Expected motor-cable colour if the cable is pin-1-to-pin-1 (datasheet A order) | Status |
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

The motor's 6-pin order in datasheet A (motor +, encoder GND, A, B, encoder VCC, motor −) matches
J1/J2 **only if** the Pololu JST-PH cable connects pin *n* to pin *n*. A cable that reverses the
order (1↔6) would put `+5V_LOGIC` on the encoder ground and GND on its VCC. The 2026-08-25 bench test
read sensible counts on both wheels, which **indicates** (but does not prove) a pin-*n*-to-pin-*n*
cable as installed then (DX-27).

**J3 — L298 CTRL** (JST XH 4-pos, 2.5 mm, side entry; pin 1 at (67.75, 57.4) mm, marked ▽)

| Pin | Net | Nano pin | L298N header pin (as designed) | Test point |
|---|---|---|---|---|
| 1 | `IN1` | D3 (J8.10) | IN1 | TP8 |
| 2 | `IN2` | D9 (J8.4) | IN2 | TP9 |
| 3 | `IN3` | D10 (J8.3) | IN3 | TP10 |
| 4 | `IN4` | D11 (J8.2) | IN4 | TP11 |

**J4 — L298 OUT** (Molex Micro-Fit 3.0 43045-0400, 2 × 2, right angle; see §9.5)

| Pin | Pad position, top view (mm) | Row | Net | PCB destination | L298N terminal (as designed) |
|---|---|---|---|---|---|
| 1 | (53.5, 56.08) | Edge row, right | `OUT3` | J2.6 (right motor) | OUT3 |
| 2 | (50.5, 56.08) | Edge row, left | `OUT2` | J1.1 (left motor) | OUT2 |
| 3 | (53.5, 53.08) | Inner row, right | `OUT4` | J2.1 (right motor) | OUT4 |
| 4 | (50.5, 53.08) | Inner row, left | `OUT1` | J1.6 (left motor) | OUT1 |

**J5 — 12V IN** (Micro-Fit 3.0 43650-0200, 1 × 2; pin 1 at (20, 56.08) mm)

| Pin | Net | Silkscreen | Function |
|---|---|---|---|
| 1 | `+12V` | "+12V" | Battery / bus positive (motor branch) |
| 2 | `GND` | "GND" | Battery / bus return |

**J6 — L298 PWR** (Micro-Fit 3.0 43650-0300, 1 × 3; pin 1 at (37.5, 56.08) mm, square pad)

| Pin | Net | Silkscreen | L298N terminal (as designed) |
|---|---|---|---|
| 1 | `+5V_LOGIC` | "+5V LOGIC" | +5V |
| 2 | `GND` | "GND" | GND |
| 3 | `+12V` | "+12V" | +12V (VS) |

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

### 9.5 J4 ordering — design, silkscreen and harness

J4 is the only connector whose order is deliberately non-sequential, and it is the connector most
likely to be wired wrongly. Three records exist:

| Record | J4.1 | J4.2 | J4.3 | J4.4 | Status |
|---|---|---|---|---|---|
| KiCad netlist and copper (fabricated) | `OUT3` | `OUT2` | `OUT4` | `OUT1` | **As-designed / As-fabricated** |
| `firmware/README.md` check 4 | OUT3 | OUT2 | OUT4 | OUT1 | Agrees with KiCad |
| Owner design-BOM note ("final J4 harness mapping is intentionally non-sequential") and an owner note of 2026-11-21 | OUT4 | OUT1 | OUT3 | OUT2 | **Conflicts** (DX-01) |

**Finding (DX-02): the J4 silkscreen legend does not match the pad layout.** The legend printed
next to J4 is a 2 × 2 block: "OUT2 OUT3" on the upper line and "OUT1 OUT4" on the lower line (text at
y = 50.5 and 51.5 mm). On the copper, seen from the top, the inner row (y = 53.08 mm) carries
`OUT1` (pad 4, left) and `OUT4` (pad 3, right), and the edge row (y = 56.08 mm) carries `OUT2`
(pad 2, left) and `OUT3` (pad 1, right). The legend's rows are therefore inverted with respect to the
pads. **Reading the legend as a map of the pads gives exactly the owner-note mapping**
(J4.1 = OUT4, J4.2 = OUT1, J4.3 = OUT3, J4.4 = OUT2). That explains the conflict, but does not tell us
which mapping was crimped.

Effect of each possible harness (the PCB copper is fixed):

| Harness as built | Left motor | Right motor | Bridges | Hazard |
|---|---|---|---|---|
| Per KiCad (J4.1 → OUT3, J4.2 → OUT2, J4.3 → OUT4, J4.4 → OUT1) | Polarity as designed | Polarity as designed | Correct | None |
| Per legend / owner note (J4.1 → OUT4, J4.2 → OUT1, J4.3 → OUT3, J4.4 → OUT2) | **Reversed** relative to the design | **Reversed** relative to the design | Each motor still on its own bridge | No short circuit. Direction inverted relative to the as-designed nets; RevB direction would then need re-verification |
| Any mapping that mixes bridges (e.g. OUT1 and OUT3 on one motor) | — | — | **Wrong** | Motor driven by two bridges; uncontrolled behaviour. Not suggested by any record |

Because the 2026-08-25 bench test produced coherent per-wheel results (§8.3), the installed harness
did **not** mix bridges. Which of the first two rows is installed is **Unresolved** and is a
**design-blocking** owner question (OQ-14), answerable from a photograph of the L298N output terminals
(the Molex cable colours identify the J4 pins, §18.2).

**Figure S3 — J4: copper pads, silkscreen legend and harness receptacle face.**

![J4 pad, legend and receptacle mapping](figures/hardware_v2/j4_mapping.svg)

**Figure 10 — J4 mapping variants.**

```mermaid
flowchart LR
  subgraph COPPER["PCB copper - fixed"]
    P1["J4.1 net OUT3 to J2.6"]
    P2["J4.2 net OUT2 to J1.1"]
    P3["J4.3 net OUT4 to J2.1"]
    P4["J4.4 net OUT1 to J1.6"]
  end
  subgraph L298["L298N terminals"]
    O1["OUT1"]
    O2["OUT2"]
    O3["OUT3"]
    O4["OUT4"]
  end
  O3 -->|"design"| P1
  O2 -->|"design"| P2
  O4 -->|"design"| P3
  O1 -->|"design"| P4
  O4 -.->|"legend variant"| P1
  O1 -.->|"legend variant"| P2
  O3 -.->|"legend variant"| P3
  O2 -.->|"legend variant"| P4
```

### 9.6 Power circuits

**+12 V path.** J5.1 → 2.5 mm top-layer trace (38 mm total) → C5 (470 µF bulk) and C6 (100 nF)
near J5/J6, TP1 → J6.3 → L298N VS. Return: L298N GND → J6.2 → ground pour → J5.2. There is no fuse,
reverse-polarity device, switch or TVS on the board. C5's 25 V rating gives about 2 × margin over a
full 3S pack (12.6 V); motor back-EMF and regenerative pumping during braking can raise the bus, and
C5 with the battery absorbs it (DX-11 records the dependency on upstream protection).

**+5 V path.** Nano 5V pin (J7.12, `NANO_5V_RAW`) → F1 RXEF050 → `+5V_LOGIC` → C3 (10 µF) and C4
(100 nF) near F1 → TP2 → J6.1 (L298N +5V) and, via C1/C2 at the motor connectors, J1.5 / J2.5
(encoder VCC). F1 protects the Nano's 5 V rail (and therefore the Jetson USB port) from a fault in the
harnesses or on the L298N module. Hold current is 0.5 A; trip current is 1.0 A. Because the Nano's own
USB supply is limited to roughly 0.5 A, F1 protects against hard shorts rather than moderate overloads.

**Direction of 5 V.** `+5V_LOGIC` is *sourced* by the Nano. If the L298N module's 5 V regulator is
enabled (5V-EN jumper fitted), the module regulator also drives J6.1. Its ≈ 5.0 V output is higher
than the Nano's ≈ 4.6 V rail, so the module would then supply the encoders and, through F1, the Nano's
5 V rail. The Nano's USB Schottky diode blocks back-feed into the Jetson's USB VBUS, so the
consequence is a changed power architecture rather than immediate damage: the Nano and encoders
stay powered from the battery whenever VS is present, even with USB unplugged. This contradicts the
design intent "Nano powered only from Jetson USB" (V1 record) and is **Unresolved** (DX-13, OQ-12).

### 9.7 Test points

Positions are pad centres in board coordinates (mm, origin at the top-left corner as drawn in
Figure S2, y downward). The "nominal value" column is the as-designed expectation, for use in a
future, separately authorized commissioning procedure; **it is not a request to measure anything**.

| TP | Net | Silk label | Position (mm) | Nominal value when powered (as designed) | Use |
|---|---|---|---|---|---|
| TP1 | `+12V` | "+12V" | (13.5, 45.5) | Battery voltage, 9.0–12.6 V | Motor-power presence and isolation |
| TP2 | `+5V_LOGIC` | "+5V" | (32.5, 37) | ≈ 4.4–4.6 V (USB-derived; §6.5.1) | Logic supply margin (DX-12) |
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
| Pull-downs on IN1–IN4 | Inputs float whenever the Nano is not running RevB `setup()` (unpowered, reset, bootloader, USB enumeration, flashing). With ENA/ENB jumpered, a floating input may move a motor | CD-023, F-47, DX-10 |
| Firmware-controlled enable (ENA/ENB) | Bridges cannot be disabled by the Nano; "stop" is brake via IN pins | DX-10 |
| Independent motor-power cutoff | Isolation depends on connector disconnection or an upstream switch | OD-02, §19 |
| 12 V fuse / reverse polarity | Upstream protection is mandatory | DX-11 |
| Battery divider | Motor Nano A0 (J7.4) is unconnected; the divider is on the Sensor Nano | §12, DX-04 |
| External encoder pull-ups | Relies on the encoder module's own pull-ups (1 kΩ in datasheet B) and the Nano internal pull-ups (≈ 20–50 kΩ) | F-47 (design baseline MF-3 recommended 10 kΩ) |
| Motor suppression capacitors | Design BOM notes place 100 nF off board, across each motor | OQ-19 |

---

## 10. Motor Nano pin allocation

All 30 Nano pins. "Socket" is the PCB socket pin; "Net" is the PCB net; "RevB" is the firmware use.

| Nano pin | ATmega328P | Socket | Net | PCB destination | RevB firmware use | Direction | Electrical | Status / note |
|---|---|---|---|---|---|---|---|---|
| D13 | PB5 / SCK | J7.1 | — | — | `LEFT_MOTOR_ENABLE`, written HIGH (vestigial) | (input + pull-up) | On-board LED | Unrouted; vestigial write (DX-20) |
| 3V3 | — | J7.2 | — | — | — | — | Clone-dependent 3.3 V source, low current | Unused |
| AREF | AREF | J7.3 | — | — | — (DEFAULT reference = AVcc) | — | — | Unused |
| A0 | PC0 / ADC0 | J7.4 | — | — | `a 0` reads it on request from `base_bridge` | Input | **Floating** | **Unconnected; not battery voltage** (DX-04) |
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
| D12 | PB4 / MISO | J8.1 | — | — | `RIGHT_MOTOR_ENABLE`, written HIGH (vestigial) | (input + pull-up) | — | Unrouted (DX-20); candidate EN pin (Proposed) |
| D11 | PB3 / OC2A / MOSI | J8.2 | `IN4` | J3.4, TP11 | `RIGHT_MOTOR_FORWARD` | Output, PWM Timer2 ≈ 490 Hz | 5 V logic | As-designed. Toggled by ICSP programming |
| D10 | PB2 / OC1B | J8.3 | `IN3` | J3.3, TP10 | `RIGHT_MOTOR_BACKWARD` | Output, PWM Timer1 ≈ 490 Hz | 5 V logic | As-designed |
| D9 | PB1 / OC1A | J8.4 | `IN2` | J3.2, TP9 | `LEFT_MOTOR_BACKWARD` | Output, PWM Timer1 ≈ 490 Hz | 5 V logic | As-designed |
| D8 | PB0 | J8.5 | — | — | — | — | — | Spare; candidate EN pin (Proposed) |
| D7 | PD7 / PCINT23 | J8.6 | `ENC_R_B` | J2.4, TP7 | Right encoder B, `PCINT2_vect` | Input, pull-up | 5 V logic | As-designed |
| D6 | PD6 / PCINT22 | J8.7 | `ENC_R_A` | J2.3, TP6 | Right encoder A | Input, pull-up | 5 V logic | As-designed |
| D5 | PD5 / OC0B | J8.8 | — | — | — | — | — | Spare; candidate EN pin (Proposed) |
| D4 | PD4 | J8.9 | — | — | — | — | — | Spare; candidate EN pin (Proposed) |
| D3 | PD3 / OC2B | J8.10 | `IN1` | J3.1, TP8 | `LEFT_MOTOR_FORWARD` | Output, PWM Timer2 ≈ 490 Hz | 5 V logic | As-designed |
| D2 | PD2 / INT0 | J8.11 | — | — | — | — | — | Spare; candidate EN pin (Proposed) |
| GND | GND | J8.12 | `GND` | Ground pour | — | — | — | As-designed |
| RST | PC6 | J8.13 | — | — | — | — | — | Unused |
| D0/RX | PD0 / RXD | J8.14 | — | — | USB serial (on-board CH340) | — | — | Unrouted (in use on the Nano itself) |
| D1/TX | PD1 / TXD | J8.15 | — | — | USB serial | — | — | Unrouted (in use on the Nano itself) |

Interrupt and timer usage: Timer0 (millis), Timer1 (D9/D10 PWM), Timer2 (D3/D11 PWM); `PCINT1`
(left encoder), `PCINT2` (right encoder). 4× quadrature decoding via a lookup table. RevB enables the
internal pull-ups on all four encoder inputs.

**Proposed (not authorized):** if an enable-control rework is approved (§19.3), drive ENA/ENB from
two spare pins chosen from D2, D4, D5, D8, D12 (never D13, which the bootloader toggles), with
external pull-downs so the bridges are disabled whenever RevB is not running.

---

## 11. Sensor Nano assembly

### 11.1 Composition

| Element | Item | Evidence | Status |
|---|---|---|---|
| MCU | Arduino Nano V3 (CH340), `sensor_nano.ino` | Sensor Nano README; Sheet N03 | As-built |
| Carrier | PTSolns NTEA-SM screw-terminal adapter | Sheet N02 | As-built (Sheet); which terminals are used is Unresolved |
| Divider | Owner perfboard (breadboard-style strips: rows 1–17, strips A–E and F–J) with R_TOP and R_BOTTOM | Owner board images (soldering guide and labelled view) | As-built |
| IMU | DFRobot SEN0253 | Sensor Nano README; CAD | As-designed (CAD position) |
| Host link | USB to Jetson (README) or Pi (deployment profile) | — | **Unresolved** |

No formal schematic of the Sensor Nano exists. The schematic below is **derived** from the owner's
soldering guide, the labelled board image and the wiring images; it is **As-built (derived)** and must
be confirmed by the owner (OQ-23).

### 11.2 Derived divider-board layout

Perfboard coordinates are written `pb:<strip><row>` to distinguish them from PCB connector names.

| Element | Perfboard position | Node |
|---|---|---|
| Terminal 1, position a | pb:J6 | +12 V bus positive (in) → row 6 right strip |
| Terminal 1, position b | pb:J8 | 12 V bus GND (in) → row 8 right strip |
| R_TOP ("50 kΩ", measured 46.73 kΩ) | pb:G6 – pb:E6 | Row 6 right → row 6 left (midpoint) |
| R_BOTTOM (10 kΩ, measured 9.94 kΩ) | pb:C6 – pb:C10 | Midpoint → row 10 left |
| Terminal 2, position a | pb:A6 | Midpoint → Sensor Nano A0 |
| Terminal 2, position b | pb:A8 | Unused (row 8 left) |
| Terminal 3, position a | pb:A10 | Row 10 left → Sensor Nano GND |
| Terminal 3, position b | pb:A12 | Row 12 left → IMU GND |
| Jumper 1 | pb:E10 – pb:F8 | Row 10 left (Nano GND) ↔ row 8 right (bus GND) |
| Jumper 2 | pb:D12 – pb:H8 | Row 12 left (IMU GND) ↔ row 8 right (bus GND) |

Result: Sensor Nano GND, IMU GND and the bus/battery negative are one node on this board.

**Figure 11 — Sensor Nano assembly, derived schematic (As-built, derived; owner confirmation required).**

```mermaid
flowchart LR
  BP["+12 V bus<br/>terminal 1a"] --> RT["R_TOP<br/>46.73 k measured"]
  RT --> MID["Midpoint<br/>row 6 left"]
  MID --> RB["R_BOTTOM<br/>9.94 k measured"]
  RB --> G10["Row 10 left"]
  MID -->|"terminal 2a"| A0["Sensor Nano A0"]
  G10 -->|"terminal 3a"| NG["Sensor Nano GND"]
  BG["12 V bus GND<br/>terminal 1b"] --> R8["Row 8 right"]
  G10 -->|"jumper 1"| R8
  IG["IMU GND<br/>terminal 3b"] -->|"jumper 2"| R8
  N5["Sensor Nano 5V"] --> IV["SEN0253 VCC"]
  NG --> IGND["SEN0253 GND"]
  A4["Sensor Nano A4"] <-->|"SDA"| ID["SEN0253 D / SDA"]
  A5["Sensor Nano A5"] -->|"SCL"| IC["SEN0253 C / SCL"]
  USB["Sensor Nano USB"] -.->|"host UNRESOLVED"| HOST["Jetson or Pi"]
```

### 11.3 Sensor Nano pin table

| Nano pin | ATmega328P | Connected to | Function | Direction | Electrical | Status |
|---|---|---|---|---|---|---|
| A0 | PC0 / ADC0 | Divider midpoint (perfboard terminal 2a) | Battery voltage | Analog in | 1.58–2.21 V for 9.0–12.6 V; source impedance 8.2 kΩ | As-built (images) |
| A4 | PC4 / SDA | SEN0253 D/SDA | I²C data | Bidirectional | 100 kHz; module pull-ups 10 kΩ to VCC | As-built (images) |
| A5 | PC5 / SCL | SEN0253 C/SCL | I²C clock | Output | 100 kHz | As-built (images) |
| 5V | +5 V rail | SEN0253 VCC | Module supply | Source | ≈ 4.57 V | As-built (images) |
| GND | GND | Perfboard terminal 3a; SEN0253 GND | Ground; tied to bus GND on the perfboard | — | — | As-built (derived) |
| D0 / D1 | PD0 / PD1 | On-board CH340 | USB serial 115200 | — | — | As-designed (firmware) |
| USB | — | Host (Unresolved) | Power and data | — | 5 V | Unresolved |
| All other pins | — | Not used by `sensor_nano.ino` | — | — | — | Unused |

If the divider is absent, the README requires a temporary 10 kΩ pull-down on A0 so the ADC reads a
defined 0 V.

### 11.4 Firmware facts (As-designed, `sensor_nano.ino`)

| Item | Value |
|---|---|
| Serial | 115200 baud; ASCII records with CRC framing |
| Records | `I` IMU 50 Hz; `M` magnetometer 10 Hz; `B` battery (raw averaged ADC count) 5 Hz; `P` pressure 2 Hz; `S` status 1 Hz |
| I²C | 100 kHz, 25 ms timeout |
| BNO055 | 0x28, NDOF fusion mode, default axis map (P1); no remap in firmware |
| BMP280 | 0x76, normal mode, oversampling ×2 (temperature) / ×16 (pressure), IIR filter ×16, standby 63 ms |
| Battery ADC | One `analogRead(A0)` per loop (≈ 112 µs), averaged over the record period; **no `analogReference()` call ⇒ reference = AVcc** |
| Conversion to volts | Not in firmware: the host applies the divider ratio and ADC reference |


---

## 12. Battery voltage measurement

### 12.1 Three distinct paths

The project's records describe three different battery-measurement paths. They are often
conflated. Only one of them physically exists in V2.

| Path | Hardware | Software | Status |
|---|---|---|---|
| **BM-A: Sensor Nano A0** | Perfboard divider (R_TOP 46.73 kΩ / R_BOTTOM 9.94 kΩ measured) → Sensor Nano A0; reference AVcc | `sensor_nano.ino` `B` record → host conversion (bench: `sensor_bench.yaml` ratio 6.0, reference 5.0) | Hardware **As-built** (images) and **Experimentally verified** (#44, UT-BAT-02); not in any production launch |
| **BM-B: Motor Nano A0** | **None.** J7.4 (A0) is unconnected on PCB RevA | `base_bridge.py` sends `a 0` every `battery_read_interval_sec`, converts with ratio 6.0 (`base_driver.yaml`) and a hard-coded 5.0 V reference | Software **As-configured** and operational in `jetson.launch.py`; hardware **absent** ⇒ reads a floating pin (DX-04) |
| **BM-C: V1 single-Nano A7** | 10 kΩ / 3.3 kΩ divider → A7 (V1 Master Wiring Schematic Rev A) | V1 firmware | **Historical**; not present in V2 |

**Figure 12 — Battery-measurement paths.**

```mermaid
flowchart LR
  BAT["Battery +"] -.->|"bus, terminal 1a"| DIV["Divider board<br/>46.73 k / 9.94 k"]
  DIV -->|"BM-A"| SA0["Sensor Nano A0"]
  SA0 --> SFW["sensor_nano.ino<br/>B record 5 Hz"]
  SFW -.->|"host UNRESOLVED"| SBR["Sensor Nano bridge<br/>bench only"]
  SBR -.-> BS["/battery_state"]
  NC["Nothing connected<br/>J7.4 NC"] -->|"BM-B"| MA0["Motor Nano A0<br/>FLOATING"]
  MA0 --> MFW["RevB 'a 0' reply"]
  MFW --> BB["base_bridge<br/>ratio 6.0, ref 5.0"]
  BB --> BS
  V1["V1 10 k / 3.3 k to A7"] -.->|"BM-C Historical"| X["not present in V2"]
  BS --> MIS["mission SAFE logic"]
```

**Ownership** (which publisher of `/battery_state` is authoritative) is an owner/software decision
tracked in issue #44 (OQ-10). The hardware fact that constrains it: **only BM-A has a divider.**
BM-B can be made valid only by adding a divider to Motor Nano A0, which needs a hardware change
(Proposed options in §12.6).

### 12.2 Divider calculation

Measured values (issue #44): R_TOP ≈ 46.73 kΩ, R_BOTTOM ≈ 9.94 kΩ, so

- ratio *k* = (46.73 + 9.94) / 9.94 = **5.7012**;
- Thevenin source resistance seen by A0 = 46.73 ∥ 9.94 = **8.20 kΩ** (below the ATmega328P's
  recommended maximum of 10 kΩ for the ADC source);
- full-scale battery voltage = AVcc × *k* = 4.573 × 5.7012 = **26.1 V**;
- one ADC count (AVcc / 1024 = 4.466 mV at A0) = **25.5 mV** of battery voltage.

| Battery (V) | Meaning | A0 (V) | ADC count (AVcc 4.573 V) | Divider current (µA) | Dissipation (mW) | Host reading with ratio 6.0 and reference 5.0, 1024-count full scale (V) |
|---|---|---|---|---|---|---|
| 9.0 | 3.0 V/cell floor | 1.579 | 353.5 | 159 | 1.43 | 10.36 |
| 9.9 | Critical (3.3 V/cell) | 1.737 | 388.8 | 175 | 1.73 | 11.39 |
| 10.5 | Low (3.5 V/cell) | 1.842 | 412.4 | 185 | 1.95 | 12.08 |
| 11.1 | Nominal | 1.947 | 436.0 | 196 | 2.17 | 12.77 |
| 12.6 | Full | 2.210 | 494.9 | 222 | 2.80 | 14.50 |

The nominal design (50 kΩ / 10 kΩ, ratio 6.0) would give 2.100 V at 12.6 V. A measured 46.73 kΩ is
6.5 % below 50 kΩ, outside a 5 % tolerance but 0.6 % from the E12 value 47 kΩ. The fitted part is
probably a 47 kΩ resistor labelled "50 kΩ" in the guide. This does not matter for calibration,
because the measured value is what counts (DX-06).

### 12.3 Consequence of the current configuration (safety-relevant)

With the configured ratio 6.0 and reference 5.0 V applied to the measured hardware (ratio 5.7012,
AVcc 4.573 V), the host **over-reads** the battery by a factor of 6.0 × 5.0 / (5.7012 × 4.573) =
**1.151 (+15.1 %)**, taking full scale as 1024 counts (`base_bridge.py` divides by 1023, which gives 1.152). Both errors act in the same direction, as issue #44 states.

- The **low** threshold (10.5 V configured) would trip at a true **9.13 V** (3.04 V/cell).
- The **critical** threshold (9.9 V configured) would trip at a true **8.60 V** (2.87 V/cell),
  below the conventional 3.0 V/cell LiPo floor.

So the configured values are **non-conservative**: they would let the pack be over-discharged
before SAFE mode. This is a **software input** (DX-05) and must be resolved through the Option C+
calibration workflow (§20), not by editing protected files. It applies to BM-A; BM-B has no valid
reading at all.

### 12.4 Uncertainty (indicative)

| Contribution | Assumed value | Effect on battery reading at 11.1 V |
|---|---|---|
| Resistor measurement (meter not recorded; assumed ± 0.5 % each) | ratio ± ≈ 0.6 % | ± 0.07 V |
| AVcc characterization (assumed ± 1 % if measured in situ) | ± 1 % | ± 0.11 V |
| AVcc drift with USB VBUS and Nano load (USB VBUS can range 4.75–5.25 V at the source) | up to several % if not re-characterized | up to ± 0.5 V |
| ADC absolute accuracy (ATmega328P ± 2 LSB) | ± 2 counts | ± 0.05 V |
| Quantization (reduced by averaging) | ± 0.5 count | ± 0.01 V |
| **Combined (root-sum-square, with in-situ AVcc characterization)** | | **≈ ± 0.15 V** |

This is consistent with the commissioning plan's provisional measurement uncertainty
*U*<sub>meas</sub> = 0.20 V. It holds **only if AVcc is characterized on the installed host port**:
an AVcc-referenced measurement inherits every change in the USB supply. All figures here are
estimates for design; they are not accepted calibration.

### 12.5 Fault behaviour

| Condition | Effect | Severity |
|---|---|---|
| Sensor Nano unpowered, battery connected | A0 is driven through 8.2 kΩ from ≈ 2.2 V into the input clamp diode: ≈ 0.2 mA injected into the unpowered Nano | Low (within commonly accepted injection levels); a design note |
| Divider ground open (R_BOTTOM end disconnected) | A0 sees the battery through 46.73 kΩ: clamp current ≈ 0.16 mA; reading full-scale | Low electrically; reading invalid (host must detect) |
| Midpoint wire open | A0 floats (unless a pull-down is fitted) | Reading invalid |
| R_TOP feed open | A0 reads ≈ 0 V | Reading looks like a dead battery: would trigger SAFE (fail-safe direction) |
| Ground loop via USB | Return currents share the divider/Sensor Nano ground (§6.6) | Reading noise and offset; verify at commissioning |

### 12.6 Design options for BM-B (Proposed, not authorized)

1. Keep BM-A as the only battery measurement and make the Sensor Nano path authoritative (#44).
   No hardware change; requires production integration of the Sensor Nano (#43).
2. Add a second divider to Motor Nano A0 (flying lead to J7.4, or a PCB RevB). Requires a hardware
   change, its own calibration and its own verification.
3. Either way, prefer a ratiometric or fixed reference: the ATmega328P internal 1.1 V reference
   (with a divider of ≈ 13:1 for a 12.6 V maximum) removes the USB-supply dependence at the cost of
   resolution. This is a design option for the owner, not a recommendation to change working hardware.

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
| Connectors | P1 Gravity I²C: 1 SDA, 2 SCL, 3 GND, 4 VCC. P2 9-pin header (via 220 Ω): GND, VCC, nBOOT, RST, INT, I2C_ADDR, PS2, PS1, BL_IND (order as read from the drawing; to be confirmed) | As-designed |
| Owner guidance | Leave NBOOT, RST, INT, I2C_ADDR, PS1, PS2, BL_IND at their defaults (unconnected) | As-built (images) |
| Datasheet folder | Contains a "BMP388" datasheet, but the module carries a BMP280 | Documentation discrepancy (DX-19) |

### 13.2 Wiring

**Figure 13 — IMU wiring (As-built per owner wiring image).**

```mermaid
flowchart LR
  subgraph SN["Sensor Nano"]
    V5["5V"]
    GN["GND"]
    SDA["A4 SDA"]
    SCL["A5 SCL"]
  end
  subgraph IMU["SEN0253"]
    VCC["VCC to LP5907 3.3 V"]
    G["GND"]
    D["D / SDA"]
    C["C / SCL"]
    BNO["BNO055 at 0x28"]
    BMP["BMP280 at 0x76"]
  end
  V5 --> VCC
  GN --- G
  SDA <--> D
  SCL --> C
  D --- BNO
  D --- BMP
  C --- BNO
  C --- BMP
```

| Sensor Nano | SEN0253 | Signal | Status |
|---|---|---|---|
| 5V | VCC | Supply ≈ 4.57 V | As-built (image) |
| GND | GND (also jumpered to bus GND on the perfboard, §11.2) | Ground | As-built (derived) |
| A4 | D / SDA | I²C data | As-built (image) |
| A5 | C / SCL | I²C clock | As-built (image) |

Which physical connector is used (Gravity 4-pin P1 or the header P2) is **Unresolved** (OQ-23).

### 13.3 Mounting and frames

- CAD `imu_link`: (0.1615, −0.099, 0.0256) m, yaw −π/2 (As-designed).
- Firmware applies no axis remap (BNO055 default P1). `sensor_bench.yaml` uses `frame_convention:
  bno055_native`; the fusion world frame is not yet verified (BLK-14).
- The physical orientation of the module relative to the chassis (which edge faces forward, which
  side faces up) is **Unresolved** (OQ-24). It determines whether the CAD yaw of −π/2 describes the
  real sensor axes. Verification is a future commissioning step (DX-30).
- `use_imu: false` in `base_driver.yaml` (As-configured): the IMU is not used by the base today.

---

## 14. Perception sensors

| Sensor | Host / interface | Power | Frame (CAD) | Configured | Status |
|---|---|---|---|---|---|
| RPLidar A1M8 | Jetson, USB via the dev-kit CP2102 adapter and 7-pin cable; UART 115200 at 3.3 V logic inside | 5 V from USB: scanner 4.9–5.5 V, 300–350 mA working, 500–600 mA start; motor 5 V ≈ 100 mA (up to 9 V for > 5.5 Hz) | `laser_frame` (0.134, 0, 0.218) | `lidar.yaml`: by-id CP2102 path (serial "0001" is the factory default; unique only while one CP2102 is present), 115200, `Standard` mode, angle compensation | As-designed; As-configured |
| OAK-D Lite (AF) | Jetson, USB-C USB 3 | VBUS 5 V (max 5.25 V; absolute 3.5–5.5 V); 2.5 W idle, 4–6 W typical, ≤ 1.5 A. Manufacturer recommends a Y-adapter when the host port supplies only 900 mA | `oakd_link` (0.26387, 0, 0.11980), pitch 5°; stereo baseline 75 mm | `perception.yaml`: on-camera YOLOv8n blob, 5 Hz, confidence 0.5 | As-designed; As-configured. Bench UT-OAK-01 PASS (4.97 Hz) |
| MLX90640 55° (Adafruit) | Pi, I²C bus 1, 0x33 | 3.3–5 V in, regulated to 3.3 V on the breakout (level-shifted); < 23 mA | `thermal_link` (0.26160, 0, 0.14785), pitch 5° | `perception.yaml`: refresh 8 Hz (code), publish 4 Hz, dog band 30–40 °C | As-designed; As-configured. Physical connection Unresolved (V1: Pi pins 1/3/5/6) |
| Pi Camera Module 3 NoIR | — | — | — | `noir_cam_node` still present in `perception.yaml` | **Excluded** (D-2, 2026-11-30) |

Electrical points for the design:

1. **Jetson USB load.** OAK-D Lite (≤ 1.5 A) and the lidar (≈ 0.45 A working, ≈ 0.7 A at start),
   plus the Motor Nano (≈ 0.1 A), and possibly the Sensor Nano, share the Jetson's USB supply.
   The carrier's per-port and total USB current limits are not established in the available evidence
   (OQ-31, future verification). A brown-out on the Jetson USB rail would reset the Motor Nano (and
   therefore float the L298N inputs, §19).
2. **Lidar supply.** The dev-kit USB adapter powers both the scanner core and the motor from USB 5 V;
   the core's 20–50 mV ripple limit makes a shared, noisy 5 V supply undesirable.
3. **Thermal on the Pi I²C bus 1.** The bus is shared with nothing else in the evidence. The Pi has
   on-board 1.8 kΩ pull-ups to 3.3 V; the breakout is level-shifted.

**Figure 14 — Perception sensor attachment.**

```mermaid
flowchart LR
  LIDAR["RPLidar A1M8<br/>UART 3.3 V"] -->|"7-pin cable"| CP["CP2102 adapter"]
  CP -->|"USB 115200"| J["Jetson"]
  OAK["OAK-D Lite"] -->|"USB-C USB 3<br/>up to 1.5 A"| J
  MLX["MLX90640 55 deg<br/>0x33"] -.->|"I2C bus 1<br/>connection UNRESOLVED"| P["Pi 5"]
  NOIR["Pi Camera 3 NoIR<br/>EXCLUDED D-2"] -.-x P
```

---

## 15. Audio

| Item | Evidence | Status |
|---|---|---|
| ReSpeaker XVF3800 USB 4-mic array (with case) on the Pi | `audio.yaml` (device name substring `XVF3800`, 16 kHz, 2 input channels, classification channel 1); `mic_link` in CAD | As-designed (CAD); As-configured |
| XVF3800 power policy | `audio.yaml`: LED ring and on-board amplifier not used; settings are volatile, read-before-write; mic-mute never written | As-configured (software) |
| Connection | USB-C (UAC 2.0). V1: via an Adafruit mini USB hub to the Pi | Direct or via hub **Unresolved** (OQ-29) |
| Variant | The variant without the XIAO ESP32S3 runs USB firmware by default; the XIAO variant needs I²S firmware | Variant Unresolved (USB variant assumed by configuration) |
| Speaker output | `audio.yaml` states the speaker path is a separate MAX98357A I²S amplifier; V1 design: Pi 5 I²S → MAX98357A → 3 W speaker; SPH0645 microphone as spare | **Unresolved** for V2: not in CAD (OQ-28) |
| Bench | UT-AUD-01 FAIL (input clipping); DT-AUD-01 smoke test; DT-AUD-02 deferred | Software/configuration input |

**Figure 15 — Audio chain.**

```mermaid
flowchart LR
  MICS["4 PDM MEMS mics"] --> XVF["XVF3800 DSP<br/>AEC, beamforming, DoA"]
  XVF -->|"USB-C UAC 2.0"| HUB["USB hub<br/>UNRESOLVED"]
  HUB -.-> PI["Raspberry Pi 5"]
  XVF -.->|"direct USB<br/>alternative"| PI
  PI -.->|"I2S UNRESOLVED"| AMP["MAX98357A class D<br/>V1 Historical"]
  AMP -.-> SPK["Speaker<br/>V1: 3 W"]
```

---

## 16. Network

| Item | Evidence | Status |
|---|---|---|
| Jetson ↔ Pi middleware | CycloneDDS with a static peer list and multicast disabled (`cyclonedds.xml`); interface auto-detected | As-configured |
| Jetson radio | Developer-kit M.2 Key E wireless module (fitted module not recorded) | Unresolved |
| Pi radio | On-board Wi-Fi | As-designed |
| Router | GL.iNet GL-SFT1200: 5 V / 3 A USB-C input, < 6 W. V1 wiring record: **stays off the robot** | **Unresolved** for V2 (OQ-27) |
| Wired link Jetson ↔ Pi | None evidenced | Unresolved |
| Addresses | DHCP reservations are used per the installation guide. **No addresses are reproduced in this document** | — |

**Figure 16 — Network.**

```mermaid
flowchart LR
  J["Jetson<br/>Wi-Fi module"] -.->|"Wi-Fi"| R["Router GL-SFT1200<br/>V1: off-robot<br/>V2 UNRESOLVED"]
  P["Pi 5<br/>Wi-Fi"] -.->|"Wi-Fi"| R
  R -.-> DEV["Developer host<br/>Foxglove, SSH"]
  J <-.->|"CycloneDDS static peers<br/>no multicast"| P
```


---

## 17. Master connectivity table

Every electrical connection in the evidence, one row per conductor-level connection. Chains are
followed end to end (Nano pin → socket → net → connector → harness → device). Columns:

- **Dir.** — direction of signal or conventional power flow, A → B, B → A, or ↔.
- **Electrical** — level, rate or current.
- **Status** — the vocabulary of §1.3. A link whose harness or upstream wiring is unrecorded is
  **Unresolved**, even when both ends are known.

### 17.1 Motor control (IN1–IN4)

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-001 | Motor Nano | D3 | PCB socket | J8.10 | `IN1` | A → B | 5 V logic, PWM ≈ 490 Hz (Timer2 OC2B) | As-designed | RevB `motor_driver.h`; KiCad |
| C-002 | PCB | J8.10 | PCB | J3.1, TP8 | `IN1` | A → B | 0.3 mm trace | As-designed | KiCad netlist |
| C-003 | PCB | J3.1 | Harness H-J3 | wire 1 (JST XH contact 1) | `IN1` | A → B | 24 AWG class | As-designed (selection); As-built Unresolved | Design BOM notes; am-2993 |
| C-004 | Harness H-J3 | wire 1, 0.1" female | L298N | IN1 header pin | `IN1` | A → B | — | **Unresolved** | firmware README check 4 |
| C-005 | Motor Nano | D9 | PCB socket | J8.4 | `IN2` | A → B | PWM ≈ 490 Hz (Timer1 OC1A) | As-designed | RevB; KiCad |
| C-006 | PCB | J8.4 | PCB | J3.2, TP9 | `IN2` | A → B | 0.3 mm | As-designed | KiCad |
| C-007 | PCB | J3.2 | L298N | IN2 (via H-J3 wire 2) | `IN2` | A → B | — | **Unresolved** (harness) | — |
| C-008 | Motor Nano | D10 | PCB socket | J8.3 | `IN3` | A → B | PWM ≈ 490 Hz (Timer1 OC1B) | As-designed | RevB; KiCad |
| C-009 | PCB | J8.3 | PCB | J3.3, TP10 | `IN3` | A → B | 0.3 mm | As-designed | KiCad |
| C-010 | PCB | J3.3 | L298N | IN3 (via H-J3 wire 3) | `IN3` | A → B | — | **Unresolved** (harness) | — |
| C-011 | Motor Nano | D11 | PCB socket | J8.2 | `IN4` | A → B | PWM ≈ 490 Hz (Timer2 OC2A) | As-designed | RevB; KiCad |
| C-012 | PCB | J8.2 | PCB | J3.4, TP11 | `IN4` | A → B | 0.3 mm | As-designed | KiCad |
| C-013 | PCB | J3.4 | L298N | IN4 (via H-J3 wire 4) | `IN4` | A → B | — | **Unresolved** (harness) | — |
| C-014 | L298N | ENA, ENB | L298N | module +5V | Enable | — | Jumpers | **Unresolved** (assumed fitted by RevB) | firmware README check 5 |

Full chain example (C-001 → C-004): **D3 → J8.10 → `IN1` (TP8) → J3.1 → H-J3 wire 1 → L298N IN1**.
The last link is Unresolved until the harness is confirmed (OQ-13).

### 17.2 Motor outputs

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-020 | L298N | OUT1 | Harness H-J4 | wire to J4.4 (design: green) | `OUT1` | A → B | ≤ 1 A typ. motor current (≤ 2.2 A worst variant) | **Unresolved** (DX-01) | KiCad; Molex 2014400088 |
| C-021 | L298N | OUT2 | Harness H-J4 | wire to J4.2 (design: yellow) | `OUT2` | ↔ | as C-020 | **Unresolved** | as C-020 |
| C-022 | L298N | OUT3 | Harness H-J4 | wire to J4.1 (design: brown) | `OUT3` | ↔ | as C-020 | **Unresolved** | as C-020 |
| C-023 | L298N | OUT4 | Harness H-J4 | wire to J4.3 (design: white) | `OUT4` | ↔ | as C-020 | **Unresolved** | as C-020 |
| C-024 | PCB | J4.4 | PCB | J1.6 | `OUT1` | ↔ | 1.5 mm trace | As-designed | KiCad |
| C-025 | PCB | J4.2 | PCB | J1.1 | `OUT2` | ↔ | 1.5 mm | As-designed | KiCad |
| C-026 | PCB | J4.1 | PCB | J2.6 | `OUT3` | ↔ | 1.5 mm | As-designed | KiCad |
| C-027 | PCB | J4.3 | PCB | J2.1 | `OUT4` | ↔ | 1.5 mm | As-designed | KiCad |
| C-028 | PCB | J1.6 | Left motor | motor terminal (datasheet A: white, motor −) via H-J1 pin 6 | `OUT1` | ↔ | motor | As-designed; cable mapping Unresolved (DX-27) | KiCad; datasheet A |
| C-029 | PCB | J1.1 | Left motor | motor terminal (red, motor +) via H-J1 pin 1 | `OUT2` | ↔ | motor | as C-028 | as C-028 |
| C-030 | PCB | J2.6 | Right motor | motor terminal (white) via H-J2 pin 6 | `OUT3` | ↔ | motor | as C-028 | as C-028 |
| C-031 | PCB | J2.1 | Right motor | motor terminal (red) via H-J2 pin 1 | `OUT4` | ↔ | motor | as C-028 | as C-028 |
| C-032 | Left motor | terminals | Suppression capacitor | 100 nF across terminals | — | — | — | **Unresolved** (OQ-19) | Design BOM notes |
| C-033 | Right motor | terminals | Suppression capacitor | 100 nF | — | — | — | **Unresolved** | as C-032 |

Full chain (design): **L298N OUT1 → H-J4 (green) → J4.4 → `OUT1` → J1.6 → H-J1 pin 6 → left motor**.

### 17.3 Encoders

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-040 | Left encoder | channel A (yellow?) | PCB | J1.3 via H-J1 pin 3 | `ENC_L_A` | A → B | 0 / 5 V; open collector with 1 kΩ pull-up if datasheet B applies | As-designed; colour and output type Unresolved | KiCad; F-47 |
| C-041 | PCB | J1.3 | Motor Nano | A4 (J7.8), TP4 | `ENC_L_A` | A → B | PCINT1; internal pull-up | As-designed | KiCad; RevB |
| C-042 | Left encoder | channel B | PCB | J1.4 | `ENC_L_B` | A → B | as C-040 | as C-040 | as C-040 |
| C-043 | PCB | J1.4 | Motor Nano | A5 (J7.9), TP5 | `ENC_L_B` | A → B | PCINT1 | As-designed | KiCad; RevB |
| C-044 | Right encoder | channel A | PCB | J2.3 | `ENC_R_A` | A → B | as C-040 | as C-040 | as C-040 |
| C-045 | PCB | J2.3 | Motor Nano | D6 (J8.7), TP6 | `ENC_R_A` | A → B | PCINT2 | As-designed | KiCad; RevB |
| C-046 | Right encoder | channel B | PCB | J2.4 | `ENC_R_B` | A → B | as C-040 | as C-040 | as C-040 |
| C-047 | PCB | J2.4 | Motor Nano | D7 (J8.6), TP7 | `ENC_R_B` | A → B | PCINT2 | As-designed | KiCad; RevB |
| C-048 | PCB | J1.5 / J2.5 | Encoders | VCC (blue) | `+5V_LOGIC` | A → B | ≈ 4.4–4.6 V | As-designed | KiCad |
| C-049 | PCB | J1.2 / J2.2 | Encoders | GND (black) | `GND` | — | — | As-designed | KiCad |

Full chain: **left encoder A → H-J1 pin 3 → J1.3 → `ENC_L_A` (TP4) → J7.8 → A4 (PC4, PCINT12)**.

### 17.4 PCB power and ground

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-060 | Bus (+) | terminal (Unresolved) | Harness H-J5 | free end | `+12V` | A → B | 9.0–12.6 V, ≤ ≈ 3 A | **Unresolved** | — |
| C-061 | Harness H-J5 | circuit 1 | PCB | J5.1 | `+12V` | A → B | Micro-Fit 3.0 | As-designed (connector); As-built Unresolved | KiCad; Molex 2147501021 |
| C-062 | PCB | J5.1 | PCB | J6.3, C5.1, C6.1, TP1 | `+12V` | A → B | 2.5 mm trace | As-designed | KiCad |
| C-063 | PCB | J6.3 | L298N | +12V (VS) via H-J6 circuit 3 | `+12V` | A → B | ≤ ≈ 2.5 A | As-designed; harness Unresolved | KiCad; Molex 2147501031 |
| C-064 | Bus (−) | terminal (Unresolved) | PCB | J5.2 via H-J5 circuit 2 | `GND` | B → A (return) | ≤ ≈ 3 A | **Unresolved** | — |
| C-065 | PCB | J6.2 | L298N | GND via H-J6 circuit 2 | `GND` | B → A (return) | motor return | As-designed; harness Unresolved | KiCad |
| C-066 | Jetson | USB port (Unresolved) | Motor Nano | Mini-USB | USB VBUS, D+/D−, GND | ↔ | 5 V, USB 2.0 full speed | As-designed (CAD/launch); port Unresolved | `base_driver.yaml` |
| C-067 | Motor Nano | 5V | PCB | J7.12 → F1.1 | `NANO_5V_RAW` | A → B | ≈ 4.6 V, < 0.1 A | As-designed | KiCad |
| C-068 | PCB | F1.2 | PCB | J6.1, J1.5, J2.5, C1–C4, TP2 | `+5V_LOGIC` | A → B | 0.6 mm trace | As-designed | KiCad |
| C-069 | PCB | J6.1 | L298N | +5V via H-J6 circuit 1 | `+5V_LOGIC` | A → B (B → A if 5V-EN fitted) | 24–36 mA (L298 VSS) | As-designed; jumper state Unresolved | KiCad; DX-13 |
| C-070 | Motor Nano | GND | PCB | J7.14, J8.12 (ground pour, TP3) | `GND` | — | — | As-designed | KiCad |

Full chain: **Jetson USB VBUS → Nano USB diode → Nano 5V → J7.12 → F1 → `+5V_LOGIC` (TP2) → J6.1 →
H-J6 circuit 1 → L298N +5V**.

### 17.5 Battery, power distribution and computers

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-080 | Battery | + lead (connector Unresolved) | Main fuse | in | BAT+ | A → B | up to ≈ 7 A est. | **Unresolved** | V1 design (Historical) |
| C-081 | Main fuse | out | Master switch | in | BAT+ | A → B | — | **Unresolved** | V1 |
| C-082 | Master switch | out | Distribution bus | + | +12 V bus | A → B | — | **Unresolved** | V1 |
| C-083 | Battery | − lead | Bus ground / star point | — | GND | B → A | — | **Unresolved** | V1 |
| C-084 | Bus | + (branch fuse) | Jetson | DC barrel centre | +12 V bus | A → B | 9.0–12.6 V, ≈ 1–3 A | **Unresolved** | V1: 10 A |
| C-085 | Bus | − | Jetson | DC barrel sleeve | GND | B → A | — | **Unresolved** | — |
| C-086 | Bus | + (branch fuse) | EP-0225 | DC jack centre (3.5 × 1.35 mm, centre +) | +12 V bus | A → B | ≈ 0.5–2.5 A | **Unresolved** | EP-0225 datasheet; V1: 5 A |
| C-087 | Bus | − | EP-0225 | DC jack sleeve | GND | B → A | — | **Unresolved** | — |
| C-088 | EP-0225 | 5 V output | Pi 5 | power input | 5.15 V | A → B | ≤ 5 A | As-designed (CAD stack); mechanism per manufacturer | EP-0225 datasheet |
| C-089 | Bus | + | Divider board | terminal 1a (pb:J6) | +12 V bus | A → B | 0.16–0.22 mA | As-built (images); bus terminal Unresolved | Owner images |
| C-090 | Bus | − | Divider board | terminal 1b (pb:J8) | GND | — | — | As-built (images) | Owner images |

### 17.6 Sensor Nano

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-100 | Divider board | terminal 2a (midpoint, pb:A6) | Sensor Nano | A0 | `BAT_SENSE` (name used here) | A → B | 1.58–2.21 V | As-built (images) | Owner images; firmware |
| C-101 | Divider board | terminal 3a (pb:A10) | Sensor Nano | GND | GND | — | — | As-built (images) | Owner images |
| C-102 | Divider board | terminal 3b (pb:A12) | SEN0253 | GND | GND | — | — | As-built (derived) | Owner images |
| C-103 | Sensor Nano | 5V | SEN0253 | VCC | +5 V | A → B | ≈ 4.57 V, ≈ 15 mA | As-built (image) | IMU wiring image |
| C-104 | Sensor Nano | GND | SEN0253 | GND | GND | — | — | As-built (image) | IMU wiring image |
| C-105 | Sensor Nano | A4 | SEN0253 | D / SDA | SDA | ↔ | I²C 100 kHz | As-built (image) | IMU wiring image |
| C-106 | Sensor Nano | A5 | SEN0253 | C / SCL | SCL | A → B | I²C 100 kHz | As-built (image) | IMU wiring image |
| C-107 | Host (Jetson or Pi) | USB port | Sensor Nano | Mini-USB | USB | ↔ | 115200 baud | **Unresolved** | README vs deployment profile |

### 17.7 Perception, audio and network

| ID | A | Pin A | B | Pin B | Net / signal | Dir. | Electrical | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| C-120 | RPLidar A1 | 7-pin interface (PH1.25) | CP2102 adapter | 7-pin | UART, 5 V, motor | ↔ | 115200; 5 V | As-designed (dev kit) | A1M8 datasheet |
| C-121 | CP2102 adapter | USB | Jetson | USB port (Unresolved) | USB | ↔ | ≈ 0.45–0.7 A | As-configured (port by-id) | `lidar.yaml` |
| C-122 | OAK-D Lite | USB-C | Jetson | USB 3 port (Unresolved) | USB 3 | ↔ | ≤ 1.5 A | As-configured | `perception.yaml`; install guide |
| C-123 | MLX90640 breakout | VIN | Pi | 3V3 (V1: header pin 1) | 3.3 V | A ← B | < 23 mA | **Unresolved** (V1 Historical) | V1 wiring PDF |
| C-124 | MLX90640 breakout | SDA | Pi | SDA1 (V1: pin 3) | I²C bus 1 | ↔ | 0x33 | **Unresolved** (V1 Historical); bus As-configured | `perception.yaml` |
| C-125 | MLX90640 breakout | SCL | Pi | SCL1 (V1: pin 5) | I²C bus 1 | A ← B | — | **Unresolved** | V1 |
| C-126 | MLX90640 breakout | GND | Pi | GND (V1: pin 6) | GND | — | — | **Unresolved** | V1 |
| C-127 | ReSpeaker XVF3800 | USB-C | Pi | USB (direct or hub) | USB audio | ↔ | — | As-configured; path Unresolved | `audio.yaml` |
| C-128 | Pi | I²S pins | Amplifier | I²S in | I²S | A → B | — | **Unresolved** | `audio.yaml`; V1 |
| C-129 | Amplifier | output | Speaker | terminals | audio | A → B | V1: 3 W | **Unresolved** | V1 |
| C-130 | Jetson | Wi-Fi | Network | — | DDS | ↔ | — | As-configured | `cyclonedds.xml` |
| C-131 | Pi | Wi-Fi | Network | — | DDS | ↔ | — | As-configured | `cyclonedds.xml` |

### 17.8 Completeness check

| Check | Result |
|---|---|
| Every PCB RevA net (16) appears in §17 | **Yes**: `+12V` (C-061–C-063), `GND` (C-064, C-065, C-049, C-070), `NANO_5V_RAW` (C-067), `+5V_LOGIC` (C-068, C-069, C-048), `IN1`–`IN4` (C-001–C-013), `OUT1`–`OUT4` (C-020–C-031), `ENC_*` (C-040–C-047) |
| Every connected PCB connector pin (J1 6, J2 6, J3 4, J4 4, J5 2, J6 3, J7 4, J8 7 = 36 pins) and test point (TP1–TP11) | **36 / 36** pins and **11 / 11** test points listed |
| Unconnected socket pins | 19 (J7: 11, J8: 8), listed in §9.3 and §10 |
| Every Motor Nano pin used by RevB | D3, D9, D10, D11, A4, A5, D6, D7: **8 / 8** on the PCB. D12, D13 written by RevB but unrouted (DX-20). A0 read on request, unrouted (DX-04) |
| Every Sensor Nano pin used by `sensor_nano.ino` | A0, A4, A5 (+ USB): **3 / 3** |
| Every device in §3 has at least one connection row | **Yes**, except HW-25 (excluded) and HW-26 (mechanical) |
| Connection rows in §17 | **80** (IDs C-001…C-131, numbered in blocks, not contiguous) |
| …of which fully established (As-designed, As-configured or As-built, with no unresolved attribute) | **40** |
| …of which Unresolved in at least one attribute (status, an end point or a harness) | **40** (38 with an Unresolved status, 2 with an unresolved end point) |

The Unresolved rows are concentrated in three places: the harness terminations at the L298N
(C-003/004, C-007, C-010, C-013, C-014, C-020–C-023), everything upstream of J5 (C-060, C-064,
C-080–C-087), and host-side attachments (C-066 port, C-107, C-121–C-129).

---

## 18. Cables and harnesses

### 18.1 Harness list

Colours are recorded **only** where a manufacturer drawing states them. No installed colour is
verified. "Cut" means the double-ended cable is presumed to have been cut to terminate at screw
terminals; this is not recorded.

| ID | From | To | Cable (selection record) | Conductors | Length | Termination at far end | Status |
|---|---|---|---|---|---|---|---|
| H-J1 | PCB J1 | Left motor 6-pin JST PH | Pololu #5644, JST PH 6-pin female–female, 24 AWG | 6 | 16 cm | Motor's own JST PH header | Selection As-designed; pin-*n*-to-pin-*n* **Unresolved** (DX-27) |
| H-J2 | PCB J2 | Right motor | as H-J1 | 6 | 16 cm | as H-J1 | as H-J1 |
| H-J3 | PCB J3 | L298N IN1–IN4 header | AndyMark am-2993, JST XHP-4 to split 0.1" female leads; vendor colours red / black / yellow / green | 4 | Not recorded | 0.1" female housings on the module's IN pins | Selection As-designed; wire-to-IN mapping **Unresolved** (OQ-13) |
| H-J4 | PCB J4 | L298N OUT1–OUT4 screw terminals | Molex 2451320405, Micro-Fit 3.0 4-circuit overmolded, socket–socket, 4 × 20 AWG, 5 A, 300 VAC; drawing 2014400088 colours: **circuit 1 brown, 2 yellow, 3 white, 4 green** (1:1 end to end) | 4 | 500 mm (before cutting) | Screw terminals (ferrules per BOM notes) | Selection As-designed; termination **Unresolved** (DX-01, OQ-14) |
| H-J5 | PCB J5 | +12 V bus | Molex 2147501021, Micro-Fit 3.0 SR 2-circuit receptacle–receptacle | 2 | 150 mm | Bus terminal | Unresolved (OQ-20) |
| H-J6 | PCB J6 | L298N +5V / GND / +12V terminals | Molex 2147501031, 3-circuit | 3 | 150 mm | Screw terminals | Unresolved (OQ-20) |
| H-SN | Sensor Nano / divider / IMU | — | Loose wires on screw terminals | — | — | — | As-built (images); colours Unresolved |
| H-USB-MN | Jetson | Motor Nano | USB A to Mini-B | 4 + shield | — | — | Unresolved (port) |
| H-USB-SN | Host | Sensor Nano | USB A to Mini-B | 4 + shield | — | — | Unresolved (host) |
| H-USB-LID | Jetson | CP2102 adapter | USB | — | — | — | Unresolved (port) |
| H-USB-OAK | Jetson | OAK-D Lite | USB 3, USB-C | — | — | Y-adapter? | Unresolved (OQ-32) |
| H-BAT | Battery | Main fuse / distribution | Battery leads (V1: 16 AWG main) | 2 | — | — | **Unresolved** |
| H-PWR-J | Bus | Jetson barrel | — | 2 | — | 5.5 × 2.5 mm class barrel (dev kit) | **Unresolved** |
| H-PWR-P | Bus | EP-0225 | — | 2 | — | 3.5 × 1.35 mm barrel, centre + | **Unresolved** |

### 18.2 Mating-face and wire-side numbering

Connector pin numbers are moulded on the housing and appear mirrored depending on the view. This
document always uses the **manufacturer's circuit number**, which is the same on the PCB header and on
the mating receptacle (a header pin *n* mates with receptacle cavity *n*).

| Connector | Rule | Notes |
|---|---|---|
| J4 / H-J4 (Micro-Fit 3.0, 2 × 2) | Receptacle **mating-face** view (Molex drawing 2014400088, latch at the bottom): circuit 2 top-left, circuit 1 top-right, circuit 4 bottom-left, circuit 3 bottom-right. Seen from the **wire side**, left and right swap: circuit 1 top-left, 2 top-right, 3 bottom-left, 4 bottom-right | Colours identify circuits without needing the view: brown = 1, yellow = 2, white = 3, green = 4 (per drawing, installed cable unverified) |
| J5 / J6 (Micro-Fit 3.0, 1 row) | Circuit 1 is at the square pad on the PCB; the PCB silkscreen gives the function for each pad (J6 reads "+12V GND +5V LOGIC" left to right = circuits 3, 2, 1) | Receptacle numbering per Molex drawing |
| J3 / H-J3 (JST XH) | PCB pin 1 is marked ▽ on the silkscreen; the cable's housing has a moulded pin-1 mark | Split leads at the far end carry no numbers: colour is the only identifier |
| J1, J2 / H-J1, H-J2 (JST PH) | Both cable ends are female housings; whether pin 1 maps to pin 1 depends on how the cable was made | Safety-relevant (encoder VCC/GND), DX-27 |

**Required J4 terminations (As-designed), in colour terms** — for the record and for the owner's
comparison with OQ-14; not an instruction to re-terminate:

| H-J4 colour (drawing) | J4 circuit | PCB net | L298N terminal (as designed) | Legend-variant terminal |
|---|---|---|---|---|
| Brown | 1 | `OUT3` | **OUT3** | OUT4 |
| Yellow | 2 | `OUT2` | **OUT2** | OUT1 |
| White | 3 | `OUT4` | **OUT4** | OUT3 |
| Green | 4 | `OUT1` | **OUT1** | OUT2 |

If the cable was cut and only one end is in use, the colours still identify the circuits, because
the drawing defines a 1:1 cable with the same colour on both ends.

**Figure 17 — Motor-PCB harness set.**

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
  J1 ---|"H-J1 Pololu 5644<br/>16 cm, mapping UNRESOLVED"| ML["Left motor"]
  J2 ---|"H-J2 Pololu 5644"| MR["Right motor"]
  J3 ---|"H-J3 am-2993 split leads<br/>colour to IN UNRESOLVED"| LIN["L298N IN header"]
  J4 ---|"H-J4 Molex 2451320405<br/>brown yellow white green"| LOUT["L298N OUT terminals"]
  J5 ---|"H-J5 Molex 2147501021"| BUS["+12 V bus<br/>UNRESOLVED"]
  J6 ---|"H-J6 Molex 2147501031"| LPWR["L298N power terminals"]
```

---

## 19. Electrical safety

### 19.1 Motor power isolation rule (preserved)

The rule in [`firmware/README.md`](../../firmware/README.md#motor-power-isolation-rule) applies
unchanged. In summary (the README is authoritative):

1. Motor power (VMOT: the 12 V feed to J5/J6 and the L298N) must be **electrically isolated** during
   any unverified startup, reset, bootloader execution, USB enumeration or firmware installation.
   Isolation means the 12 V motor supply is disconnected, not just that no command is sent.
2. Suspending the wheels is an additional precaution during an explicitly authorized motor test, not a
   substitute for electrical isolation.
3. Motor power may be applied only after the hardware configuration (the eight physical checks) and
   the safe electrical states (verified RevB running, inputs driven LOW, auto-stop active) are
   established and recorded under the applicable commissioning procedure.
4. Pin-map compatibility between firmware and schematic is not physical qualification.

RevA Motor Nano firmware must never be used on PCB RevA (it is hazardous there; see the README's
incompatibility table).

### 19.2 Can the V2 hardware implement the isolation rule?

| Means of isolating VMOT | Exists? | Assessment |
|---|---|---|
| Unplug J5 (12 V into the PCB) | Yes (As-designed) | Isolates the PCB's `+12V` and the L298N VS. Micro-Fit 3.0 is not intended as a load-break device: disconnect only with the motors stopped. Leaves `+5V_LOGIC` and the encoders powered from USB, as intended |
| Unplug J6 (power into the L298N) | Yes (As-designed) | Isolates the L298N only. With the 5V-EN jumper fitted, the module regulator also loses its input |
| Upstream motor-branch switch or fuse removal | **Not evidenced** in V2 (V1 had a master switch and a 10 A L298N branch fuse) | Unresolved (OQ-06) |
| Battery disconnect | Yes | Removes power from everything, including the computers |
| Firmware-controlled enable | **No**: ENA/ENB are jumpered | Not available on RevA |
| Independent cutoff / emergency stop | **No** | OD-02 open |

**Conclusion.** The rule *can* be implemented with the V2 hardware, but only by **connector
disconnection (J5 or J6) or battery disconnection**. There is no switch, contactor or enable path that
lets the motors be isolated while the computers run, and there is no emergency stop. This satisfies
the rule procedurally but is a **design deficiency** for routine operation (DX-10).

### 19.3 Hazards and controls

**Figure 18 — Motor-power and input states.** States in which the L298N inputs are not driven by
RevB must coincide with VMOT isolated.

```mermaid
stateDiagram-v2
  [*] --> Isolated: J5 or J6 unplugged
  Isolated --> Isolated: Nano reset, bootloader, USB enumeration, flashing
  Isolated --> Armed: recorded checks done, RevB running, inputs LOW, auto-stop active
  Armed --> Driving: host sends m or o command
  Driving --> Armed: auto-stop after 500 ms without a command
  Armed --> Hazard: Nano reset or USB re-open with VMOT present
  Driving --> Hazard: Nano reset or USB brown-out with VMOT present
  Hazard --> Isolated: disconnect J5 / J6 or battery
  note right of Hazard
    IN1-IN4 float, ENA/ENB jumpered:
    uncommanded motion possible
  end note
```

| ID | Hazard | Cause | Existing control | Status | Proposed control (not authorized) |
|---|---|---|---|---|---|
| SH-01 | Uncommanded motion at power-up or reset | IN1–IN4 have no pull-downs; ENA/ENB jumpered; the Nano does not drive the pins during reset, bootloader (≈ 1–2 s), enumeration or flashing | Isolation rule (procedural) | Design deficiency (DX-10) | Pull-downs on IN1–IN4 (module side or a PCB revision); EN driven by spare Nano pins with pull-downs; independent motor cutoff |
| SH-02 | Reset on serial-port open | The CH340 Nano auto-resets when the host asserts DTR (opening the port), which re-enters SH-01 with VMOT present | None in hardware | Software input (§24) | Host keeps the port open; motor power applied only after RevB is running; or disable auto-reset (hardware change) |
| SH-03 | ICSP programming toggles D11 (`IN4`) and D12/D13 | ICSP uses MOSI/MISO/SCK | Isolation rule covers firmware installation | As-designed | Program only with VMOT isolated |
| SH-04 | Runaway under closed loop | Encoder sign and motor direction disagree (e.g. J4 rebuilt with the other mapping) | RevB auto-stop (500 ms) only stops when commands stop; PID drives to `MAX_PWM` | Future verification | Direction/sign check per firmware README check 8 after any harness change |
| SH-05 | Battery short circuit / fire | High-C LiPo; no V2 main fuse evidenced | V1 design had a 20 A main fuse | Unresolved | Main fuse with adequate breaking capacity, close to the battery; LiPo handling per manufacturer |
| SH-06 | Motor-branch overcurrent | No fuse on the PCB | V1: 10 A branch fuse | Unresolved | Motor-branch fuse sized to the wire and the L298N |
| SH-07 | Encoder reverse supply | JST-PH cable reversed (1↔6) | Bench counts suggest correct as of 2026-08 | Future verification (DX-27) | Continuity record of H-J1/H-J2 |
| SH-08 | Back-feed of `+5V_LOGIC` | L298N 5V-EN jumper fitted | V1 record: removed | Unresolved (DX-13) | Record the jumper state; keep removed |
| SH-09 | Over-discharge | Battery reading +15 % high with current configuration; Motor Nano A0 floating | None | Software input (DX-04, DX-05) | Calibrated, single authoritative battery path (#44) |
| SH-10 | L298N overheating | Up to ≈ 6 W dissipation at double stall | Module heat sink (variant Unresolved) | Unresolved | Confirm heat sink and airflow; stall detection in software |
| SH-11 | Ground-loop currents in USB / divider grounds | Multiple return paths (§6.6) | None | Future verification (DX-22) | Defined star point; dedicated return conductors |

### 19.4 Proposed independent motor-power cutoff (OD-02)

Recorded as a **Proposed** requirement for owner decision (OQ-33); no hardware change is authorized
by this document. A minimal solution consists of:

1. a switched or fused **motor branch** upstream of J5 (manual switch, or a relay/MOSFET controlled by
   an emergency-stop circuit), so that VMOT can be isolated without unplugging connectors and while
   the computers stay powered; and
2. **defined input states**: pull-downs on IN1–IN4, or ENA/ENB driven from spare Nano pins with
   pull-downs (§10), so that the bridges are disabled whenever RevB is not running.


---

## 20. Configuration and calibration parameters

The calibration architecture is **Option C+** ([`tools/calibration/README.md`](../../tools/calibration/README.md)):
`temporary_override > accepted_calibration > nominal`. Each parameter has a single nominal owner.
The in-file calibration slots in `geometry.yaml` are retained and **must remain `null`**
(owner decision 2026-12-01). **No accepted calibration exists, and this document populates none.**
The "evidence-based candidate" column lists values that a future acceptance procedure may examine;
they are not accepted and must not be copied into configuration.

**Figure 19 — Calibration precedence (Option C+).**

```mermaid
flowchart LR
  OV["temporary_override<br/>outside Git, must expire"] -->|"highest"| EFF["Effective value<br/>runtime integration deferred"]
  AC["accepted_calibration<br/>none accepted yet"] --> EFF
  NOM["nominal<br/>single owner file"] -->|"lowest"| EFF
  GEO["geometry.yaml calibration slots"] -.->|"must stay null"| X["not used"]
```

| ID | Parameter | Nominal owner (file / key) | Nominal | Units | Evidence-based candidate (not accepted) | Accepted calibration | Status |
|---|---|---|---|---|---|---|---|
| CP-01 | Wheel radius | `geometry.yaml` drive geometry | 0.034 | m | — | none | As-designed |
| CP-02 | Wheel separation | `geometry.yaml` (copy in `base_driver.yaml` 0.31) | 0.310 | m | — (`base_bridge.py` code default 0.298 is superseded) | none | As-designed; DX-07 |
| CP-03 | Encoder counts per wheel revolution | `base_driver.yaml` `encoder_ticks_per_rev` | 2000.0 | counts/rev | ≈ 1970 bench hint (count basis unrecorded); 1980 if 11 PPR × 1:45 | none | As-configured; Unresolved (DX-08) |
| CP-04 | Battery divider ratio | `base_driver.yaml` `battery_divider_ratio` (Motor Nano path); `sensor_bench.yaml` `divider_ratio` (bench) | 6.0 | — | 5.7012 (#44; applies to the BM-A divider) | none | As-configured; DX-05 |
| CP-05 | ADC reference voltage | Code literal 5.0 in `base_bridge.py`; `sensor_bench.yaml` `adc_reference_voltage` | 5.0 | V | 4.573 (Sensor Nano AVcc, bench path only; host-port dependent) | none | As-configured; DX-05 |
| CP-06 | IMU mounting orientation | `geometry.yaml` `imu_link` | rpy (0, 0, −π/2) | rad | — (physical orientation Unresolved) | none | As-designed; DX-30 |
| CP-07 | Per-wheel motor and encoder signs | `base_driver.yaml` (4 signs) | all +1.0 | — | RevB negates the left encoder internally; post-RevB behaviour unverified | n/a | As-configured |
| CP-08 | Host PID rate | `base_driver.yaml` `pid_rate_hz` | 30 | Hz | Firmware frame is 33 ms ⇒ 30.303 Hz (+1.01 % speed bias) | n/a | As-configured; DX-09 |
| CP-09 | Motor Nano serial port | `base_driver.yaml` | by-id CH340 path, 57600 | — | by-path recommended (two CH340s) | n/a | As-configured; DX-14 |
| CP-10 | Lidar serial port | `lidar.yaml` | by-id CP2102 path, 115200 | — | — | n/a | As-configured |
| CP-11 | Battery cells / thresholds | `base_driver.yaml` | 3 cells; low 10.5 V; critical 9.9 V | V | — | n/a | As-configured |
| CP-12 | Battery analog pin | `base_driver.yaml` `battery_pin` | 0 (Motor Nano A0) | — | Motor Nano A0 is unconnected | n/a | As-configured; DX-04 |
| CP-13 | IMU use by the base | `base_driver.yaml` `use_imu` | false | — | — | n/a | As-configured |
| CP-14 | Thermal I²C | `perception.yaml` | bus 1, 0x33 | — | — | n/a | As-configured |
| CP-15 | Audio device selection | `audio.yaml` | substring `XVF3800`, 16 kHz, 2 channels | — | — | n/a | As-configured |
| CP-16 | Firmware constants (Motor Nano) | RevB source | 57600 baud; PID_RATE 30 (33 ms); AUTO_STOP 500 ms; MAX_PWM 255 | — | — | n/a | As-designed |

Rows CP-01 to CP-06 are the calibration-capable parameters in `parameter_registry.yaml`. The others are
configuration facts listed for completeness; their values change only through ordinary reviewed
configuration changes, which this document does not make.

---

## 21. Verification evidence

| ID | Evidence | What it establishes | Date | Status | Reference |
|---|---|---|---|---|---|
| EV-01 | KiCad ERC / DRC on RevA | Schematic and layout rule-clean (20 silk-to-edge warnings) | 2026-12 (T02) | As-designed (verified) | PCB README |
| EV-02 | Netlist export (`kicad-cli` 10.0.5) used for §9 and §17 | Pin-level connectivity of RevA | 2026-12-01 | As-designed | This document |
| EV-03 | Fabrication archive equivalence and `SHA256SUMS` | Committed Gerbers equal the archive sent for fabrication | 2026-12 (T02) | As-fabricated | PCB README |
| EV-04 | Motor bench test, firmware `d3224f0`, robot with PCB | Channel assignment (A = left, B = right); direction per pin for the harness then installed; encoders produce counts on both sides | 2026-08-25 | Experimentally verified (pre-RevB) | Rev2 plan §5.1 |
| EV-05 | Divider resistance measurement | R_TOP ≈ 46.73 kΩ, R_BOTTOM ≈ 9.94 kΩ; AVcc ≈ 4.573 V on the Sensor Nano bench path | 2026-08 | Experimentally verified; **raw data not in repository** (F-35) | Issue #44 |
| EV-06 | UT-BAT-02 | SAFE-mode propagation from a battery reading (logic, not accuracy) | 2026-08 | Experimentally verified | Issue #44; IMU/battery bench plan |
| EV-07 | Sensor bench campaign | UT-OAK-01 PASS (4.97 Hz); UT-OAK-02 qualified PASS; UT-THM-01 PASS (3.932 Hz); UT-THM-02 characterization PASS (+10.72 °C target bias, numeric fail); DT-THM-01 FAIL (7.84 % false positives); UT-AUD-01 FAIL (clipping) | 2026-08-14 | Experimentally verified (sensor function, not wiring) | `BillieBot_Sensor_Bench_Test_Results.md` |
| EV-08 | IPC-2221 trace capacity, divider and kinematics calculations | Design margins | 2026-12-01 | Analysis | Appendix C |
| EV-09 | RevB firmware on hardware | — | — | **Not performed** | firmware README |
| EV-10 | Harness continuity (H-J1…H-J6) | — | — | **Not performed / not recorded** | — |
| EV-11 | As-built power distribution | — | — | **Not recorded** (issue #53 open) | #53 |
| EV-12 | Installed PCB inspection and assembly | — | — | **Not recorded** | — |
| EV-13 | `+5V_LOGIC` voltage under load | — | — | **Not performed** (DX-12) | — |
| EV-14 | IMU orientation | — | — | **Not performed** (BLK-14, DX-30) | — |
| EV-15 | Software regression at the baseline (CAD suite, calibration, deployment, kinematics, PCB checks) | Repository consistency, not hardware | 2026-12-01 | Verified (software) | EBR-CA closeout |

---

## 22. Discrepancies

Classification (one per item): **design info** (a fact the design must record), **as-built** (needs
an owner record of what is installed), **design deficiency** (the design falls short of a
requirement), **future verification** (resolvable only by a later authorized test), **software
input** (software or configuration must accommodate it).

| ID | Discrepancy | Evidence | Classification | Impact | Resolution path |
|---|---|---|---|---|---|
| DX-01 | J4 harness mapping: KiCad (1 = OUT3, 2 = OUT2, 3 = OUT4, 4 = OUT1) vs owner notes (1 = OUT4, 2 = OUT1, 3 = OUT3, 4 = OUT2) | KiCad; design BOM notes; owner note 2026-11-21 | **as-built** | Motor polarity relative to the design; RevB direction validity | OQ-14 (photo) |
| DX-02 | J4 silkscreen legend rows inverted relative to the pads; reading it as a pad map yields the DX-01 owner-note mapping | KiCad silkscreen text positions vs pad positions | **design deficiency** (documentation on the board) | Mis-termination risk for any future harness | Record; correct in any future PCB revision |
| DX-03 | Battery identity and size: OVONIC 5000 mAh 120C, 187 × 46 × 26.25 mm (CAD) / 154 × 43 × 26 mm (Sheet) vs Venom 4000 mAh 20C (V1, interim renders) | CAD; Sheet; V1 | **as-built** | Fuse breaking capacity, connector, endurance, mass | OQ-05 |
| DX-04 | Motor Nano A0 unconnected on RevA, but `base_bridge` reads it as battery voltage | KiCad; `base_driver.yaml`; #44 | **software input** | Operational battery state is meaningless | #44 ownership decision (OQ-10) |
| DX-05 | Configured ratio 6.0 / reference 5.0 vs measured 5.7012 / 4.573: +15.1 % over-read, non-conservative thresholds | #44; configuration | **software input** | Over-discharge risk | Option C+ acceptance for the chosen path |
| DX-06 | R_TOP nominal "50 kΩ" vs measured 46.73 kΩ (likely a 47 kΩ part) | Owner images; #44 | **design info** | None if the measured value is used | Record only |
| DX-07 | `base_bridge.py` default `wheel_separation` 0.298 vs approved 0.310 (configuration overrides to 0.31) | Code; CAD | **software input** | Wrong odometry if the parameter file is not loaded | Software design |
| DX-08 | Encoder cpr: configured 2000; bench hint ≈ 1970; datasheet A implies 1496–1632 | Config; Rev2 plan; datasheet | **future verification** | Odometry scale, speed command scale | OQ-16, OQ-18; commissioning measurement |
| DX-09 | Host `pid_rate_hz` 30 vs firmware frame 30.303 Hz | Config; RevB source | **software input** | +1.01 % speed bias | Software design |
| DX-10 | No IN pull-downs, EN hard-jumpered, no independent motor cutoff | KiCad; firmware README; OD-02 | **design deficiency** | Uncommanded motion when the Nano is not running RevB | OQ-33 (decision); isolation rule meanwhile |
| DX-11 | No fuse or reverse-polarity protection on the PCB; upstream protection not evidenced for V2 | KiCad; #53 | **as-built** | Fault energy from the battery | OQ-06 |
| DX-12 | `+5V_LOGIC` ≈ 4.4–4.6 V vs L298 VSS minimum 4.5 V | Architecture; #44 AVcc; ST datasheet | **design deficiency** (potential) | L298 logic operation not guaranteed | Commissioning measurement at TP2 |
| DX-13 | L298N 5V-EN regulator jumper state unknown; back-feed of `+5V_LOGIC` if fitted | firmware README check 5; CD-024 | **as-built** | Power architecture differs from design intent | OQ-12 |
| DX-14 | Two CH340 Nanos produce the same `/dev/serial/by-id` name | BLK-09; configuration | **software input** | Wrong device opened | Use `/dev/serial/by-path` (OQ-31 gives the ports) |
| DX-15 | Sensor Nano host: Jetson (README) vs not established (deployment profile) | Sensor Nano README; `profiles.yaml` | **as-built** | Host allocation, USB load, ground path | OQ-03 |
| DX-16 | Router on or off the robot | V1 wiring record | **as-built** | Power budget, mass, network design | OQ-27 |
| DX-17 | `noir_cam_node` still configured although NoIR is excluded (D-2) | `perception.yaml` | **software input** | Node may start and fail | Software design |
| DX-18 | Speaker amplifier referenced by `audio.yaml` but absent from CAD and V2 records | `audio.yaml`; CAD | **as-built** | Audio output path undefined | OQ-28 |
| DX-19 | Datasheet folder holds a BMP388 datasheet; the module carries a BMP280 | SEN0253 drawing; firmware | **design info** | Wrong reference data | Record only |
| DX-20 | RevB writes D12/D13 HIGH (vestigial enable pins, unrouted; no `pinMode`) | RevB source; KiCad | **design info** | None on RevA (pull-ups only) | Record only (no firmware change) |
| DX-21 | V1 Pi branch fuse differs between design §4.2 and IBD-02 | #53 | **as-built** | V2 Pi branch protection unknown | OQ-06 |
| DX-22 | Multiple ground return paths through USB cables and the divider ground | KiCad; owner images | **future verification** | Noise or offset on the ADC and I²C; current in thin conductors | Commissioning; Proposed star point |
| DX-23 | Hardware records (cable drawings, datasheets, images) are outside Git | F-48 | **design info** | Traceability | Owner decision on what to import (not done here, by instruction) |
| DX-24 | Jetson case size: 122 × 102 × 45 (CAD) vs 122 × 95 × 45 (Sheet) | CAD; Sheet | **design info** | None electrically | Record only |
| DX-25 | Pi 5 / EP-0225 sizes differ between CAD and Sheet | CAD; Sheet | **design info** | None electrically | Record only |
| DX-26 | L298N, Sensor Nano stack, divider, amplifier, router, distribution and harnesses are not in CAD | CAD | **design info** | Mass properties and placement incomplete | Owner decision (CAD changes are out of scope) |
| DX-27 | JST-PH motor cables: pin-*n*-to-pin-*n* mapping unrecorded | Cable selection; bench counts indicate correct | **future verification** | Reverse encoder supply if wrong | OQ-17 |
| DX-28 | Serial-port open resets the Motor Nano (DTR), floating the inputs | CH340 Nano design | **software input** | Re-entry into SH-01 | Software design; isolation rule |
| DX-29 | Off-board motor suppression capacitors: fitted or not | Design BOM notes | **as-built** | EMI into encoders and USB | OQ-19 |
| DX-30 | IMU physical orientation vs CAD yaw −π/2 | CAD; BLK-14 | **future verification** | Wrong heading if fused | OQ-24; commissioning |
| DX-31 | Jetson barrel input range is reported (9–20 V) from NVIDIA support statements citing the carrier specification; the specification itself is not in the owner archive | Web sources (§23) | **future verification** | Low-battery margin of the Jetson supply (9.0 V pack floor vs 9 V input minimum) | Obtain SP-11324-001; confirm |

---

## 23. References

**Repository (at `284df1e`)**

- [`hardware/electrical/motor_interconnect_pcb/RevA/`](../../hardware/electrical/motor_interconnect_pcb/RevA/README.md) — KiCad source, fabrication data, README
- [`firmware/README.md`](../../firmware/README.md) — compatibility matrix, physical checks, Motor power isolation rule
- [`firmware/motor_nano/RevB/`](../../firmware/motor_nano/RevB/README.md) — Motor Nano firmware RevB
- [`firmware/sensor_nano/`](../../firmware/sensor_nano/README.md) — Sensor Nano firmware and wiring notes
- [`hardware/geometry/`](../../hardware/geometry/README.md) — approved CAD-to-ROS geometry, component list, mass properties
- `billiebot_ws/src/billiebot_description/config/geometry.yaml` — protected geometry (read only)
- `billiebot_ws/src/billiebot_base/config/base_driver.yaml`; `billiebot_ws/src/billiebot_base/billiebot_base/base_bridge.py`
- `billiebot_ws/src/billiebot_bringup/config/lidar.yaml`, `cyclonedds.xml`; launch files `jetson.launch.py`, `pi.launch.py`
- `billiebot_ws/src/billiebot_perception/config/perception.yaml`; `billiebot_ws/src/billiebot_audio/config/audio.yaml`
- `billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml`
- [`tools/calibration/README.md`](../../tools/calibration/README.md) — Option C+ calibration layers
- [`tools/deployment/README.md`](../../tools/deployment/README.md), [`tools/deployment/profiles.yaml`](../../tools/deployment/profiles.yaml) — host allocation evidence
- [`tools/kinematics/README.md`](../../tools/kinematics/README.md) — differential-drive arithmetic
- [`BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`](../../BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md) — §5.1 bench evidence; F-, OD-, BLK- items
- [`docs/md/BillieBot_System_Design.md`](../md/BillieBot_System_Design.md) — V1 design (Historical)
- [`docs/md/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md`](../md/BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md); [`docs/md/BillieBot_Sensor_Bench_Test_Results.md`](../md/BillieBot_Sensor_Bench_Test_Results.md); [`docs/md/MEASURE_ME.md`](../md/MEASURE_ME.md); [`docs/md/INSTALLATION_AND_SETUP.md`](../md/INSTALLATION_AND_SETUP.md)
- GitHub issues #19, #43, #44, #45, #46, #47, #49, #50, #52, #53, #55, #57 (read only; not modified)

**Owner local archive (outside Git; not imported)**

- Motor-PCB design BOM notes and paper trail; Molex cable drawings (2014400088 and the J5/J6 cable drawings); Pololu #5644 and AndyMark am-2993 product data
- Sensor Nano board images: soldering guide, labelled view, bench wiring and IMU wiring images
- Owner parameter spreadsheet `BillieBot_Gazebo_Component_Parameters.xlsx` (2026-11-27)
- V1 PDFs: "BillieBot Master Wiring Schematic" Rev A (2026-07-12), "BillieBot Physical Layout Schematic" (2026-07-17)
- Interim CAD renders "V2 Robot pics" (2026-09)

**Manufacturer documentation**

- STMicroelectronics, *L298 Dual Full-Bridge Driver* datasheet
- Arduino, *Nano* user manual and Nano V3.3 reference schematic
- Microchip, *ATmega328P* datasheet (ADC source impedance, accuracy)
- Littelfuse, RXEF series PTC (RXEF050: 0.5 A hold, 1.0 A trip)
- JGA25-371 gearmotor datasheets (126 rpm at 12 V variant; Seeed 114090047 variant)
- DFRobot SEN0253 electrical drawing V1.0; Bosch BNO055 and BMP280 datasheets
- NVIDIA, *Jetson Orin Nano Series Modules* datasheet DS-11105-001 v1.7; *Jetson Orin Nano Developer Kit Carrier Board Specification* SP-11324-001 (input range as reported in NVIDIA developer forum answers: [forum thread](https://forums.developer.nvidia.com/t/jetson-orin-nano-input-voltage/298625))
- Raspberry Pi 5 product brief; GeeekPi EP-0225 datasheet
- Slamtec RPLidar A1M8 datasheet v3.0; Luxonis OAK-D Lite datasheet and USB deployment guide
- Adafruit MLX90640 breakout product overview; Seeed ReSpeaker XVF3800 documentation
- GL.iNet GL-SFT1200 specification ([manufacturer page](https://docs.gl-inet.com/router/en/3/specification/gl-sft1200/))
- Molex Micro-Fit 3.0 product data (43045, 43650, 43025, 43645, 43030 series)

---

## 24. Hardware facts the software design must accommodate

Each fact is established by the evidence above. They are inputs to the V2 system/software design,
which is **not** started here.

| ID | Fact | Source | Software consequence |
|---|---|---|---|
| HF-01 | The Motor Nano runs ROSArduinoBridge RevB at 57600 baud; commands `a b c d e m o p r s t u w x` | RevB source | Driver protocol; the generic pin commands (`c`, `w`, `x`) can drive any pin, including IN1–IN4, and should be restricted by the host |
| HF-02 | The PID frame is 33 ms (30.303 Hz); `m` takes counts per frame; auto-stop 500 ms; `MAX_PWM` 255 | RevB source | Host rate parameter (DX-09); command keep-alive < 500 ms |
| HF-03 | Bridge A (IN1/IN2) = left, bridge B (IN3/IN4) = right; the left encoder count is negated in firmware | KiCad; RevB; EV-04 | Sign parameters stay +1 unless post-RevB verification shows otherwise |
| HF-04 | Speed 0 = brake (EN high, inputs equal), not coast | L298 datasheet; RevB | Stop behaviour and deceleration |
| HF-05 | Encoder cpr is unresolved (2000 nominal, ≈ 1970 hint) | §8.2 | Must be a calibration parameter; odometry scale uncertain |
| HF-06 | Opening the Motor Nano serial port resets it (≈ 1–2 s bootloader); inputs float meanwhile | CH340 Nano design; KiCad | Open once and keep open; never open the port with VMOT applied before RevB runs; tolerate the boot delay |
| HF-07 | Two CH340 devices share the same `by-id` name | BLK-09 | Use `by-path`; requires the physical USB port allocation (OQ-31) |
| HF-08 | Motor Nano A0 is not connected: `a 0` returns noise | KiCad | The Motor Nano battery path (BM-B) is invalid on RevA |
| HF-09 | The only physical battery divider feeds Sensor Nano A0 (ratio 5.7012 measured, AVcc reference ≈ 4.573 V on the bench host) | §12 | The battery publisher and its calibration follow the chosen path (#44); ADC reference must become a parameter |
| HF-10 | With the current configuration, battery readings are +15.1 % high | §12.3 | Thresholds are non-conservative until calibrated |
| HF-11 | The Sensor Nano sends `I` 50 Hz, `M` 10 Hz, `B` 5 Hz (raw averaged count), `P` 2 Hz, `S` 1 Hz at 115200 with CRC framing; no volts conversion in firmware | `sensor_nano.ino` | Host converts; host attachment unresolved |
| HF-12 | The BNO055 runs NDOF with the default axis map; CAD `imu_link` yaw −π/2; physical orientation unverified | §13 | IMU use must wait for orientation verification (`use_imu: false` today) |
| HF-13 | Lidar: CP2102 by-id path (serial "0001" unique only while one CP2102 exists), 115200, Standard mode | `lidar.yaml` | — |
| HF-14 | OAK-D Lite on Jetson USB 3; can draw up to 1.5 A | Datasheet | A USB brown-out can reset other Jetson USB devices, including the Motor Nano |
| HF-15 | MLX90640 on Pi I²C bus 1 at 0x33 | `perception.yaml` | — |
| HF-16 | XVF3800 on Pi USB, selected by name; LED ring and amplifier unused | `audio.yaml` | Speaker path hardware unresolved |
| HF-17 | NoIR camera excluded (D-2) | `geometry.yaml` profile | Remove or disable `noir_cam_node` in the software design |
| HF-18 | Motor power can be absent while the Nano and encoders are powered (isolation rule) | §19 | The base driver must tolerate "commands accepted, no motion"; it cannot sense VMOT (no VMOT sense line exists) |
| HF-19 | Battery thresholds: 3S, low 10.5 V, critical 9.9 V; the Jetson input needs ≥ 9 V (reported) | Config; §6 | Shutdown policy must act before 9.0 V at the pack |
| HF-20 | No hardware emergency stop and no firmware-controlled enable | §19 | Software stop is the only stop until OQ-33 is decided |

---

## 25. Internal consistency review

### 25.1 Connectivity

| Check | Result |
|---|---|
| Firmware pin map (RevB `motor_driver.h`, encoder pins) vs KiCad netlist | **Consistent**: D3/D9/D10/D11 → IN1/IN2/IN3/IN4; A4/A5 → `ENC_L_A/B`; D6/D7 → `ENC_R_A/B` |
| Firmware README pin table vs KiCad | **Consistent** (including J4.4/J4.2 → OUT1/OUT2 and J4.1/J4.3 → OUT3/OUT4) |
| KiCad netlist vs PCB silkscreen (J7/J8, J5, J6, J3, TPs) | **Consistent** |
| KiCad netlist vs J4 silkscreen legend | **Inconsistent** (DX-02) |
| KiCad vs owner J4 notes | **Inconsistent** (DX-01) |
| Bench test (2026-08-25) vs KiCad channel assignment | **Consistent** |
| Motor 6-pin order (datasheet A) vs J1/J2 | **Consistent** if the cable is pin-*n*-to-pin-*n* (DX-27) |
| Sensor Nano firmware pins vs owner wiring images | **Consistent** (A0, A4, A5, 5V, GND) |
| Every RevA net and connected pin present in §17 | **Yes** (§17.8) |

### 25.2 Numerical

| Check | Result |
|---|---|
| r = 0.034 m and b = 0.310 m used throughout; 0.298 appears only as a superseded default | **Pass** |
| Divider: 56.67 / 9.94 = 5.7012; 12.6 V → 2.210 V; Thevenin 8.20 kΩ | **Pass** (Appendix C) |
| Over-read factor 6.0 × 5.0 / (5.7012 × 4.573) = 1.1507 | **Pass** |
| 1 cpl = 30.303 / 2000 × 2π × 0.034 = 3.237 mm/s | **Pass** (matches `tools/kinematics/diff_drive.py`) |
| Rim speed at 126 rpm = 126 / 60 × 2π × 0.034 = 0.4486 m/s | **Pass** (matches `diff_drive.py` report) |
| Encoder hypotheses 11 × 34 × 4 = 1496; 12 × 34 × 4 = 1632; 11 × 45 × 4 = 1980 | **Pass** |
| J4 pad positions recomputed from footprint origin (53.5, 56.08), rotation 180° | **Pass** |

### 25.3 Completeness

| Check | Result |
|---|---|
| All §8.1–§8.23 topics present | **Yes** (§1–§23) |
| §14 software facts present | **Yes** (§24) |
| All §10 investigation questions addressed | **Yes** (§26) |
| At least 12 diagrams; unresolved connections drawn as unresolved | **Yes**: 19 Mermaid figures + 3 SVG figures; dotted links for Unresolved |
| Every inventory item has a status and a source | **Yes** |
| Owner questionnaire with priorities and affected sections | **Yes** (Appendix A) |

### 25.4 Configuration

| Check | Result |
|---|---|
| No operational configuration value changed | **Pass** (documentation only) |
| No calibration populated; `geometry.yaml` slots untouched | **Pass** |
| Configuration discrepancies recorded rather than corrected | **Pass** (DX-04, DX-05, DX-07, DX-09, DX-14, DX-17) |

### 25.5 Safety

| Check | Result |
|---|---|
| Motor power isolation rule preserved and referenced | **Pass** (§19.1) |
| Statement whether the hardware can implement it | **Pass** (§19.2: yes, by connector or battery disconnection only) |
| No questionnaire item asks the owner to energize hardware or run a test | **Pass** (Appendix A.0) |
| RevA firmware warning preserved | **Pass** (§19.1) |

---

## 26. Coverage of the hardware investigation questions

| Question area | Answered from evidence | Remaining owner questions | Sections |
|---|---|---|---|
| 10.1 Installed hardware and firmware | PCB RevA design, fabrication and validation; RevB required; Sensor Nano composition; inventory | Which board/wiring is installed; flashed firmware; Nano seating; Sensor Nano host | §3, §7, §9, §11; OQ-01–OQ-04 |
| 10.2 Battery measurement | Three paths identified; only BM-A physical; divider values and consequences computed | Authoritative publisher; divider feed point; anything on Motor Nano A0 | §12; OQ-08, OQ-10, OQ-11 |
| 10.3 L298N | IC limits; provisional interface; channel assignment verified | Module variant; jumpers; IN and OUT harness terminations | §8.4, §9.5; OQ-12–OQ-15 |
| 10.4 Power | PCB power circuits; budget; F1; margin finding; grounding | Battery identity; distribution; fuses; switch; Jetson/Pi supply | §6, §19; OQ-05–OQ-07 |
| 10.5 Motors and encoders | Datasheet comparison; cpr hypotheses; bench evidence; kinematics | Motor variant; count basis of the bench hint; suppression capacitors | §8.2, §8.3; OQ-16–OQ-19 |
| 10.6 Harnesses | Selected cables, drawings, colours where documented, numbering rules | As-built terminations, cut ends, continuity records | §18; OQ-14, OQ-17, OQ-20–OQ-22 |
| 10.7 Sensor Nano | Derived schematic, pin table, firmware facts | Confirmation of the derived schematic; IMU orientation and mounting; host | §11, §13; OQ-03, OQ-23–OQ-26 |


---

## Appendix A — Owner questionnaire

### A.0 How to answer

- **Do not energize, connect, flash or operate anything to answer these questions.** No question
  needs power. Photographs can be taken with the robot switched off, as it stands. Do not disconnect
  connectors or dismantle assemblies to take a photo: if something is hidden, say so, and the
  question will move into the commissioning procedure.
- "Unknown" is a valid answer. It is better than a guess.
- Do not send network addresses, credentials, purchase records or receipts. A product name or
  manufacturer part number is enough.
- Questions already answered by repository records are not asked again (for example, the divider
  resistor values from issue #44).
- **Priority:** **Design-blocking** (the design cannot be completed without it), **Important**
  (the design records an assumption until it is answered), **Commissioning verification** (needed
  before the first powered test, not for the design).

**Photo conventions** (apply to every photo request): good diffuse light, no flash glare on
silkscreen; the item fills most of the frame; text on labels and the PCB legible when zoomed; include
a reference (the PCB edge or a marked "FRONT" arrow on the chassis) whenever orientation matters.

### A.1 Minimal design-blocking set

Answering these nine questions removes every design-blocking gap:

| ID | Subject |
|---|---|
| OQ-01 | Is PCB RevA the installed motor interconnect? |
| OQ-03 | Which computer hosts the Sensor Nano? |
| OQ-05 | Which battery and main connector? |
| OQ-06 | As-built power distribution and protection |
| OQ-07 | How the Jetson and the Pi are supplied |
| OQ-10 | Which battery-voltage path is authoritative (decision) |
| OQ-12 | L298N module identity and jumper states |
| OQ-14 | J4 harness termination at the L298N outputs |
| OQ-33 | Independent motor-power cutoff (decision) |

### A.2 Installed hardware and firmware (investigation question 10.1)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-01 | PCB identity | Is Motor Interconnect PCB RevA the board installed in the robot, with the motors, the L298N and the Motor Nano connected only through it (no remaining V1 hand wiring)? | KiCad RevA; bench test "robot with PCB" (2026-08-25) | Installed board and any extra wires not recorded | All of §9 and §17 assume RevA as designed | **Photo P-01:** top-down view of the installed PCB, whole board in frame, "REV A" silkscreen legible, J1–J6 with their cables visible. Statement: any wire soldered to the PCB or to the Nano directly? | **Design-blocking** | §9, §17 |
| OQ-02 | Motor Nano firmware | Which firmware is currently flashed on the Motor Nano (commit or date), if recorded? | RevB required; firmware README: "currently flashed is unrecorded" | Unknown | Determines whether the first commissioning step must reflash | Notes, IDE/CLI upload history or a written record. "Unknown" is acceptable | Important | §7.2, §19 |
| OQ-03 | Sensor Nano host | Is the Sensor Nano's USB cable connected to the Jetson or to the Pi (or not installed)? | README: "powered from Jetson USB"; deployment profile: unestablished | Conflicting | Host allocation, USB load, ground path and the battery-publisher design | Statement, plus **Photo P-02:** the USB cable route from the Sensor Nano to its host port | **Design-blocking** | §7.3, §11, §12 |
| OQ-04 | Motor Nano seating | Is the Motor Nano seated with its USB connector at the "USB ^ JETSON" end, with no pin offset? | Physical check 3 (firmware README) | Not recorded | A reversed or offset Nano puts 5 V/GND on signal pins | **Photo P-03:** side-on photo along the J7/J8 sockets showing both pin rows and the USB end | Commissioning verification | §9.4, §10 |

### A.3 Battery and power (10.2, 10.4)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-05 | Battery | Which battery does V2 use (make, capacity, C rating) and what is its main connector? | CAD/Sheet: OVONIC 3S 5000 mAh 120C ("TRX"); V1 and 2026-09 renders: Venom 3S 4000 mAh 20C; dimensions differ (187 vs 154 mm) | Conflicting | Main-fuse breaking capacity, connector, endurance, mass | **Photo P-04:** the battery label (full text legible). **Photo P-05:** its main connector and balance lead, close up | **Design-blocking** | §3, §6.2, §19 |
| OQ-06 | Power distribution | As built, what lies between the battery and the loads: main fuse (type and rating), switch, bus or terminal strip, branch fuses (ratings, which load each protects), wire gauges, and the point where all grounds meet? If not built yet, say so | V1 design only (20 A main; 10 / 10 / 5 / 5 A branches); #53 open | No V2 record | Protection design, isolation means, grounding | **Photo P-06:** the whole distribution area from above. **Photo P-07:** each fuse holder with its rating legible. A short list: load → fuse → wire gauge | **Design-blocking** | §6, §17.5, §19 |
| OQ-07 | Computer supplies | How is the Jetson powered (barrel jack directly from the battery bus, or via a converter; which one)? How is the EP-0225 powered (DC jack from the bus, or USB-PD)? Is there a 5 V accessory converter on V2? | V1: Jetson barrel and PD board from the bus; GS2678 5 V buck | No V2 record | Jetson minimum input (≈ 9 V) vs pack floor; power tree | Statement; **Photo P-08:** the Jetson barrel plug and its cable to the bus; **Photo P-09:** the EP-0225 input | **Design-blocking** | §6.3, §6.4 |
| OQ-08 | Divider feed | Where do the divider board's terminal-1 wires (+12 V and GND) connect: which bus terminals, and upstream or downstream of the main fuse and switch? | Images show "+12 V bus" and "12 V bus GND" | Connection point unknown | Fault behaviour, ground loop, measurement point | **Photo P-10:** the two terminal-1 wires traced to their bus terminals | Important | §11.2, §12 |
| OQ-10 | Battery authority (decision) | Which path should be the authoritative battery measurement: the existing Sensor Nano divider (BM-A), or a new divider on the Motor Nano (BM-B, needs a hardware change)? | #44 open; only BM-A exists physically | Decision pending | Battery publisher, calibration path, SAFE logic | Owner decision | **Design-blocking** | §12, §20, §24 |
| OQ-11 | Motor Nano extra wiring | Is anything connected to the Motor Nano's A0 (J7.4) or to any other unrouted Nano pin (flying lead, jumper)? | KiCad: A0 unconnected | Off-board wires possible | Validity of BM-B | **Photo P-11:** both sides of the Nano and the socket area, if visible without removing anything | Important | §10, §12 |

### A.4 L298N (10.3)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-12 | Module identity and jumpers | Which L298N module is installed (product name or listing title), and which jumpers are fitted: 5 V regulator enable, ENA, ENB? Where is it mounted? | Sheet: generic 43 × 43 × 27 mm module; V1 record: 5V-EN removed, ENA/ENB on | Variant and jumper states not recorded for V2 | Back-feed of `+5V_LOGIC` (DX-13); enable behaviour (DX-10) | **Photo P-12:** module top side, square-on, all three jumper positions and the regulator legible. **Photo P-13:** its location on the chassis | **Design-blocking** | §8.4, §9.6, §19 |
| OQ-13 | IN harness | Which H-J3 lead colour is on IN1, IN2, IN3 and IN4 of the module header? | am-2993 vendor colours red/black/yellow/green; mapping unrecorded | Unknown | Completes chain C-004 to C-013 | **Photo P-14:** the module's IN header with the four leads and the header labels legible; **Photo P-15:** the J3 plug at the PCB | Important | §17.1, §18 |
| OQ-14 | OUT harness | Which H-J4 wire colour is in each of the OUT1, OUT2, OUT3 and OUT4 screw terminals? | KiCad mapping vs the owner-note (silkscreen-legend) mapping conflict | Two candidate mappings | Motor polarity; validity of RevB direction; runaway risk if changed | **Photo P-16:** the four output terminals with their OUT labels and all four wire colours legible. **Photo P-17:** the J4 plug at the PCB | **Design-blocking** | §9.5, §17.2, §18.2 |
| OQ-15 | Power harness | Which H-J6 wire is in the module's +12V, GND and +5V terminals? | Unrecorded | Unknown | Chain C-063, C-065, C-069 | **Photo P-18:** the three power terminals with labels and wires legible | Important | §17.4 |

### A.5 Motors and encoders (10.5)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-16 | Motor variant | What exactly are the installed motors: rated speed, voltage, gear ratio and encoder PPR, as stated on the motor label or the product listing? | Sheet: "130 rpm"; datasheet 126 rpm / 1:34; bench hint ≈ 1970 counts | Variant unresolved | Encoder cpr, speed range, stall current | Product title or datasheet the owner kept; **Photo P-19:** any label on a motor body | Important | §8.2, §20 |
| OQ-17 | Motor cables | Are the Pololu #5644 cables installed on J1/J2, and do they connect pin 1 to pin 1? Is there any continuity record? | Selection record; bench counts suggest correct | Unrecorded | Encoder supply polarity (DX-27) | **Photo P-20:** each cable with both housings visible from the same side, wire order visible | Commissioning verification | §9.4, §18 |
| OQ-18 | Bench count basis | In the 2026-08-25 hand-turn test (`-1969` / `1970`), was each wheel turned exactly one marked revolution? Are there notes? | Rev2 plan §5.1 | Count basis unknown | Whether ≈ 1970 is a measurement or only a hint | Statement or notes | Important | §8.2 |
| OQ-19 | Suppression capacitors | Are 100 nF capacitors fitted across the motor terminals? | Design BOM notes call for them | Unrecorded | EMI into encoders and USB | **Photo P-21:** the motor rear terminals, if visible | Commissioning verification | §6.7, §17.2 |

### A.6 Harnesses (10.6)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-20 | J5 / J6 cables | Were the double-ended Molex J5/J6 cables cut? Which end is in use, and what is on the free ends (ferrules, ring terminals)? Where does H-J5 connect on the bus? | Socket–socket cables selected | Termination unrecorded | Chains C-060 to C-065 | **Photo P-22:** the free ends at the bus and at the L298N | Important | §17.4, §18 |
| OQ-21 | Inspection records | Are there any continuity, inspection or assembly records for the harnesses or the assembled PCB (for example the hand-soldered capacitors)? | None in the repository | Unknown | EV-10, EV-12 | Any notes or photos; "none" is a valid answer | Important | §21 |
| OQ-22 | Wiring overview | How are the harnesses routed? | No V2 wiring photos | Unknown | Lengths, strain relief, separation of motor and signal wiring | **Photos P-23 to P-25:** the robot from above, left and right, top plate removed only if it is normally removable without tools | Commissioning verification | §18 |

### A.7 Sensor Nano (10.7)

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-23 | Derived schematic | Does Figure 11 / §11.2 match the board as built? Which NTEA-SM terminals carry A0, A4, A5, 5V and GND? Is the SEN0253 connected via its Gravity 4-pin connector or its pin header? | Owner soldering guide and wiring images | Derived, not confirmed | Formal record of the Sensor Nano | Confirmation or corrections; **Photo P-26:** the assembled stack from above and **P-27** from the side | Important | §11, §13.2 |
| OQ-24 | IMU orientation | How is the SEN0253 mounted: which board edge faces the robot's front, and which face is up? | CAD `imu_link` yaw −π/2 | Physical orientation unrecorded | IMU frame (DX-30) | **Photo P-28:** from directly above, with a "FRONT" arrow on the chassis in frame and the module silkscreen legible | Important | §13.3 |
| OQ-25 | Stack location | Where is the Sensor Nano stack mounted? | Not in CAD | Unknown | Mass properties, wiring lengths | **Photo P-29:** the stack in place with the surrounding chassis | Important | §4.4 |
| OQ-26 | IMU ground jumper | Was jumper 2 (IMU GND to bus GND on the perfboard) intended, in addition to the IMU's ground via the Nano? | Soldering guide | Intent unknown | Ground topology (DX-22) | Statement | Important | §6.6, §11.2 |

### A.8 Perception, audio and network

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-27 | Router | Does the router ride on the robot in V2? If yes, how is it powered? (No credentials or addresses.) | V1: off-robot | V2 unknown | Power budget, mass, network design | Yes / no and power source | Important | §16 |
| OQ-28 | Speaker output | Is a speaker amplifier fitted on V2? If yes, which parts and which Pi pins? | `audio.yaml` mentions MAX98357A; not in CAD | Unknown | Audio path, Pi pin use | Statement; **Photo P-30** if fitted | Important | §15 |
| OQ-29 | Microphone connection | Is the XVF3800 connected directly to the Pi or through a USB hub (which one)? Is it the variant without the XIAO board? | V1: via a mini USB hub | Unknown | USB topology and power | Statement | Important | §15 |
| OQ-30 | Thermal camera wiring | Is the MLX90640 connected by a STEMMA QT cable or by header wires, and to which Pi pins? | V1: Pi pins 1/3/5/6 | V2 unknown | Chains C-123 to C-126 | Statement; **Photo P-31** of the Pi header area | Important | §14, §17.7 |
| OQ-31 | USB port allocation | Which device is plugged into which physical USB port on the Jetson and on the Pi? | None | Unknown | `by-path` naming for the two CH340 Nanos (DX-14); USB load per port | **Photo P-32:** Jetson ports with cables; **P-33:** Pi ports with cables | Important | §7.3, §24 |
| OQ-32 | OAK-D cable | Is the OAK-D Lite connected with a single USB-C cable or with a Y-adapter for extra power? | Manufacturer recommends a Y-adapter on 900 mA ports | Unknown | Jetson USB load | Statement | Important | §14 |

### A.9 Design decisions

| ID | Subject | Question | Current evidence | Uncertainty | Reason | Requested evidence | Priority | Affected section |
|---|---|---|---|---|---|---|---|---|
| OQ-33 | Motor-power cutoff | Do you accept the requirement for an independent motor-power cutoff that isolates VMOT while the computers stay on (switch, relay or emergency-stop circuit)? Which form do you prefer? | OD-02 open; no V2 switch evidenced | Decision pending | Safety design (DX-10, §19.4) | Owner decision | **Design-blocking** | §19 |
| OQ-34 | Defined input states | Do you want the L298N inputs to have defined power-up states (pull-downs, or EN driven from spare Nano pins with pull-downs)? | CD-023; F-47 | Decision pending | SH-01 | Owner decision | Important | §10, §19 |
| OQ-35 | Hardware records in Git | Which hardware records (cable drawings, board images, the parameter spreadsheet) should eventually be imported into the repository? | F-48; by instruction nothing is imported here | Decision pending | Traceability | Owner decision | Important | §22 (DX-23) |

### A.10 Question count

| Priority | Count | IDs |
|---|---|---|
| Design-blocking | 9 | OQ-01, OQ-03, OQ-05, OQ-06, OQ-07, OQ-10, OQ-12, OQ-14, OQ-33 |
| Important | 21 | OQ-02, OQ-08, OQ-11, OQ-13, OQ-15, OQ-16, OQ-18, OQ-20, OQ-21, OQ-23 to OQ-32, OQ-34, OQ-35 |
| Commissioning verification | 4 | OQ-04, OQ-17, OQ-19, OQ-22 |
| **Total** | **34** | (OQ-09 is not used: merged into OQ-06) |

---

## Appendix B — Figure index

| Figure | Title | Section | Format |
|---|---|---|---|
| 1 | System block diagram | §2 | Mermaid |
| 2 | Frame tree | §4.2 | Mermaid |
| 3 | Electrical architecture | §5 | Mermaid |
| 4 | Power tree | §6.3 | Mermaid |
| 5 | Ground topology | §6.6 | Mermaid |
| 6 | Host-to-peripheral data topology | §7.3 | Mermaid |
| 7 | Motor-drive signal chain | §8.1 | Mermaid |
| 8 | L298N provisional interface | §8.4 | Mermaid |
| 9 | PCB RevA connector-level block diagram | §9.1 | Mermaid |
| 10 | J4 mapping variants | §9.5 | Mermaid |
| 11 | Sensor Nano derived schematic | §11.2 | Mermaid |
| 12 | Battery-measurement paths | §12.1 | Mermaid |
| 13 | IMU wiring | §13.2 | Mermaid |
| 14 | Perception sensor attachment | §14 | Mermaid |
| 15 | Audio chain | §15 | Mermaid |
| 16 | Network | §16 | Mermaid |
| 17 | Motor-PCB harness set | §18.2 | Mermaid |
| 18 | Motor-power and input states | §19.3 | Mermaid (state diagram) |
| 19 | Calibration precedence | §20 | Mermaid |
| S1 | PCB RevA schematic (KiCad export) | §9.1 | SVG |
| S2 | PCB RevA top view (KiCad export) | §9.1 | SVG |
| S3 | J4 pads, legend and receptacle face | §9.5 | SVG (hand-drawn from KiCad coordinates and the Molex drawing) |

The SVGs in [`figures/hardware_v2/`](figures/hardware_v2/) were produced as follows: S1 with
`kicad-cli sch export svg --exclude-drawing-sheet --black-and-white`; S2 with
`kicad-cli pcb export svg --layers F.Cu,F.Silkscreen,Edge.Cuts --exclude-drawing-sheet
--fit-page-to-board --mode-single` (KiCad 10.0.5, from the committed RevA source). The only edits to
the exported files are a white background rectangle (for legibility in dark themes) and a neutral
`<title>`. The KiCad source remains authoritative.

---

## Appendix C — Derivations

**Divider.** *k* = (R<sub>T</sub> + R<sub>B</sub>) / R<sub>B</sub> = 56.67 / 9.94 = 5.7012.
V<sub>A0</sub> = V<sub>BAT</sub> / *k*. Count = V<sub>A0</sub> × 1024 / AVcc.
R<sub>TH</sub> = R<sub>T</sub> R<sub>B</sub> / (R<sub>T</sub> + R<sub>B</sub>) = 8.197 kΩ.
I = V<sub>BAT</sub> / 56.67 kΩ; P = V<sub>BAT</sub><sup>2</sup> / 56.67 kΩ.

**Host reading with nominal parameters.** V<sub>host</sub> = count × 5.0 / 1024 × 6.0
= V<sub>BAT</sub> × (6.0 × 5.0) / (5.7012 × 4.573) = 1.1507 V<sub>BAT</sub>. True voltage at a
configured threshold *T*: V<sub>BAT</sub> = *T* / 1.1507 (10.5 → 9.125 V; 9.9 → 8.604 V).

**Fault currents at the A0 clamp.** Open divider ground at 12.6 V: (12.6 − (4.573 + 0.5)) / 46.73 kΩ
= 0.161 mA. Unpowered Nano: (2.210 − 0.5) / 8.197 kΩ = 0.209 mA. (0.5 V is a nominal clamp-diode
forward voltage.)

**Kinematics.** Rim speed v = rpm / 60 × 2π r. Firmware frame rate f = 1000 / ⌊1000 / 30⌋ =
1000 / 33 = 30.303 Hz. Speed per cpl = f / cpr × 2π r = 30.303 / 2000 × 0.21363 = 3.237 mm/s.
Counts per frame at 126 rpm = (126 / 60) × 2000 / 30.303 = 138.6. Edge rate = 126 / 60 × 2000 =
4200 counts/s.

**Encoder hypotheses.** cpr = PPR × gear ratio × 4 (both edges of both channels).

**Trace capacity (IPC-2221, external).** I = 0.048 ΔT<sup>0.44</sup> A<sup>0.725</sup>, with A in
mil² (width in mil × 1.378 mil for 1 oz copper). ΔT = 10 °C: 0.3 mm → 1.0 A; 0.6 mm → 1.65 A;
1.5 mm → 3.2 A; 2.5 mm → 4.65 A.

**J4 pad positions.** Footprint origin (53.5, 56.08) mm, rotation 180°. Local pad offsets
1 (0, 0), 2 (3, 0), 3 (0, 3), 4 (3, 3) rotate to (0, 0), (−3, 0), (0, −3), (−3, −3), giving
1 (53.5, 56.08), 2 (50.5, 56.08), 3 (53.5, 53.08), 4 (50.5, 53.08).

**Power totals.** Sum of the §6.5 typical column ≈ 30–40 W; peak column ≈ 70–80 W; divided by
11.1 V and by ≈ 0.9 converter efficiency where a converter applies.

---

*End of Revision 0 — Draft for Owner Review.*
