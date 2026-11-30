"""Loading and light schema validation of the pipeline configuration files."""

from __future__ import annotations

import fnmatch
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import CONFIG_SCHEMA_VERSION
from .errors import ConfigError
from .urls import OnshapeRef, make_ref, parse_document_url

CONFIG_FILES = {
    "assembly": "assembly.yaml",
    "frames": "frame_mapping.yaml",
    "validation": "validation.yaml",
    "components": "components.yaml",
    "supplemental": "supplemental_mass.yaml",
    "sensors": "sensor_parameters.yaml",
    "existing": "existing_parameters.yaml",
    "hardware": "hardware_profile.yaml",
}

HARDWARE_STATUSES = {"required", "optional", "excluded"}

VALID_POLICIES = {"full", "axis_only"}
VALID_URDF = {"consumed", "derived", "catalog", "new"}
AXIS_INDEX = {"x": 0, "y": 1, "z": 2}


@dataclass
class FrameSpec:
    connector: str
    ros_frame: str | None
    parent: str | None
    required: bool
    role: str
    component: str
    joint: str | None = None
    orientation_policy: str = "full"
    axis_local: str | None = None
    axis_expected_in_parent: list[float] | None = None
    joint_axis: list[float] | None = None
    expected_relative_to_parent: str | None = None
    expected_relative_to_global: str | None = None
    derive_if_missing: str | None = None
    urdf: str = "catalog"
    occurrence: str | None = None
    existing: dict[str, Any] | None = None
    notes: str = ""
    hardware: str | None = None              # component key in hardware_profile.yaml
    hardware_status: str | None = None       # required | optional | excluded (None: structural frame)

    @property
    def key(self) -> str:
        return self.ros_frame or self.connector

    @property
    def excluded(self) -> bool:
        return self.hardware_status == "excluded"


@dataclass
class Config:
    config_dir: Path
    repo_root: Path
    raw: dict[str, dict[str, Any]]
    frames: list[FrameSpec]
    ref: OnshapeRef
    allow_workspace: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    # convenient accessors ---------------------------------------------------------------------
    @property
    def assembly(self) -> dict[str, Any]:
        return self.raw["assembly"]

    @property
    def validation(self) -> dict[str, Any]:
        return self.raw["validation"]

    @property
    def components(self) -> dict[str, Any]:
        return self.raw["components"]

    @property
    def supplemental(self) -> dict[str, Any]:
        return self.raw["supplemental"]

    @property
    def sensors(self) -> dict[str, Any]:
        return self.raw["sensors"]

    @property
    def existing(self) -> dict[str, Any]:
        return self.raw["existing"]

    @property
    def hardware(self) -> dict[str, Any]:
        return self.raw["hardware"]

    def hardware_components(self, status: str | None = None) -> dict[str, dict[str, Any]]:
        comps = self.hardware.get("components") or {}
        return {k: v for k, v in comps.items() if status is None or v.get("status") == status}

    @property
    def excluded_frames(self) -> set[str]:
        return {f.key for f in self.frames if f.excluded}

    @property
    def client_settings(self) -> dict[str, Any]:
        return dict(self.assembly.get("client") or {})

    @property
    def request_settings(self) -> dict[str, Any]:
        return dict(self.assembly.get("requests") or {})

    def path(self, key: str) -> Path:
        rel = (self.assembly.get("paths") or {}).get(key)
        if not rel:
            raise ConfigError(f"assembly.yaml paths.{key} is not set")
        return (self.repo_root / rel).resolve()

    def tol(self, section: str, name: str) -> float:
        try:
            return float(self.validation[section][name])
        except (KeyError, TypeError, ValueError):
            raise ConfigError(f"validation.yaml is missing numeric {section}.{name}") from None

    def frame_by_ros(self, ros_frame: str) -> FrameSpec | None:
        return next((f for f in self.frames if f.ros_frame == ros_frame), None)

    def frame_by_connector(self, connector: str) -> FrameSpec | None:
        return next((f for f in self.frames if f.connector == connector), None)


# --------------------------------------------------------------------------------------------


def find_repo_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / ".git").exists() and (candidate / "billiebot_ws").exists():
            return candidate
    # Fall back to the location of this package: <repo>/tools/onshape/billiebot_onshape
    pkg_root = Path(__file__).resolve().parents[3]
    if (pkg_root / "billiebot_ws").exists():
        return pkg_root
    raise ConfigError("could not locate the BillieBot repository root; pass --repo-root")


def default_config_dir(repo_root: Path) -> Path:
    return repo_root / "tools" / "onshape" / "config"


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"configuration file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path.name}: invalid YAML: {exc}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: top level must be a mapping")
    version = data.get("schema_version")
    if version != CONFIG_SCHEMA_VERSION:
        raise ConfigError(f"{path.name}: schema_version {version!r} is not supported (expected {CONFIG_SCHEMA_VERSION})")
    return data


def _vec3(value: Any, where: str) -> list[float] | None:
    if value is None:
        return None
    if not (isinstance(value, (list, tuple)) and len(value) == 3):
        raise ConfigError(f"{where} must be a list of three numbers")
    try:
        return [float(v) for v in value]
    except (TypeError, ValueError):
        raise ConfigError(f"{where} must be numeric") from None


def _parse_frames(data: dict[str, Any]) -> list[FrameSpec]:
    entries = data.get("frames")
    if not isinstance(entries, list) or not entries:
        raise ConfigError("frame_mapping.yaml: 'frames' must be a non-empty list")
    specs: list[FrameSpec] = []
    seen_connectors: set[str] = set()
    seen_ros: set[str] = set()
    for idx, entry in enumerate(entries):
        where = f"frame_mapping.yaml frames[{idx}]"
        if not isinstance(entry, dict) or not entry.get("connector"):
            raise ConfigError(f"{where}: 'connector' is required")
        connector = str(entry["connector"])
        if connector in seen_connectors:
            raise ConfigError(f"{where}: connector {connector!r} is mapped more than once")
        seen_connectors.add(connector)
        ros_frame = entry.get("ros_frame")
        if ros_frame:
            if ros_frame in seen_ros:
                raise ConfigError(f"{where}: ROS frame {ros_frame!r} is mapped more than once")
            seen_ros.add(ros_frame)
        policy = entry.get("orientation_policy", "full")
        if policy not in VALID_POLICIES:
            raise ConfigError(f"{where}: orientation_policy must be one of {sorted(VALID_POLICIES)}")
        axis = entry.get("axis") or {}
        axis_local = axis.get("local")
        if policy == "axis_only":
            if axis_local not in AXIS_INDEX:
                raise ConfigError(f"{where}: axis_only requires axis.local in x|y|z")
            if axis.get("expected_in_parent") is None:
                raise ConfigError(f"{where}: axis_only requires axis.expected_in_parent")
        urdf = entry.get("urdf", "catalog")
        if urdf not in VALID_URDF:
            raise ConfigError(f"{where}: urdf must be one of {sorted(VALID_URDF)}")
        specs.append(
            FrameSpec(
                connector=connector,
                ros_frame=ros_frame,
                parent=entry.get("parent"),
                required=bool(entry.get("required", False)),
                role=str(entry.get("role", "reference")),
                component=str(entry.get("component", connector)),
                joint=entry.get("joint"),
                orientation_policy=policy,
                axis_local=axis_local,
                axis_expected_in_parent=_vec3(axis.get("expected_in_parent"), f"{where}.axis.expected_in_parent"),
                joint_axis=_vec3(entry.get("joint_axis"), f"{where}.joint_axis"),
                expected_relative_to_parent=entry.get("expected_relative_to_parent"),
                expected_relative_to_global=entry.get("expected_relative_to_global"),
                derive_if_missing=entry.get("derive_if_missing"),
                urdf=urdf,
                occurrence=entry.get("occurrence"),
                existing=entry.get("existing"),
                notes=str(entry.get("notes", "") or ""),
                hardware=entry.get("hardware"),
            )
        )
    known = {s.ros_frame for s in specs if s.ros_frame}
    for spec in specs:
        if spec.parent is not None and spec.parent not in known:
            raise ConfigError(f"frame_mapping.yaml: parent {spec.parent!r} of {spec.connector!r} is not a mapped ROS frame")
    roots = [s for s in specs if s.parent is None]
    if len(roots) != 1:
        raise ConfigError("frame_mapping.yaml: exactly one frame must have parent: null (the base frame)")
    return specs


def _apply_hardware_profile(frames: list[FrameSpec], profile: dict[str, Any]) -> None:
    """Attach each frame's hardware component and status (explicit `hardware` key or the
    component's `frames` list). Frames of an excluded component are never required."""
    comps = profile.get("components")
    if not isinstance(comps, dict) or not comps:
        raise ConfigError("hardware_profile.yaml: 'components' must be a non-empty mapping")
    owner: dict[str, str] = {}
    for key, comp in comps.items():
        status = (comp or {}).get("status")
        if status not in HARDWARE_STATUSES:
            raise ConfigError(f"hardware_profile.yaml: components.{key}.status must be one of {sorted(HARDWARE_STATUSES)}")
        if status == "excluded" and not comp.get("reason"):
            raise ConfigError(f"hardware_profile.yaml: excluded component {key!r} needs a 'reason'")
        for frame in comp.get("frames") or []:
            if frame in owner and owner[frame] != key:
                raise ConfigError(f"hardware_profile.yaml: frame {frame!r} listed under {owner[frame]!r} and {key!r}")
            owner[frame] = key
    for spec in frames:
        listed = owner.get(spec.key)
        if spec.hardware and listed and spec.hardware != listed:
            raise ConfigError(f"frame {spec.key!r}: frame_mapping hardware {spec.hardware!r} disagrees with hardware_profile ({listed!r})")
        spec.hardware = spec.hardware or listed
        if spec.hardware is not None:
            if spec.hardware not in comps:
                raise ConfigError(f"frame {spec.key!r}: unknown hardware component {spec.hardware!r}")
            spec.hardware_status = comps[spec.hardware]["status"]
            if spec.hardware_status == "excluded":
                spec.required = False
            elif spec.hardware_status == "optional":
                spec.required = False
    excluded = {s.key for s in frames if s.excluded}
    for spec in frames:
        if spec.parent in excluded and not spec.excluded:
            raise ConfigError(f"frame {spec.key!r} is a child of excluded frame {spec.parent!r} but is not excluded itself")


def load_config(
    config_dir: Path | None = None,
    repo_root: Path | None = None,
    url: str | None = None,
    allow_workspace: bool = False,
    base_url_env: str | None = None,
) -> Config:
    repo_root = (repo_root or find_repo_root()).resolve()
    config_dir = (config_dir or default_config_dir(repo_root)).resolve()
    raw = {key: _load_yaml(config_dir / name) for key, name in CONFIG_FILES.items()}
    frames = _parse_frames(raw["frames"])
    _apply_hardware_profile(frames, raw["hardware"])

    onshape = raw["assembly"].get("onshape") or {}
    if url:
        ref = parse_document_url(url)
    else:
        base = base_url_env if base_url_env is not None else os.environ.get("ONSHAPE_BASE_URL")
        ref = make_ref(
            base or onshape.get("base_url", "https://cad.onshape.com"),
            str(onshape.get("document_id", "")),
            str(onshape.get("reference_type", "")),
            str(onshape.get("reference_id", "")),
            str(onshape.get("element_id", "")),
        )
    require_immutable = bool(onshape.get("require_immutable_version", True))
    if require_immutable and ref.wvm != "v" and not allow_workspace:
        raise ConfigError(
            f"the configured reference is '{ref.wvm}' (not an immutable version 'v'). Geometry baselines "
            "must come from an immutable Onshape Version; pass --allow-workspace only for exploratory runs."
        )
    return Config(config_dir=config_dir, repo_root=repo_root, raw=raw, frames=frames, ref=ref, allow_workspace=allow_workspace)


def rel_path(path: Path, root: Path) -> str:
    """Path relative to the repository root when inside it, else absolute (e.g. tmp outputs)."""
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(Path(path).resolve())


def glob_match(name_path: str, pattern: str) -> bool:
    return fnmatch.fnmatchcase(name_path, pattern)


def first_rule(rules: list[dict[str, Any]], name_path: str, field_name: str, default: Any = None) -> Any:
    for rule in rules or []:
        if glob_match(name_path, str(rule.get("match", ""))):
            return rule.get(field_name, default)
    return default


def git_commit(repo_root: Path) -> dict[str, Any]:
    """Repository commit identifier for provenance (best effort, never fatal)."""
    def run(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=repo_root, capture_output=True, text=True, timeout=10, check=True).stdout.strip()

    try:
        commit = run("rev-parse", "HEAD")
        branch = run("rev-parse", "--abbrev-ref", "HEAD")
        dirty = bool(run("status", "--porcelain", "--untracked-files=no"))
        return {"commit": commit, "branch": branch, "dirty_tracked_files": dirty}
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "branch": None, "dirty_tracked_files": None}
