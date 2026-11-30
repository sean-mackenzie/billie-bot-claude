"""CR-02: repeatable CAD-to-ROS integration across CAD revisions (end-to-end, CLI entry points).

Everything happens in a temporary repository built from the LEGACY fixture, with synthetic CAD
data in a temporary response cache. The verification evidence written here is synthetic test
evidence confined to that temporary repository; it is never credited as real ROS / Gazebo evidence.
"""

from __future__ import annotations

import csv

import pytest
import synthetic
import yaml
from conftest import build_repo, synthetic_url

from billiebot_onshape import cli
from billiebot_onshape.errors import ApplyRefused
from billiebot_onshape.fetch import ResponseCache
from billiebot_onshape.model_checks import D11_REQUIRED
from billiebot_onshape.ros_check import CONTAINER_REQUIRED, stage_fingerprint
from billiebot_onshape.transforms import matrix_to_quaternion_xyzw, rpy_to_matrix
from billiebot_onshape.urls import parse_document_url

VID2 = "0123456789abcdef0123abcd"
OP = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
BASE = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
NAV = "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"
pytestmark = pytest.mark.ros   # uses the xacro package for the ROS integration checks


def _store(cache_dir, url, raw, name):
    ref = parse_document_url(url)
    cache = ResponseCache(cache_dir, ref, enabled=True)
    t = "2026-01-01T00:00:00+00:00"
    cache.store("version_info", "/v", None, dict(raw.version_info, name=name), t)
    cache.store("assembly_definition", "/a", None, raw.assembly, t)
    cache.store("assembly_mass", "/am", None, raw.assembly_mass, t)
    for el in raw.mass_override:
        cache.store(f"part_mass_override_{el.slug}", "/m", None, raw.mass_override[el], t)
        cache.store(f"part_mass_plain_{el.slug}", "/m", None, raw.mass_plain[el], t)
        cache.store(f"part_metadata_{el.slug}", "/md", None, raw.metadata[el], t)
    for key, bbox in raw.bbox.items():
        cache.store(f"part_bbox_{key.slug}", "/b", None, bbox, t)
    for key, bd in raw.body_details.items():
        cache.store(f"body_details_{key.slug}", "/bd", None, bd, t)


def _lidar_forward_5mm(asm):
    occ = next(o for o in asm["rootAssembly"]["occurrences"] if o["path"] == ["Ilidar"])
    occ["transform"][3] += 0.005
    return asm


def _raw_v2():
    raw = synthetic.raw_data(_lidar_forward_5mm)
    raw.assembly_mass = synthetic.assembly_mass_for(raw)
    return raw


@pytest.fixture
def life(tmp_path):
    repo = build_repo(tmp_path / "repo", "legacy")
    cfg_dir = repo / "tools/onshape/config"
    asm = yaml.safe_load((cfg_dir / "assembly.yaml").read_text())
    asm["onshape"].update({"document_id": synthetic.DID, "reference_id": synthetic.VID, "element_id": synthetic.EID,
                           "previous_reference_ids": []})
    asm["paths"].update({"output_dir": str(tmp_path / "out"), "candidate_dir": str(tmp_path / "out/candidate"),
                         "docs_dir": str(tmp_path / "docs"), "cache_dir": str(tmp_path / "cache")})
    (cfg_dir / "assembly.yaml").write_text(yaml.safe_dump(asm, sort_keys=False))
    _store(tmp_path / "cache", synthetic_url(), synthetic.raw_data(), "Synthetic v1")
    _store(tmp_path / "cache", synthetic_url(VID2), _raw_v2(), "Synthetic v2")
    return {"repo": repo, "cfg": cfg_dir, "out": tmp_path / "out"}


def run(life, *args):
    return cli.main([*args, "--config-dir", str(life["cfg"]), "--repo-root", str(life["repo"])])


def _manifest(life):
    return yaml.safe_load((life["out"] / "candidate/approval_manifest.yaml").read_text())


def _diff_rows(life):
    with (life["out"] / "geometry_diff.csv").open() as fh:
        return list(csv.DictReader(fh))


def _write_test_evidence(life):
    """SYNTHETIC verification evidence for the candidate in this temporary repository only."""
    repo, text = life["repo"], (life["out"] / "candidate/geometry.yaml").read_text()
    out = repo / "tools/onshape/.cache/ros_verify/candidate"
    out.mkdir(parents=True, exist_ok=True)
    (out / "stage_sha256.txt").write_text(stage_fingerprint(repo / "tools/onshape/ros_overlay", text) + "\n")
    (out / "summary.txt").write_text("\n".join([*CONTAINER_REQUIRED, "COMPLETE"]) + "\n")
    (out / "exit_status.txt").write_text("0\n")
    manifest = _manifest(life)
    nav = next((c for c in manifest["binding"]["changes"] if c["path"] == NAV), None)
    if nav is not None:
        d11 = repo / "tools/onshape/.cache/d11_verify"
        d11.mkdir(parents=True, exist_ok=True)
        (d11 / "nav2_sha256.txt").write_text(nav["result_sha256"] + "\n")
        (d11 / "summary.txt").write_text("\n".join(["dwb_critics test", *D11_REQUIRED, "COMPLETE"]) + "\n")
        (d11 / "exit_status.txt").write_text("0\n")


def test_repeatable_cad_to_ros_lifecycle(life, monkeypatch):
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    repo = life["repo"]

    # 1-2. Legacy architecture -> first candidate
    assert not (repo / OP).exists()
    assert run(life, "pipeline", "--offline") == 0
    first = _manifest(life)
    assert first["binding"]["integration_ready"] is True
    assert any(r["parameter"].startswith("base_footprint") and r["proposed_action"].startswith("add") for r in _diff_rows(life))

    # 3-5. Evidence + approval -> apply with the real mechanism
    assert run(life, "apply", "--approve-sha256", first["approval_sha256"]) == ApplyRefused.exit_code   # no evidence yet
    _write_test_evidence(life)
    assert run(life, "apply", "--approve-sha256", first["approval_sha256"]) == 0
    op = yaml.safe_load((repo / OP).read_text())
    assert op["status"] == "approved" and op["source"]["onshape"]["reference_id"] == synthetic.VID
    assert run(life, "sync-check") == 0

    # 6-7. Same CAD again against the INTEGRATED repository: values read correctly, no migration replayed
    assert run(life, "pipeline", "--offline") == 0
    rows = _diff_rows(life)
    assert rows and not [r for r in rows if r["severity"] in ("major", "minor", "unresolved", "blocking")], \
        [(r["parameter"], r["severity"]) for r in rows if r["severity"] not in ("none", "n/a", "info")]
    by = {r["parameter"]: r for r in rows}
    assert by["noir_link (excluded hardware)"]["proposed_action"] == "no change"
    assert by["footprint (local_costmap)"]["severity"] == "none" and by["footprint (global_costmap)"]["severity"] == "none"
    assert by["chassis_bottom_plate_collision (box: dims / origin / rotation)"]["severity"] == "none"
    assert by["chassis inertial (mass / COM / tensor)"]["severity"] == "none"
    assert not any(r["parameter"].startswith(("chassis_box", "laser_frame_mass", "robot_radius")) for r in rows)
    assert _manifest(life)["binding"]["changes"] == []          # nothing to apply for the same CAD version

    # 12 (setup). The operator records calibrations in the operational geometry (and syncs base_driver)
    op = yaml.safe_load((repo / OP).read_text())
    laser = op["frames"]["laser_frame"]
    laser["cad_nominal"] = {"xyz": list(laser["xyz"]), "rpy": list(laser["rpy"])}
    laser["calibration"] = {"xyz": [0.1355, 0.001, 0.2175], "rpy": [0.0, 0.0, 0.01], "method": "scan matching vs wall"}
    laser["xyz"], laser["rpy"] = [0.1355, 0.001, 0.2175], [0.0, 0.0, 0.01]
    laser["quaternion_xyzw"] = [float(v) for v in matrix_to_quaternion_xyzw(rpy_to_matrix(0.0, 0.0, 0.01))]   # consistent record
    op["drive_geometry"]["calibration"]["wheel_separation"] = 0.3122
    (repo / OP).write_text(yaml.safe_dump(op, sort_keys=False))
    base = (repo / BASE).read_text()
    (repo / BASE).write_text(base.replace("wheel_separation: 0.31", "wheel_separation: 0.3122"))
    assert run(life, "sync-check") == 0

    # 8-11. Second CAD version (LiDAR moved 5 mm forward): only the real changes are reported
    asm = yaml.safe_load((life["cfg"] / "assembly.yaml").read_text())
    asm["onshape"]["reference_id"] = VID2
    (life["cfg"] / "assembly.yaml").write_text(yaml.safe_dump(asm, sort_keys=False))
    assert run(life, "pipeline", "--offline") == 0
    rows = _diff_rows(life)
    by = {r["parameter"]: r for r in rows}
    assert by["laser_frame.x"]["severity"] == "major" and float(by["laser_frame.x"]["absolute_difference"]) == pytest.approx(5.0)
    assert "calibrated pose active" in by["laser_frame.x"]["notes"]
    for unchanged in ("laser_frame.y", "laser_frame.z", "oakd_link.x", "left_wheel.y", "caster_wheel.x", "footprint (local_costmap)",
                      "chassis_top_plate_collision (box: dims / origin / rotation)", "left_wheel inertial (mass / COM / tensor)"):
        assert by[unchanged]["severity"] == "none", (unchanged, by[unchanged])
    assert by["chassis inertial (mass / COM / tensor)"]["severity"] != "none"   # the LiDAR mass moved with it
    sep = {r["parameter"]: r for r in rows if r["parameter"].startswith("wheel_separation")}
    effective = next(r for k, r in sep.items() if "effective" in k)
    assert effective["severity"] == "none" and "calibrated" in effective["notes"]     # base_driver = calibrated value
    second = _manifest(life)
    assert second["approval_sha256"] != first["approval_sha256"] and second["binding"]["source"]["reference_id"] == VID2

    # 13. The new candidate needs its own approval AND its own verification evidence
    assert run(life, "apply", "--approve-sha256", first["approval_sha256"]) == ApplyRefused.exit_code      # stale approval
    assert run(life, "apply", "--approve-sha256", second["approval_sha256"]) == ApplyRefused.exit_code     # stale evidence
    _write_test_evidence(life)

    # 14-15. Apply the second candidate; calibrations survive, nominal updated
    assert run(life, "apply", "--approve-sha256", second["approval_sha256"]) == 0
    op = yaml.safe_load((repo / OP).read_text())
    laser = op["frames"]["laser_frame"]
    assert laser["xyz"] == [0.1355, 0.001, 0.2175] and laser["source"] == "calibration"                   # calibration kept
    assert laser["cad_nominal"]["xyz"][0] == pytest.approx(0.134 + 0.005)                                 # new CAD nominal
    assert op["drive_geometry"]["calibration"]["wheel_separation"] == 0.3122
    assert op["source"]["onshape"]["reference_id"] == VID2
    assert "wheel_separation: 0.3122" in (repo / BASE).read_text()
    assert run(life, "sync-check") == 0
