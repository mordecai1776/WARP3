# WARP3/projects/behemoth_eye/eye/tests/test_a_label_is_fitted_until_it_stops_rising.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_label_is_fitted_until_it_stops_rising.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/lesson_look.py (FitUntilStill); torch.
#  Description:
#    After a look, the lesson's kept rows become the Eye's own weighted block for the label's concept: every kept
#    piece once, its own label's pieces as "is" and the others as "is not", each with its rows and how many looks
#    they are (the stepping itself is concept_blocks.fitted_block's, tested in its own tests).
#  User intention (Andrew, 2026-12-06 16:24): "you can learn from as little as one example you just overfit faster".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.lesson_look import FitUntilStill  # noqa: E402


def test_the_kept_rows_become_a_block_with_both_sides():
    """Intention: each kept piece is one block entry; its own label is "is", the others are "is not"."""
    kept = [("cat", torch.zeros(3, 4)), ("dog", torch.zeros(2, 4)), ("cat", torch.zeros(5, 4))]
    block = FitUntilStill.block_of(kept, "cat")
    assert [is_it for _read, is_it in block] == [True, False, True]
    assert [read["looks"] for read, _is_it in block] == [3, 2, 5]
    assert block[1][0]["inputs"].shape == (2, 4)
