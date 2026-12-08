# WARP3/projects/behemoth_eye/eye/tests/test_hidden_birth_rows_are_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_hidden_birth_rows_are_kept.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/hidden_birth.py (HiddenBirth), eye/eye.py (Eye._new_hidden,
#              Eye._renamed), eye/keeping.py (kept, restored); torch.
#  Description:
#    BUILD_LOG 2799 (Muse 3351): a new hidden pair's birth rows - what it is and what it is not - are kept on the
#    Eye, go with it when it is named, are saved with the Eye and come back on load, and can teach it again. Fails
#    on the old code: the Eye had no hidden_birth and the rows were let go with the turn.
#  User intention (Andrew, muse-503): everything is kept, even from a failed run; (muse-510) compact suffices.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.hidden_birth import HiddenBirth  # noqa: E402
from behemoth_eye.eye.concepts import CONCEPT_INPUT  # noqa: E402


def test_the_book_keeps_renames_and_teaches_again() -> None:
    """Intention: rows kept compact, moved with a rename, and given back as (inputs, labels); too-big numbers kept whole."""
    book = HiddenBirth()
    book.record("hidden 1", torch.ones(2, 4), torch.zeros(3, 4))
    assert book.rows["hidden 1"]["is"].dtype == torch.float16
    book.rename("hidden 1", "bear")
    inputs, labels = book.teaching("bear")
    assert inputs.shape == (5, 4) and labels == [True, True, False, False, False]
    assert book.teaching("hidden 1") is None
    book.record("big", torch.full((1, 2), 1e6), torch.empty(0))
    assert book.rows["big"]["is"].dtype == torch.float32 and book.teaching("big")[1] == [True]


def test_a_new_hidden_pair_keeps_its_birth_rows_through_a_save() -> None:
    """Intention: the Eye records the rows it was born from, and a saved and loaded Eye still has them."""
    eye = Eye(slots=4, device="cpu")
    members = torch.randn(3, CONCEPT_INPUT) + 2.0
    others = torch.randn(4, CONCEPT_INPUT) - 2.0
    run = SimpleNamespace(first_state=None)
    name = eye._new_hidden(["p1"], (), members, others, run, "test")
    assert name and name in eye.hidden_birth.rows
    inputs, labels = eye.hidden_birth.teaching(name)
    assert inputs.shape == (7, CONCEPT_INPUT) and labels.count(True) == 3
    back = keeping.restored(keeping.kept(eye), "cpu")
    assert torch.allclose(back.hidden_birth.teaching(name)[0], inputs)
