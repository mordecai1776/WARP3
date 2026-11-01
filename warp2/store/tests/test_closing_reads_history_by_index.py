# WARP2/warp2/store/tests/test_closing_reads_history_by_index.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_closing_reads_history_by_index.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/store/store.py (Store._stood, the query closing runs per
#              repeat tag), warp2/store/schema.py (fact_history_key).
#  Description:
#    Closing a store writes one `repeated` tag per fact, and each tag looks up
#    the newest row of its fact by key, ended rows included. On 2026-10-30 the
#    live runner sat over an hour in that close, scanning the whole fact
#    history once per tag (BUILD_LOG 946, 947). This checks the lookup is
#    served by an index, never a full scan, and still returns the newest row.
#  User intention (Andrew, 2026-10-16): get everything in working order; the
#    warp must not stall.
# ============================================================================
"""The newest-row-by-key lookup used while closing is indexed."""
from __future__ import annotations

from warp2.store.store import Store

STOOD = ("SELECT subject, relation, object, attr, value FROM fact "
         "WHERE key = ? ORDER BY id DESC LIMIT 1")


def _store(tmp_path):
    """Intention: a fresh store in a scratch folder, as the tests elsewhere make one."""
    return Store(tmp_path / "state", run="r1", stamp={"code": "abc", "clauses": "gate-v1"})


def test_the_closing_lookup_is_served_by_an_index_not_a_scan(tmp_path):
    """Intention: the query plan names fact_history_key and has no SCAN of fact."""
    store = _store(tmp_path)
    plan = " | ".join(str(row[-1]) for row in
                      store.view.db.execute("EXPLAIN QUERY PLAN " + STOOD, ("k",)).fetchall())
    store.close()
    assert "fact_history_key" in plan, plan
    assert "SCAN fact" not in plan, plan


def test_the_closing_lookup_still_finds_the_newest_ended_row(tmp_path):
    """Intention: the index changes speed only; an ended fact's newest version is what is read."""
    store = _store(tmp_path)
    key = store.assert_fact("a", "has", attr="status", value="one")
    store.assert_fact("a", "has", attr="status", value="two")
    for n in range(50):
        store.assert_fact(f"other{n}", "has", attr="status", value="x")
    stood = store._stood(store.current(subject="a", attr="status")[0]["key"])
    store.close()
    assert stood is not None and stood["value"] == "two"
    assert key
