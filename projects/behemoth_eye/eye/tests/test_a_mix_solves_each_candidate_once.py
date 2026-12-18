# WARP3/projects/behemoth_eye/eye/tests/test_a_mix_solves_each_candidate_once.py
#
# Pathway: WARP3/projects/behemoth_eye/eye/tests/test_a_mix_solves_each_candidate_once.py
# Used by: CHECK_FIXES.bat.
# Uses: RelationBook, the mix solver, pytest and torch.
# Description: A held-back mix retains an accepted solve for the next residual.
# User intention: Preserve held-back checks while removing repeated work.

import torch

from projects.behemoth_eye.eye.relations.book import RelationBook
from projects.behemoth_eye.eye.relations import mixes


def test_a_mix_solves_each_candidate_once(monkeypatch):
    book = RelationBook()
    first = torch.tensor([-0.5, -0.5, 0.5, 0.5])
    second = torch.tensor([-0.5, 0.5, -0.5, 0.5])
    noise = torch.tensor([-0.5, 0.5, 0.5, -0.5])
    for _ in range(20):
        book.saw({"target": 0.6 * first + 0.4 * second + 0.15 * noise, "first": first, "second": second})

    solved = []
    solve = mixes._weights

    def record(correlation, parts, target, noise):
        solved.append(tuple(parts))
        return solve(correlation, parts, target, noise)

    monkeypatch.setattr(mixes, "_weights", record)
    result = book.mix("target")
    assert set(result["parts"]) == {"first", "second"}
    assert result["held"] > 0.9
    assert len(solved) == len(set(solved)), solved

