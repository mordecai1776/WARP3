# WARP3/projects/behemoth_eye/eye/tests/test_relations_grow_only_with_what_fires_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_relations_grow_only_with_what_fires_together.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/gram.py (Gram); eye/relations/sparse_sums.py (SparseSums, pack); torch.
#  Description:
#    The relation sums are kept only for two names written together (BUILD_LOG 2922). Checked: the sums are
#    exactly those of full tables worked out by hand, through many merges; a name seen alone adds no pair, so the
#    sums do not grow with how many names there are; a block and a kept copy read back the same; sums with no pair
#    read back can be saved again (BUILD_LOG 2924); and sums kept
#    before as full tables come back holding only the pairs that fired together.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of concepts in the end and only a few
#    should be tought or fire at any given time".
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.gram import PAIRWISE, Gram, parts_of
from projects.behemoth_eye.eye.relations.sparse_sums import pack


def _by_hand(sets: list) -> tuple:
    """Intention: the same sums as full tables, worked out the plain way - every name, every set."""
    names = []
    for names_here, _ in sets:
        names += [n for n in names_here if n not in names]
    size = len(names)
    out = {k: torch.zeros(size, size) for k in PAIRWISE}
    for names_here, s in sets:
        at = [names.index(n) for n in names_here]
        i, n = parts_of(s)
        for a, x in enumerate(at):
            for b, y in enumerate(at):
                out["ii"][x, y] += float(i[a] @ i[b])
                out["in"][x, y] += float(i[a] @ n[b])
                out["nn"][x, y] += float(n[a] @ n[b])
                out["c"][x, y] += float(s.shape[1])
    return names, out


def _sets(count: int, seed: int) -> list:
    """Intention: sets of a few names each from a larger pool - few fire at once."""
    gen = torch.Generator().manual_seed(seed)
    pool = [f"n{i}" for i in range(40)]  # fault: ok a stand-in pool, larger than any set
    out = []
    for _ in range(count):
        k = int(torch.randint(2, 5, (1,), generator=gen))
        pick = torch.randperm(len(pool), generator=gen)[:k].tolist()
        out.append(([pool[p] for p in pick], torch.randn(k, 3, generator=gen)))
    return out


def test_the_sums_are_those_of_full_tables_through_many_merges():
    """Intention: every sum of every pair equal to the full tables worked out by hand."""
    sets = _sets(300, 1)
    gram = Gram("cpu")
    for names, s in sets:
        gram.add(names, s)
    names, want = _by_hand(sets)
    assert gram.names == names
    for k in PAIRWISE:
        assert torch.allclose(gram.pairwise[k], want[k], atol=1e-4)


def test_a_name_seen_alone_adds_no_pair():
    """Intention: ten thousand names each seen alone add no pair - the sums grow with what fires together only."""
    gram = Gram("cpu")
    gram.add(["a", "b"], torch.randn(2, 4))
    before = gram.pairwise.count()
    for i in range(10000):  # fault: ok many names, to show the sums do not grow with them
        gram.add([f"alone{i}"], torch.randn(1, 2))
    assert len(gram.names) == 10002
    assert gram.pairwise.count() == before == 4
    assert gram.pairwise.nbytes() < 1000


def test_a_block_and_a_kept_copy_read_back_the_same():
    """Intention: a block holds its names' sums in their order; kept and restored, every sum is exact."""
    gram = Gram("cpu")
    for names, s in _sets(80, 2):
        gram.add(names, s)
    pick = gram.names[5:12][::-1]
    block = gram.block(pick)
    at = torch.tensor([gram.index[n] for n in pick])
    back = Gram.restore(gram.kept())
    for k in PAIRWISE:
        assert torch.equal(block.pairwise[k], gram.pairwise[k][at][:, at])
        assert torch.equal(back.pairwise[k], gram.pairwise[k])


def test_full_tables_kept_before_come_back_with_only_what_fired_together():
    """Intention: an old kept copy - the layer's answer for every name, so 'looks shared' filled for every two - keeps
    only the pairs that fired: those of the models' own answers when given, else those with any is or is-not sum."""
    names = ["a", "b", "c", "d"]
    tables = {k: torch.zeros(4, 4) for k in PAIRWISE}
    tables["c"] += 9.0
    tables["ii"][0, 1] = tables["ii"][1, 0] = 2.0
    tables["nn"][2, 2] = 1.0
    single = {k: torch.ones(4) for k in ("si", "sn", "qi", "qn", "n")}
    old = {"names": names, "pairwise": tables, "single": single}
    alone = Gram.restore(old)
    assert sorted(alone.pairwise.entries()[0].tolist()) == sorted(
        int(pack(torch.tensor([r]), torch.tensor([c]))[0]) for r, c in ((0, 1), (1, 0), (2, 2)))
    own = Gram("cpu")
    own.add(["d", "a"], torch.randn(2, 3))
    fired = Gram.restore(old, fired=own)
    assert fired.pairwise.count() == 4
    assert float(fired.pairwise["c"][0, 3]) == 9.0 and float(fired.pairwise["c"][0, 1]) == 0.0


def test_sums_with_no_pair_read_back_can_be_saved_again(tmp_path):
    """Intention (BUILD_LOG 2924): a gram with no pair, kept, read back and kept again, is saved by torch beside
    another gram - it failed with "view the same data as different types"."""
    empty = Gram.restore(Gram("cpu").kept())
    full = Gram("cpu")
    full.add(["a", "b"], torch.randn(2, 3))
    again = Gram.restore(full.kept())
    torch.save({"empty": empty.kept(), "full": again.kept(), "more": Gram.restore(empty.kept()).kept()},
               tmp_path / "kept.pt")
    back = torch.load(tmp_path / "kept.pt")
    assert "key" not in back["empty"]["sparse"] and back["full"]["sparse"]["key"].numel() == 4
    assert Gram.restore(back["empty"]).pairwise.count() == 0 and Gram.restore(back["full"]).pairwise.count() == 4
