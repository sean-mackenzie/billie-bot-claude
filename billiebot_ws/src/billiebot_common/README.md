# billiebot_common

Common library of BillieBot V2 (SW §10.3). INC-1 provides the **configuration core** (SW §26;
issues #95 and #96). INC-2 adds **runtime identity** (SW §30.5; IF-ROS-26; issue #98): the build
stamp, start-up identity collection and the identity-publication portion of `host_monitor`. The
node-status helper, record builder and forwarder, the rest of the host monitor and the time
utilities of §10.3 belong to later increments.

| Module (`billiebot_common.config`) | Content |
|---|---|
| `resolver` | Launch-time resolver: effective configuration, ROS overlays, Nav2 overlay, description arguments, identity. Command `resolve_config` |
| `calibration_layers` | Parameter registry, accepted-calibration and override layers (moved from `tools/calibration`, which keeps a compatible command) |
| `constraints` | Cross-parameter constraints of §26.4 and the generated navigation limits |
| `identity` | Canonical serialization, SHA-256 identities, `load_runtime_identity()` for nodes |
| `site`, `pqr` | Site configuration (with secrets kept apart) and record-level physical-qualification status |
| `local_files` | Checks that overrides and secrets files are local: ignored and neither tracked nor staged in Git |
| `overrides` | Detection of override expiry during operation (no enforcement) |
| `launch_support` | `resolve_for_launch()` and `parameter_files()` for launch files |
| `strict_yaml`, `schema`, `schemas/` | YAML without duplicate keys or aliases; closed-mapping schemas with units |

`billiebot_common.commissioning` is the authorization of commissioning sessions (below).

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

### Inputs: one contract for the command and the launch helper

`resolve_config` and `launch_support.resolve_for_launch()` (and so every launch file using it)
select their inputs through the same function, `resolver.select_inputs()`. The launch arguments
have the option names; an empty launch argument means "not given".

| Input | Option / launch argument | Environment default | Otherwise |
|---|---|---|---|
| Configuration root | `--config-root` / `config_root` | `BILLIEBOT_CONFIG_ROOT` | Error |
| Output directory | `--output-dir` / `output_dir` | `BILLIEBOT_RUNTIME_DIR` | `$XDG_RUNTIME_DIR/billiebot/config`, else a per-user temporary directory |
| Host role | `--host-role` / `host_role` | `BILLIEBOT_HOST_ROLE` | `development` |
| Accepted calibration | `--accepted` / `accepted` | — | `hardware/calibration/accepted_calibration.yaml` if present |
| Temporary override | `--override` / `override` | `BILLIEBOT_CALIBRATION_OVERRIDE` | None |
| Site configuration | `--site` / `site` | `BILLIEBOT_SITE_CONFIG` | None |
| PQR | `--pqr` / `pqr` | — | `hardware/calibration/physical_qualification.yaml` if present |
| Firmware identity | `--firmware-identity` / `firmware_identity` | — | Not established |

- An explicit value wins over the environment default.
- The value `none` states that an optional input is absent, even when an environment default or a default file exists.
- The firmware identity is the deployment record of the flashed firmware ([`schemas/firmware_identity.schema.yaml`](billiebot_common/config/schemas/firmware_identity.schema.yaml)): `motor_nano` and `sensor_nano`, each `{source_commit, build}` or null. A missing or invalid file fails resolution.

- **Precedence:** `temporary_override > accepted_calibration > nominal`.
- **Output directory:** outputs go to `<output-dir>/effective/`, which is written atomically and is never inside the configuration root. It carries a marker file, `.billiebot-generated`. On a failure only a marked `effective/` directory is removed, never one inside the configuration root or one holding an input.
- **Parameter order:** in a launch file, pass each node its nominal parameter file first, then `parameter_files(effective, node)`.

There are three failure classes, and they stay distinct:

| Situation | Effect |
|---|---|
| Any invalid input: unknown key, duplicate key or owner, wrong type, unit or range, non-finite value, stale or invalid calibration, ineligible, invalid or tracked override, tracked secrets file, violated constraint, invalid site configuration, missing or invalid firmware identity, unknown host role | **Resolution fails** (exit 2, `FLT-CFG`), including failures found before resolution starts. Earlier outputs are removed and no dependent node starts |
| No accepted calibration for a parameter | The nominal value is used and marked as nominal. `identity.json` → `status.calibration_gates` lists the functions that must refuse to run (closed-loop non-zero motor commands, operational motion, battery state as calibrated, IMU fusion) |
| PQR absent, invalid, mismatched or incomplete | Startup is not affected. `status.qualification` reports no record-level qualification |

### Configuration identity

| Identity | Meaning | Use |
|---|---|---|
| `shared_sha256` | Everything both hosts must agree on, including the **effective** values after active overrides. Every registry parameter is robot-wide: an override on one host only changes its shared identity | Cross-host compatibility (V2-CFG-004): equal on the Jetson and the Pi, or incompatible |
| `host_sha256` | Host role, the host's site section, provenance of the local override layer | Reported; legitimate differences |
| `motion_relevant_sha256` | Motion-relevant values **before** overrides; the PQR is not an input | Named by the PQR (C6). An override the PQR permits keeps the match; any other breaks it |
| `configuration_sha256` | Combines shared and host | What one host loaded |

Equal overrides on both hosts give equal shared identities. The runtime comparison between the
hosts belongs to the supervisor and host monitor in later increments.

### Physical qualification record (record level only)

`status.qualification` keeps five things apart: the modes the owner **declared**
(`declared_modes`), the record's **validity** (schema, versioning, internal consistency: a claim
of satisfaction needs its evidence), its **applicability** (firmware, motion-relevant
configuration, accepted-calibration record identity), each **prerequisite** that applies to the
mode (`prerequisites`, `modes.<mode>.unmet`) and, not decided here, the supervisor's
**authorization** (all conditions of SW §23.4).

- `manual_authorized` / `mission_authorized` are true only when the record is valid, declares the mode, applies to the running system and every applicable prerequisite is `SATISFIED`. That is condition C6 at the record level.
- Prerequisites for both operational modes: firmware applicability, configuration identity, accepted-calibration record identity, VO-06 signs (each wheel with its signs and its negative feedback; corroborated by accepted sign calibration), hardware identity (harness, DD-01), owner acceptance, stage evidence, start-up and reset behaviour, F1, F2, F3 for the restricted, supervised envelope (ICP OD-03), battery calibration (corroborated by the accepted calibration in effect), battery policy thresholds and the qualified envelope. `MISSION` also needs at least one permitted map.
- A prerequisite without its authoritative input never counts as satisfied. The battery policy (P-PWR-05 to -08, `billiebot_safety/config/power_policy.yaml`) has no threshold, so no record can be qualified yet.
- **Acceptance** is shown by the history beside the record (`<record>.history.yaml`): each accepted version with its SHA-256, its predecessor and the owner's decision. A name in the record is not acceptance. A version put back, changed under the same number or without history authorizes nothing; an unchanged reload does. So do an acceptance or a record date after the time of the evaluation (the exact instant counts, in any time zone) and dates in the wrong order; each mode and entry also carries the time from which all of its evidence is valid (acceptance of the record and, where it is needed, of the calibration; creation of an override), which every consumer compares with its own clock, so a clock set back permits nothing. Record and history put back together are not recognized offline.
- `record_version` counts accepted changes; `qualification_stage` (`v0` to `v3`, ICP §17.2) says what the evidence permits: commissioning entries only; `MANUAL`; `MISSION` for integrated verification; `MISSION` restricted to MV-01. The software never creates or raises either.
- Unrestricted autonomous operation is never qualified by a record; this is always listed in `restrictions`.
- Commissioning entries are structured permissions: activity, profile, tool, devices, commands with magnitude and burst, duration, monitoring, preconditions, applicability and validity. They are evaluated for every valid record, version 0 included, without the operational prerequisites (V2-SAF-023), and grant no mode.

### Commissioning sessions (`billiebot_common.commissioning`)

The one place where a commissioning tool obtains permission. `admit()` before the device is opened needs both an entry in force and the owner's activity authorization
record of this session (AAR); neither replaces the other. What is left after entry, AAR and request are combined must be usable by itself: commands need the Motor Nano
in every layer, and non-zero output needs a permitted `m 0 0`. Nothing is added to repair an incomplete AAR. `Session.open()` opens the device, and
`Session.dispatch(line, write)` writes a line; both judge everything again after the record of the intent is on disk, immediately before they act. `stop_due()` ends a burst.
The stop never waits: files are read and written by a thread of their own, every line but `m 0 0` that waits for its permission when a stop is due is refused, diagnostics included, and what
could not be recorded is counted in the journal. After a line with a digit other than zero that the port took only in part nothing more is written, not even a zero, which would complete it. The AAR is used once. A target on either wheel needs an explicit non-zero permission and both wheels qualified with internal negative feedback;
pins and servos are never permitted. After the end only `m 0 0` is left. It opens no device: the tools, their device locks and profiles are #103 (INC-6). **No AAR and no entry
exists**, and nothing here verifies DD-01 or a row of the ladder.

### Temporary overrides

- An override file is local and untracked. Inside the configuration root it must be named `*.calibration-override.yaml`. Inside any Git work tree it must also be ignored by Git and be neither tracked nor staged; this is checked against the real Git index, read only. A file outside every Git work tree (for example `~/.config/billiebot/`) is accepted. If Git status applies but cannot be established, the file is refused.
- Every entry is attributed and expiring.
- Safety timing, authorization conditions, envelopes, firmware-bound and engineering-authorized parameters can never be overridden.
- **Expired at launch:** the override is ignored with a warning, and the next layer is used.
- **Expired during operation:** `OverrideExpiryMonitor` detects it, and states whether a motion-relevant override expired. It changes no value. Enforcement (lease, mission abort; V2-CFG-012) belongs to the safety supervisor in a later increment.

### Site configuration

- The site file is given with `--site` or `$BILLIEBOT_SITE_CONFIG`. It may be tracked (OQ-04); see [`examples/site.example.yaml`](examples/site.example.yaml).
- Secrets go in `<site_id>.secrets.yaml` beside the site file. Git ignores that name; the sanitized template is [`examples/site.secrets.example.yaml`](examples/site.secrets.example.yaml). A secrets file that is tracked or staged in Git, or not ignored, is refused, by the same check as overrides.
- The resolver checks only the shape of the secrets file. Secrets never reach an output, log, identity or evidence.

### Not provided here

None of these files exists, and INC-1 creates none of them:
- an accepted-calibration file (`hardware/calibration/accepted_calibration.yaml`);
- a PQR (`hardware/calibration/physical_qualification.yaml`) or its history;
- an activity authorization record;
- a battery threshold (`billiebot_safety/config/power_policy.yaml` names the parameters and states none).

Their parameters are reported as *not established*, and the constraints that depend on them as
*not evaluated*. Range bounds marked provisional in the registry await owner review.

## Runtime identity (`billiebot_common.runtime_identity`)

| Module | Content |
|---|---|
| `build_info` | Build stamp: commit, tags at the commit, clean or modified tree, detached and shallow state, captured by `setup.py build_py` into the **built** package only. A symlink or develop install has no stamp, so its build identity is *not established*; a runtime checkout is never read instead. A stamp is validated before use (`problems()`): a malformed stamp establishes no build element (NOT_ESTABLISHED, "build stamp malformed") |
| `collector` | The start-up identity artifact: every SW §30.5 element as ESTABLISHED (with its source), NOT_ESTABLISHED (with the reason) or NOT_APPLICABLE, bound to the resolved snapshot of the launch, and the INC-1C PQR evaluation carried whole. Binding: the four configuration digests are recomputed with `config.identity` and compared with `configuration_identity`, **and** the snapshot digest of the complete snapshot (status section included) is recomputed and compared with `snapshot_identity` |
| `qos` | IF-ROS-26 QoS (owner decision OD-INC2-01): publisher `Q_LATCHED` (reliable, transient local, keep last 1); subscribers `IF_ROS_26_SUBSCRIBER` (reliable, transient local, keep last 10) |
| `message`, `host_monitor` | `billiebot_interfaces/RuntimeIdentity` on `/system/runtime_identity` (interface version 2.0.0, unchanged); node `host_monitor` (identity publication only) |

```bash
ros2 launch billiebot_common runtime_identity.launch.py host_id:=<host> data_source:=<MOCK|SIMULATED|REPLAY|PHYSICAL> \
    config_root:=/repo output_dir:=/tmp/bb-config [artifact_file:=/tmp/identity.json] [firmware_identity:=<record>]
```

`host_id` and `data_source` have no default. The launch resolves first and starts `host_monitor`
on exactly that resolution, passing two parameters computed in memory from that resolution:
`configuration_identity` and `snapshot_identity` (`config.identity.snapshot_digest`, the SHA-256 of
the canonical complete snapshot, which `resolve_config` also prints as `snapshot_sha256`). The
snapshot digest is never stored beside the snapshot it covers, so a snapshot replaced or edited
after resolution - including its status section (firmware record, qualification, authorization) -
is refused. It is an integrity check against substitution and accidental change, **not** a
signature: whoever can change both the files and the launch parameters is not detected. It contains
no secret and no secret hash. A failed resolution or an invalid argument starts nothing, and a node
whose snapshot fails its check publishes nothing. Rules applied:

- Firmware identity is ESTABLISHED only from a firmware deployment record given to the resolver
  (`firmware_identity`, now also kept as `status.firmware_identity_record` in `identity.json`, a status
  field outside every identity hash) **and** data source PHYSICAL. Never from source, a simulator or
  a role check; in E1 and E2 it is not established.
- Model and class-map identities are SHA-256 hashes of explicitly configured files; a name or a
  path alone establishes nothing.
- The deployment profile is not established until profile manifests exist (#97); system time is not
  established until clock monitoring exists (INC-7); calibration is not established without an
  accepted-calibration record.
- The status section is checked for consistency before publication: the firmware flag agrees with
  a well-formed firmware record; a qualification without a valid record authorizes nothing (no
  mode, no activity, no stage, scope `NOT_PERMITTED`); a valid record's flags agree with its modes
  and stage. An inconsistent status publishes nothing.
- A non-physical identity (MOCK, SIMULATED, REPLAY) never advertises physical operational
  authorization: such a snapshot is refused rather than published.
- **Non-physical execution contract.** With `BILLIEBOT_NON_PHYSICAL` set (the E2 harness sets it for
  every process it starts; CI sets it for the E2 container) the launch and the node refuse
  `data_source:=PHYSICAL`. Outside that contract a physical host is unaffected.
- No secret or secret hash is read or written. No comparison between hosts and no persistence here.

**Several hosts publish on one topic** (OD-INC2-01). Each host's `host_monitor` publishes its own
latched identity with Q-LATCHED (depth 1). A subscriber must use `IF_ROS_26_SUBSCRIBER`
(`billiebot_common.runtime_identity.qos`: keep last 10) so that every host's latched sample is
delivered after a late join, and a consumer keeps each host's identity separately (keyed by
`host_id`), never only the last sample received. SW Table 11-2 records this as the Revision 2.2
clarification of IF-ROS-26.

## Tests

`colcon test --packages-select billiebot_common`, with the workspace sourced and
`BILLIEBOT_CONFIG_ROOT` set (or the checkout mounted so that it is found from the source tree).
The runtime-identity tests record, as the JUnit property `configuration_identity`, the configuration
identity each test actually resolved (`role=sha;...` when several), or `NOT_APPLICABLE: <reason>`
(`junit_family = xunit1` in `setup.cfg`); the per-SVO report checks it.
Every input is a synthetic fixture written to a temporary directory. These are E1 results and
establish no physical behaviour. The build-stamp tests create throw-away git repositories (git is
needed). The publication of the runtime identity on a ROS graph is tested in E2
(`billiebot_tests/e2`, see that package's README).
