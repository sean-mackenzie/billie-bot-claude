# billiebot_common

Common library of BillieBot V2 (SW §10.3). INC-1 provides the **configuration core** (SW §26;
issues #95 and #96). The node-status helper, record builder and forwarder, host monitor and time
utilities of §10.3 belong to later increments.

| Module (`billiebot_common.config`) | Content |
|---|---|
| `resolver` | Launch-time resolver: effective configuration, ROS overlays, Nav2 overlay, description arguments, identity. Command `resolve_config` |
| `calibration_layers` | Parameter registry, accepted-calibration and override layers (moved from `tools/calibration`, which keeps a compatible command) |
| `constraints` | Cross-parameter constraints of §26.4 and the generated navigation limits |
| `identity` | Canonical serialization, SHA-256 identities, `load_runtime_identity()` for nodes |
| `site`, `pqr` | Site configuration (with secrets kept apart) and physical-qualification-record status |
| `overrides` | Detection of override expiry during operation (no enforcement) |
| `launch_support` | `resolve_for_launch()` and `parameter_files()` for launch files |
| `strict_yaml`, `schema`, `schemas/` | YAML without duplicate keys or aliases; closed-mapping schemas with units |

The parameter registry is [`config/parameter_registry.yaml`](config/parameter_registry.yaml).
It is the parameter schema and the single source of nominal ownership. The SW §26.7 register is
descriptive and is never read.

## Configuration root

The resolver reads everything from one explicit **configuration root**, the repository checkout.
Pass it with `--config-root`, or set `BILLIEBOT_CONFIG_ROOT`. It never guesses. The development
container mounts only `billiebot_ws` at `/ws`. To make the root available, also mount the
checkout read-only at `/repo`; [`.devcontainer/devcontainer.json`](../../../.devcontainer/devcontainer.json)
does this and sets `BILLIEBOT_CONFIG_ROOT=/repo`. With plain `docker run`:

```bash
docker run --rm -v "$PWD:/repo:ro" -e BILLIEBOT_CONFIG_ROOT=/repo ... billiebot-dev:latest
```

## Use

```bash
ros2 run billiebot_common resolve_config --output-dir /tmp/bb-config [--site SITE.yaml] [--override X.calibration-override.yaml]
ros2 launch billiebot_common config_demo.launch.py   # resolves, then starts only the harmless config_probe node
```

- **Precedence:** `temporary_override > accepted_calibration > nominal`.
- **Output directory:** outputs go to `<output-dir>/effective/`, which is written atomically and is never inside the configuration root. The default directory is `$BILLIEBOT_RUNTIME_DIR`, then `$XDG_RUNTIME_DIR/billiebot/config`, then a per-user temporary directory.
- **Parameter order:** in a launch file, pass each node its nominal parameter file first, then `parameter_files(effective, node)`.

There are three failure classes, and they stay distinct:

| Situation | Effect |
|---|---|
| Any invalid input: unknown key, duplicate key or owner, wrong type, unit or range, non-finite value, stale or invalid calibration, ineligible or invalid override, violated constraint, invalid site configuration | **Resolution fails** (exit 2, `FLT-CFG`). Earlier outputs are removed and no dependent node starts |
| No accepted calibration for a parameter | The nominal value is used and marked as nominal. `identity.json` → `status.calibration_gates` lists the functions that must refuse to run (closed-loop non-zero motor commands, operational motion, battery state as calibrated, IMU fusion) |
| PQR absent, invalid or mismatched | Startup is not affected. `status.qualification` reports no operational authorization |

### Temporary overrides

- An override file is local and untracked: it lives outside the repository or is named `*.calibration-override.yaml`.
- Every entry is attributed and expiring.
- Safety timing, authorization conditions, envelopes, firmware-bound and engineering-authorized parameters can never be overridden.
- **Expired at launch:** the override is ignored with a warning, and the next layer is used.
- **Expired during operation:** `OverrideExpiryMonitor` detects it, and states whether a motion-relevant override expired. It changes no value. Enforcement (lease, mission abort; V2-CFG-012) belongs to the safety supervisor in a later increment.

### Site configuration

- The site file is given with `--site` or `$BILLIEBOT_SITE_CONFIG`. It may be tracked (OQ-04); see [`examples/site.example.yaml`](examples/site.example.yaml).
- Secrets go in `<site_id>.secrets.yaml` beside the site file. Git ignores that name; the sanitized template is [`examples/site.secrets.example.yaml`](examples/site.secrets.example.yaml).
- The resolver checks only the shape of the secrets file. Secrets never reach an output, log, identity or evidence.

### Not provided here

None of these files exists, and INC-1 creates none of them:
- an accepted-calibration file (`hardware/calibration/accepted_calibration.yaml`);
- a PQR (`hardware/calibration/physical_qualification.yaml`);
- the V2 safety-timing and envelope files (`billiebot_safety`, a later increment).

Their parameters are reported as *not established*, and the constraints that depend on them as
*not evaluated*. Range bounds marked provisional in the registry await owner review.

## Tests

`colcon test --packages-select billiebot_common`, with the workspace sourced and
`BILLIEBOT_CONFIG_ROOT` set (or the checkout mounted so that it is found from the source tree).
Every input is a synthetic fixture written to a temporary directory. These are E1 results and
establish no physical behaviour.
