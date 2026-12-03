# WARP3/warp2/store/tests/test_what_may_be_retired_and_what_never_may.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_what_may_be_retired_and_what_never_may.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/retiring.py, warp2/store/store.py, warp2/sweep/kg_sweep.py (take_out asks the gate),
#              warp2/store/bottom.py.
#  Description:
#    BUILD_LOG 2509. A user intention is never retired - not when it says nothing of its own, not when something
#    else says exactly the same, not when a model judges it wrong. Gathered data and research is retired only when
#    every statement it makes is also made by something else kept; one statement of its own keeps it, and so does
#    anything standing on it. A paper is gathered data even though it has no kind (it is known by its link). A
#    concept is not gathered data, so the slop sweep reaches it as it always did. And a refusal is written ON the
#    thing, so the reason is in the KG.
#  User intention (Andrew, 2026-12-01 21:08): "we need to make sure it can retire user intentions at all and can
#    only retire gathered data and research if it no longer tells something others do not."
# ============================================================================
"""What may be retired from the KG, what never may, and why."""
from __future__ import annotations

from warp2.store import bottom, retiring
from warp2.store.store import Store, store_home
from warp2.sweep.kg_sweep import take_out


def _store(tmp_path):
    """Intention: a store of its own for one test."""
    return Store(store_home(tmp_path / "state"))


def test_a_user_intention_is_never_retired_however_little_it_says(tmp_path):
    store = _store(tmp_path)
    try:
        for kind in bottom.INTENTIONS:
            want = f"{kind}:a thing Andrew asked for"
            store.assert_fact(want, "has", attr="kind", value=kind)
            # Intention: another thing says exactly the same, so it tells nothing others do not - and it is still
            # never retired, because that test is not the one that applies to it.
            store.assert_fact(f"other:{kind}", "has", attr="kind", value=kind)
            yes, why = retiring.may_retire(store, want)
            assert not yes and why == "a user intention is never retired"
            assert take_out(store, want, "judged wrong by the models") == 0
            assert store.current(subject=want, attr="kind")        # nothing was taken out
            said = store.current(subject=want, attr=retiring.REFUSED)
            assert said and "never retired" in str(said[0]["value"])   # the reason is in the KG
    finally:
        store.close()


def test_gathered_data_with_a_statement_of_its_own_is_kept(tmp_path):
    store = _store(tmp_path)
    try:
        found = "finding:the eye is faster on the second pass"
        store.assert_fact(found, "has", attr="kind", value="finding")
        store.assert_fact(found, "has", attr="says", value="the second pass took 36.6 minutes")
        assert retiring.is_gathered(store, found)
        name, value = retiring.only_it_says(store, found)
        assert name == "says" and value == "the second pass took 36.6 minutes"
        yes, why = retiring.may_retire(store, found)
        assert not yes and "still tells something others do not" in why and "says" in why
        assert "the second pass took" not in why      # the reason names the statement, not its words
        assert take_out(store, found, "judged wrong") == 0
    finally:
        store.close()


def test_gathered_data_that_tells_nothing_others_do_not_may_go(tmp_path):
    store = _store(tmp_path)
    try:
        one, two = "finding:said twice over", "finding:the other one"
        for thing in (one, two):
            store.assert_fact(thing, "has", attr="kind", value="finding")
            store.assert_fact(thing, "has", attr="says", value="exactly the same words")
        assert retiring.only_it_says(store, one) is None
        yes, why = retiring.may_retire(store, one)
        assert yes and why == "every statement it makes is also made by something else kept"
        assert take_out(store, one, "says nothing new") > 0
        assert not store.current(subject=one, attr="says")
        # Intention: and the other one is now the only one saying it, so IT is kept from here on.
        assert retiring.only_it_says(store, two) is not None and not retiring.may_retire(store, two)[0]
    finally:
        store.close()


def test_a_thing_the_layers_above_stand_on_is_kept(tmp_path):
    store = _store(tmp_path)
    try:
        source, same = "finding:a source a note was written on", "finding:the twin"
        for thing in (source, same):
            store.assert_fact(thing, "has", attr="kind", value="finding")
            store.assert_fact(thing, "has", attr="says", value="the same words again")
        assert retiring.may_retire(store, source)[0]              # nothing of its own, so it could go
        store.assert_fact("note:what that source proves", "derives", source)
        assert retiring.stood_on_by(store, source) == ["note:what that source proves"]
        yes, why = retiring.may_retire(store, source)
        assert not yes and "stand on it" in why
    finally:
        store.close()


def test_a_paper_is_gathered_data_by_its_link_even_with_no_kind(tmp_path):
    store = _store(tmp_path)
    try:
        paper = "https://arxiv.org/abs/1234.5678"
        store.assert_fact(paper, "has", attr=bottom.PAPER_LINK, value="https://arxiv.org/pdf/1234.5678")
        assert retiring.kind_of(store, paper) == "" and retiring.is_gathered(store, paper)
        yes, why = retiring.may_retire(store, paper)
        assert not yes and "still tells something others do not" in why
    finally:
        store.close()


def test_a_concept_is_not_gathered_data_so_the_slop_sweep_still_reaches_it(tmp_path):
    store = _store(tmp_path)
    try:
        junk = "concept:answer only with one json object"
        store.assert_fact(junk, "has", attr="name", value="answer only with one json object")
        yes, why = retiring.may_retire(store, junk)
        assert yes and "the usual rules decide" in why
        assert take_out(store, junk, "an echo of the warp's own prompt, not a concept") > 0
        assert not store.current(subject=junk, attr="name")
    finally:
        store.close()
