"""E1: the persistent history of the battery policy (V2-PWR-008; OD-INC5-03)."""

import json
import os

import pytest

from billiebot_safety.battery_core import History
from billiebot_safety.power_history import FILE, HistoryStore


def test_a_history_survives_a_restart(tmp_path):
    for h in (History("b-1"), History("b-1", True), History("b-1", True, True)):
        assert HistoryStore(tmp_path).save(h) == "" and HistoryStore(tmp_path).load() == h


def test_a_missing_file_is_not_a_new_boundary(tmp_path):
    h = HistoryStore(tmp_path).load()
    assert not h.established and "not known" in h.problem
    h.critical = True
    assert HistoryStore(tmp_path).save(h) == ""
    again = HistoryStore(tmp_path).load()
    assert again.critical and not again.established, "writing it does not make it known"


@pytest.mark.parametrize("change", [lambda d: d.update(critical=False), lambda d: d.update(boundary="b-2"), lambda d: d.pop("sha256"), lambda d: d.update(format="x"),
                                    lambda d: d.update(warning="no")])
def test_a_changed_file_is_not_trusted_and_is_kept(tmp_path, change):
    HistoryStore(tmp_path).save(History("b-1", True, True))
    doc = json.loads((tmp_path / FILE).read_text())
    change(doc)
    (tmp_path / FILE).write_text(json.dumps(doc))
    h = HistoryStore(tmp_path).load()
    assert not h.established and h.problem and [p for p in tmp_path.iterdir() if "unreadable" in p.name]


def test_an_unwritable_directory_is_reported(tmp_path, monkeypatch):
    def full(*a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "fsync", full)
    assert "not written" in HistoryStore(tmp_path).save(History("b-1", True)) and list(tmp_path.iterdir()) == []


def test_no_operational_code_creates_or_changes_a_boundary():
    """The only assignment of a boundary is the one read back from the file."""
    from pathlib import Path

    import billiebot_safety
    code = {f.name: f.read_text() for f in Path(billiebot_safety.__file__).parent.glob("*.py")}
    assert [n for n, x in code.items() if ".boundary =" in x or "boundary=" in x] == []
    assert [n for n, x in sorted(code.items()) if "History(" in x and n != "battery_core.py"] == ["power_history.py"]
