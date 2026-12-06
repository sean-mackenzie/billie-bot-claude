# BillieBot CAD-to-ROS Geometry Extraction Pipeline

| | |
|---|---|
| Status | Revision 2 implemented and verified; candidate **applied and merged** (PR #58, `96348de`), baseline tag `billiebot-cad-ros-baseline-v1.0.0`, protected by the CAD baseline guard (`tools/validation/`). The review-gate wording below records the state when this document was written |
| Tooling | `tools/onshape` (`billiebot_onshape` 0.2.0, geometry schema v2) |
| Baseline | `BillieBot_CAD_ROS`, Version *BillieBot – ROS Geometry Mass Baseline V2.1* (`3d86b20da18c3e7ed1202307`) |
| Superseded | Version `98f64c5c342d341a6092d086` (V2.0); its approval hash `b65b4825…` is revoked |
| Generated evidence | `hardware/geometry/`, [validation report](BILLIEBOT_CAD_GEOMETRY_VALIDATION_REPORT.md), [change report / review gate](BILLIEBOT_CAD_GEOMETRY_CHANGE_REPORT.md) |

> **Current status (EBR Prompt 5 reconciliation, 2026-12-06; issue #56).** This document remains the
> current description of the CAD-to-ROS pipeline. Its place in the V2 baseline:
>
> - **Nominal, not calibrated.** The pipeline produces *nominal* CAD geometry and mass properties.
>   The generated artifacts (`hardware/geometry/`, `billiebot_description/config/geometry.yaml`) are
>   the single reference for those values; other documents point to them rather than copy them.
> - **Calibration precedence (Option C+, SW §26; [`tools/calibration`](../../tools/calibration/README.md)).**
>   `temporary_override > accepted_calibration > nominal`. The precedence in §18 below (nominal CAD →
>   approved operational `geometry.yaml` → non-null `calibration` blocks) is the nominal layer and its
>   original as-built hook. No calibration has been accepted yet. Outstanding physical calibration (the
>   CAL-* items of §21–§22) is tracked in the V2 backlog: #52 (drive direction, encoder sign, counts per
>   revolution), #70 (sensor mounting, IMU orientation, microphone variant) and #96 (accepted
>   calibration records and temporary overrides).
> - **Hardware profile.** NoIR is excluded (D-2; HW §1.2, HF-17). The hardware inventory is HW §3.
> - **Navigation, odometry and TF.** The polygon footprint (§14), frames and IMU conventions (§15) are
>   the applied nominal configuration. V2 frame ownership, odometry and navigation behaviour are
>   specified in SW §16–§17; wheel constants remain uncalibrated (#52).
> - **Simulation.** Gazebo Fortress smoke tests (§20–§22) verify nominal integration only; only the
>   LiDAR is simulated, and quantitative physics validation is not tested. V2 environment E3
>   (SW §31.2) builds on this simulation; it cannot establish real sensing or motor response.
> - **Superseded detail.** The issue #55 build failure named in §22 was closed in EBR Prompt 4 (the
>   V2 design removes the behaviour-tree library, IG-079). Changes to protected files follow §23 and
>   the CAD baseline policy.
>
> Neither this note nor the pipeline changes any generated artifact, protected file or value.

## 1. Executive summary

Onshape is the authoritative source of BillieBot's **nominal** mechanical geometry. A read-only
Python pipeline on the development MacBook takes an immutable `BillieBot_CAD_ROS` version and:

1. resolves every named mate connector to an evaluated assembly-space pose and expresses it as a
   parent-relative ROS transform;
2. measures wheel, caster, chassis-plate and envelope geometry with justified methods;
3. builds the nominal CAD inertial model (mass, COM, full inertia tensor per URDF link);
4. derives the approved five-primitive collision model and the Nav2 footprint polygon;
5. applies the hardware profile (required / optional / excluded components; NoIR excluded);
6. validates everything and compares it with the active software and the previous CAD version;
7. generates a candidate `geometry.yaml`, a reviewed ROS overlay and an **approval manifest**.

Applying the candidate requires the SHA-256 of the approval manifest, which binds every byte of the
reviewed change set. Revision 2 (2026-11-30) implements the system owner's decisions D-1…D-10:
- the new Onshape version, with corrected masses (GeekPi PD board 0.060 kg, each wheel hub 0.030 kg);
- NoIR excluded from the hardware profile;
- CAD-based inertials;
- a five-primitive collision model built from the two named chassis plates;
- the Nav2 polygon footprint;
- corrected sensor macros;
- Gazebo Fortress verification.

## 2. Scope

In scope:
- extraction from one immutable version, validation, and comparison;
- the candidate configuration: robot description, inertial and collision model, Nav2 footprint,
  hardware-profile launch defaults, and base driver wheel values;
- the approval-gated apply and rollback;
- ROS 2 Humble container verification and Gazebo smoke tests;
- documentation and tests.

Out of scope and unchanged:
- Motor Nano / Sensor Nano firmware, motor and encoder signs, and PID values;
- LiDAR driver behaviour;
- IMU fusion, which stays disabled;
- deployment to the Jetson or Raspberry Pi;
- sensor intrinsic calibration;
- the repository's `docker/Dockerfile`.

## 3. System architecture

```
 Onshape (immutable Version)                 MacBook only                                           Robot
 BillieBot_CAD_ROS ──GET (BasicAuth, TLS)──► tools/onshape/billiebot_onshape
                                              fetch ─► .cache/ (raw JSON, git-ignored)
                                              assembly ─► frames ─► geometry ─► mass ─► collision ─► inertial
                                              validation · model_checks · occlusion · compare · version_compare
                                                 ├─► hardware/geometry/*.csv|yaml|svg   (reference, committed)
                                                 ├─► docs/md/*_REPORT.md                 (review, committed)
                                                 └─► hardware/geometry/candidate/{geometry.yaml, integration.diff, approval_manifest.yaml}
                                                          │  apply --approve-sha256 <manifest hash>  (manual, after review)
                                                          ▼
                    billiebot_description/config/geometry.yaml ─► xacro ─► robot_state_publisher / Gazebo
                    billiebot_description urdf + launch, billiebot_bringup + billiebot_perception launch (overlay)
                    billiebot_base/config/base_driver.yaml (wheel values) · billiebot_navigation/config/nav2_params.yaml (footprint)
```

| Layer | Location |
|---|---|
| Extraction tooling | `tools/onshape/billiebot_onshape/` |
| Configuration (mappings, profile, tolerances) | `tools/onshape/config/` |
| Generated engineering reference | `hardware/geometry/` (incl. `figures/`) |
| Candidate change set | `hardware/geometry/candidate/` |
| Reviewed ROS overlay | `tools/onshape/ros_overlay/<package>/…` → `billiebot_ws/src/<package>/…` |
| ROS 2 Humble verification | `tools/onshape/scripts/ros_verify_candidate.sh`, `launch_inventory.py` |
| Gazebo verification | `tools/onshape/sim/` (`billiebot-sim` image = billiebot-dev + Gazebo Fortress / ros_gz) |
| Raw responses, container / Gazebo results, apply backups | `tools/onshape/.cache/` (git-ignored) |

The tool is not a ROS package and is never built or installed on the robots.

## 4. Onshape baseline

| Field | Value |
|---|---|
| Base URL | https://cad.onshape.com |
| Document | `439cd195743c883a476405ca` |
| Version | `3d86b20da18c3e7ed1202307`, "BillieBot – ROS Geometry Mass Baseline V2.1", created 2026-11-30T19:06:54Z |
| Element | `d77358c1e0d9cf54845195ba` (assembly `BillieBot_CAD_ROS`) |
| Contents | 29 root instances (28 parts + caster sub-assembly), 31 occurrences, 24 named mate connectors; all parts from Part Studio `4439c050d8d1dc657c6c37cb` |

`config/assembly.yaml` holds the reference (`--url` overrides it) and `previous_reference_ids`,
which only `compare-versions` uses. The candidate is always generated from the configured version's
own responses. Cache directories are keyed by version id, and the revision-2 baseline was fetched
with `--refresh`.

**Version comparison (V2.0 → V2.1).** Of 169 compared rows, 163 are unchanged and 6 are intended
mass corrections:
- PD board 0.230 → 0.060 kg;
- two hubs, undefined → 0.030 kg each;
- total mass 2.719406 → 2.609406 kg;
- the resulting COM shift;
- parts without mass 2 → 0.

No occurrence placement or orientation, part bounding box, part volume, mate connector, frame or
mate changed (`hardware/geometry/version_diff.csv`).

## 5. Coordinate-system conventions

* **Global G**: Onshape assembly origin = `base_link` (CS-01: identity to 0.0000 mm / 0.0000°).
* **base_link B**: driven-axle midpoint at axle height; +X forward, +Y left, +Z up (REP-103).
  `chassis` coincides with it (CS-02).
* **base_footprint** (D-1): fixed child of `base_link` at (0, 0, −0.034) m.
  * It is the nominal ground plane for the planar robot, not a dynamic projection under roll or
    pitch.
  * `odom → base_link` stays owned by the EKF. The TF tree gains one leaf and no publisher.
* **Driven wheels**: link z = axle.
  * Left: rpy (−90°, 0, 0) with axis `0 0 1`. Right: rpy (+90°, 0, 0) with axis `0 0 −1`.
  * Both map to +Y in base_link, so positive joint velocity rolls the robot forward (WHL-03,
    confirmed in Gazebo SIM-04).
* **Camera frames**: body frames have +X as boresight. Optical frames are x right, y down, z
  forward, via rpy(−π/2, 0, −π/2) applied once in the macro. The OAK-D Lite and MLX90640 are
  pitched 5° down (owner-confirmed as built, D-8).
* **laser_frame**: right-handed, level, +X forward. Scan direction and zero reference: CAL-LIDAR-01.
* **imu_link**: CAD mounting pose, yaw −90° (owner-confirmed, D-9); see section 15.
* **mic_link**: array centre. DoA convention: CAL-MIC-01.

## 6. API authentication and security

* **Scheme.** HTTP Basic with the API key pair (Onshape OpenAPI `securitySchemes.BasicAuth`, scope
  `OAuth2Read`).
* **Credentials.** Only from `ONSHAPE_ACCESS_KEY`, `ONSHAPE_SECRET_KEY` and `ONSHAPE_BASE_URL`;
  never in files, arguments, fixtures or outputs. A scan of every generated file and the raw cache
  found none.
* **Header handling.** `Authorization` is attached per request, and only for `https` hosts on the
  allowlist (`cad.onshape.com`). Session auth is disabled. Redirects are never followed
  automatically, and off-allowlist redirect or pagination targets are refused before any request.
* **Robustness.**
  * Errors, `repr()` and logs pass through a redaction filter.
  * Timeouts are 10 s connect and 60 s read; retries are bounded, with backoff and `Retry-After`.
  * 401, 403, 404, 429, network failures and malformed responses each have a distinct exit code.
* **Read-only.** GET only; nothing is ever written to Onshape.

**Mesh export (section 5 of the review).**
* `GET …/partid/{pid}/stl` answers HTTP 307 to `https://cad-usw2.onshape.com/modelexport`. That is
  a regional Onshape export server, and therefore a **different origin**.
* The redirect is not pre-signed: an unauthenticated GET returns HTTP 401.
* A download would therefore require forwarding the API key to a second origin, which the approved
  conditions forbid. Mesh download is **deferred** (decision D-12, not an integration blocker).

`billiebot-onshape mesh-check` reproduces the finding safely:
* it validates the redirect target (HTTPS, `cad-*.onshape.com`) before contacting it;
* it contacts the target only without credentials or cookies (`trust_env` off);
* it reports only the scheme, host and first path segment of the URL.

Tests cover the redirect validation and credential isolation. The collision model never depends on
meshes.

## 7. API endpoints

All requests are GET on API **v17** (server release 1.224). Units are SI.

| Purpose | Path | Notes |
|---|---|---|
| Version info | `/documents/d/{did}/versions/{vid}` | provenance |
| Assembly definition | `/assemblies/d/{did}/v/{vid}/e/{eid}?includeMateFeatures&includeMateConnectors` | occurrence `transform`: row-major 4×4, metres, root-relative |
| Assembly mass | `/assemblies/…/massproperties` | honours part overrides (verified, MASS-AGG-*) |
| Part Studio mass | `/partstudios/…/massproperties?massAsGroup=false&useMassPropertyOverrides=true\|false` | per body `[nominal,min,max]`; tensor about the body COM, Part Studio axes (verified, MASS-CONV-01) |
| Part metadata | `/metadata/…/p` (paginated) | `Name`, `Mass{computed, override, useOverride}`, material `DENS`, COM / inertia overrides |
| Part bounding box | `/parts/…/partid/{pid}/boundingboxes?includeHidden=true` | part frame |
| Body details | `/parts/…/partid/{pid}/bodydetails` | B-rep faces: wheel/caster cylinders; face boxes for the plate cross-check |
| Part Studio features | `/partstudios/…/features` | Part-Studio connector names (none here) |
| STL export (probe only) | `/parts/…/partid/{pid}/stl` | 307 to a second origin; not downloaded |

## 8. Mate-connector extraction and frames

1. **Validation.** Instances and occurrences are checked: finite, orthonormal, det +1.
2. **Collection.** Connectors are collected from the root, from every sub-assembly occurrence, and
   from Part Studio connectors.
3. **Evaluated pose.** `T_G_C = T_G_owner @ T_owner_C`. An unknown owner is an error and is never
   replaced by the identity.
4. **Rigidity.** Union-find over FASTENED mates.
5. **Wheel frames.** These are owned by the rotating hub, so they use the `axis_only` policy: keep
   the origin and the axle axis, rebuild the orientation from the parent's forward axis, and ignore
   the CAD spin.
6. **Mapping.** Connectors map to ROS frames by exact name (`frame_mapping.yaml`). Duplicates are
   AMBIGUOUS. Optical frames missing from CAD are derived by convention.

**Hardware profile** (`config/hardware_profile.yaml`). Every sensor frame belongs to a component
whose status is `required`, `optional` or `excluded`.
* Frames of an excluded component get the status `excluded_not_applicable`. They are not required,
  not derived, and never written to the operational geometry, and they are reported NOT APPLICABLE
  (HW-02).
* An excluded component that is still present in CAD is a WARN and is only catalogued.
* The profile itself is validated: an excluded component needs a reason, and a child frame of an
  excluded body must be excluded too.

## 9. Transformation mathematics

* **Notation.** `T_A_B` maps B coordinates into A. Every frame uses
  `T_parent_child = inv(T_G_parent) @ T_G_child`.
* **RPY.** The URDF convention `R = Rz(yaw) Ry(pitch) Rx(roll)`, which equals SciPy's
  `from_euler('xyz')`. At gimbal lock, roll is set to 0.
* **Quaternions.** `[x, y, z, w]` order, with w ≥ 0.
* **Pose validation.** Every pose is validated and must reconstruct to within 1e−6 rad; the observed
  maximum was 4e−15.
* **Orientation differences.** Always geodesic angles, never Euler-angle subtraction.
* **Tolerances.** Numerical tolerances are kept separate from mechanical acceptance tolerances
  (`config/validation.yaml`).

## 10. Component geometry

For each part occurrence, `component_geometry.csv` records:
- the part-frame bounding box (intrinsic only if the part was modelled axis-aligned);
- base_link-aligned extents;
- volume, mass, material, density and provenance.

Wheels and caster use the `coaxial_cylinder` method: the radius comes from the largest coaxial
B-rep cylinder, cross-checked against the bounding box.

| Part | Radius | Width | Centre |
|---|---|---|---|
| Drive wheels | 34.000 mm | 26.000 mm | wheel frames |
| Caster | 12.000 mm (owner-confirmed, D-6) | 22.000 mm | (240, 0, −22) mm |

## 11. Mass properties and the CAD inertial model (D-5)

**Provenance** comes from Onshape metadata:
- 26 occurrences use explicit overrides with no material. Their COM and inertia are the
  uniform-density geometric values, an accepted approximation (D-5.5).
- 4 occurrences use material density (the M5 Al-6061 posts).
- No included part lacks mass (Onshape `massMissingCount = 0`).

The owner-confirmed masses are present exactly (MASS-08):
- PD board: 0.060 kg, 1 occurrence.
- Hubs: 0.030 kg on each of the two installed occurrences, each counted once in its own wheel link.

These confirmed masses imply high equivalent densities over their simplified CAD volumes (hub
20,369 kg/m³, PD board 11,760 kg/m³). This is documented as a limitation, not grounds for rejection.

**Convention identification (MASS-CONV-01).** All 30 parts were aggregated under three hypotheses,
and each result was compared with Onshape's own assembly inertia:

| Hypothesis | Error |
|---|---|
| Tensor convention, about the part COM (adopted) | 3.9e−14 |
| Flipped product-of-inertia sign | 1.6e−1 |
| Tensor about the Part Studio origin | 2.7e−2 |

The adopted convention is therefore established from data, not assumed. URDF `ixy…` are the same
tensor entries.

**Rigid-body allocation (D-5.2, `components.yaml`).**

| URDF link | Contents | Mass (kg) | COM in link frame (mm) |
|---|---|---|---|
| `chassis` | both plates, mid plate, LiDAR mount, brackets, posts, motor bodies, electronics, battery, caster mount **and the fixed sensors** (25 parts) | 2.463406 | (121.329, −9.860, 86.690) |
| `left_wheel` / `right_wheel` | wheel + shaft hub (2 parts each) | 0.064000 each | (0, 0, −4.054) — on the axle, 4 mm inboard (hub) |
| `caster_wheel` | caster wheel | 0.018000 | (0, 0, 0) |

Sensor links carry no `<inertial>`:
- They exist only when their `use_*` argument is set, so carrying their mass on the always-present
  chassis keeps the dynamic model identical for every argument set (MASS-URDF-04).
- Gazebo lumps fixed links into their parent anyway.

No sub-assembly occurrence is counted, and every part is in exactly one link (MASS-09).

**Inertia calculation.**
- Part tensors are rotated into the link frame (`R I Rᵀ`) and moved to the link COM with the
  parallel-axis theorem.
- They are written as `<inertial><origin xyz=COM rpy=0>`, with the full tensor about the COM along
  the link axes, to 12 significant digits.
- INERT-01 validates each inertial on the expanded URDF: positive finite mass, finite COM, symmetric
  tensor, positive principal moments, triangle inequality.
- INERT-02 confirms there is no mass on base_link, base_footprint, optical or sensor frames.

**Reconstruction from the URDF** (all joints at 0, which is the CAD configuration), compared with
the Onshape assembly endpoint (MASS-URDF-01..03):

| Quantity | URDF value | Difference from Onshape |
|---|---|---|
| Mass | 2.609406 kg | relative 4.7e−14 |
| COM | (116.196, −9.309, 81.688) mm | 0.00000 mm |
| Inertia | — | relative 1.1e−12 |

**Omitted minor hardware** is recorded in `supplemental_mass.yaml` as
`disposition: accepted_omission`: fasteners, cables, the Nanos, router, regulators, L298N, speaker
and extra posts. No mass is invented, and the mechanism to add measured point masses is retained.
The NoIR item is `include: false`.

## 12. Five-primitive collision model (D-7)

| Primitive | Link | Geometry | Origin in link |
|---|---|---|---|
| `chassis_bottom_plate_collision` | chassis | box 320.0 × 270.0 × 4.0 mm | (120.0, 0, 22.0) mm, rpy 0 |
| `chassis_top_plate_collision` | chassis | box 232.5 × 245.0 × 4.0 mm | (83.75, 0, 146.0) mm, rpy 0 |
| `left_wheel_collision` | left_wheel | cylinder r 34.0, length 26.0 mm | link origin (axis = link z) |
| `right_wheel_collision` | right_wheel | cylinder r 34.0, length 26.0 mm | link origin |
| `caster_wheel_collision` | caster_wheel | sphere r 12.0 mm | link origin = (240, 0, −22) mm in chassis |

**Plate boxes.**
1. **Selection.** Each plate is the single occurrence with the exact Onshape part name
   `BillieBot - Chassis Base 3D Print` (part `RpPD`) or `BillieBot - Chassis Top - Center Piece`
   (part `RCQD`). Selectors may add a part id or occurrence glob. Zero or several matches are
   reported, never guessed.
2. **Transform.** The Part Studio bounding box is mapped by `T_C_occ = inv(T_B_C) T_B_occ`, so the
   occurrence transform is applied once.
3. **Box type.** An axis-permutation rotation gives the exact chassis-aligned envelope. Any other
   rotation produces an oriented box flagged for review.
4. **Cross-check.** Extents are compared against the union of the B-rep face boxes; the difference
   is 0.000 mm.

| Measurement | Value |
|---|---|
| Ground clearance | bottom plate 54.0 mm, top plate 178.0 mm |
| Plate separation | 120.0 mm (equal to the CAD parts) |
| Artificial occupied volume | bottom 12.0 cm³ (3.5 %); top 118.6 cm³ (52 %, large cut-outs) |

- The open volume between the plates and above the top plate contains no collision geometry
  (COL-07). The CAD mid plate lies physically inside it and is intentionally not modelled.
- The LiDAR mount extends 24 mm above the top plate box; this is reported, not added.
- 22 physical part occurrences lie outside the primitives, intentionally. The footprint and the
  inertial model still include them.

**Gazebo friction finding.** The caster's frictionless override (mu1 = mu2 = 0, the existing values)
never reached Gazebo in the active description:
- sdformat ignores the `<mu1 value="0.0"/>` attribute form;
- sdformat applies element-text friction only to a collision whose name starts with the link name.

The candidate therefore uses `<mu1>0.0</mu1>` and names the caster collision
`caster_wheel_collision`. Without the fix, the sphere kept mu = 1 while carrying about 48 % of the
weight, and the robot could not turn in place in simulation (found by SIM-05 and SIM-09).

**Visual geometry (D-7.8).**
- The two plate boxes replace the all-enclosing chassis visual box.
- Each sensor body is a box fitted to its CAD part in the sensor link frame
  (`visual_geometry.sensor_bodies`).
- Sensor housings have no collision primitives.

## 13. Sensor visibility and artificial self-occlusion

Gazebo's `gpu_lidar` and cameras are rendering sensors, so they see visual geometry. `occlusion.py`
casts rays from each sensor origin across its field of view against:
- the candidate URDF visual and collision geometry, to find artificial occlusion;
- the CAD parts, to find physical occlusion.

| Sensor | Rays | Artificial (visual or collision) | Physical (other CAD parts) |
|---|---|---|---|
| LiDAR (scan plane z = 218 mm) | 1440 | 0.00 % | 0.00 % |
| OAK-D RGB and stereo | 1271 each | 0.00 % | 0.00 % |
| MLX90640 | 1271 | 0.00 % | 0.00 % |

Mount brackets whose over-approximating part box encloses a sensor origin are excluded and listed
(camera frame base, angled camera frame). Real occlusion by a bracket lip needs a mesh or a physical
check.

| Sensor | Field of view used | Source |
|---|---|---|
| OAK-D RGB | 69° × 54° | Luxonis datasheet |
| OAK-D stereo | 73° × 58° | Luxonis datasheet |
| MLX90640 BAB | 55° × 35° | Melexis datasheet |
| RPLidar A1 | range ≥ 0.15 m | Slamtec datasheet |

In Gazebo (SIM-07), the LiDAR shows zero returns closer than 0.30 m and observes three placed targets
within 11 mm of the expected range. The repository has no simulated camera sensors, so camera
occlusion is assessed geometrically only.

## 14. Navigation footprint (D-4)

The footprint is a 10-vertex counter-clockwise convex polygon relative to `base_link`:

| Vertex | x (m) | y (m) |
|---|---|---|
| P0 | −0.040 | −0.135 |
| P1 | −0.034 | −0.168 |
| P2 | 0.034 | −0.168 |
| P3 | 0.280 | −0.135 |
| P4 | 0.281 | −0.113 |
| P5 | 0.281 | 0.009 |
| P6 | 0.280 | 0.135 |
| P7 | 0.034 | 0.168 |
| P8 | −0.034 | 0.168 |
| P9 | −0.040 | 0.135 |

- It is the convex hull of every CAD part's projection: exact wheel and caster cylinders, part boxes
  otherwise. With margin 0, it is the raw physical footprint.
- Safety padding is Nav2 `footprint_padding: 0.01`, written explicitly and identically to both
  costmaps.
- `robot_radius: 0.18` is retired: commented out, with the reason.

| Check | Result |
|---|---|
| NAV-04 | valid, CCW, convex, no self-intersection |
| NAV-05 | both plate boxes inside the polygon |
| NAV-06 | the two costmaps are identical |
| NAV-03 | no navigation YAML still uses the radius |
| NAV-07 | inflation 0.55 m ≥ circumscribed 0.311 m + padding |
| NAV-08 | PASS — DWB uses `ObstacleFootprint` (D-11) |
| NAV-09 | PASS — Humble `controller_server` configures with the candidate file and loads `dwb_critics::ObstacleFootprintCritic` |

**D-11 (approved, implemented).** DWB's `BaseObstacle` critic checked only the cell under
`base_link`, 0.24 m behind the front. The candidate `nav2_params.yaml` replaces it with
`ObstacleFootprint` (same weight, 0.02; not both, so obstacle cost is not double counted), which
rejects any trajectory whose footprint perimeter touches a lethal cell. Polygon, padding, inflation,
resolution and trajectory sampling are unchanged. Verified by configuration loading in ROS 2 Humble
(`scripts/verify_d11_controller.sh`, NAV-09); the controller was not driven against obstacles.

## 15. IMU conventions (D-9)

| Layer | Convention |
|---|---|
| Firmware | BNO055 default P1 placement, no axis remap, NDOF fusion; quaternion as fused, gyro in rad/s, accelerometer including gravity |
| Jetson bridge | frame_id `imu_link`; `orientation_frame_convention` `bno055_native` (identity; `nwu_to_enu` is an unverified hypothesis) |
| URDF | the CAD mounting rotation (yaw −90°) is applied only by `imu_joint` |
| EKF | `imu0` commented out. If enabled, it would fuse orientation, angular velocity and acceleration with gravity removal, and robot_localization would apply the mount rotation once |

No double application exists. Before enabling fusion:
- verify the data axes and signs (CAL-IMU-01);
- settle the world-frame convention;
- account for the 0.19 m lever arm, which gives about 0.19 m/s² of uncompensated centripetal
  acceleration at 1 rad/s. Prefer fusing angular velocity.

IMU fusion was not enabled.

## 16. Legacy sensor macros (D-10)

- `thermal.xacro` now describes the MLX90640 BAB (55° × 35°, 32 × 24 px) instead of the 110°
  variant.
- `mic_array.xacro` now describes the ReSpeaker XVF3800 instead of the USB Mic Array v2.0.
- Visual dimensions come from the CAD parts, and the masses are in the CAD chassis inertial.
- The field-of-view comment in `oakd_lite.xacro` is corrected to the datasheet values.

## 17. NoIR removal (D-2)

The current hardware profile **excludes** NoIR. Candidate changes:
- `use_noir` defaults to false in the description, `description.launch.py`, `14_full_bringup`,
  `pi.launch.py` and `perception.launch.py`.
- The NoIR includes and nodes are gated by `IfCondition(use_noir)`.
- `geometry.yaml` has no NoIR frame. The legacy pose lives only in
  `billiebot_description/config/legacy/noir_camera.yaml`.

Retained unchanged: `noir_cam_node`, `perception.yaml`, `noir_camera.xacro`, `10_noir.launch.py`
(the explicit rung) and the bench tests.

Verified in ROS 2 Humble (ROS-09, ROS-10):
- with default arguments, there is no NoIR frame on `/tf_static` and no `noir_cam_node`;
- with `use_noir:=true`, NoIR is present.

No cognition, fusion, mission or health component consumes NoIR topics. The change report lists the
documentation that still describes NoIR as installed, to update after apply.

## 18. Candidate configuration and approval

**`candidate/geometry.yaml` (schema v2).** `validate_geometry_schema()` enforces this structure:

| Section | Content |
|---|---|
| `hardware_profile` | component statuses |
| `frames` | frame poses; no excluded frames |
| `reference_frames` | catalog-only frames |
| `drive_geometry` | wheel and caster values, plus `calibration` |
| `collision_geometry.primitives` | exactly five |
| `visual_geometry` | plate boxes, sensor bodies |
| `inertial_model` | links, totals, Onshape comparison, accepted omissions |
| `navigation_geometry` | footprint, padding, raw hull, radii |
| `provenance_classes` | nominal CAD / owner-confirmed as-built / calibration |

**Overlay** (`tools/onshape/ros_overlay/`):

| Package | Files |
|---|---|
| `billiebot_description/urdf` | `billiebot.urdf.xacro`, `robot_core.xacro`, `cad_macros.xacro` (new), `lidar.xacro`, `oakd_lite.xacro`, `thermal.xacro`, `mic_array.xacro`, `imu.xacro`, `gazebo_sim.xacro` (new; `use_sim` only: Fortress DiffDrive with the geometry.yaml wheel values, joint-state publisher) |
| `billiebot_description` (other) | `config/legacy/noir_camera.yaml` (new), `launch/description.launch.py`, `CMakeLists.txt` |
| `billiebot_bringup/launch` | `14_full_bringup.launch.py`, `pi.launch.py` |
| `billiebot_perception/launch` | `perception.launch.py` |

Apply also writes `wheel_radius` and `wheel_separation` into `base_driver.yaml`, and the footprint
and padding into `nav2_params.yaml`. These are line edits that keep comments, and `sync-check`
guards against drift.

**Approval manifest** (`candidate/approval_manifest.yaml`). The `binding` section lists SHA-256
hashes of:
- the candidate geometry;
- every configuration file;
- every overlay file;
- every target file apply would create or modify (current bytes and resulting bytes);
- the full integration diff.

It also records the source document, version and element, the extractor version, and readiness.
`approval_sha256` is the hash of the canonical JSON of `binding`.

`apply --approve-sha256 H` refuses in any of these cases:
- a revoked hash;
- a hash that does not match the stored manifest;
- any changed bound byte — for example a target ROS file edited after generation (it lists what
  changed);
- a candidate that is not ready (the `--allow-not-ready` bypass was removed);
- a missing or failing ROS 2 container verification of that exact candidate (ROS-08).

The git commit is informational only, so committing the reviewed files does not invalidate an
approval.

**Backups and rollback.**
- Apply backs up every replaced file under `.cache/apply_backups/<UTC>/`.
- It writes an apply record there and `hardware/geometry/approved/approval_record.yaml`.
- `rollback --record …` restores the files, and refuses if any of them was edited after apply.

**Precedence.** Nominal CAD → approved operational `geometry.yaml` → non-null `calibration` blocks
(as-built). A later CAD candidate never overwrites a calibration.

## 19. Installation and usage

See `tools/onshape/README.md`. In short:
- a Python 3.10+ venv in `tools/onshape/.venv`;
- `pip install -e '.[dev,ros]'`;
- credentials exported in your own shell.

```bash
cd tools/onshape
.venv/bin/python -m billiebot_onshape check | discover | extract | validate | compare | generate | pipeline
.venv/bin/python -m billiebot_onshape compare-versions        # previous version, from its cache only
.venv/bin/python -m billiebot_onshape mesh-check              # STL feasibility probe (no credential forwarding)
.venv/bin/python -m billiebot_onshape apply [--approve-sha256 <manifest hash>]
.venv/bin/python -m billiebot_onshape rollback --record .cache/apply_backups/<UTC>/apply_record.yaml
.venv/bin/python -m billiebot_onshape sync-check
scripts/ros_verify_candidate.sh [--active]                    # ROS 2 Humble container (billiebot-dev)
sim/run_sim_tests.sh [--active]                               # Gazebo Fortress (billiebot-sim, built on demand)
```

## 20. Testing

| Suite | Tests | Covers |
|---|---|---|
| `test_transforms.py` | 27 | transforms, RPY/quaternion (vs SciPy), singularities, reflections |
| `test_client.py` | 17 | credentials, HTTP errors, retries, redirects, redaction |
| `test_urls_config.py` | 12 | URL parsing, allowlist, workspace refusal, new baseline, excluded frames |
| `test_assembly.py` | 13 | connector resolution, nesting, ambiguity, required/optional/excluded frames |
| `test_billiebot_validation.py` | 9 | identity, wheels, ground plane, optical frames, LiDAR, tree |
| `test_mass.py` | 12 | provenance, missing mass, corrected overrides, both hubs, confirmed-mass mismatch, aggregation, accepted omissions |
| `test_inertial.py` | 8 | validity checks, product sign, rotation + parallel axis, rounding, convention identification, URDF reconstruction, independence from collision geometry |
| `test_collision.py` | 11 | exact plate identification, missing/ambiguous plates, transform applied once, rotated plate, clearance, B-rep cross-check, wheel/caster primitives, overlap, five primitives, footprint independence |
| `test_navigation.py` | 4 | polygon validity, self-intersection, padding, costmap consistency, retired radius |
| `test_hardware_profile.py` | 10 | classification, NoIR NOT APPLICABLE, readiness, excluded-but-present, schema, frame ids, profile validation, launch defaults, legacy isolation |
| `test_outputs.py` | 14 | outputs, determinism, comparison, apply plan, manifest binding and invalidation, apply refusals, apply + rollback, calibration precedence, sync-check |
| `test_version_compare.py` | 2 | intended mass corrections vs unexpected geometry changes |
| `test_mesh.py` | 4 | redirect validation, no credential forwarding, no URL leakage |
| `test_occlusion.py` | 3 | ray primitives, URDF solids, artificial-occlusion detection |
| `test_ros_integration.py` | 6 | active/candidate expansion, NoIR profile, URDF collisions + inertials, Gazebo friction syntax |
| `test_existing.py` | 3 | read-only parsing of the active values |
| `test_live.py` (`-m live`) | 2 | live baseline read; corrected masses, plates, NoIR status from the new version |

| Layer | Coverage |
|---|---|
| Offline tests | 155, run without credentials on a synthetic assembly (`tests/synthetic.py`) |
| Live tests | 2, read-only |
| Container verification | 30 checks: colcon, Humble xacro × 5 argument sets, `check_urdf` × 5, robot_state_publisher, `/tf_static`, launch inventory × 6 |
| Gazebo | SIM-01..09 |

## 21. Validation status and readiness classes

The validation report lists every check. The readiness classes are reported separately:

| Class | Status |
|---|---|
| 1. Nominal geometry integration | validated |
| 2. Nominal inertial model integration | validated |
| 3. Gazebo smoke tests | SIM-01..09 |
| 4. Quantitative physics validation | NOT TESTED (needs the robot, CAL-DYN-01) |
| 5. Hardware commissioning | the CAL-* items |

Engineering approval of a nominal value is never counted as a calibration.

## 22. Known limitations

* **Nominal CAD vs as-built.** Wheel radius and separation, sensor optical centres and boresights,
  the LiDAR zero reference, IMU data axes and DoA conventions all need physical calibration (CAL-*).
* **Mass model approximations** (accepted, D-5.5):
  * uniform-density COM and inertia for overridden parts;
  * the high equivalent density of the confirmed hub and PD board masses over simplified geometry;
  * omitted minor hardware.
* **Five-primitive collision model:**
  * 22 parts (sensors, posts, mid plate, LiDAR mount, electronics) do not collide in simulation;
  * the plate boxes fill holes and cut-outs;
  * the caster is a fixed frictionless sphere with no swivel dynamics, and its 22 mm-wide wheel rim
    extends beyond the sphere laterally.
* **Gazebo:**
  * it runs Fortress from a local `billiebot-sim` image, because the repository has no Gazebo setup;
  * only the LiDAR has a simulated sensor;
  * in-place turning showed 22.7 mm of base translation (wheel-contact compliance, within
    acceptance).
* **Mesh export** is deferred (D-12, decided).
* **Container build:** `billiebot_mission` does not build in `billiebot-dev` (tracked in issue #55), so
  the container launch inventories report its include as unresolved.

## 23. Procedure for a future CAD revision

The pipeline supports both repository architectures. In a **legacy** repository (no operational
`billiebot_description/config/geometry.yaml`), current software values come from the literal xacro
and ROS parameter files. In an **integrated** repository (after `apply`), they come from the
operational `geometry.yaml` (frames with calibration-aware nominal values, drive geometry, the five
collision primitives, per-link inertials, hardware profile) plus `base_driver.yaml` and both Nav2
costmaps; the stored candidate is never used as a substitute. Values that cannot be resolved are
reported as unresolved (check CMP-01 fails), never as zero or a match. A comparison against the
already-applied CAD version reports no changes and an empty apply plan; the lifecycle regression
test (`tests/test_lifecycle.py`) exercises legacy → apply → integrated → new CAD version → apply.

1. Edit the CAD, keeping the connector and plate part names, and create a new **Version**.
2. Update `config/assembly.yaml` (`reference_id`, and move the old id to `previous_reference_ids`),
   or pass `--url`.
3. Run `pipeline --refresh` and `compare-versions`, and review any unexpected changes.
4. Run `scripts/ros_verify_candidate.sh` and `sim/run_sim_tests.sh`, then `pipeline` again. ROS-08,
   ROS-10 and SIM-* are credited only to the exact candidate that was verified.
5. Review the change report (the review gate) and `integration.diff`, and approve with the manifest
   hash.
6. Run `apply --approve-sha256 <hash>`, then `sync-check` and the post-apply regression. Commit on a
   branch and open a PR.
