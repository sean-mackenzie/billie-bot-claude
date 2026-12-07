# Differential-drive reconciliation (groundwork)

EBR-00 Finding #10, Option C (task T09). These are isolated math utilities and tests that
make the diff-drive constraints depend on the approved parameters.

> **Not integrated.** No ROS node or firmware imports `diff_drive.py`. No motion limit
> changed. OD-05 is **not** approved by this work. The Integration Plan is not revised.

```bash
python3 tools/kinematics/diff_drive.py                       # regenerate the table below
python3 -m pytest -q -p no:cacheprovider tools/kinematics/tests
```

The utilities reproduce the existing code exactly. Drift tests fail if any source changes:

- host: `base_bridge.py` inverse kinematics; `rad_s_to_counts_per_loop` with
  `pid_rate_hz` and `int(round())`;
- firmware: RevB `PID_INTERVAL = 1000 / PID_RATE` (integer division) and
  `nextPID += PID_INTERVAL`;
- parameters: `base_driver.yaml`.

## Reconciliation: Rev2 §8.13 (b = 0.298 m) vs. approved CAD geometry (b = 0.310 m)

r = 0.034 m, 2000 counts/rev (the bench hint is about 1970; this is a calibration item,
CAL-ENC-01).

| quantity                                   | Rev2 §8.13 (b=0.298) | approved CAD (b=0.310) |
|--------------------------------------------|----------------------|------------------------|
| wheel separation b [m]                     | 0.298                | 0.310                  |
| firmware frame period / rate               | 33 ms / 30.303 Hz    | 33 ms / 30.303 Hz      |
| host pid_rate_hz (base_driver.yaml)        | 30.0 Hz              | 30.0 Hz                |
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
   The value 0.298 is still active in two places:
   - `base_bridge.py` `declare_parameter('wheel_separation', 0.298)`. This is the default
     used only when no parameter file is loaded. `base.launch.py` loads `base_driver.yaml`
     (0.31), so normal launches are unaffected.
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
   30.303 Hz. The host converts with `pid_rate_hz` = 30.0 Hz. So every host-commanded wheel
   speed is realized **1.01 % fast**. A 0.15 m/s wheel command is sent as **47 cpl**
   (exact: 46.34), which realizes 0.1521 m/s. The Rev2 figure "≤ 46 cpl" is therefore not
   what the current host sends. The consistency test (WP-06/08) must use the host's actual
   conversion, or `pid_rate_hz` must equal the firmware rate. This is an owner decision; no
   parameter was changed.
4. **Production worst wheel.** Nav2's 0.3 m/s + 1.0 rad/s gives a worst wheel of
   **0.455 m/s**, sent as 142 cpl. That exceeds the 126 rpm no-load motor capability
   (0.4486 m/s) by about 1.4 %, before any load. It is still ≤ the production `MAX_CPL` of
   150 (0.4855 m/s). This is an input to the F-51 Phase 4 review.
5. **Quantization.** 1 cpl = 3.237 mm/s at the rim. Commands below 0.5 cpl
   (about 1.6 mm/s) round to zero.

Unchanged and still valid: the harness ceilings expressed in cpl (15 / 46 / `MAX_CPL` 50 /
150). They do not depend on b.
