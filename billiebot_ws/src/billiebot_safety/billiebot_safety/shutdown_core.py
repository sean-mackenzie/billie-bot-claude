"""The order of a software shutdown (V2-PWR-011, V2-OPS-008; SW §15.8, §29.5; IG-024), without ROS.

Begins only with a request number in the supervisor's status, so after the supervisor has inhibited motion and for the reasons it accepts. Then:
the mission ended and the wheels standing, or a bounded wait for it; records flushed; clean marker, only after a confirmed flush; notice to the operator, while
the gateway still runs; Pi; Jetson. Each step is asked once of its owner. A refusal, a missing owner and silence are failures of that step: they are
reported and never read as success, a late answer included. The hosts are stopped nevertheless: with a battery at its shutdown limit, waiting for a dead
record store would only discharge it further.

A request is one by its number, which the supervisor never gives twice (`latches`). The same number from another supervisor process is the same request: it was
restarted. Nothing is asked again then, during the sequence or after it (INC5-F04).

It says nothing about physical power. The one sentence it does say is the opposite (NOTICE).
"""

from __future__ import annotations

from dataclasses import dataclass, field

NONE, WAIT, FLUSH, MARKER, NOTIFY, STOP_PI, STOP_JETSON, ENDED = range(8)      # ShutdownStatus.PHASE_*
STEPS = {FLUSH: 1, MARKER: 2, NOTIFY: 3, STOP_PI: 4, STOP_JETSON: 5}             # ShutdownStep.STEP_*
NAMES = {WAIT: "end of motion and mission", FLUSH: "flush of the records", MARKER: "clean-shutdown marker", NOTIFY: "notice to the operator",
         STOP_PI: "stop of the Pi", STOP_JETSON: "stop of the Jetson"}
NOTICE = "The battery bus remains energized"
# Longest wait for each owner's answer [s]. Engineering judgement: the design asks for a bounded wait and gives no number, and how long the hosts need is
# not characterized (an input of AN-07). The end of motion has the supervisor's own confirmation time, plus this margin for its last status.
BOUND = {FLUSH: 10.0, MARKER: 3.0, NOTIFY: 3.0, STOP_PI: 30.0, STOP_JETSON: 10.0}
MARGIN = 1.0


@dataclass(frozen=True)
class Stop:
    """What the supervisor's status says about the end of motion: settled when nothing of it is still pending."""
    inhibited: bool
    settled: bool
    problems: tuple[str, ...] = ()


@dataclass
class Shutdown:
    stop_confirmation: float
    key: tuple[str, int] = ("", 0)
    reason: str = ""
    phase: int = NONE
    flushed: bool = False
    clean: bool = False
    notified: bool = False
    failures: list[str] = field(default_factory=list)
    log: list[tuple[float, str]] = field(default_factory=list)
    _since: float = 0.0
    _stop: Stop = Stop(False, False)
    _asked: bool = False

    @property
    def notice(self) -> str:
        """The text for the operator; empty while there is no shutdown."""
        if self.phase == NONE:
            return ""
        text = f"Software shutdown ({self.reason}). {NOTICE} until the master switch is opened."
        return text if self.clean or self.phase in (WAIT, FLUSH, MARKER) else text + " Saving the last records was not confirmed."

    def on_status(self, supervisor: str, request: int, reason: str, stop: Stop, t: float) -> None:
        if request == 0 or not supervisor:
            return
        if (supervisor, request) == self.key:
            self._stop = stop
            return
        if self.phase not in (NONE, ENDED):
            return                                      # one at a time: a restarted supervisor does not start it over
        if request <= self.key[1]:
            return                                      # carried out already, for whichever process of the supervisor
        self.key, self.reason, self._stop = (supervisor, request), reason, stop
        self.flushed = self.clean = self.notified = False
        self.failures = []
        self._enter(WAIT, t)

    def _enter(self, phase: int, t: float) -> None:
        self.phase, self._since, self._asked = phase, t, False
        self.log.append((t, "ended" if phase == ENDED else NAMES[phase]))

    def _fail(self, why: str) -> None:
        self.failures.append(f"{NAMES[self.phase]}: {why}")

    def step(self, t: float) -> int | None:
        """The phase whose owner is to be asked now, once; None: nothing to do. The caller answers with `answer`."""
        if self.phase == WAIT:
            s = self._stop
            if s.inhibited and s.settled:
                self.failures += [f"{NAMES[WAIT]}: {p}" for p in s.problems]
            elif t - self._since >= self.stop_confirmation + MARGIN:
                self._fail("not confirmed in time")
            else:
                return None
            self._enter(FLUSH, t)
        if self.phase in STEPS and self._asked and t - self._since >= BOUND[self.phase]:
            self._fail("no answer in time")
            self._next(t)
        if self.phase in STEPS and not self._asked:
            self._asked = True
            self._since = t
            return self.phase
        return None

    def answer(self, phase: int, key: tuple[str, int], completed: bool, reasons: list[str], t: float) -> None:
        if phase != self.phase or key != self.key or not self._asked:
            return                                      # late: the step has already failed
        if completed and t - self._since < BOUND[phase]:
            self.flushed |= phase == FLUSH
            self.clean |= phase == MARKER
            self.notified |= phase == NOTIFY
        else:
            self._fail("; ".join(reasons) or ("no answer in time" if completed else "not done, no reason given"))
        self._next(t)

    def _next(self, t: float) -> None:
        nxt = self.phase + 1
        if nxt == MARKER and not self.flushed:
            self.phase = MARKER
            self._fail("not written, the flush was not confirmed")
            nxt = NOTIFY
        self._enter(nxt, t)
