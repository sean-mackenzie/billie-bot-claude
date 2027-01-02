"""A commissioning tool for E2: the production authorization boundary in front of the simulated Motor Nano (#91; V2-SAF-023).

    python3 -m billiebot_tests.e2_harness.commissioning_adapter <plan.json>

It decides nothing. Admission, the device, every line, the end of a burst and the end of the session are billiebot_common.commissioning's: the port is
opened inside `Session.open` and written inside `Session.dispatch`. It is opened by the driver's own Endpoint, for the device named in the plan, which accepts simulator endpoints only for a nonphysical data source. It refuses to start outside the nonphysical
execution contract and for the data source PHYSICAL. It is no commissioning tool for a robot (those are #103).

plan: {"request": {...}, "admit": {...}, "port", "endpoint_dir", "device" (default motor_nano), "steps": [[line or null, seconds], ...], "result": path,
"wall_shifts": [[seconds after the start of the tool, offset in s], ...] (optional: what the boundary is given as the date; the clock of the host stays as it is)}
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from billiebot_base.motor_protocol import BAUD
from billiebot_base.serial_port import Endpoint, PortError
from billiebot_common import commissioning as cm
from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV


def main(argv: list[str]) -> int:
    plan = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    if not os.environ.get(NON_PHYSICAL_ENV) or plan["request"]["data_source"] not in ("MOCK", "SIMULATED"):
        raise SystemExit("E2 adapter refused: nonphysical execution only")
    began = time.monotonic()

    def wall() -> float:
        return time.time() + sum(offset for after, offset in plan.get("wall_shifts", ()) if time.monotonic() - began >= after)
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
        session = cm.admit(cm.Request(**{**plan["request"], "devices": tuple(plan["request"]["devices"])}), **plan["admit"], wall=wall)
    except cm.Refused as exc:
        result["reasons"] = exc.reasons
        save()
        return 3
    result["admitted"] = True
    device = plan.get("device", "motor_nano")
    try:
        port = session.open(device, lambda: Endpoint(device, plan["request"]["data_source"], plan["port"], plan["endpoint_dir"], os.environ).open(BAUD),
                            endpoint=plan["port"])
    except (cm.Refused, PortError) as exc:
        result["reasons"] = getattr(exc, "reasons", [str(exc)])
        session.close()
        result.update(state=session.state, reason=session.reason)
        save()
        return 4

    def write(line: str) -> bool:
        data = line.encode("ascii") + b"\r"
        return port.write(data, 0.1) == len(data)

    def stop_when_due() -> None:
        if session.stop_due():
            session.dispatch(cm.STOP, write)
            result["stops"].append({"t": time.time(), "state": session.state, "reason": session.reason})
    try:
        for line, seconds in plan["steps"]:
            if line is not None:
                step = {"t": time.time(), "line": line, "sent": False, "reasons": []}
                result["steps"].append(step)
                try:
                    step["sent"] = session.dispatch(line, write)
                except cm.Refused as exc:
                    step["reasons"] = exc.reasons
                step["returned"] = time.time()
                stop_when_due()
            if writer is None or not writer.is_alive():
                writer = saved()
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                stop_when_due()
                port.read(0.01)
        session.finish()
        stop_when_due()                                      # a plan that ends with the output on
    finally:
        port.close()
        session.close()
        result.update(state=session.state, reason=session.reason, unlogged=session.unlogged, lost=len(session.lost), silent=getattr(session, "silent", None))
        if writer is not None:
            writer.join()
        save()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
