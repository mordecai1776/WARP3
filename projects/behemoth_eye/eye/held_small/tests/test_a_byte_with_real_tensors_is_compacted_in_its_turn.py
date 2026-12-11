# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_byte_with_real_tensors_is_compacted_in_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_byte_with_real_tensors_is_compacted_in_its_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/upkeep.py (Measures, Compacting, SPEED_FROM).
#  Description:
#    The Eye's book measured its copying speed as 1.1 MB in 33 s, because many compactions of near-empty bytes each
#    cost seconds whatever they copied; so a byte with 19 MB of tensors looked like ten minutes and was never
#    compacted, and 55 GB of room stayed on C:. What a compaction costs whatever it copies and the copying speed are
#    now measured apart, so the byte is judged to fit in a turn it does fit in.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before"; 18:28: "then fix it"). BUILD_LOG 2866.
# ============================================================================
"""A byte with real tensors is judged by what compacting costs and by the copying speed, measured apart."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small import upkeep
from behemoth_eye.eye.held_small.upkeep import Compacting, Measures


def _measured_like_the_eye(home: Path, large: bool = True) -> Measures:
    """Intention: the Eye's book as measured on 2026-12-10 - 30 near-empty compactions, 1.1 MB in 33 s - and, when
    asked, one compaction that copied 600 MB in 6 s."""
    measures = Measures(home)
    for _ in range(30):
        measures.copied(36_000, 80_000_000, 1.1)
    if large:
        measures.copied(600 * 1024 * 1024, 900_000_000, 6.0)
    return measures


# Intention: a 19 mb byte fits in a two minute turn.
def test_a_19_mb_byte_fits_in_a_two_minute_turn(tmp_path, monkeypatch):
    measures = _measured_like_the_eye(tmp_path, large=False)       # exactly the Eye's measures today
    monkeypatch.setattr(upkeep, "by_worth", lambda book: [("0f", 1_425_000_000, 19_000_000)])
    assert Compacting(None, measures, print).next(120.0) == ("0f", 1_425_000_000, 19_000_000)


# Intention: a large byte is timed by the speed and a too short turn waits.
def test_a_large_byte_is_timed_by_the_speed_and_a_too_short_turn_waits(tmp_path, monkeypatch):
    measures = _measured_like_the_eye(tmp_path)
    seconds = measures.compact_seconds(1_200 * 1024 * 1024)
    assert 1.1 < seconds < 15.0                      # about 1.1 s whatever it copies, plus 12 s at 100 MB a second
    monkeypatch.setattr(upkeep, "by_worth", lambda book: [("ad", 860_000_000, 1_200 * 1024 * 1024)])
    assert Compacting(None, measures, print).next(5.0) is None
    assert Compacting(None, measures, print).next(60.0) is not None


# Intention: nothing measured yet is tried and the measures are kept.
def test_nothing_measured_yet_is_tried_and_the_measures_are_kept(tmp_path):
    measures = Measures(tmp_path)
    assert measures.compact_seconds(10) is None
    measures.copied(10, 0, 2.0)
    assert measures.compact_seconds(10) == 2.0 and measures.compact_seconds(upkeep.SPEED_FROM) is None
    measures.write()
    again = Measures(tmp_path)
    assert again.kept["copied"]["goes"] == {"count": 1, "seconds": 2.0}
