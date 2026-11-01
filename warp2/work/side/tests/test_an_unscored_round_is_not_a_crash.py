# WARP2/warp2/work/side/tests/test_an_unscored_round_is_not_a_crash.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_an_unscored_round_is_not_a_crash.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/asked.py (reader_percent).
#  Description:
#    A picture round no reader scored reads as "not scored", never as a crash
#    and never as 0%.
#  User intention (Andrew, 2026-10-16): "get everything to a working state."
#    The picture turn ended three times on float(None).
# ============================================================================
from __future__ import annotations

from warp2.work.side.asked import reader_percent


def test_a_round_no_reader_scored_has_no_percent():
    """Intention: the fix — {"minimum": None} used to raise TypeError and end the turn."""
    assert reader_percent({"minimum": None}) is None
    assert reader_percent({}) is None and reader_percent(None) is None


def test_a_scored_round_keeps_its_percent():
    """Intention: what worked before still works — 0.53 reads as 53, 0 as 0."""
    assert reader_percent({"minimum": 0.53}) == 53 and reader_percent({"minimum": 0}) == 0
