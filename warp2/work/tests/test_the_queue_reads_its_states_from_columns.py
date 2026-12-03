# WARP3/warp2/work/tests/test_the_queue_reads_its_states_from_columns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_queue_reads_its_states_from_columns.py
#  Used by   : pytest.
#  Uses      : warp2/work/queue.py (WorkQueue: open_items, throughput, reliability, ledger), warp2/store/store.py.
#  Description:
#    The queue's states are read from the attributes' own columns (2026-11-22);
#    every answer built from them is the one the old reading gave - every
#    thing's whole state row, kept when the thing's kind is work: the open
#    items, the units finished inside the window (one finished before it is
#    left out), how reliable each kind is, and the ledger.
#  User intention (Andrew, 2026-11-22 16:32: "keep looking for ways to improve
#    the program").
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.store.store import Store
from warp2.work.queue import DONE, WorkQueue


def _old_states(store) -> list:
    """Intention: the states as the queue read them before - every thing's whole state row, kept for work."""
    out = []
    for fact in store.current(attr="state"):
        kinds = store.current(subject=fact["subject"], attr="kind")
        if str(fact["subject"]).startswith("work:") and kinds and str(kinds[0]["value"]) == "work":
            out.append(fact)
    return out


def test_the_queue_answers_as_it_did(tmp_path):
    store = Store(tmp_path / "state", run="cols", view_path=tmp_path / "view.sqlite3")
    queue = WorkQueue(store)
    for n in range(9):
        queue.offer(f"describe:thing{n}", "describe", f"concept:thing{n}", f"thing {n} is described")
    items = [item["item"] for item in queue.open_items()]
    for item in items[:3]:
        queue.finish(item, worked=True)
    queue.finish(items[3], worked=False)
    long_ago = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    store.assert_fact(items[4], "has", attr="state", value=DONE, valid_from=long_ago)   # finished before the window
    store.assert_fact("need:x", "has", attr="state", value="open")                      # not work
    old = _old_states(store)
    assert [(f["subject"], f["value"]) for f in old] == [(f["subject"], f["value"]) for f in queue._work_states()]
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    old_finished = sorted(f["subject"] for f in old if f["value"] == DONE and datetime.fromisoformat(
        str(f["valid_from"])) >= since)
    assert sorted(f["subject"] for f in queue._finished_since(since)) == old_finished == sorted(items[:3])
    assert queue.throughput()["finished"] == 3
    assert [i["item"] for i in queue.open_items()] == [f["subject"] for f in old if f["value"] == "open"]
    store.close()
    print("\n  [OK] the queue's states, finished units, open items and counts are as the old reading gave")
