# PROC-CA-2 — Distribution inspection and component documentation

## 1. Identification

| Field | Value |
|---|---|
| Procedure | PROC-CA-2-distribution-inspection |
| Revision | B: PREP-A draft (revision A) corrected in PREP-A1B; accepted for use by the owner through PREP-A1B. Execution needs a separate AAR |
| Activity | CA-2 (ICP §12.4), session S-1 (ICP §11.4) |
| Governing issues | #53 (VO-05, VO-14, VO-15); #67 (VO-13 documentation); #68 (VO-17, VO-18 documentation) |
| Baseline | `main` at `ec27150`; HW design Revision 2 §6 (distribution, Figure E1 `docs/design/figures/hardware_v2/power_distribution_as_built.svg`), §8.2, §18, §19.4; ICP Revision 2 §10.4, §10.6, §12.2 |
| Physical configuration | PC-0 only |
| Software and firmware | None |
| Status vocabulary | [AD] [OR] [MS] [EXP] [ACT] [PE] [AE]: see [README](README.md#status-vocabulary-used-in-the-data-sheets) |

## 2. Objective

Establish the as-built distribution (Blocks #1–#3, fuse and holder, master switch, conductors,
terminals, connectors) by inspection and continuity, identify every distribution component from
its markings, collect its manufacturer documentation, and record a suitability conclusion per
component. Conclusions are kept separate for reliance **from any source** (L-4a, L-5) and
**against battery fault energy** (L-4b). Collect the motor, Jetson-carrier and GeeekPi data that
VO-13, VO-17 and VO-18 require from documentation. Record the point at which the laboratory
supply will later be connected.

## 3. Identifiers served

| Identifier | What this procedure records | Gate it feeds |
|---|---|---|
| VO-05 | Distribution continuity, terminal tightness (without rework), routing | L-3 → integrated power-up through the distribution (CB-0 onward unless on the computers' own adapters) |
| VO-14 | Main fuse: identity, DC voltage rating, DC interrupting capability, time-current characteristic, holder rating, coordination | L-4a (any source), L-4b (battery), H-1 |
| VO-15 | Master switch, terminal strips, conductors (including the 18 AWG jumpers), connectors | L-5, H-1 |
| VO-13 (documentation) | Motor SKU-GS20179-04: gear ratio, encoder PPR and counting convention, encoder output type, rated and stall current | DD-01 preliminary suitability, L-14a, H-2 |
| VO-17 (documentation) | Jetson carrier input range and polarity from official NVIDIA documentation | Battery policy (H-5); VO-17 voltage-under-load part is CB-4 |
| VO-18 (documentation) | GeeekPi exact model, input range, output and USB-PD behaviour from documentation | Battery policy; Pi power budget; under-load part is CB-4 |

## 4. Scope and exclusions

**In scope:** visual inspection and photographs; continuity in PC-0; non-invasive tightness check;
length measurement; reading markings, including opening the fuse holder to read the fuse; toggling
the master switch with the robot in PC-0; unplugging the Jetson DC plug, the GeeekPi plug and the
Nano USB cables at the Jetson, if the AAR permits it; documentation research.

**Excluded:**

- energization; any measurement under load (VO-16 and the under-load parts of VO-17/VO-18 are
  CB-4);
- rework of any kind: no re-tightening, re-termination, replacement or adding of fuses or
  labels. A replacement need is decided by the owner at **H-1** and carried out as a controlled
  hardware change under its own authorization (ICP §12.4);
- computing a prospective fault current from the battery's "120C" rating, or treating the
  owner-reported 250 VDC fuse rating as a DC interrupting capability. Neither is established by
  those figures (HW §6.2, §6.8, §19.4);
- substituting datasheets of other JGA25-371 variants for SKU-GS20179-04 (HW §8.2);
- selecting DD-01 parts or writing the DD-01 design record.

## 5. Configuration, prerequisites and authorization

### 5.1 Hardware configuration

PC-0 as established and verified by **PROC-CA-1 §6.1** (shared S-1 step): master switch OFF,
battery disconnected at the XT60 and stored away from the robot, no laboratory supply, all energy
sources listed there addressed, and discharge verified by the §6.1 method (|V| + U ≤ 0.05 V,
owner decision OD-PREP-02) at `#2.1`/`#2.2`, `#3.2`/`#3.1` and the robot-side XT60. If CA-2 runs in
a separate sitting, repeat PROC-CA-1 §6.1 first.

**Ground-path isolation.** The Motor Nano and Sensor Nano USB cables join the PCB ground and the
Sensor Nano ground to the Jetson ground. The Jetson DC plug joins the Jetson ground to `#3.3`. These
are parallel paths around the Block #3 ground jumpers (HW §6.11). A broken jumper would still read
continuous through them. Before the ground-path tests of §6.6:

1. the Jetson USB port map is recorded (**PROC-CA-3 §6.4**, which must come first);
2. both Nano USB cables are unplugged at the Jetson end, and the Jetson DC plug and the GeeekPi
   plug are unplugged. The GeeekPi plug is unplugged so that row I2 of §6.6 sees only the
   documented `VBAT_SW` network.

They are restored in §6.10. This is de-energized harness isolation, not rework.

### 5.2 Ladder rows (ICP §12.2)

No ladder row gates PC-0 inspection. CA-2 **produces** evidence for the following rows. The rows
are satisfied only by owner acceptance at **H-1**.

| Row | Content | Kept distinct because |
|---|---|---|
| L-3 | Distribution wiring continuity, terminals, routing (VO-05) | — |
| L-4a | Fuse and holder: voltage and current ratings, time-current characteristic, coordination with conductors and downstream components (VO-14 part) | Applies to **every powered activity through the distribution, from any source**, including the laboratory supply (PC-2) |
| L-4b | Fuse DC interrupting capability against the battery's prospective fault current (VO-14) | Applies to **every battery-powered activity, including bench work**. Not relied on with the laboratory supply (ICP §10.6) |
| L-5 | Master switch, terminal strips, conductors and connectors suitable for the currents of the activity (VO-15) | Applies whenever they carry current, whatever the source |
| L-5S | Laboratory supply, its leads and connection point | Established by CA-5 and the PC-2 activity procedure; CA-2 records only the connection point (§6.8) |

### 5.3 Equipment and instrument readiness

| Equipment | Use | Readiness required (PROC-CA-5) |
|---|---|---|
| AstroAI DM6000AR, leads, grabbers | Continuity, discharge check | S0-A, S0-C1 |
| Tape measure (mm), caliper if available | Lengths, connector dimensions | — |
| Camera, magnifier, torch | Markings, photographs | — |
| Screwdriver to open the fuse-holder cap only if it needs one | Reading the fuse | — |
| Internet access on the workstation | Manufacturer documentation | — |

Measurement conventions and the classification rules are those of **PROC-CA-1 §5.5**: C
(conductor, R_corr + U ≤ 1.0 Ω, owner decision OD-PREP-01), O (open) and N:m (component-mediated),
with the mapping rule. A DMM shows connectivity, not milliohm contact quality. Contact, terminal,
fuse and switch resistances are characterized as voltage drops under load in CB-4 (VO-16).

### 5.4 Activity authorization record (AAR) — template

Use the **common S-1 AAR template** in the [procedures README](README.md#common-s-1-activity-authorization-record-template).
It is pre-populated for CA-1, CA-2 and CA-3. If CA-2 is authorized alone, post it on #53 with the
other procedures' rows struck. The handling CA-2 needs, each to be permitted there:

| Handling | Used in |
|---|---|
| Opening the fuse-holder cap, removing the fuse to read its markings, re-inserting the **same** fuse in the same orientation | §6.2 item 3; P4 |
| Operating the master switch ON and back OFF with the robot in PC-0 (unpowered) | §6.5 P9, L3, L4 |
| Unplugging and re-plugging the Jetson DC plug and the GeeekPi plug | §5.1, §6.6, §6.7 |
| Unplugging and re-plugging both Nano USB cables at the Jetson, after the CA-3 port map | §5.1, §6.6 |
| Unmating and re-mating H-J5 at the PCB J5, for localization only (shared with CA-1) | §6.6 row I2 |
| No re-tightening, re-termination, replacement or labelling | Throughout |

## 6. Method

Reference: HW §6.3 block tables and Figure E1. Write the ACTUAL observation next to each
as-designed value. A difference is a finding, not a correction.

### 6.1 Configuration

Confirm PC-0 (§5.1). Record the AAR reference and the CA-1 §6.1 discharge readings that this
sitting relies on.

### 6.2 Component identification and visual inspection

For each item, record every marking verbatim, photograph it, and note the condition (cracks,
discoloration, melting, corrosion, loose parts).

| # | Item | As-designed / owner-reported | Markings: manufacturer, part number, ratings [ACT] | Condition [ACT] | Photo |
|---|---|---|---|---|---|
| 1 | XT60 on the robot's battery lead | Red/black 14 AWG [OR]; gender: ____ | | | P01 |
| 2 | Block #1 (2-position, dual row) | [OR] | | | P02 |
| 3 | Main fuse (open the holder cap if the AAR permits; re-insert the **same** fuse in the same orientation) | 12 A, 5 × 20 mm glass, fast-blow [OR]; 250 VDC owner-reported; manufacturer unknown | End-cap text in full (current, voltage, letter code, manufacturer logo, approval marks) | | P03, P04 |
| 4 | Fuse holder (inline, screw type) | Rating unknown [OR] | | | P05 |
| 5 | Block #2 (4-position, dual row) | [OR] | | | P06 |
| 6 | Master switch | Illuminated toggle; supplier rating 12 VDC / 20 A [OR]; soldered | Body marking, terminal markings (input, output, lamp) | | P07, P08 |
| 7 | Block #3 (12-position, dual row) | [OR] | | | P09 |
| 8 | Jetson DC plug (DC5525) and lead | 16 AWG ≈ 0.24 m [OR] | | | P10 |
| 9 | GeeekPi DC plug (3.5 × 1.35 mm) and lead | 18 AWG, 100 mm [OR] | | | P11 |
| 10 | Divider leads to perfboard TB-IN | 18 AWG, 220 mm [OR] | | | P12 |
| 11 | H-J5 leads (both black) and J5 housing | Molex 2147501021 per selection record; "214750" [OR] | | | P13 |
| 12 | Switch lamp ground lead (`#2.2B`) | 14 AWG [OR] | | | P07 |

The letter code on a 5 × 20 mm fuse (IEC 60127-2 style marking) states a breaking capacity class
at **AC**. It does not establish a DC interrupting capability. Record it; do not infer a DC rating
from it.

### 6.3 Conductors: gauge, insulation, termination, routing, length

One row per conductor run. Gauge from the printed insulation marking if present; otherwise write
"[OR] n AWG; not marked". Insulation from its marking (material, temperature rating, voltage).
Termination: bare strands under a clamp, solder-tinned strands under a clamp, ferrule, ring/fork
crimp, solder. Routing: chafe points, sharp edges, pinch points, tension, proximity to hot or
moving parts, bundling with other conductors. Length: tape along the route, ±5 mm.

| # | Run | As-designed [OR] | Gauge marking [ACT] | Insulation marking [ACT] | Termination each end [ACT] | Routing observations [ACT] | Length (mm) [ACT] |
|---|---|---|---|---|---|---|---|
| 1 | XT60 + → `#1.1A` | Red 14 AWG | | | | | |
| 2 | XT60 − → `#1.2A` | Black 14 AWG | | | | | |
| 3 | `#1.1B` → fuse holder | Red 16 AWG | | | | | |
| 4 | Fuse holder → `#2.1A` | Red 16 AWG | | | | | |
| 5 | `#1.2B` → `#2.2A` | Black 14 AWG | | | | | |
| 6 | `#2.1B` → switch input | Red 14 AWG | | | | | |
| 7 | Switch output → `#2.3B` | Red 14 AWG | | | | | |
| 8 | `#2.2B` → switch lamp ground | Black 14 AWG | | | | | |
| 9 | `#2.2B` → `#2.4B` jumper | Black 14 AWG | | | | | |
| 10 | `#2.3A` → `#3.2A` | Red 14 AWG | | | | | |
| 11 | `#2.4A` → `#3.1A` | Black 14 AWG | | | | | |
| 12–16 | Red jumpers `#3.2B→#3.4B→#3.6B→#3.8B→#3.10B→#3.12B` (one row each) | Red 18 AWG, ≈ 30 mm assumed in HW §6.8 | | | | | |
| 17–21 | Black jumpers `#3.1B→#3.3B→#3.5B→#3.7B→#3.9B→#3.11B` (one row each) | Black 18 AWG | | | | | |
| 22 | `#3.3A/#3.4A` → Jetson plug | 16 AWG, ≈ 0.24 m | | | | | |
| 23 | `#3.5A/#3.6A` → GeeekPi plug | 18 AWG, 100 mm | | | | | |
| 24 | `#3.7A/#3.8A` → perfboard | 18 AWG, 220 mm | | | | | |
| 25 | `#3.11A/#3.12A` → J5 (H-J5) | Both black 18 AWG, ≈ 150 mm | | | | | |

### 6.4 Terminal tightness (without rework)

For each occupied terminal: confirm visually that the conductor is fully under the clamp, no
strands escape, and no insulation is clamped. Apply a **light hand pull** along the conductor axis
without bending it at the terminal. Record **secure / moves / loose**. **Do not turn any screw.** A
torque check with a torque driver can change the state and is therefore not part of this
procedure. The manufacturer's tightening torque, if documented, is recorded in §7 for a later,
separately authorized action.

| Block | Position and side | Conductors under the clamp (n, gauge) | Visual [ACT] | Pull result [ACT] | Photo |
|---|---|---|---|---|---|
| #1 | 1A, 1B, 2A, 2B | | | | |
| #2 | 1A–4B (8 rows) | | | | |
| #3 | 1A–12B (24 rows) | | | | |
| Fuse holder | Both wire entries | | | | |
| Switch | Solder joints (input, output, lamp) | | | | |

### 6.5 Positive-path continuity (VO-05)

AstroAI 600 Ω, REL applied (PROC-CA-1 §5.5). Master switch OFF unless the row says ON. Each row
measures one segment, so a fault is located, not only detected.

| # | From | To | Switch | Expected | R_corr (Ω) [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|---|
| P1 | XT60 + contact (robot side) | `#1.1A` | OFF | C | | | |
| P2 | `#1.1A` | `#1.1B` | OFF | C | | | |
| P3 | `#1.1B` | Fuse-holder input end | OFF | C | | | |
| P4 | Fuse-holder input end | Fuse-holder output end (fuse fitted) | OFF | C | | | |
| P5 | Fuse-holder output end | `#2.1A` | OFF | C | | | |
| P6 | `#2.1A` | `#2.1B` | OFF | C | | | |
| P7 | `#2.1B` | Switch input terminal | OFF | C | | | |
| P8 | Switch input terminal | Switch output terminal | OFF | **Not C**: N:x (lamp circuit, see L1–L4) | | | |
| P9 | Switch input terminal | Switch output terminal | **ON** (PC-0; return to OFF after the row) | C | | | |
| P10 | Switch output terminal | `#2.3B` | OFF | C | | | |
| P11 | `#2.3B` | `#2.3A` | OFF | C | | | |
| P12 | `#2.3A` | `#3.2A` | OFF | C | | | |
| P13 | `#3.2A` | `#3.2B` | OFF | C | | | |
| P14 | `#3.2B` | `#3.4B` (jumper) | OFF | C | | | |
| P15 | `#3.4B` | `#3.6B` | OFF | C | | | |
| P16 | `#3.6B` | `#3.8B` | OFF | C | | | |
| P17 | `#3.8B` | `#3.10B` | OFF | C | | | |
| P18 | `#3.10B` | `#3.12B` | OFF | C | | | |
| P19 | `#3.2A` | `#3.12A` (end to end) | OFF | C | | | |

Switch lamp circuit (internal topology unverified, HW §6.3). Informative readings, both
polarities, switch OFF and ON:

| # | Point A (red) | Point B | Switch | R, red on A [ACT] | R, swapped [ACT] |
|---|---|---|---|---|---|
| L1 | Switch input | Lamp ground terminal | OFF | | |
| L2 | Switch output | Lamp ground terminal | OFF | | |
| L3 | Switch input | Lamp ground terminal | ON | | |
| L4 | Switch output | Lamp ground terminal | ON | | |

Return the switch to **OFF** and photograph it (P07).

P8 and I3 (§6.6) are classified under PROC-CA-1 §5.5. A settled reading > 1 kΩ passes. A reading
≤ 1 kΩ is compared with L1–L4. If it is consistent with a path through the lamp, the result is
**inconclusive**, because the lamp topology is unverified (HW §6.3) and lifting the lamp lead is
rework; the owner decides. If it is not consistent with a lamp path, the switch does not open:
**fail**, safety finding.

### 6.6 Ground-path continuity (VO-05)

Ground-path isolation of §5.1 applied: port map recorded, both Nano USB cables unplugged at the
Jetson, Jetson DC plug unplugged. Record that this was done: ____.

| # | From | To | Expected | R_corr (Ω) [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|
| G1 | XT60 − contact (robot side) | `#1.2A` | C | | | |
| G2 | `#1.2A` | `#1.2B` | C | | | |
| G3 | `#1.2B` | `#2.2A` | C | | | |
| G4 | `#2.2A` | `#2.2B` | C | | | |
| G5 | `#2.2B` | `#2.4B` (14 AWG jumper) | C | | | |
| G6 | `#2.4B` | `#2.4A` | C | | | |
| G7 | `#2.4A` | `#3.1A` | C | | | |
| G8 | `#3.1A` | `#3.1B` | C | | | |
| G9 | `#3.1B` | `#3.3B` | C | | | |
| G10 | `#3.3B` | `#3.5B` | C | | | |
| G11 | `#3.5B` | `#3.7B` | C | | | |
| G12 | `#3.7B` | `#3.9B` | C | | | |
| G13 | `#3.9B` | `#3.11B` | C | | | |
| G14 | `#3.1A` | `#3.11A` (end to end) | C | | | |

Isolation between the supply nets and ground (switch OFF; isolation of §5.1 applied, GeeekPi plug
included). Classified under PROC-CA-1 §5.5; read after settling.

| # | Between | Expected (mechanism) | R [ACT] | Reversed [ACT] | Trend | Result |
|---|---|---|---|---|---|---|
| I1 | `#2.1` (`VBAT_UNSW`) – `#2.2` (`GND`) | N:x: the switch-lamp circuit only; compare with L1 | | | | |
| I2 | `#3.2` (`VBAT_SW`) – `#3.1` (`GND`) | N:c,r: battery divider R_div = 46.73 kΩ + 9.94 kΩ = 56.67 kΩ [AD], in parallel with the motor PCB and module (C5, C6, module C1; L298 supply structures, N:j). Wait ≥ 5 min [PE: 5 τ, τ ≈ 56.7 kΩ × 690 µF ≈ 39 s] | | | | |
| I3 | `#2.1` – `#3.2` (across the open switch) | Not C: N:x (lamp circuit); compare with P8 | | | | |
| I4 | XT60 + – XT60 − (robot side) | As I1 (the same network through the fuse) | | | | |

**I2 value check.** With the computers unplugged, the only documented resistive path is the
divider. The settled reading is expected between 0.9 × R_div and R_div + U [PE: the 10 % allows for
the divider resistors' tolerance and the leakage of the junction paths in parallel].

- Lower: an unexplained parallel path. Localize by unmating H-J5 at the PCB (if the AAR permits)
  and reading again: the motor PCB and module are then removed from the network. If the path is
  still unexplained: **fail** when ≤ 1 kΩ in both polarities, otherwise **inconclusive**, with a
  finding.
- Higher than R_div + U, or OL: the divider path is open or high. Inconclusive, with a finding
  for VO-22/VO-23 (CB-3); B-04a/b locate the leads.

A C in I1–I4, or a settled reading ≤ 1 kΩ in both polarities that no documented component
explains, is a **fail** and a safety finding: a short between a supply net and ground, or a closed
switch path. I1 and I4 ≤ 1 kΩ that agree with L1 follow the P8 rule (lamp path: inconclusive).

### 6.7 Branch continuity and polarity (VO-05)

| # | Branch | From | To | Expected | R_corr [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|---|
| B-02a | Jetson (plug unplugged) | `#3.4A` | Plug **centre** contact | C [EXP: centre = `VBAT_SW`] | | | |
| B-02b | Jetson | `#3.3A` | Plug **sleeve** | C | | | |
| B-02c | Jetson | `#3.4A` | Plug sleeve | N (the `VBAT_SW`–`GND` network, as I2) | | | |
| B-03a | GeeekPi (plug unplugged) | `#3.6A` | Plug centre | C [EXP: centre = `VBAT_SW`] | | | |
| B-03b | GeeekPi | `#3.5A` | Plug sleeve | C | | | |
| B-03c | GeeekPi | `#3.6A` | Plug sleeve | N (as I2) | | | |
| B-04a | Divider | `#3.8A` | Perfboard TB-IN + (row 1) | C | | | |
| B-04b | Divider | `#3.7A` | Perfboard TB-IN − (row 2) | C | | | |
| B-05 | Motor (H-J5) | — | — | Recorded in **PROC-CA-1 §6.6** (shared step); cite it | | | |

The plug polarity found here (B-02, B-03) is what the robot **applies**. Whether it is what the
Jetson carrier and the GeeekPi **require** is a documentation question (§6.9 W-2, W-3). A mismatch
is a safety finding.

### 6.8 Laboratory-supply connection point (input to L-5S, CA-5 and the PC-2 procedures)

ICP §10.6: the supply is connected de-energized at the battery connection point, feeding the
master switch, fuse and distribution.

| Item | Record [ACT] |
|---|---|
| Robot-side connector at the battery connection | Type (XT60 or other), gender, manufacturer marking |
| Its documented current rating [MS] and source | |
| Conductor on the robot side | Gauge marking, length |
| Mechanical access with the robot assembled for PC-2 | |
| Adapter needed from the supply's output terminals | Mating connector and gender; conductor gauge for the activity's current limit and transient; length; termination at the supply (banana or ring/fork) |
| Polarity marking available on the robot side | |

CA-2 does not select or build the adapter. The adapter requirement goes to the CA-5 accessory list
(PROC-CA-5 §9.10) as an item needed before the first PC-2 activity.

### 6.9 Documentation worksheets (VO-13, VO-17, VO-18)

For every value, record the document (title, document number, revision, date, page or section,
URL and retrieval date) and whether it applies to the **exact** installed part. A value from a
listing, forum or similar-looking product is written as such and is **not established**. Missing
means **not established**.

**W-1 Motor JGA25-371 "DC12V130RPM", SKU-GS20179-04 (VO-13; #67).** Other JGA25-371 variant
datasheets (126 rpm 1:34, Seeed 114090047) must not be substituted (HW §8.2).

| Parameter | Value [MS] | Source (document, page) | Applies to the exact SKU? (Y / N / unknown) | Status |
|---|---|---|---|---|
| Label text (photograph P14) | | Motor label | Y | [OR]/[ACT] |
| Rated voltage | | | | |
| No-load speed and current | | | | |
| **Rated load current** | | | | |
| **Stall current** (state the voltage) | | | | |
| Stall torque | | | | |
| **Gear ratio** | | | | |
| **Encoder PPR**, with the counting convention written verbatim: pulses per channel or counts; per motor-shaft or per output-shaft revolution | | | | |
| **Encoder output type**: open collector or push-pull; on-board pull-up values; Hall IC part number from the encoder board marking (CA-1 P20–P23) and that IC's datasheet | | | | |
| Encoder supply voltage range | | | | |
| Lead and connector pin functions | | | | |

Counts per wheel revolution are **not** computed here. VO-07 establishes them by measurement in
CB-6.

**W-2 Jetson Orin Nano developer kit carrier (VO-17; #68).**

| Parameter | Value [MS] | Official NVIDIA source (document number, version, page) | Status |
|---|---|---|---|
| Carrier and module identity from the labels (photograph P15) | | Label | [ACT] |
| DC input connector | | | |
| **Input voltage range** | | e.g. carrier specification SP-11324-001 if the owner can obtain it | |
| **Input polarity** (centre positive or negative) | | | |
| USB VBUS limits per port or stack | | User guide (HW §6.8 records 3 A per Type-A stack) | |
| Supplementary: NVIDIA power adapter label (output voltage, polarity symbol), if the owner has it | | Adapter label (photograph P16) | Supplementary evidence only |

The forum-reported 9–20 V range is not official (HW §6.8, DX-31). It stays **not established**
unless an official document states it.

**W-3 GeeekPi power board (VO-18; #68).**

| Parameter | Value [MS] | Source | Status |
|---|---|---|---|
| Exact model from the board or packaging marking (photograph P17) | | | |
| Input connector and polarity | | | |
| **Input voltage range** (wiki for EP-0225: 9–24 V; applies only if the model is confirmed) | | | |
| Output voltage and current rating | | | |
| USB-PD profile(s) offered to the Pi 5 | | | |
| Efficiency, protection features | | | |

Whether the Pi 5 recognizes a 5 A-capable supply is a powered observation (CB-0/CB-4), not part
of CA-2.

**W-4 Ratings of the L298N module for the DD-01 record (input to H-2).** Transcribe from HW §8.4
with page references to ST DS0218 and the MDU-1049 datasheet, and add the module's terminal-block
rating if marked. This collects the data in one place; it changes no HW value.

### 6.10 Restoration and as-left verification

1. Re-plug the Jetson DC plug and the GeeekPi plug, fully seated. Re-mate H-J5 at the PCB if it
   was unmated for localization.
2. Re-plug the Nano USB cables into **the same Jetson ports** recorded in PROC-CA-3 §6.4.
   Photograph them (P18).
3. Confirm the fuse is back in its holder with the cap secured, and the master switch is OFF
   (P19).
4. Re-check the rows that depend on re-plugged items: B-02a/b, B-03a/b (plugs inserted: measure
   `#3.4A` → a carrier-side point only if the owner identifies an accessible one; otherwise record
   "re-seated, visual"), and P4 (fuse fitted).
5. The as-left state is PC-0 (§11).

## 7. Component suitability worksheet (VO-14, VO-15; inputs to H-1 and DD-01 stage 1)

### 7.1 Fields

One record per component, in the CSV template `templates/CA-2_component_suitability.csv` or in the
evidence record:

| Field | Content |
|---|---|
| Identity | Manufacturer, part number, markings (§6.2); photo |
| Document reference | Title, number, revision, page, URL, retrieval date |
| Ratings [MS] | DC voltage; continuous current (with conditions: ambient, wire size, derating); DC interrupting or breaking capability; time-current characteristic (fuse); torque and wire range (terminals); temperature rating (insulation) |
| Load scenarios | HW Table 6-3 S4 and S7 currents for that component's position [PE: planning estimates, not measured] |
| Fault scenarios | On the battery: prospective fault current, **not established** unless an owner-accepted source exists (§7.3). On the laboratory supply: **not bounded by the set current limit**. The output capacitance and the current-limit response let a transient exceed it (ICP §10.6). PROC-CA-5 B8 and B10 characterize them into resistive test loads only, which says nothing about a lower-impedance fault, a capacitive load or a motor. The activity-specific protection assessment establishes the fault scenario before reliance |
| Estimated versus measured | All currents here are estimates. Measured values come from CB-4, CB-5 and CB-6 (VO-09, VO-16, VO-20) |
| Evidence | What was observed (§6) and documented |
| Missing information | Each item not documented |
| Disposition | **suitable / unsuitable / not established**, separately for **L-4a or L-5 (any source)** and, for the fuse, **L-4b (battery fault)** |
| Ladder row | L-4a, L-4b, L-5 |
| Action or owner decision | For example "replace with a part of documented DC interrupting rating (H-1)" or "accept for PC-2 only at current limit ≤ … A (H-1)" |

### 7.2 Components and planning currents

Planning currents are from HW §6.7 Table 6-3 at the high end of each envelope [PE]. The battery and
fuse current also include the small, unmeasured switch-lamp current. The 4.1 A motor figure is an
illustrative stress point from the L298 2 A DC absolute maximum per bridge, **not** a motor stall
current (HW §6.7).

| # | Component | Position | S4 current (12.6 / 11.1 / 9.0 V) | S7 current (12.6 / 11.1 / 9.0 V) | Rows |
|---|---|---|---|---|---|
| 1 | Main fuse (12 A, 5 × 20 mm glass, fast-blow [OR]) | `#1.1B` → `#2.1A` | 7.0 / 7.6 / 8.9 A | 9.0 / 9.7 / 11.0 A | L-4a, L-4b |
| 2 | Fuse holder | Same | Same | Same | L-4a |
| 3 | Master switch (12 VDC / 20 A supplier rating [OR]; pack up to 12.6 V) | `#2.1B` → `#2.3B` | 7.0 / 7.6 / 8.9 A (lamp topology unverified) | 9.0 / 9.7 / 11.0 A | L-5 |
| 4 | Block #1 | Battery input | As fuse | As fuse | L-5 |
| 5 | Block #2 | Switch interface | As fuse | As fuse | L-5 |
| 6 | Block #3, positions 1–2 (incoming) | Bus input | As fuse | As fuse | L-5 |
| 7 | 14 AWG main conductors (XT60 lead, switch leads, Block #2 → #3) | Main path | As fuse | As fuse | L-5 |
| 8 | 16 AWG fuse leads | Main path | As fuse | As fuse | L-5 |
| 9 | First 18 AWG jumpers `#3.2B→#3.4B` and `#3.1B→#3.3B` (whole bus load) | Block #3 side B | 7.0 / 7.6 / 8.9 A | 9.0 / 9.7 / 11.0 A | L-5 |
| 10 | Jumpers `#3.4B→#3.6B`, `#3.3B→#3.5B` | Block #3 | 3.3 / 3.4 / 3.7 A | 5.3 / 5.4 / 5.8 A | L-5 |
| 11 | Jumpers `#3.6B→…→#3.12B`, `#3.5B→…→#3.11B` | Block #3 | 2.1 A | 4.1 A | L-5 |
| 12 | Jetson lead, 16 AWG, and DC5525 plug | B-02 | 3.7 / 4.2 / 5.2 A | 3.7 / 4.2 / 5.2 A | L-5 |
| 13 | GeeekPi lead, 18 AWG, and 3.5 × 1.35 mm plug | B-03 | 1.2 / 1.3 / 1.7 A | 1.2 / 1.3 / 1.7 A | L-5 |
| 14 | Divider leads, 18 AWG | B-04 | ≤ 0.22 mA | ≤ 0.22 mA | L-5 |
| 15 | H-J5 leads (18 AWG) and Micro-Fit J5 (PCB header 43650-0200; receptacle 2147501021 per selection record) | B-05 | 2.1 A | 4.1 A | L-5 |
| 16 | Micro-Fit J6 (H-J6) and J4 (H-J4, 20 AWG) | Motor path on the PCB side | 2.1 A (branch) | 4.1 A (branch) | L-5; DD-01 stage 1 |
| 17 | XT60 (battery connection; future supply connection point) | Battery input | As fuse | As fuse | L-5; L-5S (adapter) |
| 18 | L298N module (documentation only, W-4) | Motor branch | 2.1 A | 4.1 A (stress point) | DD-01 stage 1 (L-14a) |

Conductor reference values (NEC Table 400.5(A)(1), flexible cord, **reference only**, HW §6.8):
18 AWG 7 A / 10 A; 16 AWG 10 A / 13 A; 14 AWG 15 A / 18 A (three / two current-carrying
conductors). The first jumper's S4 and S7 currents are in or above the range where that reference
calls for scrutiny, and the 12 A fuse exceeds the 18 AWG reference value (DX-36). Record the
insulation's temperature rating and the actual routing (bundling, enclosure) beside each conductor
conclusion, because suitability depends on them, not on the gauge alone.

### 7.3 Conclusions for H-1

| Row | Component(s) | Conclusion: suitable / unsuitable / not established | Basis (documents, comparison with the §7.2 currents, coordination) | Missing information | Action or owner decision proposed |
|---|---|---|---|---|---|
| L-4a | Fuse: DC voltage rating ≥ 12.6 V with regeneration margin; current rating; time-current characteristic | | | | |
| L-4a | Fuse holder: current and voltage rating | | | | |
| L-4a | Coordination: fuse time-current characteristic against the capability of the smallest protected conductors (18 AWG jumpers, J5 leads, GeeekPi leads) and of the downstream connectors | | | | |
| **L-4b** | Fuse **DC interrupting capability** against the battery's **prospective fault current** | | | | |
| L-5 | Master switch: DC rating at 12.6 V, breaking behaviour | | | | |
| L-5 | Terminal strips Blocks #1–#3 | | | | |
| L-5 | Conductors: 14, 16 and 18 AWG runs as recorded | | | | |
| L-5 | Connectors: XT60, DC5525, 3.5 × 1.35 mm, Micro-Fit J5/J6/J4 | | | | |

Rules for the conclusions (ICP §12.4 CA-2, HW §6.8, §19.4):

- **Not established is treated as unsuitable for reliance.** An undocumented rating is not
  established.
- The **250 VDC** marking or report and the battery's **"120C"** figure establish **neither** the
  fuse's DC interrupting capability **nor** the prospective fault current. Do not compute a fault
  current from the C-rating.
- An L-4b conclusion needs both (i) a documented DC interrupting rating of the identified fuse at
  the pack voltage and (ii) a prospective fault current from a source the owner accepts. Choosing
  that source is an H-1 owner decision. Options include battery manufacturer documentation, or a
  fuse whose documented DC interrupting rating bounds any credible value. CA-2 records what
  exists; it selects nothing.
- An L-4a or L-5 conclusion **for the laboratory supply only** may differ from the battery
  conclusion. With the battery disconnected its fault energy is absent, so L-4b is not relied on
  (ICP §10.6). The supply's fault current is **not** bounded by its set current limit: the output
  capacitance (PROC-CA-5 B8) and the current-limit response (B10) let a transient exceed it, and
  CA-5 shows that response only into resistive test loads. A supply-only conclusion therefore
  states its scope and its dependency, for example "suitable for PC-2 at a current limit ≤ x A,
  subject to the activity-specific protection assessment (output-capacitance discharge,
  current-limit transient, fuse time-current behaviour and semiconductor transient limits for that
  configuration, ICP §10.6, DD-01 stage 1)". That assessment is completed **before** the activity
  relies on the configuration, never during it. The conclusion's use still needs the owner's H-1
  acceptance.
- Margins and derating follow the manufacturer's documentation. Where it gives none, state the
  comparison without a margin and leave the judgement to the owner. CA-2 invents no margin.

The output feeds **H-1** (any replacement need, before any activity relying on the part) and
**DD-01 stage 1** preliminary suitability (ICP §10.4). Neither is decided here.

## 8. Acceptance criteria and their basis

| Identifier | Criterion | Basis |
|---|---|---|
| VO-05 | §6.5–§6.7 continuity equals HW §6.3 under the PROC-CA-1 §5.5 rules: each expected pair C, each O and N pair passes (no unexplained path, I2 value check included); §6.4 every terminal secure; §6.3 routing recorded with no unaddressed damage | ICP §12.4; HW §6.3, Figure E1 |
| VO-14 | §7.3 L-4a and L-4b conclusions recorded with documents and missing information | ICP §12.4 CA-2; HW §19.4 |
| VO-15 | §7.3 L-5 conclusions recorded per component | Same |
| VO-13, VO-17, VO-18 (documentation) | W-1, W-2, W-3 complete, each value with its source and status | HW Appendix A |

VO-14 and VO-15 **pass** as inspection and documentation obligations when the conclusions are
recorded. Whether the components are suitable is the owner's H-1 decision on those conclusions. A
completed inspection record does not accept any component for use: an undocumented or unsuitable
component stays "not established" or "unsuitable" until the owner decides at H-1. A
continuity deviation or damage is a finding (fail of VO-05 for that segment). Dispositions: pass /
fail / inconclusive per identifier (ICP §12.3).

## 9. Expected observations

All supply points at ≈ 0 V; every path segment C; supply nets above 1 kΩ to ground, I2 near the
divider value; switch open when OFF and
closed when ON; plug centres on `VBAT_SW`; markings largely incomplete for the fuse, holder,
switch and blocks (HW §6.3 records them unknown). Any observation not predicted is recorded. If it
suggests stored energy or damage, it is an abort (§10).

## 10. Abort conditions and operator response

Abort when: a discharge-check point does not meet |V| + U ≤ 0.05 V and is not falling, or a source
is found connected; smoke,
smell, heat, battery swelling; a damaged conductor, melted insulation or heat-discolored terminal
(do not pull-test it; photograph it); a part that will not separate or re-seat with normal force;
an action outside the AAR would be needed; an instrument misbehaves. Response as PROC-CA-1 §9:
stop, restore PC-0 if needed, photograph, record. The authorization ends. The finding goes on #53
and the owner decides.

## 11. Safe termination and as-left state

Master switch OFF; battery disconnected; fuse in its holder; every plug and USB cable re-seated in
its recorded port (§6.10); nothing tightened, replaced or labelled; PC-0. Data sheets, photographs
and documents in the session directory; manifest made.

## 12. Photo list

`<session>_CA-2_P<nn>_<subject>.jpg`, logged in `photo_log.csv`.

| # | Subject |
|---|---|
| P01 | XT60 on the robot's battery lead |
| P02 | Block #1, both sides |
| P03, P04 | Fuse in holder; fuse end caps (all text legible) |
| P05 | Fuse holder markings |
| P06 | Block #2, both sides |
| P07, P08 | Master switch: body marking; terminals and solder joints; final OFF position |
| P09 | Block #3, side A and side B (jumpers) |
| P10, P11 | Jetson and GeeekPi plugs and leads |
| P12 | Divider leads at Block #3 and TB-IN |
| P13 | H-J5 leads and J5 housing |
| P14 | Motor label (each motor) |
| P15 | Jetson carrier and module labels |
| P16 | NVIDIA power adapter label (if available) |
| P17 | GeeekPi board marking |
| P18 | Nano USB cables re-plugged in their recorded ports |
| P19 | As-left: fuse cap secured, switch OFF |
| P20+ | Any finding |

## 13. Completion evidence

Completed §6 data sheets (or `templates/CA-2_continuity.csv`), §7 worksheet
(`templates/CA-2_component_suitability.csv`), W-1 to W-4 with copies or links of the documents
(copies stay in the owner's store; the record cites them), photo log, manifest hash; evidence
record `docs/engineering_records/evidence/<date>_CA-2_distribution-inspection.md`. The owner
accepts it by pull request and links it from #53, #67 and #68.

## 14. Downstream dependencies

| Output | Consumed by |
|---|---|
| VO-05 accepted | L-3 → integrated power-up through the distribution (CB-0 onward unless on the computers' own adapters) |
| §7.3 L-4a and L-5 conclusions | **H-1** → every powered activity through the distribution, from any source, including PC-2 |
| §7.3 L-4b conclusion | **H-1** → every battery-powered activity, including bench work |
| W-1 (VO-13), component ratings, W-4 | DD-01 design record, preliminary suitability (stage 1) → H-2 → L-14a |
| §6.8 connection point | CA-5 accessory list; PC-2 activity procedures (CB-0 to CB-3, CB-5, CB-6 part 1); L-5S |
| W-2, W-3 | Battery warning and shutdown policy (AN-07, #44), H-5; CB-4 under-load measurements |
| Replacement needs | Owner decision at H-1; controlled hardware change under its own authorization |
