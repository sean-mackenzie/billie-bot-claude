"""Synthetic mode eligibility for the two safety nodes (OD-INC4-01 positive controls; E2 only).

Python imports this file at start-up when a test puts its directory on PYTHONPATH and names a JSON file in
E2_SYNTHETIC_ELIGIBILITY; nothing in the workspace installs, imports or knows it. It replaces one function,
billiebot_safety.eligibility.evaluate, the only place where permission enters the supervisor. Everything behind it (the other
thirteen conditions, the verified snapshot, limits, leases, both receivers) is the installed production code. The snapshot, the
runtime identity and the motor driver keep stating that no mode is authorized.

It refuses to work outside the non-physical execution contract and for the data source PHYSICAL, which the production
code refuses under that contract as well.

Python loads one sitecustomize only; when E2_HOST_FAULTS is set as well, this file runs e2/host_faults/sitecustomize.py too.

  {"manual": true, "mission": true, "map_ids": ["e2-map"], "limits": [v, w, wheel, dv, dw] or null}
"""

import json
import os
import runpy
from pathlib import Path


def _install(spec: dict, note: Path) -> None:
    from billiebot_base.authorization import SOURCE_MANUAL, SOURCE_NAVIGATION, Envelope
    from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV
    from billiebot_safety import eligibility
    if not os.environ.get(NON_PHYSICAL_ENV):
        raise SystemExit("synthetic eligibility refused: not under the non-physical execution contract")
    real = eligibility.evaluate

    def evaluate(snapshot, data_source):
        if data_source not in ("MOCK", "SIMULATED", "REPLAY"):
            raise SystemExit(f"synthetic eligibility refused for data source {data_source!r}")
        original = real(snapshot, data_source)
        assert all(original.reasons.values()), "the production evaluation of a non-physical snapshot must refuse every mode"
        limits = Envelope(0, *spec["limits"]) if spec.get("limits") else original.limits
        reasons = {s: () if spec[mode] else original.reasons[s] for s, mode in ((SOURCE_MANUAL, "manual"), (SOURCE_NAVIGATION, "mission"))}
        with open(note, "a", encoding="utf-8") as f:
            f.write(json.dumps({"pid": os.getpid(), "data_source": data_source, "production_reasons": {str(k): list(v) for k, v in original.reasons.items()},
                                "synthetic": spec}) + "\n")
        return eligibility.Eligibility(reasons, limits, tuple(spec.get("map_ids") or ()), "SYNTHETIC (E2 test provider)")
    eligibility.evaluate = evaluate


if os.environ.get("E2_SYNTHETIC_ELIGIBILITY"):
    _path = Path(os.environ["E2_SYNTHETIC_ELIGIBILITY"])
    _install(json.loads(_path.read_text(encoding="utf-8")), _path.with_suffix(".used.jsonl"))
    if os.environ.get("E2_HOST_FAULTS"):
        runpy.run_path(str(Path(__file__).resolve().parents[1] / "host_faults" / "sitecustomize.py"))
