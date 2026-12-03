# WARP3/warp2/work/side/turn_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/turn_book.py
#  Used by   : warp2/work/side/turns.py (SideTurns — which side step goes next).
#  Uses      : warp2/util.py (atomic write); state/room/side_step_turns.json,
#              written by warp2/room/side_step_jobs.py (an odd job's turn -
#              read, never written, from here); stdlib json, time.
#  Description:
#    When each side step last had its turn, kept on disk. The next turn goes
#    to the due step that has waited longest; a step that has never run has
#    waited longest of all. A TURN IS A TURN WHEREVER IT WAS TAKEN: nine of
#    these steps are also odd jobs, done in spare memory by another process,
#    and `waited` counts that run too (BUILD_LOG 2480) - without it the lane
#    read a step that ran twelve minutes ago as having waited 65 hours.
#  User intention (Andrew):
#    2026-09-24: "are all of the systems working, and is anything left out."
#    Four side steps (weigh_the_gate, break_down_parts, refine_datasets,
#    tend_the_fleet) had never run once: the turn order started again from the
#    first step every time the warp restarted, and it restarts on every code
#    change, so the steps at the end of the list never got a turn.
#    2026-12-01 (measured): and the odd jobs' turns were not in this book at
#    all, so the rule above was being decided on half the record.
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path


class TurnBook:
    """Per side step: the time it last had its turn."""

    def __init__(self, path: Path | None) -> None:
        """Intention: keep the book's file path (None means memory only) and load the last turn times."""
        self.path = Path(path) if path else None
        self._at = self._read()

    def _read(self, path: Path | None = None) -> dict:
        """Intention: a book of turn times - this one by default, or another beside it (the odd jobs' own book).
        Nothing yet, or anything that cannot be read as one, is an empty book: the lane then goes by what it has,
        which is what it did before either book existed."""
        where = self.path if path is None else Path(path)
        if where is None or not where.is_file():
            return {}
        try:
            data = json.loads(where.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(k): float(v) for k, v in data.items() if isinstance(v, (int, float))}

    def waited(self, verb: str, now: float | None = None) -> float:
        """Seconds since this step last had its turn - IN THE LANE OR AS AN ODD JOB; never run is forever.

        Intention (BUILD_LOG 2480, measured 2026-12-01): nine side steps are also odd jobs
        (warp2/room/side_step_jobs.py), done in spare memory, and an odd job's turn was never written here. So the
        lane read keep_in_the_pieces_book as having waited 65 HOURS when it had run twelve minutes before, and put
        it at the head of the line ahead of steps that really were waiting - where it was then skipped
        (turns.py `_run`, running_as_odd_job) or given a turn it did not need. The odd job already reads both
        books for its own last turn (SideStepJob.last); now the lane does too, so "who waited longest goes next"
        is true of what actually ran.
        """
        at = self._at.get(str(verb))
        odd = self._odd_job_turns().get(str(verb))
        if isinstance(odd, (int, float)):
            at = float(odd) if at is None else max(float(at), float(odd))
        if at is None:
            return float("inf")
        return max(0.0, (time.time() if now is None else float(now)) - at)

    def _odd_job_turns(self) -> dict:
        """Intention: when each side step last ran AS AN ODD JOB, read from the room's own book beside this one.

        It is read fresh every look rather than kept, because the odd jobs run in another process; a book that
        could not be read is an empty one, which only means the lane goes by its own turns, as it did before.
        """
        if self.path is None:
            return {}
        return self._read(self.path.parent.parent / "room" / "side_step_turns.json")

    def longest_waiting(self, verbs) -> list:
        """The verbs, the one that has waited longest first.

        Intention: ties (two never run) keep the order they were given in, so
        the list in turns.py still says who goes first among equals.
        """
        now = time.time()
        given = list(verbs)
        return sorted(given, key=lambda v: (-self.waited(v, now), given.index(v)))

    def ran(self, verb: str) -> None:
        """Saved at once, so a restart a moment later still knows.

        Intention (2026-09-25): MERGED, NOT OVERWRITTEN. The card lane and the
        web lane keep one book; each held its own copy and wrote it whole, so
        each wiped the other's turns — measured that morning, the web lane's
        writes erased the card lane's. What is on disk is read first and the
        newer time for each step is kept.
        """
        self._at[str(verb)] = time.time()
        if self.path is None:
            return
        for name, at in self._read().items():
            if at > self._at.get(name, 0.0):
                self._at[name] = at
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(self._at, indent=1, sort_keys=True).encode("utf-8"))
