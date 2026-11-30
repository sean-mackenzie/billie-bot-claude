"""The repository-state fixtures are what they claim to be (CR-02)."""

from __future__ import annotations

import hashlib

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


def test_integrated_repo_matches_the_application_record(integrated_repo):
    record = yaml.safe_load((REPO / "hardware/geometry/approved/approval_record.yaml").read_text())
    assert record["approval_sha256"] == "eb6a6e2b0780dacaf0f47cbd192b453ff9f1038211dcde1886642f6c7319aa6b"
    for f in record["files"]:
        assert _sha(integrated_repo / f["path"]) == f["result_sha256"], f["path"]
    geom, problem = load_operational_geometry(integrated_repo)
    assert problem is None and geom["status"] == "approved" and (integrated_repo / OPERATIONAL_GEOMETRY).is_file()
