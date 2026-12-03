# WARP3/warp2/webs/tests/test_a_catch_up_names_its_slow_part.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_catch_up_names_its_slow_part.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/webs/eat_old.py, warp2/store/store.py, warp2/store/overgraph.py.
#  Description:
#    A catch-up of the old webs puts the seconds of each of its parts on its
#    answer (so the receipt names the slow one), and says how far its
#    taking-in has got while it runs.
#  User intention (Andrew, 2026-10-16): Claude may change the code on its own
#    to get everything in working order; the catch-up held the whole loop
#    2000 to 9900 s a turn with no word of which part (BUILD_LOG 2148).
# ============================================================================
from __future__ import annotations


def _world(tmp_path):
    """Intention: a real store with things in old webs, eaten once."""
    from warp2.store.overgraph import Overgraph
    from warp2.store.store import Store, store_home
    from warp2.webs import eat_old
    store = Store(store_home(tmp_path / "state"), run="catch")
    store.assert_fact("warp2/x.py", "has", attr="level", value="2")
    store.assert_fact("warp2/x.py", "contains", "warp2/x.py::run")
    store.assert_fact("problem:slow", "has", attr="note", value="it was slow")
    overgraph = Overgraph(store)
    state = tmp_path / "state"
    eat_old.snapshot(store, state, say=lambda _t: None)
    eat_old.eat(store, overgraph, state, say=lambda _t: None)
    return store, overgraph, state


def test_a_catch_up_puts_each_part_s_seconds_on_its_answer(tmp_path):
    """Intention: the parts that always run are named, each with its seconds."""
    from warp2.webs import eat_old
    store, overgraph, state = _world(tmp_path)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    said = eat_old.catch_up(store, overgraph, state, say=lambda _t: None)
    seconds = said["seconds"]
    for part in ("distribution", "same_names", "pairs", "take", "write"):
        assert part in seconds and seconds[part] >= 0
    store.close()


def test_a_long_taking_in_says_how_far_it_has_got(tmp_path, monkeypatch):
    """Intention: with a minute between things, each thing is said as taken in."""
    from warp2.webs import eat_old
    store, overgraph, state = _world(tmp_path)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    store.assert_fact("incident:later", "has", attr="note", value="came later")
    clock = iter(range(0, 10_000_000, 61))
    monkeypatch.setattr(eat_old.time, "time", lambda: float(next(clock)))
    lines = []
    eat_old.catch_up(store, overgraph, state, say=lines.append)
    assert any("catch-up:" in line and "things taken in" in line for line in lines)
    store.close()


def test_the_tags_a_catch_up_carries_are_written_under_one_hold(tmp_path, monkeypatch):
    """Intention (2026-11-22, measured: "take" 3,233 s for 8,511 things): every tag the overgraph carries in a
    catch-up is written while the store's batch is held - not each with its own lock, tail read and disk sync."""
    from warp2.webs import eat_old
    store, overgraph, state = _world(tmp_path)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    held = []
    carry = overgraph.carry

    def carry_and_look(subject, attr, value):
        held.append(store._hold_here() is not None)
        return carry(subject, attr, value)

    monkeypatch.setattr(overgraph, "carry", carry_and_look)
    eat_old.catch_up(store, overgraph, state, say=lambda _t: None)
    assert held and all(held)
    store.close()


def test_a_catch_up_says_what_its_taking_in_was_spent_on(tmp_path):
    """Intention (Claude, 2026-11-23, measured: "take" 1,655-3,044 s a turn): the answer splits "take" into the
    overgraph's tags and the member rows, with how many (thing, web) pairs were carried, so the slow half is
    known. Fails on the old code: its answer had no "take"."""
    from warp2.webs import eat_old
    store, overgraph, state = _world(tmp_path)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    said = eat_old.catch_up(store, overgraph, state, say=lambda _t: None)
    spent = said["take"]
    assert spent["tags"] >= 0 and spent["rows"] >= 0
    assert spent["pairs"] >= 1
    store.close()
