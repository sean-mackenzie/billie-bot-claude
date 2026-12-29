"""E1: fault scheduling and clearing are consistent with the device behaviour (INC2-F04, SW §31.4).

Regression tests of the INC-2 review findings:
  * each reset fault is applied with its OWN parameters (two sequential resets with different boot
    intervals), for both simulators;
  * wrong_role is a persistent device substitution: a clear is refused, and the event history and the
    fault summary never report a recovery while the impostor is on the port;
  * a trigger or clear that the device would accept but never apply is refused when the schedule is
    built (a count clear on a state fault that is only queried; a trigger the device does not count);
  * a fault is cleared once (one FAULT_CLEARED event);
  * a time trigger follows the simulation clock: the Sensor Nano's setup() records, formed at
    application start with time stamps up to 900 ms ahead, do not activate later at_us faults early.
"""

import pytest

from conftest import BOOT_MS, booted_motor

from billiebot_sim.faults import FaultError
from billiebot_sim.motor_nano.device import MotorNanoDevice
from billiebot_sim.sensor_nano.device import SensorNanoDevice

RESETS = [{"fault": "reset", "trigger": {"at_us": 300_000}, "params": {"boot_silent_ms": 200}},
          {"fault": "reset", "trigger": {"at_us": 1_000_000}, "params": {"boot_silent_ms": 700}}]


def _check_two_resets(d) -> None:
    d.advance_to(2_500_000)
    resets = d.log.of_kind("RESET")
    faulted = [e for e in resets if e.detail["reason"] == "fault"]
    assert [e.detail["boot_silent_us"] for e in faulted] == [200_000, 700_000]
    assert [e.t_us for e in faulted] == [300_000, 1_000_000]
    # The state transitions follow each reset's own interval: running again 200 ms, then 700 ms later.
    starts = [e.t_us for e in d.log.of_kind("APPLICATION_START")]
    assert starts[-2:] == [500_000, 1_700_000]
    applied = d.log.of_kind("FAULT_APPLIED")
    cleared = d.log.of_kind("FAULT_CLEARED")
    assert [e.t_us for e in applied] == [300_000, 1_000_000] and [e.t_us for e in cleared] == [300_000, 1_000_000]
    assert [s["state"] for s in d.faults.summary()] == ["CLEARED", "CLEARED"]


def test_motor_nano_sequential_resets_use_their_own_boot_intervals():
    d = booted_motor(faults=RESETS)
    d.advance_to(499_000)
    assert d.state == "BOOT"
    d.advance_to(1_699_000)
    assert d.state == "BOOT"                                   # the second reset's 700 ms, not the first's 200 ms
    _check_two_resets(d)


def test_sensor_nano_sequential_resets_use_their_own_boot_intervals():
    d = SensorNanoDevice({"boot_silent_ms": BOOT_MS}, RESETS)
    d.advance_to(1_699_000)
    assert d.state == "BOOT"
    _check_two_resets(d)


def test_sequential_resets_are_deterministic():
    runs = []
    for _ in range(2):
        d = booted_motor(faults=RESETS)
        d.advance_to(2_500_000)
        runs.append([e.as_dict() for e in d.log.events])
    assert runs[0] == runs[1]


@pytest.mark.parametrize("clear", [{"count": 1}, {"duration_us": 500_000}])
def test_wrong_role_is_persistent_and_refuses_a_clear(clear):
    with pytest.raises(FaultError, match="persistent"):
        MotorNanoDevice({}, [{"fault": "wrong_role", "trigger": {"at_us": 0}, "clear": clear}])


def test_wrong_role_never_reports_a_recovery_while_the_impostor_is_on_the_port():
    d = booted_motor(faults=[{"fault": "wrong_role", "trigger": {"at_us": 120_000}}])
    d.advance_to(5_000_000)
    assert d.impostor is not None and d.effective_baud == 115200
    assert [s["state"] for s in d.faults.summary()] == ["ACTIVE"]
    assert not d.log.of_kind("FAULT_CLEARED")


@pytest.mark.parametrize("device, fault, params", [
    (MotorNanoDevice, "reversed_feedback_sign", {"wheel": "left"}),
    (MotorNanoDevice, "wheel_stall", {"wheel": "left"}),
    (MotorNanoDevice, "external_motion", {"wheel": "left", "counts_per_s": 300}),
    (SensorNanoDevice, "frozen_value", {"records": ["I"]}),
    (SensorNanoDevice, "rate_change", {"record": "I", "period_us": 40_000}),
    (SensorNanoDevice, "crc_self_check_failure", {}),
    (SensorNanoDevice, "reinit_pause", {}),
])
def test_count_clear_of_a_state_fault_is_refused(device, fault, params):
    """These faults are queried, never applied: a count would never clear them."""
    with pytest.raises(FaultError, match="not supported"):
        device({}, [{"fault": fault, "trigger": {"at_us": 0}, "clear": {"count": 1}, "params": params}])
    device({}, [{"fault": fault, "trigger": {"at_us": 0}, "clear": {"duration_us": 1000}, "params": params}])


@pytest.mark.parametrize("device, fault, trigger", [
    (MotorNanoDevice, "no_reply", {"at_record": 1}),
    (SensorNanoDevice, "crc_error", {"at_command": 1}),
    (SensorNanoDevice, "crc_error", {"at_frame": 1}),
    (SensorNanoDevice, "crc_error", {"after_reset_us": 1}),
])
def test_trigger_the_device_does_not_count_is_refused(device, fault, trigger):
    with pytest.raises(FaultError, match="not counted"):
        device({}, [{"fault": fault, "trigger": trigger}])


def test_state_fault_with_a_duration_clears_once_and_the_device_follows():
    d = booted_motor(faults=[{"fault": "reversed_feedback_sign", "trigger": {"at_us": 200_000},
                              "clear": {"duration_us": 300_000}, "params": {"wheel": "left"}}])
    d.advance_to(300_000)
    assert d.wheels[0].sign == -1
    d.advance_to(600_000)
    assert d.wheels[0].sign == 1
    assert [e.detail["reason"] for e in d.log.of_kind("FAULT_CLEARED")] == ["duration"]


def test_a_trigger_after_a_reset_counts_from_the_latest_reset_by_a_fault():
    """Not from the power-on, and not at all before a fault reset the device. The times are those of the simulation clock."""
    push = {"fault": "external_motion", "trigger": {"after_reset_us": 250_000}, "clear": {"duration_us": 100_000},
            "params": {"wheel": "both", "counts_per_s": 400}}
    d = booted_motor(faults=[push])
    d.advance_to(3_000_000)
    assert not d.log.of_kind("FAULT_ACTIVATED")
    d = booted_motor(faults=[*RESETS, push, {**push, "trigger": {"after_reset_us": 750_000}}])
    d.advance_to(2_500_000)                                    # the resets are at 300 and 1000 ms
    at = [e.t_us for e in d.log.of_kind("FAULT_ACTIVATED") if e.detail["fault"] == "external_motion"]
    assert at == [550_000, 1_750_000]                          # 750 ms had not passed when the second reset began the time again


def test_a_trigger_after_a_lost_reply_counts_from_the_latest_one_kept_back():
    """Only `no_reply` begins that time, each further lost reply begins it again, and replies that are sent do not."""
    push = {"fault": "external_motion", "trigger": {"after_no_reply_us": 250_000}, "clear": {"duration_us": 100_000},
            "params": {"wheel": "both", "counts_per_s": 400}}
    lost = {"fault": "no_reply", "trigger": {"at_us": 1_500_000}, "params": {"request": "m 2 2"}}
    pushes = []
    for faults in ([push], [lost, push]):
        d = booted_motor(faults=faults)
        for t in range(1_000_000, 3_000_000, 100_000):
            d.advance_to(t)
            d.write(b"m 2 2\r" if t <= 2_000_000 else b"e\r")
        d.advance_to(3_000_000)
        pushes.append([e.t_us for e in d.log.of_kind("FAULT_ACTIVATED") if e.detail["fault"] == "external_motion"])
        kept = [e.t_us for e in d.log.of_kind("REPLY_SUPPRESSED")]
    assert len(kept) == 6 and pushes[0] == [] and len(pushes[1]) == 1 and 0 <= pushes[1][0] - kept[-1] - 250_000 <= 1000


def test_reinitialization_recovery_clears_the_fault_once():
    d = SensorNanoDevice({"boot_silent_ms": BOOT_MS}, [{"fault": "reinit_pause", "trigger": {"at_us": 2_000_000}}])
    d.advance_to(9_000_000)
    assert d.log.of_kind("REINITIALIZATION")
    cleared = d.log.of_kind("FAULT_CLEARED")
    assert len(cleared) == 1 and cleared[0].detail["reason"] == "recovered by re-initialization"


def test_sensor_nano_time_trigger_is_not_activated_early_by_setup_records():
    d = SensorNanoDevice({"boot_silent_ms": BOOT_MS}, [{"fault": "crc_error", "trigger": {"at_us": 700_000},
                                                        "clear": {"count": 1}}])
    d.advance_to(699_000)                              # setup() records already formed, stamped up to 1.0 s
    assert not d.log.of_kind("FAULT_ACTIVATED")
    d.advance_to(701_000)
    assert [e.t_us for e in d.log.of_kind("FAULT_ACTIVATED")] == [700_000]


def test_a_motor_nano_on_the_sensor_port_is_silent_and_persistent():
    d = SensorNanoDevice({"boot_silent_ms": 100}, [{"fault": "wrong_role", "trigger": {"at_us": 0}}])
    d.advance_to(5_000_000)
    assert d.read() == b"" and d.records_formed == 0 and d.effective_baud == 57600
    assert [e.kind for e in d.log.of_kind("WRONG_ROLE", "FAULT_CLEARED")] == ["WRONG_ROLE"]
    with pytest.raises(FaultError):
        SensorNanoDevice({}, [{"fault": "wrong_role", "trigger": {"at_us": 0}, "clear": {"duration_us": 5}}])
