# WARP3/warp2/work/side/tests/test_fresh_pile_splits_deep_and_shallow.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_fresh_pile_splits_deep_and_shallow.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/fresh_pile.py (FreshPile, DepthSplit); warp2/work/side/depth_lessons.py (source read).
#  Description:
#    BUILD_LOG 3050. Deep rooms drawn too near and shallow rooms drawn too far add up to an even pile; the split
#    shows them apart, with the middle depth named, and each fresh room keeps its true mean depth (Muse 3955).
#    The old code kept no true depth and no split.
#  User intention (Andrew, 2026-11-22): nothing is thrown away.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_an_even_pile_is_split_by_depth(tmp_path):
    """Intention: two deep rooms too near, two shallow too far: even in total, plain in the split."""
    from warp2.work.side.fresh_pile import FreshPile
    pile = FreshPile(tmp_path)
    pile.added({"frame": "a frame 0", "read": False, "why": "none"}, 1)
    pile.added({"frame": "b frame 0", "read": True, "signed_m": -0.5, "true_mean_m": 6.0}, 2)
    pile.added({"frame": "c frame 0", "read": True, "signed_m": -0.4, "true_mean_m": 5.0}, 3)
    pile.added({"frame": "d frame 0", "read": True, "signed_m": 0.3, "true_mean_m": 2.0}, 4)
    said = pile.added({"frame": "e frame 0", "read": True, "signed_m": 0.2, "true_mean_m": 1.0}, 5)
    assert said["drawn_too_near"] == 2 and said["drawn_too_far"] == 2
    split = said["by_depth"]
    assert split["middle_m"] == 3.5 and split["deep_rooms"] == 2 and split["shallow_rooms"] == 2
    assert split["deep_too_near"] == 2 and split["deep_too_far"] == 0
    assert split["shallow_too_near"] == 0 and split["shallow_too_far"] == 2


def test_rooms_without_depth_are_counted_not_guessed(tmp_path):
    """Intention: a room filed before 3050 has no true depth; it is counted as such."""
    from warp2.work.side.fresh_pile import FreshPile
    said = FreshPile(tmp_path).added({"frame": "x frame 0", "read": True, "signed_m": 0.1}, 1)
    assert said["by_depth"]["rooms_without_depth"] == 1 and said["by_depth"]["middle_m"] is None


def test_the_fresh_room_keeps_its_true_mean_depth():
    """Intention: FreshHeldRoom files the room's true mean depth (the old code did not)."""
    text = (ROOT / "warp2" / "work" / "side" / "depth_lessons.py").read_text(encoding="utf-8")
    assert '"true_mean_m": round(float(exact.mean()), 3)' in text
