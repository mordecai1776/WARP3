# WARP3/warp2/work/tests/test_the_kg_catch_up_is_timed_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_kg_catch_up_is_timed_alone.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/sources.py (derive, _kg_catch_up),
#              warp2/work/tests/test_sources.py (_world).
#  Description:
#    BUILD_LOG 2785. derive_work brings the store's KG up to the record first,
#    on its own clock (report["seconds"]["kg_catch_up"]) with how many record
#    entries it read (report["kg_catch_up_entries"]), so a slow catch-up is no
#    longer counted as research_lift. A store with no KG is not timed.
#  User intention (Andrew, 2026-10-16): measure first, then fix by cost per
#    return. Measured 2026-12-07: research_lift 7-68 s a pass, the same read a
#    moment later 0.05-1.3 s.
# ============================================================================
"""Intention: the KG's catch-up is timed apart from research."""
import time

from warp2.work import sources
from warp2.work.tests.test_sources import _world


def test_a_slow_catch_up_is_named_not_counted_as_research(tmp_path, monkeypatch):
    """Intention: a catch-up that takes 0.2 s and reads 7 entries shows under kg_catch_up, and research_lift does
    not carry it."""
    store, layer, q = _world(tmp_path)
    kg = getattr(store, "kg", None)
    assert kg is not None and callable(getattr(kg, "catch_up", None))
    calls = []

    def slow():
        """Intention: the first catch-up of the pass is slow and reads 7 entries; later ones have nothing new."""
        calls.append(1)
        if len(calls) == 1:
            time.sleep(0.2)
            return 7
        return 0

    monkeypatch.setattr(kg, "catch_up", slow)
    report = sources.derive(store, q, overgraph=layer)
    assert report["seconds"]["kg_catch_up"] >= 0.2
    assert report["kg_catch_up_entries"] == 7
    assert report["seconds"]["research_lift"] < 0.2


def test_the_catch_up_comes_before_research(tmp_path, monkeypatch):
    """Intention: the catch-up is the first thing timed, so research_lift never pays it."""
    store, layer, q = _world(tmp_path)
    order = []
    real = store.kg.catch_up
    monkeypatch.setattr(store.kg, "catch_up", lambda: order.append("catch_up") or real())
    from warp2.work import research_lift
    real_lift = research_lift.lift
    monkeypatch.setattr(research_lift, "lift", lambda needs: order.append("lift") or real_lift(needs))
    sources.derive(store, q, overgraph=layer)
    assert order and order[0] == "catch_up"
    assert "lift" in order and order.index("catch_up") < order.index("lift")


def test_a_store_without_a_kg_is_not_timed():
    """Intention: a stand-in store with no KG reads none and adds no clock."""
    seconds = {}

    def timed(name, ask):
        """Intention: the derive clock's shape."""
        seconds[name] = 0.0
        return ask()

    assert sources._kg_catch_up(object(), timed) == 0
    assert seconds == {}
