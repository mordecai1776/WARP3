# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_save_reads_back_one_tensor_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_save_reads_back_one_tensor_at_a_time.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : torch, numpy, eye/held_small/door.py (PairDoor.keep_only),
#              eye/held_small/pair_form.py (PairForm.back_checked).
#  Description:
#    keep_only's read-back check holds no whole second copy of the pair: a
#    tensor the book holds exactly is the saved one itself in the read-back,
#    and one the book does not hold exactly is still named as different.
#    Fails on the old code: keep_only read the whole pair back with
#    PairForm.back (a second copy of every tensor), and back_checked did not
#    exist. The 2026-12-06 14:59Z learn_sounds child died of memory there.
#  User intention (Andrew, 2026-11-22: nothing is thrown away; 2026-11-10
#    20:03: "It should not change what it sees just make it all in
#    dehydrated tag forms"). BUILD_LOG 2739.
# ============================================================================
"""A save's read-back compares one tensor at a time and makes no second copy of the pair."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.door import PairDoor  # noqa: E402
from behemoth_eye.eye.held_small.pair_form import PairForm  # noqa: E402
from behemoth_eye.eye.held_small.same import parts  # noqa: E402


def _pair():
    """Intention: a saved pair with a tensor, a learning parameter, an array and plain fields."""
    return {"weights": torch.arange(12, dtype=torch.float32).reshape(3, 4),
            "bias": torch.nn.Parameter(torch.tensor([-0.0, float("nan"), 1.5])),
            "counts": np.arange(5, dtype=np.int64), "seen": 12, "rate": 0.25}


def test_keep_only_never_reads_a_whole_second_copy(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 2739): keep_only checks the read-back one tensor at a time - never the whole pair again."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)

    def whole(self, kept):
        """Intention: the whole-copy read-back; calling it fails the test."""
        raise AssertionError("keep_only read a whole second copy of the pair")

    monkeypatch.setattr(PairForm, "back", whole)
    parts_said = door.keep_only(pairs / "one.pt", _pair())
    assert "read_back" in parts_said and door.kept == 1
    assert not (pairs / "one.pt").exists()
    door.close()


def test_what_the_book_holds_exactly_is_the_saved_thing_itself(tmp_path):
    """Intention (BUILD_LOG 2739): a tensor read back the same stands in as the saved one, with no copy."""
    door = PairDoor(tmp_path)
    form = door._form()
    saved, placed, into = _pair(), [], io.BytesIO()
    form.small_into(saved, into, placed)
    assert [id(x) for x in placed] == [id(saved["weights"]), id(saved["bias"]), id(saved["counts"])]
    back = form.back_checked(into.getvalue(), placed)
    assert back["weights"] is saved["weights"] and back["bias"] is saved["bias"] and back["counts"] is saved["counts"]
    assert parts(saved, back) == ""
    door.close()


def test_a_tensor_the_book_does_not_hold_exactly_is_named(tmp_path):
    """Intention (BUILD_LOG 2739): a tensor that does not read back the same is the one the check names."""
    door = PairDoor(tmp_path)
    form = door._form()
    saved, placed, into = _pair(), [], io.BytesIO()
    form.small_into(saved, into, placed)
    with torch.no_grad():
        saved["weights"][1, 2] = 99.0   # changed after it went into the book
    back = form.back_checked(into.getvalue(), placed)
    assert back["weights"] is not saved["weights"]
    assert parts(saved, back).startswith("/weights")
    assert back["bias"] is saved["bias"]
    door.close()
