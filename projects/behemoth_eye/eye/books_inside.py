# WARP3/projects/behemoth_eye/eye/books_inside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/books_inside.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all - the "books" part of the save,
#              _atomic_torch, _save_speaker); projects/behemoth_eye/eye/save_phases.py (SavePhaseLog.add);
#              projects/behemoth_eye/eye/tests/test_the_books_save_splits_its_jobs.py.
#  Uses      : stdlib time.
#  Description:
#    The "books" part of the Eye's save is not one write: it is the parts
#    book, the prerequisites, used_by_master, the pending rows, the replay,
#    the painters, best, depth, the picture head, painter.json, the master
#    practice, speaking, answers and maps. This keeps each job's seconds on
#    its own, with how many tensor-book writes it made and the bytes those
#    writes already reported (held_small/door.py keep_only), so a fixed
#    per-call cost can be told from a per-byte cost. Measured on the real
#    save as it runs; nothing is built, sized or written twice for it.
#  User intention (Andrew, 2026-10-16): "get everything to a working state";
#    measure first. Codex 743 via Muse 2949: keep call count and the bytes
#    that are naturally there beside elapsed time, and do not label the
#    whole books phase as writes. Codex 745 via Muse 2957 (BUILD_LOG 2544):
#    a write that reported no byte number is counted as "bytes_unknown",
#    apart from a measured zero, so "bytes" is read as the known subtotal.
# ============================================================================
from __future__ import annotations

import time


class BooksInside:
    """Intention: each job of the books part of one save - its seconds, its book writes and their bytes."""

    def __init__(self, clock=time.monotonic) -> None:
        """Intention: the clock starts when the books part starts; no job and no write yet."""
        self._clock = clock
        self._last = clock()
        self._calls = 0
        self._bytes = 0
        self._unknown = 0
        self.jobs: dict = {}

    def wrote(self, parts) -> None:
        """Intention: one tensor-book write inside the job now running, with the bytes it reported. A write
        that reported no byte number is counted as unknown, never as zero bytes (a measured 0 stays 0)."""
        self._calls += 1
        told = parts.get("bytes") if isinstance(parts, dict) else None  # fault: ok None is an unmeasured byte count, counted in bytes_unknown below, never a measured zero.
        if isinstance(told, (int, float)) and not isinstance(told, bool):
            self._bytes += int(told)
        else:
            self._unknown += 1

    def mark(self, job: str) -> None:
        """Intention: the job named here ended now - its seconds since the last mark, its writes and bytes
        (added, if the job is marked twice). A job that did nothing still gets its (tiny) seconds. "bytes" is
        the subtotal of the writes that gave a number; "bytes_unknown" is how many writes gave none."""
        now = self._clock()
        held = self.jobs.setdefault(str(job), {"seconds": 0.0, "book_writes": 0, "bytes": 0, "bytes_unknown": 0})
        held["seconds"] = round(held["seconds"] + max(0.0, now - self._last), 3)
        held["book_writes"] += self._calls
        held["bytes"] += self._bytes
        held["bytes_unknown"] += self._unknown
        self._last, self._calls, self._bytes, self._unknown = now, 0, 0, 0

    def kept(self) -> dict:
        """Intention: the jobs as plain data, for the save's line."""
        return {job: dict(held) for job, held in self.jobs.items()}
