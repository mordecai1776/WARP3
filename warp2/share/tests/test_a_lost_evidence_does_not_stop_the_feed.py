# WARP3/warp2/share/tests/test_a_lost_evidence_does_not_stop_the_feed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/tests/test_a_lost_evidence_does_not_stop_the_feed.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/share/feed.py (FeedWriter), warp2/share/home.py (ShareHome),
#              warp2/share/sides_view.py (ShareSides), warp2/graph_play/sides.py (PUBLIC).
#  Description:
#    On 2026-11-04 21:46 UTC share_public_kg stopped with KeyError: one public
#    fact's evidence blob was no longer stored. The writer's mark does not move
#    on an error, so every later turn met the same fact and stopped again: the
#    feed was stuck for good. A fact whose evidence is gone is now left out of
#    the feed (its full value cannot be sent, and a preview would key wrong
#    elsewhere), counted as "lost_evidence", and the feed goes on past it.
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg".
# ============================================================================
from __future__ import annotations

from warp2.graph_play.sides import PUBLIC
from warp2.share.feed import FeedWriter
from warp2.share.home import ShareHome
from warp2.share.sides_view import ShareSides


class _Lane:
    """Intention: the least store the writer reads — a lane of two public facts, the first one's evidence lost."""

    def __init__(self) -> None:
        """Intention: two stated facts; the first carries evidence that is no longer kept."""
        self.rows = [
            {"seq": 1, "fact": "assert", "row": {"key": "k1", "subject": "concept:cat", "relation": "has",
                                                  "attr": "story", "value": "preview", "evidence": "gone"}},
            {"seq": 2, "fact": "assert", "row": {"key": "k2", "subject": "concept:cat", "relation": "has",
                                                  "attr": "legs", "value": 4}},
        ]

    def _facts_after(self, mark):
        """Intention: the lane after the mark."""
        return [row for row in self.rows if row["seq"] > mark]

    def payload(self, row):
        """Intention: as the real store does when the blob is gone."""
        raise KeyError(row["evidence"])

    def _stood(self, key):
        """Intention: no ended facts in this lane."""
        return None


def test_a_fact_whose_evidence_is_gone_is_left_out_and_the_feed_moves_on(tmp_path):
    """Intention: the turn ends ok, the good fact is written, the lost one is counted, and the mark is past both."""
    state = tmp_path / "state"
    home = ShareHome(tmp_path / "WARP3", state, machine="a", share_dir=tmp_path / "share")
    sides = ShareSides({"concept:cat": PUBLIC})
    wrote = FeedWriter(_Lane(), home, sides=sides).write(3600.0)
    assert wrote["written"] == 1
    assert wrote["lost_evidence"] == 1
    assert wrote["to_seq"] == 2
    assert int(home.marks()["written_seq"]) == 2
    again = FeedWriter(_Lane(), home, sides=sides).write(3600.0)
    assert again["read"] == 0
