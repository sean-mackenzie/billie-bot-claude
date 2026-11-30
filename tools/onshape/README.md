# billiebot_onshape - CAD-to-ROS geometry extraction

Read-only pipeline that extracts BillieBot's nominal geometry from the immutable Onshape assembly
`BillieBot_CAD_ROS` and turns it into reviewed, versioned ROS configuration.

* Runs on the **development MacBook only**. The Jetson and Raspberry Pi never need this package,
  Onshape credentials or network access to Onshape; they consume only the approved
  `billiebot_description/config/geometry.yaml` and the ROS files derived from it.
* Never writes to Onshape (GET requests only).
* Never changes the active robot configuration unless you run `apply` with the approval hash of
  the candidate set you reviewed (`hardware/geometry/candidate/approval_manifest.yaml`).

Full design, mathematics, API endpoints and procedures:
[`docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md`](../../docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md).

## Installation

```bash
cd tools/onshape
python3 -m venv .venv                       # git-ignored
.venv/bin/pip install -e '.[dev,ros]'       # dev = pytest/scipy, ros = xacro (offline URDF checks)
```

Run commands as `.venv/bin/python -m billiebot_onshape <command>` from `tools/onshape`.

> **macOS note.** On this MacBook, files inside `.venv` were observed to receive the Finder
> `hidden` flag. Python 3.13 skips hidden `.pth` files, which disables the editable install and
> breaks the `billiebot-onshape` console script (`ModuleNotFoundError`). `python -m
> billiebot_onshape` from `tools/onshape` is unaffected. To repair the console script run
> `chflags -R nohidden .venv`.

## Configuring credentials

Credentials are read only from the environment. Never put them in files under the repository,
never pass them as command-line arguments, and never paste them into a chat.

In your own Terminal (not in Claude Code):

```bash
# ~/.zshrc (or a file sourced only by your shell, outside the repository)
export ONSHAPE_ACCESS_KEY='...'      # from Onshape > My account > Developer > API keys (read scope)
export ONSHAPE_SECRET_KEY='...'
export ONSHAPE_BASE_URL='https://cad.onshape.com'
```

Then open a new shell and run `.venv/bin/python -m billiebot_onshape check`. The key pair needs
read access to the document only.

## Commands

| Command | What it does | Writes |
|---|---|---|
| `check` | Verifies credentials and read access to the configured version | nothing |
| `discover` | Lists occurrences and every named mate connector with its classification | `hardware/geometry/connector_inventory.csv` |
| `extract` | Full extraction: frames, components, mass, sensor parameters | `hardware/geometry/*.csv`, `mass_properties.yaml`, `cad_metadata.yaml` |
| `validate` | All validation checks (PASS / WARN / FAIL / NOT TESTED / NOT APPLICABLE) | `docs/md/BILLIEBOT_CAD_GEOMETRY_VALIDATION_REPORT.md` |
| `compare` | Existing software vs CAD | `hardware/geometry/geometry_diff.csv`, `docs/md/BILLIEBOT_CAD_GEOMETRY_CHANGE_REPORT.md` |
| `generate` | Candidate geometry, integration diff and approval manifest (`--dry-run` prints the geometry) | `hardware/geometry/candidate/` |
| `pipeline` | All of the above + figures, sensor visibility, version diff (`--dry-run` writes nothing) | all of the above |
| `compare-versions` | Configured version vs `previous_reference_ids[0]` (previous version from its cache only) | `hardware/geometry/version_diff.csv` |
| `mesh-check` | STL export feasibility probe; never forwards credentials to another origin | nothing |
| `apply` | Dry-run diff by default; `--approve-sha256 <manifest hash>` writes the reviewed files (refuses revoked / changed / not-ready / unverified candidates; no bypass) | `billiebot_description`, `billiebot_bringup` / `billiebot_perception` launch, `base_driver.yaml`, `nav2_params.yaml`, `hardware/geometry/approved/` |
| `rollback` | `--record <apply_record.yaml>` restores what apply changed (refuses files edited since) | the applied files |
| `sync-check` | CI check that `base_driver.yaml` / `nav2_params.yaml` match the operational `geometry.yaml` | nothing |

Common options: `--url <version URL>` (extract another immutable version without editing files),
`--config-dir`, `--output-dir`, `--docs-dir`, `--offline` (cache only; no credentials needed),
`--refresh` (re-download), `--allow-workspace` (exploratory only), `-v` (debug logging; secrets
are always redacted).

Exit codes: 0 success; 1 validation reported FAIL; 2 configuration; 3 credentials missing;
4 authentication (401); 5 permission (403); 6 not found; 7 rate limited; 8 network/timeout;
9 malformed response; 10 other API error; 11 untrusted host; 12 invalid geometry;
13 offline cache miss; 14 apply refused.

## Typical workflow

```bash
cd tools/onshape
.venv/bin/python -m billiebot_onshape check
.venv/bin/python -m billiebot_onshape pipeline --refresh # fresh extraction of the configured version
scripts/ros_verify_candidate.sh                          # ROS 2 Humble check in the billiebot-dev image (ROS-08, ROS-10)
sim/run_sim_tests.sh                                     # Gazebo Fortress SIM-01..09 (builds billiebot-sim once)
.venv/bin/python -m billiebot_onshape pipeline           # credits container + Gazebo results to this exact candidate
# review the change report (review gate), integration.diff and hardware/geometry/
.venv/bin/python -m billiebot_onshape apply              # dry-run diff of every file that would change
.venv/bin/python -m billiebot_onshape apply --approve-sha256 <approval hash from the change report>
.venv/bin/python -m billiebot_onshape sync-check
```

New CAD revision: create a new **Version** in Onshape, then either change
`onshape.reference_id` in `config/assembly.yaml` or pass `--url`, and rerun `pipeline`.

## Tests

```bash
.venv/bin/python -m pytest              # offline unit + integration tests (no Onshape access)
.venv/bin/python -m pytest -m live      # read-only live test against the configured version
scripts/ros_verify_candidate.sh         # ROS 2 Humble verification (Docker)
scripts/ros_verify_candidate.sh --active  # same checks on the active package (NOIR_DEFAULT=absent after apply)
sim/run_sim_tests.sh [--active]         # Gazebo smoke tests (Docker, billiebot-sim)
```

The ROS-tagged tests use the `xacro` Python package (same 2.1.1 release as ROS 2 Humble's
`ros-humble-xacro` in the `billiebot-dev` image) and are skipped when it is not installed.

## Files

```
config/assembly.yaml           Onshape baseline ids, client limits, request options, paths
config/frame_mapping.yaml      connector -> ROS frame mapping, parents, policies, existing locations
config/components.yaml         rigid-body allocation, confirmed masses, collision plates, sensor bodies, methods
config/hardware_profile.yaml   required / optional / excluded components (NoIR excluded, D-2)
config/validation.yaml         tolerances (numerical, mechanical, mass, inertia, collision, navigation, occlusion)
config/supplemental_mass.yaml  omitted hardware: accepted omissions (D-5) or measured values
config/sensor_parameters.yaml  repository-sourced sensor parameter catalog definitions
config/existing_parameters.yaml where current software defines comparable geometry
ros_overlay/<package>/         reviewed candidate files (description, launch defaults) -> billiebot_ws/src/<package>/
scripts/ros_verify_candidate.sh ROS 2 Humble verification in the billiebot-dev image
scripts/launch_inventory.py    lists the nodes a launch file would start (no execution)
sim/                           Gazebo Fortress harness: Dockerfile.sim, test_world.sdf, sim_tests.py, run_sim_tests.sh
.cache/                        raw API responses, container / Gazebo results, apply backups (git-ignored)
```

Third-party code: none vendored. Runtime dependencies are numpy, PyYAML and requests;
`onshape-to-robot` (MIT) was evaluated but not used (see the pipeline document, section 3).
