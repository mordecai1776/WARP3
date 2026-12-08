# WARP3/warp2/work/side/tests/test_birth_rows_are_said_in_the_receipt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_birth_rows_are_said_in_the_receipt.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._birth_rows_said), projects/behemoth_eye/eye/hidden_birth.py
#              (HiddenBirth.count); torch.
#  Description:
#    BUILD_LOG 2802 (Muse 3357): the train_eye receipt names each birth-row book and how much it keeps, so the
#    keeping is seen in the receipt and not only in the code. Fails on the old code: no _birth_rows_said, no count.
#  User intention (Andrew, muse-503): everything is kept; what is kept is shown.
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.hidden_birth import HiddenBirth
from warp2.work.side.eye import EyeStep


class _Eye:
    """Intention: an Eye with both books, one pair given by a person."""

    def __init__(self) -> None:
        """Intention: the stand-in's parts, set as the test needs."""
        self.hidden_birth = HiddenBirth()
        self.synthetic_birth = HiddenBirth()
        self.hidden_birth.record("hidden 1", torch.ones(2, 3), torch.zeros(3, 3))
        self.synthetic_birth.record("I", torch.ones(1, 3), torch.zeros(1, 3), by="Andrew", piece="piece 1")


def test_the_receipt_counts_each_book() -> None:
    """Intention: the receipt counts each book."""
    said = EyeStep._birth_rows_said(_Eye())
    assert said["hidden_birth"] == {"pairs": 1, "rows": 5, "with_giver": 0}
    assert said["synthetic_birth"] == {"pairs": 1, "rows": 2, "with_giver": 1}


def test_an_eye_without_books_says_none() -> None:
    """Intention: an eye without books says none."""
    assert EyeStep._birth_rows_said(object()) == {"hidden_birth": "none", "synthetic_birth": "none"}
