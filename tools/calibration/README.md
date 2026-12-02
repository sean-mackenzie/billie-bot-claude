# Calibration / override layer (groundwork)

This is architecture groundwork for EBR-00 Finding #3 (Option C+, task T07). It defines how
measured values reach the robot **without editing the approved CAD-to-ROS baseline files**.

> **Status: groundwork only.**
> - No ROS node, launch file or firmware reads these layers yet.
> - No calibration has been accepted.
> - The templates contain no measured values.
> - Runtime integration is a separate change that the owner must authorise.

## Precedence

```
temporary_override   >   accepted_calibration   >   nominal
(site-local, expires)    (measured, accepted,        (approved baseline value,
                          evidence, baseline tag)     single owner file)
```

| Layer | Where it lives | Committed? | Required provenance |
|---|---|---|---|
| `nominal` | The single **owner file and key** named in `parameter_registry.yaml`: `geometry.yaml` for CAD quantities, `base_driver.yaml` for configured quantities, or a documented code constant | Yes (protected by the baseline guard where applicable) | Decision record (D-3, D-9, …) |
| `accepted_calibration` | One accepted-calibration file per robot. Proposed location: `hardware/calibration/accepted_calibration.yaml` (not created, because no calibration is accepted yet) | Yes, through a reviewed PR | `procedure` (CAL-…), `measured_utc`, `evidence` reference, `accepted_by`, `accepted_utc`, `baseline_tag` |
| `temporary_override` | Outside the repository: `$BILLIEBOT_CALIBRATION_OVERRIDE`, or any `*.calibration-override.yaml` (gitignored) | **Never** | `reason`, `author`, `created_utc`, mandatory `expires_utc` |

**Rules enforced by `calibration_layers.py`:**

- Unknown parameters are errors.
- Units must match the registry.
- Values must be finite. Scalars must be positive. `vector3` angles must lie in [-π, π].
- Timestamps must be timezone-aware.
- An override must expire. Once expired, it is ignored and reported with a warning.
- An accepted calibration made against a different CAD-to-ROS baseline tag is **stale**. It
  must be re-verified and re-accepted.
- Illustrative templates are refused as real layers.
- A layer given in the wrong slot is refused.

Any error stops the resolution. Nothing is silently dropped.

## Parameter ownership (single-owner rule)

`parameter_registry.yaml` lists the calibration-capable parameters:

- wheel radius;
- wheel separation;
- encoder counts per wheel revolution;
- battery divider ratio;
- ADC reference voltage;
- IMU mounting orientation.

Each has exactly one nominal owner. Consumer copies must equal the nominal. One example is
`base_driver.yaml` `wheel_radius`/`wheel_separation`, which copy the `geometry.yaml` drive
geometry. `check-ownership` fails when a copy diverges, or when a second calibration owner
appears.

### Conflict with the existing in-file calibration slots

The CAD pipeline (`tools/onshape`, `generate.py`) already defines **calibration slots inside
`geometry.yaml`**:

- `drive_geometry.calibration`;
- per-frame `calibration` blocks;
- `precedence: [cad_nominal, approved_operational, calibration]`.

Its `effective_drive()` / merge step writes a calibrated value over the frame pose and into
`base_driver.yaml`.

`geometry.yaml` is a **Tier 1** protected file, and `base_driver.yaml` is Tier 2 (see
`tools/validation/`). Writing a calibration there would therefore be indistinguishable from an
unapproved geometry change, and the guard would (correctly) fail. For this reason:

- this layer is the calibration owner from now on;
- `check-ownership` requires the in-file slots to stay `null`;
- the pipeline code is **not** changed here.

**Owner decision (2026-12-01):** the in-file slots are **retained** and must remain empty
(`null`), which `check-ownership` enforces. They are not removed, and the protected
geometry files are not modified. This separate calibration layer is the intended approach;
its runtime integration is deferred.

## Commands

```bash
PY=tools/onshape/.venv/bin/python            # any Python with PyYAML
$PY tools/calibration/calibration_layers.py check-ownership
$PY tools/calibration/calibration_layers.py validate FILE [FILE ...]
$PY tools/calibration/calibration_layers.py resolve [--accepted FILE] [--override FILE]
$PY -m pytest -q -p no:cacheprovider tools/calibration/tests
```

## Deliberately not done (out of scope for groundwork)

- **No runtime integration.** `base_bridge` still reads `base_driver.yaml`, and the URDF
  still reads `geometry.yaml`. A future integration would resolve the layers at launch time
  and pass the effective values as parameter overrides. It would never rewrite the protected
  files.
- **No measured values.** Issue #44 reports measured battery-divider resistors (about
  46.73 kΩ / 9.94 kΩ). They become an accepted calibration only through the acceptance
  workflow, with the raw evidence attached.
- **The ADC reference is a code constant** (`5.0` in `base_bridge.py`). A calibration can
  take effect only after it becomes a parameter.
- **No new dependencies.** Plain PyYAML; no JSON-Schema library.
