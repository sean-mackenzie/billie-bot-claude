# hardware/geometry - CAD-derived engineering reference

Everything in this directory is **generated** by `tools/onshape` (`python -m billiebot_onshape
pipeline`) from an immutable Onshape version. Do not edit by hand; regenerate instead.
Provenance of the current files is in `cad_metadata.yaml`.

| File | Content |
|---|---|
| `cad_metadata.yaml` | Onshape document / version / element, extraction time, extractor version, repository commit, endpoints, config hashes, warnings |
| `connector_inventory.csv` | Every named mate connector in the assembly with classification and owner |
| `extrinsics.csv` | One row per configured frame: pose relative to its ROS parent (mm / deg / quaternion xyzw) and to base_link; blank = unresolved |
| `component_geometry.csv` | Every part occurrence: part-frame dimensions, base_link-aligned extents, wheel/caster radii, mass and its provenance |
| `mass_properties.yaml` | Mass, COM and inertia per part, per URDF link and in total; completeness and supplemental items |
| `sensor_parameters.csv` | Sensor intrinsic / operational parameters read from the repository (not from CAD), with file:line sources |
| `geometry_diff.csv` | Existing software values vs CAD values with severity and proposed action |
| `version_diff.csv` | Previous vs current Onshape version: every occurrence, part box/volume, mass, connector, frame and mate, classified (intended mass correction / unexpected geometry change / unchanged) |
| `sensor_visibility.yaml` | Ray-cast self-occlusion of LiDAR, OAK-D and MLX90640: artificial (URDF visual/collision) vs physical (CAD) |
| `figures/top_view.svg`, `side_view.svg`, `iso_view.svg` | Footprint polygon, chassis plates, five collision primitives, open volume, sensor fields of view |
| `candidate/geometry.yaml` | Candidate operational geometry (schema v2: hardware profile, frames, drive geometry, five collision primitives, visual bodies, CAD inertial model, Nav2 footprint). Not active until approved and applied |
| `candidate/integration.diff` | The complete integration diff (exact bytes `apply` would write) |
| `candidate/approval_manifest.yaml` | SHA-256 of every bound artifact; `approval_sha256` is the value to approve |
| `approved/approval_record.yaml` | Written by `apply` only (absent until a candidate is applied) |

The CSV files import directly into Google Sheets (UTF-8, comma-separated, header row).
