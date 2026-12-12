# WARP3/projects/behemoth_eye/eye/tests/test_a_cascades_sets_are_written_in_one_go.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_cascades_sets_are_written_in_one_go.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/relations/book.py (RelationBook.saw, saw_many, HOLD_EVERY); torch.
#  Description:
#    A cascade's sets written in one go (saw_many) leave exactly the sums the same sets leave written one at a time
#    (saw): the learned-from, held-back and own sums, and the count of sets - so the one write a run of sets costs
#    instead of one a set changes nothing the Eye knows.
#  User intention (Andrew, 2026-12-11 11:22): "Yes do so and get the eye training more".
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.relations.book import HOLD_EVERY, RelationBook


def _sets():
    """Intention: twelve cycles - runs of the same names, a change of names, one more name in the middle."""
    gen = torch.Generator().manual_seed(3)
    out = []
    for cycle in range(12):
        names = ["a", "b", "c"] if cycle < 5 or cycle > 7 else ["a", "b", "c", "d"]
        out.append({n: torch.randn(2, generator=gen) for n in names})
    return out


def test_one_go_leaves_the_same_sums_as_one_at_a_time():
    """Intention: every table of every set of sums equal, and the same number of sets counted."""
    one, many = RelationBook("cpu"), RelationBook("cpu")
    for s in _sets():
        one.saw(s, own=True)
    said = many.saw_many(_sets(), own=True)
    assert one.sets == many.sets == 12 and len(said) == 3
    assert HOLD_EVERY <= 12
    for a, b in ((one.train, many.train), (one.held, many.held), (one.own, many.own)):
        assert a.names == b.names
        for key in ("ii", "in", "nn", "c"):
            assert torch.allclose(a.pairwise[key], b.pairwise[key], atol=1e-5)
        for key in a.single:
            assert torch.allclose(a.single[key], b.single[key], atol=1e-5)
