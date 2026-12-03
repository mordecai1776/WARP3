# WARP3/projects/behemoth_eye/eye/save_inside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/save_inside.py
#  Used by   : projects/behemoth_eye/eye/keeping.py (save - the Eye's own save),
#              projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all puts it on the save line);
#              projects/behemoth_eye/eye/tests/test_the_eye_save_times_its_inside.py.
#  Uses      : stdlib time.
#  Description:
#    The inside of the Eye's own save (what the save line calls "eye_pt"),
#    timed in its stages - the concept pairs, the master and activation
#    layers ("apart"), tidying leftover files, building the Eye's kept form,
#    keeping it in the book - with how many pairs and apart parts were
#    looked at, left lazy (not woken) and written. Measured on the real save
#    as it runs; nothing is built, counted or written twice for it.
#  User intention (Andrew, 2026-10-16): "get everything to a working state";
#    measure first. Codex 738 via Muse 2931: keep the changed-pair/apart
#    counts and the kept-construction/persistence intervals on the receipt,
#    so the next change aims at the measured cost, not payload size alone.
# ============================================================================
from __future__ import annotations

import time


class SaveInside:
    """Intention: the seconds of each stage of one Eye save, and its counts, gathered while the save runs."""

    def __init__(self) -> None:
        """Intention: the clock starts when the save starts; no stage and no count yet."""
        self._last = time.monotonic()
        self.seconds: dict = {}
        self.counts: dict = {}

    def mark(self, stage: str) -> None:
        """Intention: the time since the last mark is this stage's (added, if the stage is marked twice)."""
        now = time.monotonic()
        self.seconds[stage] = round(self.seconds.get(stage, 0.0) + (now - self._last), 3)
        self._last = now

    def count(self, name: str, by: int = 1) -> None:
        """Intention: one more (or `by` more) of a named thing this save looked at or wrote."""
        self.counts[name] = self.counts.get(name, 0) + int(by)

    def kept(self) -> dict:
        """Intention: the stages and counts as plain data, for the save's line."""
        return {"seconds": dict(self.seconds), "counts": dict(self.counts)}
