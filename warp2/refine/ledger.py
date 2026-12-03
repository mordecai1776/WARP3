# WARP3/warp2/refine/ledger.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/ledger.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : stdlib json, math, pathlib.
#  Description:
#    The refinery refining itself. Every run is written down with the settings
#    it used and what it gained over a random block of the same size; the next
#    run's settings are chosen from that record — the best so far, with room to
#    try the ones tried least (the upper-confidence rule, UCB1).
#  User intention (Andrew, 2026-09-23): "from that figure out a way to refine
#    that process itself or build that in".
# ============================================================================
from __future__ import annotations

import json
import math
from pathlib import Path

# Intention: THE REFINERY'S OWN CHOICES — how coarse the groups are (around
# √n), how many words the learner reads at a time, and how sure a verdict
# must be. Each is a small set around the reasoned default, and the record
# picks among them.
SETTINGS = [{"offset": offset, "order": order, "z": z}
            for offset in (-1, 0, 1) for order in (1, 2, 3) for z in (1.64, 1.96)]
DEFAULT = {"offset": 0, "order": 2, "z": 1.96}


class Ledger:
    """Every run, and the settings the next one should use."""

    def __init__(self, state_dir) -> None:
        """Intention: keep the path of the run ledger file."""
        self.path = Path(state_dir) / "refine" / "ledger.jsonl"

    def runs(self) -> list:
        """Intention: every run written so far; [] before the first."""
        try:
            return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError):
            return []

    def write(self, run: dict) -> None:
        """Intention: one run appended; the record is never rewritten."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(run, sort_keys=True) + "\n")

    def choose(self, kind: str = "") -> dict:
        """The settings for the next run of this kind of data: untried first, then the best by gain with its uncertainty added.

        Intention: KIND BY KIND — the warp's own work and a hub dataset are
        different data, and what refines one best need not refine the other,
        so each learns from its own runs.

        Intention: UCB1 — mean gain + √(2 ln N / n). A setting that did well is
        used again; one tried rarely still gets its turns, less as the record
        grows. Nothing is ever ruled out.
        """
        record = [run for run in self.runs() if not kind or run.get("kind", "") == kind]
        if not record:
            return dict(DEFAULT)
        tally: dict = {}
        for run in record:
            key = json.dumps(run.get("settings", {}), sort_keys=True)
            tally.setdefault(key, []).append(float(run.get("gain", 0.0)))
        for setting in [DEFAULT] + SETTINGS:
            if json.dumps(setting, sort_keys=True) not in tally:
                return dict(setting)
        total = sum(len(v) for v in tally.values())
        spread = max(1e-9, max(abs(g) for v in tally.values() for g in v))

        def bound(key):
            """Intention: a setting's mean gain (scaled) plus its uncertainty, so less-tried settings
            still get picked.
            """
            gains = tally[key]
            return sum(gains) / len(gains) / spread + math.sqrt(2 * math.log(total) / len(gains))
        return json.loads(max(tally, key=bound))
