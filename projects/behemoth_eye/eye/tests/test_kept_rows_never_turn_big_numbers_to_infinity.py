# WARP3/projects/behemoth_eye/eye/tests/test_kept_rows_never_turn_big_numbers_to_infinity.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_kept_rows_never_turn_big_numbers_to_infinity.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/kept_rows.py (KeptRows, compact_copy), eye/warp_eye.py
#              (WarpEye._example_key); torch, numpy.
#  Description:
#    The kept rows were saved in half precision, which holds numbers up to
#    65,504 only. Measured 2026-11-20 on the live Eye: the "blocks: game"
#    pairs' held-back rows had +inf at place 455 on every "right" row, so the
#    pair always gave one answer and its check sat at 50% since 2026-11-14.
#    On the old code a row with 100,000 in it comes back as infinity, and a
#    saved infinite row is given back; both tests below fail there.
#  User intention (Andrew): "Even if it failed it learned" (keep everything,
#    muse-503); compact suffices (muse-510).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.kept_rows import KeptRows  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402

PART, NAMES = "blocks: game", ["right", "wrong"]


def _pending(rows):
    """Intention: one part with one kept example carrying the given rows."""
    return {PART: [(np.zeros((1, 4), dtype=np.float32), "records", "right", 1.0, rows)]}


def test_a_number_too_big_for_half_comes_back_as_it_was():
    """Intention: 100,000 is saved and restored as 100,000, never as infinity; small rows still save at half size."""
    rows = torch.tensor([[0.5, 100000.0, -3.0, 1.0]])
    kept = KeptRows(WarpEye._example_key, room=lambda: 0)
    stored = kept.pack(_pending(rows), {PART: NAMES})
    bare = {PART: [i[:4] + (None,) for i in _pending(rows)[PART]]}
    assert kept.restore(bare, stored, {PART: NAMES}) == 1
    back = bare[PART][0][4]
    assert bool(torch.isfinite(back).all())
    assert torch.equal(back, rows)
    small = kept.pack(_pending(torch.tensor([[0.5, 2.0, -3.0, 1.0]])), {PART: NAMES})
    assert small[PART]["rows"][0][1].dtype == torch.float16


def test_a_saved_row_that_is_not_finite_is_read_again_not_given_back():
    """Intention: a rows file written before the fix (inf in it) gives that example nothing; it is read again."""
    bad = torch.tensor([[0.5, float("inf"), -3.0, 1.0]], dtype=torch.float16)
    key = WarpEye._example_key(np.zeros((1, 4), dtype=np.float32), "records", "right")
    stored = {PART: {"stamp": NAMES, "rows": [(key, bad)]}}
    bare = {PART: [(np.zeros((1, 4), dtype=np.float32), "records", "right", 1.0, None)]}
    assert KeptRows(WarpEye._example_key).restore(bare, stored, {PART: NAMES}) == 0
    assert bare[PART][0][4] is None
    carried = KeptRows(WarpEye._example_key, room=lambda: 0).pack(bare, {PART: NAMES}, before=stored)
    assert PART not in carried
