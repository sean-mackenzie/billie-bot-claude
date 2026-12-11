"""Configuration identity (SW §26.4, §30.5; V2-CFG-004, V2-DEP-004, V2-SAF-022; IF-FILE-01).

Deterministic canonical serialization (JSON, sorted keys, no whitespace, UTF-8, finite numbers
only) hashed with SHA-256. Three identities:

  shared           what both hosts must agree on: registry and schemas, CAD baseline, nominal
                   sources, accepted calibration, site configuration (without host sections), PQR
                   record, and the effective values before host-local overrides
  host             host role, this host's site section and the local temporary-override layer
  motion_relevant  the motion-relevant values (calibration, geometry, envelopes, timing,
                   firmware-bound constants) before overrides; this is what the PQR names

configuration_sha256 combines shared and host. No timestamp of the resolution, machine path or
secret (nor a hash of one) enters any identity.

Nodes read what they need with `load_runtime_identity(directory)`; every generated ROS overlay
also carries `configuration_identity` so that a node can report the identity it loaded.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from typing import Any

FORMAT = "billiebot.configuration_identity/1"
IDENTITY_FILE = "identity.json"


def _check_finite(obj: Any, where: str = "") -> None:
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError(f"non-finite number in identity input at {where or '<root>'}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise ValueError(f"non-string key {k!r} in identity input at {where or '<root>'}")
            _check_finite(v, f"{where}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _check_finite(v, f"{where}[{i}]")


def plain(obj: Any) -> Any:
    """JSON-ready copy: timestamps as ISO 8601 UTC text, tuples as lists."""
    if isinstance(obj, dt.datetime):
        t = obj if obj.tzinfo else obj.replace(tzinfo=dt.timezone.utc)
        return t.astimezone(dt.timezone.utc).isoformat()
    if isinstance(obj, dt.date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [plain(v) for v in obj]
    return obj


def canonical(obj: Any) -> bytes:
    obj = plain(obj)
    _check_finite(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(obj: Any) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def build(shared: dict[str, Any], host: dict[str, Any], motion: dict[str, Any]) -> dict[str, Any]:
    shared, host, motion = plain(shared), plain(host), plain(motion)
    shared_sha = digest(shared)
    host_sha = digest(host)
    return {
        "format": FORMAT,
        "configuration_sha256": digest({"shared": shared_sha, "host": host_sha}),
        "shared_sha256": shared_sha,
        "host_sha256": host_sha,
        "motion_relevant_sha256": digest(motion),
        "shared": shared,
        "host": host,
        "motion_relevant": motion,
    }


def load_runtime_identity(directory: Path) -> dict[str, Any]:
    """What a node reports about the configuration it loaded (V2-CFG-004; RuntimeIdentity fields).

    `directory` is the resolver's output directory (the `effective` directory or its parent).
    """
    d = Path(directory)
    if (d / "effective" / IDENTITY_FILE).exists():
        d = d / "effective"
    ident = json.loads((d / IDENTITY_FILE).read_text(encoding="utf-8"))
    sh = ident["shared"]
    return {
        "configuration_sha256": ident["configuration_sha256"],
        "shared_sha256": ident["shared_sha256"],
        "host_sha256": ident["host_sha256"],
        "motion_relevant_sha256": ident["motion_relevant_sha256"],
        "cad_baseline_tag": sh["cad_baseline"]["tag"],
        "calibration": sh["accepted_calibration"],
        "site_id": sh["site"].get("site_id"),
        "map_identities": sh["site"].get("maps", {}),
        "override_active": ident["status"]["override_active"],
        "motion_relevant_override_active": ident["status"]["motion_relevant_override_active"],
        "qualification": ident["status"]["qualification"],
    }
