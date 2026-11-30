"""Live, read-only checks against the configured Onshape baseline.

Deselected by default (pytest.ini addopts -m 'not live'). Run explicitly with credentials in the
environment:  pytest -m live
"""

from __future__ import annotations

import os

import numpy as np
import pytest
from conftest import REPO

from billiebot_onshape.client import OnshapeClient
from billiebot_onshape.config import load_config
from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.fetch import Fetcher

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not (os.environ.get("ONSHAPE_ACCESS_KEY") and os.environ.get("ONSHAPE_SECRET_KEY")),
                       reason="Onshape credentials not configured"),
]


def test_live_assembly_and_base_identity():
    cfg = load_config(repo_root=REPO)
    client = OnshapeClient.from_env(cfg.ref.base_url, allowed_hosts=cfg.client_settings["allowed_hosts"])
    raw = Fetcher(cfg, client, refresh=False).fetch_assembly()
    ex = compute_extraction(raw, cfg)
    base = ex.frames["base_link"]
    assert base.T_global is not None and np.allclose(base.T_global, np.eye(4), atol=1e-9)
    assert ex.frames["left_wheel"].pose is not None and ex.frames["right_wheel"].pose is not None


def test_live_revised_baseline_masses_and_plates(tmp_path):
    """New version 3d86b20d: corrected masses present, both plates resolve, NoIR absent (excluded).
    Uses a temporary cache: a refresh must never rewrite the cache the candidate was generated from."""
    cfg = load_config(repo_root=REPO)
    cfg.raw["assembly"]["paths"]["cache_dir"] = str(tmp_path / "cache")
    assert cfg.ref.wvm_id == "3d86b20da18c3e7ed1202307"
    client = OnshapeClient.from_env(cfg.ref.base_url, allowed_hosts=cfg.client_settings["allowed_hosts"])
    ex = compute_extraction(Fetcher(cfg, client, refresh=True).fetch_all(), cfg)   # fresh: never the previous version's cache
    masses = {c.occurrence.name_path: c.mass_kg for c in ex.components}
    assert masses["GeekPi PD Board <1>"] == pytest.approx(0.060, abs=1e-9)
    assert masses["JGA25_ShaftMount <1>"] == pytest.approx(0.030, abs=1e-9) and masses["JGA25_ShaftMount <2>"] == pytest.approx(0.030, abs=1e-9)
    assert not ex.mass.missing_parts and ex.mass.total_cad.mass == pytest.approx(ex.mass.onshape_assembly.mass, rel=1e-9)
    assert ex.mass.total_cad.mass == pytest.approx(2.609, abs=0.001)
    assert [p.status for p in ex.collision.plates] == ["ok", "ok"] and len(ex.collision.primitives) == 5
    assert ex.frames["noir_link"].status == "excluded_not_applicable"
