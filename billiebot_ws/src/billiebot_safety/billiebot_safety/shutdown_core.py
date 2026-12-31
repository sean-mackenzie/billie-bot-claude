"""The order of a software shutdown (V2-PWR-011, V2-OPS-008; SW §15.8, §29.5; IG-024), without ROS.

Begins only with a request number in the supervisor's status, so after the supervisor has inhibited motion and for the reasons it accepts. Then:
the mission ended and the wheels standing, or a bounded wait for it; records flushed; clean marker, only after a confirmed flush; notice to the operator, while
the gateway still runs; Pi; Jetson. Each step is asked once of its owner. A refusal, a missing owner and silence are failures of that step: they are
reported and never read as success, a late answer included. The hosts are stopped nevertheless: with a battery at its shutdown limit, waiting for a dead
record store would only discharge it further.

A request is one by its number, the identity of the shutdown (`power_record.request_number`), whichever process of the supervisor repeats it. Numbers are compared for
equality only: another number is another shutdown, also a smaller one. What has been asked and confirmed is on record (`shutdown_record`). A coordinator that is started
again goes on where the former one ended (INC5-F04):
  * a step that is confirmed or has failed is over and is not asked again; a sequence that has ended stays ended;
  * a step that was asked and has no result is uncertain: it is asked again under the same identity, ATTEMPTS times in all, and its owner answers a step that it has done
    without doing it again. That is the owner's part, stated in ShutdownStep.srv; this side cannot see whether an unanswered request had an effect;
  * on the same start of the host it goes on by itself, as the request holds for all of it. After another start only a request begins anything.

It says nothing about physical power. The one sentence it does say is the opposite (NOTICE).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .shutdown_record import ASKED, DONE, FAILED, FORMAT

NONE, WAIT, FLUSH, MARKER, NOTIFY, STOP_PI, STOP_JETSON, ENDED = range(8)      # ShutdownStatus.PHASE_*
STEPS = {FLUSH: 1, MARKER: 2, NOTIFY: 3, STOP_PI: 4, STOP_JETSON: 5}             # ShutdownStep.STEP_*
NAMES = {WAIT: "end of motion and mission", FLUSH: "flush of the records", MARKER: "clean-shutdown marker", NOTIFY: "notice to the operator",
         STOP_PI: "stop of the Pi", STOP_JETSON: "stop of the Jetson"}
NOTICE = "The battery bus remains energized"
# Longest wait for each owner's answer [s]. Engineering judgement: the design asks for a bounded wait and gives no number, and how long the hosts need is
# not characterized (an input of AN-07). The end of motion has the supervisor's own confirmation time, plus this margin for its last status.
BOUND = {FLUSH: 10.0, MARKER: 3.0, NOTIFY: 3.0, STOP_PI: 30.0, STOP_JETSON: 10.0}
MARGIN = 1.0
WRITE = 1.0                                          # [s] an owner is asked at the latest this long after the record should have been written
ATTEMPTS = 3                                         # to ask for one step, over all processes of the coordinator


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
    host_start: str = ""
    earlier: list[int] = field(default_factory=list)      # numbers of the shutdowns before this one
    steps: dict[int, dict[str, Any]] = field(default_factory=dict)       # by phase; the content of `shutdown_record`
    revision: int = 0                                     # of what must be on record
    recorded: int | None = None                           # of what is; None: nothing is kept
    record_problem: str = ""
    _changed: float = 0.0
    _late: bool = False
    _since: float = 0.0
    _stop: Stop = Stop(False, False)
    _asked: bool = False
    _marked: int = NONE                                   # the phase whose request is on its way to the record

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
        if self.phase not in (NONE, ENDED) or request == self.key[1] or request in self.earlier:
            return                                      # one at a time, and none twice; another request is repeated by the supervisor and begins after this one
        if self.key[1]:
            self.earlier.append(self.key[1])
        self.key, self.reason, self._stop = (supervisor, request), reason, stop
        self.flushed = self.clean = self.notified = self._late = False
        self.failures, self.steps = [], {}
        self._enter(WAIT, t)
        self._change(t)

    # ---------------------------------------------------------------------------------- record
    def body(self) -> dict[str, Any]:
        return {"format": FORMAT, "request": self.key[1], "supervisor": self.key[0], "reason": self.reason, "host_start": self.host_start,
                "steps": {str(STEPS[p]): dict(x) for p, x in self.steps.items()}, "failures": list(self.failures), "ended": self.phase == ENDED, "earlier": list(self.earlier)}

    def restore(self, body: dict[str, Any], t: float) -> None:
        """What a former process of the coordinator has left."""
        self.earlier = list(body["earlier"])
        if not self.host_start or body["host_start"] != self.host_start:
            if body["ended"] or body["host_start"]:      # over, or cut off by the end of the host. Without an identity of the start it may still be asked for
                self.earlier.append(body["request"])
            return
        self.key, self.reason, self.failures = (body["supervisor"], body["request"]), body["reason"], list(body["failures"])
        self.steps = {p: dict(body["steps"][str(n)]) for p, n in STEPS.items() if str(n) in body["steps"]}
        self.flushed, self.clean, self.notified = (self.steps.get(p, {}).get("state") == DONE for p in (FLUSH, MARKER, NOTIFY))
        over = [p for p in STEPS if self.steps.get(p, {}).get("state") in (DONE, FAILED)]
        phase = ENDED if body["ended"] else next((p for p in STEPS if p not in over), ENDED) if self.steps else WAIT
        self.log.append((t, f"the coordinator was started again: {len(over)} steps are over"))
        self._enter(phase, t)
        if phase == MARKER and not self.flushed:         # the flush failed and nothing says yet that the marker was skipped
            self.phase = FLUSH
            self._next(t)

    def _change(self, t: float) -> None:
        self.revision += 1
        self._changed = t

    def _mark(self, state: str, t: float) -> None:
        x = self.steps.setdefault(self.phase, {"state": state, "attempts": 0})
        x["state"] = state
        x["attempts"] += state == ASKED
        self._change(t)

    def _on_record(self, t: float) -> bool:
        """Whether the next owner may be asked: the record is written, or has had its time."""
        if self.recorded is None or self.recorded >= self.revision:
            return True
        if t - self._changed < WRITE:
            return False
        if not self._late:
            self._late = True
            self.failures.append(f"record of progress: {self.record_problem or 'not written in time'}; after a restart of the coordinator steps would be asked again")
        return True

    def _enter(self, phase: int, t: float) -> None:
        self.phase, self._since, self._asked, self._marked = phase, t, False, NONE
        self.log.append((t, "ended" if phase == ENDED else NAMES[phase]))

    def _fail(self, why: str, t: float) -> None:
        self.failures.append(f"{NAMES[self.phase]}: {why}")
        if self.phase in STEPS:
            self._mark(FAILED, t)

    def step(self, t: float) -> int | None:
        """The phase whose owner is to be asked now, once; None: nothing to do. The caller answers with `answer`."""
        if self.phase == WAIT:
            s = self._stop
            if s.inhibited and s.settled:
                self.failures += [f"{NAMES[WAIT]}: {p}" for p in s.problems]
            elif t - self._since >= self.stop_confirmation + MARGIN:
                self._fail("not confirmed in time", t)
            else:
                return None
            self._enter(FLUSH, t)
        if self.phase in STEPS and self._asked and t - self._since >= BOUND[self.phase]:
            self._fail("no answer in time", t)
            self._next(t)
        if self.phase in STEPS and not self._asked:
            x = self.steps.get(self.phase, {"attempts": 0})
            if self._marked != self.phase:
                if x["attempts"] >= ATTEMPTS:
                    self._fail(f"asked {ATTEMPTS} times, and no answer was recorded", t)
                    self._next(t)
                    return self.step(t)
                if x["attempts"]:
                    self.log.append((t, f"{NAMES[self.phase]}: it was asked before and has no result; asked again under the same identity"))
                self._marked = self.phase
                self._mark(ASKED, t)
            if not self._on_record(t):
                return None
            self._asked = True
            self._since = t
            return self.phase
        return None

    def answer(self, phase: int, key: tuple[str, int], completed: bool, reasons: list[str], t: float) -> None:
        if phase != self.phase or key != self.key or not self._asked:
            return                                      # late: the step has already failed
        if completed and t - self._since < BOUND[phase]:
            self._mark(DONE, t)
            self.flushed |= phase == FLUSH
            self.clean |= phase == MARKER
            self.notified |= phase == NOTIFY
        else:
            self._fail("; ".join(reasons) or ("no answer in time" if completed else "not done, no reason given"), t)
        self._next(t)

    def _next(self, t: float) -> None:
        nxt = self.phase + 1
        if nxt == MARKER and not self.flushed:
            self.phase = MARKER
            self._fail("not written, the flush was not confirmed", t)
            nxt = NOTIFY
        self._enter(nxt, t)
        if nxt == ENDED:
            self._change(t)
