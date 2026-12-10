# PROC-CA-5 — Instrument and laboratory-supply readiness

## 1. Identification

| Field | Value |
|---|---|
| Procedure | PROC-CA-5-instrument-readiness |
| Revision | A, draft prepared in PREP-A for owner review; not yet accepted |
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
- connecting the logic analyser to any 5 V signal before its readiness record shows suitability
  (§9.7);
- installing software (the owner installs; ICP §12.4), purchasing (the accessory list of §9.10 is
  for the owner's decision), building instrument-control software;
- inferring analog levels from logic-analyser readings;
- treating the supply's 10 A rating as suitability for any battery scenario. HW Table 6-3 S7 at
  9.0 V is 11.0 A, and the supply results say nothing about battery sag, fault behaviour or
  endurance (ICP §10.6, "Limits of the evidence").

## 5. Configuration, prerequisites and authorization

### 5.1 Bench rules (apply to every energized subtest)

1. Only resistive loads of §9.10, used within their rating as mounted. **[PE] power rule:** each
   load runs at no more than 50 % of the manufacturer's rating for the mounting actually used.
   Basis: margin for resistance tolerance, set-point error and surface temperature on an open
   bench. The owner accepts or changes it in the AAR.
2. The current limit (and OVP, if the supply has it) is set and read back **with the output OFF**
   before any load is connected. It is set to the lowest value that permits the step.
3. Every reconfiguration is made with the output OFF and the output terminals verified discharged
   (≤ 0.05 V [PE], the CA-1 §6.1 basis) with a meter. Connectors and leads are not switches.
4. One common reference node per set-up: the supply's (−) output terminal. Every oscilloscope
   ground clip and every sensor signal ground goes to that node and to no other node (§9.1).
5. No instrument input is exceeded: meter current jacks within their documented current and time
   limits; oscilloscope within its documented input range for the probe setting; logic analyser
   ≤ 3.3 V (§9.7).
6. Loads on a non-flammable surface, clear of leads; hot-surface caution; nothing left energized
   unattended.

### 5.2 Ladder rows

No §12.2 row gates bench work without the robot. CA-5 **produces** the instrument part of **L-5S**
(laboratory supply suitable; behaviour characterized) and the instrument readiness that **H-3**
requires. Leads and connection point to the robot are completed by the PC-2 activity procedure.

### 5.3 Subtests and their dependencies

Each subtest can be authorized and executed on its own, once its prerequisites exist.

| Subtest | Content | Energized? | Prerequisites | Needed before |
|---|---|---|---|---|
| S0-A | Identity and specification worksheets (§9.2) | No | — | Everything |
| S0-B | Supply characterization, B1–B10 (§9.3) | Yes | S0-A; S0-C1; loads RL-1–RL-3; S0-D and S0-E before B10 | L-5S; every PC-2 activity |
| S0-C | Multimeter comparison, C1–C6 (§9.4) | C1, C2 no; C3–C5 yes | S0-A | S-1 (C1, C2); CB-2 onward |
| S0-D | ACS724 characterization, D1–D10 (§9.5) | Yes | S0-A; S0-B2, B4; S0-C; S0-E for noise | CB-5 to CB-7 current measurements |
| S0-E | OWON VDS1022I acquisition and export (§9.6) | Yes, low energy | S0-A; owner-installed software | CB-2 onward; S0-D noise; S0-B6/B9/B10 |
| S0-F | Logic analyser (§9.7) | Yes, ≤ 3.3 V | S0-A; S0-E (to measure the known signal) | CB-2 (SC-02), CB-5 (F2, polarity), CB-6 |
| S0-G | Blomiky analyzer (§9.8) | Yes | S0-A; S0-C | CB-4, CB-6 part 2, CC-3 |
| S0-H | Temperature instruments (§9.8) | Optional heat from a load | S0-A | CB-5, CB-6 |
| S0-I | Readiness records (§9.11) | No | The subtests for that instrument | H-3 |

**S-1 needs only S0-A, S0-C1 and S0-C2 for the two meters** (README, Sessions). They are unpowered.

### 5.4 Activity authorization record (AAR) — template

One AAR per sitting. It lists the subtests, the loads and the settings that sitting may use.

```markdown
**Activity authorization record — CA-5 (session S-0, sitting [n])**

| Field | Content |
|---|---|
| Activity and procedure | CA-5; docs/procedures/PROC-CA-5-instrument-readiness.md, revision A at commit [sha]; subtests: [e.g. S0-A, S0-C1, S0-C2] |
| Hardware and software configuration | Instrument bench; no robot; no battery. Instruments: [model, serial]. Software on [computer]: [name, version], installed by the owner. Calibration: none in force; PQR: not applicable |
| Devices and commands | NANKADF supply [energized / not energized]; no robot device; no device commands |
| Preconditions | No ladder row gates bench work without the robot. Bench rules §5.1 apply. Prerequisite subtests: [refs]. Loads: [RL-n, ratings, mounting] |
| Operating limits | Supply voltage ≤ [e.g. 14.5] V; current limit ≤ [e.g. 3.0] A; OVP [value or "feature absent"]; loads ≤ 50 % of rating as mounted [or owner value]; logic-analyser inputs ≤ 3.3 V; meter current jacks within their documented limits |
| Physical restrictions | Bench only; no short-circuit, reverse-current or destructive tests; reconfiguration only with the output OFF and verified discharged |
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

Abort when: smoke, smell or unexpected heat (load, lead, instrument, sensor); the supply enters
current limit when the step predicts CV, or CV when it predicts CC; a voltage or current departs
from the step's predicted value by more than the combined bounds stated with it; an instrument
shows overload, a blown-fuse symptom or erratic readings; an OVP trip that the step did not plan;
lead insulation warm to the touch; any observation the procedure does not predict.

Response:

1. Switch the supply output **OFF**. On a bench without a robot or motor, this is the stop. If
   the output does not turn off, switch the supply off at its mains switch.
2. Wait, then verify the terminals are discharged (≤ 0.05 V) before touching the set-up.
3. Photograph and record.
4. The authorization ends (ICP §12.3). Record the finding on the governing issue. A damaged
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

**Reference node.** The supply (−) terminal is the single reference. Record whether the supply
output floats or is earth-referenced (S0-B9). The OWON's two channels share one ground (§9.6). Any
ground clip is therefore connected to every other ground clip and to every sensor signal ground.

**Diagram D1 — voltage and current read-back (S0-B2 to B5, S0-C3/C4):**

```text
            reference ammeter (A jack)            load RL-n
 SUPPLY (+) ────────[ UT61E+ or AstroAI ]──────────[ RL ]───────── SUPPLY (−)  ◄ reference node
   │                                                                   │
   └──────────── second meter on DC V (across the supply output) ──────┘
```

**Diagram D2 — ACS724 characterization (S0-D):**

```text
 SUPPLY (+) ──[ reference ammeter (method A) ]──► IP+ ┌──────────┐ IP− ──► RL-3 ──► SUPPLY (−) ◄ ref. node
                                                      │  ACS724  │
 5 V source (+) ─────────────────────────────── VCC   │ carrier  │                          │
 5 V source (−) ─────────────────────────────── GND   └──────────┘  OUT ── UT61E+ V (+)     │
                     │                                              └──── OWON CH1 tip      │
                     └── UT61E+ COM; OWON CH1 ground clip ──────────────────────────────────┘
                         (signal GND tied to the reference node by one deliberate link)
 Reversal of current: output OFF, discharged; swap the leads at IP+ and IP−.
```

The ACS724's current path is isolated from its signal side (basic isolation [MS]). The single link
from the signal GND to the supply (−) exists only because the OWON channels share a ground. Make it
deliberately, with one wire, so that no clip is ever placed elsewhere.

**Diagram D3 — logic-analyser threshold sweep (S0-F):**

```text
 SUPPLY (+), OVP ≤ 3.6 V, I-limit ≤ 10 mA ──[ 1 kΩ (RL-4) ]──► LA channel n
 SUPPLY (−) ───────────────────────────────────────────────► LA GND
 UT61E+ DC V across LA channel n – LA GND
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
| UT61E+ | DCA ranges, ±(% + digits), burden, fuse ratings, maximum current and time limit | A row "10 A/20 A ±(0.5 % + 10)" with unclear range mapping | Product page |
| UT61E+ | Conditions (temperature, humidity, period); CAT rating; PC interface | "USB communication", USB cable included; Windows software V2.02 | Product page |
| AstroAI DM6000AR | DCV | 600 mV ±(0.8 % + 5); 6 V ±(0.8 % + 3); 60 V and 600 V cells blank in the table (summary line implies ±(0.8 % + 3)); 1000 V ±(1.0 % + 5); 10 MΩ input | manualslib.com manual 3400416 |
| AstroAI | Resistance | 600 Ω ±(1.5 % + 3); 6 kΩ–6 MΩ ±(1.5 % + 3) by summary; 60 MΩ ±(1.5 % + 5); open-circuit voltage ≈ 0.25 V | Same |
| AstroAI | Continuity | Beeps below ≈ 30 Ω (30–70 Ω may beep) | Same |
| AstroAI | DCA | 600 µA–600 mA ±(0.8 % + 5); 6 A and 10 A ±(1.5 % + 3); mA jack 600 mA (the AC section says 400 mA: **internal discrepancy**, use ≤ 400 mA until resolved); 10 A jack: > 5 A for < 10 s, then > 15 min off | Same |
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
any, prevails].

| Step | Check | Method and instruments | Predicted [EXP] | Data |
|---|---|---|---|---|
| B1 | Identity, controls, protections present | Front panel and manual: CV/CC indicators, OVP/OCP settings, output switch, lock, memory; record the menu path for each | — | S0-A sheet |
| B2 | Voltage set-point accuracy and voltage read-back | Output into RL-1 (light load) and no load. Set 3.30, 5.00, 9.00, 11.10, 12.60, 14.00 V. UT61E+ on DC V at the output terminals is the reference; AstroAI in parallel (shared with C3). Record set point, supply display, UT61E+, AstroAI. Analyse with `compare` | Display within the supply's specification [MS, if found]; otherwise characterized, not judged | `supply_readback.csv` |
| B3 | Loaded regulation at the commissioning voltages; no foldback | At 9.00, 11.10, 12.60 V: no load, RL-1, RL-2, RL-3, RL-2 ∥ RL-3 (§9.10 currents up to 3.94 A). Current limit set to 4.5 A [PE: above the highest load current, ≤ the leads' rating]. UT61E+ at the load terminals and at the supply terminals (gives the lead drop); reference ammeter in series where its range allows | CV maintained; voltage change with load recorded; no CC indication | `supply_regulation.csv` |
| B4 | Current-limit set-point and current read-back | CC into RL-3: limits 0.100, 0.250, 0.500, 1.000, 2.000, 3.000 A with the voltage set point above I × R. Reference ammeter in series: UT61E+ A range if S0-A confirms its specification and limits, otherwise AstroAI (mA jack ≤ 0.4 A; 10 A jack). Record set limit, display, reference. Analyse with `compare` | CC indicator on; output voltage ≈ I × 4.7 Ω | `supply_current_readback.csv` |
| B5 | CV→CC transition and recovery | RL-2 at 12.60 V (demand 1.26 A). Limit 1.500 A: CV. Lower the limit to 1.000 A: CC; record voltage (≈ 10.0 V) and current. Raise it to 1.500 A: back to CV. Optionally record on OWON CH1 (output voltage) in roll mode | Transition and recovery without oscillation or latch; record any delay | `supply_cvcc.csv`; capture |
| B6 | OVP behaviour (if present) | RL-1 as load. OVP set to 13.0 V, output at 12.0 V. Raise the set point in 0.1 V steps until OVP acts, or to 14.0 V. Record the trip voltage (UT61E+ or OWON), the action (output off, alarm) and the reset method. **No external over-voltage is applied** | Trips near the setting; record the deviation | `supply_ovp.csv` |
| B7 | Output enable/disable and load transitions | OWON CH1 on the output, single-shot edge trigger. Enable into no load, RL-1 and RL-2 at 12.6 V; disable. Record the rise time, overshoot and fall. Analyse with `waveform --settle-band 0.02` | Overshoot and timing recorded; no predicted value | Captures; `waveform_log.csv` |
| B8 | Output capacitance and stored energy; safe discharge | Method 1 (decay): output at 12.6 V, no load, then output OFF: record the decay on OWON (τ_open). Repeat with RL-1 (100 Ω) connected (τ_bleed). `decay`, then `capacitance --bleed-ohms 100`. Method 2 (cross-check): supply unplugged from the mains and discharged; AstroAI capacitance mode (if present) across the output. Stored energy at 12.6 V and 14 V: E = ½CV². Record how long the open output takes to fall below 1 V, and the bleed procedure | Capacitance unknown [MS: not found]; it adds to PCB C5 + module C1 (≈ 55 mJ at 12.6 V [AD]) in the PC-2 discharge step | `supply_decay.csv` |
| B9 | Grounding: floating or earthed output | Supply **unplugged from the mains**: AstroAI resistance from each output terminal (+, −, and the GND/earth terminal if fitted) to the mains plug earth pin. Record | Floating: OL; earthed: low R. Either is recorded, not judged | `supply_grounding.csv` |
| B10 | Current-limit transient and overshoot | Needs S0-D (ACS724 #4043 ready) and S0-E. Diagram D2 with the ACS724 in series and RL-3. OWON CH1 ACS724 VOUT, CH2 supply output, common reference node. Limit 1.000 A, set point 12.6 V (load demand 2.68 A). Single-shot trigger on CH1; enable the output. Record the peak current, time above the limit, settling to the limit. Repeat at limits 0.5 A and 2.0 A. `waveform` with gain 1/S and offset VOUT(0) | The transient is bounded by the load: peak ≤ 12.6 V / 4.7 Ω ≈ 2.7 A [EXP]. **Not a short-circuit test.** Behaviour into a lower impedance, a capacitive load or a motor is **not** demonstrated | Captures; `waveform_log.csv` |

**Method gaps recorded for the owner (not tests):**

- **Reverse current and regeneration** (ICP §10.6): not tested. Record from the manual whether the
  output can sink current or tolerate back-feed. If the manual is silent: **not established**.
  CB-5 assesses the regeneration energy at the planned speeds and adds a bleed load or clamp if
  needed.
- **A load step without the output switch** (CV ⇄ CC under a live load change) needs a switched
  second load: an optional fixture (§9.10).
- **Inrush into the robot's bus capacitance** (C5 + C1 ≈ 690 µF [AD] and the computer inputs)
  needs a capacitor fixture: optional, deferred to the first PC-2 procedure.

Readiness conclusion for the supply: verified voltage and current range, read-back uncertainty
from B2/B4, OVP present or absent, output capacitance and energy, floating or earthed, transient
results with their scope, and restrictions. Examples: "current limit does not bound transients
shorter than … µs"; "OVP absent: an over-voltage stop must rely on …, owner decision".

### 9.4 S0-C — multimeter comparison (UT61E+ and AstroAI)

| Step | Check | Method | Data |
|---|---|---|---|
| C1 (unpowered) | Leads and zero; continuity threshold; ohmmeter test voltage | (a) Shorted leads on each Ω range used: record the reading and apply REL. (b) Continuity threshold of the AstroAI: optional, with resistors of known value (§9.10 optional set). (c) **Open-circuit test voltage** of each meter on each Ω range used in S-1 and of the diode-test function: measure it with the **other** meter on DC V | `meter_c1.csv` |
| C2 (unpowered) | Resistance comparison | Both meters on the same resistors, one after the other (RL-1; RL-2; any stable 1 kΩ, 10 kΩ, 100 kΩ, 1 MΩ the owner has). Record range, reading, REL state. `compare` with each meter's bound | `meter_resistance.csv` |
| C3 | DC voltage comparison | Shared with S0-B2: both meters in parallel on the supply output at 0.500 (600 mV range of the AstroAI), 3.30, 5.00, 9.00, 11.10, 12.60 V. `compare` | `supply_readback.csv` |
| C4 | DC current comparison; burden | Both meters in **series** (D1) with RL-1 or RL-2 at 0.050, 0.100, 0.300 A (AstroAI mA jack, ≤ 0.4 A) and, if both meters' documented limits allow it, 1.00 and 2.00 A (10 A jacks, within the time limits of S0-A). Burden: in a second pass, measure the voltage across one meter's current jacks with the other meter on DC V, at each current | `meter_current.csv` |
| C5 | Validity conditions | Record ambient temperature and humidity (if measurable) at each sitting; compare with the specification conditions (AstroAI: 23 ± 5 °C, < 80 % RH, 1 year [MS]). Battery state of each meter | Sheet header |
| C6 | PC export of the UT61E+ | Owner's choice: vendor Windows software on the Dell, or another reader the owner installs. Support for the "+" variant is **not assumed**. Capture 60 s of a stable voltage; export; compare with the display. If it does not work: record **manual readings only** | `ut61e_export_check.csv` |

Expected: agreement within the combined manufacturer bounds. Disagreement is recorded, and the
meter is not used for that range until it is explained. Each digit contributes one resolution
step; the bound is ±(% of reading + n × resolution) of the range in use [MS]. The planning context
of ICP §12.8.4 (≈ 10–11 mV for the UT61E+ near 12.6 V; "≈ 119 mV for the AstroAI under the
specification previously considered") is checked here. The DM6000AR manual found in PREP-A implies
±(0.8 % + 3 digits) on the 60 V range, ≈ 0.13 V at 12.6 V. Record the actual value; the ICP figure
is planning context only.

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

**D3 VCC source.** 4.5–5.5 V [MS]; ratiometric, so VCC is measured at every point.
- Zero-current tests (D4, D5, D6) may use the NANKADF itself: CV 5.00 V, current limit 0.050 A
  (ICC ≤ 14 mA [MS]), OVP 5.6 V if available [PE: below the 6 V absolute maximum].
- Current tests (D7) need the NANKADF for the load current, so VCC comes from a **second 5 V
  source**: the supply's USB 5 V outlet if S0-A finds one, otherwise a USB charger or power bank
  with a USB breakout lead (§9.10). Measure its voltage and ripple on the OWON before connecting
  the sensor.

**D4 Warm-up and offset drift.** Zero current; IP leads open. Power VCC; read VOUT and VCC
(UT61E+, alternately) and the carrier temperature (thermocouple taped to the IC, insulated) at 0, 1,
2, 5, 10, 15, 20 min. Record the drift of VOUT − VCC/2.

**D5 Supply dependence.** Zero current; VCC 4.75, 5.00, 5.25 V. Record VOUT, VCC, VOUT/VCC.
Expected ratiometric offset VOUT ≈ VCC/2 [MS]. Sensitivity ratiometry (SENS_RAT_COEF 1.3, typical
[MS]) is applied in the analysis, and the outputs label it typical.

**D6 Noise.** Zero current. OWON CH1 on VOUT: AC coupling, most sensitive range, probe 1X if the
probe has the switch (10X attenuates the signal; the amplitude here is small); sample rate ≥ 1 MS/s;
5 K points. Then short the probe tip to its own ground at the same settings: the instrument noise
floor. Compute RMS of both with `waveform`. Sensor noise ≈ √(RMS² − floor²) (independent sources).
Planning estimate [PE]: 150 µA/√Hz × √(π/2 × 88 kHz) ≈ 56 mA rms ⇒ ≈ 11 mV rms (#4043) and ≈ 5.6 mV
rms (#4045). **Consequence for CB-5 F2 ("no current"):** at full bandwidth one sample cannot
resolve currents of a few tens of mA; averaging or bandwidth limiting is needed, and its effect on
transients is stated (§9.9 item 2).

**D7 Transfer function (reference-current method).** Diagram D2; load RL-3 (or RL-2 ∥ RL-3) with
the supply in CC mode. Set points (each repeated three times, both directions by de-energized
reversal of the IP leads): 0, 0.10, 0.25, 0.50, 1.00, 2.00, 3.00 A for #4043; the same for #4045.
At each point record I_ref, VOUT and VCC. Choose the reference by S0-A/S0-C results:

| Method | Reference current | VOUT and VCC | Reference uncertainty | When to use |
|---|---|---|---|---|
| **A — series reference meter** | AstroAI in series: mA jack ≤ 0.4 A ±(0.8 % + 5); 10 A jack ±(1.5 % + 3), > 5 A only < 10 s [MS] | UT61E+ (alternating) | The meter's bound (rectangular); gain part correlated across points | Default; simultaneous |
| **B — characterized transfer** | The supply's current read-back, first characterized against the UT61E+ A range in S0-B4 (if S0-A confirms the UT61E+ current specification and limits) | UT61E+ (free once B4 is done) | UT61E+ bound (correlated) plus the B4 comparison residuals and read-back repeatability (`i_transfer_u_A`) | If the UT61E+ current specification is better than the AstroAI's and the read-back is repeatable |

The method accounts for the reference meter's accuracy, range, resolution and burden (the burden
lowers the loop current but does not bias a series measurement), its fuse and time limits, and
the load's resistance, power and temperature change. The current is **measured**, never computed
from V/R. Analyse with `acs724 --nominal-sens 0.2` (or `0.1`). Output: sensitivity and offset with
fit standard errors; sensitivity referred to 5.000 V; residuals; repeatability; the uncertainty
budget of `tools/measurement/README.md`.

**D8 Saturation and headroom.** Not tested. From the datasheet [MS]: output saturates near
VCC − 0.3 V and 0.3 V, i.e. ≈ ±11 A (#4043) and ≈ ±22 A (#4045) at VCC 5 V [PE]. The readiness
record states the **validated span** (D7 set points actually reached). Currents outside it are not
measured quantitatively until a separately characterized reference exists (ICP §12.8.4).

**D9 Bandwidth and filter.** Not measured: there is no fast current-step source on the bench.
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

| Step | Check | Method | Record |
|---|---|---|---|
| F1 | Identification | Board markings, main IC (expected CY7C68013A), input buffer or protection parts (part numbers), series resistors. Photograph the board (open the case only if the owner chooses). Driver: fx2lafw under PulseView. **Outcome: is the input stage documented for 5 V signals?** | Board identity; input-stage datasheet [MS] |
| F2 | Acquisition on the MacBook Pro | PulseView 0.4.2 detects the device; a 1 s capture at 1 MHz on 8 channels succeeds | Works / fails; error text |
| F3 | Sample rate and duration capability | 8 channels; capture 1 s and 5 s at 1, 2, 4, 8, 12 and 24 MHz; record success, dropped-sample warnings, file size | Capability table |
| F4 | Input loading | (a) Unpowered: AstroAI resistance from each input to the analyser GND. (b) Powered (USB connected, inputs open): AstroAI DC V at each input (non-zero ⇒ a pull resistor). (c) Diagram D3 at 3.30 V: voltage across the 1 kΩ ⇒ input current ⇒ input resistance | Per-channel loading |
| F5 | Threshold (within 0–3.3 V only) | Diagram D3: supply OVP ≤ 3.6 V [PE], current limit ≤ 10 mA, through 1 kΩ. Sweep 0 → 3.30 V in 0.10 V steps and back down, with a short capture at each step. Record the level at which the reading changes on the way up and on the way down (hysteresis), on at least two channels | Threshold and hysteresis per channel |
| F6 | Known-signal verification | Confirm with the OWON (E2) that the compensation amplitude is ≤ 3.3 V. Then connect it to all 8 inputs in parallel (shared GND). Capture 5 times at 24 MHz (or the highest stable rate from F3). `vcd --ref D0`: frequency per channel, duty, inter-channel skew | Frequency agreement; skew ≤ 1 sample expected; repeatability over 5 captures |
| F7 | Export | VCD and CSV from PulseView; both parse; `vcd` runs | Export verified |
| F8 | 5 V suitability decision input | No 5 V test is performed. Suitability for 5 V nodes (Nano RST, D0/D1, IN1–IN4, encoders) is established only from the documented input stage (F1) together with F4/F5. If it is not established, the owner decides an input protection arrangement before CB-2. One low-cost option is a per-channel series resistor adapter that limits clamp current; it adds input RC delay, which F6 can re-measure | Readiness record: "≤ 3.3 V only" or "5 V permitted because …" |

Rules carried into the readiness record: sample rate ≥ 10 × the fastest edge rate of interest
(ICP §12.8.2); timing resolution = one sample period; **a logic level is never evidence of an
analog level** (an input between the bridge's thresholds may read either way, so F2/F5 compliance
is shown with the oscilloscope).

### 9.8 S0-G Blomiky analyzer and S0-H temperature instruments

**S0-G Blomiky.**

| Step | Method | Record |
|---|---|---|
| G1 | Identity; terminal labels (source side, load side); which conductor carries the shunt (high or low side); self-supply from the measured voltage (≥ 4.8 V) | Insertion side (it matters for VO-22 ground offsets in CB-3/CB-4) |
| G2 | Insert between the supply and RL-1, RL-2, RL-3 at 12.60 V (0.126, 1.26, 2.68 A [EXP]). Compare V with the UT61E+ at the load and A with the reference ammeter in series | `compare` table |
| G3 | Insertion drop: UT61E+ across its input and output terminals at each current ⇒ insertion resistance | mV, mΩ |
| G4 | Update rate and averaging: film the display for 30 s at constant load; count the updates; observe any averaging | Updates per second |
| G5 | Ah and Wh accumulation: RL-2 at 12.60 V for 10 min. Expected Ah = I_ref × t (I_ref averaged at the start and end); Wh = V × I × t | Error of the accumulators |
| G6 | Export: none expected. Readings at fixed intervals (photographs of the display) | Method for CB-4/CB-6 |

**S0-H temperature.**

| Step | Method | Record |
|---|---|---|
| H1 | Thermocouple (AstroAI) and probe thermometer side by side in a container of water at ambient, stirred, 5 min; three readings each. Optional: ice point (crushed ice and water) | Difference at ambient (and at 0 °C if done) |
| H2 | IR thermometer against the thermocouple on the same spot of a load housing, under matte tape of known emissivity (record the emissivity value and its source), at ambient and warm (during S0-B3, within the §5.1 power rule). Distance d with spot ≈ d/12 [MS]; the target must be ≥ 2 × spot [MS] ⇒ d ≤ 6 × target width | Agreement; settings |
| H3 | Thermocouple attachment practice for CB-5/CB-6: electrically insulating, thermally coupling (for example polyimide tape over the bead with a thin thermal pad or paste). Verify isolation: AstroAI resistance between the thermocouple leads and the target metal = OL. The AstroAI thermocouple input is referenced to the meter: a bare bead on a live part connects the meter to it | Method recorded |
| H4 | Limits for the readiness record: heat-sink or package surface temperature **is not junction temperature**; IR readings depend on emissivity, reflected radiation, spot size and distance; the probe thermometer's metal probe is conductive and is used only where safe | — |

### 9.9 ICP-F04 traceability

ICP §12.8 lists six methodology requirements whose detailed resolution belongs to PREP-A, CA-5 and
the procedure preparation of the activities that use them. CA-5 does no CB-3 or CB-5 physical work.

| # | ICP-F04 item | Where PREP-A addresses it | CA-5 activity | Obligation that remains in Campaign B | Evidence needed |
|---|---|---|---|---|---|
| 1 | ACS724 reference-current method | §9.5 D7 (methods A and B, uncertainty terms); `tools/measurement acs724` | Characterize #4043/#4045: offset, sensitivity (both directions), ratiometry, drift, noise, repeatability, validated span | De-energized insertion at the DD-01 insertion point; zero check at the start of each session; currents beyond the validated span only with a separately characterized reference; the winding-current rule (ICP §12.8.3) | ACS724 readiness records with the fit residuals and the budget |
| 2 | F2 methodology: IN1–IN4 **analog** levels versus the accepted ENA/ENB states | §9.6 E3, E6, E8; §9.7 F5, F8; CA-1 probe-access worksheet | Verify OWON DC accuracy at 0–5 V, time base and window trade-off, single-shot trigger, export; logic-analyser threshold and loading; prepare the channel plan below | CB-5 runs the per-state trials: the oscilloscope records the voltage of each IN line, ENA/ENB, `+5V_LOGIC` and TP1. **The OWON has two channels**, so the CB-5 procedure rotates channel pairs across repeated trials and uses the logic analyser (all lines at once) to align them. The trial count is fixed in CB-5. ENA/ENB are judged against the state the accepted DD-01 design defines (as jumpered: asserted), not required low | OWON and logic-analyser readiness records; CB-5 per-state table |
| 3 | Logic-analyser suitability | §9.7 | F1–F8; written decision input on 5 V nodes | Owner decision on 5 V input protection before CB-2 if not established; sample rate set per activity from the minimum pulse width | Logic-analyser readiness record |
| 4 | Uncertainty propagation | `tools/measurement/README.md`; every readiness record (§9.11) | Bounds, distribution assumptions, correlated versus independent terms per instrument and use | Full budgets per result: CB-3 battery calibration (VO-23), CB-5/CB-6 currents (VO-09), CB-4 drops (VO-16) | Budget in each record |
| 5 | Supply transient, output capacitance, stored energy, regeneration | §9.3 B7–B10 and the method gaps | Transient into resistive loads; capacitance and energy; OVP; floating or earthed; sink capability from documentation | CB-5: regeneration energy at the planned speeds, bus voltage during deceleration, bleed or clamp decision; inrush into the robot bus at the first PC-2 power-up; discharge step including the supply's capacitance | Supply readiness record; CB-5 records |
| 6 | Battery ADC terms | §9.4 (UT61E+ DCV specification and comparison); §9.3 B2 (supply stability) | UT61E+ bound at 9–12.6 V from the manual; cross-check with the AstroAI; supply drift over a reading interval (stability of the sweep source) | CB-3: ADC quantization, reference on the Jetson port, divider fit, ground offsets (VO-22), temperature, partial power (VO-24); the total budget decides acceptability | UT61E+ and supply readiness records; CB-3 calibration record |

### 9.10 Loads, fixtures and accessories

**Test loads (proposed [PE]; the owner may substitute equivalents of the same resistance and at
least the same rating).** Values are chosen to reach the commissioning voltages and the ACS724
span with few parts.

| Load | R | Rating and mounting | Used in | V (V) | I (A) | P (W) | Share of rating | Tolerance, tempco |
|---|---|---|---|---|---|---|---|---|
| RL-1 | 100 Ω | ≥ 10 W wirewound or cement, free air | B2, B6, B8 (bleed), C2, C4, G2 | 12.6 | 0.126 | 1.59 | 16 % | ±5 % typical; R is measured, never assumed |
| RL-2 | 10 Ω | 50 W aluminium-housed, **on a heat sink** as its rating requires | B3, B5, B7, C4, G2, G5, H2 | 12.6 | 1.26 | 15.9 | 32 % | Same |
| RL-3 | 4.7 Ω | 100 W aluminium-housed, on a heat sink | B3, B4, B10, D7 | 12.6 (CV) / 14.1 (CC at 3 A) | 2.68 / 3.00 | 33.8 / 42.3 | 34 % / 42 % | Same |
| RL-2 ∥ RL-3 | 3.20 Ω | As above | B3, D7 (≥ 3 A) | 12.6 / 9.6 (CC 3 A) | 3.94 / 3.00 | 49.7 / 28.8 (shared) | ≤ 34 % each | Same |
| RL-4 | 1 kΩ (×2) | 0.25 W metal film | F4, F5 | 3.3 | 0.0033 | 0.011 | 4 % | ±1 % |

Wiring: supply-to-load leads of at least 16 AWG for currents up to 4 A, with insulated
terminations (banana to ring or fork); short; strain-relieved at the loads. The current limit set
per step is the protection on the bench.

**Consolidated accessory list.** Nothing is purchased by this procedure. Existing instruments are
the reference first (§9.5 methods A/B). A shunt or an electronic load is **not** proposed, because
the methods above give a stated uncertainty without one; the owner may revisit this if S0-A shows
neither meter's current specification is adequate.

| Class | Item | Needed for | Notes |
|---|---|---|---|
| **Confirmed** (ICP §12.8.1) | EQ-1 to EQ-5 instruments; grabber probes; MacBook Pro; Dell OptiPlex; PulseView on the MacBook Pro; K-type thermocouple; logic-analyser hook clips | All | Ownership confirmed; suitability is what CA-5 establishes |
| **Owner confirmation required** | Exact NANKADF model and its manual; whether it has OVP and a USB 5 V outlet | S0-A, S0-B6, S0-D3 | Changes B6 and D3 |
| | UT61E+ manual (UT61B+/D+/E+); USB cable; which computer runs its software | S0-A, S0-C6 | Specification needed for C3/C4 and method B |
| | OWON probes: number, 1X/10X switch, ground leads; which software and computer | S0-E | — |
| | Supply output leads (banana) and their current rating | S0-B, S0-D | — |
| | Logic-analyser board identity (opening the case is the owner's choice) | S0-F | — |
| | Alpha Grillers model and manual; thermocouple probe rating | S0-H | — |
| **Necessary before a specific test** (if not already owned) | RL-1, RL-2, RL-3 and a heat sink for the aluminium-housed parts | S0-B2 onward, S0-C4, S0-D7, S0-G | Low-cost, multipurpose (reused for CB bleed loads if CB-5 needs one) |
| | 16 AWG (or heavier) leads with insulated terminations | Same | — |
| | ACS724 current leads (soldered or screw terminal) and the 3-pin header fitted | S0-D | Owner modification of the owner's instrument |
| | A second 5 V source for ACS724 VCC (USB charger or power bank with a USB breakout lead), unless the supply has a USB outlet | S0-D7 | Low-cost |
| | RL-4 1 kΩ resistors; a small breadboard or terminal strip for low-level connections | S0-F | Low-cost |
| | Matte tape of known emissivity; polyimide tape and a thin thermal pad or paste | S0-H, later CB-5/CB-6 | Low-cost |
| **Optional** | Stable resistors 1 kΩ–1 MΩ (1 %) for C1/C2 | S0-C | Improves the ohms comparison, which matters for the CA-1 pull-down range |
| | A switched second load (toggle switch rated for the current) | B-step load transitions | See the §9.3 method gaps |
| | Capacitor fixture approximating the bus (≈ 690 µF, ≥ 25 V) with a series resistor | Inrush rehearsal before the first PC-2 power-up | — |
| | Fast current-step fixture (MOSFET switch) | ACS724 step response (D9) | — |
| **Deferred** (decided by later results or procedures) | XT60-to-supply adapter lead, gauge per the PC-2 current limit and transient (CA-2 §6.8) | First PC-2 activity (S-3); L-5S | Specified in the PC-2 procedure |
| | Logic-analyser 5 V input protection (series-resistor adapter or buffer) | CB-2, if F8 does not establish 5 V suitability | — |
| | Regeneration bleed load or clamp | CB-5, if its energy assessment shows a risk (ICP §10.6) | — |
| | DD-01 parts (stop actuators, branch fuse, insertion point hardware) | H-2, CA-4 | Not CA-5 |

### 9.11 Readiness record template (S0-I)

One record per instrument and one for the supply. Copy into the session directory and, once
accepted, into the evidence record (ICP §18.3). Restrictions are **conditional** ("use for X only
if Y"). Anything not verified is listed as such, never implied.

```markdown
### Readiness record — [instrument], [model], S/N [serial]

| Field | Content |
|---|---|
| Identity | Make, model as labelled, serial, hardware revision, firmware/software and version, computer used |
| Documents | Manual or datasheet (title, revision, pages); retrieval date |
| Verified ranges and functions | e.g. "DC V 22 V range; Ω 220 Ω–2.2 MΩ ranges; DC A ≤ 2 A on the A jack" |
| Configuration | Range, coupling, probe and attenuation, sample rate, filters, REL, leads used |
| Permitted uses | Activities and quantities (e.g. "CB-3 reference DC voltage 9–12.6 V") |
| Evidence | Subtests and tables (S0-x), data files, manifest SHA-256 |
| Uncertainty basis | Manufacturer bound per range [MS]; distribution assumed (rectangular unless stated); comparison results; correlated vs independent terms |
| Limitations | e.g. "8-bit vertical resolution"; "noise ≈ x mV rms at full bandwidth" |
| Unverified capabilities | e.g. "PC export"; "5 V inputs"; "currents above 3 A" |
| Conditional restrictions | e.g. "use on 5 V nodes only after an input protection arrangement accepted by the owner"; "re-zero at the start of every session" |
| Validity | Conditions under which the record lapses (fuse or battery replaced, drop, firmware/software change, repair, specification period expired) |
| Not a calibration | "This record is a readiness record. It is not a traceable calibration." |
| Owner acceptance | Name, date (on the evidence record) |
```

## 10. Acceptance criteria and their basis

| Item | Criterion | Basis |
|---|---|---|
| Each instrument | A readiness record (§9.11) exists for each use an activity will rely on; specification verified for the actual variant; configuration, limitations and restrictions stated | ICP §12.4 CA-5; §12.8.4 |
| Supply | B1–B10 recorded (B10 when the ACS724 and OWON are ready); OVP presence and behaviour recorded; capacitance, energy and grounding recorded; restrictions stated | ICP §10.6 |
| ACS724 | Sensitivity and offset with uncertainty over a stated validated span in both directions; noise, drift and supply dependence recorded | ICP §12.8.4 |
| Logic analyser | Identity, acquisition, capability, threshold, loading, export, and an explicit 5 V decision input | ICP §12.8.4 |
| Accessories | Any genuinely necessary accessory identified (§9.10) | ICP §12.4 CA-5 |

The baseline sets no numerical acceptance threshold for an instrument. A result is **pass** when
the record is complete and the instrument behaves within its documented specification, or within
the combined bounds of a comparison. It is **fail** when it demonstrably does not. It is
**inconclusive** when the specification or the comparison cannot establish it. The owner decides
whether a characterized but imperfect instrument is fit for a stated use; that decision is the
readiness record's acceptance. No acceptance threshold is invented here (ICP §12.8.5).

## 11. Safe termination and as-left state

Supply output OFF, mains switch off, terminals verified discharged; loads allowed to cool before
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
