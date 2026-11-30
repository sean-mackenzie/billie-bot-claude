"""Pure computation from raw Onshape data + configuration to a complete extraction result."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np

from .assembly import AssemblyModel
from .collision import CollisionModel, build_collision_model
from .config import Config
from .existing import ExistingValue, existing_parameters, frame_pose, load_operational_geometry, operational_frame
from .fetch import RawData
from .frames import FrameResult, InventoryRow, connector_inventory, resolve_frames, transform_to_base
from .geometry import ComponentRecord, Mobility, build_components, derive_mobility
from .inertial import identify_conventions
from .mass import MassSummary, aggregate, annotate_mass
from .sensors import SensorParamRow, build_sensor_catalog
from .transforms import TransformError


@dataclass
class Extraction:
    config: Config
    raw: RawData
    model: AssemblyModel
    frames: dict[str, FrameResult]
    inventory: list[InventoryRow]
    components: list[ComponentRecord]
    mobility: Mobility | None
    mass: MassSummary | None
    sensor_params: list[SensorParamRow]
    existing_frames: dict[str, ExistingValue | None]
    existing_params: dict[str, list[ExistingValue]]
    cad_quantities: dict[str, float | int | None]
    T_B_G: np.ndarray | None
    problems: list[str] = field(default_factory=list)
    collision: CollisionModel | None = None
    inertia_conventions: dict | None = None
    # Current software architecture: "legacy" (no operational geometry.yaml) or "integrated".
    repo_mode: str = "legacy"
    operational_geometry: dict | None = None
    operational_problem: str | None = None


def cad_quantities(frames: dict[str, FrameResult]) -> dict[str, float | int | None]:
    out: dict[str, float | int | None] = {"oakd_stereo_baseline_mm": None, "mic_count": None,
                                         "mic_square_side_mm": None, "mic_diagonal_mm": None}
    left, right = frames.get("oakd_left_optical"), frames.get("oakd_right_optical")
    if left and right and left.pose_base and right.pose_base and left.present_in_cad and right.present_in_cad:
        out["oakd_stereo_baseline_mm"] = round(float(np.linalg.norm(left.pose_base.xyz_m - right.pose_base.xyz_m)) * 1000.0, 3)
    mics = [frames[k].pose_base.xyz_m for k in ("mic_0", "mic_1", "mic_2", "mic_3")
            if k in frames and frames[k].present_in_cad and frames[k].pose_base is not None]
    out["mic_count"] = len(mics) if mics else None
    if len(mics) == 4:
        d = sorted(float(np.linalg.norm(a - b)) for a, b in itertools.combinations(mics, 2))
        out["mic_square_side_mm"] = round(float(np.mean(d[:4])) * 1000.0, 3)
        out["mic_diagonal_mm"] = round(float(np.mean(d[4:])) * 1000.0, 3)
    return out


def compute_extraction(raw: RawData, config: Config) -> Extraction:
    if raw.assembly is None:
        raise ValueError("raw data has no assembly definition")
    part_names = {}
    for el, names in raw.feature_names.items():
        part_names[(el.document_id, el.element_id, el.configuration)] = names
    model = AssemblyModel.from_definition(raw.assembly, part_names)
    frames = resolve_frames(model, config)
    inventory = connector_inventory(model, config)
    problems = list(model.problems)

    base_frame = config.raw["frames"].get("global", {}).get("base_frame", "base_link")
    try:
        T_B_G = transform_to_base(frames, base_frame)
    except TransformError as exc:
        T_B_G = None
        problems.append(str(exc))

    components: list[ComponentRecord] = []
    mobility = mass = collision = conventions = None
    if T_B_G is not None:
        components = build_components(model, raw, config, T_B_G)
        annotate_mass(components, raw, config)
        mobility = derive_mobility(components, frames, config)
        mass = aggregate(components, frames, raw, config, T_B_G)
        collision = build_collision_model(components, frames, mobility, raw.body_details, config)
        conventions = identify_conventions(components, mass.onshape_assembly)

    quantities = cad_quantities(frames)
    sensor_params = build_sensor_catalog(config.repo_root, config.sensors, quantities)
    operational, operational_problem = load_operational_geometry(config.repo_root)
    integrated = operational is not None or operational_problem is not None
    if integrated:
        # Current software values come from the operational geometry.yaml (the xacro reads it).
        existing_frames = {spec.key: (operational_frame(config.repo_root, operational, spec.ros_frame)
                                      if operational is not None and spec.ros_frame else None) for spec in config.frames}
    else:
        existing_frames = {spec.key: (frame_pose(config.repo_root, spec.existing) if spec.existing else None) for spec in config.frames}
    existing_params = existing_parameters(config.repo_root, config.existing, (operational or {}) if integrated else None)
    return Extraction(
        config=config, raw=raw, model=model, frames=frames, inventory=inventory, components=components,
        mobility=mobility, mass=mass, sensor_params=sensor_params, existing_frames=existing_frames,
        existing_params=existing_params, cad_quantities=quantities, T_B_G=T_B_G, problems=problems,
        collision=collision, inertia_conventions=conventions,
        repo_mode="integrated" if integrated else "legacy", operational_geometry=operational, operational_problem=operational_problem,
    )
