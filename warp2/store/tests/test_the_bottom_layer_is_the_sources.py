# WARP3/warp2/store/tests/test_the_bottom_layer_is_the_sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_bottom_layer_is_the_sources.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/store/bottom.py; warp2/store/store.py (a real store on a temp folder).
#  Description:
#    THAT THE BOTTOM LAYER IS THE SOURCES AND NOT EVERY FILE IN THE TREE, and that the list of kinds TELLS ON
#    ITSELF when it goes stale. The second is the one that matters: a list of names in a file is the kind of
#    thing that quietly stops matching the store, and then a turn notes nothing and reports success.
#  User intention (Andrew, 2026-12-01): the research papers, user intentions and data results are the bottom
#    layer; and the skill system is in there too. BUILD_LOG 2500.
# ============================================================================
"""That the bottom layer is the sources, and that the list of kinds says which of them the store lacks."""
from __future__ import annotations

from warp2.store import bottom
from warp2.store.store import Store


def a_store(tmp_path):
    """Intention: a real store - which things are of a kind is the store's own question."""
    return Store(tmp_path / "state", run="bottom", view_path=tmp_path / "view.sqlite3")


def test_the_sources_are_the_named_kinds_and_not_everything_that_stands_on_nothing(tmp_path):
    """Intention: layers.py answers which things stand on nothing in the GRAPH, and on the live store that is
    millions of files and phrases. The bottom layer Andrew means is the things that came from outside the
    machine's own reasoning, and those have kinds with names."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("need:one", "has", attr="kind", value="need")
        store.assert_fact("finding:two", "has", attr="kind", value="finding")
        store.assert_fact("skill:three", "has", attr="kind", value="skill")
        store.assert_fact("warp2/run.py", "has", attr="kind", value="file")
        store.assert_fact("phrase:four", "has", attr="kind", value="phrase")
        held = bottom.sources(store)
        assert held == ["finding:two", "need:one", "skill:three"]
        assert "warp2/run.py" not in held and "phrase:four" not in held
    finally:
        store.close()


def test_the_three_groups_are_what_andrew_named(tmp_path):
    """Intention: the groups are his words, not a shape anyone derived - intentions, results, papers, and what
    the machine can do. Papers are empty ON PURPOSE because the store holds none yet."""
    assert "need" in bottom.INTENTIONS and "user_question" in bottom.INTENTIONS
    assert "finding" in bottom.RESULTS and "proof" in bottom.RESULTS
    assert bottom.PAPERS == ()
    assert "skill" in bottom.SKILLS and "practice" in bottom.SKILLS
    assert set(bottom.KINDS) == set(bottom.INTENTIONS + bottom.RESULTS + bottom.PAPERS + bottom.SKILLS)


def test_the_list_of_kinds_tells_on_itself_when_it_goes_stale(tmp_path):
    """Intention: THE ONE THAT MATTERS. A list of names in a file quietly stops matching the store, and then a
    turn notes nothing and reports success. `missing` is what makes that loud."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("need:one", "has", attr="kind", value="need")
        gaps = bottom.missing(store)
        assert "need" not in gaps
        # Intention: every other kind the file names is missing from this store, papers included - which is
        # exactly what a turn should be able to say out loud.
        assert "finding" in gaps and "skill" in gaps
        assert bottom.how_many(store)["need"] == 1 and bottom.how_many(store)["finding"] == 0
    finally:
        store.close()


def test_how_many_counts_each_kind_on_its_own(tmp_path):
    """Intention: a turn says what ground it is standing on, per kind, so a kind that empties out is seen."""
    store = a_store(tmp_path)
    try:
        for at in range(3):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        store.assert_fact("proof:one", "has", attr="kind", value="proof")
        counted = bottom.how_many(store)
        assert counted["need"] == 3 and counted["proof"] == 1 and counted["judgement"] == 0
        assert bottom.of_kind(store, "need") == ["need:0", "need:1", "need:2"]
    finally:
        store.close()
