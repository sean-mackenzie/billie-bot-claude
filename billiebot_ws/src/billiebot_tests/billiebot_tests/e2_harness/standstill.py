"""Whether the driver's measurements show the standstill that a supervisor says it has confirmed (INC4B-F03, INC5B2-V01). Pure: messages and log rows in, a finding out.

The statement is about one revocation, one decision and two measurements, and each has to be found, not only something like it:
  1. the process: the one whose log ends authority at the instant the status names. None or two of them: not verifiable;
  2. the decision: in that log, after that row and before authority is granted or ended again, with the same delay. The status may leave later; the
     difference is the publication latency and is kept as such;
  3. the measurements: two adjoining ones of one driver process, their statuses without a gap in the sequence, no reset and no rejected sample between them, both
     without motion, both taken after the revocation and before the decision, neither older than the limit then;
  4. the date the supervisor gives the second one. It is the driver's stamp within DATING. Only a supervisor whose loop was held up gives an earlier one: what may have
     waited is dated to the beginning of the gap (evidence.ReceiptClock). That adjustment is recomputed from what the supervisor was given, which
     e2/host_faults records with `watch_wheels`. Without that record a date between two measurements cannot be told from a wrong one, and the finding says so.

A contradiction raises; what cannot be decided is returned as `unverifiable: ...` and is no confirmation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, NamedTuple, Sequence

CONFIRMED = "measured wheel cessation confirmed"
ENDED, GRANTED = "authority ended", "authorized: "
SAMPLING_ERROR = 0.010                               # [s] evidence.SAMPLING_ERROR: a sample is dated to the middle of its request
DATING = 0.012                                       # [s] the supervisor's date against the driver's stamp
MAX_AGE, SLACK = 0.5, 0.002                          # [s] limit of a base status in the supervisor's configuration; two reads of one clock
STILL = 1.0                                          # [counts per frame] below it a wheel does not move


class Measurement(NamedTuple):
    """One BaseStatus, in the order received. t: its stamp [epoch s]."""
    t: float
    instance: str
    sequence: int
    valid: bool
    cpf: tuple[float, ...]
    breaks: tuple[int, int]                          # rejected samples, resets


class Claim(NamedTuple):
    """What the status says. published, revoked: [epoch s]."""
    published: float
    revoked: float
    delay: float


def contradiction(claim: Claim, why: str) -> AssertionError:
    return AssertionError(f"confirmed at {claim.published} without two adjoining stationary measurements after {claim.revoked}: {why}")


def still(m: Measurement) -> bool:
    return m.valid and all(map(math.isfinite, m.cpf)) and max(map(abs, m.cpf)) < STILL


def pairs(rows: Sequence[Measurement], revoked: float, at: float) -> list[tuple[Measurement, Measurement]]:
    """Every two adjoining stationary measurements of rule 3, judged at `at`. A status between them may say that its poll failed."""
    out = []
    for k, m in enumerate(rows):
        if not still(m) or not revoked < m.t <= at + SLACK:
            continue
        for back in range(k - 1, -1, -1):
            b = rows[back]
            if b.instance != m.instance or b.sequence + 1 != rows[back + 1].sequence:
                break
            if b.valid:
                if still(b) and b.breaks == m.breaks and revoked < b.t < m.t and at - b.t <= MAX_AGE + SLACK:
                    out.append((b, m))
                break
    return out


def decision(claim: Claim, logs: Sequence[Sequence[tuple[float, str]]], error: float) -> tuple[int, float] | str:
    """(index of the process, time of its decision), or why it cannot be told. logs: (epoch s, text) of every supervisor process of the run."""
    found = [(k, n) for k, rows in enumerate(logs) for n, (t, text) in enumerate(rows) if text.startswith(ENDED) and abs(t - claim.revoked) <= error + 0.005]
    if len(found) != 1:
        return f"{len(found)} log rows end authority at the revocation the status names"
    (k, n), = found
    for t, text in logs[k][n + 1:]:
        if text.startswith((ENDED, GRANTED)):
            break
        if text.startswith(CONFIRMED):
            stated = float(text[len(CONFIRMED):].split()[0])
            if abs(stated - claim.delay) > 0.0006:
                raise contradiction(claim, f"the supervisor decided on {stated} s and published {claim.delay} s")
            if not claim.revoked - error <= t <= claim.published + error:
                raise contradiction(claim, f"decided at {t}, not between the revocation and the publication")
            return k, t
    raise contradiction(claim, "its supervisor logged no confirmation for this revocation")


def adjustment(offers: Sequence[dict[str, Any]], pair: tuple[Measurement, Measurement], claim: Claim, decided: float, offset: float, error: float) -> float:
    """[s] by which the supervisor dated the second measurement earlier than the receipt of a loop that is not held up would, recomputed. offers: what
    `Wheels.offer` was given and made of it, on the monotonic clock; offset: from it to the epoch."""
    dates = []
    for m in pair:
        o = next((o for o in offers if (o["instance"], o["sequence"]) == (m.instance, m.sequence)), None)
        if o is None or not o["taken"]:
            raise contradiction(claim, f"the supervisor did not take measurement {m.sequence}")
        if abs(o["stamp"] - m.t) > 1e-6:
            raise contradiction(claim, f"measurement {m.sequence} had another stamp at the supervisor")
        date = o["t"] - max(o["age"] + o["held"], o["latency"])
        if o["held"] < 0.0 or abs(date - o["at"]) > 1e-6:
            raise contradiction(claim, f"measurement {m.sequence} is not dated by its receipt")
        if o["held"] > 1e-6:                         # it may have waited since the last regular pass of the loop, and only if there was a gap
            began, *after = [x for x in o["ticks"] if x >= o["t"] - o["held"] - 1e-6] or [math.inf]
            if abs(o["t"] - o["held"] - began) > 1e-6 or (after[0] if after else o["t"]) - began <= o["gap"]:
                raise contradiction(claim, f"measurement {m.sequence} is dated {o['held']:.3f} s back without a gap of the supervisor's loop")
        dates.append(date)
    first, second = dates
    if abs(o["t"] + offset - decided) > error:
        raise contradiction(claim, f"measurement {pair[1].sequence} was not the one it decided on")
    if abs(second + offset - claim.revoked - claim.delay) > error + 0.0005:
        raise contradiction(claim, "the claimed delay is not that of the measurement it decided on")
    if not (first + offset > claim.revoked + SAMPLING_ERROR - error and first < second and o["t"] - first <= MAX_AGE + SLACK):
        raise contradiction(claim, "by the supervisor's own dates the first measurement is not after the revocation, or too old")
    return max(0.0, pair[1].t - second - offset)


def judge(claim: Claim, rows: Sequence[Measurement], logs: Sequence[Sequence[tuple[float, str]]], error: float, *, offset: float = 0.0, held_up: bool = False,
          offers: Sequence[Sequence[dict[str, Any]]] = ()) -> dict[str, Any]:
    """rows: every BaseStatus the test received. held_up: the test holds up the supervisor's loop. offers: the record of `watch_wheels`, per process."""
    if not (math.isfinite(claim.delay) and claim.delay > SAMPLING_ERROR):
        raise contradiction(claim, f"the second measurement is dated {claim.delay} s after the revocation")
    sample = claim.revoked + claim.delay
    if sample > claim.published + SLACK:
        raise contradiction(claim, "the second measurement is dated after the status")
    found = decision(claim, logs, error)
    if isinstance(found, str):
        return {"supervisor_result": f"unverifiable: {found}"}
    decided = found[1]
    seen = pairs(rows, claim.revoked, decided if held_up else claim.published)      # a loop that is not held up publishes what it decides
    seen = [p for p in seen if p[1].t <= decided + error + SLACK]
    out = {"supervisor_decided": decided, "supervisor_publication_latency": claim.published - decided}
    if not seen or sample > max(m.t for _, m in seen) + DATING:
        raise contradiction(claim, "none that was current at the decision")
    same = [p for p in seen if abs(p[1].t - sample) < DATING]
    given = [o for o in offers if any(abs(x["t"] + offset - decided) <= error and x["taken"] for x in o)]
    if not held_up:
        if not same:
            raise contradiction(claim, f"no second one at {sample}")
        return {**out, "supervisor_result": "confirmed", "supervisor_pair": [m.sequence for m in same[-1]], "supervisor_adjustment": 0.0}
    if len(given) == 1:
        last = min((x for x in given[0] if x["taken"]), key=lambda x: abs(x["t"] + offset - decided))
        used = [p for p in seen if (p[1].instance, p[1].sequence) == (last["instance"], last["sequence"])]
        if not used:
            raise contradiction(claim, f"measurement {last['sequence']}, on which it decided, ends no such pair")
        return {**out, "supervisor_adjustment": adjustment(given[0], used[0], claim, decided, offset, error), "supervisor_result": "confirmed",
                "supervisor_pair": [m.sequence for m in used[0]]}
    if same:                                         # the date is that of a measurement which shows it; whether it was adjusted to that is not on record
        return {**out, "supervisor_result": "confirmed", "supervisor_pair": [m.sequence for m in same[-1]], "supervisor_adjustment": None}
    return {**out, "supervisor_result": f"unverifiable: the second measurement is dated {max(m.t for _, m in seen) - sample:.3f} s before the last one that was current at the "
                                        "decision, and what the supervisor was given is not on record"}


def offers(control: Path) -> list[list[dict[str, Any]]]:
    """The record of `watch_wheels` of every process that used this control directory."""
    out = []
    for f in sorted(Path(control).glob("host-*.jsonl")):
        rows = [json.loads(x) for x in f.read_text().splitlines()]
        out.append([r["wheels"] for r in rows if "wheels" in r])
    return [x for x in out if x]
