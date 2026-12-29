"""Independent PR #121 regression for INC4B6-F01 (FAULT_COMM), reviewed at 35f2f84.

Place beside billiebot_ws/src/billiebot_base/test/test_reset_stop.py in a built
and sourced isolated checkout. From the repository root run

python3 -m pytest -q -p no:anyio billiebot_ws/src/billiebot_base/test/test_inc4b6_review.py

Uses only the existing scripted Motor Nano peer and controlled clock. No ROS
graph or hardware. At 43ddc8c and 35f2f84, the full write passes and cuts 0..5
fail. This checks detection well AFTER every possible retained target expired.
It makes no assumption about whether to count motion during the uncertain
interval. Measure exact timing separately against P-MOB-18 and SVO-MOB-014.
"""

import pytest

from billiebot_base import motor_driver_core as core
from test_reset_stop import driven, imposed, is_target, is_zero


@pytest.mark.parametrize("cut", [None, 0, 1, 2, 3, 4, 5])
def test_motion_long_after_a_communication_fault_stop(cut):
    rig = driven()
    # Drop motor target replies only. Keep encoder feedback available.
    rig.port.rules = [(is_target, "drop")]
    if cut is not None:
        rig.port.rules.append((is_zero, ("short", cut)))
    for _ in range(12):
        fault = rig.drive(0.2)
        if fault.state == core.FAULT_COMM:
            break
    assert fault.state == core.FAULT_COMM and fault.resets_detected == 0
    assert any("FLT-BASE-COMM" in reason for reason in fault.reasons)
    assert fault.zero_command == (core.ZERO_ISSUED if cut is None else core.ZERO_NOT_ISSUED)
    rig.port.rules = []
    at_fault = len(rig.port.written)

    # Four seconds of quiet wheels separate this from failure to stop.
    # Then apply a new, independent movement for 300 cycles at 30 Hz.
    quiet = imposed(rig, 0, 0, 120)
    assert quiet[-1].t - fault.t > 3.9
    assert quiet[-1].measured_cpf == (0.0, 0.0)
    assert quiet[-1].events[core.FLT_UNCOMMANDED] == 0
    moving = imposed(rig, 10, 10, 300)
    assert all(r.state == core.FAULT_COMM and r.resets_detected == 0 for r in quiet + moving)
    assert all(r.measured_cpf and min(r.measured_cpf) >= 3 for r in moving)
    assert all(0 < b.sample.t - a.sample.t < 0.05 for a, b in zip(moving, moving[1:]))
    assert moving[-1].sample.t - moving[0].sample.t > 9.9

    # No second motor request. A known safe prefix can be terminated once.
    writes = [data for _, data in rig.port.written[at_fault:]]
    assert set(writes) <= {b"\r", b"e\r"} and writes.count(b"\r") <= 1
    events = moving[-1].events
    assert events[core.FLT_UNCOMMANDED] > 0, (cut, len(moving), moving[-1].measured_cpf, events)
