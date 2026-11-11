# WARP2/warp2/share/tests/test_a_held_back_fact_is_named_and_sent_when_its_evidence_returns.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/share/tests/test_a_held_back_fact_is_named_and_sent_when_its_evidence_returns.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/share/feed.py (FeedWriter), warp2/share/held.py (HeldBack),
#              warp2/share/home.py (ShareHome), warp2/share/sides_view.py
#              (ShareSides), warp2/graph_play/sides.py (PUBLIC).
#  Description:
#    BUILD_LOG 1197 let the feed go past a public fact whose evidence blob was
#    gone, but only counted it: the mark moved on, so the fact was never tried
#    again and nothing named which fact it was. Now the fact is named on file
#    (seq, key, missing digest) and in the turn's receipt, and is sent whole on
#    a later turn once its blob is back. Fails on the 1197 code (no
#    "held_back" in the receipt, never sent); passes now.
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg".
# ============================================================================
from __future__ import annotations

from warp2.graph_play.sides import PUBLIC
from warp2.share.feed import FeedWriter
from warp2.share.held import HeldBack
from warp2.share.home import ShareHome
from warp2.share.sides_view import ShareSides


class _Lane:
    """Intention: the least store the writer reads — one public fact whose evidence blob can be lost and found."""

    def __init__(self) -> None:
        """Intention: one stated fact with evidence; the blob starts lost."""
        self.blob_here = False
        self.rows = [{"seq": 7, "fact": "assert", "row": {"key": "k7", "subject": "concept:cat", "relation": "has",
                                                           "attr": "story", "value": "preview", "evidence": "d7"}}]

    def _facts_after(self, mark):
        """Intention: the lane after the mark."""
        return [row for row in self.rows if row["seq"] > mark]

    def payload(self, row):
        """Intention: the full value when the blob is kept; KeyError, as the real store, when it is gone."""
        if not self.blob_here:
            raise KeyError(row["evidence"])
        return "the whole story"

    def _stood(self, key):
        """Intention: no ended facts in this lane."""
        return None


def test_a_held_back_fact_is_named_then_sent_once_its_evidence_is_back(tmp_path):
    """Intention: held and named on the first turn, sent whole on the turn after the blob returns, then not again."""
    home = ShareHome(tmp_path / "WARP2", tmp_path / "state", machine="a", share_dir=tmp_path / "share")
    sides = ShareSides({"concept:cat": PUBLIC})
    lane = _Lane()
    first = FeedWriter(lane, home, sides=sides).write(3600.0)
    assert first["written"] == 0 and first["lost_evidence"] == 1
    assert first["held_back"] == [{"seq": 7, "key": "k7", "evidence": "d7"}]
    assert [h["key"] for h in HeldBack(home).waiting()] == ["k7"]
    still = FeedWriter(lane, home, sides=sides).write(3600.0)
    assert still["written"] == 0 and still["held_back_sent"] == 0
    lane.blob_here = True
    back = FeedWriter(lane, home, sides=sides).write(3600.0)
    assert back["written"] == 1 and back["held_back_sent"] == 1
    assert HeldBack(home).waiting() == []
    after = FeedWriter(lane, home, sides=sides).write(3600.0)
    assert after["written"] == 0
