# WARP3/warp2/store/tests/test_a_verdict_is_written_under_one_hold_of_the_lane.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_verdict_is_written_under_one_hold_of_the_lane.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,notes,note_contest}.py.
#  Description:
#    BUILD_LOG 2637. A judge's readings of a batch of notes are written under one hold of the lane, not one
#    hold a fact; what is written is the same as before.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be
#    built to do so."
# ============================================================================
"""A verdict's readings are written under one hold of the lane."""
from __future__ import annotations

from warp2.store import note_contest, notes
from warp2.store import store as store_file
from warp2.store.store import Store


def test_the_readings_of_a_verdict_take_the_lane_once(tmp_path, monkeypatch):
    """Intention: three notes read by one judge - the lane is taken once for all of it, and every reading is kept."""
    store = Store(tmp_path / "store", run="hold", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("finding:one", "has", attr="summary", value="the reader drops the last byte")
        batch = []
        for who in ("a", "b", "c"):
            notes.write(store, "finding:one", who, says=f"what {who} says")
            one = notes.name_for("finding:one", who)
            batch.append((one, who, f"SAYS: what {who} says"))
        takes = []
        real = store_file._BatchHold.take
        monkeypatch.setattr(store_file._BatchHold, "take", lambda self: takes.append(1) or real(self))
        kept = note_contest.keep_verdict(store, batch, {"by": {"judge": 0.8}, "wrong_by": {"judge": [2]},
                                                         "tags": {"judge": ["exact"]}, "why": {"judge": "clear"}})
        assert kept == 3 and len(takes) == 1, "the lane was taken more than once for one verdict"
        assert note_contest.readings(store, batch[0][0]) == {"judge": 800.0}
        assert note_contest.readings(store, batch[1][0]) == {"judge": 200.0}, "called wrong: one less its score"
    finally:
        store.close()
