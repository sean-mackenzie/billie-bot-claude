"""Version comparison: intended mass corrections vs unexpected geometry changes."""

from __future__ import annotations

import synthetic

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.version_compare import compare_extractions, summarize_diff


def _previous(raw):
    """The previous baseline: hubs without mass, PD board 0.230 kg (as in v 98f64c5c)."""
    el = next(iter(raw.mass_override))
    for pid, mass in (("Phub", 0.0), ("Ppd", 0.230)):
        b = raw.mass_override[el]["bodies"][pid]
        b["mass"] = [mass] * 3
        b["hasMass"] = mass > 0
    item = next(i for i in raw.metadata[el]["items"] if i["partId"] == "Phub")
    item["properties"] = [p for p in item["properties"] if p["name"] != "Mass"] + [{"name": "Mass", "value": None}]
    return raw


def test_mass_only_revision_is_classified_as_intended(cfg):
    prev = compute_extraction(_previous(synthetic.raw_data()), cfg)
    cur = compute_extraction(synthetic.raw_data(), cfg)
    rows = compare_extractions(prev, cur)
    s = summarize_diff(rows)
    assert "unexpected_geometry_change" not in s and "added" not in s and "removed" not in s
    changed = {(r.category, r.item) for r in rows if r.classification == "intended_mass_correction"}
    assert {("mass", "GeekPi PD Board <1>"), ("mass", "JGA25_ShaftMount <1>"), ("mass", "JGA25_ShaftMount <2>")} <= changed
    total = next(r for r in rows if r.quantity == "total CAD mass (kg)")
    assert total.difference == round(-0.230 + 0.060 + 2 * 0.030, 6)


def test_unexpected_geometry_and_connector_changes_are_flagged(cfg):
    prev = compute_extraction(synthetic.raw_data(), cfg)

    def mutate(asm):
        occ = next(o for o in asm["rootAssembly"]["occurrences"] if o["path"] == ["Ioakd"])
        occ["transform"][3] += 0.002        # OAK-D moved 2 mm forward
        return asm

    cur = compute_extraction(synthetic.raw_data(mutate), cfg)
    rows = compare_extractions(prev, cur)
    flagged = {(r.category, r.item) for r in rows if r.classification == "unexpected_geometry_change"}
    assert ("occurrence", "OAK-D Lite <1>") in flagged and ("frame", "oakd_link") in flagged
    assert any(c == "connector" and i.startswith("frame_oakd_link @") for c, i in flagged)
