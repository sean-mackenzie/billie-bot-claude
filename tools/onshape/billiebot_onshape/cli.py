"""Command-line interface: billiebot-onshape {check,discover,extract,validate,compare,generate,pipeline,apply,sync-check}.

The default behaviour of every command is read-only with respect to the active BillieBot ROS
configuration. Only `apply` with a matching `--approve-sha256` writes operational files.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import logging
import sys
from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .client import OnshapeClient
from .compare import compare
from .config import Config, load_config, rel_path
from .errors import ApplyRefused, BillieBotOnshapeError
from .extraction import Extraction, compute_extraction
from .fetch import Fetcher, RawData
from .generate import (
    GEOMETRY_FILENAME,
    build_candidate,
    dump_yaml,
    effective_drive,
    plan_apply,
    sha256_text,
    validate_geometry_schema,
    write_changes,
)
from .reports import (
    change_report,
    validation_report,
    write_catalogs,
    write_diff,
    write_metadata,
    write_text,
)
from .manifest import DIFF_FILENAME, MANIFEST_FILENAME, binding_differences, build_manifest, dump_manifest, integration_diff
from .model_checks import collision_checks, existing_checks, hardware_checks, mass_model_checks, navigation_checks, noir_runtime_checks, urdf_checks
from .ros_check import container_result, launch_inventory_result, run_ros_checks, sim_results
from .validation import FAIL, NA, PASS, WARN, Check, integration_ready, run_validation, summarize

# Checks that are verified against the exact staged candidate but must not feed back into the
# candidate text (their fingerprint covers it): the container result gates `apply`; Gazebo
# results are reported as a separate readiness class.
GATE_CHECKS = ("ROS-08", "ROS-10", "NAV-09")

LOG = logging.getLogger("billiebot_onshape")

VALIDATION_REPORT = "BILLIEBOT_CAD_GEOMETRY_VALIDATION_REPORT.md"
CHANGE_REPORT = "BILLIEBOT_CAD_GEOMETRY_CHANGE_REPORT.md"

# Engineering decision log (system-owner review of 2026-11-30). Engineering approval of a nominal
# value is NOT a physical validation; the "validation" column states what remains outstanding.
DECISIONS = [
    ("D-1", "base_footprint", "APPROVED", "Fixed child of base_link at (0, 0, -0.034) m, rpy 0. odom -> base_link stays owned by the EKF; "
     "nominal ground plane for the planar robot (not a dynamic ground projection).", "Implemented in candidate.",
     "None required beyond the ROS/TF checks."),
    ("D-2", "NoIR camera", "APPROVED (excluded)", "Pi Camera 3 NoIR intentionally removed from the hardware baseline; absence from CAD is correct. "
     "Frames NOT APPLICABLE; not written to geometry.yaml; disabled by default in description and bringup; legacy software retained "
     "(opt-in use_noir:=true, isolated legacy pose).", "Implemented in candidate.", "n/a"),
    ("D-3", "Drive geometry", "APPROVED", "Nominal CAD: wheel radius 0.034 m (both), width 0.026 m, separation 0.310 m (y = +/-0.155 m). "
     "Joint axes unchanged (positive = forward rolling).", "Implemented in candidate (description, base_driver.yaml, Gazebo diff drive).",
     "Effective radius / separation by floor calibration (CAL-ODOM-01/02)."),
    ("D-4", "Nav2 footprint", "APPROVED", "CAD polygon replaces the 0.18 m circle in both costmaps; raw physical polygon + explicit "
     "footprint_padding 0.01 m.", "Implemented in candidate.", "Navigation behaviour on the robot (commissioning)."),
    ("D-5", "Inertial model", "APPROVED", "Nominal CAD-based inertials replace the placeholders; PD board 0.060 kg and hub 0.030 kg each "
     "corrected in CAD; omitted minor hardware accepted as approximation (no invented mass).", "Implemented in candidate.",
     "As-built mass / COM (CAL-MASS-01); simulated vs physical dynamics (CAL-DYN-01)."),
    ("D-6", "Caster", "APPROVED (owner-confirmed r = 12 mm)", "Sphere r 0.012 m at (0.240, 0, -0.022) m; lowest point on the -0.034 m plane; "
     "frictionless (existing tunable mu1 = mu2 = 0).", "Implemented in candidate.", "Caster behaviour on the floor (CAL-DYN-01)."),
    ("D-7", "Collision model", "APPROVED (five primitives)", "Two chassis plate boxes from the named CAD parts, two wheel cylinders, one caster "
     "sphere; no all-enclosing box; plate visuals instead of the chassis envelope box.", "Implemented in candidate.",
     "Gazebo smoke tests (SIM-*); additional primitives need separate approval."),
    ("D-8", "Camera extrinsics", "APPROVED (owner-confirmed 5 deg pitch)", "OAK-D Lite and MLX90640 nominal CAD poses, both pitched 5 deg down "
     "as built; standard optical frames derived once.", "Implemented in candidate.", "Optical boresight / extrinsic calibration (CAL-CAM-01, CAL-THERM-01)."),
    ("D-9", "IMU mounting", "APPROVED (owner-confirmed yaw -90 deg)", "Nominal CAD imu_link pose; firmware / bridge / EKF conventions reviewed "
     "(no double rotation). IMU fusion stays disabled.", "Implemented in candidate (use_imu default false unchanged).",
     "Data-axis / sign verification (CAL-IMU-01)."),
    ("D-10", "Legacy sensor macros", "APPROVED", "thermal.xacro describes the 55 deg MLX90640 (BAB); mic_array.xacro the XVF3800; dimensions "
     "from CAD, mass in the CAD chassis inertial.", "Implemented in candidate.", "n/a"),
    ("D-11", "DWB collision critic", "APPROVED", "DWB FollowPath uses ObstacleFootprint (dwb_critics::ObstacleFootprintCritic, scale 0.02 = the "
     "tuned BaseObstacle weight) instead of BaseObstacle; BaseObstacle removed so obstacle cost is not double counted. Polygon, padding "
     "and inflation unchanged.", "Implemented in candidate nav2_params.yaml (NAV-08); loading verified in ROS 2 Humble (NAV-09).",
     "Obstacle-rejection behaviour of the running controller (not executed); navigation on the robot."),
    ("D-12", "Mesh export", "DEFERRED (not a blocker)", "Detailed STL meshes deferred: the export host cad-usw2.onshape.com would need the "
     "API key (second origin), which is not authorised. Mesh probe (mesh-check), secure client and tests retained.",
     "Not implemented by decision.", "n/a"),
]


# --------------------------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo-root", type=Path, help="BillieBot repository root (default: auto-detect)")
    common.add_argument("--config-dir", type=Path, help="configuration directory (default: tools/onshape/config)")
    common.add_argument("--url", help="version-specific Onshape assembly URL (overrides assembly.yaml)")
    common.add_argument("--allow-workspace", action="store_true", help="permit a mutable workspace reference (exploratory only)")
    common.add_argument("--offline", action="store_true", help="use only the local response cache; no network, no credentials")
    common.add_argument("--refresh", action="store_true", help="re-download responses even if cached")
    common.add_argument("--output-dir", type=Path, help="catalog output directory (default: hardware/geometry)")
    common.add_argument("--docs-dir", type=Path, help="report directory (default: docs/md)")
    common.add_argument("-v", "--verbose", action="store_true", help="verbose diagnostics (credentials are always redacted)")

    p = argparse.ArgumentParser(prog="billiebot-onshape", description="BillieBot read-only Onshape CAD-to-ROS geometry pipeline")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", parents=[common], help="verify credentials and read access to the configured assembly")
    sub.add_parser("discover", parents=[common], help="list occurrences and named mate connectors")
    sub.add_parser("extract", parents=[common], help="extract geometry and write the catalogs")
    sub.add_parser("validate", parents=[common], help="validate the extraction and write the validation report")
    sub.add_parser("compare", parents=[common], help="compare CAD geometry with the current software and write the change report")
    g = sub.add_parser("generate", parents=[common], help="generate the candidate geometry.yaml (never the active one)")
    g.add_argument("--dry-run", action="store_true", help="print the candidate instead of writing it")
    pl = sub.add_parser("pipeline", parents=[common], help="discover + extract + validate + compare + generate")
    pl.add_argument("--dry-run", action="store_true", help="compute and report, but write nothing")
    a = sub.add_parser("apply", parents=[common], help="dry-run (default) or apply an approved candidate to the ROS packages")
    a.add_argument("--approve-sha256", help="approval_sha256 of the reviewed approval manifest (change report, section 'Approval gate')")
    r = sub.add_parser("rollback", parents=[common], help="restore the files changed by an apply (from its backup record)")
    r.add_argument("--record", type=Path, required=True, help="apply_record.yaml written by apply")
    sub.add_parser("sync-check", parents=[common], help="verify base_driver.yaml / nav2_params.yaml match the operational geometry.yaml")
    cv = sub.add_parser("compare-versions", parents=[common], help="compare the configured version with a previous immutable version (cache only)")
    cv.add_argument("--previous-url", help="version URL of the previous baseline (default: assembly.yaml previous_reference_ids[0])")
    sub.add_parser("mesh-check", parents=[common], help="probe STL export feasibility without forwarding credentials")
    return p


def _config(args) -> Config:
    cfg = load_config(config_dir=args.config_dir, repo_root=args.repo_root, url=args.url, allow_workspace=args.allow_workspace)
    if args.output_dir:
        cfg.raw["assembly"]["paths"]["output_dir"] = str(args.output_dir.resolve())
        cfg.raw["assembly"]["paths"]["candidate_dir"] = str((args.output_dir / "candidate").resolve())
    if args.docs_dir:
        cfg.raw["assembly"]["paths"]["docs_dir"] = str(args.docs_dir.resolve())
    return cfg


def _client(cfg: Config) -> OnshapeClient:
    cs = cfg.client_settings
    return OnshapeClient.from_env(
        cfg.ref.base_url, api_version=cfg.assembly["onshape"].get("api_version", "v17"),
        allowed_hosts=cs.get("allowed_hosts", ["cad.onshape.com"]), connect_timeout_s=cs.get("connect_timeout_s", 10),
        read_timeout_s=cs.get("read_timeout_s", 60), max_retries=cs.get("max_retries", 4),
        backoff_initial_s=cs.get("backoff_initial_s", 1.0), max_retry_after_s=cs.get("max_retry_after_s", 60),
    )


def _raw(args, cfg: Config, full: bool = True) -> RawData:
    client = None if args.offline else _client(cfg)
    fetcher = Fetcher(cfg, client, offline=args.offline, refresh=args.refresh)
    raw = fetcher.fetch_all() if full else fetcher.fetch_assembly()
    if client is not None and not any(r.source == "api" for r in raw.records):
        # Immutable-version data came from the cache; make one cheap live read so that the
        # connectivity/authentication check (API-01) reflects this run, not a past one.
        ref = cfg.ref
        path = f"/documents/d/{ref.document_id}/versions/{ref.wvm_id}" if ref.wvm == "v" else ref.api_path("assemblies")
        client.get_json(path)
        from .fetch import FetchRecord
        now = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()
        raw.records.append(FetchRecord("connectivity_probe", path, "api", now))
    return raw


def _frame_ids_used(ex: Extraction) -> list[str]:
    excluded = ex.config.excluded_frames
    return sorted({str(r.value) for r in ex.sensor_params
                   if r.parameter in ("frame_id", "camera_frame", "thermal_frame", "imu_frame") and r.value and str(r.value) not in excluded})


def _occlusion_checks(results) -> list[Check]:
    out = []
    for r in results:
        art = r.artificial_visual
        blockers = ", ".join(f"{k} ({v})" for k, v in sorted(r.visual_blockers.items(), key=lambda kv: -kv[1]))
        phys = ", ".join(f"{k} ({v})" for k, v in sorted(r.physical_blockers.items(), key=lambda kv: -kv[1])[:6])
        out.append(Check(f"OCC-{r.sensor}", "Sensor visibility", f"{r.sensor} ({r.link}): artificial self-occlusion by URDF geometry",
                         PASS if art == 0 else WARN,
                         f"{r.rays} rays: artificially blocked by visual geometry {r.pct(art):.2f} %" + (f" [{blockers}]" if blockers else "")
                         + f", by collision geometry {r.pct(r.artificial_collision):.2f} %; physically blocked by CAD parts {r.pct(r.physical):.2f} %"
                         + (f" [{phys}]" if phys else "") + ". " + " ".join(r.notes)))
    return out


def _previous_extraction(args, cfg: Config) -> Extraction | None:
    prev_ids = (cfg.assembly.get("onshape") or {}).get("previous_reference_ids") or []
    url = getattr(args, "previous_url", None)
    if not url and prev_ids:
        ref = cfg.ref
        url = f"{ref.base_url}/documents/{ref.document_id}/v/{prev_ids[0]}/e/{ref.element_id}"
    if not url:
        return None
    try:
        prev_cfg = load_config(config_dir=args.config_dir, repo_root=args.repo_root, url=url)
        prev_raw = Fetcher(prev_cfg, None, offline=True, lenient_body_details=True).fetch_all()
        return compute_extraction(prev_raw, prev_cfg)
    except BillieBotOnshapeError as exc:
        LOG.warning("previous version not available from the cache (%s); version comparison skipped", exc)
        return None


def _analyse(args, cfg: Config, with_previous: bool = True) -> dict[str, Any]:
    from .occlusion import analyse as occlusion_analyse
    from .version_compare import compare_extractions

    ex = compute_extraction(_raw(args, cfg), cfg)
    ready, blocking = True, []
    overlay = cfg.path("ros_overlay_dir")
    for _ in range(4):  # readiness is written into the candidate: iterate to a fixed point
        candidate = build_candidate(ex, ready, blocking)
        cand_text = dump_yaml(candidate)
        urdfs: dict[str, str] = {}
        ros = run_ros_checks(cfg.repo_root, cfg.path("description_package"), overlay, cand_text, _frame_ids_used(ex), urdf_out=urdfs)
        sha = sha256_text(cand_text)
        plan, notes = plan_apply(cfg.repo_root, cand_text, overlay, cfg.path("description_package"), sha, cfg.path("ros_workspace_src"))
        occlusion = occlusion_analyse(ex, urdfs["defaults"]) if "defaults" in urdfs else []
        extra = (ros + existing_checks(ex) + hardware_checks(ex) + noir_runtime_checks(cfg.repo_root, overlay) + collision_checks(ex) + mass_model_checks(ex)
                 + urdf_checks(ex, candidate, urdfs) + navigation_checks(ex, candidate, plan) + _occlusion_checks(occlusion))
        checks = run_validation(ex, ros_integration=extra)
        schema_problems = validate_geometry_schema(yaml.safe_load(cand_text))
        checks.append(Check("GEN-01", "Generation", "Candidate geometry.yaml schema v2", FAIL if schema_problems else PASS,
                            "; ".join(schema_problems) if schema_problems else
                            "schema v2: frames, hardware profile, five collision primitives, inertial model, sensor bodies; unit quaternions; acyclic tree"))
        new_ready, new_blocking = integration_ready(ex, [c for c in checks if c.id not in GATE_CHECKS])
        if (new_ready, new_blocking) == (ready, blocking):
            break
        ready, blocking = new_ready, new_blocking
    checks += sim_results(cfg.repo_root, overlay, cand_text, cfg.path("sim_results_dir"))
    manifest = build_manifest(cfg, cand_text, plan, ready, blocking, informational={
        "validation_summary": summarize(checks),
        "ros_container_verification": next((c.status for c in checks if c.id == "ROS-08"), None),
        "gazebo": {c.id: c.status for c in checks if c.id.startswith("SIM-")},
    })
    plan_summary = [f"`{rel_path(c.path, cfg.repo_root)}` - {'create' if c.old is None else 'modify'} ({_diff_counts(c.diff(cfg.repo_root))})"
                    for c in plan]
    prev = _previous_extraction(args, cfg) if with_previous else None
    return {"ex": ex, "checks": checks, "ready": ready, "blocking": blocking, "candidate": candidate, "candidate_text": cand_text, "sha": sha,
            "diffs": compare(ex), "plan": plan, "plan_summary": plan_summary, "apply_notes": notes, "manifest": manifest,
            "occlusion": occlusion, "urdfs": urdfs, "previous": prev, "version_diff": compare_extractions(prev, ex) if prev else None}


def _diff_counts(diff: str) -> str:
    lines = diff.splitlines()
    added = sum(1 for ln in lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in lines if ln.startswith("-") and not ln.startswith("---"))
    return f"+{added}/-{removed} lines"


def _print_checks(checks: list[Check]) -> None:
    counts = summarize(checks)
    print("Validation: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    for c in checks:
        if c.status in ("FAIL", "WARN"):
            print(f"  [{c.status}] {c.id} {c.title}: {c.detail}")


# --------------------------------------------------------------------------------------------


def cmd_check(args) -> int:
    cfg = _config(args)
    client = _client(cfg)
    ref = cfg.ref
    print(f"Onshape host: {client.base_url} (API {client.api_version}); credentials: present (values never shown)")
    print(f"Assembly: document {ref.document_id} / {ref.wvm} {ref.wvm_id} / element {ref.element_id}")
    if ref.wvm == "v":
        version = client.get_json(f"/documents/d/{ref.document_id}/versions/{ref.wvm_id}")
        print(f"Version: {version.get('name')!r} created {version.get('createdAt')}")
    asm = client.get_json(ref.api_path("assemblies"))
    root = asm.get("rootAssembly") or {}
    print(f"Assembly definition readable: {len(root.get('instances') or [])} instances, {len(root.get('occurrences') or [])} occurrences")
    print("check: OK (read-only access confirmed)")
    return 0


def cmd_discover(args) -> int:
    cfg = _config(args)
    ex = compute_extraction(_raw(args, cfg, full=False), cfg)
    print(f"{len(ex.model.occurrences)} occurrences, {len(ex.model.connectors)} named mate connectors, {len(ex.model.mates)} mates")
    for row in ex.inventory:
        rec = row.connector
        print(f"  {rec.name:32} {row.classification:15} -> {row.ros_frame or '-':20} owner={rec.owner_label} rigid={row.owner_rigid}"
              + (f" ERROR={rec.error}" if rec.error else ""))
    for res in ex.frames.values():
        if not res.present_in_cad:
            print(f"  [{res.status}] {res.spec.connector} -> {res.spec.ros_frame}")
    if not args.offline:
        from .reports import INVENTORY_COLUMNS, _csv, inventory_rows
        out = cfg.path("output_dir") / "connector_inventory.csv"
        _csv(out, INVENTORY_COLUMNS, inventory_rows(ex))
        print(f"wrote {rel_path(out, cfg.repo_root)}")
    return 0


def _write_all(args, cfg: Config, result: dict[str, Any], what: set[str]) -> None:
    from .figures import write_figures
    from .reports import write_sensor_visibility, write_version_diff
    from .review import change_report as review_change_report

    ex = result["ex"]
    out_dir, docs = cfg.path("output_dir"), cfg.path("docs_dir")
    outputs = {}
    if "catalogs" in what:
        outputs = write_catalogs(ex, out_dir)
        outputs["sensor_visibility"] = write_sensor_visibility(result["occlusion"], out_dir / "sensor_visibility.yaml", cfg.repo_root)
        if result.get("version_diff") is not None:
            outputs["version_diff"] = write_version_diff(result["version_diff"], out_dir / "version_diff.csv", cfg.repo_root)
        figs = write_figures(ex, result["candidate"], out_dir / "figures")
        outputs.update({f"figure_{k}": rel_path(v, cfg.repo_root) for k, v in figs.items()})
    if "diff" in what:
        write_diff(result["diffs"], out_dir / "geometry_diff.csv")
        outputs["geometry_diff"] = rel_path(out_dir / "geometry_diff.csv", cfg.repo_root)
    if "candidate" in what:
        cand_dir = cfg.path("candidate_dir")
        write_text(cand_dir / GEOMETRY_FILENAME, result["candidate_text"])
        write_text(cand_dir / DIFF_FILENAME, integration_diff(result["plan"], cfg.repo_root))
        write_text(cand_dir / MANIFEST_FILENAME, dump_manifest(result["manifest"]))
        outputs["candidate_geometry"] = rel_path(cand_dir / GEOMETRY_FILENAME, cfg.repo_root)
        outputs["integration_diff"] = rel_path(cand_dir / DIFF_FILENAME, cfg.repo_root)
        outputs["approval_manifest"] = rel_path(cand_dir / MANIFEST_FILENAME, cfg.repo_root)
    outputs["validation_report"] = rel_path(docs / VALIDATION_REPORT, cfg.repo_root) if "validation" in what else None
    outputs["change_report"] = rel_path(docs / CHANGE_REPORT, cfg.repo_root) if "change" in what else None
    outputs = {k: v for k, v in outputs.items() if v}
    meta = write_metadata(ex, out_dir, outputs)
    if "validation" in what:
        write_text(docs / VALIDATION_REPORT, validation_report(ex, result["checks"], result["ready"], result["blocking"], meta))
    if "change" in what:
        write_text(docs / CHANGE_REPORT, review_change_report(result, meta, DECISIONS, cfg))
    for k, v in outputs.items():
        print(f"wrote {v}")


def cmd_extract(args) -> int:
    cfg = _config(args)
    result = _analyse(args, cfg)
    _write_all(args, cfg, result, {"catalogs"})
    return 0


def cmd_validate(args) -> int:
    cfg = _config(args)
    result = _analyse(args, cfg)
    _write_all(args, cfg, result, {"validation"})
    _print_checks(result["checks"])
    return 1 if any(c.status == FAIL for c in result["checks"]) else 0


def cmd_compare(args) -> int:
    cfg = _config(args)
    result = _analyse(args, cfg)
    _write_all(args, cfg, result, {"diff", "change"})
    major = [d for d in result["diffs"] if d.severity in ("major", "blocking")]
    print(f"{len(result['diffs'])} compared parameters, {len(major)} major/blocking differences")
    return 0


def cmd_generate(args) -> int:
    cfg = _config(args)
    result = _analyse(args, cfg)
    if args.dry_run:
        sys.stdout.write(result["candidate_text"])
        print(f"# sha256 {result['sha']} (dry run: nothing written)", file=sys.stderr)
        return 0
    _write_all(args, cfg, result, {"candidate"})
    print(f"approval_sha256 {result['manifest']['approval_sha256']}; integration_ready={result['ready']}. Active configuration untouched.")
    return 0


def cmd_pipeline(args) -> int:
    cfg = _config(args)
    result = _analyse(args, cfg)
    _print_checks(result["checks"])
    if args.dry_run:
        print(f"dry run: approval_sha256 {result['manifest']['approval_sha256']}; nothing written")
        return 1 if any(c.status == FAIL for c in result["checks"]) else 0
    _write_all(args, cfg, result, {"catalogs", "diff", "candidate", "validation", "change"})
    print(f"approval_sha256 {result['manifest']['approval_sha256']} (candidate geometry sha256 {result['sha']}); "
          f"integration_ready={result['ready']}. Active configuration untouched.")
    return 1 if any(c.status == FAIL for c in result["checks"]) else 0


def _apply_state(cfg: Config) -> tuple[str, dict[str, Any], list, list[str], dict[str, Any], dict[str, Any] | None]:
    """Recompute the plan and manifest from the STORED (reviewed) candidate and the current files."""
    cand_dir = cfg.path("candidate_dir")
    cand_path = cand_dir / GEOMETRY_FILENAME
    if not cand_path.is_file():
        raise ApplyRefused(f"candidate not found: {cand_path}; run `billiebot-onshape pipeline` first")
    text = cand_path.read_text(encoding="utf-8")
    candidate = yaml.safe_load(text)
    plan, notes = plan_apply(cfg.repo_root, text, cfg.path("ros_overlay_dir"), cfg.path("description_package"), sha256_text(text),
                             cfg.path("ros_workspace_src"))
    current = build_manifest(cfg, text, plan, bool(candidate.get("integration_ready")), list(candidate.get("blocking_issues") or []))
    stored_path = cand_dir / MANIFEST_FILENAME
    stored = yaml.safe_load(stored_path.read_text(encoding="utf-8")) if stored_path.is_file() else None
    return text, candidate, plan, notes, current, stored


def cmd_apply(args) -> int:
    cfg = _config(args)
    text, candidate, plan, notes, current, stored = _apply_state(cfg)
    sha = current["approval_sha256"]
    if not args.approve_sha256:
        sys.stdout.write(integration_diff(plan, cfg.repo_root))
        for note in notes:
            print(f"# {note}")
        print(f"\n# DRY RUN - nothing written. approval_sha256 of the current candidate set: {sha}")
        if stored is not None and stored.get("approval_sha256") != sha:
            print("# WARNING: differs from the stored approval manifest:")
            for d in binding_differences(stored.get("binding") or {}, current["binding"]):
                print(f"#   {d}")
        print(f"# To apply after review: billiebot-onshape apply --approve-sha256 {sha}")
        return 0
    requested = args.approve_sha256.strip().lower()
    revoked = {h.lower() for h in ((cfg.assembly.get("approval") or {}).get("revoked_sha256") or [])}
    if requested in revoked:
        raise ApplyRefused(f"{requested} is a revoked approval hash (superseded candidate); review the current candidate")
    if stored is None or stored.get("approval_sha256") != requested:
        raise ApplyRefused("--approve-sha256 does not match the stored approval manifest "
                           f"({None if stored is None else stored.get('approval_sha256')}); regenerate and review")
    if sha != requested:
        diffs = binding_differences(stored.get("binding") or {}, current["binding"])
        raise ApplyRefused("the reviewed candidate set changed since approval (candidate, overlay, configuration, source version or "
                           "a target ROS file):\n  " + "\n  ".join(diffs or ["(binding differs)"]))
    if not candidate.get("integration_ready"):
        raise ApplyRefused("candidate is not integration-ready (see blocking_issues); there is no bypass - fix and regenerate")
    ros08 = container_result(cfg.repo_root, cfg.path("ros_overlay_dir"), text)
    if ros08.status != PASS:
        raise ApplyRefused(f"ROS 2 Humble container verification of this exact candidate is {ros08.status}: {ros08.detail}")
    ros10 = launch_inventory_result(cfg.repo_root, cfg.path("ros_overlay_dir"), text)
    if ros10.status != PASS:
        raise ApplyRefused(f"NoIR launch-inventory verification of this exact candidate is {ros10.status}: {ros10.detail}")
    from .model_checks import controller_result
    nav_new = next((c.new for c in plan if c.path.name == "nav2_params.yaml"), None)
    if nav_new is not None:
        nav09 = controller_result(cfg.repo_root, nav_new)
        if nav09.status != PASS:
            raise ApplyRefused(f"D-11 controller verification of this exact nav2_params.yaml is {nav09.status}: {nav09.detail}")
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = cfg.path("cache_dir") / "apply_backups" / stamp
    write_changes(plan, backup_dir=backup, repo_root=cfg.repo_root)
    from .manifest import sha256_str
    record = {"approval_sha256": sha, "applied_at_utc": stamp, "backup_dir": rel_path(backup, cfg.repo_root),
              "files": [{"path": rel_path(c.path, cfg.repo_root), "action": "create" if c.old is None else "modify",
                         "result_sha256": sha256_str(c.new)} for c in plan],
              "source": current["binding"]["source"]}
    write_text(backup / "apply_record.yaml", yaml.safe_dump(record, sort_keys=False))
    approved = cfg.path("output_dir") / "approved" / "approval_record.yaml"
    write_text(approved, "# Written by `billiebot-onshape apply`.\n" + yaml.safe_dump(record, sort_keys=False))
    for change in plan:
        print(f"wrote {rel_path(change.path, cfg.repo_root)}")
    for note in notes:
        print(note)
    print(f"approval record: {rel_path(approved, cfg.repo_root)}; backups + rollback record: {rel_path(backup, cfg.repo_root)}")
    print(f"Rollback: billiebot-onshape rollback --record {rel_path(backup / 'apply_record.yaml', cfg.repo_root)}")
    print("Next: colcon build, `billiebot-onshape sync-check`, and the post-apply regression commands in the change report.")
    return 0


def cmd_rollback(args) -> int:
    from .manifest import sha256_str
    cfg = _config(args)
    record = yaml.safe_load(args.record.read_text(encoding="utf-8"))
    backup = cfg.repo_root / record["backup_dir"]
    problems = []
    for f in record["files"]:
        path = cfg.repo_root / f["path"]
        now = path.read_text(encoding="utf-8") if path.is_file() else None
        if sha256_str(now) != f["result_sha256"]:
            problems.append(f"{f['path']} was modified after apply (refusing to overwrite it)")
        if f["action"] == "modify" and not (backup / f["path"]).is_file():
            problems.append(f"backup of {f['path']} missing")
    if problems:
        raise ApplyRefused("rollback refused: " + "; ".join(problems))
    for f in record["files"]:
        path = cfg.repo_root / f["path"]
        if f["action"] == "create":
            path.unlink()
            print(f"removed {f['path']}")
        else:
            path.write_bytes((backup / f["path"]).read_bytes())
            print(f"restored {f['path']}")
    print("rollback complete; rebuild the workspace (colcon build) and re-run sync-check.")
    return 0


def cmd_compare_versions(args) -> int:
    from .reports import write_version_diff
    from .version_compare import compare_extractions, summarize_diff

    cfg = _config(args)
    prev = _previous_extraction(args, cfg)
    if prev is None:
        print("NOT TESTED: previous version not available in the local cache (fetch it once with --url <previous> extract).")
        return 0
    cur = compute_extraction(_raw(args, cfg), cfg)
    rows = compare_extractions(prev, cur)
    out = write_version_diff(rows, cfg.path("output_dir") / "version_diff.csv", cfg.repo_root)
    print(f"{prev.config.ref.wvm_id} -> {cur.config.ref.wvm_id}: " + ", ".join(f"{k} {v}" for k, v in sorted(summarize_diff(rows).items())))
    for r in rows:
        if r.classification not in ("unchanged",):
            print(f"  [{r.classification}] {r.category} {r.item}: {r.quantity} {r.previous} -> {r.current} ({r.difference}) {r.notes}")
    print(f"wrote {out}")
    return 0


def cmd_mesh_check(args) -> int:
    from .mesh import probe_stl_export

    cfg = _config(args)
    client = _client(cfg)
    raw = Fetcher(cfg, client, offline=False).fetch_assembly()
    part = next(p for p in (raw.assembly or {}).get("parts", []) if p.get("documentId") == cfg.ref.document_id and p.get("partId"))
    probe = probe_stl_export(client, cfg.ref.document_id, cfg.ref.wvm, cfg.ref.wvm_id, part["elementId"], part["partId"])
    print(f"STL endpoint: HTTP {probe.status}; redirect {probe.redirect_scheme}://{probe.redirect_host}{probe.redirect_path_prefix or ''} "
          f"(same origin: {probe.redirect_same_origin}; Onshape host: {probe.redirect_host_is_onshape}); "
          f"unauthenticated target status: {probe.unauthenticated_status}")
    print(probe.conclusion)
    return 0


def cmd_sync_check(args) -> int:
    cfg = _config(args)
    op = cfg.path("description_package") / "config" / GEOMETRY_FILENAME
    if not op.is_file():
        print(f"NOT TESTED: no operational {rel_path(op, cfg.repo_root)} yet (candidate not applied).")
        return 0
    geom = yaml.safe_load(op.read_text(encoding="utf-8"))
    problems = validate_geometry_schema(geom)
    eff = effective_drive(geom)
    base = yaml.safe_load((cfg.repo_root / "billiebot_ws/src/billiebot_base/config/base_driver.yaml").read_text())
    params = base["base_bridge"]["ros__parameters"]
    for key, value in eff.items():
        if value is not None and abs(float(params.get(key, float("nan"))) - float(value)) > 1e-9:
            problems.append(f"base_driver.yaml {key} = {params.get(key)} but geometry.yaml effective value is {value}")
    fp = (geom.get("navigation_geometry") or {}).get("footprint")
    if fp:
        nav = yaml.safe_load((cfg.repo_root / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml").read_text())
        for cm in ("local_costmap", "global_costmap"):
            got = nav[cm][cm]["ros__parameters"].get("footprint")
            try:
                pts = yaml.safe_load(got) if isinstance(got, str) else got
            except yaml.YAMLError:
                pts = None
            if not pts or len(pts) != len(fp) or any(abs(a - b) > 1e-4 for p, q in zip(pts, fp) for a, b in zip(p, q)):
                problems.append(f"nav2_params.yaml {cm} footprint does not match geometry.yaml")
    for p in problems:
        print(f"FAIL: {p}")
    print("sync-check: " + ("FAIL" if problems else "PASS"))
    return 1 if problems else 0


COMMANDS = {"check": cmd_check, "discover": cmd_discover, "extract": cmd_extract, "validate": cmd_validate, "compare": cmd_compare,
            "generate": cmd_generate, "pipeline": cmd_pipeline, "apply": cmd_apply, "rollback": cmd_rollback, "sync-check": cmd_sync_check,
            "compare-versions": cmd_compare_versions, "mesh-check": cmd_mesh_check}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    if not args.verbose:
        logging.getLogger("urllib3").setLevel(logging.WARNING)
    try:
        return COMMANDS[args.command](args)
    except BillieBotOnshapeError as exc:
        print(f"error ({type(exc).__name__}): {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
