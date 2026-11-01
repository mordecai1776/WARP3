# WARP2/warp2/store/tests/test_the_webs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_the_webs.py
#  Used by   : pytest.
#  Uses      : warp2/store/web_membership.py, warp2/store/web_keeper.py,
#              warp2/store/web_joins.py, warp2/store/web_fill.py,
#              warp2/store/store.py.
#  Description:
#    #124 — every web is filled by something that runs, counted from the
#    facts that are really in it, researched from outside, and joined to the
#    others: one fact is in one web, the keeper says who feeds each web and
#    which have gone quiet, the filler asks the thinnest thing in a web and
#    writes the answer into that web, and the joiner finds what crosses.
#  User intention (Andrew, 2026-09-20): "We need to make sure there are
#    systems to fill out each web that run each run", "along with something
#    that tries to connect them", "They should all do internet research as
#    well".
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store import web_membership as membership
from warp2.store.store import Store
from warp2.store.web_fill import WebFiller
from warp2.store.web_joins import WebJoins
from warp2.store.web_keeper import WebKeeper


def _store(tmp_path: Path) -> Store:
    """Intention: a store of its own, so a test never reads the live record."""
    return Store(tmp_path / "store")


def test_one_fact_is_in_one_web_and_every_web_has_a_system_named_for_it():
    """Intention: the counts add up, and a starved web can say whose job it was."""
    assert membership.of_fact("skill:fast_hash", "has", "tested") == "action"
    assert membership.of_fact("block:abc", "has", "modality") == "training"
    assert membership.of_fact("incident:1", "supports", None) == "problem"
    assert membership.of_fact("concept:x", "has", "logic:requires:concept:y") == "logic"
    assert membership.of_fact("warp2:door", "has", "refused") == "karma"
    assert membership.of_fact("config:near", "has", "performance:context:code") == "lens"
    assert membership.of_fact("warp2/run.py", "depends_on", None) == "structural"
    assert membership.of_fact("phrase:x", "derives", None) == "provenance"
    assert membership.of_fact("phrase:x", "has", "text") == "semantic"
    for name in membership.WEBS:
        assert membership.FED_BY.get(name)


def test_the_counts_are_the_facts_in_each_web(tmp_path: Path):
    """Intention: no multipliers and no floors — a web holds what was written into it."""
    store = _store(tmp_path)
    store.assert_fact("skill:hash", "has", attr="tested", value="3")
    store.assert_fact("block:one", "has", attr="modality", value="code")
    store.assert_fact("phrase:thing", "has", attr="text", value="a thing")
    held = membership.counts(store)
    assert held["action"] == 1 and held["training"] == 1 and held["semantic"] == 1
    assert held["karma"] == 0 and held["other"] == 0
    assert sum(held.values()) == 3


def test_the_keeper_reads_every_web_and_writes_the_two_it_can_only_read(tmp_path: Path):
    """Intention: karma and lens hold readings of the machine; the keeper takes them each pass."""
    store = _store(tmp_path)
    store.assert_fact("skill:hash", "has", attr="tested", value="3")
    keeper = WebKeeper(store, tmp_path)
    kept = keeper.keep()
    assert set(kept["webs"]) == set(membership.WEBS)
    assert kept["webs"]["action"]["held"] == 1
    assert kept["webs"]["action"]["fed_by"]
    # Intention: nothing is called starved before it has a rhythm to be judged against.
    assert not any(row["starved"] for row in kept["webs"].values())
    # Intention: the karma reading is written as the machine's state now.
    assert store.current(subject="warp2:karma", attr="net_strain")
    assert membership.counts(store)["karma"] >= 2
    assert (tmp_path / "knowledge" / "webs.json").is_file()


def test_the_filler_asks_the_thinnest_thing_in_a_web_and_writes_the_answer_into_it(tmp_path: Path):
    """Intention: the look lands in the web that asked, and a look that finds nothing writes nothing."""
    store = _store(tmp_path)
    store.assert_fact("skill:sorting_networks", "has", attr="tested", value="1")
    store.assert_fact("skill:well_known", "has", attr="tested", value="1")
    store.assert_fact("skill:well_known", "has", attr="learned:abc", value="a source")

    class _Look:
        """Intention: the outside world, stood in for — the tree is tested without a network."""

        def __init__(self, answer):
            self.answer, self.asked = answer, []

        def about(self, need):
            self.asked.append(need)
            return self.answer

    found = _Look({"found": True, "kept": [{"url": "https://example.org/a", "title": "Sorting networks"}]})
    filler = WebFiller(store, look=found)
    # Intention: the thin one is asked about, not the one already looked up.
    assert filler.thinnest("action") == "skill:sorting_networks"
    assert filler.question("action", "skill:sorting_networks") == \
        "what is the best known practice for sorting networks"
    said = filler.fill("action")
    assert said["found"] and said["subject"] == "skill:sorting_networks"
    assert store.current(subject="skill:sorting_networks", attr="learned_from")

    empty = WebFiller(store, look=_Look({"found": False, "kept": []}))
    said = empty.fill("training")
    assert said["said"] and not said.get("found")


def test_the_joiner_finds_what_crosses_and_what_shares_a_name(tmp_path: Path):
    """Intention: a crossing is found, not made; a name that meets is written down as that."""
    store = _store(tmp_path)
    # Intention: one subject written about in two ways of looking — what it
    # means (semantic) and what it requires (logic).
    store.assert_fact("concept:hash", "has", attr="definition", value="a digest")
    store.assert_fact("concept:hash", "has", attr="logic:requires:concept:bits", value="{}")
    store.assert_fact("skill:hash", "has", attr="tested", value="1")
    joins = WebJoins(store)
    said = joins.join()
    assert said["crossings"] >= 1
    assert store.current(subject="concept:hash", attr="in_webs")
    # Intention: concept:hash and skill:hash are the same name in two webs.
    assert said["same_name"] >= 1
