# PROC-CA-3 — Sensor, mounting and USB inspection

## 1. Identification

| Field | Value |
|---|---|
| Procedure | PROC-CA-3-sensor-mounting-usb-inspection |
| Revision | A, draft prepared in PREP-A for owner review; not yet accepted |
| Activity | CA-3 (ICP §12.4), session S-1 (ICP §11.4) |
| Governing issues | #70 (VO-25 physical part, VO-27, VO-28); #66 (VO-11 physical allocation, VO-12 cable) |
| Baseline | `main` at `ec27150`; HW design Revision 2 §4 (frames, placement, gaps), §7.3, §13, §14, §15, §18, §22; protected CAD (`hardware/geometry/`, tag `billiebot-cad-ros-baseline-v1.0.0`), read only |
| Physical configuration | PC-0 only |
| Software and firmware | None. No device is enumerated or powered |
| Status vocabulary | [AD] [OR] [MS] [EXP] [ACT] [PE] [AE]: see [README](README.md#status-vocabulary-used-in-the-data-sheets) |

## 2. Objective

Record, without power, the physical facts that sensor integration and the CAD review need: the
IMU's identity, position and orientation against CAD `imu_link`; the ReSpeaker variant and
whether a XIAO module is present; the Sensor Nano stack location and the unmodelled masses;
antenna and sensor clearances; which device is cabled to which physical Jetson USB port, and how
the cables are routed; and the identity, type and length of the OAK-D cable.

## 3. Identifiers served

| Identifier | Physical part recorded here | Completed later by |
|---|---|---|
| VO-25 | IMU orientation as observed against CAD `imu_link` | CB-3 (gravity check, powered); accepted calibration record (#74 keeps the IMU input disabled until then) |
| VO-27 | ReSpeaker variant, XIAO presence | — (complete when recorded; non-blocking) |
| VO-28 | Sensor Nano stack location, unmodelled masses, antenna clearance | Authorized CAD review (input only); DD-01 mounting CAD check in CA-4 |
| VO-11 | Physical Jetson USB port allocation and routing | CB-2: CH340 identification strings, deterministic role association, ten restarts |
| VO-12 | OAK-D cable identity, type and length | CB-2 enumeration; CB-9 streaming |

## 4. Scope and exclusions

**In scope:** observation, photographs, length and position measurement with tape or caliper,
reading markings, and tracing cables by hand and eye.

**Excluded (stays in Campaign B or a later authorized activity):** USB enumeration, CH340 strings,
powered role checks, any `lsusb`/`dmesg` observation (CB-2); IMU gravity check and any IMU reading
(CB-3); I²C bus loading (CB-10, VO-26); performance tests; weighing that needs removal of an item;
disassembly beyond the AAR; any CAD change. **CAD is never modified.** A discrepancy is recorded
for an authorized CAD review (ICP §9.5, §12.4).

## 5. Configuration, prerequisites and authorization

### 5.1 Hardware configuration

PC-0, as established and verified by **PROC-CA-1 §6.1** (shared S-1 step). The robot stands on a
flat, level surface on its wheels and caster for the position measurements.

### 5.2 Ladder rows

No ladder row gates PC-0 inspection. CA-3 produces no ladder-row evidence. Its outputs are inputs
to CB-2, CB-3, CB-9 and the CAD review.

### 5.3 Equipment

| Equipment | Use | Readiness |
|---|---|---|
| Tape measure (mm), steel rule, caliper if available, set square or spirit level | Positions, lengths, clearances | None beyond stating resolution (tape ±1 mm reading; caliper ±0.1 mm reading) [PE] |
| Camera (phone), magnifier, torch | Markings, orientation, sensor-viewpoint photographs | — |
| Removable cable labels, only if the AAR permits | Port and cable identity for CB-2 | — |
| Printed [`imu_link` orientation figure](figures/imu_link_orientation.svg) and HW §4.2–§4.4 tables | Expected values | — |

No electrical instrument is used.

### 5.4 Activity authorization record (AAR) — template

Use the S-1 AAR of PROC-CA-1 §5.4 when it names CA-3. Otherwise post this on #70 (and reference it
on #66):

```markdown
**Activity authorization record — CA-3 (session S-1)**

| Field | Content |
|---|---|
| Activity and procedure | CA-3; docs/procedures/PROC-CA-3-sensor-mounting-usb-inspection.md, revision A at commit [sha] |
| Hardware and software configuration | PC-0. Robot as built; no software; firmware identity: not established; calibration: none; PQR: none |
| Devices and commands | None. No device is powered, enumerated or commanded |
| Preconditions | No ladder row gates PC-0 inspection. PC-0 established and verified per PROC-CA-1 §6.1 |
| Operating limits | No energization of any kind |
| Physical restrictions | Observation, measurement and cable tracing only. Applying removable cable labels [yes/no]. Removing covers for access: [list or "none"]. No unplugging for identification (CA-2 unplugging happens after §6.4 is recorded). No weighing that needs removal. No CAD change |
| Validity | [date / session S-1]; ends on completion, on any abort, or on any configuration change |
| Owner approval | [name, date] |
| Evidence required | CA-3 data sheets §6.2–§6.8, photo log §11, raw-data manifest SHA-256; evidence record per ICP §18.3 |
```

## 6. Method

### 6.1 Configuration

Confirm PC-0 (PROC-CA-1 §6.1). **Do §6.4 (USB port map) first**, before CA-1 or CA-2 unplug any
cable.

### 6.2 Physical datums for position measurements

CAD frames follow REP-103: `base_link` has **+x forward, +y left, +z up**. Its origin is at the
midpoint of the driven-wheel axle, 0.034 m above the floor (`base_footprint`) [AD, HW §4.1–§4.2].
On the robot, realize the datums as:

| Datum | Physical realization | Note |
|---|---|---|
| x = 0 | The line through the two wheel-axle centres (hub centres), projected onto the base plate | Wheels at y = ±155 mm [AD] |
| y = 0 | The midpoint between the two wheel centre planes | |
| Height above the floor h | Measured from the floor. Convert with z_base_link = h − 34 mm | |

Record how each datum was realized and the estimated measurement uncertainty. These measurements
locate items to a few millimetres. They do not replace CAD.

### 6.3 IMU identity, position and orientation (VO-25 physical part)

Module per HW §13.1: DFRobot SEN0253 (BNO055 at 0x28, BMP280 at 0x76), Gravity connector P1 used
[AD/OR]. CAD `imu_link`: xyz (0.1615, −0.099, 0.0256) m, rpy (0, 0, −π/2) [AD]. The firmware applies
no axis remap (BNO055 default placement P1) [AD].

**Expected [AD] (from the approved CAD; see the [figure](figures/imu_link_orientation.svg)):**
`imu_link` +x points to the robot's **right** (base −y), +y points **forward** (base +x), +z
points **up**.

1. Identity (photographs P01, P02):

   | Item | Expected | Observed [ACT] |
   |---|---|---|
   | Module marking / product name | SEN0253 (DFRobot Gravity BNO055 + BMP280) | |
   | IC markings (magnifier) | BNO055; BMP280 | |
   | Connector used | P1 Gravity I²C (SDA, SCL, GND, VCC) | |
   | P2 header and straps | Unconnected; defaults (owner guidance) | |

2. Position against `base_link` (§6.2 datums), to the module centre:

   | Quantity | CAD [AD] | Measured [ACT] | Method and uncertainty |
   |---|---|---|---|
   | x (forward of the axle line) | 161.5 mm (`imu_link`); component centre 161.5 mm | | |
   | y (left of the centre line; right is negative) | −99.0 mm | | |
   | Height above the floor | 59.6 mm (`imu_link` z 25.6 + 34); component centre 61.6 mm | | |
   | Mounting: fasteners, standoffs, adhesive; board level? | — | | |

3. Orientation (P03 straight down from above, robot front marked in the photograph; P04
   close-up of the BNO055 with its pin-1 mark):

   | Observation | Robot direction it points to (FORWARD / BACK / LEFT / RIGHT / UP / DOWN) [ACT] |
   |---|---|
   | Module silkscreen axis arrow "X", if printed | |
   | Module silkscreen axis arrow "Y", if printed | |
   | Module silkscreen "Z" or the dot/cross symbol, if printed | |
   | Component side of the module faces | |
   | BNO055 pin-1 mark: which corner of the package (front-left, front-right, back-left, back-right as seen from above) | |
   | Module edge carrying the Gravity connector faces | |

4. Comparison (filled when the evidence record is drafted): derive the BNO055 sensing axes in
   placement P1 from the package orientation, using the axis-orientation figure of the Bosch
   BNO055 datasheet (cite document number, revision and page). Compare each axis with the expected
   directions above. Write **consistent / inconsistent / not determinable** per axis. A silkscreen
   arrow on the module is the module maker's marking. Use it as supporting evidence only if it
   agrees with the datasheet derivation, and record any conflict.

VO-25 is **not** completed by CA-3. The physical record is the input to the CB-3 gravity check
and to the accepted calibration record (#74). An inconsistent orientation is reported for an
authorized CAD review and calibration decision. It is never corrected in CAD here.

### 6.4 Jetson USB physical port map (VO-11 physical part) — do this first

1. Photograph the Jetson I/O face(s) square-on (P05). On the photograph, or a sketch, label every
   USB receptacle **U1, U2, …** left to right, top to bottom, and mark which receptacles form a
   vertical stack.
2. For each receptacle, trace the cable by hand and eye to its device **without unplugging it**.
   If the AAR permits, attach a removable label at both ends (the same code, for example "U2-MN").
3. Record:

   | Port | Position (face, stack, upper/lower) | Receptacle type (USB-A, colour of the tongue; USB-C) | Cable identity (markings, colour, length if measurable) | Device at the far end | Device connector | Role | Traced with confidence? (Y / partly / N) | Photo |
   |---|---|---|---|---|---|---|---|---|
   | U1 | | | | | | | | |
   | U2 | | | | | | | | |
   | U3 | | | | | | | | |
   | U4 | | | | | | | | |
   | U5 (if present) | | | | | | | | |

   Expected devices [OR]: Motor Nano (CH340, Mini-B), Sensor Nano (CH340, Mini-B), RPLidar CP2102
   adapter, OAK-D Lite (USB-C, USB 3), and no hub (HW §7.3). An unexpected device, a hub or an
   adapter is recorded.
4. Stack sharing. The Jetson user guide gives a 3 A VBUS limit per Type-A stack (HW §6.5, §6.8
   [MS]). Record which devices share each stack. Add the manufacturer maximum currents from HW
   Table 6-1 as a **planning** figure (OAK-D ≤ 1.5 A; lidar 0.5–0.6 A at start; Nanos and
   `+5V_LOGIC` ≈ 0.1 A) [PE]. Do not judge sufficiency here: the powered checks are CB-2 and CB-9.
5. Ambiguity between the two Nano cables is expected (identical CH340 devices, DX-14). If the
   trace cannot tell them apart without unplugging, record **not established**. Role association
   is then established in CB-2.

### 6.5 Cable routing (VO-11) and OAK-D cable identity (VO-12)

1. For each USB cable of §6.4 and the lidar's 7-pin cable, record the route (P06–P09): path,
   clips or ties, strain relief at both connectors, minimum bend radius by eye, contact with
   sharp edges or moving parts (wheels, caster), proximity to motor leads or the L298N, and slack.

   | Cable | Route summary | Strain relief at device / at Jetson | Sharp edges, pinch points | Near motor wiring? | Slack | Photo |
   |---|---|---|---|---|---|---|
   | Motor Nano USB | | | | | | |
   | Sensor Nano USB | | | | | | |
   | Lidar USB and 7-pin cable | | | | | | |
   | OAK-D USB | | | | | | |

2. OAK-D cable (P10, P11):

   | Item | Observed [ACT] | Source |
   |---|---|---|
   | Manufacturer / origin (original Luxonis cable or third party) | | Marking; [OR] |
   | Markings printed on the jacket (USB version, "SS" or SuperSpeed logo, data rate, AWG) | | Marking |
   | End connectors (camera end; Jetson end) | | |
   | Length, end to end (mm) | | Tape |
   | Y-adapter or separate power feed present? | | HW §14.1: manufacturer advises a Y-adapter where a port gives only 900 mA |
   | Load on the camera's USB-C receptacle (cable weight, lever arm, strain relief) | | |

   USB 3 operation and power sufficiency are **not** judged from markings. They are verified by
   enumeration in CB-2 and under streaming in CB-9.

### 6.6 ReSpeaker variant (VO-27)

Provisionally the standalone XVF3800 array **without** the XIAO ESP32S3 module [OR, HW §15].

| Item | Observed [ACT] | Photo |
|---|---|---|
| Board marking, model, revision | | P12 |
| XIAO ESP32S3 module present? (small board marked "XIAO", with its own USB-C) | Yes / No / not visible without disassembly | P13 |
| Which USB-C receptacle the Pi cable is plugged into (array board or XIAO) | | P13 |
| Mounting; position against `mic_link` (97.33, 0.18, 166.5) mm [AD] (height above floor 200.5 mm) | | P14 |

If the XIAO side cannot be seen within the AAR, VO-27 is **inconclusive**. The owner decides
whether a later look is worth the access.

### 6.7 Sensor Nano stack, unmodelled masses, clearances and CAD discrepancies (VO-28)

**Unmodelled items** (HW §4.4: absent from the approved mass properties):

| Item | Location: x, y, height above floor (mm) [ACT] | Envelope L × W × H (mm) [ACT] | Mounting [ACT] | Mass (g) and source: [MS] document, [OR] weighed identical spare, or **not established** | Photo |
|---|---|---|---|---|---|
| Sensor Nano stack: Nano, screw-terminal adapter (marking: ____; DX-32), divider perfboard | | | | | P15 |
| L298N module (with heat sink) | | | | | P16 |
| Adafruit 6365 STEMMA QT breakout | | | | | P17 |
| Terminal Blocks #1, #2, #3 | | | | | P18 |
| Fuse and inline holder | | | | | P18 |
| Master switch | | | | | P18 |
| Jetson antennas (each) | | | | | P19 |
| Harnesses (estimate by group) | | | | | — |

No item is removed for weighing. An identical loose spare may be weighed if the owner has one; say
so in the source column.

**Antenna clearance to the lidar scan plane (DX-33).** Approved lidar frame `laser_frame` z =
0.218 m in `base_link` [AD], i.e. about **252 mm above the floor**. The physical scan plane height
is measured, not assumed.

| Quantity | Value [ACT] | Method |
|---|---|---|
| Lidar optical-window centre height above the floor | | |
| Antenna 1: length; base position (x, y, h); tip position (x, y, h); angle from vertical | | |
| Antenna 2: same | | |
| Does either antenna span the scan-plane height? Horizontal distance from the lidar axis at that height | | |
| Other parts at the scan-plane height (plates, cables, standoffs) | | |

**Sensor viewpoint photographs.** Place the phone camera next to each sensor, looking where the
sensor looks, and photograph what is in view (P20–P22): OAK-D (in front of the lens), thermal
camera (MLX90640), lidar (360° at the window height, four photographs). Record any cable, antenna,
plate edge or other part in view. The field-of-view figures to compare against are taken from the
sensor datasheets [MS] in the evidence record. None is assumed here.

**CAD discrepancy log** (record only; for an authorized CAD review; **no CAD change**):

| Ref | Item | CAD / document value [AD] | Measured [ACT] | Method and uncertainty | Note |
|---|---|---|---|---|---|
| DX-03 | Battery envelope | CAD 187 × 46 × 26.25 mm; sheet 154 × 43 × 26 mm | | Caliper on the disconnected battery | |
| DX-24 | Jetson case envelope | Per `hardware/geometry/component_geometry.csv` | | | |
| DX-25 | Pi 5 and GeeekPi envelope | Per `component_geometry.csv` | | | |
| DX-26 | Items not in CAD | Table above | | | |
| DX-30 | IMU orientation | `imu_link` yaw −π/2 | §6.3 | | |
| DX-33 | Antennas vs lidar plane | Not in CAD | Table above | | |
| New | Any other difference observed between the robot and CAD (component position, orientation, interference) | | | | |

### 6.8 As-left

Nothing unplugged by CA-3. Labels, if applied, stay as identification, and the evidence record
lists them. Covers removed for access are replaced if no other S-1 procedure still needs the
access. Photographs P23+ show the as-left state. PC-0 remains.

## 7. Acceptance criteria and their basis

ICP §12.4 CA-3: "records complete". VO-25 and VO-11 are completed with the powered checks in CB-3
and CB-2. A geometry discrepancy is reported for an authorized CAD review, not corrected.

| Identifier | CA-3 part passes when | Inconclusive when |
|---|---|---|
| VO-25 (physical) | Identity, position and the orientation table of §6.3 are recorded with photographs | The package orientation cannot be seen |
| VO-27 | Variant and XIAO presence recorded with photographs | The relevant side is not visible within the AAR |
| VO-28 | Unmodelled-item table, antenna clearance and discrepancy log recorded (masses may be "not established") | — |
| VO-11 (physical) | Every Jetson USB receptacle recorded with its device and route; Nano ambiguity recorded as such | A cable cannot be traced |
| VO-12 (cable) | OAK-D cable identity, type markings and length recorded | — |

Dispositions: pass / fail / inconclusive per identifier (ICP §12.3). "Fail" applies only to a
physical defect found, for example a damaged cable or a device on an unexpected port. It goes on
#66 or #70.

## 8. Expected observations

Four USB devices on the Jetson, no hub [OR]; IMU at roughly the CAD position. The orientation is
unknown in advance; this is what VO-25 is for. ReSpeaker without the XIAO (provisional).
Antennas absent from CAD (known). Anything else is recorded.

## 9. Abort conditions and operator response

Abort when a source is found connected or any energy is suspected; smoke, smell, heat or battery
swelling is observed; a cable, connector or sensor is damaged by handling; access would need an
action outside the AAR. Response as PROC-CA-1 §9: stop, establish or confirm PC-0, photograph,
record. The authorization ends; the finding goes on #70 or #66.

## 10. Safe termination and as-left state

PC-0; no cable unplugged by CA-3; covers as found or as the rest of S-1 needs; labels listed.

## 11. Photo list

`<session>_CA-3_P<nn>_<subject>.jpg`, logged in `photo_log.csv`.

| # | Subject |
|---|---|
| P01, P02 | IMU module marking; IC markings |
| P03 | IMU from directly above, robot front indicated |
| P04 | BNO055 close-up with pin-1 mark |
| P05 | Jetson USB face(s), ports labelled |
| P06–P09 | USB cable routes (Motor Nano, Sensor Nano, lidar, OAK-D) |
| P10, P11 | OAK-D cable markings and both ends |
| P12–P14 | ReSpeaker front, XIAO side, mounting |
| P15–P19 | Unmodelled items; antennas |
| P20–P22 | Sensor viewpoint photographs (OAK-D, thermal, lidar ×4) |
| P23+ | As-left; findings |

## 12. Completion evidence

Completed §6 tables (or `templates/CA-3_usb_port_map.csv` plus the tables), photo log, manifest
hash; evidence record `docs/engineering_records/evidence/<date>_CA-3_sensor-mounting-usb-inspection.md`
with the dispositions and the CAD discrepancy log. The owner accepts it by pull request and links
it from #70 and #66.

## 13. Downstream dependencies

| Output | Consumed by |
|---|---|
| IMU orientation record | CB-3 gravity check; accepted calibration (#74); CAD review if inconsistent |
| USB port map and routing | CB-2 (CH340 strings, role determinism, SC-02); device rules (INC-6); site configuration |
| OAK-D cable record | CB-2 enumeration; CB-9 streaming (VO-12) |
| ReSpeaker variant | Audio configuration (#81 work); CB-10 |
| Unmodelled items, antenna clearance, discrepancy log | Authorized CAD review (VO-28); DD-01 mounting CAD check (CA-4, ICP §10.4) |
