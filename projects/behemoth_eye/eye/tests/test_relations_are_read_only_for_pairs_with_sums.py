# WARP3/projects/behemoth_eye/eye/tests/test_relations_are_read_only_for_pairs_with_sums.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_relations_are_read_only_for_pairs_with_sums.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/relations/{pair_table,pair_rows,four_way,mixes,book,gram,sparse_sums,web_edges}.py,
#              eye/concept_web_arrays.py (book_blocks), eye/concept_web_key.py (table_bytes),
#              eye/hierarchy/{hierarchy,tree,summary,relations_file,kept_relations}.py; numpy, torch.
#  Description:
#    The Eye's save read every relation as tables as wide as every name
#    squared: 14,721 names took 14.5 GB and ended the save (learn_depth,
#    2026-12-14 01:50Z), when 186,006 of those 216,707,841 twos had ever been
#    written together. BUILD_LOG 2931 reads the relations for the pairs that
#    have sums. Here:
#      * every kind of relation read by pairs is the very same number the
#        full tables give, also for a pair kept one way round only;
#      * a pair table reads the ways a full table was read;
#      * the book's table, its edges, its standing rows, its fingerprints,
#        its mixes and its tree are all made without one full table of the
#        sums (the old code made them: this test fails on it);
#      * the covariance, correlation, mixes and `between` read by pairs are
#        the numbers the full tables give;
#      * two names that never shared a look have no edge, and every pair
#        that did has the edge it had;
#      * a tree built from pair tables is the tree built from full ones, and
#        lays out no table wider than the names that have a relation;
#      * a pair read back one way round is given its other way round.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of
#    concepts in the end and only a few should be tought or fire at any given
#    time". (2026-12-13 19:44, to what was left not done): "continue".
# ============================================================================
from __future__ import annotations

import importlib
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from projects.behemoth_eye.eye import concept_web_arrays
from projects.behemoth_eye.eye.concept_web_key import table_bytes
from projects.behemoth_eye.eye.hierarchy import relations_file
from projects.behemoth_eye.eye.hierarchy.hierarchy import Hierarchy
from projects.behemoth_eye.eye.hierarchy.kept_relations import relations_key
from projects.behemoth_eye.eye.hierarchy.tree import TreeBuilder
from projects.behemoth_eye.eye.relations import mixes, web_edges
from projects.behemoth_eye.eye.relations.book import RelationBook
from projects.behemoth_eye.eye.relations.four_way import pair_readings, readings
from projects.behemoth_eye.eye.relations.gram import PAIRWISE, Gram
from projects.behemoth_eye.eye.relations.pair_table import PairTable, block_of
from projects.behemoth_eye.eye.relations.sparse_sums import SparseSums, pack, unpack

# Intention: the module (the package's own `summary` is the function of the same name).
summary = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")
KINDS = ("value", "synonym", "opposite", "broader", "shared", "stands")


def _gram(seed: int = 3, names: int = 40, sets: int = 120) -> Gram:
    """Intention: sums of many sets of a few names each - most twos of the names never written together."""
    g = torch.Generator().manual_seed(seed)
    gram = Gram("cpu")
    every = [f"n{k}" for k in range(names)]
    for _ in range(sets):
        some = torch.randperm(names, generator=g)[: int(torch.randint(1, 6, (1,), generator=g))].tolist()
        gram.add([every[k] for k in some], torch.rand(len(some), 7, generator=g) * 2 - 1)
    return gram


def _one_way(gram: Gram, every: int = 5) -> Gram:
    """Intention: the same sums with some pairs kept one way round only (as old full tables were read back)."""
    keys, vals = gram.pairwise.entries()
    rows, cols = unpack(keys)
    keep = ~((rows > cols) & (torch.arange(keys.numel()) % every == 0))
    gram.pairwise.main_key, gram.pairwise.main_val = keys[keep], vals[:, keep]
    return gram


def _full(gram: Gram) -> SimpleNamespace:
    """Intention: the same gram with its sums as full tables - what the readers took before."""
    return SimpleNamespace(names=gram.names, index=gram.index, single=gram.single,
                           pairwise={k: gram.pairwise.dense(k) for k in PAIRWISE})


def _book(seed: int = 0, alone: int = 0) -> RelationBook:
    """Intention: two kinds, each with an opposite (as test_hierarchy's book), and `alone` names seen by
    themselves - names with no relation to anything."""
    torch.manual_seed(seed)
    book = RelationBook()

    def r():
        """Intention: one name's strengths on twenty looks."""
        return torch.rand(20) * 2 - 1
    for _ in range(100):  # fault: ok enough sets for every relation of the seven names to stand
        hot, blue = r(), r()

        def n():
            """Intention: a little of its own on top of what a name shares with another."""
            return r() * 0.25
        book.saw({"hot": hot, "warm": (hot + n()).clamp(-1, 1), "cold": (-hot + n()).clamp(-1, 1),
                  "icy": (-hot + n()).clamp(-1, 1), "blue": blue, "navy": (blue + n()).clamp(-1, 1),
                  "orange": (-blue + n()).clamp(-1, 1)})
    for k in range(alone):
        for _ in range(6):
            book.saw({f"alone {k}": r()})
    return book


def _no_full_table(monkeypatch) -> None:
    """Intention: from here on, making a full table of the sums fails the test."""
    def refuse(self, *args, **kwargs):
        """Intention: the full table is never given."""
        raise AssertionError("a full table of the sums was made")
    monkeypatch.setattr(SparseSums, "dense", refuse)


def test_every_relation_read_by_pairs_is_the_full_tables_number():
    """Intention: each kind, each two names - the same bits; a two never written together has no entry."""
    for gram in (_gram(3), _one_way(_gram(4)), _gram(5, names=6, sets=2)):
        full, pairs = readings(gram), pair_readings(gram)
        for kind in KINDS:
            assert isinstance(pairs[kind], PairTable)
            assert torch.equal(pairs[kind].dense(), full[kind]), kind
        assert pairs["value"].count() <= 2 * gram.pairwise.count()
    assert pair_readings(_gram(3))["value"].count() < 40 * 40, "many twos were never written together"
    assert pair_readings(_full(_gram(3)))["value"].shape == (40, 40), "full sums are still read in full"


def test_a_pair_table_reads_the_ways_a_full_table_was_read():
    """Intention: one number, a row, some columns of a row, a stretch, a block, some rows, the diagonal."""
    table = pair_readings(_one_way(_gram(6)))["value"]
    full = table.dense()
    rows, cols = torch.tensor([3, 0, 17, 3]), torch.tensor([5, 5, 2, 39, 0])
    assert float(table[4, 9]) == float(full[4, 9]) and float(table[9, 4]) == float(full[9, 4])
    assert torch.equal(table[7], full[7])
    assert torch.equal(table[7, cols], full[7, cols])
    assert torch.equal(table[7, 8:], full[7, 8:])
    assert torch.equal(table[:, cols], full[:, cols])
    assert torch.equal(table[rows], full[rows])
    assert torch.equal(table.block(rows, cols), full[rows][:, cols])
    assert torch.equal(block_of(table, rows, cols), block_of(full, rows, cols))
    assert torch.equal(table.index_select(0, rows), full.index_select(0, rows))
    assert torch.equal(table.index_select(1, cols), full.index_select(1, cols))
    assert torch.equal(table.diagonal(), full.diagonal())
    assert torch.equal(table.at(rows, cols[:4]), full[rows, cols[:4]])
    own = table.with_vals(table.vals, torch.arange(40.0))
    wanted = full.clone()
    wanted.diagonal().copy_(torch.arange(40.0))
    assert torch.equal(own.dense(), wanted) and torch.equal(own.block(rows, cols), wanted[rows][:, cols])
    assert float(own[3, 3]) == 3.0 and torch.equal(own.diagonal(), torch.arange(40.0))
    assert table.shape == (40, 40) and table.dtype == full.dtype
    wide = pair_readings(_gram(6, names=400, sets=60))["value"]
    assert wide.nbytes() * 20 < 400 * 400 * 4, "what it holds grows with the pairs, not with the names squared"


def test_the_book_is_read_saved_and_built_without_one_full_table(monkeypatch):
    """Intention: everything a full save and a rebuild ask of the relations, with full tables of the sums refused.
    On the code before BUILD_LOG 2931 the book's table alone made six of them."""
    book = _book(alone=30)
    _no_full_table(monkeypatch)
    table = book.table()
    assert all(isinstance(table[k], PairTable) for k in KINDS)
    assert book.relation("hot", "cold")["value"] < 0.0 < book.relation("hot", "warm")["value"]
    assert book.relation("hot", "alone 3") == {}
    assert book.related("hot") and book.related("alone 3") == []
    strongest = book.strongest(["hot"], ["warm", "alone 1", "never seen"])
    assert strongest["warm"] > 0.5 and strongest["alone 1"] == 0.0 and strongest["never seen"] == 0.0
    edges = web_edges.edges_of(book, "concepts")
    assert len(edges) == 21 and not any("alone" in e["source"] + e["target"] for e in edges)
    assert sum(len(js) for _i, js, _c in concept_web_arrays.book_blocks(book, "concepts")) == 21
    assert list(summary.each_standing(book)) and list(relations_file.each_row_block(book))
    assert len(relations_key(book)) == 64 and table_bytes(table["value"])[1]
    assert book.combined({"hot": 1.0, "warm": 1.0}, {"cold": 1.0})["value"] < 0.0
    assert book.mix("cold")["parts"]
    tree = Hierarchy("concepts")
    assert tree.update(book)
    assert sorted(["hot", "warm", "cold", "icy"]) in [sorted(n.members) for n in tree.tree.walk()]
    assert sum(1 for name in tree.tree.loose if name.startswith("alone")) == 30


def test_covariance_correlation_mixes_and_between_are_the_full_tables_numbers():
    """Intention: what the mixes read by pairs is what they read from full tables."""
    for gram in (_gram(8), _one_way(_gram(9))):
        full = _full(gram)
        cov, shared = mixes.signed_cov(gram)
        want_cov, want_shared = mixes.signed_cov(full)
        assert isinstance(cov, PairTable)
        assert torch.equal(cov.dense(), want_cov) and torch.equal(shared.dense(), want_shared)
        assert torch.equal(mixes.signed_corr(gram), mixes.signed_corr(full))
        assert torch.equal(mixes.Readings(gram).corr.dense(), mixes.Readings(full).corr)
        assert torch.equal(mixes.between_each(gram), mixes.between_each(full))
        combo = {"n1": 1.0, "n7": -0.5, "n12": 0.25, "not a name": 2.0}
        assert torch.allclose(mixes.combined_corr(gram, combo), mixes.combined_corr(full, combo), atol=1e-12)
        each = mixes.between_each(gram)
        for a, b in ((1, 7), (2, 3), (12, 30)):
            one = mixes.between(gram, {f"n{a}": 1.0}, {f"n{b}": 1.0})
            assert one == pytest.approx(float(each[gram.index[f"n{a}"], gram.index[f"n{b}"]]), abs=1e-9)
        assert mixes.between(gram, combo, {"n3": 1.0, "n4": 1.0}) == pytest.approx(
            _between_in_full(full, combo, {"n3": 1.0, "n4": 1.0}), abs=1e-9)
        assert mixes.between(gram, {"not a name": 1.0}, {"n3": 1.0}) == 0.0
    book = _book()
    held_full, train_full = _full(book.held), _full(book.train)
    for name in ("cold", "navy", "warm"):
        got, want = mixes.mix(book.train, book.held, name), mixes.mix(train_full, held_full, name)
        assert got["parts"].keys() == want["parts"].keys() and got["parts"]
        assert all(got["parts"][k] == pytest.approx(want["parts"][k], abs=1e-9) for k in want["parts"])
        assert got["held"] == pytest.approx(want["held"], abs=1e-9)


def _between_in_full(full, a, b) -> float:
    """Intention: `between` as it was worked out over every name, for the comparison."""
    cov, _ = mixes.signed_cov(full)
    vecs = []
    for target in (a, b):
        w = torch.zeros(len(full.names), dtype=torch.float64)
        for name, weight in mixes.as_combination(target).items():
            if name in full.index:
                w[full.index[name]] = weight
        vecs.append(w)
    wa, wb = vecs
    va, vb = float(wa @ cov @ wa), float(wb @ cov @ wb)
    return max(-1.0, min(1.0, float(wa @ cov @ wb) / (va * vb) ** 0.5))


def _edges_in_full(book, side: str, min_weight: float) -> list:
    """Intention: the edges the full tables give, for the twos that shared a look."""
    names = book.train.names
    t = {k: web_edges._plain(v) for k, v in readings(book.train).items()}
    order, where = web_edges._plain(book.order.of()), book.order.index
    out = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if t["shared"][i, j] <= 0 or not (abs(t["value"][i, j]) >= min_weight or t["stands"][i, j]):
                continue
            edge = {"source": names[i], "target": names[j], "side": side,
                    "value": round(float(t["value"][i, j]), 4), "synonym": round(float(t["synonym"][i, j]), 4),
                    "opposite": round(float(t["opposite"][i, j]), 4), "broader": round(float(t["broader"][i, j]), 4),
                    "shared": round(float(t["shared"][i, j]), 1), "stands": bool(t["stands"][i, j])}
            if names[i] in where and names[j] in where:
                edge["order"] = round(float(order[where[names[i]], where[names[j]]]), 4)
            out.append(edge)
    return out


def test_only_two_names_that_shared_a_look_have_an_edge_and_each_has_the_edge_it_had():
    """Intention: the edges, the edge blocks and the standing rows by pairs are those of the full tables."""
    book = RelationBook()
    gram = _gram(11, names=30, sets=90)
    g = torch.Generator().manual_seed(1)
    for _ in range(30):  # fault: ok enough looks together for three names' relations to stand
        base = torch.rand(7, generator=g) * 2 - 1
        gram.add(["n0", "n1", "n2"], torch.stack([base, base, -base]))
    book.train = gram
    book.saw_order({"n1": 0, "n2": 1, "n5": 2}, 1.0, {"n1": 0.9, "n2": 0.8, "n5": 0.7})
    full = readings(gram)
    for min_weight in (0.0, 0.2, 2.0):
        got = web_edges.edges_of(book, "concepts", min_weight)
        assert got == _edges_in_full(book, "concepts", min_weight), min_weight
        blocks = list(concept_web_arrays.book_blocks(book, "concepts", min_weight))
        assert sum(len(js) for _i, js, _c in blocks) == len(got)
        flat = [(i, int(j), float(v)) for i, js, cols in blocks for j, v in zip(js, cols["value"])]
        assert flat == [(gram.index[e["source"]], gram.index[e["target"]], e["value"]) for e in got]
    assert got == [] or all(e["stands"] for e in got), "a least weight no value reaches leaves only what stands"
    never = int((full["shared"] == 0).sum())
    assert never > 100 and len(web_edges.edges_of(book, "concepts")) < 30 * 29 // 2
    want = []
    for i in range(len(gram.names)):
        for j in full["stands"][i, i + 1:].nonzero().flatten().tolist():
            j += i + 1
            want.append([gram.names[i], gram.names[j], round(float(full["value"][i, j]), 4),
                         round(float(full["shared"][i, j]), 1)])
    assert list(summary.each_standing(book)) == want and want
    rows = [(i, js.tolist(), v.tolist()) for i, js, v, _s in relations_file.each_row_block(book)]
    assert [(gram.index[a], gram.index[b]) for a, b, _v, _s in want] == [(i, j) for i, js, _v in rows for j in js]
    assert [v for _a, _b, v, _s in want] == pytest.approx([v for _i, _js, vs in rows for v in vs], abs=1e-6)


def test_a_fingerprint_of_a_pair_table_moves_with_its_numbers_and_not_otherwise():
    """Intention: the same pairs and numbers give the same fingerprint; one number or one pair moved gives another."""
    gram = _gram(12)
    first, again = pair_readings(gram)["value"], pair_readings(gram)["value"]
    assert table_bytes(first) == table_bytes(again)
    moved = first.with_vals(first.vals.clone())
    moved.vals[3] += 0.5
    assert table_bytes(moved)[1] != table_bytes(first)[1]
    gram.add(["n0", "n39"], torch.rand(2, 5))
    assert table_bytes(pair_readings(gram)["value"]) != table_bytes(first)
    full = torch.arange(6.0).reshape(2, 3)
    assert table_bytes(full) == ("<f4(2, 3)", full.numpy().tobytes())


def test_a_tree_from_pair_tables_is_the_tree_from_full_ones_and_lays_out_only_the_related(monkeypatch):
    """Intention: the same groups, cuts and loose names as full tables give; and with many names that have no
    relation, no table wider than the names that have one is laid out."""
    def shape(node):
        """Intention: a tree as plain data - each group's names, loose names, cut and gains, and its sides."""
        return (sorted(node.members), sorted(node.loose), node.cut, round(node.gain, 9), round(node.held, 9),
                [shape(s) for s in node.sides])
    book = _book(alone=40)
    names = list(book.train.names)
    by_pairs = TreeBuilder(book.table(), book.train.index, pair_readings(book.held), book.held.index, book.order)
    in_full = TreeBuilder(readings(book.train), book.train.index, readings(book.held), book.held.index, book.order)
    largest = []
    block = PairTable.block

    def watched(self, rows=None, cols=None):
        """Intention: each block laid out, and how big it was."""
        out = block(self, rows, cols)
        largest.append(out.numel())
        return out
    monkeypatch.setattr(PairTable, "block", watched)
    tree = by_pairs.build(names)
    monkeypatch.setattr(PairTable, "block", block)
    assert shape(tree) == shape(in_full.build(names))
    assert len(tree.loose) == 40 and tree.sides
    assert max(largest) <= 7 * 7, "only the seven names with relations are laid out, never all 47"


def test_a_pair_read_back_one_way_round_is_given_its_other_way_round():
    """Intention: what both were on, what both were off and the looks shared are the same either way round; a pair
    kept both ways is left as it is."""
    sums = SparseSums(PAIRWISE, "cpu", lambda: 3)
    sums.add(torch.tensor([0, 1, 1, 2]), torch.tensor([1, 0, 2, 2]),
             torch.tensor([[1.0, 1.0, 5.0, 2.0], [0.5, 0.25, 7.0, 0.0], [3.0, 3.0, 6.0, 4.0], [9.0, 9.0, 8.0, 2.0]]))
    assert sums.mirror(("ii", "nn", "c")) == 1 and sums.mirror(("ii", "nn", "c")) == 0
    keys, vals = sums.entries()
    at = keys.tolist().index(int(pack(torch.tensor([2]), torch.tensor([1]))[0]))
    assert vals[:, at].tolist() == [5.0, 0.0, 6.0, 8.0]
    assert sums.count() == 5 and torch.equal(sums.dense("c"), sums.dense("c").T)
    gram = _one_way(_gram(13))
    kept = gram.kept()
    back = Gram.restore(kept)
    assert back.mirrored > 0 and Gram.restore(back.kept()).mirrored == 0
    for key in ("ii", "nn", "c"):
        assert torch.allclose(back.pairwise.dense(key), back.pairwise.dense(key).T, atol=1e-5)
    whole = _gram(13)
    assert torch.equal(back.pairwise.dense("c"), whole.pairwise.dense("c"))
    assert np.allclose(back.pairwise.dense("ii").numpy(), whole.pairwise.dense("ii").numpy(), atol=1e-6)
