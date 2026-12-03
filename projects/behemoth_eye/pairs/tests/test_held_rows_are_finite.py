# WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_are_finite.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_are_finite.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/pop_pair.py (PopPair), pairs/pop_net.py (hold, restore),
#              pairs/fronts.py; torch.
#  Description:
#    Proves:
#      - a row with an infinite value is not held back for checking;
#      - a pair saved with such rows comes back without them, says how many
#        it let go, and its check is no longer fixed by them.
#  User intention (Andrew, 2026-10-25): concept pairs are saved and retrained,
#    not thrown away - a pair whose check cannot move is not being taught.
#    Found 2026-11-20: 2 of 4,085 saved pairs held 13 rows with +inf (the
#    "game" pair, stuck at exactly 50% since 11-14). BUILD_LOG 2140.
# ============================================================================
"""Intention: the rows a pair is checked on are real numbers."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import PopPair  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR, named_vector  # noqa: E402


def _rows():
    """Intention: four plain rows."""
    return torch.stack([named_vector({"a": float(n), "b": 1.0}) for n in range(1, 5)])


def test_a_row_with_infinity_is_not_held():
    """Intention: hold() keeps the finite rows and lets the infinite one go."""
    pair = PopPair("finite held", ["low", "high"], VECTOR)
    rows = _rows()
    rows[1, 0] = float("inf")
    pair.hold_rows(rows[:2], ["low", "high"])
    assert len(pair.normal.held_x) == 1
    assert all(bool(torch.isfinite(x).all()) for x in pair.normal.held_x)


def test_a_pair_saved_with_infinite_rows_comes_back_without_them():
    """Intention: rows saved before the fix are not brought back; the count let go is said."""
    pair = PopPair("finite restore", ["low", "high"], VECTOR)
    rows = _rows()
    pair.hold_rows(rows[:2], ["low", "high"])
    kept = pair.kept()
    bad = kept["normal"]["held_x"][0].clone()
    bad[0] = float("inf")
    kept["normal"]["held_x"][0] = bad
    held = io.BytesIO()
    torch.save(kept, held)
    held.seek(0)
    back = PopPair.restore(torch.load(held, weights_only=False), device="cpu")
    assert len(back.normal.held_x) == 1
    assert all(bool(torch.isfinite(x).all()) for x in back.normal.held_x)
    assert any(e.get("type") == "non_finite_held_rows_let_go" and e.get("count") == 1 for e in back.normal.events)
    assert 0.0 <= back.normal.check()["accuracy"] <= 1.0
