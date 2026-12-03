# WARP3/warp2/webs/tests/test_a_catch_up_asks_which_edges_stand_at_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_catch_up_asks_which_edges_stand_at_once.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/store/store.py (live_keys, has_key), warp2/store/small_kg/kg.py,
#              warp2/store/overgraph.py (ahead, carry), warp2/webs/eat_old.py.
#  Description:
#    The old webs' catch-up asks the KG once per batch which tag edges already
#    stand, instead of once per edge; the answer is the same as asking one at a
#    time, and the facts written are the same.
#  User intention (Andrew, 2026-10-16): Claude may change the code on its own
#    to get everything in working order. Measured 2026-11-24: assemble_webs
#    3,972 s, of which 2,238 s was 6,423 single edge checks (BUILD_LOG 2227).
# ============================================================================
from __future__ import annotations


def _store(tmp_path):
    """Intention: a real store, as the warp holds it."""
    from warp2.store.store import Store, store_home
    return Store(store_home(tmp_path / "state"), run="edges")


def test_live_keys_answers_as_has_key_does_for_each(tmp_path):
    """Intention: the batched question gives, key by key, what has_key(live=True) gives."""
    from warp2.store.schema import fact_key
    store = _store(tmp_path)
    store.assert_fact("tag:a", "derives", "thing:1")
    store.assert_fact("tag:a", "derives", "thing:2")
    keys = {fact_key("tag:a", "derives", f"thing:{n}", None, None) for n in (1, 2, 3)}
    assert store.live_keys(keys) == {k for k in keys if store.has_key(k, live=True)}
    assert len(store.live_keys(keys)) == 2
    store.close()


def test_carries_after_ahead_ask_nothing_more_and_write_the_same(tmp_path, monkeypatch):
    """Intention: once ahead() has asked, a carry of a standing edge asks the KG nothing and writes nothing, and a
    new edge is still stated. Fails on the old code: the overgraph had no ahead()."""
    from warp2.store.overgraph import Overgraph
    store = _store(tmp_path)
    Overgraph(store).carry("thing:1", "old_web", "alpha")
    held = store.facts_held()
    fresh = Overgraph(store)
    learned = fresh.ahead([("thing:1", "old_web", "alpha"), ("thing:2", "old_web", "alpha")])
    assert learned >= 1
    asked = []
    has_key = store.has_key
    monkeypatch.setattr(store, "has_key", lambda key, live=False: asked.append(key) or has_key(key, live=live))
    fresh.carry("thing:1", "old_web", "alpha")
    assert asked == [] and store.facts_held() == held
    fresh.carry("thing:2", "old_web", "alpha")
    assert len(asked) == 1 and store.facts_held() > held
    store.close()


def test_a_catch_up_says_what_the_ahead_question_took(tmp_path):
    """Intention: the catch-up's answer carries the batched question's seconds as "ahead", inside "tags"."""
    from warp2.store.overgraph import Overgraph
    from warp2.webs import eat_old
    store = _store(tmp_path)
    store.assert_fact("warp2/x.py", "has", attr="level", value="2")
    store.assert_fact("problem:slow", "has", attr="note", value="it was slow")
    overgraph = Overgraph(store)
    state = tmp_path / "state"
    eat_old.snapshot(store, state, say=lambda _t: None)
    eat_old.eat(store, overgraph, state, say=lambda _t: None)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    spent = eat_old.catch_up(store, overgraph, state, say=lambda _t: None)["take"]
    assert spent["ahead"] >= 0 and spent["tags"] >= spent["ahead"]
    store.close()
