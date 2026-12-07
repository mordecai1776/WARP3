# WARP3/warp2/work/tests/test_finished_work_is_found_without_walking_every_work_name.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_finished_work_is_found_without_walking_every_work_name.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/queue.py (WorkQueue._finished_since, throughput), warp2/store/store.py.
#  Description:
#    The queue finds the work finished inside its window without asking the KG
#    for every name beginning "work:" (BUILD_LOG 2727), and the answer is the
#    same: finished work inside the window counts, work finished before it and
#    a DONE state on something that is not work do not.
#  User intention (Andrew, 2026-10-16 standing grant: fix what is slow, measure
#    first; 2026-11-22: "keep looking for ways to improve the program").
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.store.store import Store
from warp2.work.queue import DONE, WorkQueue


class _Watched:
    """Intention: the real store, with every facts() question it is asked written down."""

    def __init__(self, store) -> None:
        """Intention: hold the store and an empty list of questions."""
        self._store, self.asked = store, []

    def facts(self, *args, **where):
        """Intention: note the conditions, then ask the real store."""
        self.asked.append(dict(where))
        return self._store.facts(*args, **where)

    def __getattr__(self, name):
        """Intention: everything else goes straight to the real store."""
        return getattr(self._store, name)


# Intention: no question walks every work name and the answer holds.
def test_no_question_walks_every_work_name_and_the_answer_holds(tmp_path):
    store = Store(tmp_path / "state", run="fin", view_path=tmp_path / "view.sqlite3")
    queue = WorkQueue(store)
    for n in range(6):
        queue.offer(f"describe:thing{n}", "describe", f"concept:thing{n}", f"thing {n} is described")
    items = [item["item"] for item in queue.open_items()]
    for item in items[:3]:
        queue.finish(item, worked=True)
    long_ago = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    store.assert_fact(items[3], "has", attr="state", value=DONE, valid_from=long_ago)   # before the window
    store.assert_fact("need:x", "has", attr="state", value=DONE)                        # done, but not work
    watched = _Watched(store)
    queue.store = watched
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    assert sorted(f["subject"] for f in queue._finished_since(since)) == sorted(items[:3])
    assert queue.throughput()["finished"] == 3
    walked = [q for q in watched.asked if "subject_begins" in q]
    assert walked == [], f"a question still walks every work name: {walked}"
    store.close()
    print("\n  [OK] finished work is found without walking every work name, and the count is the same")
