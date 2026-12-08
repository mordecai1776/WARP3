# WARP3/projects/behemoth_eye/eye/tests/test_synthetic_birth_rows_are_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_synthetic_birth_rows_are_kept.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/eye.py (Eye.see -> Eye._synthetic_from, Eye.synthetic_birth),
#              eye/hidden_birth.py (HiddenBirth), eye/keeping.py (kept, restored); torch.
#  Description:
#    BUILD_LOG 2801 (Muse 3355): a token given with no concept becomes a synthetic pair taught here and away; the
#    rows it was taught on are now kept on the Eye with who gave the token and on which piece, saved with the Eye
#    and given back on load, so it can be taught again. Fails on the old code: the Eye had no synthetic_birth and
#    the rows went with the turn.
#  User intention (Andrew, muse-503): everything is kept, even from a failed run; (muse-510) compact suffices.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.hidden_birth import HiddenBirth  # noqa: E402


def test_the_book_keeps_who_gave_it_through_a_save_shape() -> None:
    """Intention: `by` and `piece` are kept, renamed with the pair and given back by restore; none when not given."""
    book = HiddenBirth()
    book.record("I", torch.ones(1, 3), torch.zeros(2, 3), by="Andrew", piece="piece 4")
    book.record("hidden 1", torch.ones(1, 3), torch.zeros(1, 3))
    book.rename("I", "speaker")
    back = HiddenBirth()
    back.restore(book.kept())
    assert back.rows["speaker"]["by"] == "Andrew" and back.rows["speaker"]["piece"] == "piece 4"
    assert "by" not in back.rows["hidden 1"]
    assert back.teaching("speaker")[1] == [True, False, False]


def test_a_given_token_keeps_its_birth_rows_and_giver_through_a_save() -> None:
    """Intention: the Eye keeps the rows a synthetic pair was taught on at birth, here first, with its giver."""
    eye = Eye(slots=4, device="cpu")
    data, meta = eye.heads.readers["text"].read("went home early")
    taken = eye.heads.take("text", data, meta)
    seen = eye.see(taken, person_tags=[("I", "data", (-0.5,), (1.0,), 1.0, "Andrew")])
    assert "I" in seen.made
    kept = eye.synthetic_birth.rows["I"]
    assert kept["by"] == "Andrew" and kept["piece"].startswith("piece ")
    inputs, labels = eye.synthetic_birth.teaching("I")
    assert labels.count(True) >= 1 and labels.count(False) >= 1 and inputs.shape[0] == len(labels)
    assert "I" not in eye.hidden_birth.rows
    back = keeping.restored(keeping.kept(eye), "cpu")
    assert torch.allclose(back.synthetic_birth.teaching("I")[0], inputs)
    assert back.synthetic_birth.rows["I"]["by"] == "Andrew"
