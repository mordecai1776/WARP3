# WARP3/projects/behemoth_eye/eye/tests/test_a_part_with_more_classes_than_wake_can_read.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_part_with_more_classes_than_wake_can_read.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart.read), eye/eye.py (8); torch.
#  Description:
#    A part with more classes than the Eye wakes for one read (8) still reads: a class that did
#    not wake has no strength, so its share is nought, and the shares still sum to one. Before, read() looked up every
#    class's strength and stopped with KeyError on the first that did not wake (fashion_mnist, 10 classes,
#    2026-11-05 00:40).
#  User intention (Andrew, 2026-11-05): "we need to make sure that the eye learns at the rate of the current standard
#    ... if it is not we need to figure out why and correct."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402


def test_more_classes_than_wake_still_read(tmp_path):
    """Intention: one class more than wakes; every read gives a share for every class, summing to one."""
    torch.manual_seed(0)
    classes = [f"c{i}" for i in range(10)]
    inputs = torch.rand(len(classes) * 2, 3, 16, 16)
    labels = classes * 2
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: many", inputs, labels, classes, "image")
    read = book.read("task: many", inputs[:3])
    assert len(read) == 3
    for shares in read:
        assert sorted(shares) == sorted(classes)
        assert abs(sum(shares.values()) - 1.0) < 1e-6
