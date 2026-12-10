# BillieBot V2 physical procedures

Reusable procedures for the physical activities of the approved
[Integration and Commissioning Plan](../design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md)
(ICP Revision 2, §12, §18.4). Prepared in PREP-A (ICP §21), corrected in PREP-A1B after the
owner's independent review, and accepted for use by the owner through PREP-A1B. The procedures
are at revision B.

**A procedure authorizes nothing.** Each session needs its own activity authorization record (AAR,
ICP §12.1), written by the owner as a comment on the governing issue. Preparation of a procedure
is not execution, a completed data sheet is not acceptance, and acceptance of an inspection or
readiness record is not qualification of any operating mode (SW §23.9). GitHub Issues remain the
only backlog. No result recorded here closes an issue.

## Index

| Procedure | Activity | Session | Configuration | Governing issues | Identifiers |
|---|---|---|---|---|---|
| [PROC-CA-1-pcb-harness-inspection](PROC-CA-1-pcb-harness-inspection.md) | CA-1 PCB, harness and bridge-module inspection | S-1 | PC-0 | #64 (supports #65) | VO-02, VO-03, VO-04, VO-08, VO-10; firmware README checks 1, 3, 4, 5 |
| [PROC-CA-2-distribution-inspection](PROC-CA-2-distribution-inspection.md) | CA-2 distribution inspection and component documentation | S-1 | PC-0 | #53, #67, #68 | VO-05, VO-14, VO-15; documentation parts of VO-13, VO-17, VO-18 |
| [PROC-CA-3-sensor-mounting-usb-inspection](PROC-CA-3-sensor-mounting-usb-inspection.md) | CA-3 sensor, mounting and USB inspection | S-1 | PC-0 | #70, #66 | Physical parts of VO-25, VO-27, VO-28, VO-11, VO-12 |
| [PROC-CA-5-instrument-readiness](PROC-CA-5-instrument-readiness.md) | CA-5 instrument and laboratory-supply readiness | S-0 | Bench, no robot | #65, #67, #68, #69 | ICP §10.6, §12.8, ICP-F04; L-5S |

CA-4 (DD-01 installation) is not prepared here: its procedure is finalized by the DD-01 design
record (ICP §12.4), which follows CA-1 and CA-2.

Supporting material:

- [`figures/pcb_reva_probe_map.svg`](figures/pcb_reva_probe_map.svg): PCB RevA connectors, socket
  pins and test points from the KiCad copper, including the **correct** J4 mapping.
- [`figures/imu_link_orientation.svg`](figures/imu_link_orientation.svg): the approved CAD
  `imu_link` axes relative to the robot.
- [`templates/`](templates/): blank CSV data sheets and the evidence-record template.
- [`tools/measurement/`](../../tools/measurement/README.md): offline analysis script (manifests,
  meter comparison, ACS724 fit, waveform and VCD metrics), standard library only.

## Sessions

| Session | Procedures | Configuration | Authorization | Prerequisites |
|---|---|---|---|---|
| **S-0** Instrument bench | CA-5, in independent subtests S0-A to S0-I | No robot, no battery; the supply drives only rated resistive test loads | One AAR per sitting on #65, listing the subtests and loads it covers | Instrument software installed by the owner, not by Claude Code; loads and leads of CA-5 §9.10 available for the subtests chosen |
| **S-1** Open robot, unpowered | CA-1, CA-2, CA-3 | PC-0 throughout | One AAR on #64 from the [common S-1 template](#common-s-1-activity-authorization-record-template), naming all three procedures (or the same template per procedure on #64, #53 and #70, other rows struck) | PC-0 established by the shared steps below; the readiness subtests the S-1 measurements rely on (below) |

**S-1 does not wait for the whole of CA-5.** CA-5 is modular. An S-1 measurement may rely on an
instrument only once that instrument's readiness record covers the use. For S-1 that is a small,
unpowered set:

| S-1 use | Readiness subtest required first | Supply energized? |
|---|---|---|
| Continuity and resistance with the AstroAI | S0-A (AstroAI identity and specification), S0-C1 (leads, zero, continuity threshold, ohmmeter open-circuit voltage) | No |
| IN1–IN4 to ground resistance with the UT61E+ | S0-A (UT61E+), S0-C1, S0-C2 (resistance comparison) | No |
| Discharge check (DC voltage, PROC-CA-1 §6.1) | S0-A (the meter's DC voltage specification) and the functional check written in §6.1 | No |
| Lengths, photographs | None | No |

These subtests can open S-1 under the S-1 AAR, or run as an S-0 sitting of their own. The supply,
the oscilloscope, the logic analyser and the current sensors are not used in S-1.

**Steps shared by CA-1, CA-2 and CA-3 in S-1** (performed once, recorded once, referenced by
all three):

| Shared step | Where it is written | Used by |
|---|---|---|
| PC-0 establishment, energy sources, discharge verification and as-found photographs | CA-1 §6.1 | All three |
| Classification rules for resistance readings (C, O, N) and the mapping rule | CA-1 §5.5 | CA-1, CA-2 |
| Unplugging the Jetson DC plug, the GeeekPi plug and the Nano USB cables (ground-path isolation; localization) | CA-2 §5.1 | CA-2, CA-1 §5.5 |
| Jetson USB port map recorded **before** any USB cable is unplugged | CA-3 §6.4 | CA-2 (ground-path isolation), CA-3 |
| H-J5 continuity (J5 ↔ `#3.11A`/`#3.12A`) | CA-1 §6.6 | CA-2 B-05 |
| Re-mating, as-left verification and final photographs | CA-1 §6.13, CA-2 §6.10, CA-3 §6.8 | All three |

Suggested S-1 order (to minimize handling): CA-1 §6.1 (PC-0) → CA-3 §6.4 (USB map, before
anything is unplugged) → CA-1 → CA-2 → the rest of CA-3 → as-left verification of all three.

**Inputs prepared for owner decisions (not authorized here):**

- **H-1** (VO-14, VO-15 conclusions; any replacement need): CA-2 §7 component suitability
  worksheet and the L-4a / L-4b / L-5 conclusions.
- **DD-01 design record, preliminary suitability (stage 1, ICP §10.4)**: CA-1 VO-10 module
  findings and input resistances; CA-2 VO-13 motor documentation; CA-2 component ratings; CA-1
  probe-access worksheet; CA-5 ACS724 and supply readiness records.

## Common S-1 activity authorization record template

Copy into a comment on #64 (or on #53 or #70 if one procedure is authorized alone). The owner
completes the bracketed fields and strikes what is not authorized; everything else is supplied by
the procedures (ICP §12.1).

```markdown
**Activity authorization record — session S-1 (CA-1, CA-2, CA-3)**

| Field | Content |
|---|---|
| Activity and procedures | Session S-1: CA-1 docs/procedures/PROC-CA-1-pcb-harness-inspection.md; CA-2 docs/procedures/PROC-CA-2-distribution-inspection.md; CA-3 docs/procedures/PROC-CA-3-sensor-mounting-usb-inspection.md; revision B at commit [sha]. [Strike any procedure not authorized] |
| Hardware and software configuration | PC-0 throughout. Robot as built; PCB RevA; harnesses H-J1–H-J6 as installed; distribution as built (HW §6.3, Figure E1); firmware identity: not established; no software; calibration: none in force; PQR: none |
| Devices and commands | None. No device is powered, enumerated or commanded |
| Preconditions | No ladder row gates PC-0 inspection. PC-0 established, energy sources addressed and discharge verified per PROC-CA-1 §6.1 before any contact (shared step). CA-3 §6.4 USB port map recorded before any USB cable is unplugged. Instrument readiness records [refs]: AstroAI and UT61E+, S0-A (resistance and DC voltage specifications), S0-C1, S0-C2 |
| Operating limits | No energization of any kind; no battery; no laboratory supply; no powered USB host connected to either Nano; wheels not turned during measurements |
| Permitted handling | Opening the robot for access; covers removed: [list or "none"]. Each [yes/no]: (a) unmating and re-mating H-J3, H-J4, H-J6 at the PCB end (CA-1); (b) unmating and re-mating H-J5 at the PCB J5, for localization only (CA-1, CA-2); (c) unplugging and re-plugging the Jetson DC plug and the GeeekPi plug (CA-2; CA-1 localization); (d) unplugging and re-plugging both Nano USB cables at the Jetson, after the port map (CA-2; CA-1 localization); (e) opening the fuse-holder cap, removing the fuse to read it and re-inserting the same fuse in the same orientation (CA-2); (f) operating the master switch ON and back OFF in PC-0 (CA-2); (g) applying removable cable labels (CA-3) |
| Physical restrictions | No rework, re-tightening, re-termination, replacement, jumper change or permanent labelling; no disassembly beyond the listed covers; no weighing that needs removal; no CAD change |
| Decision rules | Continuity C rule (OD-PREP-01) and discharge criterion (OD-PREP-02) as written. O and N rules of PROC-CA-1 §5.5 [PE]: [accepted as written / changed: …] |
| Validity | [date / session S-1]; ends on completion, on any abort, or on any configuration change |
| Owner approval | [name, date] |
| Evidence required | Data sheets, photo logs and the raw-data manifest SHA-256 of each authorized procedure; one evidence record per procedure (ICP §18.3) |
```

S-0 uses the per-sitting template of PROC-CA-5 §5.5.

## Status vocabulary used in the data sheets

Each value carries one tag. A value never changes category without new evidence.

| Tag | Meaning |
|---|---|
| **[AD]** As-designed | From the approved designs, the KiCad source or CAD |
| **[OR]** Owner-reported as-built | Described by the owner; not measured |
| **[MS]** Manufacturer specification | From a manufacturer document cited by title, revision and page; applies only under its stated conditions |
| **[EXP]** Expected | What the procedure predicts, with its basis |
| **[ACT]** Actual | Observed or measured in this session |
| **[PE]** Provisional estimate | Derived by analysis or proposed method; needs owner acceptance before use |
| **[AE]** Accepted evidence | An owner-accepted record (ICP §18.3) |

Dispositions are **pass**, **fail** or **inconclusive**, recorded per identifier (ICP §12.3). A
fail or an abort ends the authorization; the finding goes on the governing issue, and the owner
decides the corrective route. No procedure here invents a requirement or threshold. Where a
decision rule is needed and the baseline gives none, the procedure states a **[PE]** rule with
its basis for the owner to accept, reject or change in the AAR.

## Completing a data sheet

1. Before the session, copy the procedure's data tables, or the matching CSV in
   [`templates/`](templates/), into the session's raw-data directory (below). Do not fill in the
   copy in the repository.
2. Fill the header block of each sheet: session ID, date (UTC), operator, AAR reference,
   procedure revision, robot configuration (PC-n), and the identity (model and serial number) and
   range of every instrument used.
3. Record what is observed, not what is expected. Use the units in the column heading. Write
   `n/a` with a reason for a step that does not apply, `not accessible` where a point cannot be
   reached within the AAR, and `—` only for an intentionally empty cell.
4. Write down meter readings as displayed, with every digit and the range. Corrections (lead
   resistance, REL) go in their own column, never into the raw reading.
5. Photograph as the photo list requires. Name each file `<session>_<procedure>_P<nn>_<subject>.jpg`
   (for example `S1_CA-1_P07_J4_harness_side.jpg`) and log it in `photo_log.csv`.
6. Strike through and initial any correction; never erase. A wrong entry stays legible.
7. Assign the disposition per identifier at the end of the procedure, with its basis. Leave
   anything not established marked **inconclusive**; never assume it.

## Evidence workflow (ICP §18.3, §18.4)

| Item | Location | Who |
|---|---|---|
| Procedures (this directory) | `docs/procedures/PROC-<activity>-<short-name>.md` | Prepared by Claude Code; accepted by the owner by pull request |
| Raw data: completed sheets, photographs, instrument exports, captures | Owner-held store **outside the repository**, one directory per session, e.g. `<store>/2027-01-15_S-1/` | Owner |
| Manifest of the raw data | `MANIFEST.sha256` in the session directory, made with `python3 tools/measurement/measurement_analysis.py manifest <dir>` | Owner (or Claude Code if the session's authorization says so) |
| Evidence record | `docs/engineering_records/evidence/<YYYY-MM-DD>_<activity>_<short-name>.md`, from [`templates/evidence_record_template.md`](templates/evidence_record_template.md); cites the manifest's SHA-256 | Drafted from the data; accepted by the owner by pull request |
| Link from the issue | "Completion evidence" section of each governing issue | Owner |

The directory `docs/engineering_records/evidence/` is created by the first evidence pull request,
not here. No evidence is committed in PREP-A. Photographs and raw files stay outside the
repository, and the record cites them through the manifest hash. If a record supports several
issues, the issues link to the one record; they do not copy it.

Workflow after a session: owner completes the session → manifest → evidence record drafted
(dispositions proposed with their basis) → independent review → owner acceptance and merge → owner
links the record from the issues and updates their status (ICP §18.1, §18.5).
