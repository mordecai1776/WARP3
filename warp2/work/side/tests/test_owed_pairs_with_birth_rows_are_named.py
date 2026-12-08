# WARP3/warp2/work/side/tests/test_owed_pairs_with_birth_rows_are_named.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_owed_pairs_with_birth_rows_are_named.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._birth_rows_said, EyeStep._owed_names),
#              projects/behemoth_eye/eye/hidden_birth.py (HiddenBirth); torch.
#  Description:
#    BUILD_LOG 2803 (Muse 3359): the train_eye receipt names the owed pairs each birth-row book keeps rows for, and
#    counts the owed pairs of its kind it keeps none for. Fails on the old code: _birth_rows_said took no owed names
#    and had no _owed_names.
#  User intention (Andrew, muse-468): every network the master used is retrained; the receipt shows which can be.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import torch

from projects.behemoth_eye.eye.hidden_birth import HiddenBirth
from warp2.work.side.eye import EyeStep


def _eye():
    """Intention: an Eye with two owed hidden pairs (one with rows) and two owed synthetic pairs (none with rows)."""
    kinds = {"hidden 1": "hidden", "hidden 2": "hidden", "<wt:a>": "synthetic", "<wt:b>": "synthetic", "cat": "concept"}
    eye = SimpleNamespace(hidden_birth=HiddenBirth(), synthetic_birth=HiddenBirth(),
                          concepts=SimpleNamespace(pairs={n: SimpleNamespace(kind=k) for n, k in kinds.items()}))
    eye.hidden_birth.record("hidden 1", torch.ones(2, 3), torch.zeros(1, 3))
    eye.hidden_birth.record("hidden 9", torch.ones(1, 3), torch.zeros(1, 3))  # kept, not owed: not named
    return eye


def test_owed_pairs_with_rows_are_named_and_the_rest_counted() -> None:
    """Intention: owed pairs with rows are named and the rest counted."""
    owed = ["hidden 1", "hidden 2", "<wt:a>", "<wt:b>", "cat"]
    said = EyeStep._birth_rows_said(_eye(), owed)
    assert said["hidden_birth"]["owed"] == {"named_with_rows": ["hidden 1"], "at_zero": 1}
    assert said["synthetic_birth"]["owed"] == {"named_with_rows": [], "at_zero": 2}
    assert said["hidden_birth"]["pairs"] == 2


def test_owed_names_read_from_the_master_use_book() -> None:
    """Intention: owed names read from the master use book."""
    warp = SimpleNamespace(used_by_master=SimpleNamespace(rows={"a": {"owed": True}, "b": {"owed": False}}))
    assert EyeStep._owed_names(warp) == ["a"]
    assert EyeStep._owed_names(object()) is None


def test_without_owed_names_the_count_is_as_before() -> None:
    """Intention: without owed names the count is as before."""
    assert "owed" not in EyeStep._birth_rows_said(_eye())["hidden_birth"]
