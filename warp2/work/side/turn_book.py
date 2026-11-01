# WARP2/warp2/work/side/turn_book.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/turn_book.py
#  Used by   : warp2/work/side/turns.py (SideTurns — which side step goes next).
#  Uses      : warp2/util.py (atomic write); stdlib json, time.
#  Description:
#    When each side step last had its turn, kept on disk. The next turn goes
#    to the due step that has waited longest; a step that has never run has
#    waited longest of all.
#  User intention (Andrew):
#    2026-09-24: "are all of the systems working, and is anything left out."
#    Four side steps (weigh_the_gate, break_down_parts, refine_datasets,
#    tend_the_fleet) had never run once: the turn order started again from the
#    first step every time the warp restarted, and it restarts on every code
#    change, so the steps at the end of the list never got a turn.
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

    def _read(self) -> dict:
        """Intention: what earlier sittings wrote; nothing yet is an empty book."""
        if self.path is None or not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(k): float(v) for k, v in data.items()} if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def waited(self, verb: str, now: float | None = None) -> float:
        """Seconds since this step last had its turn; never run is forever."""
        at = self._at.get(str(verb))
        if at is None:
            return float("inf")
        return max(0.0, (time.time() if now is None else float(now)) - at)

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
