# WARP3/warp2/work/side/tests/test_fresh_looks_pile_up_and_are_counted.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_fresh_looks_pile_up_and_are_counted.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/fresh_pile.py (FreshPile); warp2/work/side/depth_lessons.py (source read).
#  Description:
#    BUILD_LOG 3049. Every fresh room is kept with its scene in an append-only file, the pile is counted with its
#    base, and a scene seen a second time is marked with its earlier gap (Muse 3953). The old code kept no pile.
#  User intention (Andrew, 2026-11-22): nothing is thrown away.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_each_fresh_look_is_kept_and_counted(tmp_path):
    """Intention: three turns, three lines, counts with their base, a repeat scene marked."""
    from warp2.work.side.fresh_pile import FreshPile
    pile = FreshPile(tmp_path)
    pile.added({"frame": "ai_4 frame 0000", "read": True, "gap_m": 0.5, "signed_m": -0.2, "spread_ratio": 0.4}, 10)
    pile.added({"frame": "ai_5 frame 0000", "read": False, "why": "no file"}, 20)
    said = pile.added({"frame": "ai_4 frame 0000", "read": True, "gap_m": 0.3, "signed_m": 0.1,
                       "spread_ratio": 1.2}, 30)
    lines = [json.loads(x) for x in (tmp_path / "fresh_looks.jsonl").read_text().splitlines()]
    assert [x["taught"] for x in lines] == [10, 20, 30]
    assert said["rooms_read"] == 2 and said["drawn_too_near"] == 1 and said["drawn_too_far"] == 1
    assert said["ratio_under_1"] == 1 and said["ratio_read"] == 2
    assert said["second_visit"] == {"scene": "ai_4", "visit": 2, "earlier_gaps_m": [0.5], "gap_m": 0.3}


def test_the_shown_drawing_carries_the_pile():
    """Intention: depth_lessons files every fresh look into the pile (the old code did not)."""
    text = (ROOT / "warp2" / "work" / "side" / "depth_lessons.py").read_text(encoding="utf-8")
    assert "FreshPile(" in text and 'measured["fresh_pile"]' in text
