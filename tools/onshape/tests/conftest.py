from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
import yaml

TESTS = Path(__file__).resolve().parent
TOOL_ROOT = TESTS.parent
REPO = TOOL_ROOT.parents[1]
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(TOOL_ROOT))

from billiebot_onshape.config import load_config  # noqa: E402


@pytest.fixture
def repo() -> Path:
    return REPO


@pytest.fixture
def cfg():
    """The real pipeline configuration, but pointed at the synthetic document (immutable 'v')."""
    import synthetic

    return load_config(repo_root=REPO, url=f"https://cad.onshape.com/documents/{synthetic.DID}/v/{synthetic.VID}/e/{synthetic.EID}")


@pytest.fixture
def tmp_config(tmp_path: Path):
    """A copy of the config directory whose output / cache / docs paths point into tmp_path."""
    import synthetic

    cdir = tmp_path / "config"
    shutil.copytree(TOOL_ROOT / "config", cdir)
    asm = yaml.safe_load((cdir / "assembly.yaml").read_text())
    asm["onshape"].update({"document_id": synthetic.DID, "reference_id": synthetic.VID, "element_id": synthetic.EID})
    asm["paths"].update({
        "output_dir": str(tmp_path / "out"), "candidate_dir": str(tmp_path / "out" / "candidate"),
        "docs_dir": str(tmp_path / "docs"), "cache_dir": str(tmp_path / "cache"),
    })
    (cdir / "assembly.yaml").write_text(yaml.safe_dump(asm, sort_keys=False))
    return cdir


# ---- Repository-state fixtures (CR-02) ---------------------------------------------------------
# Every test that depends on the BillieBot software baseline names the state it verifies:
#   legacy_repo      pre-application architecture: the 14 operational files from the immutable fixture
#                    tests/fixtures/legacy_operational (bytes == the historical manifest base hashes),
#                    the 4 files created by `apply` removed.
#   integrated_repo  post-application architecture: a copy of the current repository.
# Both are temporary copies; the user's working tree is never modified. No network, no git.
LEGACY_FIXTURE = TESTS / "fixtures" / "legacy_operational"
CREATED_BY_APPLY = (
    "billiebot_ws/src/billiebot_description/config/geometry.yaml",
    "billiebot_ws/src/billiebot_description/config/legacy/noir_camera.yaml",
    "billiebot_ws/src/billiebot_description/urdf/cad_macros.xacro",
    "billiebot_ws/src/billiebot_description/urdf/gazebo_sim.xacro",
)
_COPY = ("billiebot_ws/src", "firmware/sensor_nano", "tools/onshape/config", "tools/onshape/ros_overlay", "tools/onshape/scripts")
_IGNORE = shutil.ignore_patterns("build", "install", "log", "__pycache__", ".pytest_cache", "*.pyc")


def build_repo(dest: Path, state: str) -> Path:
    """Materialise a repository in `state` ('legacy' | 'integrated') under `dest`."""
    for rel in _COPY:
        shutil.copytree(REPO / rel, dest / rel, ignore=_IGNORE)
    if state == "legacy":
        for src in LEGACY_FIXTURE.rglob("*"):
            if src.is_file() and src.name != "README.md":
                shutil.copy2(src, dest / src.relative_to(LEGACY_FIXTURE))
        for rel in CREATED_BY_APPLY:
            (dest / rel).unlink(missing_ok=True)
        legacy_dir = dest / "billiebot_ws/src/billiebot_description/config/legacy"
        if legacy_dir.is_dir() and not any(legacy_dir.iterdir()):
            legacy_dir.rmdir()
    elif state != "integrated":
        raise ValueError(state)
    return dest


@pytest.fixture
def legacy_repo(tmp_path) -> Path:
    return build_repo(tmp_path / "legacy_repo", "legacy")


@pytest.fixture
def integrated_repo(tmp_path) -> Path:
    return build_repo(tmp_path / "integrated_repo", "integrated")


def synthetic_url(vid: str | None = None) -> str:
    import synthetic

    return f"https://cad.onshape.com/documents/{synthetic.DID}/v/{vid or synthetic.VID}/e/{synthetic.EID}"


@pytest.fixture
def legacy_cfg(legacy_repo):
    """Pipeline configuration against the synthetic CAD document, run on the LEGACY repository."""
    return load_config(repo_root=legacy_repo, url=synthetic_url())


@pytest.fixture
def integrated_cfg(integrated_repo):
    """Pipeline configuration against the synthetic CAD document, run on the INTEGRATED repository."""
    return load_config(repo_root=integrated_repo, url=synthetic_url())
