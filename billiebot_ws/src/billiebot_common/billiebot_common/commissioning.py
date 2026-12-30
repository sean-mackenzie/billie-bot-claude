"""Authorization of commissioning sessions and of each firmware command in them (V2-SAF-023; SW §23.10; ICP §12.1; #91).

The one place where a commissioning tool obtains permission. It decides nothing about a device beyond what its records say: a tool calls `admit()`,
opens its device through `Session.open()`, writes each line through `Session.dispatch()`, asks `stop_due()` in its loop, and calls `finish()` and `close()`.
Everything not explicitly permitted is refused.

A session needs two things that do not replace each other: an entry for the activity, in force in the resolved snapshot (accepted physical
qualification record; evaluated by config/pqr.py, never again here), and the owner's activity authorization record of this session (AAR). The session
has at most what both permit, for the devices the tool asks for. What is left after that narrowing must still be complete: a command needs its device,
and non-zero output needs the zero `m` that ends it. A set that lacks one of them is refused; nothing is added to it. Neither record grants an
operational mode, and a precondition stated in them is evidence to look up, not one this module verified: DD-01 and the ladder remain the operator's
and the owner's (ICP §12.2).

One use. The AAR is marked consumed, durably and by its record_id, before admission succeeds: a crash, an abort and a completion all end it. The
mark is in `state_dir`; another state directory does not know it.

A session ends for good when it is finished or aborted, its time is over, or anything it was admitted on changes. The time is the wall clock, or the
admission time plus the monotonic time if that is later: a clock set back does not extend it. A clock before the dates from which the entry,
the evidence behind it, the AAR and its approval are valid ends it (INC5-F07): no permission is given at a time at which none could be obtained. After the end only `m 0 0` is still
permitted, where the session listed `m` and is not `silent` (below): it stops the output and resets the controller. It is no isolation (ICP §10.7).

Storage and time (INC5-F02). All file work of a session is done by one thread of its own (`_Store`); the methods of a session only wait for it, never
inside a lock, and only for a permission. A permission is given in this order: the intent is on disk, the snapshot and the AAR are compared with what
was admitted, and then, in memory, clocks, duration, burst, state and limits are judged again. What has expired meanwhile is refused. The stop itself
and `stop_due()` read, write and wait for nothing.

The stop comes first. While `stop_due()` is true nothing but `m 0 0` is permitted: no target, and no diagnostic, gain or other form of zero either
(`_stop_first`). A permission that still waits at that instant is refused at once, whatever its line, so that a tool with one thread is back in
time to send the stop; so is one that a stop overtook. Neither appears when the storage answers again.

A line the device did not take whole ends the session. If it has a digit from 1 to 9, its beginning may be in the line buffer of the Motor Nano, and
ANY later line, `m 0 0` included, would first complete it: `m 5` and then `m 0 0` execute as `m 5 0`. Nothing more is permitted then
(`silent`), as in the motor driver (INC3-F01); the auto-stop of the firmware ends the output, and this module cannot confirm it.

The journal keeps apart what is known (`event`, `decision`):
  INTENT             a permission was asked for and is about to be decided; without a COMMAND line of the same text after it the outcome is unknown
  COMMAND REFUSED    not given to the tool
  COMMAND ALLOWED    given to the tool; `written`: whether the tool's write took the whole line, null when the tool writes it itself (`authorize`)
What a device received is not in it: that is the device's to show. A stop is recorded after it was given. If its line cannot be written it is counted
(`unlogged`), kept (`lost`), and leaves a gap in `seq`. A line that is written but not yet flushed survives a crash of the tool, not a loss of power.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import identity, pqr, strict_yaml
from .config.schema import Schema, parse_timestamp
from .runtime_identity import build_info
from .runtime_identity.collector import DATA_SOURCES, NON_PHYSICAL_ENV, IdentityError, load_snapshot

AAR_SCHEMA_PATH = Path(pqr.__file__).resolve().parent / "schemas" / "aar.schema.yaml"
FORMAT = "billiebot.commissioning_journal/1"
STOP = "m 0 0"
ACTIVE, COMPLETED, ABORTED, ENDED = "ACTIVE", "COMPLETED", "ABORTED", "ENDED"
# One spelling per command: no sign +, no leading zero, no -0, single spaces, no terminator. The firmware reads arguments with atoi into 16 bits.
_INT = r"(-?[1-9][0-9]{0,4}|0)"
_PAIR = re.compile(rf"(m|o) {_INT} {_INT}")
_GAINS = re.compile(r"u ([0-9]{1,5}:[0-9]{1,5}:[0-9]{1,5}:[0-9]{1,5})")
_INT16 = 32767
_NEVER = "acdpwxst"                                       # pins and servos (SW §23.10)
EPS_S = 1e-6                                              # [s] a limit is reached at its very instant, whatever a sum of floats makes of it
POLL_S = 0.005                                            # [s] how often a waiting permission looks at the clocks
CLOSE_S = 2.0                                             # [s] close() waits at most this long for the storage


class Refused(RuntimeError):
    def __init__(self, reasons: list[str]):
        super().__init__("; ".join(reasons))
        self.reasons = reasons


@dataclass(frozen=True)
class Request:
    """What the tool is about to do. Stated by the tool, compared with the entry and the AAR."""
    activity: str
    profile: str
    tool: str
    devices: tuple[str, ...]
    data_source: str


@dataclass(frozen=True)
class Limit:
    nonzero: bool = False
    magnitude: float = 0.0
    burst: float = 0.0
    arguments: tuple[str, ...] = ()


def _seconds(q: Mapping[str, Any] | None) -> float:
    return 0.0 if q is None else float(q["value"])


def _limits(commands: list[dict[str, Any]]) -> dict[str, Limit]:
    return {c["command"]: Limit(c["target"] == "NONZERO", float(c["max_magnitude"] or 0.0), _seconds(c["max_burst"]), tuple(c.get("arguments") or ()))
            for c in commands}


def _excess(asked: dict[str, Limit], entry: dict[str, Limit]) -> list[str]:
    """What the AAR permits beyond the entry. It may permit less."""
    out = []
    for name, a in asked.items():
        e = entry.get(name)
        if e is None:
            out.append(f"the AAR lists {name}, the entry does not")
        elif (a.nonzero and not e.nonzero) or a.magnitude > e.magnitude or a.burst > e.burst or not set(a.arguments) <= set(e.arguments):
            out.append(f"the AAR permits more of {name} than the entry")
        elif a.nonzero and not (a.magnitude and a.burst):
            out.append(f"the AAR states no limit for a non-zero {name}")
        elif name == "u" and not a.arguments:
            out.append("the AAR states no arguments for u")
    return out


def _incomplete(limits: dict[str, Limit], aar: dict[str, Any], req: Request) -> list[str]:
    """What the effective set lacks although every element of it is permitted (INC5-F01)."""
    out = []
    if limits and pqr.COMMAND_DEVICE not in aar["devices"]:
        out.append(f"the AAR lists commands of {pqr.COMMAND_DEVICE}, but not the device")
    elif limits and pqr.COMMAND_DEVICE not in req.devices:
        out.append(f"the request leaves out {pqr.COMMAND_DEVICE}, whose commands the AAR lists")
    if any(x.nonzero for x in limits.values()) and "m" not in limits:
        out.append(f"the AAR lists non-zero output without m: the session could not end it with {STOP}")
    return out


def _software_commit() -> tuple[str | None, str]:
    bad: list[str] = []
    st = build_info.load(errors=bad)
    if st is None or st["repository_commit"]["status"] != build_info.ESTABLISHED:
        return None, "the commit of the installed software is not established"
    if st["source_tree_state"]["value"] != "clean":
        return None, "the installed software was not built from a clean commit"
    return st["repository_commit"]["value"], ""


def _load_aar(path: Path) -> tuple[dict[str, Any] | None, str, list[str]]:
    try:
        raw = Path(path).read_bytes()
        doc = strict_yaml.load(Path(path), "activity authorization record")
        errs = Schema.load(AAR_SCHEMA_PATH).validate(doc)
        if hashlib.sha256(Path(path).read_bytes()).digest() != hashlib.sha256(raw).digest():
            errs = ["changed while it was read"]
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return None, "", [f"no usable activity authorization record: {type(exc).__name__}"]
    if errs:
        return None, "", [f"activity authorization record invalid: {e}" for e in errs[:10]]
    return doc, hashlib.sha256(raw).hexdigest(), []


def _against_entry(aar: dict[str, Any], entry: dict[str, Any], req: Request) -> list[str]:
    why = []
    for what, asked, stated in (("tool", req.tool, (entry["tool"], aar["tool"])),
                                ("profile", req.profile, (entry["profile"], aar["configuration"]["deployment_profile"]))):
        if any(asked != s for s in stated):
            why.append(f"the {what} {asked!r} is not the one authorized {sorted(set(stated))}")
    if not req.devices or not set(req.devices) <= set(aar["devices"]) or not set(aar["devices"]) <= set(entry["devices"]):
        why.append(f"devices {sorted(req.devices)} exceed those of the AAR {sorted(aar['devices'])} or of the entry {sorted(entry['devices'])}")
    names = [c["command"] for c in aar["commands"]]
    if len(names) != len(set(names)):
        why.append("the AAR lists a command twice")
    why += _excess(_limits(aar["commands"]), _limits(entry["commands"]))
    why += _incomplete(_limits(aar["commands"]), aar, req)
    missing = [p for p in entry["preconditions"] if p not in {x["row"] for x in aar["preconditions"]}]
    if missing:
        why.append(f"the AAR gives no evidence for the preconditions {missing}")
    return why


def _against_configuration(want: dict[str, Any], snap: dict[str, Any]) -> list[str]:
    status, cal = snap["status"], snap["shared"]["accepted_calibration"]
    q, fw, hw = status["qualification"], status.get("firmware_identity_record") or {}, status.get("hardware_identity_record") or {}
    commit, no_commit = _software_commit()
    have = {"source_commit": commit, "configuration_sha256": snap["configuration_sha256"], "motor_nano": fw.get("motor_nano"),
            "sensor_nano": fw.get("sensor_nano"), "harness_identity": hw.get("harness_identity"), "dd01_identity": hw.get("dd01_identity"),
            "accepted_calibration_sha256": cal.get("sha256"), "pqr_version": q["record_version"], "pqr_sha256": q["record_sha256"]}
    why = [f"{k} is not the one the AAR was given for" for k, v in have.items() if v != want[k] and not (k == "source_commit" and commit is None)]
    return why + ([no_commit] if commit is None else [])


def _utc(epoch: float) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat()


class _Journal:
    """Append-only JSON lines. With `sync` the line, and every line before it, is on disk before write() returns."""

    def __init__(self, path: Path):
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0), 0o600)
        self.unsynced = self._torn = False

    def write(self, sync: bool = True, **record: Any) -> None:
        line = (b"\n" if self._torn else b"") + json.dumps({"format": FORMAT, **record}, sort_keys=True).encode() + b"\n"
        self._torn = True                                 # until the whole line is known to be there: the next one begins on its own
        if os.write(self.fd, line) != len(line):
            raise OSError("incomplete write")
        self._torn = False
        self.unsynced = True
        if sync:
            self._sync()

    def _sync(self) -> None:
        os.fsync(self.fd)
        self.unsynced = False

    def close(self) -> None:
        try:
            if self.unsynced:
                self._sync()
        finally:
            os.close(self.fd)


@dataclass
class _Job:
    record: dict[str, Any] | None                         # a journal line, or None
    sync: bool = False
    check: bool = False                                   # afterwards compare the files with what was admitted
    done: bool = False
    failed: bool = False


class _Store(threading.Thread):
    """Does the file work of a session, one job after the other. `cv` guards the memory it shares with the session and is never held during file work."""

    def __init__(self, journal: _Journal, files: dict[Path, str], cv: threading.Condition):
        super().__init__(name="commissioning_store", daemon=True)       # a disk that never answers must not keep the process
        self._journal, self._files, self._cv = journal, files, cv
        self.jobs: deque[_Job] = deque()
        self.closing = False
        self.lost: list[dict[str, Any]] = []              # records that could not be written
        self.changed: list[str] = []
        self.start()

    def put(self, job: _Job) -> _Job:
        self.jobs.append(job)
        self._cv.notify_all()
        return job

    def run(self) -> None:
        while True:
            with self._cv:
                while not self.jobs and not self.closing:
                    self._cv.wait()
                if not self.jobs:
                    break
                job = self.jobs[0]
            failed, changed = False, []
            try:
                if job.record is not None:
                    self._journal.write(job.sync, **job.record)
            except Exception:                             # whatever it was, the line is not known to be there
                failed = True
            if job.check and not failed:
                changed = sorted(p.name for p, sha in self._files.items() if _sha(p) != sha)
            with self._cv:
                self.jobs.popleft()
                job.done, job.failed = True, failed
                self.changed = self.changed or changed
                if failed:
                    self.lost.append(job.record or {})
                self._cv.notify_all()
        try:
            self._journal.close()
        except OSError:
            with self._cv:
                self.lost.append({"event": "CLOSE"})


def _consume(state_dir: Path, record_id: str, content: dict[str, Any]) -> None:
    """Raises FileExistsError when the AAR was used before; durable when it returns."""
    fd = os.open(state_dir / f"{record_id}.consumed.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, json.dumps(content, sort_keys=True).encode() + b"\n")
        os.fsync(fd)
    finally:
        os.close(fd)
    d = os.open(state_dir, os.O_RDONLY)
    try:
        os.fsync(d)
    finally:
        os.close(d)


class Session:
    """An admitted session; made by admit() only. Its methods may be called from several threads."""

    def __init__(self, req: Request, aar: dict[str, Any], entry: dict[str, Any], files: dict[Path, str], journal: _Journal,
                 overrides_end: float | None, wall: Callable[[], float], mono: Callable[[], float], t0: tuple[float, float], seq: int):
        self.request, self.record_id = req, aar["record_id"]
        self.limits = _limits(aar["commands"])
        self.monitoring, self.restrictions = _conditions(aar, entry)
        self.state, self.reason = ACTIVE, ""
        self._cv = threading.Condition(threading.RLock())
        self._store = _Store(journal, files, self._cv)
        self._seq, self._wall, self._mono = seq, wall, mono
        self._wall0, self._mono0 = t0
        ends = [parse_timestamp(aar["validity"]["not_after"]).timestamp()]
        if entry["validity"]["not_after"] is not None:
            ends.append(parse_timestamp(entry["validity"]["not_after"]).timestamp())
        if overrides_end is not None:                    # an override that expires changes the configuration
            ends.append(overrides_end)
        self.expires = min(ends)
        self.begins = max(parse_timestamp(x).timestamp() for x in (entry["valid_from_utc"], entry["validity"]["not_before"], aar["validity"]["not_before"],
                                                                   aar["owner_approval"]["date"]))
        self.max_duration = min(_seconds(aar["validity"]["max_duration"]), _seconds(entry["max_duration"]))
        self._opened: set[str] = set()
        self._output_since: float | None = None          # monotonic start of uninterrupted non-zero output
        self._burst = 0.0
        self._stops = 0
        self.silent, self._unfinished = False, ""        # the start of a line that is not zero may be in the device: not one more byte

    # ---- state; everything here is in memory, with `_cv` held
    def _now(self) -> tuple[float, float]:
        m = self._mono()
        return max(self._wall(), self._wall0 + (m - self._mono0)), m

    def _judge(self) -> None:
        """Ends the session when its time is over, or when the storage has shown that it cannot go on."""
        if self.state != ACTIVE:
            return
        wall, mono = self._now()
        if mono - self._mono0 >= self.max_duration - EPS_S:
            self._end(ENDED, "the permitted duration is over")
        elif wall >= self.expires - EPS_S:
            self._end(ENDED, "the authorization has expired")
        elif self._wall() < self.begins:                 # the clock itself, not the time of the session
            self._end(ENDED, "the clock was set back before the evidence of this session was valid")
        elif self._store.lost:
            self._end(ENDED, "the journal cannot be written")
        elif self._store.changed:
            self._end(ENDED, f"configuration or authorization changed: {self._store.changed}")

    def _end(self, state: str, reason: str) -> None:
        self.state, self.reason = state, reason
        self._note(event="END", state=state, reason=reason)

    def _note(self, sync: bool = False, check: bool = False, **record: Any) -> _Job:
        """Gives a line to the storage, with the time of the decision. `seq` is counted here: a line that is lost leaves a gap."""
        wall, mono = self._now()
        lost = {"lost": len(self._store.lost)} if self._store.lost else {}
        self._seq += 1
        return self._store.put(_Job({"seq": self._seq - 1, "wall": _utc(wall), "monotonic": mono, "record_id": self.record_id,
                                     "activity": self.request.activity, **lost, **record}, sync, check))

    @property
    def lost(self) -> list[dict[str, Any]]:
        """The records that could not be written."""
        with self._cv:
            return list(self._store.lost)

    @property
    def unlogged(self) -> int:
        """Stops that are not in the journal, or not yet."""
        with self._cv:
            open_ = [j.record for j in self._store.jobs if not j.done and j.record is not None]
            return sum(r.get("line") == STOP and r.get("decision") == "ALLOWED" for r in [*self._store.lost, *open_])

    def settle(self, wait: float = CLOSE_S) -> bool:
        """Waits, in real time, until the storage has done what it was given. False: it has not."""
        end = time.monotonic() + wait
        with self._cv:
            while self._store.jobs and self._store.is_alive() and (left := end - time.monotonic()) > 0:
                self._cv.wait(left)
            return not self._store.jobs

    def stop_due(self) -> bool:
        """The output is non-zero and must be stopped now: the burst or the session is over. The tool then sends `m 0 0`. The files are compared
        beside it; a change shows in one of the next calls. False when `silent`: then there is no line that stops it."""
        with self._cv:
            self._judge()
            if self.state == ACTIVE and not self._store.jobs:
                self._store.put(_Job(None, check=True))
            return self._due() and not self.silent

    def _due(self) -> bool:
        return self._output_since is not None and (self.state != ACTIVE or self._mono() - self._output_since >= self._burst - EPS_S)

    def _stop_first(self) -> list[str]:
        """Why nothing but the stop is permitted now; the limit is the one of `stop_due`."""
        return [f"the permitted burst is over; {STOP} first"] if self._due() else []

    # ---- permissions
    def _granted(self, problem: Callable[[], list[str]], **intent: Any) -> list[str]:
        """[] when the action may happen now. The wait gives up the lock; what is decided is what holds after it."""
        self._judge()
        if (why := problem()):
            return why
        stops, job = self._stops, self._note(sync=True, check=True, event="INTENT", **intent)
        while True:
            self._judge()
            why = problem() or ([f"{STOP} was given while this waited for the storage"] if stops != self._stops else [])
            if why or job.done:
                return why
            self._cv.wait(POLL_S)

    def _refuse(self, why: list[str], **record: Any) -> Refused:
        job = self._note(sync=self._output_since is None, decision="REFUSED", reasons=why, state=self.state, **record)
        if self._output_since is None:                    # nothing turns: the refusal is on record before the tool sees it, unless the disk is slow
            end = time.monotonic() + CLOSE_S
            while not job.done and time.monotonic() < end:
                self._cv.wait(POLL_S)
        return Refused(why)

    def open(self, device: str, opener: Callable[[], Any], endpoint: str = "") -> Any:
        """Opens a device of this session: `opener()` is called when everything still holds, and its result is returned."""
        def problem() -> list[str]:
            if self.state != ACTIVE:
                return [f"the session is over ({self.state}: {self.reason})"]
            if device not in self.request.devices:
                return [f"{device!r} is not a device of this session"]
            if self._output_since is not None:            # opening can take any time, and a stop would wait for it
                return [f"no device is opened while the output is not zero; {STOP} first"]
            return [f"{device} is already open"] if device in self._opened else []
        with self._cv:
            what = {"device": device, "endpoint": endpoint}
            if (why := self._granted(problem, **what)):
                raise self._refuse(why, event="OPEN", **what)
            try:
                port = opener()
            except Exception as exc:
                self._note(event="OPEN", decision="FAILED", error=type(exc).__name__, **what)
                raise
            self._opened.add(device)
            self._note(event="OPEN", decision="OPENED", **what)
            return port

    def authorize(self, line: str) -> str:
        """The line, if it may be written to the device now; otherwise Refused. For a caller with one thread that writes it at once; `dispatch` keeps
        the order between threads as well and records whether it was written."""
        self._release(line, None)
        return line

    def dispatch(self, line: str, write: Callable[[str], bool]) -> bool:
        """Writes the line, if it is permitted, before any other line of this session; otherwise Refused. `write(line)` says whether the device
        took the whole line; it must return within a short time of its own, because a stop waits for it."""
        with self._cv:
            if pqr.COMMAND_DEVICE not in self._opened:
                raise self._refuse([f"{pqr.COMMAND_DEVICE} has not been opened in this session"], event="COMMAND", line=_text(line))
            return bool(self._release(line, write))

    def _release(self, line: str, write: Callable[[str], bool] | None) -> bool | None:
        with self._cv:
            if self.silent:
                raise self._refuse([f"nothing more is written: the start of `{self._unfinished}` may be in the device, and any line would complete it"],
                                   event="COMMAND", line=_text(line))
            if line == STOP and "m" in self.limits:
                self._judge()
                self._stops += 1
            elif (why := self._granted(lambda: self._refusal(line) or self._stop_first(), line=_text(line))):
                raise self._refuse(why, event="COMMAND", line=_text(line))
            elif line[0] in "mo" and not line.endswith(" 0 0"):
                burst, now = self.limits[line[0]].burst, self._mono()
                self._burst = burst if self._output_since is None else min(self._burst, burst)
                self._output_since = now if self._output_since is None else self._output_since
            written, error = None, None
            if write is not None:
                try:
                    written = write(line) is True
                except Exception as exc:
                    written, error = False, exc
            if written is not False:
                if line[0] in "mo" and line.endswith(" 0 0"):
                    self._output_since = None
            else:                                         # what the device made of the rest is not known; the output counts as it was, or as on
                if any(c in "123456789" for c in line):
                    self.silent, self._unfinished = True, line
                if self.state == ACTIVE:
                    self._end(ABORTED, "the device did not take the whole line")
            self._note(event="COMMAND", line=line, decision="ALLOWED", reasons=[], state=self.state, written=written)
            if error is not None:
                raise error
            return written

    def _refusal(self, line: Any) -> list[str]:
        if self.state != ACTIVE:
            return [f"the session is over ({self.state}: {self.reason})"]
        if not isinstance(line, str) or not line:
            return ["not a command"]
        pair, gains = _PAIR.fullmatch(line), _GAINS.fullmatch(line)
        name = pair[1] if pair else "u" if gains else line if line in ("b", "e", "r") else None
        if name is None:
            return ["a command that no tool may issue" if line[0] in _NEVER else "not a command in its one permitted spelling"]
        lim = self.limits.get(name)
        if lim is None:
            return [f"{name} is not permitted in this session"]
        if gains:
            return [] if gains[1] in lim.arguments else ["these arguments of u are not permitted"]
        if not pair:
            return []
        a = [int(pair[2]), int(pair[3])]
        if a == [0, 0]:
            return []
        if not lim.nonzero:
            return [f"only zero {name} is permitted; a target on either wheel is not"]
        if max(map(abs, a)) > min(lim.magnitude, _INT16):
            return [f"{name} exceeds the permitted magnitude {lim.magnitude:g}"]
        if self._output_since is not None and self._mono() - self._output_since >= min(self._burst, lim.burst) - EPS_S:    # its own may be shorter
            return [f"the permitted burst is over; {STOP} first"]
        return []

    def finish(self, state: str = COMPLETED, reason: str = "") -> None:
        """Ends the session, once. A session that ended for another reason keeps it."""
        if state not in (COMPLETED, ABORTED):
            raise ValueError(state)
        with self._cv:
            self._judge()
            if self.state == ACTIVE:
                self._end(state, reason)

    def close(self, wait: float = CLOSE_S) -> None:
        """Ends the session and gives the storage `wait` seconds to finish. What is not on record then is in `unlogged`."""
        self.finish(ABORTED, "closed without a result")
        with self._cv:
            self._store.closing = True
            self._cv.notify_all()
        self._store.join(wait)


def _text(line: Any) -> str:
    return line if isinstance(line, str) else repr(line)


def _conditions(aar: dict[str, Any], entry: dict[str, Any]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(monitoring, restrictions) of the session: those of the entry, which an AAR cannot leave out, and those of the AAR."""
    return tuple(entry["monitoring"]), tuple(dict.fromkeys([*entry["restrictions"], *aar["physical_restrictions"]]))


def _sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def admit(req: Request, *, effective_dir: Path, configuration_identity: str, snapshot_identity: str, aar_path: Path, state_dir: Path,
          env: Mapping[str, str] | None = None, wall: Callable[[], float] = time.time, mono: Callable[[], float] = time.monotonic) -> Session:
    """An active session, or Refused with every reason found. Call it before the device is opened."""
    env = os.environ if env is None else env
    state_dir = Path(state_dir)
    now, start = wall(), mono()
    try:
        journal = _Journal(state_dir / "commissioning_journal.jsonl")
    except OSError as exc:
        raise Refused([f"no journal: {type(exc).__name__}"]) from None

    def refuse(why: list[str]) -> Refused:
        try:
            journal.write(seq=0, event="ADMISSION", decision="REFUSED", reasons=why, wall=_utc(now), monotonic=start, activity=str(req.activity),
                          tool=str(req.tool), data_source=str(req.data_source))
        except OSError:
            why = [*why, "the refusal could not be journalled"]
        finally:
            journal.close()
        return Refused(why)

    if req.data_source not in DATA_SOURCES:
        raise refuse([f"data_source must be one of {DATA_SOURCES}"])
    if req.data_source == "PHYSICAL" and env.get(NON_PHYSICAL_ENV):
        raise refuse([f"data source PHYSICAL refused under the non-physical execution contract ({NON_PHYSICAL_ENV})"])
    d = Path(effective_dir)
    ident_file = (d / "effective" if (d / "effective" / identity.IDENTITY_FILE).exists() else d) / identity.IDENTITY_FILE
    before = _sha(ident_file)
    try:
        snap = load_snapshot(Path(effective_dir), configuration_identity, snapshot_identity)
    except IdentityError as exc:
        raise refuse([str(exc)]) from None
    q = snap["status"]["qualification"]
    entry = next((a for a in q["activities"] if a["activity"] == req.activity), None)
    why = []
    if q["record_status"] != pqr.RECORD_VALID:
        why.append(f"no valid physical qualification record ({q['record_status']})")
    elif q["supersession"] != pqr.SUPERSESSION_CONSISTENT:
        why.append(f"the physical qualification record is not shown to be the accepted one ({q['supersession']})")
    elif now < parse_timestamp(q["accepted_utc"]).timestamp():     # the clock was set back since the resolution
        why.append(f"the physical qualification record was accepted at {q['accepted_utc']}, after the present time {_utc(now)}")
    elif entry is None:
        why.append(f"the physical qualification record has no entry for {req.activity}")
    elif not entry["in_force"]:
        why += [f"the entry for {req.activity} is not in force: {r}" for r in entry["reasons"]]
    aar, aar_sha, bad = _load_aar(aar_path)
    why += bad
    if entry is not None:
        begins, ends = entry["validity"]["not_before"], entry["validity"]["not_after"]
        if now < parse_timestamp(begins).timestamp() or (ends is not None and now >= parse_timestamp(ends).timestamp()):
            why.append("the entry is outside its validity")
        if entry["valid_from_utc"] is None or now < parse_timestamp(entry["valid_from_utc"]).timestamp():
            why.append(f"the evidence of the entry is valid from {entry['valid_from_utc']}, after the present time {_utc(now)}")
    if aar is not None:
        if aar["illustrative"]:
            why.append("the activity authorization record is illustrative")
        if aar["activity"] != req.activity:
            why.append(f"the AAR is for {aar['activity']}")
        v = aar["validity"]
        if not parse_timestamp(v["not_before"]).timestamp() <= now < parse_timestamp(v["not_after"]).timestamp():
            why.append("the AAR is outside its validity")
        if parse_timestamp(aar["owner_approval"]["date"]).timestamp() > now:
            why.append("the owner's approval is dated in the future")
        why += _against_configuration(aar["configuration"], snap)
        if q["accepted_utc"] is not None and parse_timestamp(aar["owner_approval"]["date"]) < parse_timestamp(q["accepted_utc"]):
            why.append("the owner's approval is older than the acceptance of the record it names")
        if entry is not None:
            why += _against_entry(aar, entry, req)
    if why:
        raise refuse(why)
    ends = [parse_timestamp(o["expires_utc"]).timestamp() for o in snap["host"]["override"].get("active", {}).values()]
    overrides = min(ends) if ends else None
    if overrides is not None and overrides <= now:
        raise refuse(["a temporary override of the snapshot has expired: resolve the configuration again"])
    files = {ident_file: before or "", Path(aar_path): aar_sha}
    if any(_sha(p) != sha for p, sha in files.items()):
        raise refuse(["the snapshot or the AAR changed during admission"])
    facts = {"record_id": aar["record_id"], "aar_sha256": aar_sha, "activity": req.activity, "tool": req.tool, "data_source": req.data_source,
             "configuration_sha256": snap["configuration_sha256"], "snapshot_identity": snapshot_identity, "pqr_version": q["record_version"],
             "pqr_sha256": q["record_sha256"], "wall": _utc(now), "monotonic": start}
    try:
        _consume(state_dir, aar["record_id"], facts)
    except FileExistsError:
        raise refuse([f"{aar['record_id']} was used before; a session needs its own authorization"]) from None
    except OSError as exc:
        raise refuse([f"the use of the AAR could not be recorded: {type(exc).__name__}"]) from None
    monitoring, restrictions = _conditions(aar, entry)
    session = None
    try:
        journal.write(seq=0, event="ADMISSION", decision="ADMITTED", commands=aar["commands"], devices=list(req.devices), monitoring=list(monitoring),
                      restrictions=list(restrictions), **facts)
        changed = sorted(p.name for p, sha in files.items() if _sha(p) != sha)
        session = Session(req, aar, entry, files, journal, overrides, wall, mono, (now, start), 1)
    except OSError as exc:
        journal.close()
        raise Refused([f"the journal cannot be written: {type(exc).__name__}; {aar['record_id']} is consumed"]) from None
    with session._cv:                                     # all of the above took time: what was true before it is judged again
        session._store.changed = changed
        session._judge()
        if session.state == ACTIVE:
            return session
        session._note(sync=True, event="ADMISSION", decision="WITHDRAWN", reasons=[session.reason])
    session.close()
    raise Refused([f"{session.reason} during admission; {aar['record_id']} is consumed"])
