"""Configuration identity (SW §26.4, §30.5; V2-CFG-004, V2-DEP-004, V2-SAF-022; IF-FILE-01).

Deterministic canonical serialization (JSON, sorted keys, no whitespace, UTF-8, finite numbers
only) hashed with SHA-256. The identities and what they are for:

  shared_sha256    COMPATIBILITY between hosts. Everything both hosts must agree on: registry and
                   schemas, CAD baseline, nominal sources, accepted calibration, site configuration
                   (without host sections), PQR record, the base values (before overrides) and the
                   EFFECTIVE values after the active, unexpired temporary overrides. Every registry
                   parameter is robot-wide, so an override changes the shared identity even though
                   the override file is local: a parameter is not host-local because its override
                   is. Two hosts whose effective values differ (an override on one host only, or
                   different override values) therefore have different shared identities; equal
                   overrides on both hosts give equal shared identities.
  host_sha256      LEGITIMATE host differences: host role, this host's site section and the
                   provenance of the local override layer (record digest, author, reason, times,
                   overrides that had expired at launch). These may differ without incompatibility.
  motion_relevant_sha256
                   QUALIFICATION association: the motion-relevant values (calibration, geometry,
                   envelopes, timing, firmware-bound constants) BEFORE overrides. This is what the
                   PQR names (SW §23.9). An active override is checked against the PQR separately:
                   one the record permits keeps the association, any other breaks it. The PQR file
                   is not an input of this identity (ICP §17.8).

configuration_sha256 combines shared and host: it names exactly what one host loaded.

Expected use by the supervisor (later increment; not implemented here): equal shared_sha256 on the
Jetson and the Pi is the cross-host configuration-compatibility check (V2-CFG-004, alongside the
condition C7 checks); a difference is an incompatibility whatever the hosts' host_sha256. host_sha256 is reported, never compared.
motion_relevant_sha256 plus the active override list is matched against the PQR (C6). Override
expiry during operation is a separate condition (V2-CFG-012; `overrides.OverrideExpiryMonitor`).

No timestamp of the resolution, machine path or secret (nor a hash of one) enters any identity.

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


def snapshot_digest(ident: dict[str, Any]) -> str:
    """SHA-256 of the COMPLETE resolved snapshot: identity.json as the resolver writes it, identities
    and status (qualification, firmware deployment record, constraints, gates, warnings) together.

    It is not an identity input and leaves configuration_sha256, shared_sha256, host_sha256 and
    motion_relevant_sha256 unchanged. The launch computes it from its own in-memory resolution and
    passes it to the consumer beside the snapshot (launch_support.resolve_for_launch_with_snapshot),
    so that a snapshot modified or replaced after resolution - status included - is detected. It
    detects accidental or unauthorized modification of the snapshot; it is not a signature and proves
    nothing against someone able to replace both the snapshot and the launch's parameters. Site
    secrets are never part of a snapshot (only their status is), so none is hashed here.
    """
    return digest(json.loads(json.dumps(ident, sort_keys=True, ensure_ascii=False)))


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
