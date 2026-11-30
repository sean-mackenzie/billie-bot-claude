"""Catalog / YAML outputs, determinism, comparison, the approval gate and calibration precedence."""

from __future__ import annotations

import csv
import hashlib
import shutil
from pathlib import Path

import pytest
import synthetic
import yaml
from conftest import REPO

from billiebot_onshape import cli
from billiebot_onshape.compare import compare
from billiebot_onshape.config import load_config
from billiebot_onshape.errors import ApplyRefused
from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.fetch import Fetcher, PartKey, ResponseCache
from billiebot_onshape.generate import (
    build_candidate,
    dump_yaml,
    merge_with_operational,
    plan_apply,
    sha256_text,
    validate_geometry_schema,
    write_changes,
)
from billiebot_onshape.reports import COMPONENT_COLUMNS, DIFF_COLUMNS, EXTRINSICS_COLUMNS, SENSOR_COLUMNS

OPERATIONAL = [
    "billiebot_ws/src/billiebot_description/urdf/billiebot.urdf.xacro",
    "billiebot_ws/src/billiebot_description/urdf/robot_core.xacro",
    "billiebot_ws/src/billiebot_description/CMakeLists.txt",
    "billiebot_ws/src/billiebot_description/launch/description.launch.py",
    "billiebot_ws/src/billiebot_bringup/launch/14_full_bringup.launch.py",
    "billiebot_ws/src/billiebot_bringup/launch/pi.launch.py",
    "billiebot_ws/src/billiebot_perception/launch/perception.launch.py",
    "billiebot_ws/src/billiebot_base/config/base_driver.yaml",
    "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml",
]


def _hashes(root: Path) -> dict[str, str]:
    out = {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in OPERATIONAL}
    out["geometry.yaml exists"] = str((root / "billiebot_ws/src/billiebot_description/config/geometry.yaml").exists())
    return out


def populate_cache(config_dir: Path) -> None:
    cfg = load_config(config_dir=config_dir, repo_root=REPO)
    raw = synthetic.raw_data()
    cache = ResponseCache(cfg.path("cache_dir"), cfg.ref, enabled=True)
    cache.store("version_info", "/v", None, raw.version_info, "2026-01-01T00:00:00+00:00")
    cache.store("assembly_definition", "/a", None, raw.assembly, "2026-01-01T00:00:00+00:00")
    cache.store("assembly_mass", "/am", None, raw.assembly_mass, "2026-01-01T00:00:00+00:00")
    for el in raw.mass_override:
        cache.store(f"part_mass_override_{el.slug}", "/m", None, raw.mass_override[el], "2026-01-01T00:00:00+00:00")
        cache.store(f"part_mass_plain_{el.slug}", "/m", None, raw.mass_plain[el], "2026-01-01T00:00:00+00:00")
        cache.store(f"part_metadata_{el.slug}", "/md", None, raw.metadata[el], "2026-01-01T00:00:00+00:00")
    for key, bbox in raw.bbox.items():
        cache.store(f"part_bbox_{key.slug}", "/b", None, bbox, "2026-01-01T00:00:00+00:00")
    for key, bd in raw.body_details.items():
        cache.store(f"body_details_{key.slug}", "/bd", None, bd, "2026-01-01T00:00:00+00:00")


def run_cli(tmp_config, *args) -> int:
    return cli.main([*args, "--offline", "--config-dir", str(tmp_config), "--repo-root", str(REPO)])


def read_csv(path: Path):
    with path.open() as fh:
        return list(csv.DictReader(fh))


# --------------------------------------------------------------------------------------------


def test_pipeline_outputs_schema_and_no_operational_change(tmp_config, tmp_path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    populate_cache(tmp_config)
    before = _hashes(REPO)
    code = run_cli(tmp_config, "pipeline")
    assert code == 0  # no FAIL: NoIR is excluded hardware, not a missing required frame
    assert _hashes(REPO) == before  # nothing in the active configuration changed
    out = tmp_path / "out"
    for name, cols in (("extrinsics.csv", EXTRINSICS_COLUMNS), ("component_geometry.csv", COMPONENT_COLUMNS),
                       ("sensor_parameters.csv", SENSOR_COLUMNS), ("geometry_diff.csv", DIFF_COLUMNS)):
        with (out / name).open() as fh:
            assert next(csv.reader(fh)) == cols
    rows = {r["ros_frame"] or r["onshape_connector_name"]: r for r in read_csv(out / "extrinsics.csv")}
    assert len(rows) == len(load_config(config_dir=tmp_config, repo_root=REPO).frames)  # one row per configured frame
    noir = rows["noir_link"]
    assert noir["status"] == "excluded_not_applicable" and noir["x_mm"] == "" and noir["qw"] == ""  # blank, never zero
    assert noir["required"] == "no"
    assert rows["laser_frame"]["x_mm"] == "134.0000"
    meta = yaml.safe_load((out / "cad_metadata.yaml").read_text())
    assert meta["onshape"]["version_id"] == synthetic.VID and meta["extraction"]["timestamp_utc"].startswith("2026-01-01")
    cand = yaml.safe_load((out / "candidate" / "geometry.yaml").read_text())
    assert validate_geometry_schema(cand) == [] and cand["schema_version"] == 2
    assert cand["integration_ready"] is True and cand["blocking_issues"] == []
    assert "noir_link" not in cand["frames"] and cand["hardware_profile"]["components"]["noir_camera"]["status"] == "excluded"
    manifest = yaml.safe_load((out / "candidate" / "approval_manifest.yaml").read_text())
    assert len(manifest["approval_sha256"]) == 64 and manifest["binding"]["candidate_geometry"]["sha256"] == sha256_text(
        (out / "candidate" / "geometry.yaml").read_text())
    assert (out / "candidate" / "integration.diff").read_text().startswith("--- a/") or (out / "candidate" / "integration.diff").read_text() == ""
    for name in ("sensor_visibility.yaml", "figures/top_view.svg", "figures/side_view.svg", "figures/iso_view.svg"):
        assert (out / name).is_file(), name
    assert (tmp_path / "docs" / cli.VALIDATION_REPORT).is_file() and (tmp_path / "docs" / cli.CHANGE_REPORT).is_file()


def test_deterministic_generation(tmp_config, tmp_path, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    populate_cache(tmp_config)
    assert run_cli(tmp_config, "pipeline") == 0
    first = {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in (tmp_path / "out").rglob("*") if p.is_file()}
    first.update({p.name: p.read_bytes() for p in (tmp_path / "docs").glob("*.md")})
    assert run_cli(tmp_config, "pipeline") == 0
    second = {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in (tmp_path / "out").rglob("*") if p.is_file()}
    second.update({p.name: p.read_bytes() for p in (tmp_path / "docs").glob("*.md")})
    assert first.keys() == second.keys()
    for name in first:
        assert first[name] == second[name], name


def test_offline_without_cache_fails_cleanly(tmp_config):
    assert run_cli(tmp_config, "extract") == 13


def test_part_cache_keys_are_case_safe():
    # Onshape part ids differ only by case ('RvHD' vs 'RVHD'); macOS file names do not.
    a, b = PartKey("d", "e", "RvHD"), PartKey("d", "e", "RVHD")
    assert a.slug.lower() != b.slug.lower()


def test_geometry_diff_handles_zero_and_missing(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    rows = compare(ex)
    by = {r.parameter: r for r in rows}
    sep = next(r for r in rows if r.parameter.startswith("wheel_separation"))
    assert sep.existing_value == 0.298 and sep.cad_value == pytest.approx(0.31) and sep.severity == "major"
    assert sep.relative_difference == pytest.approx(0.012 / 0.298, abs=1e-6)  # rounded to 6 dp for stable CSVs
    y = by["laser_frame.y"]  # existing y = 0 -> relative difference undefined, not inf / not zero
    assert y.existing_value == 0.0 and y.relative_difference is None
    noir = by["noir_link.x"]   # excluded hardware: no CAD value, not blocking, isolated legacy target
    assert noir.cad_value == "" and noir.severity == "n/a" and "D-2" in noir.proposed_action and "legacy" in noir.target
    orient = by["thermal_link.orientation"]
    assert orient.absolute_difference == pytest.approx(11.459155902616466 - 5.0, abs=1e-4)  # 0.2 rad vs 5 deg, geodesic (4 dp)
    assert by["base_footprint pose (xyz mm / rpy deg)"].proposed_action.startswith("add")


def test_candidate_schema_validation_rejects_bad_data(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    cand = build_candidate(ex, False, ["x"])
    assert validate_geometry_schema(cand) == []
    bad = yaml.safe_load(dump_yaml(cand))
    bad["frames"]["laser_frame"]["quaternion_xyzw"] = [0, 0, 0, 2]
    bad["frames"]["oakd_link"]["parent"] = "nowhere"
    del bad["frames"]["mic_link"]
    errors = validate_geometry_schema(bad)
    assert any("unit length" in e for e in errors) and any("nowhere" in e for e in errors) and any("mic_link" in e for e in errors)


# ---- approval gate / calibration precedence --------------------------------------------------


@pytest.fixture
def tmp_repo(tmp_path):
    root = tmp_path / "repo"
    for pkg in ("billiebot_description", "billiebot_bringup", "billiebot_perception"):
        shutil.copytree(REPO / "billiebot_ws/src" / pkg, root / "billiebot_ws/src" / pkg, ignore=shutil.ignore_patterns("build", "install", "log"))
    for rel in ("billiebot_ws/src/billiebot_base/config/base_driver.yaml", "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, root / rel)
    return root


def _candidate_text(cfg, ready=True):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    return dump_yaml(build_candidate(ex, ready, [] if ready else ["COL-01: plate missing"]))


def _apply_config(tmp_config, overlay=None):
    asm = yaml.safe_load((tmp_config / "assembly.yaml").read_text())
    asm["paths"]["ros_overlay_dir"] = str(overlay or REPO / "tools/onshape/ros_overlay")
    (tmp_config / "assembly.yaml").write_text(yaml.safe_dump(asm))
    return tmp_config


def _stage(cfg, tmp_config, tmp_repo, ready=True, container="PASS"):
    """Write a candidate + its approval manifest as `pipeline` would; optionally a container result."""
    from billiebot_onshape.manifest import build_manifest, dump_manifest
    from billiebot_onshape.ros_check import stage_fingerprint

    c = load_config(config_dir=tmp_config, repo_root=tmp_repo)
    text = _candidate_text(cfg, ready)
    cand_dir = c.path("candidate_dir")
    cand_dir.mkdir(parents=True, exist_ok=True)
    (cand_dir / "geometry.yaml").write_text(text)
    plan, _ = plan_apply(tmp_repo, text, c.path("ros_overlay_dir"), c.path("description_package"), sha256_text(text), c.path("ros_workspace_src"))
    cand = yaml.safe_load(text)
    manifest = build_manifest(c, text, plan, cand["integration_ready"], cand["blocking_issues"])
    (cand_dir / "approval_manifest.yaml").write_text(dump_manifest(manifest))
    if container:
        out = tmp_repo / "tools/onshape/.cache/ros_verify/candidate"
        out.mkdir(parents=True, exist_ok=True)
        from billiebot_onshape.model_checks import D11_REQUIRED
        from billiebot_onshape.ros_check import CONTAINER_REQUIRED

        lines = [ln.replace("PASS", container, 1) for ln in CONTAINER_REQUIRED]   # complete evidence (FAIL variant if asked)
        (out / "stage_sha256.txt").write_text(stage_fingerprint(c.path("ros_overlay_dir"), text) + "\n")
        (out / "summary.txt").write_text("\n".join(lines + ["COMPLETE"]) + "\n")
        (out / "exit_status.txt").write_text("0\n" if container == "PASS" else "1\n")
        d11 = tmp_repo / "tools/onshape/.cache/d11_verify"
        d11.mkdir(parents=True, exist_ok=True)
        nav = next(ch.new for ch in plan if ch.path.name == "nav2_params.yaml")
        (d11 / "nav2_sha256.txt").write_text(sha256_text(nav) + "\n")
        (d11 / "summary.txt").write_text("\n".join(["dwb_critics test", *D11_REQUIRED, "COMPLETE"]) + "\n")
        (d11 / "exit_status.txt").write_text("0\n")
    return c, text, plan, manifest


def _apply(tmp_config, tmp_repo, *extra):
    return cli.main(["apply", "--config-dir", str(tmp_config), "--repo-root", str(tmp_repo), *extra])


def test_apply_plan_covers_every_integration_file(cfg, tmp_repo):
    text = _candidate_text(cfg)
    sha = sha256_text(text)
    pkg = tmp_repo / "billiebot_ws/src/billiebot_description"
    plan, _ = plan_apply(tmp_repo, text, REPO / "tools/onshape/ros_overlay", pkg, sha)
    assert not (pkg / "config" / "geometry.yaml").exists()  # planning never writes
    targets = {c.path.relative_to(tmp_repo).as_posix() for c in plan}
    assert {"billiebot_ws/src/billiebot_description/config/geometry.yaml", "billiebot_ws/src/billiebot_description/config/legacy/noir_camera.yaml",
            "billiebot_ws/src/billiebot_description/urdf/cad_macros.xacro", "billiebot_ws/src/billiebot_description/urdf/gazebo_sim.xacro",
            "billiebot_ws/src/billiebot_description/launch/description.launch.py", "billiebot_ws/src/billiebot_bringup/launch/pi.launch.py",
            "billiebot_ws/src/billiebot_bringup/launch/14_full_bringup.launch.py", "billiebot_ws/src/billiebot_perception/launch/perception.launch.py",
            "billiebot_ws/src/billiebot_base/config/base_driver.yaml", "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"} <= targets
    write_changes(plan, backup_dir=tmp_repo / "backup", repo_root=tmp_repo)
    op = yaml.safe_load((pkg / "config" / "geometry.yaml").read_text())
    assert op["status"] == "approved" and op["approval"] == {"candidate_sha256": sha}   # deterministic (no timestamp)
    base = yaml.safe_load((tmp_repo / "billiebot_ws/src/billiebot_base/config/base_driver.yaml").read_text())
    assert base["base_bridge"]["ros__parameters"]["wheel_separation"] == pytest.approx(0.31)
    nav_text = (tmp_repo / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml").read_text()
    nav = yaml.safe_load(nav_text)
    for cm in ("local_costmap", "global_costmap"):
        params = nav[cm][cm]["ros__parameters"]
        assert len(yaml.safe_load(params["footprint"])) >= 3 and params["footprint_padding"] == 0.01 and "robot_radius" not in params
    assert nav_text.count("# robot_radius: 0.18") == 2 and "D-4" in nav_text   # retired with the reason, not silently deleted
    assert "GAP-5" in (tmp_repo / "billiebot_ws/src/billiebot_base/config/base_driver.yaml").read_text()  # comments preserved
    # backups keep repository-relative paths (no basename collisions across packages)
    assert (tmp_repo / "backup/billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml").is_file()


def test_manifest_binds_every_integration_artifact(cfg, tmp_config, tmp_repo):
    _apply_config(tmp_config)
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    b = manifest["binding"]
    assert b["source"]["reference_id"] == synthetic.VID and b["candidate_geometry"]["sha256"] == sha256_text(text)
    assert {Path(k).name for k in b["config"]} >= {"assembly.yaml", "frame_mapping.yaml", "components.yaml", "hardware_profile.yaml",
                                                   "validation.yaml", "supplemental_mass.yaml"}
    assert any(k.endswith("robot_core.xacro") for k in b["overlay"]) and any(k.endswith("pi.launch.py") for k in b["overlay"])
    changes = {ch["path"]: ch for ch in b["changes"]}
    assert changes["billiebot_ws/src/billiebot_description/config/geometry.yaml"]["base_sha256"] is None  # new file
    assert all(ch["result_sha256"] and len(ch["result_sha256"]) == 64 for ch in b["changes"])
    assert b["integration_ready"] is True and len(b["integration_diff_sha256"]) == 64
    assert "repository" in manifest["informational"]   # git commit is recorded but NOT hashed


def test_any_change_to_a_bound_artifact_changes_the_approval_hash(cfg, tmp_config, tmp_repo, tmp_path):
    from billiebot_onshape.manifest import build_manifest

    overlay = tmp_path / "overlay"
    shutil.copytree(REPO / "tools/onshape/ros_overlay", overlay)
    _apply_config(tmp_config, overlay)
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo, container=None)
    h0 = manifest["approval_sha256"]

    def current(cfg_=None, text_=None):
        cc = cfg_ or load_config(config_dir=tmp_config, repo_root=tmp_repo)
        tt = text_ or text
        pl, _ = plan_apply(tmp_repo, tt, cc.path("ros_overlay_dir"), cc.path("description_package"), sha256_text(tt), cc.path("ros_workspace_src"))
        cand = yaml.safe_load(tt)
        return build_manifest(cc, tt, pl, cand["integration_ready"], cand["blocking_issues"])["approval_sha256"]

    assert current() == h0                                                  # deterministic
    assert current(text_=text.replace("0.155", "0.1551", 1)) != h0           # candidate geometry
    nav = tmp_repo / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"
    nav.write_text(nav.read_text() + "\n# edited after generation\n")
    assert current() != h0                                                  # a target ROS file changed after generation
    nav.write_text(nav.read_text().replace("\n# edited after generation\n", ""))
    assert current() == h0
    xacro = overlay / "billiebot_description/urdf/robot_core.xacro"
    xacro.write_text(xacro.read_text() + "<!-- unreviewed -->\n")
    assert current() != h0                                                  # an overlay file
    xacro.write_text(xacro.read_text().replace("<!-- unreviewed -->\n", ""))
    (tmp_config / "components.yaml").write_text((tmp_config / "components.yaml").read_text() + "\n# tweak\n")
    assert current() != h0                                                  # a configuration mapping
    other = load_config(config_dir=tmp_config, repo_root=tmp_repo,
                        url=f"https://cad.onshape.com/documents/{synthetic.DID}/v/{'1' * 24}/e/{synthetic.EID}")
    assert current(cfg_=other) != h0                                        # the source Onshape version


def test_apply_gate_refusals(cfg, tmp_config, tmp_repo):
    _apply_config(tmp_config)
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo, container=None)
    h = manifest["approval_sha256"]
    before = _hashes(tmp_repo)
    assert _apply(tmp_config, tmp_repo) == 0 and _hashes(tmp_repo) == before                      # dry run
    for revoked in ("b65b48258d12dcbe80b788f88726d5685f6fda4dc1decdb8378b4352d2797649",
                    "7ac60abfe8fc0892b8fe809398f1e6ec7fcdd7902039b99efd42ab7ddf7e9a4a"):
        assert _apply(tmp_config, tmp_repo, "--approve-sha256", revoked) == ApplyRefused.exit_code  # superseded approvals
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", "0" * 64) == ApplyRefused.exit_code     # unknown hash
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", h) == ApplyRefused.exit_code            # no container verification
    assert _hashes(tmp_repo) == before
    with pytest.raises(SystemExit):                                                                 # the bypass no longer exists
        _apply(tmp_config, tmp_repo, "--approve-sha256", h, "--allow-not-ready")
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo, ready=False)
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code  # not ready
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo, container="FAIL")
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code  # failed container
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    (tmp_repo / "tools/onshape/.cache/d11_verify/nav2_sha256.txt").write_text("0" * 64)      # stale D-11 evidence
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    (tmp_repo / "tools/onshape/.cache/d11_verify/summary.txt").write_text("dwb_critics test\nPASS DWB loaded ObstacleFootprint critic\nCOMPLETE\n")
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code  # incomplete D-11
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    summ = tmp_repo / "tools/onshape/.cache/ros_verify/candidate/summary.txt"
    summ.write_text(summ.read_text().replace("PASS launch-inventory pi.launch.py [defaults]\n", ""))
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code  # NoIR inventory missing
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    bd = tmp_repo / "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
    bd.write_text(bd.read_text() + "\n# concurrent edit\n")
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == ApplyRefused.exit_code  # target changed
    assert _hashes(tmp_repo) != before and "concurrent edit" in bd.read_text()   # only the test's own edit


def test_apply_writes_exactly_the_reviewed_plan_and_rolls_back(cfg, tmp_config, tmp_repo):
    from billiebot_onshape.manifest import sha256_str

    _apply_config(tmp_config)
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    before = {p: (tmp_repo / p).read_bytes() for p in OPERATIONAL}
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == 0
    for ch in manifest["binding"]["changes"]:
        assert sha256_str((tmp_repo / ch["path"]).read_text()) == ch["result_sha256"]
    record_path = next((c.path("cache_dir") / "apply_backups").glob("*/apply_record.yaml"))
    record = yaml.safe_load(record_path.read_text())
    assert record["approval_sha256"] == manifest["approval_sha256"]
    assert (c.path("output_dir") / "approved" / "approval_record.yaml").is_file()
    assert cli.main(["sync-check", "--config-dir", str(tmp_config), "--repo-root", str(tmp_repo)]) == 0
    # rollback restores every modified file and removes every created file
    assert cli.main(["rollback", "--record", str(record_path), "--config-dir", str(tmp_config), "--repo-root", str(tmp_repo)]) == 0
    assert {p: (tmp_repo / p).read_bytes() for p in OPERATIONAL} == before
    assert not (tmp_repo / "billiebot_ws/src/billiebot_description/config/geometry.yaml").exists()


def test_rollback_refuses_files_edited_after_apply(cfg, tmp_config, tmp_repo):
    _apply_config(tmp_config)
    c, text, plan, manifest = _stage(cfg, tmp_config, tmp_repo)
    assert _apply(tmp_config, tmp_repo, "--approve-sha256", manifest["approval_sha256"]) == 0
    record_path = next((c.path("cache_dir") / "apply_backups").glob("*/apply_record.yaml"))
    nav = tmp_repo / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"
    nav.write_text(nav.read_text() + "# tuned after apply\n")
    assert cli.main(["rollback", "--record", str(record_path), "--config-dir", str(tmp_config), "--repo-root", str(tmp_repo)]) == ApplyRefused.exit_code
    assert "tuned after apply" in nav.read_text()


def test_calibration_precedence_survives_new_cad(cfg):
    text = _candidate_text(cfg)
    candidate = yaml.safe_load(text)
    operational = yaml.safe_load(text)
    operational["frames"]["laser_frame"]["calibration"] = {"xyz": [0.1355, 0.001, 0.2175], "rpy": [0.0, 0.0, 0.01],
                                                           "method": "scan matching vs wall", "date": "2026-12-01"}
    operational["drive_geometry"]["calibration"] = {"wheel_radius": 0.0335, "wheel_separation": 0.3122, "notes": "UMBmark"}
    merged, notes = merge_with_operational(candidate, operational, "abc")
    laser = merged["frames"]["laser_frame"]
    assert laser["xyz"] == [0.1355, 0.001, 0.2175] and laser["source"] == "calibration"
    assert laser["cad_nominal"]["xyz"] == candidate["frames"]["laser_frame"]["xyz"]
    assert merged["drive_geometry"]["calibration"]["wheel_separation"] == 0.3122
    from billiebot_onshape.generate import effective_drive
    assert effective_drive(merged) == {"wheel_radius": 0.0335, "wheel_separation": 0.3122}
    assert any("laser_frame" in n for n in notes)
    assert validate_geometry_schema(merged) == []


def test_sync_check_detects_drift(cfg, tmp_repo, tmp_config):
    text = _candidate_text(cfg)
    pkg = tmp_repo / "billiebot_ws/src/billiebot_description"
    plan, _ = plan_apply(tmp_repo, text, REPO / "tools/onshape/ros_overlay", pkg, sha256_text(text))
    write_changes(plan)
    args = ["sync-check", "--config-dir", str(tmp_config), "--repo-root", str(tmp_repo)]
    assert cli.main(args) == 0
    bd = tmp_repo / "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
    bd.write_text(bd.read_text().replace("wheel_separation: 0.31", "wheel_separation: 0.298"))
    assert cli.main(args) == 1
