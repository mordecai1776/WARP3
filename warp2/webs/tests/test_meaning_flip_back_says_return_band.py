# WARP3/warp2/webs/tests/test_meaning_flip_back_says_return_band.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_flip_back_says_return_band.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/meaning_webs.py.
#  Description:
#    The flip-back count says the band each returning row comes back in, so a
#    row back near the cut (a flip) is not mixed with a row back far above it
#    (a real change); joined near rows still held say the band they stand in.
#  User intention (Muse 3874, 2026-12-16, BUILD_LOG 3012): "back_near: left
#    near, back near. This is the flip count. back_far: left near, back far
#    above the cut. Real change, counted apart, not lost."
# ============================================================================
from __future__ import annotations

import sqlite3


def test_back_rows_and_still_joined_rows_are_split_by_band():
    """Intention: two near rows left; one comes back near, one far. Two near rows joined; one stays far."""
    from warp2.webs.meaning_webs import ChurnByCut, FlipBack
    con = sqlite3.connect(":memory:")
    churn = ChurnByCut(0.6)
    one = FlipBack(con, churn)
    one.add("w1", True, {"a": 1.0, "b": 0.62, "c": 0.61}, {"a": 1.0, "d": 0.61, "e": 0.59})
    one.save()
    two = FlipBack(con, churn)
    two.add_gone({"w1": {}})
    two.add("w1", True, {"a": 1.0, "d": 0.61, "e": 0.59}, {"a": 1.0, "b": 0.62, "c": 0.95, "e": 0.9})
    got = two.as_dict()
    assert got["back_this_turn"] == 2
    assert got["back_by_band"] == {"near": 1, "far": 1}
    assert got["left_again_this_turn"] == 1
    assert got["joined_still_by_band"] == {"far": 1}
