# WARP3/warp2/work/side/tests/test_depth_split_recounts_from_the_file_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_split_recounts_from_the_file_alone.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/fresh_pile.py (FreshPile, DepthSplit).
#  Description:
#    BUILD_LOG 3051 (Muse 3957). The deep/shallow counts on a shown drawing must be re-countable from
#    fresh_looks.jsonl alone: the rule is named on the face, and middle_m is the exact middle used (the old code
#    showed it rounded to 3 places, so a room between the shown and the used middle could be re-counted wrong).
#  User intention (Andrew, 2026-11-22): nothing is thrown away.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def _recount(path: Path, middle: float) -> tuple:
    """Intention: a reader's own count from the file and the shown middle, using only the named rule."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    known = [r for r in rows if r.get("read") and r.get("true_mean_m") is not None]
    deep = [r for r in known if r["true_mean_m"] > middle]
    return len(deep), len(known) - len(deep)


def test_the_split_recounts_exactly_from_the_file(tmp_path):
    """Intention: two rooms 1.001 and 1.002 m deep: the middle is 1.0015, one deep, one shallow - and a reader
    using the shown middle_m and the file alone gets the same counts."""
    from warp2.work.side.fresh_pile import FreshPile
    pile = FreshPile(tmp_path)
    pile.added({"frame": "a frame 0", "read": True, "signed_m": -0.1, "true_mean_m": 1.001}, 1)
    split = pile.added({"frame": "b frame 0", "read": True, "signed_m": 0.1, "true_mean_m": 1.002}, 2)["by_depth"]
    assert split["deep_rooms"] == 1 and split["shallow_rooms"] == 1
    assert _recount(pile.path, split["middle_m"]) == (split["deep_rooms"], split["shallow_rooms"])


def test_the_split_names_its_rule():
    """Intention: the counting rule is on the face, not only in code."""
    from warp2.work.side.fresh_pile import DepthSplit
    said = DepthSplit.of([{"read": True, "true_mean_m": 2.0, "signed_m": 0.0}])
    assert "at or below" in said["middle_rule"] and "signed_m 0" in said["middle_rule"]
