# WARP3/design/tests/test_andrews_words_2026_12_13_few_fire.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_12_13_few_fire.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md; projects/behemoth_eye/eye/eye.py (Eye._relate);
#              projects/behemoth_eye/eye/fed.py (Fed); projects/behemoth_eye/eye/dependencies.py (Dependencies);
#              projects/behemoth_eye/eye/concept_cycle.py (ConceptRun); projects/behemoth_eye/eye/relations/
#              (RelationBook, Link); torch.
#  Description:
#    Andrew's words of 2026-12-13 (ANDREW_DESIGN.md): the Eye is to hold millions of concepts with only a few taught
#    or firing at once. Checked so far (BUILD_LOG 2922): a cascade writes relations only for the pairs that ran in
#    each cycle - the activation layer's answer for every other concept is not written - and the sums kept grow
#    with the pairs that fired together, not with the number of concepts.
#    And (BUILD_LOG 2924, his words of 13:51 and 13:53): the trees decide who may fire - a concept is asked only
#    when what feeds it is on the piece or has fired, so the cascade climbs a layer at a time and a concept nothing
#    on the piece leads to is never asked (eye/fed.py).
#    And (BUILD_LOG 2925, his words of 16:17 and 16:20): the Eye explores outside its trees to grow them - a
#    concept nothing feeds is read quietly, a link it shows goes on trial, and only a proven link joins the tree
#    (eye/tree_explore.py, eye/tree_trials.py).
#    And (BUILD_LOG 2926): bigger concepts grow from concepts that fired together and came back - a hidden concept
#    above them, fed by them (eye/fired_together.py; checked in
#    eye/tests/test_bigger_concepts_grow_from_what_fires_together.py).
#    And (BUILD_LOG 2927, his words of 18:36): a concept is taught with its chain held and with it free in the same
#    measure, the chain lowest layer first (eye/chain_turns.py; checked in
#    eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py), and thin trees are a need.
#    And (BUILD_LOG 2931, his 20:38 "continue"): the relations are read only for the pairs that have sums -
#    reading them costs what fired together, not every name squared (eye/relations/pair_table.py; checked in
#    eye/tests/test_relations_are_read_only_for_pairs_with_sums.py and the last test here).
#  User intention (Andrew, 2026-12-13 11:21): "And when it learns something it should learn that concept and its
#    chain and run it a layer at a time. It should have millions of concepts in the end and only a few should be
#    tought or fire at any given time"
# ============================================================================
"""Only what fires is written; the Eye's sums grow with what fires, not with how many concepts it has."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import torch

from projects.behemoth_eye.eye.concept_cycle import ConceptRun
from projects.behemoth_eye.eye.dependencies import Dependencies
from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.fed import Fed
from projects.behemoth_eye.eye.relations.book import RelationBook
from projects.behemoth_eye.eye.relations.link import Link

ROOT = Path(__file__).resolve().parents[2]


def test_his_words_are_written_in_his_design():
    """Intention: his exact words are in ANDREW_DESIGN.md."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "It should have millions of concepts in the end and only a few should be tought or fire" in text
    assert "The concepts should fire in layers and they should feed into each other" in text
    assert "limit which ones are able to fire without previous concepts" in text
    assert "does it explore the rest of the concepts to see if it can grow its tree" in text
    assert "(17:33" in text and "then continue" in text
    assert "it should train with and without in the same measure" in text
    assert "(20:38" in text and "the relations read only for the pairs that have sums" in text


def test_everything_cannot_fire_at_once_the_trees_narrow_it():
    """Intention: his words of 13:51 - a thousand tokens' pairs and a tree above three of them (tokens -> part ->
    whole). A piece with those three tokens asks them and `part`; `whole` only after `part` fired; no other token's
    pair, ever. A piece with other tokens asks neither `part` nor `whole`."""
    def pair(kind):
        """Intention: what the gate reads of a pair."""
        return SimpleNamespace(kind=kind, holds={})

    pairs = {f"t{i}": pair("synthetic") for i in range(1000)}  # fault: ok a thousand stand-in tokens
    pairs.update({"part": pair("hidden"), "whole": pair("concept")})
    deps = Dependencies()
    deps.saw("part", {"t1": 1.0, "t2": 1.0, "t3": 1.0})
    deps.saw("whole", {"part": 1.0})
    fed = Fed(SimpleNamespace(pairs=pairs), deps)
    here = {"t1", "t2", "t3"}
    first = fed.askable(here)
    assert set(first) == {"t1", "t2", "t3", "part"}
    second = fed.askable(here | {"part"}, fired=here | {"part"})
    assert second == ["whole"]
    assert set(fed.askable({"t9"})) == {"t9"}


def _stub():
    """Intention: just the parts _relate writes into, with a tree that does nothing."""
    tree = SimpleNamespace(update=lambda *a, **k: False, node_pairs=lambda *a, **k: [])
    return SimpleNamespace(concept_relations=RelationBook("cpu"), concept_link=Link(), concept_hierarchy=tree,
                           concept_dependencies=None, concepts=SimpleNamespace(pairs={}))


def test_a_cascade_writes_only_the_concepts_that_ran():
    """Intention: the layer answers for a thousand concepts each cycle; two ran - only those two are written."""
    run = ConceptRun()
    every = {f"c{i}": 0.1 * ((i % 7) - 3) for i in range(1000)}  # fault: ok a thousand stand-in concepts for the test
    for cycle in range(3):
        run.activation.append(dict(every))
        ran = {"c1": torch.randn(4), "c2": torch.randn(4)}
        run.strengths.append(ran)
        run.layer_fired.append({n: every[n] for n in ran})
    run.activation.append(dict(every))
    eye = _stub()
    Eye._relate(eye, run, "piece")
    book = eye.concept_relations
    for gram in (book.train, book.held, book.own):
        assert set(gram.names) <= {"c1", "c2"}
        assert gram.pairwise.count() <= 4


def test_a_tree_grows_only_by_a_link_that_proved_itself():
    """Intention: his words of 16:17 - "whole" is not asked on a piece with "t5"; explored there it fires where
    "t5" is, which puts the link on trial and changes nothing; fired there again on a later piece, while quiet
    reads usually do not fire, the link is proven and kept - and the trees ask "whole" when "t5" is on a piece."""
    from projects.behemoth_eye.eye.tree_explore import Explorer
    from projects.behemoth_eye.eye.tree_trials import Trials

    def pair(kind):
        """Intention: what the gate reads of a pair."""
        return SimpleNamespace(kind=kind, holds={})

    pairs = {f"t{i}": pair("synthetic") for i in range(9)}
    pairs["whole"] = pair("concept")
    deps = Dependencies()
    deps.saw("whole", {"t1": 1.0})
    fed = Fed(SimpleNamespace(pairs=pairs), deps)
    explorer = Explorer(fed, Trials(), deps)
    assert "whole" not in fed.askable({"t5"})
    first = explorer.trials.saw("whole", {"t5"}, True, {"t5": 1.0})
    assert explorer.keep("whole", first["proven"]) == [] and "whole" not in fed.askable({"t5"})
    for other in ("t2", "t3", "t4"):
        explorer.trials.saw(other, {"t8"}, False, {})
    second = explorer.trials.saw("whole", {"t5"}, True, {"t5": 1.0})
    assert explorer.keep("whole", second["proven"]) == [["t5", "whole"]]
    assert "whole" in fed.askable({"t5"}) and "whole" not in fed.askable({"t6"})


def test_reading_the_relations_costs_what_fired_together_not_every_name(monkeypatch):
    """Intention (BUILD_LOG 2931; his words of 11:21, "millions of concepts ... only a few ... fire"): three names
    that fired together among three thousand that never did - the book's table holds the three's pairs and no
    more, is made without one full table of the sums, and still reads their relation."""
    from projects.behemoth_eye.eye.relations.pair_table import PairTable
    from projects.behemoth_eye.eye.relations.sparse_sums import SparseSums
    gen = torch.Generator().manual_seed(2)
    book = RelationBook()
    for _ in range(40):  # fault: ok enough looks for the three names' relations to stand
        hot = torch.rand(12, generator=gen) * 2 - 1
        book.saw({"hot": hot, "warm": hot, "cold": -hot})
    book.train.join([f"alone {k}" for k in range(3000)])  # fault: ok many names, to show they cost nothing

    def refuse(self, *args, **kwargs):
        """Intention: the full table is never given."""
        raise AssertionError("a full table of the sums was made")
    monkeypatch.setattr(SparseSums, "dense", refuse)
    book._table = None
    table = book.table()
    assert all(isinstance(t, PairTable) for t in table.values())
    assert table["value"].shape == (3003, 3003) and table["value"].count() == 9
    assert sum(t.nbytes() for t in table.values()) < 1000
    assert book.relation("hot", "cold")["value"] < 0.0 < book.relation("hot", "warm")["value"]
    assert book.relation("hot", "alone 7") == {}
