# WARP3/warp2/store/tests/test_kg_batch_write.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_kg_batch_write.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/store.py (Store.batch, writing_many),
#              warp2/record/journal.py (sync_later, sync_now),
#              warp2/store/index.py (index writes in one batch).
#  Description:
#    That many KG writes in one batch give the same facts and the same
#    verified lane as writing them one by one, while the disk is synced once
#    per hold instead of once per fact; that a batch lets the lane go between
#    whole writes after its share of time, so another writer gets in; and
#    that indexing the tree writes in one batch.
#  User intention (Andrew, 2026-10-16 standing grant: get everything in
#    working order). Measured 2026-10-26: ~140 ms per KG fact (lock, tail
#    re-read, disk sync each), 429,074 web joins = 17 hours; index_tree
#    300-1,360 s a pass (BUILD_LOG 701, 703).
# ============================================================================
from __future__ import annotations

import threading

from warp2.record import journal
from warp2.store.index import Indexer
from warp2.store.store import Store, writing_many

FACTS = [(f"thing:{n}", "contains", f"part:{n % 7}") for n in range(60)]


def _live(store):
    """Intention: the live facts as plain tuples, order-free."""
    return sorted((f["subject"], f["relation"], f["object"], f["attr"], f["value"])
                  for f in store.current())


def _count_syncs(monkeypatch):
    """Intention: count the lane's disk syncs."""
    seen = {"n": 0}
    real = journal.os.fsync

    def counted(fd):
        seen["n"] += 1
        return real(fd)
    monkeypatch.setattr(journal.os, "fsync", counted)
    return seen


def test_a_batch_writes_the_same_facts_as_one_by_one(tmp_path):
    """Intention: a batch changes the cost, never what is written."""
    one = Store(tmp_path / "one")
    for subject, relation, obj in FACTS:
        one.assert_fact(subject, relation, obj)
    one.assert_fact("thing:1", "has", attr="status", value="a")
    one.assert_fact("thing:1", "has", attr="status", value="b")
    many = Store(tmp_path / "many")
    with many.batch():
        for subject, relation, obj in FACTS:
            many.assert_fact(subject, relation, obj)
        many.assert_fact("thing:1", "has", attr="status", value="a")
        many.assert_fact("thing:1", "has", attr="status", value="b")
    assert _live(one) == _live(many)
    assert many.verify().get("ok", True)
    # Intention: the view still matches the lane when a new store opens it.
    again = Store(tmp_path / "many")
    assert _live(again) == _live(many)


def test_a_batch_syncs_the_disk_once_per_hold(tmp_path, monkeypatch):
    """Intention: one by one, every fact syncs the disk; in a batch, the hold does."""
    store = Store(tmp_path / "s")
    syncs = _count_syncs(monkeypatch)
    for subject, relation, obj in FACTS[:20]:
        store.assert_fact(subject, relation, obj)
    assert syncs["n"] >= 20
    syncs["n"] = 0
    with store.batch(seconds=1000):
        for subject, relation, obj in FACTS[20:]:
            store.assert_fact(subject, relation, obj)
    assert syncs["n"] <= 2
    assert store.lane.sync_later is False
    assert len(_live(store)) == len(FACTS)


def test_a_batch_lets_the_lane_go_between_whole_writes(tmp_path):
    """Intention: with no time share left, every whole write lets the lane go, so another writer gets in."""
    store = Store(tmp_path / "s")
    other_done = threading.Event()

    def other_writer():
        """Intention: a second writer on the same lane, its own door, as another process would be."""
        other = Store(tmp_path / "s")
        other.assert_fact("other:thread", "contains", "part:x")
        other.close()
        other_done.set()

    with store.batch(seconds=0):
        hold = store._hold_here()
        store.assert_fact("thing:a", "contains", "part:a")
        worker = threading.Thread(target=other_writer)
        worker.start()
        for subject, relation, obj in FACTS[:10]:
            store.assert_fact(subject, relation, obj)
            if other_done.is_set():
                break
        worker.join(timeout=30)
        assert other_done.is_set()
        assert hold.holds > 1
    assert ("other:thread", "contains", "part:x", None, None) in _live(Store(tmp_path / "s"))
    assert len(_live(Store(tmp_path / "s"))) >= 2


def test_a_batch_inside_a_batch_is_the_same_batch(tmp_path):
    """Intention: nesting does not take the lane twice or end the outer hold early."""
    store = Store(tmp_path / "s")
    with store.batch(seconds=1000):
        outer = store._hold_here()
        with writing_many(store):
            assert store._hold_here() is outer
            store.assert_fact("thing:n", "contains", "part:n")
        assert store._hold_here() is outer
    assert store._hold_here() is None


def test_writing_many_on_a_stand_in_store_is_a_plain_block():
    """Intention: a test's stand-in store with no batch still works."""
    class Plain:
        pass
    plain = Plain()
    with writing_many(plain) as same:
        assert same is plain


def test_indexing_the_tree_writes_in_one_batch(tmp_path, monkeypatch):
    """Intention: a pass of the index syncs the disk per hold, not per fact."""
    tree = tmp_path / "tree"
    (tree / "pkg").mkdir(parents=True)
    for n in range(8):
        (tree / "pkg" / f"m{n}.py").write_text(
            f"import os\n\ndef f{n}():\n    return os.sep\n\nclass C{n}:\n    def g(self):\n        return f{n}()\n",
            encoding="utf-8")
    store = Store(tmp_path / "s")
    syncs = _count_syncs(monkeypatch)
    report = Indexer(store, tree).index()
    assert report["stated"] >= 30
    assert syncs["n"] <= 3
