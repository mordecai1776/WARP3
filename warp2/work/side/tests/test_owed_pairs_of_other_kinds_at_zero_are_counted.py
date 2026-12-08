# WARP3/warp2/work/side/tests/test_owed_pairs_of_other_kinds_at_zero_are_counted.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_owed_pairs_of_other_kinds_at_zero_are_counted.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._birth_rows_said, EyeStep._owed_at_zero_elsewhere),
#              projects/behemoth_eye/eye/hidden_birth.py (HiddenBirth); torch.
#  Description:
#    BUILD_LOG 2805 (Muse 3361): owed pairs of kinds other than hidden or synthetic (a concept, e.g. a hidden
#    pair since named) with no kept birth rows are counted by kind in the train_eye receipt, so no owed pair with
#    no rows goes uncounted. A concept pair whose rows moved with its name is not counted. Fails on the old code:
#    no "owed_at_zero_elsewhere".
#  User intention (Andrew, muse-468): every network the master used is retrained; the receipt shows which can be.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import torch

from projects.behemoth_eye.eye.hidden_birth import HiddenBirth
from warp2.work.side.eye import EyeStep


def _eye():
    """Intention: owed pairs of four kinds; one concept keeps rows (named from a hidden pair), two do not."""
    kinds = {"hidden 2": "hidden", "<wt:a>": "synthetic", "cat": "concept", "dog": "concept", "fox": "concept",
             "red": "part"}
    eye = SimpleNamespace(hidden_birth=HiddenBirth(), synthetic_birth=HiddenBirth(),
                          concepts=SimpleNamespace(pairs={n: SimpleNamespace(kind=k) for n, k in kinds.items()}))
    eye.hidden_birth.record("fox", torch.ones(2, 3), torch.zeros(1, 3))
    return eye


def test_owed_pairs_of_other_kinds_with_no_rows_are_counted_by_kind() -> None:
    """Intention: concept and part pairs at zero are counted; hidden/synthetic stay in their books' counts."""
    said = EyeStep._birth_rows_said(_eye(), ["hidden 2", "<wt:a>", "cat", "dog", "fox", "red"])
    assert said["owed_at_zero_elsewhere"] == {"concept": 2, "part": 1}
    assert said["hidden_birth"]["owed"]["at_zero"] == 1 and said["synthetic_birth"]["owed"]["at_zero"] == 1


def test_without_owed_names_nothing_is_said() -> None:
    """Intention: with no master-use book there is no count (no record is not an empty record)."""
    assert "owed_at_zero_elsewhere" not in EyeStep._birth_rows_said(_eye())
