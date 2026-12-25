"""The repository-state fixtures are what they claim to be (CR-02)."""

from __future__ import annotations

import hashlib
import subprocess

import yaml
from conftest import CREATED_BY_APPLY, LEGACY_FIXTURE, REPO

from billiebot_onshape.existing import OPERATIONAL_GEOMETRY, load_operational_geometry


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_legacy_fixture_matches_the_historical_manifest_base_hashes():
    manifest = yaml.safe_load((REPO / "hardware/geometry/candidate/approval_manifest.yaml").read_text())
    assert manifest["approval_sha256"] == "eb6a6e2b0780dacaf0f47cbd192b453ff9f1038211dcde1886642f6c7319aa6b"
    modified = [c for c in manifest["binding"]["changes"] if c["action"] == "modify"]
    assert len(modified) == 14
    for change in modified:
        assert _sha(LEGACY_FIXTURE / change["path"]) == change["base_sha256"], change["path"]
    assert sorted(c["path"] for c in manifest["binding"]["changes"] if c["action"] == "create") == sorted(CREATED_BY_APPLY)


def test_legacy_repo_is_pre_application(legacy_repo):
    assert load_operational_geometry(legacy_repo) == (None, None)
    for rel in CREATED_BY_APPLY:
        assert not (legacy_repo / rel).exists()
    assert "wheel_separation: 0.298" in (legacy_repo / "billiebot_ws/src/billiebot_base/config/base_driver.yaml").read_text()


#: The one Tier 2 file whose non-geometric content the owner has authorized to change since the
#: application (OD-INC3-01, INC-3; ICP §9.2). Every other integrated file is still byte-identical.
OD_INC3_01 = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
ANCHOR = "96348de285a8f4d65502acbede5bbe376d88e2a6"


def _anchored(path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{ANCHOR}:{path}"], check=True, capture_output=True).stdout


def test_integrated_repo_matches_the_application_record(integrated_repo):
    record = yaml.safe_load((REPO / "hardware/geometry/approved/approval_record.yaml").read_text())
    assert record["approval_sha256"] == "eb6a6e2b0780dacaf0f47cbd192b453ff9f1038211dcde1886642f6c7319aa6b"
    assert OD_INC3_01 in {f["path"] for f in record["files"]}
    for f in record["files"]:
        if f["path"] != OD_INC3_01:
            assert _sha(integrated_repo / f["path"]) == f["result_sha256"], f["path"]
    # The authorized file: the record still describes the anchored bytes, and the six protected values
    # of the current file equal the anchored ones (the guard's T2-BASE checks the same independently).
    applied = _anchored(OD_INC3_01)
    assert hashlib.sha256(applied).hexdigest() == next(f["result_sha256"] for f in record["files"] if f["path"] == OD_INC3_01)
    now = yaml.safe_load((integrated_repo / OD_INC3_01).read_text())["base_bridge"]["ros__parameters"]
    then = yaml.safe_load(applied)["base_bridge"]["ros__parameters"]
    assert now == {k: then[k] for k in ("wheel_radius", "wheel_separation", "odom_frame", "base_frame",
                                        "left_joint_name", "right_joint_name")}
    geom, problem = load_operational_geometry(integrated_repo)
    assert problem is None and geom["status"] == "approved" and (integrated_repo / OPERATIONAL_GEOMETRY).is_file()
