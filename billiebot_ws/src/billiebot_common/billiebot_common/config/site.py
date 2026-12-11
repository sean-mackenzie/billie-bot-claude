"""Site configuration layer (SW §26.6; V2-CFG-010, V2-DAT-020, V2-OPS-010).

The site file may be tracked (OQ-04). It names a separate secrets file (`<name>.secrets.yaml`,
beside the site file) that must be local: ignored by Git and neither tracked nor staged, checked
against the real Git index (`local_files`), not only by its name. Its content is checked for shape
only. No secret value is ever returned, logged, written to an output or included in an identity
(nor a hash of one); error messages name keys, never values.
"""

from __future__ import annotations

import copy
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from . import local_files, strict_yaml
from .schema import Schema

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "site.schema.yaml"
SECRETS_ABSENT, SECRETS_PRESENT = "ABSENT", "PRESENT"


class SiteError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("site configuration invalid:\n  " + "\n  ".join(errors))
        self.errors = errors


@dataclass
class SiteResult:
    site_id: str
    shared: dict[str, Any]                 # site content shared by all hosts (no `hosts`)
    host: dict[str, Any] | None            # this host's section
    budgets: dict[str, float]              # registry id -> value [s]
    map_identities: dict[str, dict[str, str]]
    placeholders: list[str] = field(default_factory=list)
    secrets_status: str = SECRETS_ABSENT

    @property
    def qualified_for_missions(self) -> bool:
        return not self.placeholders


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _inside(root: Path, rel: str) -> Path | None:
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts:
        return None
    return root / Path(*p.parts)


def check_change_classes(schema: Schema) -> list[str]:
    """Every top-level section has a change class; only mission budgets may be RQ; none is EA."""
    errs = []
    classes = schema.doc.get("change_classes", {})
    for k in schema.doc["root"]["fields"]:
        if k in ("schema_version", "site_id", "illustrative"):
            continue
        c = classes.get(k)
        if c not in ("RT", "RS", "RQ"):
            errs.append(f"site schema: section {k!r} has change class {c!r} (allowed RT, RS; RQ only for mission budgets)")
        elif c == "RQ" and k != "mission_budgets":
            errs.append(f"site schema: section {k!r} is RQ; only mission budgets may be requalification-class")
    return errs


def _check_secrets(site_dir: Path, spec: dict[str, Any], errors: list[str]) -> str:
    path = site_dir / spec["file"]
    if not path.exists() and not path.is_symlink():
        return SECRETS_ABSENT
    local = local_files.check_local_file(path, suffix=".secrets.yaml", label=spec["file"], what="secrets file")
    if local:
        errors.extend(local)
        return SECRETS_ABSENT
    if not path.is_file():
        errors.append(f"secrets file {spec['file']}: not a readable file")
        return SECRETS_ABSENT
    try:
        doc = strict_yaml.load(path, spec["file"])
    except ValueError:
        errors.append(f"secrets file {spec['file']}: not valid YAML")  # the parser message may quote content
        return SECRETS_ABSENT
    if not isinstance(doc, dict):
        errors.append(f"secrets file {spec['file']}: must be a mapping of the declared keys")
        return SECRETS_ABSENT
    for k in doc:
        if k not in spec["keys"]:
            errors.append(f"secrets file {spec['file']}: unknown key {str(k)[:48]!r}")
    for k in spec["keys"]:
        if k not in doc:
            errors.append(f"secrets file {spec['file']}: missing key {k!r}")
        elif not (isinstance(doc[k], str) and doc[k].strip()):
            errors.append(f"secrets file {spec['file']}: key {k!r} must be a non-empty text")
    return SECRETS_PRESENT


def load_site(site_file: Path, config_root: Path, reg: dict[str, Any], host_role: str) -> SiteResult:
    site_file = Path(site_file)
    schema = Schema.load(SCHEMA_PATH)
    errors = check_change_classes(schema)
    doc = strict_yaml.load(site_file, site_file.name)
    errors += schema.validate(doc)
    if errors:
        raise SiteError(errors)
    if doc["illustrative"]:
        raise SiteError([f"{site_file.name}: illustrative/template site files cannot be used"])
    placeholders: list[str] = []
    if doc["network"]["multicast"]:
        errors.append("network.multicast must be false: DDS peers are static (V2-OPS-010)")
    hosts = [p["host"] for p in doc["network"]["dds_peers"]]
    if len(hosts) != len(set(hosts)):
        errors.append("network.dds_peers: a host is listed twice")
    try:
        import zoneinfo
        zoneinfo.ZoneInfo(doc["time_zone"])
    except Exception:  # noqa: BLE001 - any failure means the zone is unusable
        errors.append(f"time_zone: {doc['time_zone']!r} is not a known IANA time zone")

    map_ids: dict[str, dict[str, str]] = {}
    for mid, m in doc["maps"].items():
        if m.get("placeholder"):
            placeholders.append(f"maps.{mid}")
        yaml_path = _inside(config_root, m["yaml"])
        if yaml_path is None or not yaml_path.is_file():
            errors.append(f"maps.{mid}: map file {m['yaml']!r} not found under the configuration root")
            continue
        if sha256_file(yaml_path) != m["yaml_sha256"]:
            errors.append(f"maps.{mid}: map identity mismatch: {m['yaml']} does not match yaml_sha256")
        try:
            image = strict_yaml.load(yaml_path, m["yaml"]).get("image")
            image_path = yaml_path.parent / image
            if sha256_file(image_path) != m["image_sha256"]:
                errors.append(f"maps.{mid}: map identity mismatch: image {image} does not match image_sha256")
        except (OSError, AttributeError, TypeError, ValueError):
            errors.append(f"maps.{mid}: the map image named in {m['yaml']} cannot be read")
        map_ids[mid] = {"yaml_sha256": m["yaml_sha256"], "image_sha256": m["image_sha256"]}

    patterns = doc.get("scan_patterns", {})
    used_maps = set()
    for rid, r in doc["routes"].items():
        if r.get("placeholder"):
            placeholders.append(f"routes.{rid}")
        if r["map_id"] not in doc["maps"]:
            errors.append(f"routes.{rid}: map_id {r['map_id']!r} is not a declared map identity")
        used_maps.add(r["map_id"])
        names = [w["name"] for w in r["waypoints"]]
        if len(names) != len(set(names)):
            errors.append(f"routes.{rid}: waypoint names must be unique")
        for w in r["waypoints"]:
            if w.get("scan_pattern") and w["scan_pattern"] not in patterns:
                errors.append(f"routes.{rid}.{w['name']}: unknown scan pattern {w['scan_pattern']!r}")
    for zid, z in doc.get("report_zones", {}).items():
        if z.get("placeholder"):
            placeholders.append(f"report_zones.{zid}")
        if z["map_id"] not in doc["maps"]:
            errors.append(f"report_zones.{zid}: map_id {z['map_id']!r} is not a declared map identity")
        if any(not all(math.isfinite(c) for c in pt) for pt in z["polygon"]):
            errors.append(f"report_zones.{zid}: polygon coordinates must be finite")
    for mid in sorted(used_maps):
        if mid not in doc["degraded_monitoring"]:
            errors.append(f"degraded_monitoring: no policy for map {mid!r}, which routes use")
    for mid in doc["degraded_monitoring"]:
        if mid not in doc["maps"]:
            errors.append(f"degraded_monitoring.{mid}: not a declared map identity")

    budgets: dict[str, float] = {}
    for name, q in doc["mission_budgets"].items():
        pid = f"mission.{name}"
        spec = reg["parameters"].get(pid)
        if spec is None or not spec.get("site_settable"):
            errors.append(f"mission_budgets.{name}: not a site-settable registry parameter")
            continue
        lo, hi = spec["range"]
        if not (lo <= q["value"] <= hi):
            errors.append(f"mission_budgets.{name}: {q['value']} s is outside the tracked bounds [{lo}, {hi}] s ({pid})")
        budgets[pid] = float(q["value"])

    for aid, a in doc.get("assets", {}).items():
        p = _inside(config_root, a["file"])
        if p is None or not p.is_file():
            errors.append(f"assets.{aid}: file {a['file']!r} not found under the configuration root")
        elif sha256_file(p) != a["sha256"]:
            errors.append(f"assets.{aid}: identity mismatch: {a['file']} does not match sha256")

    secrets_status = _check_secrets(site_file.parent, doc["secrets"], errors)
    if errors:
        raise SiteError(errors)
    shared = copy.deepcopy({k: v for k, v in doc.items() if k != "hosts"})
    host = copy.deepcopy(doc.get("hosts", {}).get(host_role))
    return SiteResult(doc["site_id"], shared, host, budgets, map_ids, placeholders, secrets_status)
