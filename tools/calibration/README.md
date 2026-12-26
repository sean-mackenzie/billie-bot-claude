# Calibration / override layer

This began as architecture groundwork for EBR-00 Finding #3 (Option C+, task T07). It defines
how measured values reach the robot **without editing the approved CAD-to-ROS baseline files**.

> **INC-1 (issues #95, #96): the library and the registry moved into the ROS package
> `billiebot_common`, which is now their single source:**
> - library: `billiebot_ws/src/billiebot_common/billiebot_common/config/calibration_layers.py`
> - registry (parameter schema): `billiebot_ws/src/billiebot_common/config/parameter_registry.yaml`
> - launch-time resolver: `ros2 run billiebot_common resolve_config` (see that package's README)
>
> This directory keeps the original command (`calibration_layers.py`, now a thin wrapper), its
> tests and the illustrative templates.
>
> **Compatibility mechanism.** The wrapper puts `billiebot_ws/src/billiebot_common` on
> `sys.path`, re-exports the library (`from billiebot_common.config.calibration_layers import *`)
> and runs its command with this checkout as the root. The original commands, import name and
> tests work unchanged from a checkout, without ROS. There is no second copy of the registry.
>
> **Historical references.** Approved design documents and frozen AS-IMPLEMENTED evidence that
> cite `tools/calibration/parameter_registry.yaml` describe the repository at their inspection
> baseline. The authoritative registry is now the `billiebot_common` file above (owner decision
> OD-INC1-03; the documents are not revised for the move).
>
> The wrapper's `resolve` command prints effective values for inspection only. Launch-time
> resolution, with the Git tracking check of override files, is `resolve_config`.
>
> - No calibration has been accepted.
> - The templates contain no measured values.
> - No protected launch file uses the resolver yet; `motor_nano_driver` and `sensor_nano_driver` do (INC-3).

## Precedence

```
temporary_override   >   accepted_calibration   >   nominal
(site-local, expires)    (measured, accepted,        (approved baseline value,
                          evidence, baseline tag)     single owner file)
```

| Layer | Where it lives | Committed? | Required provenance |
|---|---|---|---|
| `nominal` | The single **owner** named in the registry: `geometry.yaml` for CAD quantities, registry values for N, the sign defaults (OD-INC3-01) and the battery constants (Sensor Nano path), firmware source for firmware-bound constants, V2 parameter files and the site configuration | Yes (protected by the baseline guard where applicable) | Decision record (D-3, D-9, …) |
| `accepted_calibration` | One accepted-calibration file per robot. Proposed location: `hardware/calibration/accepted_calibration.yaml` (not created, because no calibration is accepted yet) | Yes, through a reviewed PR | `procedure` (CAL-…), `measured_utc`, `evidence` reference, `accepted_by`, `accepted_utc`, `baseline_tag` |
| `temporary_override` | Outside the repository: `$BILLIEBOT_CALIBRATION_OVERRIDE`, or any `*.calibration-override.yaml` (gitignored) | **Never** | `reason`, `author`, `created_utc`, mandatory `expires_utc` |

**Rules enforced by `calibration_layers.py`** (INC-1 adds: unknown record fields, plausible ranges,
override eligibility, duplicate YAML keys):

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

The registry lists every parameter the resolver handles. The calibration-capable ones are:

- wheel radius and wheel separation;
- encoder counts per wheel revolution;
- motor and encoder signs (accepted only with the VO-06 record; never overridable);
- battery divider ratio and ADC reference voltage;
- IMU mounting orientation, and the thermal and camera boresights.

Each parameter has exactly one nominal owner. Consumer copies must equal the nominal. One example
is `base_driver.yaml` `wheel_radius`/`wheel_separation`, which copy the `geometry.yaml` drive
geometry. `check-ownership` fails when a copy diverges, or when a second calibration owner
appears.

The **battery constants** are owned by the Sensor Nano battery path and its future
`battery_monitor` (IG-025). Their nominal values (k = 6.0, V<sub>ref</sub> = 5.0 V) are held in the
registry. The bench copies in `sensor_bench.yaml` are listed as *legacy copies, not authoritative*:
they are reported as a warning if they diverge, and they are never used as a source. The two Motor
Nano copies were removed with the retired `base_bridge` (INC-3, V2-MOB-018).

**N and the four signs** are registry-held nominals since INC-3 (owner decision OD-INC3-01): N = 2000
is a historical V1 value, and the signs `[1, 1]` are explicitly unverified defaults in left/right
order. Neither is a V2 observation. `base_driver.yaml` keeps only the six protected fields.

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

## Still not done

- **One operational consumer.** Since INC-3 `motor_nano_driver` takes N, r, b, the signs, the firmware
  constants and the limits from the resolved snapshot (`billiebot_base/README.md`). The URDF still
  reads `geometry.yaml`; other nodes follow in later increments. The resolver never rewrites the
  protected files.
- **No measured values.** Issue #44 reports measured battery-divider resistors (about
  46.73 kΩ / 9.94 kΩ). They become an accepted calibration only through the acceptance
  workflow, with the raw evidence attached.
- **No new dependencies.** Plain PyYAML; no JSON-Schema library.
