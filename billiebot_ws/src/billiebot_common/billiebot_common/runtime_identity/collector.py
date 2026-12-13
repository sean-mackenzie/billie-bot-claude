"""Runtime identity of one host, collected at start-up (SW §30.5; V2-DEP-004, -005; IF-ROS-26).

`collect()` builds the structured start-up identity artifact from authoritative sources only:

  element                       source
  repository_commit/_tag,       this installation's build stamp (build_info; never a runtime checkout)
  source_tree_state
  interface_version             billiebot_interfaces InterfaceVersion constants compiled into this host
  configuration, shared,        the resolved snapshot the launch used (`<effective>/identity.json`), after
  motion identities             recomputing its digests with config.identity.digest (no second algorithm)
                                and comparing with the configuration_identity the node was given
  cad_baseline, calibration,    the same snapshot (shared.cad_baseline, shared.accepted_calibration,
  override_status, map_identity host.override, shared.site.maps)
  qualification                 the snapshot's PQR evaluation (config.pqr.evaluate, INC-1C), carried whole
  motor/sensor_nano_firmware    the firmware deployment record given to the resolver, and ONLY when the
                                data source is PHYSICAL; never a source file, a simulator or a role check
  detector/acoustic models,     SHA-256 of explicitly configured asset files; never a name or a path
  class map
  deployment_profile            not established: no profile manifest exists yet (#97)
  host_software                 operating system, kernel, architecture, Python, ROS distribution, RMW
  system_time                   not established: synchronization is not monitored yet (INC-7)

Statuses: ESTABLISHED (value from the source named), NOT_ESTABLISHED (no authoritative source; the
detail says why), NOT_APPLICABLE (the element does not apply, e.g. no tag on an untagged commit).
Nothing secret, and no hash of a secret, is read or written: the site secrets file is never opened
here, and the snapshot's identity inputs exclude secrets by construction (config.identity).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import re
import stat
from pathlib import Path
from typing import Any, Mapping

from ..config import identity as cfg_identity
from . import build_info

FORMAT = "billiebot.runtime_identity/1"
ESTABLISHED, NOT_ESTABLISHED, NOT_APPLICABLE = "ESTABLISHED", "NOT_ESTABLISHED", "NOT_APPLICABLE"
DATA_SOURCES = ("PHYSICAL", "SIMULATED", "MOCK", "REPLAY")
ASSETS = ("detector_model", "acoustic_model", "acoustic_class_map")
ELEMENTS = ("repository_commit", "repository_tag", "source_tree_state", "deployment_profile", "cad_baseline",
            "motor_nano_firmware", "sensor_nano_firmware", "configuration_identity", "shared_configuration_identity",
            "motion_configuration_identity", "calibration_identity", "override_status", *ASSETS, "map_identity",
            "host_software", "system_time")
HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
SNAPSHOT = "resolved configuration snapshot (identity.json)"


class IdentityError(ValueError):
    pass


def element(status: str, value: str = "", source: str = "", detail: str = "") -> dict[str, str]:
    if status not in (ESTABLISHED, NOT_ESTABLISHED, NOT_APPLICABLE):
        raise ValueError(status)
    if status != ESTABLISHED and value:
        raise ValueError("only an established element carries a value")
    return {"status": status, "value": value, "source": source, "detail": detail}


# ------------------------------------------------------------------------------- snapshot
def load_snapshot(effective_dir: Path, expected_configuration_identity: str | None) -> dict[str, Any]:
    """identity.json of the snapshot, verified: digests recomputed and the node's parameter compared."""
    d = Path(effective_dir)
    if (d / "effective" / cfg_identity.IDENTITY_FILE).exists():
        d = d / "effective"
    try:
        ident = json.loads((d / cfg_identity.IDENTITY_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IdentityError(f"resolved configuration snapshot unreadable: {type(exc).__name__}") from None
    if not isinstance(ident, dict) or ident.get("format") != cfg_identity.FORMAT:
        raise IdentityError("resolved configuration snapshot has an unknown format")
    try:
        shared, host, motion = ident["shared"], ident["host"], ident["motion_relevant"]
        computed = {"shared_sha256": cfg_identity.digest(shared), "host_sha256": cfg_identity.digest(host),
                    "motion_relevant_sha256": cfg_identity.digest(motion)}
        computed["configuration_sha256"] = cfg_identity.digest({"shared": computed["shared_sha256"],
                                                                "host": computed["host_sha256"]})
    except (KeyError, TypeError, ValueError):
        raise IdentityError("resolved configuration snapshot is incomplete") from None
    bad = sorted(k for k, v in computed.items() if ident.get(k) != v)
    if bad:
        raise IdentityError(f"resolved configuration snapshot fails its integrity check: {bad}")
    if expected_configuration_identity is None:
        raise IdentityError("no configuration_identity parameter: the node was not started from a resolution")
    if expected_configuration_identity != ident["configuration_sha256"]:
        raise IdentityError("the snapshot is not the one this launch resolved (configuration_identity differs)")
    if "status" not in ident or "qualification" not in ident["status"]:
        raise IdentityError("resolved configuration snapshot has no status")
    return ident


# ------------------------------------------------------------------------------- elements
def _build_elements(stamp: dict[str, Any] | None) -> dict[str, dict[str, str]]:
    if stamp is None:
        why = ("no build stamp in this installation (symlink or develop install, or not built by setup.py "
               "build_py); a runtime checkout is never used instead")
        return {k: element(NOT_ESTABLISHED, source="build stamp", detail=why)
                for k in ("repository_commit", "repository_tag", "source_tree_state")}
    src = f"build stamp ({stamp.get('stamped_at', 'unknown time')})"
    out = {}
    for k in ("repository_commit", "repository_tag", "source_tree_state"):
        e = stamp[k]
        st = e.get("status")
        if st == build_info.ESTABLISHED and e.get("value"):
            out[k] = element(ESTABLISHED, str(e["value"]), src, str(e.get("detail", "")))
        elif st == "UNTAGGED":
            out[k] = element(NOT_APPLICABLE, source=src, detail="untagged: " + str(e.get("detail", "")))
        else:
            out[k] = element(NOT_ESTABLISHED, source=src, detail=str(e.get("detail", "")) or "not established")
    return out


def _firmware(device: str, data_source: str, status: Mapping[str, Any]) -> dict[str, str]:
    src = "firmware deployment record (resolver input firmware_identity; VO-01)"
    if data_source != "PHYSICAL":
        return element(NOT_ESTABLISHED, source=src, detail=f"data source {data_source}: no physical {device}; "
                       "firmware identity is never taken from source, a simulator or a role check")
    record = status.get("firmware_identity_record")
    if not record:
        return element(NOT_ESTABLISHED, source=src, detail="no firmware deployment record; the firmware has no "
                       "identity command (SW §12.3, HF-18)")
    entry = record.get(device)
    if not entry:
        return element(NOT_ESTABLISHED, source=src, detail=f"the deployment record states the {device} firmware "
                       "identity is not established")
    return element(ESTABLISHED, f"source_commit={entry['source_commit']};build={entry['build']}", src)


def _override(host: Mapping[str, Any]) -> dict[str, str]:
    ov = host.get("override") or {}
    if ov.get("status") != "PRESENT" or not ov.get("active"):
        detail = ""
        if ov.get("status") == "PRESENT":
            detail = f"override record present, no override active (expired at launch: {ov.get('expired_at_launch', [])})"
        return element(ESTABLISHED, "none", SNAPSHOT, detail)
    parts = [f"{pid}: author {o['author']}, reason {o['reason']!r}, expires {o['expires_utc']}"
             + (" [motion-relevant]" if o.get("motion_relevant") else "")
             for pid, o in sorted(ov["active"].items())]
    return element(ESTABLISHED, "active", SNAPSHOT, "; ".join(parts) + f"; record sha256 {ov.get('sha256')}")


def _asset(name: str, path: str | None) -> dict[str, str]:
    src = "SHA-256 of the explicitly configured asset file"
    if not path:
        return element(NOT_ESTABLISHED, source=src, detail=f"no {name} asset configured")
    p = Path(path)
    try:
        st = os.stat(p)
    except OSError:
        return element(NOT_ESTABLISHED, source=src, detail=f"configured {name} asset {p.name!r} not found")
    if not stat.S_ISREG(st.st_mode):
        return element(NOT_ESTABLISHED, source=src, detail=f"configured {name} asset {p.name!r} is not a regular file")
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return element(ESTABLISHED, h.hexdigest(), src, f"{p.name}, {st.st_size} bytes")


def _maps(site: Mapping[str, Any]) -> dict[str, str]:
    if site.get("status") != "ESTABLISHED":
        return element(NOT_ESTABLISHED, source=SNAPSHOT, detail="no site configuration in the resolution")
    maps = site.get("maps") or {}
    if not maps:
        return element(NOT_ESTABLISHED, source=SNAPSHOT, detail=f"site {site.get('site_id')} names no map")
    value = ";".join(f"{mid}:yaml={m['yaml_sha256']},image={m['image_sha256']}" for mid, m in sorted(maps.items()))
    return element(ESTABLISHED, value, SNAPSHOT, f"site {site.get('site_id')}")


def _os_release() -> str:
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.system()


def host_software(env: Mapping[str, str]) -> dict[str, str]:
    value = (f"os={_os_release()};kernel={platform.release()};arch={platform.machine()};"
             f"python={platform.python_version()};ros={env.get('ROS_DISTRO', 'unset')};"
             f"rmw={env.get('RMW_IMPLEMENTATION', 'unset (ROS default)')}")
    return element(ESTABLISHED, value, "host operating system and environment at start-up")


def system_time(now: dt.datetime) -> dict[str, str]:
    plausible = "plausible" if 2026 <= now.year < 2100 else "IMPLAUSIBLE"
    return element(NOT_ESTABLISHED, source="host wall clock",
                   detail=f"wall clock at start-up {now.isoformat()} ({plausible}); synchronization status is not "
                          "monitored yet (INC-7)")


# -------------------------------------------------------------------------------- collect
def collect(effective_dir: Path, *, host: str, data_source: str, configuration_identity: str | None,
            deployment_profile: str = "", assets: Mapping[str, str | None] | None = None,
            interface_version: tuple[str, str] | None = None, stamp: dict[str, Any] | None | bool = True,
            now: dt.datetime | None = None, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The start-up identity artifact. Raises IdentityError for an unusable host, data source or snapshot.

    stamp: True reads this installation's build stamp; a dict or None supplies one (tests).
    interface_version: (VERSION, DEFINITIONS_SHA256); None reads the compiled InterfaceVersion constants.
    """
    if not isinstance(host, str) or not HOST_RE.match(host):
        raise IdentityError("host must be given explicitly: 1-64 characters [A-Za-z0-9_.-]")
    if data_source not in DATA_SOURCES:
        raise IdentityError(f"data_source must be given explicitly as one of {DATA_SOURCES}")
    unknown = set(assets or {}) - set(ASSETS)
    if unknown:
        raise IdentityError(f"unknown assets {sorted(unknown)}")
    now = now or dt.datetime.now(dt.timezone.utc)
    env = os.environ if env is None else env
    snap = load_snapshot(effective_dir, configuration_identity)
    shared, hostpart, status = snap["shared"], snap["host"], snap["status"]
    if interface_version is None:
        from billiebot_interfaces.msg import InterfaceVersion
        interface_version = (InterfaceVersion.VERSION, InterfaceVersion.DEFINITIONS_SHA256)
    st = build_info.load() if stamp is True else stamp

    el: dict[str, dict[str, str]] = dict(_build_elements(st))
    el["deployment_profile"] = element(NOT_ESTABLISHED, source="deployment profile manifest",
                                       detail="no deployment profile manifest exists yet (#97); requested: "
                                              + (deployment_profile or "none"))
    cad = shared["cad_baseline"]
    el["cad_baseline"] = element(ESTABLISHED, str(cad["tag"]), SNAPSHOT, f"commit {cad['commit']}")
    el["motor_nano_firmware"] = _firmware("motor_nano", data_source, status)
    el["sensor_nano_firmware"] = _firmware("sensor_nano", data_source, status)
    el["configuration_identity"] = element(ESTABLISHED, snap["configuration_sha256"], SNAPSHOT,
                                           "verified: digests recomputed, equal to the launch's configuration_identity")
    el["shared_configuration_identity"] = element(ESTABLISHED, snap["shared_sha256"], SNAPSHOT)
    el["motion_configuration_identity"] = element(ESTABLISHED, snap["motion_relevant_sha256"], SNAPSHOT)
    cal = shared["accepted_calibration"]
    el["calibration_identity"] = (element(ESTABLISHED, cal["sha256"], SNAPSHOT, f"baseline {cal.get('baseline_tag')}")
                                  if cal.get("status") == "PRESENT" else
                                  element(NOT_ESTABLISHED, source=SNAPSHOT, detail="no accepted calibration record"))
    el["override_status"] = _override(hostpart)
    for a in ASSETS:
        el[a] = _asset(a, (assets or {}).get(a))
    el["map_identity"] = _maps(shared["site"])
    el["host_software"] = host_software(env)
    el["system_time"] = system_time(now)
    assert set(el) == set(ELEMENTS)
    return {
        "format": FORMAT,
        "host": host,
        "data_source": data_source,
        "startup_time": now.isoformat(),
        "interface_version": {"version": interface_version[0], "definitions_sha256": interface_version[1],
                              "source": "billiebot_interfaces InterfaceVersion constants compiled into this host"},
        "elements": {k: el[k] for k in ELEMENTS},
        "qualification": status["qualification"],
        "build": None if not st else {k: st.get(k) for k in ("stamped_at", "git_version", "detached", "shallow")},
        "scope": ("identity publication only: no cross-host comparison (supervisor, later increment) and no "
                  "persistence (record store, INC-7)"),
    }


def write_artifact(artifact: dict[str, Any], path: Path) -> None:
    """Create the artifact file atomically; never replaces an existing file (FileExistsError)."""
    path = Path(path)
    if os.path.lexists(path):
        raise FileExistsError(str(path))
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(artifact, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.link(tmp, path)
    finally:
        os.unlink(tmp)  # only the temporary name created just above
