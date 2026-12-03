# WARP3/warp2/webs/tests/test_a_catch_up_counts_standing_and_stated_edges.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_catch_up_counts_standing_and_stated_edges.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/store/store.py, warp2/store/overgraph.py (ahead, carry),
#              warp2/webs/eat_old.py (_take_batch).
#  Description:
#    The old webs' catch-up says, beside its seconds and pairs, how many tag
#    edges it asked about ("asked") and how many already stood ("standing"),
#    so its tags-per-pair rate is read beside the work it did.
#  User intention (Andrew, 2026-10-16): Claude may change the code on its own
#    to get everything in working order. Asked on the relay (Codex 591 via
#    Muse 2305): report the rate with standing/new counts, never as a matched
#    speedup (BUILD_LOG 2229).
# ============================================================================
from __future__ import annotations


def _store(tmp_path):
    """Intention: a real store, as the warp holds it."""
    from warp2.store.store import Store, store_home
    return Store(store_home(tmp_path / "state"), run="counts")


def _con(tmp_path):
    """Intention: a member table like the new webs' one."""
    import sqlite3
    con = sqlite3.connect(str(tmp_path / "webs.sqlite"))
    con.execute("CREATE TABLE member (web TEXT, subject TEXT, share REAL, PRIMARY KEY (web, subject))")
    return con


def test_a_first_batch_states_and_a_second_finds_them_standing(tmp_path):
    """Intention: the first batch asks about its tag edges and finds none standing; the same batch again, with a
    fresh overgraph, asks about the same edges and finds every one standing. Fails on the old code: no
    "asked"/"standing"."""
    from warp2.store.overgraph import Overgraph
    from warp2.webs import eat_old
    store = _store(tmp_path)
    con = _con(tmp_path)
    items = [("thing:1", {"alpha": 2}), ("thing:2", {"alpha": 1, "beta": 1})]
    first = {}
    eat_old._take_batch(con, Overgraph(store), items, set(), first)
    assert first["pairs"] == 3 and first["asked"] > 0 and first["standing"] == 0
    second = {}
    eat_old._take_batch(con, Overgraph(store), items, set(), second)
    assert second["pairs"] == 3 and second["asked"] == first["asked"] and second["standing"] == second["asked"]
    con.close()
    store.close()
