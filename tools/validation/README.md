# CAD-to-ROS baseline guard

Two-tier protection for the 18 approved CAD-to-ROS operational files (EBR-00 Finding #3,
Option C+). The approved baseline is the annotated tag `billiebot-cad-ros-baseline-v1.0.0`
(PR #58 merge commit `96348de`).

| File | Role |
|---|---|
| `cad_baseline_policy.yaml` | Anchor (tag, tag object, commit, approval-record hash), Tier 1 / Tier 2 inventory, enforced mode, protected semantic fields |
| `cad_baseline_guard.py` | The checker. Exit 0 = pass, 1 = fail |
| `tests/test_cad_baseline_guard.py` | Mutation tests. They run on scratch clones and never touch this working tree |
| `../../.github/workflows/cad-baseline-guard.yml` | CI: the guard, the mutation tests and the CAD offline suite |

## Run locally

From the repository root, with any Python that has PyYAML and xacro. For example, use the
CAD pipeline venv (`tools/onshape/.venv`, installed with `pip install -e "tools/onshape[dev,ros]"`):

```bash
PY=tools/onshape/.venv/bin/python
$PY tools/validation/cad_baseline_guard.py                         # enforced mode (ebr-strict)
$PY tools/validation/cad_baseline_guard.py --mode phase-minus-1    # evaluate the semantic mode
$PY tools/validation/cad_baseline_guard.py --base-ref origin/main  # also fail on policy changes
$PY -m pytest -q -p no:cacheprovider tools/validation/tests        # mutation tests
```

The guard needs the anchor tag and the anchor commit locally (`git fetch --tags`). A shallow
clone without them **fails**. It does not skip.

## The two tiers and the two modes

| | `ebr-strict` (enforced now) | `phase-minus-1` (future; owner switches `enforced_mode`) |
|---|---|---|
| Tier 1: 10 pure CAD/generated files (`geometry.yaml`, generated xacros, legacy NoIR yaml, description `CMakeLists.txt`) | Whole-file SHA-256 | Whole-file SHA-256 |
| Tier 2: 8 mixed files (`base_driver.yaml`, `nav2_params.yaml`, `billiebot.urdf.xacro`, `imu.xacro`, four launch files) | Whole-file SHA-256 | Semantic: protected geometry fields must be unchanged; other edits allowed |
| Semantic checks | Also run, as a second line of defence | Decisive for Tier 2 |

**Semantic checks** (`phase-minus-1`). Each one compares the working tree with the anchor commit.

| Check | What is protected |
|---|---|
| `T2-BASE` | `base_bridge` `wheel_radius`, `wheel_separation` (numeric, 1e-9) and `odom_frame`, `base_frame`, `left/right_joint_name`. The anchored values must also equal the `geometry.yaml` nominal drive geometry. |
| `T2-NAV` | Local and global costmap `footprint` polygon, `footprint_padding`, `robot_base_frame`, `global_frame`; `robot_radius` must stay absent; `FollowPath` critics must keep `ObstacleFootprint` and must not reintroduce `BaseObstacle`. |
| `T2-LAUNCH` | Facts extracted from the Python AST (not by text matching) in the four launch files: sensor/sim `DeclareLaunchArgument` defaults, conditions that use them, the xacro `Command`, and the presence of `robot_state_publisher`, `static_transform_publisher` and `joint_state_publisher`. |
| `T2-URDF` | The robot description is expanded with xacro for both the anchored and the working-tree package. It is expanded with the launch-file defaults, all sensors + IMU, no sensors, and sim. Every link and joint is compared: joint type, parent, child, origin xyz/rpy, axis and limits; inertial mass, origin and inertia; collision and visual geometry and origins; and the canonicalized `<gazebo>` blocks. |

A protected field that is missing, unparseable or cannot be evaluated is a **FAIL**. It is
never a skip.

## Why a local "expected value" cannot be changed with the geometry

Every reference value comes from **Git objects at the pinned anchor commit**
(`git cat-file` / `git archive`). None comes from the working tree.

- `ANC-01`/`02`: the tag must resolve to the pinned annotated tag object and commit, so a
  moved or recreated tag fails.
- `ANC-03`: the anchored `approval_record.yaml` must carry the pinned `approval_sha256`.
- `ANC-04`/`05`: the inventory must equal the anchored record, and the record must match the
  anchored file bytes.
- `ANC-06`: the working-tree `approval_record.yaml` must equal the anchored copy.
- `GOV-01` (`--base-ref`): any change to this policy (anchor, mode, inventory, protected
  fields) fails relative to the base. CI supplies the base on pull requests (the PR base) and on
  manually dispatched runs of any ref other than `main` (`origin/main`); a dispatched run whose
  base cannot be resolved fails instead of running without `GOV-01` (ICP §9.7;
  `tests/test_ci_guard_dispatch.py`). Pushes to `main` and dispatched runs on `main` verify
  `main` itself, as before. Changing the policy is a governance action for the owner.

Consequence: editing `geometry.yaml`, `base_driver.yaml` **and** the hashes in
`approval_record.yaml` consistently still fails. This combination passes the older
working-tree `billiebot-onshape sync-check`, which compares against the working-tree
`geometry.yaml`. A test covers it.

### Limits of the trust model (owner settings, not code)

- A pull request that changes the policy *and* the protected files is flagged by `GOV-01`,
  but a reviewer must still refuse it. Recommended GitHub settings (not changed by this
  work): require the `cad-baseline-guard` check on `main`; protect `billiebot-cad-ros-baseline-*`
  tags; add a `CODEOWNERS` entry for `tools/validation/`, `hardware/geometry/approved/` and
  `.github/workflows/`.
- The guard checks repository state only. It does not prove that the robot runs these files.

## Governance

The policy anchor, the Tier 1/Tier 2 inventory, the protected fields and `enforced_mode`
are governance-controlled. Changing any of them requires an **explicit owner-authorized
governance procedure**. That procedure is not yet defined; it is deferred to the V2
engineering baseline closeout. Until it is defined:

- `enforced_mode` stays `ebr-strict`. The owner retained it on 2026-12-01 for the remaining
  EBR documentation activities. `phase-minus-1` will be considered when substantive
  operational software development begins.
- The outline below describes the expected shape of a legitimate CAD revision. It is not an
  approved procedure.

## Legitimate CAD changes

Do not edit protected files by hand. A geometry revision goes through the CAD-to-ROS
pipeline (`tools/onshape`, `docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md`): extract, compare,
validate, approve, apply. After the owner approves the result:

1. The owner creates a new annotated tag `billiebot-cad-ros-baseline-v<semver>`. Existing
   tags are never moved.
2. In a reviewed PR, the owner updates `anchor:` (tag, tag object, commit, approval
   hash), and `tier1`/`tier2`/`semantic` if the inventory changed.
3. CI reports `GOV-01` for that PR; the reviewer approves it as a governance change.

Calibrated values (measured wheel separation, wheel radius, sensor alignment, ...) are **not**
written into these files. They belong to the separate calibration/override layer (`tools/calibration/`).
