# WARP3/warp2/house/rejoin.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/rejoin.py
#  Used by   : warp2/webs/builder.py (after the oracle, each assemble turn),
#              warp2/house/tests/test_a_pending_house_line_is_rejoined_as_a_new_line.py.
#  Uses      : warp2/house/residency.py (PENDING, line_for, house_said),
#              warp2/record/evidence.py (an offloaded receipt read back);
#              (stdlib) datetime, json, time, pathlib.
#  Description:
#    A TRIED LINE THAT SAID "PENDING" IS COMPLETED BY A NEW LINE, NEVER EDITED.
#    Since BUILD_LOG 2250 an oracle "tried" line carries the house attempt's
#    request_id and says "pending" while the house has not written its line
#    for that id (a timed-out ask's line comes late). This reads the runner's
#    receipts (state/journals/continuous.jsonl, and the evidence store when a
#    receipt's value was put out of line), finds each pending tried line, and
#    writes ONE new line for it to state/house/rejoined.jsonl:
#      - "rejoined": the house's line for that id was found - how it went, how
#        long the house took, how long the asker waited, whether the answer
#        came after the asker gave up ("late") and by how much;
#      - "never_answered": no house line for that id after close_after() -
#        a fixed time: four times what the asker waited, never under two hours.
#    Each line points back at the pending line it completes (journal seq,
#    time, place in the receipt). The receipt itself is never changed, and an
#    id that already has a new line gets no second one.
#  User intention (Andrew): keep everything; records are written, not rewritten.
#    Agreed on the relay: Claude 696 / Muse 2418 (a new line with the wait),
#    Muse 2420 (close a never-answered line after a fixed time from the
#    patience, with a floor). Codex 617: the timeout id is read back through
#    the receipt/evidence path. BUILD_LOG 2254.
# ============================================================================
"""Pending house attempts on the oracle's receipts, completed by new lines: rejoined late, or never answered."""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from warp2.house.residency import PENDING, house_said, line_for

# Intention (decided by protocol, BUILD_LOG 2254; Muse 2420): a fixed time, read from the patience the asker had,
# with a floor so it never shrinks to something tiny - the house can queue an ask behind 20-minute answers.
CLOSE_FLOOR_SECONDS = 7200.0
CLOSE_TIMES_PATIENCE = 4.0
# Intention: the steps whose receipts can hold oracle tried lines; only these are read back from evidence.
CARRIERS = ("assemble_webs",)


def close_after(asker_seconds) -> float:
    """Intention: how long a pending line stays open before it is closed as never answered."""
    try:
        waited = max(0.0, float(asker_seconds or 0.0))
    except (TypeError, ValueError):  # fault: ok - an unreadable wait falls to the floor
        waited = 0.0
    return max(CLOSE_FLOOR_SECONDS, CLOSE_TIMES_PATIENCE * waited)


def pending_lines(value, where: str = ""):
    """Intention: every (place, tried line) in a receipt value whose house line was pending when it was written."""
    if isinstance(value, dict):
        for key, inner in value.items():
            here = f"{where}/{key}"
            if key == "tried" and isinstance(inner, list):
                for index, line in enumerate(inner):
                    if isinstance(line, dict) and line.get("request_id") and line.get("house") == PENDING:
                        yield f"{here}/{index}", line
            else:
                yield from pending_lines(inner, here)
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            yield from pending_lines(inner, f"{where}/{index}")


class Receipts:
    """Reads the runner's receipts back, with any value that was put into the evidence store."""

    def __init__(self, state) -> None:
        """Intention: the receipts lane and the evidence store of one state folder."""
        self.state = Path(state)
        self.lane = self.state / "journals" / "continuous.jsonl"
        self._evidence = None

    def _store(self):
        """Intention: the evidence store, opened only when a receipt needs it."""
        if self._evidence is None:
            from warp2.record.evidence import Evidence
            self._evidence = Evidence(self.state / "evidence")
        return self._evidence

    def resolve(self, value, depth: int = 0):
        """Intention: a value with its out-of-line parts read back from evidence (as stored, exactly)."""
        if depth > 4:
            return value
        if isinstance(value, dict):
            if value.get("evidence") and value.get("shape") == "json":
                try:
                    return self.resolve(json.loads(self._store().text(str(value["evidence"]))), depth + 1)
                except (KeyError, OSError, ValueError):  # fault: ok - a missing blob leaves the preview as it was
                    return value
            return {key: self.resolve(inner, depth) for key, inner in value.items()}
        if isinstance(value, list):
            return [self.resolve(inner, depth) for inner in value]
        return value

    def entries(self):
        """Intention: each receipt that can hold a pending tried line, one line in memory at a time."""
        try:
            handle = open(self.lane, encoding="utf-8", errors="replace")
        except OSError:  # fault: ok - no lane yet is no receipts
            return
        with handle:
            for raw in handle:
                inline = f'"{PENDING}"' in raw and '"request_id"' in raw
                carried = '"evidence"' in raw and any(f'"{verb}"' in raw for verb in CARRIERS)
                if not (inline or carried):
                    continue
                try:
                    entry = json.loads(raw)
                except ValueError:  # fault: ok - a torn line holds no whole receipt
                    continue
                if isinstance(entry, dict):
                    yield self.resolve(entry) if carried else entry


class RejoinBook:
    """The new lines: one per pending attempt, written once, never rewritten."""

    def __init__(self, state) -> None:
        """Intention: state/house/rejoined.jsonl, and the ids it already holds."""
        self.path = Path(state) / "house" / "rejoined.jsonl"
        self.done = set()
        try:
            for raw in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    self.done.add(str(json.loads(raw).get("request_id") or ""))
                except (ValueError, AttributeError):  # fault: ok - a torn line is passed over
                    continue
        except OSError:  # fault: ok - no book yet
            pass

    def write(self, line: dict) -> None:
        """Intention: one more line at the end; the id is then done."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(json.dumps(line, sort_keys=True, default=str) + "\n")
        self.done.add(str(line["request_id"]))


def _epoch(stamp) -> float | None:
    """Intention: a receipt's ISO time as seconds, or None when it cannot be read."""
    try:
        return datetime.fromisoformat(str(stamp)).timestamp()
    except (TypeError, ValueError):  # fault: ok - an unreadable time cannot close a line
        return None


def completed(state, entry: dict, place: str, tried: dict, now: float) -> dict | None:
    """Intention: the new line for one pending tried line - rejoined, never answered, or None (still open)."""
    sent = str(tried["request_id"])
    asker = float(tried.get("seconds") or 0.0)
    pointer = {"journal": "continuous", "seq": entry.get("seq"), "ts": entry.get("ts"),
               "verb": entry.get("verb"), "at": place}
    base = {"request_id": sent, "model": tried.get("model", ""), "asker_seconds": round(asker, 3),
            "pending": pointer, "written": round(now, 3)}
    house = line_for(state, sent)
    if house is not None:
        took = None
        if house.get("at") is not None and house.get("asked_at") is not None:
            took = round(float(house["at"]) - float(house["asked_at"]), 3)
        late = took is not None and took > asker
        return {**base, "kind": "rejoined", "house": house_said(state, sent), "house_seconds": took,
                "house_at": house.get("at"), "late": late, "late_by": round(took - asker, 3) if late else 0.0}
    began = _epoch(entry.get("ts"))
    limit = close_after(asker)
    if began is not None and now - began >= limit:
        return {**base, "kind": "never_answered", "waited_seconds": round(now - began, 3), "closed_after": limit}
    return None


def run(state, now: float | None = None) -> dict:
    """Intention: every pending tried line on the receipts completed by a new line where it can be; counts back."""
    now = time.time() if now is None else float(now)
    book = RejoinBook(state)
    counts = {"rejoined": 0, "never_answered": 0, "still_pending": 0}
    for entry in Receipts(state).entries():
        for place, tried in pending_lines(entry.get("value", entry), "value" if "value" in entry else ""):
            if str(tried["request_id"]) in book.done:
                continue
            line = completed(state, entry, place, tried, now)
            if line is None:
                counts["still_pending"] += 1
                continue
            book.write(line)
            counts[line["kind"]] += 1
    return counts
