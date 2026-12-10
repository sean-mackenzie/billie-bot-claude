# PROC-CA-1 — PCB, harness and bridge-module inspection

## 1. Identification

| Field | Value |
|---|---|
| Procedure | PROC-CA-1-pcb-harness-inspection |
| Revision | B: PREP-A draft (revision A) corrected in PREP-A1B; accepted for use by the owner through PREP-A1B. Execution needs a separate AAR |
| Activity | CA-1 (ICP §12.4), session S-1 (ICP §11.4) |
| Governing issue | #64; supports #65 (VO-10 is an input to the DD-01 design record) |
| Baseline | `main` at `ec27150`; HW and SW designs Revision 2 (approved); ICP Revision 2 (approved); CAD tag `billiebot-cad-ros-baseline-v1.0.0`; PCB RevA KiCad source `hardware/electrical/motor_interconnect_pcb/RevA/kicad/` (nets re-exported with `kicad-cli` 10.0.5 and checked against HW §9.3 during PREP-A) |
| Physical configuration | PC-0 only |
| Software and firmware | None used. Firmware identity: *not established* (VO-01 is CB-1) |
| Status vocabulary | [AD] [OR] [MS] [EXP] [ACT] [PE] [AE]: see [README](README.md#status-vocabulary-used-in-the-data-sheets) |

## 2. Objective

Establish the as-built motor electronics without power: board identity, Motor Nano seating, the
continuity and order of every motor-PCB harness against the KiCad **copper**, encoder supply
polarity, absence of unintended connections, the installed L298N module against the MDU-1049
reference, motor suppression capacitors, and probe access for later powered work.

## 3. Identifiers served

| Identifier | What this procedure records | Gate it feeds |
|---|---|---|
| VO-02 | Motor Nano seating in J7/J8 (USB toward "USB ^ JETSON", no offset, not reversed) | L-1 → first power-up of the stack (CB-1) |
| VO-03 | PCB inspection; continuity of H-J3, corrected H-J4, H-J5, H-J6 | L-2 → any powered motor activity (CB-5) |
| VO-04 | H-J1/H-J2 pin mapping and encoder supply polarity | L-2 → CB-5 |
| VO-08 | Presence of motor suppression capacitors | Interpretation of CB-6 noise data |
| VO-10 | Installed L298N module against the MDU-1049 reference; jumpers; input resistance to ground | DD-01 design record, H-2 |
| Firmware README check 1 | Board identity silkscreen | L-2 record |
| Firmware README check 3 | Nano seating | L-1 record |
| Firmware README check 4 | Harness continuity and order | L-2 record |
| Firmware README check 5 | ENA/ENB installed, 5V_Enable removed | L-2 record; DD-01 |

## 4. Scope and exclusions

**In scope:** visual inspection, photographs, continuity and resistance in PC-0, and unmating and
re-mating of H-J3, H-J4 and H-J6 at the PCB end, and of H-J5 at the PCB end for localization only,
when the AAR permits it (§5.4).

**Excluded:**

- energizing anything: no battery, no supply, no USB host connected to either Nano;
- rework, re-crimping, re-termination, soldering, jumper changes or component changes. A
  deviation is a **finding** for a controlled change under its own authorization;
- firmware identity or installation (CB-1); `+5V_LOGIC` measurement (CB-2, VO-19); motor
  direction and encoder sign (CB-5, VO-06);
- use of the J4 silkscreen legend. It is wrong (DX-02). Use only the copper mapping
  **J4.1 OUT3, J4.2 OUT2, J4.3 OUT4, J4.4 OUT1**;
- reuse of any historical continuity or direction result (ICP §18.6). The 2026-08-25 bench
  records were taken with the previous, legend-wired J4 harness.

## 5. Configuration, prerequisites and authorization

### 5.1 Hardware configuration

| Item | State required during CA-1 |
|---|---|
| Battery | Disconnected at the XT60 and stored away from the robot |
| Master switch | Open (OFF) |
| Laboratory supply | Not connected |
| Motor Nano and Sensor Nano USB | Cables may stay plugged into the **unpowered** Jetson. **No other host** (laptop, hub, charger) is connected to either Nano: a powered USB host makes `+5V_LOGIC` live (firmware README, isolation rule 5) |
| Wheels | Stationary. Turning a wheel by hand generates a voltage through the motor (back-EMF) onto OUT1–OUT4 and, through the module diodes, onto `+12V`: wheels are not turned during measurements |
| Stored energy | PCB C5 470 µF and module C1 220 µF [AD], plus the bus loads, discharged and verified (§6.1) |

### 5.2 Ladder rows (ICP §12.2)

No ladder row gates an unpowered PC-0 inspection. CA-1 **produces** evidence for:

| Row | Content | This procedure's contribution |
|---|---|---|
| L-1 | Motor Nano correctly seated (VO-02) | §6.3 |
| L-2 | PCB inspected; H-J3, corrected H-J4, H-J5, H-J6 continuity; H-J1/H-J2 polarity (VO-03, VO-04) | §6.2, §6.4 to §6.9 |

Producing the evidence does not satisfy the row. The row is satisfied when the owner accepts the
evidence record (ICP §12.1, event 6).

### 5.3 Equipment and instrument readiness

| Equipment | Use here | Readiness required before relying on it (PROC-CA-5) |
|---|---|---|
| AstroAI DM6000AR, test leads, fine probe tips or grabbers | Continuity, resistance, discharge check (DCV) | S0-A (identity and specification), S0-C1 (lead resistance, continuity threshold, ohmmeter open-circuit voltage) |
| UNI-T UT61E+ | IN1–IN4 resistance to ground and to `+5V_LOGIC` (design-critical) | S0-A, S0-C1, S0-C2 |
| Camera (phone) | Photo list §11 | — |
| Magnifier or loupe, torch | Markings, solder joints, jumper states | — |
| Printed [PCB probe map](figures/pcb_reva_probe_map.svg) and HW §9.4, §8.4 and §18 tables | Point identification | — |
| Electrostatic precautions (wrist strap, if available, or touch chassis ground before handling) | Nano and module handling | Owner confirms availability |

Instrument settings:

- **Continuity and resistance:** AstroAI on the 600 Ω range (manual range if the meter allows it),
  with the REL/zero applied to the shorted leads before each block of readings; record the
  lead-short reading. **Use the resistance reading, not the beeper.** The beeper sounds below
  about 30 Ω and may sound up to 70 Ω [MS: DM6000AR manual]. That is too coarse to tell a
  conductor from a motor winding.
- **Design-critical resistances (IN1–IN4):** UT61E+ autorange; record range, reading and both
  probe polarities.
- **DCV discharge check:** AstroAI or UT61E+ on DC V, black lead on TP3 or the bus ground; method,
  range and uncertainty in §6.1. Readiness for this use: S0-A (the meter's DC voltage
  specification) and the functional check of §6.1.

### 5.4 Activity authorization record (AAR) — template

Use the **common S-1 AAR template** in the [procedures README](README.md#common-s-1-activity-authorization-record-template),
posted on #64. It is pre-populated for CA-1, CA-2 and CA-3. If CA-1 is authorized alone, strike
the rows of the other procedures. The handling CA-1 needs, each to be permitted there:

| Handling | Used in |
|---|---|
| Opening the robot for access (covers listed) | Throughout |
| Unmating and re-mating H-J3, H-J4, H-J6 at the PCB end | §6.5 (option c), §6.8, §6.10 configuration M |
| Unmating and re-mating H-J5 at the PCB J5, for localization only | §5.5 localization |
| Unplugging and re-plugging the Jetson DC plug, the GeeekPi plug and both Nano USB cables at the Jetson (after the CA-3 port map) | §5.5 localization (shared with CA-2) |

### 5.5 Measurement conventions and classification rules

**Lead resistance.** Short the leads, apply REL (or record the reading R_lead), and repeat at the
start of every table. The corrected value is R_corr = R_displayed (with REL) or R_displayed − R_lead
(without REL).

**Expected classes.** Every cell or row of a resistance table states one:

| Symbol | Meaning | Typical case |
|---|---|---|
| **C** | Intended conductor path | A harness conductor, a PCB trace, a closed switch |
| **O** | Expected open: no conductor and no component between the two points in the measured configuration | Unmated H-J4: winding to winding, winding to encoder circuits |
| **N:m** | Expected component-mediated path, no conductor, through the mechanism m stated in the cell: **w** motor winding; **j** semiconductor junctions; **c** capacitor charging; **r** documented resistor; **x** loads whose DC behaviour is not documented (computers, converters, a lamp) | Supply nets in place; IN and encoder lines through the Nano and the L298; a winding between two outputs |

**Decision rules.** The C rule is owner decision **OD-PREP-01**. The O and N rules are [PE], with
their basis below. U is the meter's bound at the reading on the range used [MS, S0-A], plus the
REL repeatability.

| Expected | Pass | Fail | Inconclusive |
|---|---|---|---|
| C | R_corr + U ≤ 1.0 Ω | R_corr − U > 1.0 Ω, or OL | Otherwise (about 0.7–1.3 Ω on the AstroAI 600 Ω range): re-seat the probes and repeat once; if still between, inconclusive |
| O | OL on the meter's highest resistance range, or a settled reading ≥ 10 MΩ | A settled reading < 10 MΩ that persists with hands off the probes and after re-probing, and no component explains it | A persistent reading < 10 MΩ explained by a part found during the inspection that is not in the design (recorded; owner disposition) |
| N:m | Settled reading > 1 kΩ **and** consistent with the stated mechanism (below). N:w: a finite, stable winding reading | A settled reading ≤ 1 kΩ in both probe polarities that no documented component explains. N:w: OL (open motor path) | Above 1 kΩ but inconsistent with the mechanism; or explained only by a part found during the inspection that is not documented (recorded; owner disposition) |

Mechanism consistency for N:m:

- **w** (winding): finite and stable; both motors comparable; recorded as R_w. R_w ≤ 2 Ω makes the
  in-place matrix of that motor inconclusive, and the unmated method of §6.9 applies.
- **j** (junctions): at an ohmmeter test voltage below about 0.4 V (S0-C1 measures it for both
  meters), a junction path reads high in both polarities, ≥ 10 kΩ [PE]. With a higher test
  voltage, a forward junction may read lower **in one polarity only**. A low reading in both
  polarities is not explained by junctions.
- **c** (capacitive): the reading rises with time to a higher settled value. Read after the trend
  stops, at least for the wait the row states. A reading that is low and stable from the start is
  not explained by capacitance.
- **r** (documented resistor): within the documented value ± (tolerance + U); lower means a
  parallel path.
- **x** (undocumented loads): only the 1 kΩ screen applies; the value is recorded.

**Probe polarity.** Read N cells once. Read the reversed polarity as well when the first reading is
≤ 10 kΩ on a j cell or ≤ 1 kΩ on any N cell. A resistive path ≤ 1 kΩ reads ≤ 1 kΩ in both
polarities, so a first reading above 1 kΩ already excludes it.

**Basis of the rules.**

- **C ≤ 1.0 Ω (OD-PREP-01):** an expected path is a crimped or soldered conductor. The harness wire
  alone is of the order of 0.01–0.05 Ω (24 AWG ≈ 0.084 Ω/m for the 16 cm H-J1/H-J2 [PE]; shorter or
  heavier elsewhere). The AstroAI 600 Ω range bound near 0 Ω is about ±0.3 Ω (±(1.5 % + 3 digits)
  at 0.1 Ω resolution [MS], confirmed in S0-A). A reading above 1.0 Ω does **not** establish
  isolation: that is what the O and N rules are for.
- **O, OL or ≥ 10 MΩ:** at the highest voltage on the robot (12.6 V), a 10 MΩ path carries
  ≤ 1.3 µA, negligible against every load and signal source on these nets. Both meters resolve
  10 MΩ (AstroAI 60 MΩ range [MS]; UT61E+ confirmed in S0-A). The rule detects unintended paths at
  the ohmmeter's test voltage. It is **not** an insulation-resistance requirement: no insulation
  test voltage is applied, and none is required by the baseline. O cells are read on autorange
  or on the highest range, with fingers off the probe tips (a hand across the probes reads in the
  megohm range).
- **N screen 1 kΩ:** apart from the motor windings (N:w), no documented component on these nets
  presents a DC path below 1 kΩ at the ohmmeter's test voltage. The lowest documented resistances
  are the module's LED resistor R1 (1 kΩ, in series with the LED, which does not conduct at that
  voltage) and the battery divider (46.73 kΩ + 9.94 kΩ [AD]). A settled reading ≤ 1 kΩ in both
  polarities is therefore an unexplained, potentially hazardous path: a short or partial short
  between supply nets, or onto a signal line. For example, a 2 Ω path between `+12V` and `GND`
  fails here.
- **j ≥ 10 kΩ:** two or more junctions in series, or one reverse-biased junction, at ≤ 0.4 V pass
  only leakage. A reading between 1 kΩ and 10 kΩ on a j cell needs an explanation, for example
  pull-up or pull-down resistors found on the module (§6.10) or the encoder board (VO-13). It is
  recorded and resolved, not accepted silently.

**Mapping rule.** A harness mapping passes only when every C cell passes, every O and N cell of
its matrix passes, and the §6.4 rows involving its nets pass. An expected mapping cannot pass
while an unexplained path remains between nets of that harness, or between a supply net and
ground.

**Localization.** An unexplained reading is localized only by the de-energized harness isolation
that the AAR permits: unmating H-J3, H-J4, H-J6, and H-J5 at the PCB; unplugging the Jetson DC
plug, the GeeekPi plug and the Nano USB cables at the Jetson. Nothing is cut, lifted or reworked.
A path that remains unexplained within the AAR is classified by the table above.

**Further limits.**

- Capacitors (C1–C4 and C6 on the PCB, C5, module C1/C2, bus loads) make readings between supply
  nets drift upward as they charge; record the trend (rising, stable).
- Semiconductor junctions (Nano and L298 input structures, module diodes, Nano USB protection)
  conduct above roughly 0.5 V; a Schottky junction conducts at less. The AstroAI ohmmeter's
  open-circuit voltage is stated as about 0.25 V [MS]; S0-C1 measures the actual value for both
  meters.
- A DMM cannot measure contact or crimp resistance at milliohm level. CA-1 establishes
  connectivity, not contact quality. Voltage drops under load are VO-16 (CB-4).

**Uncertainty column.** For each reading, write the bound of the range used (for example
"±(1.5 % + 0.3 Ω)", AstroAI 600 Ω).

## 6. Method

Figure: [PCB RevA probe map](figures/pcb_reva_probe_map.svg) (top view; pads from the KiCad
copper). Connector circuit numbers are the manufacturer's numbers (HW §18.2).

### 6.1 Establish PC-0 (shared step for S-1)

1. Confirm the AAR is posted and valid for this session. Record its link in the session header.
2. Master switch **OFF**. Photograph it (P01).
3. Disconnect the battery at the XT60. Store the battery away from the robot. Photograph the
   disconnected XT60 (P02).
4. Confirm no USB host other than the unpowered Jetson is connected to either Nano. Confirm the
   laboratory supply is not connected. **Energy sources in PC-0:** the battery (disconnected), the
   laboratory supply (not connected), a powered USB host (none), stored energy in capacitors (PCB
   C5, C6, C1–C4; module C1, C2; the Jetson-carrier and GeeekPi inputs) and motor back-EMF (wheels
   not turned). Any other externally powered source found connected (an instrument or fixture) is
   disconnected before contact.
5. Wait at least **5 minutes** after step 3 [PE]. With the master switch open, the `VBAT_SW`
   bus discharges through its loads, and at least through the battery-measurement divider
   (46.73 kΩ + 9.94 kΩ [AD]). For PCB C5 and module C1 alone (690 µF [AD]) the divider gives
   τ ≈ 56.7 kΩ × 690 µF ≈ 39 s, so 5 min ≈ 7.7 τ. The Jetson-carrier and GeeekPi input
   capacitances are unknown and add to the bus capacitance. **The wait is therefore only a
   starting point; the measurement of step 6 is what establishes discharge.**
6. **Discharge verification (owner decision OD-PREP-02).**
   - *Meter functional check (live–dead–live).* Use the same meter, leads and DC V function
     throughout. Before the readings, measure a known source, for example a fresh AA cell
     (≈ 1.5–1.6 V): the meter must read it, and show a negative value with the leads reversed.
     Repeat after the readings. Confirm the leads are in the V and COM jacks.
   - *Range.* Start on a range that covers the highest voltage that could be present (battery up
     to 12.6 V: the 60 V range, or autorange). If the reading is below the next lower range, repeat
     on the lowest range that displays it (AstroAI 6 V range, 1 mV resolution, or 600 mV range),
     so that the meter's bound is small against 0.05 V.
   - *Readings.* Record the sign.

   | Point (+ / −) | Net | Expected [EXP] | Measured, signed (V) [ACT] | Range | U (bound at the reading) | \|V\| + U ≤ 0.05 V? |
   |---|---|---|---|---|---|---|
   | TP1 / TP3 | `+12V` (= `VBAT_SW` via H-J5) | ≈ 0 V | | | | |
   | TP2 / TP3 | `+5V_LOGIC` | ≈ 0 V | | | | |
   | `#3.2` / `#3.1` (Block #3) | `VBAT_SW` | ≈ 0 V | | | | |
   | `#2.1` / `#2.2` | `VBAT_UNSW` | ≈ 0 V | | | | |
   | Robot-side XT60 + / − | Battery input | ≈ 0 V | | | | |

   **Acceptance:** |V_measured| + U ≤ 0.05 V at every point, where U is the meter's bound at the
   reading on the range used [MS] (for example AstroAI 6 V range, ±(0.8 % + 3 digits of 1 mV):
   about 3.4 mV near 0.05 V). The criterion applies to the **magnitude**: a negative reading counts
   as much as a positive one. Basis: small against the ohmmeter's own test voltage (≈ 0.25 V), so
   it cannot bias the resistance readings. If a point does not meet it, wait 5 more minutes and
   measure again. A reading that is not falling towards 0 V means a source is still connected:
   **abort** (§9).
7. Take the as-found photographs P03–P10 (§11) **before touching any connector**.

### 6.2 Board identity and visual inspection (firmware README check 1; VO-03 inspection part)

| # | Item | Expected [AD] | Observed [ACT] | Photo | Disposition |
|---|---|---|---|---|---|
| 1 | Board title silkscreen | "BILLIEBOT MOTOR INTERCONNECT REV A" | | P11 | |
| 2 | Firmware requirement silkscreen | "REQUIRES FIRMWARE: REV B" | | P11 | |
| 3 | Populated parts | C1–C4, C5 470 µF/25 V, C6 100 nF, F1 RXEF050, J1–J8, TP1–TP11 (HW §9.2) | | P12 | |
| 4 | C5 polarity | + to pad 1 (`+12V`) | | P12 | |
| 5 | Solder joints visible from the top | No bridges, cold joints, lifted pads, cracks | | P12 | |
| 6 | Mechanical | Board secured; no strain on connectors; no conductive debris | | P12 | |
| 7 | Visible damage, heat discoloration | None | | | |

### 6.3 Motor Nano seating (VO-02; firmware README check 3)

1. Visually confirm and photograph (P13, P14): the Nano's USB connector at the "USB ^ JETSON"
   end; 15 pins of each Nano row inside the 15 sockets of J7 and J8 (count from both ends); no
   pin outside a socket; the Nano parallel to the board.
2. Electrical seating check. Identify each Nano pin by the Nano's **own** silkscreen. Probe the
   top of the Nano header pin (its solder joint on the Nano) against the PCB point. AstroAI, REL
   applied.

| # | Nano pin (Nano label) | Socket [AD] | PCB point | Expected | R_corr (Ω) [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|---|
| 1 | D3 | J8.10 | TP8 | C | | | |
| 2 | D9 | J8.4 | TP9 | C | | | |
| 3 | D10 | J8.3 | TP10 | C | | | |
| 4 | D11 | J8.2 | TP11 | C | | | |
| 5 | A4 | J7.8 | TP4 | C | | | |
| 6 | A5 | J7.9 | TP5 | C | | | |
| 7 | D6 | J8.7 | TP6 | C | | | |
| 8 | D7 | J8.6 | TP7 | C | | | |
| 9 | 5V | J7.12 | F1 pin 1 (`NANO_5V_RAW`, right-hand F1 pad on the map) | C | | | |
| 10 | GND (left row) | J7.14 | TP3 | C | | | |
| 11 | GND (right row) | J8.12 | TP3 | C | | | |
| 12 | D2 (offset detector) | J8.11 | TP8 | N:j | | | |
| 13 | D4 (offset detector) | J8.9 | TP8 | N:j | | | |
| 14 | D12 (offset detector) | J8.1 | TP11 | N:j | | | |
| 15 | A3 (offset detector) | J7.7 | TP4 | N:j | | | |
| 16 | A6 (offset detector) | J7.10 | TP5 | N:j | | | |

Rows 12–16 join two Nano pins only through the microcontroller's pin structures (N:j). A
reversed or offset Nano fails rows 1–11 or reads C on an offset detector. **VO-02 passes** when the
visual checks agree and rows 1–16 all pass under §5.5.

### 6.4 Unintended connections between nets (VO-03)

All harnesses as found (mated). Read after settling (§5.5). Classify each row under §5.5. Rows
1–3 are the supply pairs: there, a settled reading ≤ 1 kΩ in both polarities is a **fail** and a
safety finding unless localization (§5.5) explains it by a documented component. With the
computers plugged in, their inputs are part of the network (x). The value check of the `VBAT_SW`
network against the divider is made with them unplugged in PROC-CA-2 §6.6, row I2.

| # | Point A | Point B | Nets | Expected (mechanism) | R_corr [ACT] | Reversed [ACT] | Trend | Class | Disposition |
|---|---|---|---|---|---|---|---|---|---|
| 1 | TP1 | TP3 | `+12V` – `GND` | N:c,r,x: C5, C6, module C1; divider 56.7 kΩ via `VBAT_SW`; computer and converter inputs if plugged. Wait ≥ 5 min [PE: 5 τ] | | | | | |
| 2 | TP2 | TP3 | `+5V_LOGIC` – `GND` | N:c,j,x: C1–C4, module C2; Nano; encoders; module LED and R1; Jetson USB via the Nano cables | | | | | |
| 3 | TP1 | TP2 | `+12V` – `+5V_LOGIC` | N:j,x: L298 supply structures; module | | | | | |
| 4 | TP8 | TP9 | IN1 – IN2 | N:j (Nano pins, L298 inputs; module pull-downs, if §6.10 finds them, add about 2 × R_pd) | | | | | |
| 5 | TP9 | TP10 | IN2 – IN3 | N:j | | | | | |
| 6 | TP10 | TP11 | IN3 – IN4 | N:j | | | | | |
| 7 | TP8 | TP1 | IN1 – `+12V` | N:j | | | | | |
| 8 | TP9 | TP1 | IN2 – `+12V` | N:j | | | | | |
| 9 | TP10 | TP1 | IN3 – `+12V` | N:j | | | | | |
| 10 | TP11 | TP1 | IN4 – `+12V` | N:j | | | | | |
| 11 | TP4 | TP5 | ENC_L_A – ENC_L_B | N:j,r (encoder outputs; pull-ups, if present, about 2 × R_pu: VO-13) | | | | | |
| 12 | TP6 | TP7 | ENC_R_A – ENC_R_B | N:j,r | | | | | |
| 13 | TP4 | TP1 | ENC_L_A – `+12V` | N:j | | | | | |
| 14 | TP5 | TP1 | ENC_L_B – `+12V` | N:j | | | | | |
| 15 | TP6 | TP1 | ENC_R_A – `+12V` | N:j | | | | | |
| 16 | TP7 | TP1 | ENC_R_B – `+12V` | N:j | | | | | |
| 17 | F1 pin 1 | F1 pin 2 | `NANO_5V_RAW` – `+5V_LOGIC` through F1 (cold PTC) | N:r: compare with the RXEF050 resistance range [MS: Littelfuse RXEF datasheet, cited in the evidence record]; OL is a finding | | | | | |

IN1–IN4 to `GND` and to `+5V_LOGIC` are measured with the UT61E+ in §6.10.

### 6.5 H-J3 — control harness (VO-03; check 4)

H-J3: AndyMark am-2993, JST XHP-4 at J3 to split 0.1" leads on the module IN header; J3.n → INn
[AD/OR]. The split leads carry no numbers at the far end (HW §18.2).

Module-side access, in order of preference (record which was used):

- **(a)** the solder joint of the module's IN header pin, if reachable;
- **(b)** the L298 input pins on the Multiwatt15 package (IN1 pin 5, IN2 pin 7, IN3 pin 10,
  IN4 pin 12 [MS: ST DS0218]), with a fine probe;
- **(c)** with the AAR permitting it, unmate H-J3 at the PCB J3 (photograph P15 first) and probe
  the XHP housing contacts (cable face) instead of TP8–TP11. A short between adjacent IN pins
  from the probe does no harm in PC-0, but it falsifies the reading: probe one pin at a time.

Record the module header's silkscreen order (P16) and the colour of each split lead.

| PCB point (net) | Module IN1 | Module IN2 | Module IN3 | Module IN4 | Lead colour [ACT] |
|---|---|---|---|---|---|
| TP8 / J3.1 (IN1) | **C** | N:j | N:j | N:j | |
| TP9 / J3.2 (IN2) | N:j | **C** | N:j | N:j | |
| TP10 / J3.3 (IN3) | N:j | N:j | **C** | N:j | |
| TP11 / J3.4 (IN4) | N:j | N:j | N:j | **C** | |

Write R_corr in each cell and the result after it (for example "0.2 C pass"; "OL N:j pass"). The
off-diagonal cells pass through the Nano and L298 input structures (N:j). Access method used:
(a) / (b) / (c). Meter and range: ______.

### 6.6 H-J5 — PCB power input (VO-03; shared with CA-2 B-05)

H-J5: two **black** 18 AWG conductors; J5.1 → `#3.12A` (`VBAT_SW`), J5.2 → `#3.11A` (`GND`)
[OR]. Polarity is by pin, not by colour (DX-38). TP1 is the J5.1 net and TP3 the J5.2 net [AD].
No unmating is needed.

| # | From | To | Expected | R_corr [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|
| 1 | TP1 (J5.1, `+12V`) | `#3.12A` screw | C | | | |
| 2 | TP1 | `#3.11A` screw | N (the `+12V`–`GND` network, as §6.4 row 1) | | | |
| 3 | TP3 (J5.2, `GND`) | `#3.11A` screw | C | | | |
| 4 | TP3 | `#3.12A` screw | N (as row 2) | | | |

A reversed H-J5 (rows 2 and 4 C) is a **fail** and a safety finding: it would apply battery
voltage in reverse polarity to the PCB `+12V` net and C5. Rows 2 and 4 ≤ 1 kΩ in both polarities
without a documented explanation is also a fail (§5.5 N screen).

### 6.7 H-J6 — module power (VO-03; check 4)

H-J6: Molex 2147501031, 3 circuits; J6.1 → module +5V, J6.2 → GND, J6.3 → VCC (VS) [AD/OR]. J6
silkscreen reads "+12V GND +5V LOGIC" left to right = circuits 3, 2, 1 (HW §9.4). No unmating
is needed; the TPs carry the J6 nets.

| PCB point (net) | Module VCC terminal | Module GND terminal | Module +5V terminal |
|---|---|---|---|
| TP1 (J6.3, `+12V`) | **C** | N (as §6.4 row 1) | N (as §6.4 row 3) |
| TP3 (J6.2, `GND`) | N (as §6.4 row 1) | **C** | N (as §6.4 row 2) |
| TP2 (J6.1, `+5V_LOGIC`) | N (as §6.4 row 3) | N (as §6.4 row 2) | **C** |

H-J6 reversed end to end would put +12 V on the module's +5V input (L298 VSS absolute maximum
7 V [MS]) and is a **fail**.

### 6.8 H-J4 — corrected output harness (VO-03; check 4; #64 first acceptance criterion)

H-J4: Molex 2451320405, circuit colours brown 1, yellow 2, white 3, green 4 [AD]; corrected
terminations [OR]: brown → OUT3, yellow → OUT2, white → OUT4, green → OUT1 (HW §18.2). The
in-situ path between the two outputs of one bridge passes through the motor winding, so this
test is done with **H-J4 unmated at the PCB** (de-energized harness isolation).

1. Photograph J4 mated, from above and from the wire side (P17, P18).
2. Unmate H-J4 from the PCB J4 header (latch pressed; no pulling on wires). Photograph the
   receptacle's **mating face** (P19).
3. Identify the receptacle circuits on the mating face, latch at the bottom: circuit 2 top-left,
   1 top-right, 4 bottom-left, 3 bottom-right (HW §18.2). Confirm each by wire colour. Do not
   insert a probe tip larger than the mating pin into a receptacle contact; touch the contact at
   the face opening, or use a mating-size test pin if the owner has one.
4. Fill the 4 × 4 matrix (receptacle circuit → module OUT screw terminal):

   | Receptacle circuit (colour) | Module OUT1 | Module OUT2 | Module OUT3 | Module OUT4 |
   |---|---|---|---|---|
   | 1 (brown) | N:j | N:j | **C** | N:j |
   | 2 (yellow) | N:j | **C** | N:j | N:j |
   | 3 (white) | N:j | N:j | N:j | **C** |
   | 4 (green) | **C** | N:j | N:j | N:j |

   With H-J4 unmated, two module outputs are joined only through the module's diodes, in series
   and opposed (N:j): they read high at the ohmmeter's low test voltage. The **previous, legend-wired**
   pattern (1→OUT4, 2→OUT1, 3→OUT3, 4→OUT2) or any other pattern is a **fail**: record it as a
   finding against #64; do not re-terminate.
5. **Motor winding paths through the PCB** (H-J4 still unmated; PCB J4 header pins exposed). This
   also checks the PCB copper from J4 to J1/J2 and gives R_w for the §5.5 rule:

   | # | From (PCB J4 header pin) | To | Path [AD] | Expected | R [ACT] (Ω) | Disposition |
   |---|---|---|---|---|---|---|
   | 1 | J4.4 (`OUT1`) | J4.2 (`OUT2`) | J1.6 → H-J1 → left motor winding → H-J1 → J1.1 | N:w, R_w,L: winding resistance (not documented for this SKU [MS: none]); a finite, low, stable value | | |
   | 2 | J4.1 (`OUT3`) | J4.3 (`OUT4`) | J2.6 → H-J2 → right winding → J2.1 | N:w, R_w,R | | |
   | 3 | J4.4 | J4.1 | Left winding to right winding | O | | |
   | 4 | J4.2 | J4.3 | Left winding to right winding | O | | |
   | 5 | J4.1, J4.2, J4.3, J4.4 (each) | TP3 | Windings to `GND` (encoder circuits) | O (4 readings) | | |
   | 6 | J4.1, J4.2, J4.3, J4.4 (each) | TP1 | Windings to `+12V` | O (4 readings) | | |

   Rows 1–2 read OL: the motor path is open (connector, harness or winding); fail, finding.
   R_w ≤ 2 Ω: §6.9 in-place matrix inconclusive for that motor (§5.5). With H-J4 unmated, the
   `OUT` nets on the PCB reach only the motor windings, so rows 3–6 are open paths (O): no PCB
   capacitor is on an `OUT` net [AD]. A suppression capacitor from a motor terminal to its case
   (§6.11) may give a rising reading before OL. A persistent finite reading is a winding-insulation
   or harness finding.
6. Leave H-J4 unmated until §6.9 is complete, then re-mate in §6.13.

### 6.9 H-J1 / H-J2 — motor and encoder harnesses (VO-04; check 4)

H-J1/H-J2: Pololu #5644, JST PH 6-pin female–female, 24 AWG, 16 cm; pin-*n*-to-pin-*n*
**unverified** (DX-27) [AD]. A reversed cable (1↔6) would put `+5V_LOGIC` on the encoder ground
and GND on its VCC (HW §9.4). Motor lead colour order at the motor connector: red, black, yellow,
green, blue, white [OR]. The common JGA25-371 convention (motor +, encoder GND, A, B, encoder VCC,
motor −) is **not documented for this SKU** (VO-13).

1. Describe and photograph each motor-side connector and the encoder board (P20–P23): the
   connector type, its pin-1 mark, and any **silkscreen label** next to each position (for
   example "M1, GND, C1, C2, VCC, M2"). Record the marking of the Hall sensor ICs and of any
   resistor near them (input to VO-13 encoder output type, CA-2).
2. Number the motor-side positions m1–m6: by the moulded pin-1 mark if present, otherwise by the
   colour order above starting at red (state which was used).
3. Motor-side probe point for each position: its solder joint on the encoder board, or the
   exposed contact. If the motor side is **not accessible** within the AAR, record it, mark VO-04
   **inconclusive**, and stop this section; do not disassemble beyond the AAR.
4. PCB-side probe points (H-J1/H-J2 mated at the PCB; H-J4 unmated):

   | PCB pin | Net [AD] | PCB-side probe point |
   |---|---|---|
   | J1.1 | `OUT2` | J4.2 header pin |
   | J1.2 | `GND` | TP3 |
   | J1.3 | `ENC_L_A` | TP4 |
   | J1.4 | `ENC_L_B` | TP5 |
   | J1.5 | `+5V_LOGIC` | TP2 |
   | J1.6 | `OUT1` | J4.4 header pin |
   | J2.1 | `OUT4` | J4.3 header pin |
   | J2.2 | `GND` | TP3 |
   | J2.3 | `ENC_R_A` | TP6 |
   | J2.4 | `ENC_R_B` | TP7 |
   | J2.5 | `+5V_LOGIC` | TP2 |
   | J2.6 | `OUT3` | J4.1 header pin |

5. Left motor matrix (H-J1). Expected pattern for a pin-*n*-to-pin-*n* cable: **C** on the
   diagonal. The winding joins m1 and m6, so J1.1→m6 and J1.6→m1 read R_w (N:w). With H-J4
   unmated, a winding position against an encoder point is an open path (O). Encoder points
   against each other pass through the encoder electronics (N:j). The cells TP3–m5 and TP2–m2 are
   the `+5V_LOGIC`–`GND` pair (as §6.4 row 2): read after settling.

   | PCB point | m1 | m2 | m3 | m4 | m5 | m6 |
   |---|---|---|---|---|---|---|
   | J4.2 (J1.1, `OUT2`) | **C** | O | O | O | O | N:w |
   | TP3 (J1.2, `GND`) | O | **C** | N:j | N:j | N | O |
   | TP4 (J1.3, `ENC_L_A`) | O | N:j | **C** | N:j | N:j | O |
   | TP5 (J1.4, `ENC_L_B`) | O | N:j | N:j | **C** | N:j | O |
   | TP2 (J1.5, `+5V_LOGIC`) | O | N | N:j | N:j | **C** | O |
   | J4.4 (J1.6, `OUT1`) | N:w | O | O | O | O | **C** |

   TP2 and TP3 also reach the right encoder. That path runs through the right encoder's
   electronics and is part of the N cells; it does not join a left-motor winding (O).

6. Right motor matrix (H-J2): the same table with J4.3 (J2.1, `OUT4`), TP3, TP6, TP7, TP2,
   J4.1 (J2.6, `OUT3`) in place of the left-motor points.

   | PCB point | m1 | m2 | m3 | m4 | m5 | m6 |
   |---|---|---|---|---|---|---|
   | J4.3 (J2.1, `OUT4`) | **C** | O | O | O | O | N:w |
   | TP3 (J2.2, `GND`) | O | **C** | N:j | N:j | N | O |
   | TP6 (J2.3, `ENC_R_A`) | O | N:j | **C** | N:j | N:j | O |
   | TP7 (J2.4, `ENC_R_B`) | O | N:j | N:j | **C** | N:j | O |
   | TP2 (J2.5, `+5V_LOGIC`) | O | N | N:j | N:j | **C** | O |
   | J4.1 (J2.6, `OUT3`) | N:w | O | O | O | O | **C** |

7. **Encoder supply polarity (the safety-relevant part of VO-04).** For each motor, record the
   motor-side position that reads C from TP2 (`+5V_LOGIC`) and from TP3 (`GND`), and the encoder
   board's label at those positions:

   | Motor | Position C to TP2 | Encoder label there [ACT] | Position C to TP3 | Encoder label there [ACT] | Polarity disposition |
   |---|---|---|---|---|---|
   | Left | | | | | |
   | Right | | | | | |

   Polarity **passes** when `+5V_LOGIC` reaches a position marked as the encoder supply (VCC, +,
   5V or equivalent) and `GND` reaches the position marked ground. The mapping itself is
   **verified**, not only recorded: the matrices of steps 5 and 6 must pass the mapping rule of
   §5.5. If the encoder board carries
   no marking, encoder supply polarity is **inconclusive** (the pin-to-pin mapping above is still
   recorded). The owner then decides the method that establishes it, for example the Hall IC
   datasheet pinout traced on the encoder board. It is not inferred from the colour convention or
   from historical counts.

### 6.10 L298N module (VO-10; firmware README check 5)

Reference: Handson Technology MDU-1049 datasheet and reference schematic (HW §8.4). The
comparison records what is on the installed module; it does not claim manufacturing
equivalence.

VO-10 **documents** the installed module. It does not establish that the module is equivalent to
the MDU-1049 reference: each difference is a finding for the DD-01 design record, and the owner
judges its significance at H-2.

**Visual comparison** (photographs P24–P29, both sides if visible without removal):

| # | Feature | MDU-1049 reference [MS] / as-built [OR] | Observed on the installed module [ACT] | Photo | Disposition |
|---|---|---|---|---|---|
| 1 | Module identity markings, board size | MDU-1049; 43 × 43 mm in the drawing | | P24 | |
| 2 | L298 IC marking (full text) | L298N, Multiwatt15, on a heat sink | | P25 | |
| 3 | Input header order (silkscreen) | ENA, IN1, IN2, IN3, IN4, ENB (header J3/J1 of the reference) | | P26 | |
| 4 | **IN1–IN4 pull-down resistors** | **None** in the reference | Present? value marking? | P26 | |
| 5 | Series parts on IN1–IN4 | None in the reference | | P26 | |
| 6 | **ENA jumper** | Installed [OR] | | P27 | |
| 7 | **ENB jumper** | Installed [OR] | | P27 | |
| 8 | **5V_Enable jumper** | **Removed** [OR] | | P27 | |
| 9 | Flyback diodes D1–D8 | Eight; D1–D4 outputs → VCC, D5–D8 GND → outputs | Count, marking text, position | P28 | |
| 10 | 78M05 regulator | Present, fed through 5V_Enable | Marking | P28 | |
| 11 | C1 (VCC) and C2 (+5V) | 220 µF / 35 V each | Markings | P28 | |
| 12 | Power LED and R1 | D9 + R1 1 kΩ on +5V | | P28 | |
| 13 | Power terminal order | 1 VCC, 2 GND, 3 +5V | | P29 | |
| 14 | SENSE A / SENSE B | Tied to GND | Visible jumper or trace? | P28 | |
| 15 | Any difference not listed | — | | | |

**Electrical checks** (AstroAI unless stated; H-J4 unmated is not required here).

| # | From | To | Expected | R_corr [ACT] | Class | Disposition |
|---|---|---|---|---|---|---|
| E1 | ENA header pin | Module +5V terminal | C (jumper installed) | | | |
| E2 | ENB header pin | Module +5V terminal | C | | | |
| E3 | Across the two 5V_Enable header pins | — | Not C: jumper removed (N:j through the regulator and module) | | | |
| E4 | Module +5V terminal | 78M05 output pin | C (reference: regulator output on +5V) | | | |

**Input resistance to ground and to +5V (UT61E+; design-critical).** Two configurations; both
probe polarities (red on the first point, then swapped). Read after settling. Record the range.
Expected values are **not specified** by any baseline document: the reference shows no
pull-down, so a resistive path below the megohm range would be a finding. These numbers are inputs
to the DD-01 pull-down design (ICP §10.4); CA-1 records them and accepts nothing.

*Configuration M (module only):* with the AAR permitting it, unmate H-J3 at PCB J3 (P15). Probe
the XHP housing contact n of the cable (the module's INn through the harness) against TP3
(module GND, via H-J6) and against TP2 (module +5V, via H-J6).

| Input | To | R, red on IN [ACT] | R, red on reference [ACT] | Range | Uncertainty (UT61E+ bound, S0-A) |
|---|---|---|---|---|---|
| IN1 | TP3 (GND) | | | | |
| IN2 | TP3 | | | | |
| IN3 | TP3 | | | | |
| IN4 | TP3 | | | | |
| IN1 | TP2 (+5V) | | | | |
| IN2 | TP2 | | | | |
| IN3 | TP2 | | | | |
| IN4 | TP2 | | | | |

*Configuration S (system as installed, unpowered):* H-J3 mated, Motor Nano seated. TP8–TP11
against TP3 and TP2, both polarities. Same table layout, rows TP8 (IN1) to TP11 (IN4). This
includes the Nano's pin structures and characterizes the node the pull-downs will act on.

Cross-check one input of each configuration with the AstroAI and record both readings: different
ohmmeter test voltages can give different readings on a semiconductor path, which is informative.

### 6.11 Motor suppression capacitors (VO-08)

The design BOM notes call for 100 nF across each motor; presence is not recorded (HW §6.12).
Inspection is **visual**: a capacitor across a motor winding cannot be measured with a DMM in
place, because the winding shunts it.

| Motor | Capacitor across the terminals? | Capacitors terminal → case? | Marking / value text | Mounting (soldered at tabs, on encoder board, other) | Photo | Disposition |
|---|---|---|---|---|---|---|
| Left | | | | | P30 | |
| Right | | | | | P31 | |

VO-08 passes when presence (or absence) is established for both motors. Absence is a recorded
finding, not a fail of the inspection. Whether absence matters is assessed in CB-6.

### 6.12 Probe-access worksheet (planning input for CB-2, CB-5 and the DD-01 record)

For each point: can it be reached with the robot assembled for powered work (lid on or off, as
the owner intends for CB-2/CB-5)? With which probe? Is there a ground point within reach of a
short ground lead? Record photos. The oscilloscope ground goes only to logic or power ground,
**never to an H-bridge output** (ICP §12.8.2).

| Point | Net [AD] | Location | Reachable assembled? (Y / N / with lid off) | Probe type that fits (grabber, hook, 10X scope probe with hook tip, spring ground, logic-analyser clip) | Nearest ground point and distance | Obstructions, risk of shorting a neighbour | Photo |
|---|---|---|---|---|---|---|---|
| TP1 | `+12V` | PCB (13.5, 45.5) mm | | | TP3 (5 mm) | | |
| TP2 | `+5V_LOGIC` | PCB (32.5, 37) | | | | | |
| TP3 | `GND` | PCB (13.5, 40.5) | | | — | | |
| TP4, TP5 | `ENC_L_A`, `ENC_L_B` | PCB (24.5, 15.5), (24.5, 22) | | | | | |
| TP6, TP7 | `ENC_R_A`, `ENC_R_B` | PCB (73, 26.5), (73, 18.5) | | | | | |
| TP8–TP11 | IN1–IN4 | PCB (66–78, 41), 4 mm pitch | | | | Adjacent at 4 mm | |
| F1 pin 1 | `NANO_5V_RAW` | PCB F1 right pad | | | | | |
| Nano RST | Nano reset (not routed on the PCB: J7.13/J8.13 NC) | Nano header top | | | | | |
| Nano D0/RX | Serial RX (J8.14, NC on PCB) | Nano header top | | | | | |
| Nano D1/TX | Serial TX (J8.15, NC on PCB) | Nano header top | | | | | |
| Nano reset button | — | Nano | | | | | |
| Module ENA, ENB pins | Enables (= +5V via jumpers) | Module header | | | | | |
| Module OUT1–OUT4 | Bridge outputs | Module screw terminals | | Scope: measure as the difference of two ground-referenced channels only | | | |
| Module VCC, GND, +5V | `+12V`, `GND`, `+5V_LOGIC` | Module screw terminals | | | | | |
| Block #3 `#3.2` / `#3.1` | `VBAT_SW` / `GND` | Distribution | | | | | |
| H-J5 between Block #3 and J5 | Motor branch | Harness | Space for a future in-line insertion (DD-01 decides; record only free length and routing) | | | | |

Also record: where the oscilloscope and logic analyser can sit; cable lengths needed from the
probe points to them; whether the lid can close with probes attached.

### 6.13 Re-mating and as-left verification

1. Re-mate every harness unmated in this procedure: H-J4 (and H-J3, H-J5 or H-J6 if they were
   unmated), fully latched. Never re-mate a harness in a different orientation than photographed.
2. Chain checks after re-mating (AstroAI, REL):

   | # | From | To | Path | Expected | R_corr [ACT] | Disposition |
   |---|---|---|---|---|---|---|
   | 1 | Module OUT1 terminal | Left motor m6 | H-J4 green → J4.4 → J1.6 → H-J1 | C | | |
   | 2 | Module OUT2 terminal | Left motor m1 | yellow → J4.2 → J1.1 | C | | |
   | 3 | Module OUT3 terminal | Right motor m6 | brown → J4.1 → J2.6 | C | | |
   | 4 | Module OUT4 terminal | Right motor m1 | white → J4.3 → J2.1 | C | | |
   | 5 | TP8, TP9, TP10, TP11 | Module IN1, IN2, IN3, IN4 (method of §6.5) | H-J3 | C each | | |
   | 6 | TP1 / TP3 / TP2 | Module VCC / GND / +5V | H-J6 | C each | | |

   If the motor side is not accessible, rows 1–4 use the J1/J2 nets instead: module OUT1 → J4.4
   path cannot then be separated from the winding, so record R and note "winding in parallel".
3. As-left photographs P32–P34 (same views as P03–P10).
4. Leave the robot in PC-0 (§10).

## 7. Acceptance criteria and their basis

| Identifier | Criterion | Basis |
|---|---|---|
| VO-02 | §6.3 visual and electrical rows 1–16 all as expected | HW §9.4 J7/J8; firmware README check 3 |
| VO-03 | §6.2 identity and inspection as expected; every §6.4 row passes under §5.5 (no unexplained path); H-J3, H-J5, H-J6 and the corrected H-J4 matrices equal the netlist under the §5.5 mapping rule; chain checks §6.13 pass | ICP §12.4 CA-1: "each mapping equals the netlist"; HW §9.3–§9.5, §18 |
| VO-04 | H-J1 and H-J2 mappings **verified**: both matrices pass the §5.5 mapping rule; **and** encoder supply polarity established as `+5V_LOGIC` → encoder supply and `GND` → encoder ground by the encoder's marking or another owner-accepted method. A recorded but unverified mapping, or polarity not established, is inconclusive | HW §9.4, §18.2; DX-27 |
| VO-08 | Presence or absence of suppression capacitors established for both motors | HW §6.12, Appendix A |
| VO-10 | §6.10 visual table complete, E1–E4 recorded, input resistances recorded in both configurations. VO-10 passes as **documentation**; equivalence to the MDU-1049 reference is not established by CA-1 | ICP §10.4 open information; HW §8.4 |
| Check 5 | ENA and ENB installed and 5V_Enable removed (visual + E1–E3) | Firmware README; HW §8.4 |

Deviations are recorded as findings. **No rework is authorized by this procedure** (ICP §12.4). A
completed inspection record does not accept any component for use: suitability is decided by the
owner (H-1, and the DD-01 design record at H-2).
Disposition per identifier: pass / fail / inconclusive (ICP §12.3). A measurement made with an
instrument whose readiness record does not cover that use makes the result inconclusive.

## 8. Expected observations (summary)

All supply nets at ≈ 0 V; every expected harness pair C; every O pair open; every N pair above
1 kΩ and consistent with its mechanism; a finite motor winding resistance on each bridge; ENA/ENB fitted; 5V_Enable removed; no IN pull-downs on the
module (reference); high, possibly polarity-dependent, IN-to-GND readings. Any other observation is
recorded. An observation the procedure does not predict is an abort condition (§9) when it
suggests an energized circuit or damage, and a finding otherwise.

## 9. Abort conditions and operator response

Abort when:

- a discharge-check point (§6.1) does not meet |V| + U ≤ 0.05 V and is not falling, or a source is
  found connected (battery, supply, powered USB host, externally powered instrument or fixture);
- smoke, smell, heat, battery swelling or damage is observed;
- a connector does not unmate or re-mate with normal force (do not force it), or a wire, crimp or
  housing is damaged by handling;
- an action would be needed that the AAR does not permit (further disassembly, re-tightening,
  re-termination);
- an instrument misbehaves (erratic reading, fuse indication) and no ready replacement is
  available.

Response:

1. Stop. Touch nothing further.
2. If energy is present, restore PC-0: master switch OFF, disconnect the source, wait the §6.1
   time, re-verify discharge by the §6.1 method.
3. Photograph and record the condition.
4. The authorization ends (ICP §12.3). Record the finding on #64; the owner decides the route.

## 10. Safe termination and as-left state

| Item | As-left state |
|---|---|
| Harnesses | All mated as found (H-J5 included if it was unmated for localization); chain checks of §6.13 recorded |
| Jumpers, components | Unchanged |
| Master switch | OFF |
| Battery | Disconnected (unchanged by CA-1) |
| Configuration | PC-0. The next activity's AAR states its own starting configuration |
| Records | Data sheets, photo log and instrument identities in the session directory; manifest made |

## 11. Photo list

Name files `<session>_CA-1_P<nn>_<subject>.jpg` and log them in `photo_log.csv`.

| # | Subject |
|---|---|
| P01 | Master switch OFF |
| P02 | Battery XT60 disconnected; battery stored |
| P03–P10 | As-found overview: PCB top; Nano with "USB ^ JETSON" marking; J3–J6 harness entries; module top; module input header; module power terminals; module outputs; both motors' connectors |
| P11 | Board identity silkscreen |
| P12 | PCB populated parts, C5 polarity, solder joints |
| P13, P14 | Nano seating, both rows, showing end pins |
| P15 | J3 and H-J3 before unmating (if unmated) |
| P16 | Module IN header silkscreen and split-lead colours |
| P17, P18 | J4 mated: top and wire side |
| P19 | H-J4 receptacle mating face (unmated) |
| P20–P23 | Left and right motor-side connectors, pin-1 marks, encoder board labels and Hall IC marking |
| P24–P29 | Module: identity, L298 marking, input header and area around it, jumpers, diodes/regulator/capacitors, power terminals |
| P30, P31 | Suppression capacitors at the left and right motors (or their absence) |
| P32–P34 | As-left views |

## 12. Completion evidence

- Completed data sheets §6.1–§6.13 (or `templates/discharge_check.csv`,
  `templates/CA-1_continuity.csv`, `templates/resistance_measurements.csv`), with the session
  header and instrument identities.
- Photo log and photographs.
- `MANIFEST.sha256` of the session directory and its hash.
- Evidence record `docs/engineering_records/evidence/<date>_CA-1_pcb-harness-inspection.md` per
  [`templates/evidence_record_template.md`](templates/evidence_record_template.md): disposition per
  identifier (VO-02, VO-03, VO-04, VO-08, VO-10; checks 1, 3, 4, 5), findings, limitations.
  Owner acceptance through a pull request. The owner then links it from #64 (and #65 for VO-10).

## 13. Downstream dependencies

| Output | Consumed by |
|---|---|
| VO-02 accepted | L-1 → CB-1 (first power-up of the stack, PC-1) |
| VO-03, VO-04 accepted | L-2 → CB-5 |
| VO-10 findings and input resistances | DD-01 design record (pull-down values, ICP §10.4) → H-2 → CA-4 |
| VO-08 | CB-6 noise and encoder-anomaly assessment |
| Probe-access worksheet | CB-2 and CB-5 procedure preparation; DD-01 measurement insertion points |
| Harness identities (H-J1–H-J6 as verified) | Hardware identity field of later evidence records and of the PQR |
| Findings needing a change | Owner decision; a controlled hardware change under its own authorization |
