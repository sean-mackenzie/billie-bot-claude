"""Authorization of commissioning sessions and of each firmware command in them (V2-SAF-023; SW §23.10; ICP §12.1; #91).

The one place where a commissioning tool obtains permission. It opens no device and sends nothing: a tool calls `admit()` before it opens its
device, `Session.authorize(line)` before it writes each line, `stop_due()` in its loop, and `finish()`. Everything not explicitly permitted is refused.

A session needs two things that do not replace each other: an entry for the activity, in force in the resolved snapshot (accepted physical
qualification record; evaluated by config/pqr.py, never again here), and the owner's activity authorization record of this session (AAR). The session
has at most what both permit. Neither grants an operational mode, and a precondition stated in them is evidence to look up, not one this
module verified: DD-01 and the ladder remain the operator's and the owner's (ICP §12.2).

One use. The AAR is marked consumed, durably and by its record_id, before admission succeeds: a crash, an abort and a completion all end it. The
mark is in `state_dir`; another state directory does not know it.

A session ends for good when it is finished or aborted, its time is over, or anything it was admitted on changes. The time is the wall clock, or the
admission time plus the monotonic time if that is later: a clock set back does not extend it. After the end only `m 0 0` is still
permitted, where the session listed `m`: it stops the output and resets the controller. It is no isolation (ICP §10.7).

Every decision is written to the journal before the caller sees it. A permission is on disk as well by then. If it cannot be written nothing is
permitted, except `m 0 0`: a full disk must not keep a motor running, and `unlogged` counts those. Nor must a slow one: the stop, and what ends a
session or refuses a line while the output is non-zero, do not wait for the disk. They are on it with the next permission or with close(); until then
a loss of power, not a crash of the tool, can lose them.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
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
        self.seq = 0
        self.unsynced = False

    def write(self, sync: bool = True, **record: Any) -> None:
        line = json.dumps({"format": FORMAT, "seq": self.seq, **record}, sort_keys=True).encode() + b"\n"
        if os.write(self.fd, line) != len(line):
            raise OSError("incomplete write")
        self.seq += 1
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
    """An admitted session; made by admit() only."""

    def __init__(self, req: Request, aar: dict[str, Any], entry: dict[str, Any], files: dict[Path, str], journal: _Journal,
                 overrides_end: float | None, wall: Callable[[], float], mono: Callable[[], float], t0: tuple[float, float]):
        self.request, self.record_id = req, aar["record_id"]
        self.limits = _limits(aar["commands"])
        self.state, self.reason, self.unlogged = ACTIVE, "", 0
        self._files, self._journal, self._wall, self._mono = files, journal, wall, mono
        self._wall0, self._mono0 = t0
        ends = [parse_timestamp(aar["validity"]["not_after"]).timestamp()]
        if entry["validity"]["not_after"] is not None:
            ends.append(parse_timestamp(entry["validity"]["not_after"]).timestamp())
        if overrides_end is not None:                    # an override that expires changes the configuration
            ends.append(overrides_end)
        self.expires = min(ends)
        self.max_duration = min(_seconds(aar["validity"]["max_duration"]), _seconds(entry["max_duration"]))
        self._output_since: float | None = None          # monotonic start of uninterrupted non-zero output
        self._burst = 0.0

    # ---- state
    def _now(self) -> tuple[float, float]:
        m = self._mono()
        return max(self._wall(), self._wall0 + (m - self._mono0)), m

    def _check(self) -> None:
        """Ends the session when its time is over or what it was admitted on has changed."""
        if self.state != ACTIVE:
            return
        wall, mono = self._now()
        if mono - self._mono0 >= self.max_duration:
            self._end(ENDED, "the permitted duration is over")
        elif wall >= self.expires:
            self._end(ENDED, "the authorization has expired")
        else:
            changed = sorted(p.name for p, sha in self._files.items() if _sha(p) != sha)
            if changed:
                self._end(ENDED, f"configuration or authorization changed: {changed}")

    def _end(self, state: str, reason: str) -> None:
        self.state, self.reason = state, reason
        self._log(sync=self._output_since is None, event="END", state=state, reason=reason)

    def _log(self, sync: bool, **record: Any) -> bool:
        try:
            wall, mono = self._now()
            self._journal.write(sync, wall=_utc(wall), monotonic=mono, record_id=self.record_id, activity=self.request.activity, **record)
            return True
        except (OSError, ValueError):
            if self.state == ACTIVE:
                self.state, self.reason = ENDED, "the journal cannot be written"
            return False

    def stop_due(self) -> bool:
        """The output is non-zero and must be stopped now: the burst or the session is over. The tool then sends `m 0 0`."""
        self._check()
        return self._output_since is not None and (self.state != ACTIVE or self._mono() - self._output_since >= self._burst)

    # ---- commands
    def authorize(self, line: str) -> str:
        """The line, if it may be written to the device now; otherwise Refused. The decision is journalled first; the stop does not wait for the disk."""
        self._check()
        stop = line == STOP and "m" in self.limits
        why = [] if stop else self._refusal(line)
        logged = self._log(sync=not stop and (not why or self._output_since is None), event="COMMAND", line=line if isinstance(line, str) else repr(line), decision="REFUSED" if why else "ALLOWED", reasons=why,
                           state=self.state)
        if stop:
            self.unlogged += not logged
            self._output_since = None
            return line
        if not logged and not why:
            why = ["the journal cannot be written"]
        if why:
            raise Refused(why)
        if line[0] in "mo":
            if line.endswith(" 0 0"):
                self._output_since = None
            else:
                burst, now = self.limits[line[0]].burst, self._mono()
                self._burst = burst if self._output_since is None else min(self._burst, burst)
                self._output_since = now if self._output_since is None else self._output_since
        return line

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
        if self._output_since is not None and self._mono() - self._output_since >= min(self._burst, lim.burst):
            return [f"the permitted burst is over; {STOP} first"]
        return []

    def finish(self, state: str = COMPLETED, reason: str = "") -> None:
        """Ends the session, once. A session that ended for another reason keeps it."""
        if state not in (COMPLETED, ABORTED):
            raise ValueError(state)
        if self.state == ACTIVE:
            self._end(state, reason)

    def close(self) -> None:
        self.finish(ABORTED, "closed without a result")
        self._journal.close()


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
            journal.write(event="ADMISSION", decision="REFUSED", reasons=why, wall=_utc(now), monotonic=start, activity=str(req.activity),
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
    try:
        journal.write(event="ADMISSION", decision="ADMITTED", commands=aar["commands"], **facts)
    except OSError as exc:
        journal.close()
        raise Refused([f"the journal cannot be written: {type(exc).__name__}; {aar['record_id']} is consumed"]) from None
    return Session(req, aar, entry, files, journal, overrides, wall, mono, (now, start))
