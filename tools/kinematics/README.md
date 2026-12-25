# Differential-drive reconciliation (groundwork)

EBR-00 Finding #10, Option C (task T09). An analysis table that shows how the diff-drive constraints
depend on the approved parameters.

> Since INC-3 (issue #72) `diff_drive.py` is a thin adapter: the arithmetic is the production library
> `billiebot_ws/src/billiebot_base/billiebot_base/diff_drive.py`, which `motor_nano_driver` uses. This
> directory adds only the historical host conversion and the table. It sets no limit.

```bash
python3 tools/kinematics/diff_drive.py                       # regenerate the table below
python3 -m pytest -q -p no:cacheprovider tools/kinematics/tests
```

"Host" in the table is the **retired** `base_bridge.py`: it converted with `pid_rate_hz` = 30.0 and
`int(round())`. The production driver converts with the firmware's own frame period, 33 ms. Drift tests
fail if the RevB timing (`PID_INTERVAL = 1000 / PID_RATE`, `nextPID += PID_INTERVAL`) or the nominal r, b or
N changes.

## Reconciliation: Rev2 §8.13 (b = 0.298 m) vs. approved CAD geometry (b = 0.310 m)

r = 0.034 m, 2000 counts/rev (the bench hint is about 1970; this is a calibration item,
CAL-ENC-01).

| quantity                                   | Rev2 §8.13 (b=0.298) | approved CAD (b=0.310) |
|--------------------------------------------|----------------------|------------------------|
| wheel separation b [m]                     | 0.298                | 0.310                  |
| firmware frame period / rate               | 33 ms / 30.303 Hz    | 33 ms / 30.303 Hz      |
| host pid_rate_hz (historical)              | 30.0 Hz              | 30.0 Hz                |
| host speed bias (fw rate / host rate)      | +1.01 %              | +1.01 %                |
| 1 cpl = rim speed                          | 3.237 mm/s           | 3.237 mm/s             |
| cpl per m/s (exact, fw rate)               | 308.95               | 308.95                 |
| pure rotation 1.0 rad/s: wheel speed       | 0.1490 m/s           | 0.1550 m/s             |
| max in-place yaw rate at 0.15 m/s/wheel    | 1.0067 rad/s         | 0.9677 rad/s           |
| Q-30 scaling of (0, 1.0) at 0.15 m/s/wheel | x1.0000              | x0.9677                |
| wheel 0.15 m/s: exact cpl / host sends     | 46.34 / 47           | 46.34 / 47             |
|   -> realized rim speed of host cpl        | 0.1521 m/s           | 0.1521 m/s             |
| Nav2 0.3 m/s + 1.0 rad/s: worst wheel      | 0.4490 m/s           | 0.4550 m/s             |
|   -> exact cpl / host sends                | 138.72 / 140         | 140.57 / 142           |
| motor no-load 126 rpm rim speed            | 0.4486 m/s           | 0.4486 m/s             |
| MAX_CPL 50 / 150 rim speed                 | 0.1618 / 0.4855 m/s  | 0.1618 / 0.4855 m/s    |
| harness 15 / 46 cpl rim speed              | 0.0486 / 0.1489 m/s  | 0.0486 / 0.1489 m/s    |

## Findings

1. **0.298 is superseded.** The approved operational geometry is b = 0.310 m (PR #58; D-3).
   The fallback 0.298 of `base_bridge.py` was removed with it in INC-3; the driver has no default
   geometry. The value remains in:
   - Rev2 §8.13 and the V1 docs (MEASURE_ME, BRINGUP_LADDER_ANALYSIS, MBSE). These documents were
     removed from the active repository in EBR Prompt 5 and are historical references at commit
     `30073c4`.

   The test fixtures that use 0.298 model the legacy baseline **on purpose**. They are
   correct and were left unchanged.
2. **In-place rotation.** At b = 0.310, a 1.0 rad/s in-place turn needs 0.155 m/s per wheel,
   which is above the proposed 0.15 m/s commissioning wheel ceiling (Q-30). With the proposed
   combined scaling, the largest commissioning yaw rate becomes **0.9677 rad/s**. The Rev2
   statement "|ω| ≤ 1.0 rad/s" is only reachable at b ≤ 0.300 m.
3. **Host vs. firmware frame rate.** The firmware PID frame is 33 ms, so it runs at
   30.303 Hz. The retired host converted with `pid_rate_hz` = 30.0 Hz, so every wheel speed it
   commanded was realized **1.01 % fast**. A 0.15 m/s wheel command was sent as **47 cpl**
   (exact: 46.34), which realizes 0.1521 m/s. The Rev2 figure "≤ 46 cpl" is therefore not
   what that host sent. `motor_nano_driver` uses the firmware frame period (AN-02) and sends 46.
4. **Production worst wheel.** Nav2's 0.3 m/s + 1.0 rad/s gives a worst wheel of
   **0.455 m/s**, sent as 142 cpl. That exceeds the 126 rpm no-load motor capability
   (0.4486 m/s) by about 1.4 %, before any load. It is still ≤ the production `MAX_CPL` of
   150 (0.4855 m/s). This is an input to the F-51 Phase 4 review.
5. **Quantization.** 1 cpl = 3.237 mm/s at the rim. Commands below 0.5 cpl
   (about 1.6 mm/s) round to zero.

Unchanged and still valid: the harness ceilings expressed in cpl (15 / 46 / `MAX_CPL` 50 /
150). They do not depend on b.
