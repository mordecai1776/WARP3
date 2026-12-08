# WARP3/warp2/work/tests/test_the_offering_seconds_are_split.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_offering_seconds_are_split.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/sources.py, warp2/work/queue.py; the world helper
#              of warp2/work/tests/test_sources.py.
#  Description:
#    BUILD_LOG 2778. derive_work's offering is timed by its parts in
#    report["offering_seconds"]: open_now (the open items read once),
#    held_down (whether a set-down gap may be raised again), offer (the
#    queue's door), requested_by (who asked, carried onto the item) and
#    refused (an offer the queue turned down). The parts add up to no more
#    than the whole offering, and the whole stays in report["seconds"].
#  User intention (Andrew, 2026-10-16): measure first, then fix by cost per
#    return - live, the offering alone ran 1,149-1,783 s a pass.
# ============================================================================
"""Intention: derive_work's offering seconds are split into the parts that paid them."""
from warp2.work import queue as queue_mod
from warp2.work import sources
from warp2.work.tests.test_sources import _world

PARTS = {"open_now", "held_down", "offer", "requested_by", "refused"}


def test_the_offering_names_its_parts(tmp_path):
    """Intention: every part is there, each 0 or more, and together no more than the whole offering."""
    store, layer, q = _world(tmp_path)
    report = sources.derive(store, q, overgraph=layer)
    assert report["offered"] > 0
    split = report["offering_seconds"]
    assert set(split) == PARTS
    assert all(value >= 0 for value in split.values())
    assert sum(split.values()) <= report["seconds"]["offering"] + 0.01


def test_an_offer_taken_is_timed_as_an_offer(tmp_path, monkeypatch):
    """Intention: when the queue's door is slow, the time shows under `offer`, not lost in the whole."""
    import time
    store, layer, q = _world(tmp_path)
    real = q.offer

    def slow(*args, **kwargs):
        """Intention: a stand-in step that takes a little time, so its seconds can be seen."""
        time.sleep(0.05)
        return real(*args, **kwargs)

    monkeypatch.setattr(q, "offer", slow)
    report = sources.derive(store, q, overgraph=layer)
    assert report["offered"] >= 1
    assert report["offering_seconds"]["offer"] >= 0.05 * report["offered"] - 0.005


def test_a_refused_offer_is_timed_as_refused(tmp_path, monkeypatch):
    """Intention: an offer the queue turns down is counted under `refused`, so a slow refusal is seen."""
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 1)
    store, layer, q = _world(tmp_path, parts=6)
    report = sources.derive(store, q, overgraph=layer)
    assert report["refused"] >= 1
    assert report["offering_seconds"]["refused"] > 0
