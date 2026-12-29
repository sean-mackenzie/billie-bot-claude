"""A commissioning tool for E2: the production authorization boundary in front of the simulated Motor Nano (#91; V2-SAF-023).

    python3 -m billiebot_tests.e2_harness.commissioning_adapter <plan.json>

It decides nothing. Admission, every line, the end of a burst and the end of the session are billiebot_common.commissioning's; the port is opened by the
driver's own Endpoint, which accepts simulator endpoints only for a nonphysical data source. It refuses to start outside the nonphysical
execution contract and for the data source PHYSICAL. It is no commissioning tool for a robot (those are #103).

plan: {"request": {...}, "admit": {...}, "port", "endpoint_dir", "steps": [[line or null, seconds], ...], "result": path}
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from billiebot_base.motor_protocol import BAUD
from billiebot_base.serial_port import Endpoint
from billiebot_common import commissioning as cm
from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV


def main(argv: list[str]) -> int:
    plan = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    if not os.environ.get(NON_PHYSICAL_ENV) or plan["request"]["data_source"] not in ("MOCK", "SIMULATED"):
        raise SystemExit("E2 adapter refused: nonphysical execution only")
    result = {"admitted": False, "reasons": [], "steps": [], "stops": []}

    def save() -> None:
        Path(plan["result"]).write_text(json.dumps(result), encoding="utf-8")

    def saved() -> threading.Thread:
        """A session writes its result beside the loop: a slow disk must not change when the lines are sent."""
        text = json.dumps(result)
        t = threading.Thread(target=lambda: Path(plan["result"]).write_text(text, encoding="utf-8"), daemon=True)
        t.start()
        return t
    writer = None
    try:
        session = cm.admit(cm.Request(**{**plan["request"], "devices": tuple(plan["request"]["devices"])}), **plan["admit"])
    except cm.Refused as exc:
        result["reasons"] = exc.reasons
        save()
        return 3
    result["admitted"] = True
    port = Endpoint("motor_nano", plan["request"]["data_source"], plan["port"], plan["endpoint_dir"], os.environ).open(BAUD)

    def send(line: str) -> None:
        port.write(line.encode("ascii") + b"\r", 0.1)
    try:
        for line, seconds in plan["steps"]:
            if line is not None:
                step = {"t": time.time(), "line": line, "sent": False, "reasons": []}
                result["steps"].append(step)
                try:
                    send(session.authorize(line))
                    step["sent"] = True
                except cm.Refused as exc:
                    step["reasons"] = exc.reasons
            if writer is None or not writer.is_alive():
                writer = saved()
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                if session.stop_due():
                    send(session.authorize(cm.STOP))
                    result["stops"].append({"t": time.time(), "state": session.state, "reason": session.reason})
                port.read(0.01)
        session.finish()
    finally:
        result.update(state=session.state, reason=session.reason)
        session.close()
        port.close()
        if writer is not None:
            writer.join()
        save()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
