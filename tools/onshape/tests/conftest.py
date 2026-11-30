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
