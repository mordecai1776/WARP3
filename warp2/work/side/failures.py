# WARP3/warp2/work/side/failures.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/failures.py
#  Used by   : warp2/work/side/turns.py (SideTurns — one per sitting),
#              warp2/work/cadence.py (Cadence.wait and Cadence.due ask it).
#  Uses      : the receipts lane (state/receipts/receipts.jsonl), read backwards
#              once per sitting. Nothing else.
#  Description:
#    How many times in a row each side step has failed, when it last began,
#    and how long its last failed try took. Read from the receipts lane, so it
#    survives a restart. The cadence uses it to space out a step that keeps
#    failing, instead of running it again straight away.
#  User intention (Andrew, 2026-09-23):
#    "fix why it didnt restart itself and try to correct its own problem."
#    Measured that morning: `train_chat` had never once finished. Eight tries
#    ended in the same device error after about twenty minutes each, and the
#    ninth killed the whole process. After every restart the first turn was
#    free again, so the loop walked back into the same step within minutes.
# ============================================================================
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

# Intention: how much one failure counts. A try that ended with an error
# counts one. A try that took the whole process down with it counts two,
# because it also cost the restart and everything else that sitting was doing.
ERRORED = 1.0
KILLED = 2.0

# Intention: how much of the lane is read at a time when walking backwards.
BLOCK = 1 << 20


def lines_backwards(path, block: int = BLOCK):
    """Every non-empty line of a file, last line first.

    Intention: the receipts lane is tens of megabytes and only its end is
    usually wanted. Reading from the end and stopping early keeps the cost set
    by how far back the answer is, not by how long the machine has been running.
    """
    try:
        handle = open(path, "rb")
    except OSError:
        return
    with handle:
        handle.seek(0, os.SEEK_END)
        position = handle.tell()
        rest = b""
        while position > 0:
            step = min(int(block), position)
            position -= step
            handle.seek(position)
            chunk = handle.read(step) + rest
            parts = chunk.split(b"\n")
            rest = parts[0]
            for raw in reversed(parts[1:]):
                if raw.strip():
                    yield raw.rstrip(b"\r")
        if rest.strip():
            # Intention: a file written on Windows ends lines with \r\n; the
            # line is the same line either way.
            yield rest.rstrip(b"\r")


def _seconds(ts: str) -> float:
    """Intention: a lane time as epoch seconds; 0.0 when it cannot be read."""
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except (TypeError, ValueError):
        return 0.0


class StepFailures:
    """The failure streak of each side step, from the record and from this sitting.

    Intention: a streak is the tries since the step last worked. It is weighed,
    not counted — a kill weighs more than an error — and it ends the moment the
    step works once. Nothing is ever held down for good: the weight only
    spaces the next try further out, and one success brings it back to normal.
    """

    def __init__(self, receipts_path, verbs) -> None:
        """Intention: read once, at the start of the sitting. After that it is kept in memory."""
        self.verbs = {str(v) for v in verbs if v}
        self.weight = {v: 0.0 for v in self.verbs}
        self.tries = {v: 0 for v in self.verbs}
        self.began = {v: 0.0 for v in self.verbs}
        self.took = {v: 0.0 for v in self.verbs}
        self.last_error = {v: "" for v in self.verbs}
        self._took_by_kill: dict = {}
        self._read(Path(receipts_path))

    def _read(self, path: Path) -> None:
        """Walk the lane backwards until every verb has met its last success.

        Intention: the lane holds intent, receipt and abandoned lines under one
        key. Walking backwards, the settling line of a try is met before its
        intent, so the settle is held by key until the intent arrives and says
        when the try began.
        """
        open_verbs = set(self.verbs)
        settled: dict = {}
        room_refused: set[str] = set()
        for raw in lines_backwards(path):
            if not open_verbs:
                break
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            verb = str(entry.get("verb") or "")
            if verb not in open_verbs:
                continue
            kind = entry.get("kind")
            key = str(entry.get("key") or "")
            if kind == "receipt":
                # Intention: admission is the machine's condition, not a try
                # by this step. Keep earlier failures and their cadence mark.
                effect = entry.get("effect")
                if (entry.get("outcome") == "incomplete" and isinstance(effect, dict)
                        and effect.get("refused_for") == "room"):
                    room_refused.add(key)
                    continue
                if entry.get("outcome") == "ok":
                    open_verbs.discard(verb)
                    continue
                settled[key] = (ERRORED, _seconds(entry.get("ts")))
            elif kind == "abandoned":
                # Intention: a killed try never said when it ended. The
                # abandon is written when the next sitting starts, so the gap
                # up to it is what the kill cost at most, and it is used only
                # when no try that ended on its own has said how long it took.
                settled[key] = (KILLED, _seconds(entry.get("ts")))
            elif kind == "intent":
                if key in room_refused:
                    room_refused.remove(key)
                    continue
                began = _seconds(entry.get("ts"))
                if not self.began[verb]:
                    self.began[verb] = began
                weight, ended = settled.pop(key, (0.0, 0.0))
                if weight:
                    self.weight[verb] += weight
                    self.tries[verb] += 1
                    if ended > began and (not self.took[verb] or
                                          (weight == ERRORED and self._took_by_kill.get(verb))):
                        self.took[verb] = ended - began
                        self._took_by_kill[verb] = weight == KILLED

    def hold(self, verb: str) -> float:
        """How many times longer than usual this step must wait. 1.0 when it is healthy.

        Intention: one plus the weight — linear, so ten failures wait eleven
        times as long, not a thousand. A step whose code gets fixed must not be
        locked out for days by the failures of the code it replaced.
        """
        return 1.0 + float(self.weight.get(str(verb), 0.0))

    def since_began(self, verb: str, now: float) -> float | None:
        """Seconds since the last try began, from the record. None if it never ran."""
        began = self.began.get(str(verb), 0.0)
        return max(0.0, float(now) - began) if began else None

    def last_took(self, verb: str) -> float:
        """Intention: what the last failed try cost, so a restart does not forget it."""
        return float(self.took.get(str(verb), 0.0))

    def failed(self, verb: str, error: str = "", seconds: float = 0.0) -> float:
        """This sitting's try failed. Returns the new weight."""
        verb = str(verb)
        self.weight[verb] = float(self.weight.get(verb, 0.0)) + ERRORED
        self.tries[verb] = int(self.tries.get(verb, 0)) + 1
        self.last_error[verb] = str(error or "")
        if seconds:
            self.took[verb] = float(seconds)
        return self.weight[verb]

    def worked(self, verb: str) -> None:
        """Intention: one success ends the streak, all of it."""
        verb = str(verb)
        self.weight[verb] = 0.0
        self.tries[verb] = 0
        self.last_error[verb] = ""

    def says(self, verb: str) -> dict:
        """What the streak is, in words a person would use."""
        verb = str(verb)
        return {"step": verb, "failed_in_a_row": int(self.tries.get(verb, 0)),
                "weight": round(float(self.weight.get(verb, 0.0)), 2),
                "waits_times": round(self.hold(verb), 2),
                "last_error": self.last_error.get(verb, "")[:300]}
