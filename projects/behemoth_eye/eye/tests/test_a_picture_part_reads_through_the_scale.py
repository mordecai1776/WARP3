# WARP2/projects/behemoth_eye/eye/tests/test_a_picture_part_reads_through_the_scale.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_picture_part_reads_through_the_scale.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart), eye/concepts.py (ConceptBook.measured, picture_scale); torch.
#  Description:
#    A picture part's class concepts read through the Eye's running picture scale (build log 243), and each new
#    example moves the scale once. Without it the Eye's first look differs between pictures by only a few percent of
#    its size, and a concept learns the shared part and answers every picture the same - measured 2026-11-05 on
#    fashion_mnist: 100 steps left "is" and "is not" at -0.391 / -0.392; through the scale, 0.335 / -0.325.
#  User intention (Andrew, 2026-11-05): "if it is not we need to figure out why and correct."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402


def _pictures(seed):
    """Intention: two kinds of picture that differ only a little - a faint bar on the left, or on the right."""
    torch.manual_seed(seed)
    out, labels = [], []
    for i in range(16):
        x = torch.full((3, 16, 16), 0.5) + 0.02 * torch.randn(3, 16, 16)
        side = i % 2
        x[:, 4:12, (2 if side == 0 else 12):(4 if side == 0 else 14)] += 0.08
        out.append(x.clamp(0, 1))
        labels.append("left" if side == 0 else "right")
    return out, labels


def test_the_part_concepts_have_the_scale_and_new_examples_move_it_once(tmp_path):
    """Intention: every class concept of a picture part reads through the picture scale; one lesson of n examples
    counts each new example's rows once (the held-back ones are not taught)."""
    book = EyeBook(tmp_path, device="cpu")
    x, y = _pictures(0)
    book.learn("task: bars", x, y, ["left", "right"], "image", everything=False)
    eye = book.warp.eye
    for c in ("left", "right"):
        assert eye.concepts.pairs[f"task: bars: {c}"].scale is eye.concepts.picture_scale
    rows_each = eye.piece_rows(book.warp.piece((x[0] * 255).round().to(torch.uint8).numpy(), "picture")).shape[0]
    taught = book.warp.parts["task: bars"]["seen"] - book.warp.parts["task: bars"]["seen"] // 5
    assert eye.concepts.picture_scale.count == taught * rows_each
    before = eye.concepts.picture_scale.count
    book.learn("task: bars", x[:2], y[:2], ["left", "right"], "image", everything=False)
    assert eye.concepts.picture_scale.count <= before + 2 * rows_each, "the kept set is not counted again"


def test_a_part_concept_tells_its_pictures_apart_through_the_scale(tmp_path):
    """Intention: taught on its own kept rows, a class concept says "is" more on its pictures than on the others."""
    book = EyeBook(tmp_path, device="cpu")
    x, y = _pictures(1)
    book.learn("task: bars", x, y, ["left", "right"], "image", everything=False)
    eye = book.warp.eye
    kept = book.warp.pending["task: bars"]
    rows = torch.cat([k[4] for k in kept])
    is_left = [k[2] == "left" for k in kept for _ in range(k[4].size(0))]
    for _ in range(60):
        eye.teach_rows("task: bars: left", rows, is_left)
    s = eye.concepts.pairs["task: bars: left"].strength(rows, aside=False)
    mask = torch.tensor(is_left)
    assert float(s[mask].mean()) - float(s[~mask].mean()) > 0.2
