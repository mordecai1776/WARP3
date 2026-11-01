# WARP2/warp2/work/usefulness.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/usefulness.py
#  Used by   : warp2/work/loop.py (Loop.pass_once — the sweeps that follow a
#              re-read of the tree run as often as they find something).
#  Uses      : stdlib json, pathlib.
#  Description:
#    How useful each sweep has been, and whether it is its turn. A sweep that
#    finds something every time runs every time; one that finds something one
#    time in twenty runs about one pass in twenty; the moment it finds
#    something it runs again the next pass. Something it must not miss —
#    the tree changing — makes it run whatever its record says.
#  User intention (Andrew, 2026-09-23): "it only calls things when needed";
#    "nothing is done in chunks. Everything is done at a gradient". Measured
#    that day over two days of runs: join, adopt, retire, discover skills,
#    compose recipes, skill bible and project runs each ran 92 times and found
#    nothing 79-90 times, about 17 seconds a pass between them.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

KEPT = "usefulness.json"


class Usefulness:
    """Each sweep's record — runs, finds, and the turn it has built up."""

    def __init__(self, state_dir) -> None:
        """Intention: load the sweeps' kept record from the state folder; empty when missing or unreadable."""
        self.path = Path(state_dir) / "work" / KEPT
        try:
            self.record = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.record = {}

    def _of(self, verb: str) -> dict:
        """Intention: one sweep's record, made when it is first asked about."""
        return self.record.setdefault(str(verb), {"runs": 0, "found": 0, "turn": 1.0})

    def rate(self, verb: str) -> float:
        """How often it finds something: (finds + 1) / (runs + 2), never 0 and never 1 until it has earned it.

        Intention: THE RULE OF SUCCESSION — with no record a sweep is even
        odds, and every run moves it by the record's own count.
        """
        mine = self._of(verb)
        return (mine["found"] + 1) / (mine["runs"] + 2)

    def due(self, verb: str, forced: bool = False) -> bool:
        """Whether it runs this pass. Its turn grows by its rate every pass; at 1 it runs.

        Intention: A GRADIENT, NOT A SWITCH. Nothing is ever turned off: a
        sweep that has found nothing for a long time still comes round, only
        less often, and one that just found something is back next pass.
        """
        mine = self._of(verb)
        mine["turn"] = float(mine.get("turn", 0.0)) + self.rate(verb)
        if forced or mine["turn"] >= 1.0:
            mine["turn"] = max(0.0, mine["turn"] - 1.0)
            return True
        self._save()
        return False

    def ran(self, verb: str, found: bool) -> None:
        """Intention: count the run; a find brings the sweep straight back next pass."""
        mine = self._of(verb)
        mine["runs"] += 1
        if found:
            mine["found"] += 1
            mine["turn"] = 1.0
        self._save()

    def _save(self) -> None:
        """Intention: kept across restarts; a failed write never stops a pass."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.record), encoding="utf-8")
        except OSError:
            pass
