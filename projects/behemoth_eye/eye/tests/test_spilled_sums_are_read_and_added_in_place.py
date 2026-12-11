# WARP3/projects/behemoth_eye/eye/tests/test_spilled_sums_are_read_and_added_in_place.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_spilled_sums_are_read_and_added_in_place.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/spilled.py (SpilledTables.block, add_at, spill, spilled); eye/relations/gram.py (Gram);
#              torch.
#  Description:
#    While the relation sums are spilled to disk, a block of them is read and amounts are added from and into the
#    files themselves - the tables stay spilled, and the numbers are exactly those of the same work done in memory.
#  User intention (Andrew, 2026-12-11 11:22): "Yes do so and get the eye training more" (the slow look and save).
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.gram import Gram


def _gram(names, rows):
    """Intention: a gram that has seen these looks."""
    gram = Gram("cpu")
    gram.add(names, rows)
    return gram


def test_a_spilled_gram_adds_and_reads_a_block_without_coming_back():
    """Intention: the same looks added to a spilled gram and to one in memory give the same sums, and the spilled
    one is still spilled after the add and the block read."""
    names = ["a", "b", "c", "d"]
    first = torch.tensor([[0.5, -1.0, 2.0], [1.0, 0.0, -0.5], [-2.0, 1.5, 0.25], [0.0, 0.75, 1.0]])
    second = torch.tensor([[1.0, -0.25], [0.5, 2.0]])
    kept, spilled = _gram(names, first), _gram(names, first)
    assert spilled.pairwise.spill() > 0 and spilled.pairwise.spilled()
    kept.add(["c", "a"], second, weight=0.5)
    spilled.add(["c", "a"], second, weight=0.5)
    assert spilled.pairwise.spilled()
    block_kept, block_spilled = kept.block(["a", "c"]), spilled.block(["a", "c"])
    assert spilled.pairwise.spilled()
    for key in ("ii", "in", "nn", "c"):
        assert torch.equal(block_kept.pairwise[key], block_spilled.pairwise[key])
        assert torch.equal(kept.pairwise[key], spilled.pairwise[key])
