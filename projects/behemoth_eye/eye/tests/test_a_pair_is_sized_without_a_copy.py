# WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_a_copy.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_a_copy.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/keeping.py (pair_bytes, tensor_bytes), projects/behemoth_eye/pairs/pop_pair.py
#              (PopPair.held, PopPair.kept), projects/behemoth_eye/pairs/resting_rows.py (RestingRows.in_memory); torch.
#  Description:
#    BUILD_LOG 2969. make_room sized every pair it let go through kept(), which clones every weight; 12 of 92
#    thread dumps of the slow teach child of 2026-12-15 sat inside that clone. Now a pair is sized from what it
#    holds now (held()), never copied, and resting rows are neither woken nor counted.
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

import torch  # noqa: E402

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402
from behemoth_eye.pairs.resting_rows import RestingRows  # noqa: E402


def _pair():
    """Intention: one small real pair on the processor."""
    return PopPair("sized", ["yes", "no"], device="cpu")


def test_sizing_a_pair_does_not_copy_it():
    """Intention: pair_bytes never calls kept() on a pair that can say what it holds (old code did, and fails)."""
    pair = _pair()

    # Intention: fail loudly if sizing a pair copies its weights.
    def no_copy():
        raise AssertionError("kept() copies every weight; sizing must not call it")
    pair.kept = no_copy
    assert keeping.pair_bytes(pair) > 0


def test_the_size_is_the_weights_kept_would_carry():
    """Intention: the uncopied size counts at least the weights kept() copies, and no more than all it carries."""
    pair = _pair()
    held = keeping.pair_bytes(pair)
    weights = sum(t.numel() * t.element_size() for side in (pair.normal, pair.inverse)
                  for t in side.model.state_dict().values() if torch.is_tensor(t))
    assert weights <= held <= keeping.tensor_bytes(pair.kept())


def test_resting_rows_are_not_woken_to_be_sized():
    """Intention: rows resting in their file are not read back by in_memory(), and hold no memory to count."""
    rows = RestingRows(4)
    rows.append(torch.ones(8))
    assert len(rows.in_memory()) == 1
    rows.rest()
    assert rows.in_memory() == []
    assert rows._where is not None
    assert len(rows) == 1
