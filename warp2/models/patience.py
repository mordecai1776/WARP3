# WARP3/warp2/models/patience.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/patience.py
#  Used by   : warp2/models/roster.py (hands one to each model it enlists),
#              warp2/models/backends.py `command_model` (asks it how long to
#              wait, and tells it how the wait ended).
#  Uses      : warp2/record/heartbeat.py (SILENT_SECONDS, the starting
#              silence), warp2/record/supervisor.py (MASTER_SECONDS, the
#              starting whole bound), warp2/util.py (atomic write),
#              warp2/record/locks.py (one writer at a time across processes); stdlib json.
#  Description:
#    How long to wait on each model, learned. A model is never ended for
#    being slow — only for going silent (its "still here" lines stop) or for
#    passing the far outer bound. Each time a model is ended one of those
#    ways, the wait it gets next time doubles. When it answers, the wait that
#    worked is kept. Kept in state/models/patience.json so it survives a
#    restart.
#    THE REACH GROWS TOO (BUILD_LOG 2247). One call may wait no longer than
#    the model's reach - 600 s to start (MAX_CALL_SECONDS), so no call holds
#    the live loop for hours at once. A model ended AT its reach gets twice
#    the reach next time, and the reach that worked is kept. Before, the
#    reach was a fixed 600 s: granite-4.1-3b needs ~610-700 s from a cold
#    load and was cut at 600 s on 30 asks (its whole had doubled to 2e13 s,
#    unused), so its answer was lost every time, 10 minutes each.
#    AND IT COMES BACK DOWN TO WHAT WORKED (BUILD_LOG 2342). Before, the
#    reach only ever doubled: granite-4.1-3b's stood at 4800 s after 35
#    misses (most while the house had no room to hold it), and on 2026-11-27
#    the runner waited on one ask from 17:04 until it was restarted at 17:42.
#    Now each answer says how long it took; the longest wait that ever ended
#    in an answer is kept (`worked`), and the reach is twice that, doubled
#    again for each miss in a row since the last answer - so it grows while
#    the model keeps missing and is back at what the model really needs as
#    soon as it answers (BUILD_LOG 2608: the longest of its last 20 answers,
#    so one answer slowed by a full house does not set the wait for good).
#    A model with no measured answer yet keeps the old
#    reach. A miss while the house itself was short of room is not the
#    model being slow and is not counted (warp2/models/roster.py).
#  User intention (Andrew):
#    2026-09-24: "there should not be a time out, just a check to make sure it
#    is still running — and if there really has to be one make it adaptive, so
#    if everything fails then it tries again with more and more time until
#    something does not fail."
# ============================================================================
from __future__ import annotations

import json
import threading
from pathlib import Path

from warp2.settings import fraction

# Intention: how much more room each miss earns. Doubling reaches any real
# need in a few tries and never needs a ceiling written down.
GROWTH = 2.0

# Intention: learning patience, never machine-sized. The adaptive record can
# keep growing, but no single model call may hold the live loop for hours.
# BUILD_LOG 2247: this is where each model's reach STARTS; a model ended at its
# reach doubles it (Andrew, 2026-09-24: "more and more time until something
# does not fail").
MAX_CALL_SECONDS = fraction("WARP3_MODEL_MAX_CALL_SECONDS", 600.0, minimum=30.0)
MAX_SILENCE_SECONDS = fraction("WARP3_MODEL_MAX_SILENCE_SECONDS", 300.0, minimum=10.0)
# Intention (BUILD_LOG 2608): how many of a model's latest answer times its reach is measured by.
RECENT_ANSWERS = 20


def reach_of(row: dict) -> float:
    """Intention (BUILD_LOG 2247): a row's reach - where every model starts (MAX_CALL_SECONDS) until it has learned
    one; a row written before the reach was kept has none yet. BUILD_LOG 2342: once an answer's time has been
    measured the reach is by that - twice the longest wait that ended in an answer (never under where every model
    starts), doubled again for each miss in a row since the last answer."""
    worked = float(row.get("worked") or 0.0)
    if worked > 0:
        return max(float(MAX_CALL_SECONDS), worked * GROWTH) * GROWTH ** int(row.get("in_a_row") or 0)
    return float(row.get("reach") or MAX_CALL_SECONDS)


def ran_out_row(row: dict) -> None:
    """Intention (BUILD_LOG 2247): one model's row after a call ran out - its whole doubles; its reach doubles only
    when the call was ended at the reach (the whole was at or past it), so the room that was too small grows."""
    reach = reach_of(row)
    if float(row["whole"]) >= reach:
        row["reach"] = reach * GROWTH
    row.update(whole=float(row["whole"]) * GROWTH, missed=int(row["missed"]) + 1,
               in_a_row=int(row.get("in_a_row") or 0) + 1)


class Patience:
    """Per model: how long silence may last, and how long the whole call may."""

    def __init__(self, path: Path | None = None) -> None:
        """Intention: keep the file the per-model limits live in and load them."""
        self.path = Path(path) if path else None
        self._lock = threading.Lock()
        self._rows = self._read()

    def _read(self) -> dict:
        """Intention: what was learned before; nothing yet is an empty book."""
        if self.path is None or not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self) -> None:
        """Intention: saved whole and at once, so a crash never leaves half a book."""
        if self.path is None:
            return
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(self._rows, indent=1, sort_keys=True).encode("utf-8"))

    def _row(self, name: str) -> dict:
        """Intention: a model never seen starts at the machine's own bounds."""
        from warp2.record.heartbeat import SILENT_SECONDS
        from warp2.record.supervisor import MASTER_SECONDS
        return self._rows.setdefault(str(name), {"silence": float(SILENT_SECONDS),
                                                 "whole": float(MASTER_SECONDS),
                                                 "missed": 0, "answered": 0})

    def silence(self, name: str) -> float:
        """How long this model may say nothing before it is taken as stopped."""
        with self._lock:
            return float(self._now(name)["silence"])

    def whole(self, name: str) -> float:
        """The far outer bound for one call to this model."""
        with self._lock:
            return float(self._now(name)["whole"])

    def _now(self, name: str) -> dict:
        """Intention: the row as it is on disk now, so what another process learned is used here too (check G1)."""
        if self.path is not None:
            self._rows = self._read()
        return self._row(name)

    def reach(self, name: str) -> float:
        """Intention (BUILD_LOG 2247): the longest one call to this model may wait now - where every model starts
        (MAX_CALL_SECONDS), doubled each time the model was ended at it, kept when it answers."""
        with self._lock:
            return reach_of(self._now(name))

    def call_budget(self, name: str) -> float:
        """The learned patience, bounded by the model's own learned reach (BUILD_LOG 2247)."""
        return min(self.whole(name), self.reach(name))

    def silence_budget(self, name: str) -> float:
        """The learned silence allowance, bounded independently of call time."""
        return min(self.silence(name), float(MAX_SILENCE_SECONDS))

    def went_silent(self, name: str) -> None:
        """Intention: it was ended for silence, so next time it gets twice the room."""
        self._change(name, lambda row: row.update(silence=float(row["silence"]) * GROWTH,
                                                  missed=int(row["missed"]) + 1))

    def ran_out(self, name: str) -> None:
        """Intention: it passed the whole bound while still working — double that. BUILD_LOG 2247: when the call
        was ended at the model's reach (its whole was at or past it), the reach doubles as well, so the next call
        may wait longer; otherwise the reach is left as it was."""
        self._change(name, ran_out_row)

    def answered(self, name: str, took: float | None = None) -> None:
        """Intention: the room that worked is kept; the count moves. BUILD_LOG 2342: with `took` (how long this
        answer was waited for) the longest wait that ended in an answer is kept and the misses in a row end, so
        the reach comes back to what the model needs (reach_of)."""
        def change(row: dict) -> None:
            """Intention: one more answer counted on the model's row, and how long it took kept among the recent ones."""
            row.update(answered=int(row["answered"]) + 1)
            if took is not None and float(took) > 0:
                # Intention (BUILD_LOG 2608): THE LONGEST OF THE RECENT ANSWERS, NOT OF EVERY ANSWER EVER. Before,
                # one answer that took 3,009 s while the house had no room kept granite-4.1-3b's reach at 6,018 s
                # for good, and on 2026-12-04 the doctor's sweep waited on one ask from 04:47 UTC past 05:57. Now
                # the last RECENT_ANSWERS answer times are kept and `worked` is the longest of them, so a slow
                # answer still widens the wait at once and falls out of it once the model answers quicker again.
                # A row from before keeps its old `worked` as its first recent answer.
                kept = row.get("recent")
                if not isinstance(kept, list):
                    kept = [float(row["worked"])] if float(row.get("worked") or 0.0) > 0 else []
                recent = [float(t) for t in kept][-(RECENT_ANSWERS - 1):] + [float(took)]
                row.update(recent=[round(t, 3) for t in recent], worked=max(recent), in_a_row=0)
        self._change(name, change)

    def _change(self, name: str, change) -> None:
        """One model's row changed on what is on disk NOW, then written.

        Intention (2026-10-09, check G1): ONE BOOK, MANY WRITERS. The runner
        and the web lane each loaded this file once and later wrote their
        whole copy back, so one wiped out what the other had learned. Every
        change now re-reads the file under a lock shared by every process,
        changes only its own row, and writes the result.
        """
        with self._lock:
            if self.path is None:
                change(self._row(name))
                return
            from warp2.record.locks import Lock
            with Lock(self.path, seconds=60):
                self._rows = self._read()
                change(self._row(name))
                self._write()
