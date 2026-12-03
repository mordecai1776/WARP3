# WARP3/warp2/store/tests/test_a_term_s_things_stop_past_most.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_term_s_things_stop_past_most.py
#  Used by   : pytest.
#  Uses      : warp2/store/overgraph.py (things_of most=), warp2/store/store.py (ends),
#              warp2/store/small_kg/kg.py (ends).
#  Description:
#    A term's things read with `most`: the same list as the whole walk when it covers no more than `most`, and more
#    than `most` (so a caller dropping it drops it the same) when it covers more - without building every row.
#  User intention (Andrew, 2026-11-22): "is there more we could improve".
# ============================================================================
from __future__ import annotations

from warp2.store.overgraph import Overgraph
from warp2.store.store import Store


def test_things_of_with_most_matches_and_stops(tmp_path):
    store = Store(tmp_path / "state", run="terms", view_path=tmp_path / "view.sqlite3")
    overgraph = Overgraph(store)
    for n in range(12):
        overgraph.carry(f"thing:{n}", "colour", "blue" if n < 3 else "red")
    for value in ("blue", "red"):
        from warp2.store.overgraph import tag_id
        term = tag_id("colour", value)
        whole = overgraph.things_of(term)
        assert overgraph.things_of(term, most=len(whole)) == whole
        assert overgraph.things_of(term, most=100) == whole
        cut = overgraph.things_of(term, most=2)
        assert len(cut) == 3 and set(cut) <= set(whole)
    store.close()
