# PROC-CA-5 — Instrument and laboratory-supply readiness

## 1. Identification

| Field | Value |
|---|---|
| Procedure | PROC-CA-5-instrument-readiness |
| Revision | B: PREP-A draft (revision A) corrected in PREP-A1B; accepted for use by the owner through PREP-A1B. Execution needs a separate AAR |
| Activity | CA-5 (ICP §12.4), session S-0 (ICP §11.4) |
| Governing issues | Supports #65, #67, #68, #69 (ICP §12.4). AAR posted on #65 unless the owner names another of these; cross-referenced on the others |
| Baseline | `main` at `ec27150`; ICP Revision 2 §10.6, §12.8 (ICP-F04), §12.4; HW Revision 2 §6, §8.4, §12 |
| Physical configuration | Instrument bench. **No robot, no battery.** The supply energizes only rated resistive test loads and the low-power instrument inputs named below |
| Software | Instrument software installed and launched by the owner (PulseView 0.4.2 on the MacBook Pro is installed; acquisition unverified). Claude Code installs nothing. `tools/measurement/measurement_analysis.py` (standard library only) for offline analysis |
| Status vocabulary | [AD] [OR] [MS] [EXP] [ACT] [PE] [AE]: see [README](README.md#status-vocabulary-used-in-the-data-sheets) |

## 2. Objective

Establish, for each instrument and for the NANKADF supply, that it is suitable and correctly
configured for the activities that will rely on it, and record the result as a **readiness record**
(§9.11). Availability is not suitability. Ownership is not suitability. A specification or a bench
comparison is not a traceable calibration (ICP §12.8.1, §12.8.4).

## 3. Identifiers served

| Item | Content | Consumer |
|---|---|---|
| ICP §10.6 | Laboratory-supply range, CV/CC behaviour, OVP, read-back, transient, stored energy, grounding | L-5S → every PC-2 activity (CB-0 to CB-3 on the supply, CB-5, CB-6 part 1) |
| ICP §12.8.4 | Readiness of the UT61E+, AstroAI, OWON, logic analyser, ACS724 carriers, Blomiky, temperature instruments | H-3 ("CA-5 readiness of the supply and instruments used"); CB-2 to CB-7 |
| ICP-F04 | Methodology items (§9.9) | CB-3, CB-5 procedure preparation |
| #65 | Instrumentation for F1/F2/RP verification | CB-5 |
| #67 | Current and temperature instrumentation for VO-09, SC-03 | CB-5, CB-6 |
| #68 | Voltage and consumption instrumentation for VO-16 to VO-21 | CB-4, CB-6 |
| #69 | Reference voltage instrument for VO-22, VO-23 | CB-3 |

## 4. Scope and exclusions

**In scope:** reading and recording specifications; non-destructive bench tests of the supply and
instruments on resistive loads; instrument cross-comparisons; acquisition and export checks on
the owner's computers; ACS724 characterization within the span the reference supports.

**Excluded:**

- the robot, the battery, any robot harness or PCB. **No CB-3 or CB-5 physical work is moved into
  CA-5.** CA-5 prepares instruments only;
- short-circuit tests, reverse-current or back-feed tests, OVP tests by external over-voltage,
  overload of any instrument input, and any destructive test;
- applying any external voltage to the logic analyser before F1 has established its documented
  input range, and connecting it to any 5 V signal before its readiness record shows suitability
  (§9.7);
- installing software (the owner installs; ICP §12.4), purchasing (the accessory list of §9.10 is
  for the owner's decision), building instrument-control software;
- inferring analog levels from logic-analyser readings;
- treating the supply's 10 A rating as suitability for any battery scenario. HW Table 6-3 S7 at
  9.0 V is 11.0 A, and the supply results say nothing about battery sag, fault behaviour or
  endurance (ICP §10.6, "Limits of the evidence").

## 5. Configuration, prerequisites and authorization

### 5.1 Bench rules and energy sources (apply to every energized subtest)

1. **Loads (owner decision OD-PREP-03).** Only the resistive loads of §9.10, each at no more than
   **50 % of the manufacturer's permissible power rating for the mounting, cooling and ambient
   actually used**. A heat-sink rating applies only on a heat sink at least equal to the one the
   manufacturer specifies for it; otherwise the documented free-air rating applies. A load whose
   rating for the actual mounting is not documented is not used. Planning uses the worst case: the
   lowest resistance within tolerance and the highest voltage the set-up can apply (§9.10).
2. **Settings before connection.** Voltage, current limit and OVP (if present) are set and read
   back with the output OFF and nothing connected, at the lowest values that permit the step and
   within the AAR. Whenever an RL-2 bank unit is connected: voltage ≤ 12.6 V in CV, ceiling
   ≤ 12.0 V in CC, and OVP, if present, at 13.0 V [PE: at 13.0 V a bank unit dissipates at most
   11.9 W, 47 % of 25 W, so rule 1 holds even at the OVP setting].
3. **Energy sources.** Each set-up lists its sources (table below). Before any reconfiguration,
   every source that feeds the part being touched is disabled or disconnected, in the sequence
   below.
4. **Discharge verification.** |V| ≤ 0.05 V (owner decision OD-PREP-02), by the method of
   PROC-CA-1 §6.1 (meter functional check, range selection, uncertainty), across the supply output
   terminals and, when the ACS724 is in the set-up, across its VCC–GND pins. Connectors and leads
   are not switches.
5. **One reference node per set-up:** the supply (−) output terminal. Every oscilloscope ground
   clip and every sensor signal ground goes to that node and to no other node. Bonds follow §5.2.
6. **Instrument inputs within documented limits:** meter current jacks per §9.2 (AstroAI: the
   interim restrictions of OD-PREP-05; UT61E+: only within the specification confirmed in S0-A);
   oscilloscope within its documented input range for the probe setting; logic-analyser inputs
   only within the range documented in F1 and never above 3.3 V in CA-5; no signal applied to a
   logic analyser whose USB is disconnected.
7. Loads on a non-flammable surface, spaced as the manufacturer requires and at least 25 mm apart
   [PE], clear of leads. Bank units at up to 45 % of rating get hot enough to burn: no touching
   while energized or cooling. Nothing is left energized unattended.

| ID | Energy source | Present in | Disabled or disconnected before a reconfiguration by |
|---|---|---|---|
| E-1 | NANKADF output | Every energized subtest | Output switch OFF; if the output does not turn off, the mains switch |
| E-2 | ACS724 excitation 5 V: the NANKADF itself (D4–D6), or a second source for current tests (D7, B10): the supply's USB 5 V outlet, a USB charger or a power bank with a USB breakout lead | S0-D, S0-B10 | Second source: USB lead unplugged at the source (power bank also switched off). NANKADF as E-2: as E-1 |
| E-3 | Stored energy: the supply's output capacitance (measured in B8) and any optional capacitor fixture | After every energized step | Discharge verified (rule 4); bleed through RL-1 if the decay is slow (B8) |
| E-4 | Signal sources and USB-powered instruments: OWON compensation output; logic analyser (powered from its computer); OWON (USB-powered, isolated front end) | S0-E, S0-F, S0-B7, B8, B10, S0-D6 | Signal lead removed from the input being changed; the instrument may stay on USB |
| E-5 | Heat in loads and in the ACS724 current path | After energized steps | Not electrical: let it cool before handling |

**Reconfiguration sequence.** (1) E-1 OFF. (2) E-2 disconnected if the change touches the ACS724,
its leads or its signal side. (3) Signal leads (E-4) removed from the inputs being changed.
(4) Discharge verified (rule 4). (5) Change the set-up. (6) Restore in this order: instruments on
USB → E-2, its voltage measured (4.5–5.5 V [MS]) before the sensor is connected → signal leads →
E-1 output ON last.

### 5.2 Grounding and reference-node compatibility

- The OWON's two channels share one ground (E4). Its "I" (USB isolation) separates that ground
  from the computer; it does **not** isolate CH1 from CH2. A ground clip connects to every other
  ground clip and to every sensor signal ground.
- The logic analyser has no isolation: its GND is the USB ground of its computer. The Dell's USB
  ground is earthed through its mains plug [EXP; record]. The MacBook's is earthed only when its
  charger has an earth pin.
- Protective earth (PE) is a separate reference. It is reached through any earth-referenced supply
  output, the Dell's USB shells and any earthed charger.
- **Before bonding two references** (the ACS724 signal GND to the reference node, the logic
  analyser GND to the reference node, the OWON ground to a second instrument):
  1. Establish what each is referenced to. For the supply: floating, or earth-referenced at which
     terminal (B9). For E-2: its output (−) to its mains earth pin, unplugged; a power bank floats.
     For the computers: earthed or not.
  2. With all sources on and the bond **open**, measure the DC and AC voltage between the two
     points.
  3. Bond only if the DC voltage is ≤ 1 V [PE]. A higher DC voltage means that the two references
     differ, for example an output earthed at its (+) terminal: **do not bond; abort** and record.
  4. An AC reading from a floating switch-mode source (Y-capacitor leakage, high impedance) is
     recorded. It does not by itself prevent the bond, which then carries only that leakage.
- An unplugged DC resistance check (B9) shows how the supply output is wired to its earth pin. It
  does not prove isolation when powered (Y-capacitors, internal switching), and it does not show
  earth paths through other connected equipment. Records say "floating (unplugged DC check)" or
  "earth-referenced at (−)", never "isolated".

### 5.3 Ladder rows

No §12.2 row gates bench work without the robot. CA-5 **produces** the instrument part of **L-5S**
(laboratory supply suitable; behaviour characterized) and the instrument readiness that **H-3**
requires. The leads and the connection point to the robot are completed by the PC-2 activity
procedure.

### 5.4 Subtests and their dependencies

Each subtest can be authorized and executed on its own, once its prerequisites exist. The
dependencies have no cycle.

| Subtest | Content | Energized? | Prerequisites | Needed before |
|---|---|---|---|---|
| S0-A | Identity and specification worksheets (§9.2) | No | — | Everything |
| S0-C1, S0-C2 | Meter leads, zero, ohmmeter test voltages, resistance comparison (§9.4) | No (only the meters' own ohmmeter outputs) | S0-A for both meters | S-1 resistance work; everything below |
| S0-B1–B6, B9 | Supply identity, accuracy and read-back, regulation, current limit, CV/CC, OVP, grounding (§9.3) | Yes (B9: no) | S0-A; S0-C1; RL-1 and the RL-2 bank; leads | S0-C3, C4; S0-E3; S0-D; L-5S |
| S0-C3–C6 | Voltage and current comparison, validity conditions, UT61E+ export | Yes | S0-A; S0-C1; S0-B1 | S0-D (method A), S0-G; CB-2 onward |
| S0-E | OWON acquisition and export (§9.6) | E2: compensation output; E3: supply as a DC source | S0-A; owner-installed software; S0-B1 | S0-B7, B8, B10; S0-D6; S0-F6 |
| S0-B7, B8 | Enable/disable transients; output capacitance and stored energy | Yes | S0-B1–B6; S0-E | S0-B10; L-5S; the PC-2 discharge step |
| S0-D | ACS724 (§9.5) | Yes | S0-A; S0-C (method A) or S0-B4 (method B); S0-E for D6 | S0-B10; CB-5 to CB-7 |
| S0-B10 | Current-limit transient | Yes | S0-B7; S0-D (#4043 readiness record); S0-E | L-5S |
| S0-F | Logic analyser (§9.7) | F1–F3: no external voltage; F4–F7: ≤ 3.3 V and within the F1 range | S0-A; F1 complete before any external voltage; S0-E2 before F6 | CB-2, CB-5, CB-6 |
| S0-G | Blomiky (§9.8) | Yes | S0-A; S0-C3, C4 | CB-4, CB-6 part 2, CC-3 |
| S0-H | Temperature instruments (§9.8) | H2: a load already warm from B3 or G5 | S0-A | CB-5, CB-6 |
| S0-I | Readiness records (§9.11) | No | The subtests of that instrument | H-3 |

Order: S0-A → S0-C1, C2 → S0-B1–B6, B9 → S0-C3–C6 and S0-E → S0-B7, B8 → S0-D → S0-B10. S0-F
follows S0-E2; S0-G follows S0-C; S0-H at any time.

**S-1 needs only S0-A, S0-C1 and S0-C2 for the two meters** (README, Sessions). They are unpowered.

### 5.5 Activity authorization record (AAR) — template

One AAR per sitting. It lists the subtests, the loads and the settings that sitting may use.

```markdown
**Activity authorization record — CA-5 (session S-0, sitting [n])**

| Field | Content |
|---|---|
| Activity and procedure | CA-5; docs/procedures/PROC-CA-5-instrument-readiness.md, revision B at commit [sha]; subtests: [e.g. S0-A, S0-C1, S0-C2] |
| Hardware and software configuration | Instrument bench; no robot; no battery. Instruments: [model, serial]. Software on [computer]: [name, version], installed by the owner. Calibration: none in force; PQR: not applicable |
| Devices and commands | NANKADF supply [energized / not energized]; no robot device; no device commands |
| Preconditions | No ladder row gates bench work without the robot. Bench rules §5.1 and bonding rules §5.2 apply. Prerequisite subtests (§5.4): [refs]. Loads: [RL-n, units, ratings for the mounting used] |
| Energy sources this sitting | [E-1 … E-5 present; identity of any second 5 V source] |
| Operating limits | Supply voltage ≤ 14.0 V, and above 12.6 V only with RL-1 as the load; RL-2 bank units ≤ 12.6 V in CV and ≤ 12.0 V ceiling in CC; current limit ≤ 5.0 A; OVP 13.0 V whenever a bank unit is connected [or "feature absent": B6 disposition]; each load ≤ 50 % of its rating as mounted (OD-PREP-03); AstroAI current jacks within the interim restrictions of §9.2 (OD-PREP-05); UT61E+ current jacks only within the specification confirmed in S0-A; logic-analyser inputs within the F1 range and ≤ 3.3 V; second 5 V source measured at 4.5–5.5 V before connection |
| Physical restrictions | Bench only; no short-circuit, reverse-current, external over-voltage or destructive tests; reconfiguration only by the §5.1 sequence |
| Validity | [date / sitting]; ends on completion, on any abort, or on any configuration change |
| Owner approval | [name, date] |
| Evidence required | Data sheets of the listed subtests; exports and captures; manifest SHA-256; readiness records (§9.11) |
```

## 6. Equipment (owner inventory, ICP §12.8.1)

| ID | Item | Status |
|---|---|---|
| EQ-1 | NANKADF programmable DC supply, 30 V, 10 A | Owned [OR]; exact model unknown |
| EQ-2 | UNI-T UT61E+ | Owned [OR] |
| EQ-2 | AstroAI DM6000AR with K-type thermocouple | Owned [OR] |
| EQ-3 | OWON VDS1022I USB oscilloscope (probes: number and type to confirm) | Owned [OR] |
| EQ-3 | USB logic analyser, 24 MHz, 8 channels, with test hook clips; PulseView 0.4.2 on the MacBook Pro | Owned [OR]; acquisition unverified |
| EQ-4 | Blomiky 4.8–60 V, 100 A power analyzer | Owned [OR] |
| EQ-4 | Pololu ACS724 carriers ±10 A (#4043) and ±20 A (#4045) | Owned [OR] |
| EQ-5 | Etekcity LaserGrip 1080; Alpha Grillers probe thermometer; K-type thermocouple | Owned [OR] |
| — | Miniature grabber probes; MacBook Pro (M4 Pro, 24 GB); Dell OptiPlex | Owned [OR] |

Not assumed: test loads, shunts, electronic loads, signal generators, excitation fixtures, wiring
accessories, PC communication of the OWON or UT61E+. §9.10 lists what each subtest needs.

## 7. Abort conditions and operator response (energized subtests)

Abort when:

- smoke, smell or unexpected heat (load, lead, instrument, sensor), or lead insulation warm to the
  touch;
- the supply enters current limit when the step predicts CV, or CV when it predicts CC;
- a voltage or current departs from the step's predicted value by more than the bounds stated
  with it;
- an instrument shows overload, a blown-fuse symptom or erratic readings;
- an OVP trip that the step did not plan;
- the second 5 V source measures outside 4.5–5.5 V, or a pre-bond check (§5.2) shows more than
  1 V DC;
- an energy source cannot be disabled;
- any observation the procedure does not predict.

Response:

1. Switch the supply output **OFF** (E-1). If it does not turn off, use the mains switch. On a
   bench without a robot or motor, this stops E-1.
2. Disconnect the second 5 V source (E-2) and remove signal sources from instrument inputs (E-4).
3. Verify discharge (|V| ≤ 0.05 V) at the supply output terminals and, if present, across the
   ACS724 VCC–GND before touching the set-up.
4. Photograph and record.
5. The authorization ends (ICP §12.3). Record the finding on the governing issue. A damaged
   instrument is withdrawn and its readiness record is marked invalid.

## 8. Data handling

Session directory `<store>/<YYYY-MM-DD>_S-0_<sitting>/` outside the repository. One CSV per table
(templates in [`templates/`](templates/)), instrument exports in their native format, photographs,
and `MANIFEST.sha256` (`python3 tools/measurement/measurement_analysis.py manifest <dir>`). Each
CSV begins with `#` comment lines: session, date (UTC), operator, AAR link, instrument model and
serial, range and settings, ambient temperature. Session files named `*_readback.csv`, `meter_*.csv`
or `supply_*.csv` that compare readings use the `comparison_readings.csv` layout. ACS724 points use
`acs724_points.csv`. Every oscilloscope or logic-analyser capture is logged in `waveform_log.csv`.
Other sheets copy the procedure's table columns.

## 9. Subtests

### 9.1 Bench layout, grounding and connection diagrams

**Reference node.** The supply (−) terminal is the single reference. Whether the supply output
floats or is earth-referenced is recorded (S0-B9) and bonds follow §5.2. `RL-2×n` means n bank
units in parallel (15/n Ω nominal, §9.10).

**Diagram D1 — voltage and current read-back (S0-B2 to B5, S0-C3/C4):**

```text
            reference ammeter (A jack)            load RL-1 or RL-2×n
 SUPPLY (+) ────────[ UT61E+ or AstroAI ]──────────[ RL ]───────── SUPPLY (−)  ◄ reference node
   │                                                                   │
   └──────────── second meter on DC V (across the supply output) ──────┘
 Energy sources: E-1, E-3.
```

**Diagram D2 — ACS724 characterization (S0-D7) and transient (S0-B10):**

```text
 E-1 SUPPLY (+) ──[ reference ammeter (method A) ]──► IP+ ┌──────────┐ IP− ──► RL-2×n ──► SUPPLY (−)  ◄ ref. node
                                                          │  ACS724  │                              │
 E-2 5 V source (+) ─────────────────────────────── VCC   │ carrier  │                              │
 E-2 5 V source (−) ─────────────────────────────── GND   └──────────┘  OUT ── UT61E+ V (+)         │
                     │                                                 └──── OWON CH1 tip          │
                     └── UT61E+ COM; OWON CH1 ground clip ──── bond (after the §5.2 check) ────────┘
 Energy sources: E-1, E-2, E-3, E-4 (OWON).
 Reversal of current: §5.1 sequence (E-1 OFF, E-2 off), discharge verified; swap the leads at IP+ and IP−.
```

The ACS724's current path is isolated from its signal side (basic isolation [MS]). The single bond
from the signal GND to the supply (−) exists only because the OWON channels share a ground. Make
it deliberately, with one wire, after the §5.2 check, so that no clip is ever placed elsewhere.

**Diagram D3 — logic-analyser threshold sweep (S0-F5), only after F1 has established the input
range:**

```text
 SUPPLY (+), OVP ≤ 3.6 V, I-limit ≤ 10 mA ──[ 1 kΩ (RL-4) ]──► LA channel n
 SUPPLY (−) ──── bond (after the §5.2 check) ──────────────► LA GND (computer USB ground)
 UT61E+ DC V across LA channel n – LA GND
 Energy sources: E-1, E-4. The analyser is on USB before the supply output is enabled.
```

### 9.2 S0-A — identity and specification worksheets

For each instrument, record: make and model **as labelled**; serial number; hardware revision;
firmware or software version; probes and accessories present; physical condition (leads, tips,
insulation, fuses if user-visible, battery); the documents used (title, revision, URL, retrieval
date). Then transcribe the specifications the planned uses need, with page references, **from the
manual of the actual variant**. The table pre-fills what PREP-A found. Every value is **[MS] to be
confirmed against the unit's label and manual**, and a blank means not found.

| Instrument | Specification needed | Pre-filled from PREP-A research (confirm) | Source found in PREP-A |
|---|---|---|---|
| UT61E+ | DCV per range: resolution, ±(% + digits); input impedance | 22 000 counts; DCV ±(0.05 % + 5) (range mapping to confirm; ICP planning context ±10–11 mV near 12.6 V on the 22 V range) | UNI-T product page (meters.uni-trend.com, UT61+ series) |
| UT61E+ | Resistance per range ±(% + digits); ohmmeter test voltage | Not found | Manual (UT61B+/D+/E+ user manual) not reachable in PREP-A |
| UT61E+ | DCA ranges, ±(% + digits), burden, fuse ratings, maximum current and time limit | A row "10 A/20 A ±(0.5 % + 10)" with unclear range mapping. **Current jacks not used until S0-A confirms the specification, fuses and time limits** | Product page |
| UT61E+ | Conditions (temperature, humidity, period); CAT rating; PC interface | "USB communication", USB cable included; Windows software V2.02 | Product page |
| AstroAI DM6000AR | DCV | 600 mV ±(0.8 % + 5); 6 V ±(0.8 % + 3); 60 V and 600 V cells blank in the table (summary line implies ±(0.8 % + 3)); 1000 V ±(1.0 % + 5); 10 MΩ input | manualslib.com manual 3400416 |
| AstroAI | Resistance | 600 Ω ±(1.5 % + 3); 6 kΩ–6 MΩ ±(1.5 % + 3) by summary; 60 MΩ ±(1.5 % + 5); open-circuit voltage ≈ 0.25 V | Same |
| AstroAI | Continuity | Beeps below ≈ 30 Ω (30–70 Ω may beep) | Same |
| AstroAI | DCA | 600 µA–600 mA ±(0.8 % + 5); 6 A and 10 A ±(1.5 % + 3); mA jack 600 mA (the AC section says 400 mA: **internal discrepancy**); 10 A jack: > 5 A for < 10 s, then > 15 min off. **Interim restrictions (OD-PREP-05), until S0-A confirms the applicable manual, the fuses fitted, the measurement duration and the limits:** mA jack ≤ 0.40 A; 10 A jack ≤ 5.0 A, and above 0.40 A each energized reading ≤ 10 s with the output switched off between readings | Same |
| AstroAI | Burden (voltage drop) | 60 mV (600 µA, 60 mA ranges); 600 mV (6000 µA, 600 mA, 10 A) | Same |
| AstroAI | Fuses; conditions; category | F400 mA/600 V and F10 A/600 V, 10 × 38 mm, 20 kA; 1 year at 23 ± 5 °C, < 80 % RH; CAT III 600 V / CAT II 1000 V | Same |
| AstroAI | Temperature (K-type) | −40…150 °C ±(1 % + 4); thermocouple probe rating not stated | Same |
| AstroAI | PC interface | None | Same |
| NANKADF | Model; output ranges; set and read-back resolution and **accuracy**; OVP presence and range; OCP; ripple; output capacitance; floating or earthed output; sink capability; USB 5 V auxiliary output | 0–30 V, 0–10 A, 300 W; display resolution 0.01 V / 0.001 A (resolution, not accuracy); OCP and short alarm described; OVP and ripple not found; a review says the PC interface in the manual does not exist | Several retail listings; manuals.plus; exact model unknown |
| OWON VDS1022I | Bandwidth; sample rate; record length; vertical range and resolution; input impedance; maximum input per probe setting; channel isolation; trigger; export | 25 MHz; 100 MS/s; 5 K points; 8 bit; 5 mV–5 V/div; 1 MΩ ± 2 % ∥ 10 pF ± 5 pF; 400 V pk-pk (DC + AC) with 10X probe (40 V with 1X); channels **share a common ground** ("I" = USB isolation); crosstalk 100:1 at 50 Hz, 40:1 at 10 MHz; 1 kHz probe-compensation output (amplitude not found); edge, slope, pulse, video triggers; time base 5 ns–100 s/div; export formats not found | OWON VDS series manual pp. 32–33; Elektor review; github.com/florentbr/OWON-VDS1022 README |
| Logic analyser | Board identity; input buffer or protection; input range; thresholds; input impedance; supported sample rates | Generic 24 MHz 8-channel boards use the Cypress CY7C68013A (FX2LP) with fx2lafw; FX2LP I/O is 3.3 V with inputs described as 5 V tolerant; one datasheet listing gives a DC input absolute maximum of 5.25 V; clone input stages vary | Cypress datasheet listings; sigrok wiki. The actual board must be identified (§9.7) |
| ACS724 #4043 | IC part; sensitivity; offset; error limits; supply; bandwidth; noise; ratiometry; saturation; isolation | ACS724LLCTR-10AB, 200 mV/A at VCC 5 V; VCC 4.5–5.5 V (absolute 6 V); ICC 10 typ / 14 max mA; zero ≈ VCC/2; Sens = S0·(1 + 1.3·(VCC − 5)/5) (Pololu); RIP 1.2 mΩ; BW 120 kHz (IC); carrier filter CF 1 nF with RF(int) 1.8 kΩ ⇒ fc ≈ 88 kHz [PE]; noise density 150 µA/√Hz; nonlinearity ±1.5 %; saturation VCC − 0.3 V / 0.3 V; CL ≤ 10 nF, RL ≥ 4.7 kΩ; isolation 420 Vpk working (basic). E_TOT max ±2 % (25–150 °C), ±6 % (−40–25 °C); E_sens ±1.5 % / ±5.5 %; V_OE ±10 mV / ±30 mV; lifetime drift ±3 %. Pololu: intended for use below 30 V; no carrier current rating stated; large holes take 8 AWG or #6/M3.5 screws | Allegro ACS724 datasheet Rev. 25; Pololu #4043 page |
| ACS724 #4045 | Same | ACS724LLCTR-20AB, 100 mV/A; E_TOT ±2 % / ±6 %; E_sens ±1.5 % / ±5.5 %; V_OE ±10 / ±30 mV (typ ±5 / ±6 mV) | Same; Pololu #4045 page. The two carriers look identical: **mark them** |
| Blomiky | Model; V, A, W, Ah, Wh ranges and resolution; accuracy; shunt side; update rate; averaging; export; self-supply | 4.8–60 V, 100 A [OR]; no manufacturer specification found; similar meters show 0.01 V / 0.01 A resolution, no stated accuracy, no export | None authoritative |
| Etekcity LaserGrip 1080 | Range; accuracy; D:S; emissivity; response | D:S 12:1; emissivity 0.1–1.0 (default 0.95); response ≤ 500 ms; ±2 % or ±2 °C (≤ 100 °C: ±2 °C); range stated variously (−50…550 / 380 / 610 °C); target ≥ 2 × spot; ≈ 36 cm gives ≈ 3 cm spot; laser < 1 mW | Etekcity product page and manual |
| Alpha Grillers probe thermometer | Model; range; accuracy; response | Not researched: owner records from its manual | — |
| K-type thermocouple | Type, probe construction, rating, insulation | Not stated | — |

Physical confirmation: match each label and serial against the document's model. A document for a
similar model is **not** the specification of the unit.

### 9.3 S0-B — laboratory supply characterization (ICP §10.6)

Loads and fixtures: §9.10. Diagram D1. Ambient temperature recorded at the start and end. Allow the
supply to warm up 15 min after power-on before B2 [PE: a common practice; the manual's figure, if
any, prevails]. Energy sources: E-1, E-3 (and E-4 in B7, B8, B10; E-2 in B10).

**Characterization scopes.**

| Scope | Content | Status |
|---|---|---|
| **Initial (economical)** | Voltages 3.3–14.0 V on RL-1; resistive loads up to RL-2×5: ≈ 4.2 A nominal (≤ 4.42 A) at 12.6 V, 3.7 A at 11.1 V, 3.0 A at 9.0 V; current-limit set-points 0.1–3.0 A in CC; CV/CC transition; OVP; enable/disable; capacitance; grounding; current-limit transient into RL-2×3 | This procedure |
| **Extended (conditional)** | Resistive load current above the initial envelope at the activity's voltage, with more bank units of the same specification (0.84 A each at 12.6 V) | Only if an activity's expected current exceeds the initial envelope (below) |
| **Not verified by CA-5** | The 10 A rating; currents above the verified envelope; behaviour into capacitive, motor or lower-impedance loads, short circuits, reverse current or regeneration; battery scenarios (ICP §10.6, "Limits of the evidence") | Stays unverified; the readiness record lists it |

| Step | Check | Method and instruments | Predicted [EXP] | Data |
|---|---|---|---|---|
| B1 | Identity, controls, protections present | Front panel and manual: CV/CC indicators, OVP/OCP settings, output switch, lock, memory, USB 5 V outlet; record the menu path for each | — | S0-A sheet |
| B2 | Voltage set-point accuracy and voltage read-back | No load and RL-1. Set 3.30, 5.00, 9.00, 11.10, 12.60, 14.00 V (14.00 V on RL-1 only). UT61E+ on DC V at the output terminals is the reference; AstroAI in parallel (shared with C3). Record set point, supply display, UT61E+, AstroAI. `compare` | Within the supply's specification [MS, if found]; otherwise characterized, not judged | `supply_readback.csv` |
| B3 | Loaded regulation at the commissioning voltages; no foldback | At 9.00, 11.10, 12.60 V: no load, RL-1, RL-2×1 to RL-2×5 (currents in §9.10). Current limit 5.0 A [PE: above the highest load current, 4.42 A, and ≤ the leads' documented rating]. UT61E+ at the load terminals and at the supply terminals (the difference is the lead drop). Reference ammeter in series only within its restrictions (§9.2); otherwise record the supply read-back | CV maintained; voltage change with load recorded; no CC indication | `supply_regulation.csv` |
| B4 | Current-limit set-point and current read-back | CC into RL-2×5, voltage ceiling 12.0 V. Limits 0.100, 0.250, 0.500, 1.000, 2.000, 3.000 A. Reference ammeter in series: UT61E+ A range if S0-A confirms its specification, fuses and time limits; otherwise AstroAI (mA jack ≤ 0.40 A; 10 A jack within OD-PREP-05). Record set limit, display, reference, output voltage. `compare` | CC indicator on; output voltage ≈ I × 3.0 Ω; compliance at 3.0 A ≤ 10.6 V [§9.10] | `supply_current_readback.csv` |
| B5 | CV→CC transition and recovery | RL-2×2 at 12.60 V (demand 1.68 A, ≤ 1.77 A). Limit 2.000 A: CV. Lower it to 1.000 A: CC; record the voltage (≈ 7.5 V) and current. Raise it to 2.000 A: back to CV. Optionally record OWON CH1 (output voltage) in roll mode | Transition and recovery without oscillation or latch; any delay recorded | `supply_cvcc.csv`; capture |
| B6 | OVP behaviour (if present) | RL-1. OVP 13.0 V, output 12.0 V. Raise the set point in 0.1 V steps until OVP acts, or to 14.0 V. Record the trip voltage (UT61E+ or OWON), the action (output off, alarm) and the reset method. **No external over-voltage is applied.** OVP response time is not measured | Trips near the setting; record the deviation | `supply_ovp.csv` |
| B7 | Output enable/disable and load transitions | OWON CH1 on the output, single-shot edge trigger. Enable into no load, RL-1 and RL-2×2 at 12.6 V; disable. Record the rise time, overshoot, peak voltage and fall. `waveform --settle-band 0.02` | Recorded; the peak voltage into RL-2×2 is the planning input of B10 | Captures; `waveform_log.csv` |
| B8 | Output capacitance and stored energy; safe discharge | Method 1 (decay): output at 12.6 V, no load, then output OFF; record the decay on OWON (τ_open). Repeat with RL-1 connected (τ_bleed; RL-1 measured with the UT61E+ and its bound). Run `decay` on both records: **both must pass the model check**. Then `capacitance --bleed-ohms <R>` with `--tau-open-u`, `--tau-bleed-u` (fit standard errors, or the spread of three repeats if larger) and `--bleed-ohms-u`. Method 2 (cross-check, if the AstroAI has a capacitance mode): supply unplugged from the mains and discharged, capacitance across the output. Stored energy at 12.6 V and 14.0 V: E = ½CV². Record how long the open output takes to fall below 1 V and below 0.05 V | Capacitance unknown [MS: not found]. It adds to PCB C5 and module C1 (≈ 55 mJ at 12.6 V [AD]) in the PC-2 discharge step | `supply_decay.csv` |
| B9 | Grounding: floating or earth-referenced output | (a) Supply **unplugged from the mains**: AstroAI resistance from each output terminal (+, −, and the GND/earth terminal if fitted) to the mains plug earth pin. (b) Optional powered check, only if the supply has an earth terminal: output enabled at 12.6 V, no load; DC and AC voltage from each output terminal to that earth terminal | Floating: OL in (a); earth-referenced: low R at one terminal. Recorded, not judged | `supply_grounding.csv` |
| B10 | Current-limit transient and overshoot into a resistive load | Needs S0-B7, S0-D (#4043 readiness record) and S0-E. Diagram D2 with RL-2×3 (5.0 Ω nominal, ≥ 4.75 Ω). OWON CH1 on ACS724 VOUT, CH2 on the supply output, common reference node. Voltage 12.6 V; limits 0.5, 1.0 and 2.0 A. Single-shot trigger on CH1; enable the output. Record the peak current, the peak output voltage, the time above the limit and the settling to the limit. `waveform` with gain 1/S and offset V0 | Steady demand 2.52 A nominal (≤ 2.65 A). The justified maximum **for this load** is I_max = V_peak / R_min, with V_peak the highest output voltage (B7 for planning, CH2 for the result) and R_min the lowest load resistance within tolerance: for example 13.9 V / 4.75 Ω ≈ 2.9 A with a 10 % overshoot. **Not a short-circuit test** | Captures; `waveform_log.csv` |

**Interpreting B10 (ICP §10.6).** The set current limit does not bound instantaneous current. B10
shows how this supply's limit responds when a **resistive** load of known minimum resistance
demands more than the limit. Into that load, the current is bounded by the output voltage and the
load resistance, so the result says nothing about a lower-impedance fault, a capacitive load or a
motor. It is **not** extrapolated to them. The output capacitance (B8) discharges into such a load
with a current bounded only by the circuit's resistance. If the B10 peak exceeds the ACS724's
validated span (D8), the part above the span is qualitative only.

**OVP absent.** If B1/B6 show that the supply has no OVP, the readiness record states "OVP absent"
as a **limitation**. ICP §10.6 sets OVP just above the test voltage, so absence is not resolved by
recording it. Before the supply is relied on in any PC-2 configuration, the owner approves a
protection disposition in that activity's procedure. Examples: another means of limiting or
detecting over-voltage at the robot input, or an analysis, accepted by the owner, showing that no
credible over-voltage exists for that configuration, including setting errors and regeneration.
Until then the supply is not used in PC-2. Bench work in CA-5 continues within §5.1, without
relying on OVP.

**Capacitance and stored energy.** The capacitance is inferred from a single-exponential model with
linear discharge paths. If either decay fails the model check, or methods 1 and 2 disagree beyond
their uncertainties, the capacitance is **inconclusive**, not verified. The stored energy is then
not established for the PC-2 discharge step, and that step relies on measuring |V| ≤ 0.05 V.

**Verified operating envelope and PC-2 authorization (ICP §10.6 "Range and capacity").** The supply
readiness record states the **verified envelope**: the voltages verified (B2), the highest
resistive load current at which CV held at each commissioning voltage (B3), the current-limit
set-points verified (B4), and B5–B10 results with their loads. Before a PC-2 activity is
authorized, its procedure states (a) the **expected total current**: the planning currents of HW
Table 6-3 for the loads connected in that activity, replaced by measured consumption once
measured, and (b) the **current-limit setting**. The owner authorizes the activity on the supply
only if (a) and (b) are within the verified envelope at that voltage. Otherwise:

- the extended characterization (§9.10, conditional) is performed first; or
- the activity is restricted so that it fits, for example a lower limit or fewer loads, with the
  owner's acceptance.

The supply's 10 A rating is never the basis. Example: the HW planning estimate for both computers
together (S4: Jetson 3.7–5.2 A plus GeeekPi 1.2–1.7 A) exceeds the initial envelope, so a PC-2
activity that powers both from the supply needs either their measured consumption inside the
envelope or the extension. Transients into the activity's capacitive and motor loads are not part
of the envelope. They belong to the activity-specific protection assessment (ICP §10.6, DD-01
stage 1), which is completed before the activity relies on the configuration.

**Method gaps recorded for the owner (not tests):**

- **Reverse current and regeneration** (ICP §10.6): not tested. Record from the manual whether the
  output can sink current or tolerate back-feed. If the manual is silent: **not established**.
  CB-5 assesses the regeneration energy at the planned speeds and adds a bleed load or clamp if
  needed.
- **A load step without the output switch** (CV ⇄ CC under a live load change) needs a switched
  second load: an optional fixture (§9.10).
- **Inrush into the robot's bus capacitance** (C5 + C1 ≈ 690 µF [AD] and the computer inputs)
  needs a capacitor fixture: optional, otherwise covered by the first PC-2 procedure.

Readiness conclusion for the supply: the verified envelope; read-back uncertainty from B2/B4; OVP
present or absent, with its disposition; capacitance and energy (or "inconclusive"); grounding as
measured, with the §5.2 limitation; B10 results with their load; and restrictions. Examples:
"current limit does not bound transients shorter than … µs into 5 Ω"; "not verified above 4.2 A".

### 9.4 S0-C — multimeter comparison (UT61E+ and AstroAI)

| Step | Check | Method | Data |
|---|---|---|---|
| C1 (unpowered) | Leads and zero; continuity threshold; ohmmeter test voltage | (a) Shorted leads on each Ω range used: record the reading and apply REL. (b) Continuity threshold of the AstroAI: optional, with resistors of known value (§9.10 optional set). (c) **Open-circuit test voltage** of each meter on each Ω range used in S-1 and of the diode-test function: measure it with the **other** meter on DC V | `meter_c1.csv` |
| C2 (unpowered) | Resistance comparison | Both meters on the same resistors, one after the other (RL-1; RL-2; any stable 1 kΩ, 10 kΩ, 100 kΩ, 1 MΩ the owner has). Record range, reading, REL state. `compare` with each meter's bound | `meter_resistance.csv` |
| C3 | DC voltage comparison | Shared with S0-B2: both meters in parallel on the supply output at 0.500 (600 mV range of the AstroAI), 3.30, 5.00, 9.00, 11.10, 12.60 V. `compare` | `supply_readback.csv` |
| C4 | DC current comparison; burden | Both meters in **series** (D1), supply in CC into RL-2×5 (ceiling 12.0 V), at 0.050, 0.100, 0.300 A (AstroAI mA jack, ≤ 0.40 A) and, within both meters' restrictions (§9.2), 1.00 and 2.00 A (10 A jacks). Burden: in a second pass, measure the voltage across one meter's current jacks with the other meter on DC V, at each current | `meter_current.csv` |
| C5 | Validity conditions | Record ambient temperature and humidity (if measurable) at each sitting; compare with the specification conditions (AstroAI: 23 ± 5 °C, < 80 % RH, 1 year [MS]). Battery state of each meter | Sheet header |
| C6 | PC export of the UT61E+ | Owner's choice: vendor Windows software on the Dell, or another reader the owner installs. Support for the "+" variant is **not assumed**. Capture 60 s of a stable voltage; export; compare with the display. If it does not work: record **manual readings only** | `ut61e_export_check.csv` |

Expected: agreement within the combined manufacturer bounds. Disagreement is recorded, and the
meter is not used for that range until it is explained. Each digit contributes one resolution
step; the bound is ±(% of reading + n × resolution) of the range in use [MS]. The planning context
of ICP §12.8.4 (≈ 10–11 mV for the UT61E+ near 12.6 V; "≈ 119 mV for the AstroAI under the
specification previously considered") is checked here. The DM6000AR manual found in PREP-A implies
±(0.8 % + 3 digits) on the 60 V range, ≈ 0.13 V at 12.6 V. Owner decision **OD-PREP-04** accepts the
difference: the ICP figure is planning context only, no ICP revision is needed, and the actual
instrument's specification is verified in S0-A and recorded.

### 9.5 S0-D — ACS724 characterization (ICP §12.8.4)

Carrier #4043 (±10 A) is the preferred branch-current sensor. #4045 (±20 A) is characterized the
same way where headroom is needed. The ACS724 is a **measurement device, never overcurrent
protection**. It is inserted only de-energized.

**D1 Identity.** Read the IC marking (magnifier; photograph). Mark each carrier permanently (owner)
"10A" / "20A". Record the carrier's IP+ / IP− labels. Datasheet: positive output slope for current
into IP+ (pins 1, 2) and out of IP− (pins 3, 4) [MS].

**D2 Wiring and ratings.** Terminal blocks are not included with the carrier. The owner fits the
current leads (soldered conductors or screw terminals in the large holes: 8 AWG or #6/M3.5 [MS]) and
the 3-pin header for VCC, GND, OUT. Record the conductor gauge, length and termination. No carrier
current rating is published [MS: Pololu]. The test current is limited by the lower of the
termination/conductor rating and the reference arrangement. Pololu states use below 30 V [MS].

**D3 VCC source (energy source E-2).** 4.5–5.5 V [MS]; ratiometric, so VCC is measured at every
point.
- Zero-current tests (D4, D5, D6) may use the NANKADF itself: CV 5.00 V, current limit 0.050 A
  (ICC ≤ 14 mA [MS]), OVP 5.6 V if available [PE: below the 6 V absolute maximum]. The IP leads
  are open, so the supply is the only source.
- Current tests (D7, B10) need the NANKADF for the load current, so VCC comes from a **second 5 V
  source**: the supply's USB 5 V outlet if S0-A finds one, otherwise a USB charger or a power bank
  with a USB breakout lead (§9.10). Before connecting the sensor: record its identity and whether
  its output is floating or earth-referenced; measure its voltage (4.5–5.5 V) and its ripple on the
  OWON. Before bonding its (−) to the reference node, apply the §5.2 check. It is disconnected in
  every reconfiguration that touches the ACS724 (§5.1).

**D4 Warm-up and offset drift.** Zero current; IP leads open. Power VCC; read VOUT and VCC
(UT61E+, alternately) and the carrier temperature (thermocouple taped to the IC, insulated) at 0, 1,
2, 5, 10, 15, 20 min. Record the drift of VOUT − VCC/2.

**D5 Supply dependence.** Zero current; VCC 4.75, 5.00, 5.25 V. Record VOUT, VCC, VOUT/VCC.
Expected ratiometric offset VOUT ≈ VCC/2 [MS]. Sensitivity ratiometry (SENS_RAT_COEF 1.3, typical
[MS]) is applied in the analysis, and the outputs label it typical.

**D6 Noise (estimates accepted as provisional by OD-PREP-06).** Zero current. OWON CH1 on VOUT: AC coupling, most sensitive range, probe 1X if the
probe has the switch (10X attenuates the signal; the amplitude here is small); sample rate ≥ 1 MS/s;
5 K points. Then short the probe tip to its own ground at the same settings: the instrument noise
floor. Compute RMS of both with `waveform`. Sensor noise ≈ √(RMS² − floor²) (independent sources).
Planning estimate [PE], accepted by the owner as a provisional engineering estimate, not measured
performance (OD-PREP-06): 150 µA/√Hz × √(π/2 × 88 kHz) ≈ 56 mA rms ⇒ ≈ 11 mV rms (#4043) and
≈ 5.6 mV rms (#4045). D6 measures it. **Consequence for CB-5 F2 ("no current"):** at full bandwidth one sample cannot
resolve currents of a few tens of mA; averaging or bandwidth limiting is needed, and its effect on
transients is stated (§9.9 item 2).

**D7 Transfer function (reference-current method).** Diagram D2; load RL-2×5 with the supply in
CC mode, voltage ceiling 12.0 V (compliance ≤ 10.6 V at 3.0 A, §9.10). Set points, each repeated
three times, in both directions by de-energized reversal of the IP leads (§5.1 sequence): 0, 0.10,
0.25, 0.50, 1.00, 2.00, 3.00 A for #4043; the same for #4045. At each point record I_ref, VOUT and
VCC. Choose the reference by the S0-A/S0-C results:

| Method | Reference current | VOUT and VCC | Reference terms in the budget | When to use |
|---|---|---|---|---|
| **A — series reference meter** | AstroAI in series: mA jack ≤ 0.40 A ±(0.8 % + 5); 10 A jack ±(1.5 % + 3) [MS], within the interim restrictions of §9.2 (OD-PREP-05) | UT61E+ (alternating) | Gain part (common, exact) and digit part (worst case) of the reference meter; `i_transfer_bound_A` = n/a | Default; simultaneous |
| **B — characterized transfer** | The supply's current read-back, first characterized against the UT61E+ A range in S0-B4 (only if S0-A confirms the UT61E+ current specification and limits) | UT61E+ (free once B4 is done) | UT61E+ gain and digit parts, plus `i_transfer_bound_A`: a bound covering the B4 read-back error, its repeatability and drift between the B4 reading and the D7 reading | If the UT61E+ current specification is better than the AstroAI's and the read-back is repeatable |

The method accounts for the reference meter's accuracy, range, resolution and burden (the burden
lowers the loop current but does not bias a series measurement), its fuse and time limits, and
the load's resistance, power and temperature change. The current is **measured**, never computed
from V/R. Analyse with `acs724 --nominal-sens 0.2` (or `0.1`). Every specification cell of
`acs724_points.csv` is filled: `0` for a known zero, `n/a` for a declared non-applicable term. A
blank cell makes the budget **INCOMPLETE**, and an incomplete budget is not a readiness result.
Output: sensitivity and offset with their statistical (fit) uncertainty kept separate from the
total parameter uncertainty; residuals; repeatability; the VCC-variation term; the referral to
5 V; and, given the instrument that will measure VOUT later (`--use-vout-u`), the uncertainty of a
current measurement `I = (VOUT − V0)/S` (method and assumptions: `tools/measurement/README.md`).
Expanded values use k = 2 as a reporting convention. Small residuals do not show that the meters
are accurate: the instrument terms come from their specifications.

**D8 Saturation, headroom and validated span.** Saturation is not tested. From the datasheet [MS]:
output saturates near VCC − 0.3 V and 0.3 V, i.e. ≈ ±11 A (#4043) and ≈ ±22 A (#4045) at VCC 5 V
[PE]. The readiness record states the **validated span**: the D7 set points actually reached in
both directions, **±3 A in the initial scope** for both carriers. The ±20 A carrier is
characterized over the same ±3 A, not over its full range: no instrument is added to characterize
unused range. Quantitative use outside the validated span is not permitted (ICP §12.8.4). If a
Campaign B measurement needs more, for example the 4.1 A branch stress point (HW §6.7) or the
CB-6 part 2 headroom, the span is extended first (§9.10 class 5, a sixth RL-2 unit for ±4 A) or a
separately characterized reference is used. Readings outside the span are qualitative only.

**D9 Bandwidth and filter (provisional estimates, OD-PREP-06).** Not measured: there is no fast
current-step source on the bench.
Record the datasheet values (IC 120 kHz; response ≈ 4 µs at CL 1 nF [MS]) and the carrier filter
estimate fc ≈ 88 kHz [PE]. Restriction: features shorter than a few microseconds are not resolved. A
switched step fixture is an optional accessory (§9.10).

**D10 Oscilloscope connection rule (for CB use).** OUT to the probe tip. Probe ground to the
sensor GND, which is the measurement reference chosen in the activity procedure. CL ≤ 10 nF and
RL ≥ 4.7 kΩ [MS] are satisfied by a 1 MΩ ∥ ~10 pF scope input with a short probe lead.

### 9.6 S0-E — OWON VDS1022I acquisition and export

| Step | Check | Method | Expected / record |
|---|---|---|---|
| E1 | Computer and software | Owner's choice, recorded: official OWON software on the Dell (Windows), or a build on the MacBook Pro that the owner chooses to install (the florentbr project supports macOS on Apple Silicon [MS: project README]; unverified). Record name, version, computer | Acquisition works and the unit is identified |
| E2 | Probe attenuation and compensation | Probe switch and channel setting both 10X (or both 1X). Connect to the 1 kHz compensation output; adjust the probe trimmer for a flat-top square; photograph before and after. Measure the compensation signal's amplitude (needed for S0-F) | Flat top; amplitude recorded |
| E3 | DC accuracy and coupling | CH1 and CH2 on the supply at 0, 3.30, 5.00 and 12.60 V (UT61E+ reference). Record the mean value per channel per V/div setting. DC, AC and GND coupling checked | Gain and offset error per range recorded (8-bit: one code = 1/256 of full scale [MS]) |
| E4 | Common channel ground | Unpowered, probes disconnected from everything: AstroAI resistance between the CH1 and CH2 BNC shells (or ground clips), and between a BNC shell and the USB connector shell | CH1–CH2: low (common ground) [MS]; BNC–USB: high if the "I" isolation is as described [MS]. **USB isolation is not channel isolation** |
| E5 | Trigger | Edge trigger on the compensation signal and, single-shot, on the supply-enable edge (S0-B7); pre-trigger position adjustable. Record that both work | Stable trigger; single-shot capture |
| E6 | Time base, sample rate, record length | For each time base that CB-2/CB-5 will use, record the sample interval and the record duration the software reports: PWM at 490 Hz (edges and duty); boot interval of 1–3 s; `+5V_LOGIC` dips | Table of time base → sample interval → window. With 5 K points [MS], a 2 s window gives a 0.4 ms sample interval: **long windows cannot resolve fast edges**, and CB procedures must split the two needs |
| E7 | Export | Save a capture of the compensation signal and of a B7 edge as CSV (or the format the software offers). Open it; run `waveform` and compare its frequency and amplitude with the on-screen measurement | Export verified; column layout recorded for the analysis |
| E8 | Permitted topology (written into the readiness record) | Two channels, one common ground. A ground clip **only on logic or power ground, never on an H-bridge output**. A differential quantity (motor terminals) only as the difference of two ground-referenced channels | — |

Safe low-energy signal sources here: the compensation output; the supply at ≤ 14 V into RL-1. No
signal generator is assumed.

### 9.7 S0-F — logic analyser

**No external voltage is applied to any analyser input until F1 has established, from the
documentation of the actual input components, the input range for the powered and the unpowered
analyser.** Recommended operating conditions (input-high and input-low thresholds, operating
input range) are distinguished from absolute maximum ratings. Tests stay within the recommended
operating range, never at an absolute maximum. Signals are applied only while the analyser is
powered (USB connected): an input driven while the analyser is unpowered can back-power it through
its protection structures, unless the documentation states otherwise. Energy sources: E-1 (F4c, F5),
E-4.

| Step | Check | Method | Record |
|---|---|---|---|
| F1 | Identification and documented input range | Board markings; main IC (CY7C68013A expected); every part between the input pins and the IC: buffer or level-shifter IC (part number), series resistors (value), clamp or protection parts. Photograph the board; open the case only if the owner chooses. For each part, from its datasheet [MS]: recommended operating input range, input thresholds (VIH, VIL), absolute maximum input voltage, input current or clamp current limits, behaviour when unpowered (I_off, "partial power-down", 5 V tolerance). **Outcome:** the documented input range, powered and unpowered, or "**not established**" | Board identity; table of input-stage parts and ratings |
| F1 gate | — | If the input range is **not established** (unmarked or undocumented parts): F4c, F5 and F6 are not performed; the readiness record says "input range not established; not to be connected to any external signal". The owner decides: identify the parts another way, use another analyser, or a justified input-conditioning arrangement (F8) | Gate outcome |
| F2 | Acquisition on the MacBook Pro | PulseView 0.4.2 detects the device; a 1 s capture at 1 MHz on 8 channels, inputs open, succeeds | Works / fails; error text |
| F3 | Sample rate and duration capability | 8 channels; capture 1 s and 5 s at 1, 2, 4, 8, 12 and 24 MHz; record success, dropped-sample warnings, file size | Capability table |
| F4 | Input loading | (a) Unpowered, nothing connected: AstroAI resistance from each input to the analyser GND, both polarities. (b) Powered, inputs open: AstroAI DC V at each input (non-zero ⇒ a pull resistor). (c) Diagram D3 at 3.30 V, only within the F1 range: voltage across the 1 kΩ ⇒ input current ⇒ input resistance. Input capacitance from the F1 datasheets [MS] | Per-channel loading: R_in, C_in |
| F5 | Threshold (within 0–3.3 V and the F1 range) | Diagram D3: supply OVP ≤ 3.6 V [PE], current limit ≤ 10 mA, through 1 kΩ. Sweep 0 → 3.30 V in 0.10 V steps and back down, with a short capture at each step. Record the level at which the reading changes on the way up and on the way down (hysteresis), on at least two channels | Threshold and hysteresis per channel, compared with VIH/VIL of F1 |
| F6 | Known-signal verification | Source: the OWON compensation output, once E2 shows its amplitude, both levels, is inside the F1 range and ≤ 3.3 V. **Loading:** before connecting several inputs in parallel, compute the load they present (R_in/n from F4; n × C_in from F1) and record on the OWON the source's amplitude and edges with 1 channel and then with the intended group connected. If the amplitude changes by more than 10 % [PE] or the edges slow by more than one sample period at the capture rate, connect fewer channels per group and measure each group against a common reference channel. Capture 5 times at 24 MHz (or the highest stable rate from F3). `vcd --ref D0`: frequency per channel, duty, inter-channel skew. **Fallback** if the compensation output exceeds the F1 range: a two-resistor divider from the compensation output, with values chosen against the F4 loading, its output amplitude verified on the OWON before the analyser is connected | Frequency agreement; skew ≤ 1 sample expected; repeatability over 5 captures; source amplitude with and without the load |
| F7 | Export | VCD and CSV from PulseView; both parse; `vcd` runs | Export verified |
| F8 | 5 V suitability decision input | No 5 V test is performed. Use on 5 V nodes (Nano RST, D0/D1, IN1–IN4, encoders) is permitted only if F1 documents the actual input stage as rated for 5 V inputs, **powered and unpowered**, with thresholds compatible with 5 V logic. Otherwise the record says "≤ 3.3 V only" and the analyser is **not** connected to BillieBot's 5 V nodes. A separately justified input-conditioning arrangement is then needed before CB-2. Its justification covers input-voltage limits, clamp-current limits if a clamp is relied on, source loading, threshold compatibility, input capacitance, propagation delay and bandwidth, and powered and unpowered behaviour. A series resistor alone is **not** accepted without that analysis. Nothing is designed or bought until F1 has identified the hardware | Readiness record: "≤ 3.3 V only" or "5 V permitted because …" |

Rules carried into the readiness record: sample rate ≥ 10 × the fastest edge rate of interest
(ICP §12.8.2) and minimum pulse width ≥ several sample periods; timing resolution = one sample
period; capture duration versus rate from F3; **a logic level is never evidence of an analog
level**. An input between the thresholds may read either way, so analog levels, F2/F5 compliance
included, are shown with the oscilloscope.

### 9.8 S0-G Blomiky analyzer and S0-H temperature instruments

**S0-G Blomiky.**

| Step | Method | Record |
|---|---|---|
| G1 | Identity; terminal labels (source side, load side); which conductor carries the shunt (high or low side); self-supply from the measured voltage (≥ 4.8 V) | Insertion side (it matters for VO-22 ground offsets in CB-3/CB-4) |
| G2 | Insert between the supply and RL-1, RL-2×1, RL-2×3 at 12.60 V (0.126, 0.84, 2.52 A nominal [EXP]). Compare V with the UT61E+ at the load and A with the reference ammeter in series (within its restrictions, §9.2) | `compare` table |
| G3 | Insertion drop: UT61E+ across its input and output terminals at each current ⇒ insertion resistance | mV, mΩ |
| G4 | Update rate and averaging: film the display for 30 s at constant load; count the updates; observe any averaging | Updates per second |
| G5 | Ah and Wh accumulation: RL-2×2 at 12.60 V for 10 min (1.68 A nominal). Expected Ah = I_ref × t (I_ref averaged at the start and end); Wh = V × I × t | Error of the accumulators |
| G6 | Export: none expected. Readings at fixed intervals (photographs of the display) | Method for CB-4/CB-6 |

**S0-H temperature.**

| Step | Method | Record |
|---|---|---|
| H1 | Thermocouple (AstroAI) and probe thermometer side by side in a container of water at ambient, stirred, 5 min; three readings each. Optional: ice point (crushed ice and water) | Difference at ambient (and at 0 °C if done) |
| H2 | IR thermometer against the thermocouple on the same spot of a load housing, under matte tape of known emissivity (record the emissivity value and its source), at ambient and warm (an RL-2 unit during S0-B3 or G5, within the §5.1 power rule). Distance d with spot ≈ d/12 [MS]; the target must be ≥ 2 × spot [MS] ⇒ d ≤ 6 × target width | Agreement; settings |
| H3 | Thermocouple attachment practice for CB-5/CB-6: electrically insulating, thermally coupling (for example polyimide tape over the bead with a thin thermal pad or paste). Verify isolation: AstroAI resistance between the thermocouple leads and the target metal = OL. The AstroAI thermocouple input is referenced to the meter: a bare bead on a live part connects the meter to it | Method recorded |
| H4 | Limits for the readiness record: heat-sink or package surface temperature **is not junction temperature**; IR readings depend on emissivity, reflected radiation, spot size and distance; the probe thermometer's metal probe is conductive and is used only where safe | — |

### 9.9 ICP-F04 traceability

ICP §12.8 lists six methodology requirements whose detailed resolution belongs to PREP-A, CA-5 and
the procedure preparation of the activities that use them. CA-5 does no CB-3 or CB-5 physical work.

| # | ICP-F04 item | Where PREP-A addresses it | CA-5 activity | Obligation that remains in Campaign B | Evidence needed |
|---|---|---|---|---|---|
| 1 | ACS724 reference-current method | §9.5 D7 (methods A and B, uncertainty terms); `tools/measurement acs724` | Characterize #4043/#4045: offset, sensitivity (both directions), ratiometry, drift, noise, repeatability, validated span | De-energized insertion at the DD-01 insertion point; zero check at the start of each session; currents beyond the validated span only with a separately characterized reference; the winding-current rule (ICP §12.8.3) | ACS724 readiness records with the fit residuals and the budget |
| 2 | F2 methodology: IN1–IN4 **analog** levels versus the accepted ENA/ENB states | §9.6 E3, E6, E8; §9.7 F5, F8; CA-1 probe-access worksheet | Verify OWON DC accuracy at 0–5 V, time base and window trade-off, single-shot trigger, export; logic-analyser threshold and loading; prepare the channel plan below | CB-5 runs the per-state trials: the oscilloscope records the voltage of each IN line, ENA/ENB, `+5V_LOGIC` and TP1. **The OWON has two channels.** Owner decision **OD-PREP-07** approves repeated trials with rotated channel assignments, subject to: repeatability shown across the trials; a trigger tied to the same event in every trial; synchronization limits stated (the logic analyser, all lines at once, aligns the trials in time); and results labelled **simultaneous** (same trial, two channels) or **sequential** (different trials), never presented as simultaneous when they are not. The trial count is fixed in CB-5. ENA/ENB are judged against the state the accepted DD-01 design defines (as jumpered: asserted), not required low | OWON and logic-analyser readiness records; CB-5 per-state table |
| 3 | Logic-analyser suitability | §9.7 | F1 documented input range (gate before any external voltage); F2–F8; written decision input on 5 V nodes | If 5 V use is not established: a separately justified input-conditioning arrangement (F8 analysis) accepted by the owner before CB-2; sample rate set per activity from the minimum pulse width | Logic-analyser readiness record |
| 4 | Uncertainty propagation | `tools/measurement/README.md`; every readiness record (§9.11) | Bounds, distribution assumptions, correlated versus independent terms per instrument and use | Full budgets per result: CB-3 battery calibration (VO-23), CB-5/CB-6 currents (VO-09), CB-4 drops (VO-16) | Budget in each record |
| 5 | Supply transient, output capacitance, stored energy, regeneration | §9.3 B6–B10, OVP-absent rule, verified envelope, method gaps | Transient into a resistive load of known minimum resistance; capacitance and energy with the model check; OVP; grounding; sink capability from documentation | The activity-specific protection assessment before reliance (ICP §10.6, DD-01 stage 1): output-capacitance discharge and current-limit response into the activity's capacitive and motor loads, fuse time-current behaviour, semiconductor transient limits; CB-5 regeneration energy, bus voltage during deceleration, bleed or clamp decision; inrush at the first PC-2 power-up; discharge step including the supply's capacitance | Supply readiness record; PC-2 procedure; DD-01 design record; CB-5 records |
| 6 | Battery ADC terms | §9.4 (UT61E+ DCV specification and comparison); §9.3 B2 (supply stability) | UT61E+ bound at 9–12.6 V from the manual; cross-check with the AstroAI; supply drift over a reading interval (stability of the sweep source) | CB-3: ADC quantization, reference on the Jetson port, divider fit, ground offsets (VO-22), temperature, partial power (VO-24); the total budget decides acceptability | UT61E+ and supply readiness records; CB-3 calibration record |

### 9.10 Loads, fixtures and accessories

**Test loads (proposed [PE]; the owner may substitute parts of the same resistance whose
documented rating for the mounting used meets the minimum below).** The ratings are **free-air
ratings**: no heat sink is assumed. Worst case: resistance at −5 % and the highest voltage the
set-up can apply. "Share" is the worst-case dissipation as a share of the minimum rating.

| Load | R, tolerance | Minimum documented rating, mounting | Max voltage | Max current | Worst dissipation | Share | Tests |
|---|---|---|---|---|---|---|---|
| RL-1 | 100 Ω, ±5 % or better | ≥ 5 W free air (≥ 10 W preferred), on a non-flammable surface | 14.0 V | 0.147 A | 2.06 W | ≤ 41 % of 5 W | B2, B6, B8 (bleed), B7, C2, G2 |
| RL-2 bank, units RL-2.1 to RL-2.5 | 15 Ω each, ±5 % or better; tempco recorded from the datasheet | ≥ 25 W **free air** each (wirewound in a ceramic or aluminium housing whose datasheet gives a free-air rating), spaced per the manufacturer and ≥ 25 mm [PE] | 12.6 V CV (13.0 V at the OVP setting); 12.0 V ceiling in CC | 0.88 A per unit at 12.6 V | 11.1 W per unit at 12.6 V; 11.9 W at 13.0 V | 45 % (47 %) | B3, B4, B5, B7, B10, C2, C4, D7, G2, G5, H2 |
| RL-4 | 1 kΩ, ±1 %, ×2 | 0.25 W | 3.6 V | 3.6 mA | 0.013 W | 5 % | F4, F5 |

**Bank combinations** (`RL-2×n`, n units in parallel, 15/n Ω nominal):

| n | R (Ω) | At 12.6 V | At 11.1 V | At 9.0 V | Used for |
|---|---|---|---|---|---|
| 1 | 15.0 | 0.84 A (≤ 0.88 A), ≤ 11.1 W | 0.74 A | 0.60 A | B3, C2, G2 |
| 2 | 7.5 | 1.68 A (≤ 1.77 A), ≤ 22.3 W | 1.48 A | 1.20 A | B3, B5, B7, G5 |
| 3 | 5.0 | 2.52 A (≤ 2.65 A), ≤ 33.4 W | 2.22 A | 1.80 A | B3, B10, G2 |
| 4 | 3.75 | 3.36 A (≤ 3.54 A), ≤ 44.6 W | 2.96 A | 2.40 A | B3 |
| 5 | 3.0 | 4.20 A (≤ 4.42 A), ≤ 55.7 W | 3.70 A | 3.00 A | B3; CC tests B4, C4, D7 |

**Constant-current compliance in RL-2×5** (B4, C4, D7; ceiling 12.0 V). The required output
voltage is I × R_max + burden + leads. R_max = 3.0 Ω × 1.05 (tolerance) × 1.03 (heating allowance
[PE], replaced by the datasheet tempco once known). Burden ≤ 0.6 V for the AstroAI current ranges
[MS: manual]. Leads and contacts ≈ 0.07 Ω [PE: 3 m of 16 AWG, about 0.04 Ω, plus six
contacts]:

| I (A) | 0.10 | 0.25 | 0.50 | 1.00 | 2.00 | 3.00 |
|---|---|---|---|---|---|---|
| Required voltage (V) | 0.93 | 1.43 | 2.26 | 3.91 | 7.23 | 10.54 |
| Worst unit dissipation (W), one unit at −5 %, four at +5 % | 0.01 | 0.04 | 0.17 | 0.67 | 2.67 | 6.01 (24 %) |

The initial ACS724 span is therefore **±3 A**, with 1.4 V of margin to the 12.0 V ceiling. The
earlier proposal of 3 A in 4.7 Ω needed about 14.1 V nominal and more than 14.8 V with tolerance,
burden and leads, above its own AAR limit; it is withdrawn. ±4 A in RL-2×5 would need about 13.9 V,
above the 13.3 V at which a bank unit in CV reaches 50 % of its rating. A wider span needs the
conditional extension below.

Wiring: supply-to-load leads of at least 16 AWG with insulated terminations (banana to ring or
fork) and a documented current rating ≥ 5 A; short; strain-relieved at the loads. The current
limit set per step is the protection on the bench.

**Consolidated equipment and accessory list.** Nothing is purchased by this procedure. Existing
instruments are the references first (§9.5 methods A/B). In line with owner decision
**OD-PREP-08**, no precision shunt, programmable electronic load, additional oscilloscope or
additional current instrument is required. They are reconsidered only if the existing
instrumentation cannot support a required measurement.

| Class | Item | Needed for | Activities that can proceed without it |
|---|---|---|---|
| **1 Confirmed available** (ICP §12.8.1) | EQ-1 to EQ-5 instruments; grabber probes; MacBook Pro; Dell OptiPlex; PulseView 0.4.2 on the MacBook Pro; K-type thermocouple; logic-analyser hook clips | All | — (ownership confirmed; suitability is what CA-5 establishes) |
| **2 Owner to verify identity or capability** | Exact NANKADF model and manual: OVP, USB 5 V outlet, sink capability, earth terminal | S0-A, B1, B6, B9; D3 | S0-C1, C2; S-1 |
| | UT61E+ manual (UT61B+/D+/E+): current specification, fuses, time limits; USB cable; which computer runs its software | S0-A, C3, C4, C6; method B | S0-C1, C2 (with the resistance specification) |
| | AstroAI manual for the actual unit and the fuses fitted (OD-PREP-05) | Removal of the interim current restrictions | Everything except AstroAI current readings above the interim limits |
| | OWON probes (number, 1X/10X switch, ground leads); which software and computer | S0-E | S0-A–C; S-1 |
| | Logic-analyser board identity and input-stage parts (opening the case is the owner's choice) | S0-F (F1 gate) | Everything else |
| | Supply output leads (banana) and their current rating | S0-B, D | S0-A, C1, C2 |
| | Alpha Grillers model and manual; thermocouple probe rating | S0-H | Everything else |
| **3 Necessary for the initial readiness activities** (S0-A, C1, C2 and the first energized supply subtests B1–B6, B9) | RL-1 (100 Ω, ≥ 5 W free air) | B2, B6, C2 | S0-A, C1; S-1 |
| | RL-2 bank: five 15 Ω units, ≥ 25 W free-air rating each | B3–B5, C4 | S0-A, C1; B2, B6, B9 |
| | Leads of at least 16 AWG with insulated terminations, rated ≥ 5 A | B2 onward | S0-A, C1, C2 |
| **4 Necessary for specific later CA-5 subtests** | ACS724 current leads (soldered or screw terminal) and the 3-pin header fitted (owner modification of the owner's instrument) | S0-D, B10 | All other subtests |
| | Second 5 V source for ACS724 VCC (USB charger or power bank with a USB breakout lead), unless the supply has a USB 5 V outlet | D7, B10 | D4–D6 (NANKADF as VCC) |
| | RL-4 1 kΩ resistors; small breadboard or terminal strip | F4c, F5, F6 fallback | F1–F3, F4a/b, F7 |
| | Matte tape of known emissivity; polyimide tape; thin thermal pad or paste | S0-H; later CB-5/CB-6 | Everything else |
| **5 Conditional extended characterization** | Additional RL-2 units (same specification; 0.84 A each at 12.6 V): to extend the supply envelope to the current an activity needs, or the ACS724 span beyond ±3 A (for example a sixth unit for ±4 A at about 11.7 V) | Only when a PC-2 activity's expected current or a CB current measurement exceeds the initial scope (§9.3, D8) | Everything in the initial scope |
| | Logic-analyser input conditioning: only after F1 identifies the hardware and F8 shows it is needed; justified by the F8 analysis; purchase deferred until then | CB-2 (5 V nodes), if F8 requires it | All of CA-5 |
| **6 Optional improvements** | Stable resistors 1 kΩ–1 MΩ (1 %) | C1, C2 (better ohms comparison for the CA-1 pull-down range) | All |
| | A switched second load (toggle switch rated for the current) | Load-step transitions (§9.3 gaps) | All |
| | Capacitor fixture approximating the bus (≈ 690 µF, ≥ 25 V) with a series resistor | Inrush rehearsal before the first PC-2 power-up | All |
| | Fast current-step fixture | ACS724 step response (D9) | All |
| **7 Deferred to Campaign B or DD-01** | XT60-to-supply adapter lead, gauge per the PC-2 current limit and transient (CA-2 §6.8) | First PC-2 activity (S-3); L-5S | All of CA-5 |
| | Regeneration bleed load or clamp | CB-5, if its energy assessment shows a risk (ICP §10.6) | All of CA-5 |
| | DD-01 parts (stop actuators, branch fuse, insertion-point hardware) | H-2, CA-4 | All of CA-5 |

**Changes from the PREP-A list.** RL-2 (10 Ω, 50 W) and RL-3 (4.7 Ω, 100 W), aluminium-housed on a
heat sink, are replaced by five 15 Ω units rated ≥ 25 W in free air: no heat-sink performance is
assumed, the CC tests stay inside the AAR voltage, and the same units extend the scope one at a
time. The heat sink is no longer needed. RL-1 is specified by its free-air rating. A series-resistor
adapter is no longer listed as a logic-analyser protection on its own (F8).

### 9.11 Readiness record template (S0-I)

One record per instrument and one for the supply. Copy into the session directory and, once
accepted, into the evidence record (ICP §18.3). Restrictions are **conditional** ("use for X only
if Y"). Anything not verified is listed as such, never implied. The record states the **actual
validated** configuration, ranges and limitations, not the instrument's nominal capability.

```markdown
### Readiness record — [instrument], [model], S/N [serial]

| Field | Content |
|---|---|
| Identity | Make, model as labelled, serial, hardware revision, firmware/software and version, computer used |
| Documents | Manual or datasheet (title, revision, pages); retrieval date |
| Verified ranges and functions | e.g. "DC V 22 V range; Ω 220 Ω–2.2 MΩ ranges; DC A ≤ 2 A on the A jack" |
| Verified envelope (supply) / validated span (ACS724) | Supply: voltages; highest resistive load current with CV held, per voltage; current-limit set-points; loads used. ACS724: currents actually reached, both directions, at the stated VCC |
| Configuration | Range, coupling, probe and attenuation, sample rate, filters, REL, leads used |
| Permitted uses | Activities and quantities (e.g. "CB-3 reference DC voltage 9–12.6 V") |
| Evidence | Subtests and tables (S0-x), data files, manifest SHA-256 |
| Uncertainty basis | Manufacturer bound per range [MS]; distribution assumed (rectangular unless stated); comparison results; correlated vs independent terms; budget status: complete, or INCOMPLETE with the missing inputs |
| Limitations | e.g. "8-bit vertical resolution"; "noise ≈ x mV rms at full bandwidth"; "OVP absent" |
| Unverified capabilities | e.g. "PC export"; "5 V inputs"; "currents above 3 A"; "10 A rating" |
| Conditional restrictions | e.g. "use on 5 V nodes only after an input-conditioning arrangement accepted by the owner"; "re-zero at the start of every session"; "PC-2 only within the verified envelope" |
| Validity | Conditions under which the record lapses (fuse or battery replaced, drop, firmware/software change, repair, specification period expired) |
| Not a calibration | "This record is a readiness record. It is not a traceable calibration." |
| Owner acceptance | Name, date (on the evidence record) |
```

## 10. Acceptance criteria and their basis

| Item | Criterion | Basis |
|---|---|---|
| Each instrument | A readiness record (§9.11) exists for each use an activity will rely on; specification verified for the actual variant; validated configuration, limitations and restrictions stated | ICP §12.4 CA-5; §12.8.4 |
| Supply | B1–B10 recorded (B10 when the ACS724 and OWON are ready); verified envelope stated; OVP presence and behaviour recorded and, if absent, the limitation and the required owner disposition stated; capacitance and energy recorded or declared inconclusive; grounding recorded with its limitation; restrictions stated | ICP §10.6 |
| ACS724 | Sensitivity and offset with a **complete** uncertainty budget over a stated validated span in both directions; noise, drift and supply dependence recorded | ICP §12.8.4, §12.8.5 |
| Logic analyser | F1 documented input range (or "not established" and the gate applied); acquisition, capability, threshold, loading, export; explicit 5 V decision input | ICP §12.8.4 |
| Accessories | Any genuinely necessary accessory identified (§9.10) | ICP §12.4 CA-5 |

The baseline sets no numerical acceptance threshold for an instrument. A result is **pass** when
the record is complete and the instrument behaves within its documented specification, or within
the combined bounds of a comparison. It is **fail** when it demonstrably does not. It is
**inconclusive** when the specification, the comparison or the uncertainty budget cannot establish
it; an INCOMPLETE budget is inconclusive. The owner decides whether a characterized but imperfect
instrument is fit for a stated use; that decision is the readiness record's acceptance. No
acceptance threshold is invented here (ICP §12.8.5).

## 11. Safe termination and as-left state

Supply output OFF and mains switch off; second 5 V source unplugged; signal sources removed from
instrument inputs; terminals verified discharged (|V| ≤ 0.05 V); loads allowed to cool before
handling; instruments switched off, with no lead left in a current jack. ACS724 carriers labelled.
Exports, sheets and photographs in the session directory; manifest made.

## 12. Completion evidence

Readiness records (§9.11) for each instrument and the supply, with the subtest data, exports,
`tools/measurement` outputs and the manifest hash; evidence record
`docs/engineering_records/evidence/<date>_CA-5_instrument-readiness.md`. The owner accepts it by
pull request and links it from #65, #67, #68 and #69 as applicable. Raw files stay outside the
repository.

## 13. Downstream dependencies

| Output | Consumed by |
|---|---|
| Supply readiness record | L-5S; every PC-2 activity; the first PC-2 power-up procedure (discharge step, inrush) |
| Meter readiness records | S-1 (C1, C2 subset); CB-2 to CB-6; VO-23 reference identity (#69) |
| ACS724 readiness records | CB-5 to CB-7 (VO-09, SC-03); H-3 |
| OWON and logic-analyser records | CB-2 (SC-02), CB-5 (F1, F2, RP, polarity), CB-6; H-3 |
| Blomiky record | CB-4, CB-6 part 2, CC-3 (VO-20, VO-21) |
| Temperature records | CB-5, CB-6 (VO-09 temperature) |
| §9.9 obligations | CB-3 and CB-5 procedure preparation |
| §9.10 deferred items | PC-2 procedures; CB-2; CB-5; DD-01 design record |
