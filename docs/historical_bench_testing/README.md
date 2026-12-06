# Historical bench testing records

These historical bench testing records are retained as engineering evidence and may inform
BillieBot V2 implementation, calibration, characterization and verification.

They were produced using earlier hardware, firmware, software and test configurations that may not
represent the integrated BillieBot V2 system.

The records do not establish that the corresponding V2 capabilities have been implemented, verified
or qualified.

Historical test procedures are not authorized V2 commissioning procedures. Current engineering
requirements and verification obligations are defined in the approved V2 engineering designs
([Hardware and Electrical Design](../design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md),
[System and Software Design](../design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md)) and tracked in
[GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues).

This directory is an evidence collection, not a ROS package, an implementation design or a
commissioning package. The records were moved here unchanged from `docs/md/` in EBR Prompt 5; path
references inside them (for example to `docs/md/...` or to documents since removed) are original
text and refer to the repository at commit
[`30073c4`](https://github.com/sean-mackenzie/billie-bot-claude/tree/30073c499be9de9e97968353f82c0afc49ae8648).
How the V2 design uses these results is stated in SW §32.5 and HW §21.

## Records

| Record | Content |
|---|---|
| [BillieBot_Sensor_Bench_Test_Results.md](BillieBot_Sensor_Bench_Test_Results.md) | Results report: OAK-D Lite, MLX90640, XVF3800 |
| [BILLIEBOT_SENSOR_BENCH_TEST_PLAN.md](BILLIEBOT_SENSOR_BENCH_TEST_PLAN.md) | Plan and acceptance criteria for the sensor campaign (context for the results) |
| [BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md](BILLIEBOT_IMU_BATTERY_BENCH_TEST_PLAN.md) | Plan for the BNO055/BMP280 IMU and Sensor Nano battery-sense bench tests (UT-IMU, UT-BAT) |
| [MOTOR_DRIVE_BENCH_OBSERVATIONS_2026-08-25.md](MOTOR_DRIVE_BENCH_OBSERVATIONS_2026-08-25.md) | Verbatim excerpt of the 2026-08-25 motor and encoder bench observations |

## Campaign provenance

Only what the records establish is stated. "Not established" means the records do not say.

| Campaign | Date | Hardware and set-up | Firmware / software identity | Calibration state | Results (as recorded) | Known limitations | V2 work |
|---|---|---|---|---|---|---|---|
| OAK-D Lite (UT-OAK-01, UT-OAK-02, DT-OAK-01) | Report committed 2026-08-14 | Bench; host not stated in the report | Plan reviewed against `main` at `1df1f79` (2026-08-01); software commit of the runs and detector model identity **not established** | Not stated in the report | UT-OAK-01 pass (RGB ≈ 4.97 Hz); UT-OAK-02 qualified pass, flat target at 1.492 m (the required 2.00 m was not used); DT-OAK-01 smoke test only | No precision/recall, range envelope or performance on Billie in the home | #77, #80 |
| MLX90640 (UT-THM-01, UT-THM-02, DT-THM-01) | Report committed 2026-08-14 | Bench; host not stated in the report | Not established | Reference uncertainty 1.5 °C (UT-THM-02) | UT-THM-01 pass (3.932 Hz); UT-THM-02 characterization pass; **DT-THM-01 failed** (≈ 7.84 % empty-baseline false positives; a black kettle, not Billie, was the positive target) | Existing blob algorithm only; says nothing about the V2 relative-contrast method or dog contrast | #78, #81 |
| XVF3800 (UT-AUD-01, DT-AUD-01, DT-AUD-02) | Report committed 2026-08-14 | Bench; host not stated in the report | YAMNet named; model file identity **not established** | Gain not characterized | **UT-AUD-01 failed** (clipping in speech and impulse recordings); DT-AUD-01 smoke test only; DT-AUD-02 deferred | No clipping-free gain, no episode performance | #79, #81 |
| Pi Camera 3 NoIR (UT-NIR-01/02) | — | — | — | — | Not evaluated | NoIR is excluded from V2 (HF-17) | — |
| IMU and battery sense (UT-IMU, UT-BAT) | Plan 2026-08-14; UT-BAT-02B executed 2026-08-14; UT-BAT-01 2026-08 | Sensor Nano on the bench host (SW §15.2) | Not established | Divider resistances measured; no accepted calibration | UT-BAT-01: five owner-reported points, **no formal verdict recovered**; UT-BAT-02: pass reported by the owner (SAFE propagation); **UT-BAT-02B failed** (recorded in the IMU/battery plan §18.3); UT-IMU results not recovered | Bench-host result directories not recovered (EBR-00 MI-09); see the battery notes below | #43, #44, #69, #70 |
| Motor drive and encoders | 2026-08-25 | Motor Nano with the previous J4 harness | Firmware `d3224f0` | None | Direction and encoder observations only ([excerpt](MOTOR_DRIVE_BENCH_OBSERVATIONS_2026-08-25.md)) | Does not qualify the corrected harness or the installed firmware | #45, #52 |

## Battery evidence — binding distinctions (HW §12.3, SW §15.2)

- Divider ratio **k = 5.7012**, from measured resistances (R1 ≈ 46.73 kΩ, R2 ≈ 9.94 kΩ).
- Directly measured historical Nano rail **4.650 V**.
- **4.573 V** is an *inferred* effective ADC conversion reference, not a measured supply voltage or
  a supply bound.
- Historical UT-BAT-01 error, owner-reported: mean **+0.187 V (+1.71 %)**, RMSE ≈ 0.188 V, maximum
  0.223 V. No formal UT-BAT-01 verdict was recovered, and the points do not meet all of the plan's
  provisional criteria.
- The ≈ **+15.1 %** figure is a *hypothetical* bias that the nominal configuration constants would
  produce; it is not a measured accuracy or a divider error.
- **UT-BAT-02** (owner-reported pass) tested propagation of a low reading to the V1 `SAFE` mode only;
  it is not accuracy evidence. **UT-BAT-02B failed:** the exact software threshold boundary
  (10.5000 V injected, no hardware) on the existing mission controller. Neither implies that
  UT-BAT-01 passed.
- Characterization of the reference on the Jetson port and acceptance of a calibration (VO-23), and
  partial-power behaviour (VO-24), are outstanding (#69).

## Motor and encoder evidence — binding distinctions

- The J4 harness is not verified: historical direction and encoder results (firmware `d3224f0`,
  previous J4 harness) do not qualify the corrected harness; VO-06 is outstanding (#52, #64).
- The historical 2,000 counts per wheel revolution is unverified for V2 (VO-07, #52); the ≈ 1970-count
  reading of 2026-08-25 is a hint, not a measurement.
- The installed Motor Nano firmware identity is not established (VO-01, #45).

## Model identities

No record here establishes the identity of a detector or classifier model file used in a historical
run. Model identity is a V2 requirement (#77, #79), not a historical fact.

## Not retained here

Plans and analyses that only prescribed the superseded V1 architecture were removed from the
repository in EBR Prompt 5 (see the [EBR closeout record](../engineering_records/BILLIEBOT_V2_EBR_CLOSEOUT.md)).
They remain in Git history.
