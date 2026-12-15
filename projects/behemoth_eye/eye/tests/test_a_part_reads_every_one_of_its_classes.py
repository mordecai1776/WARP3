# WARP3/projects/behemoth_eye/eye/tests/test_a_part_reads_every_one_of_its_classes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_part_reads_every_one_of_its_classes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.readings), eye/warp_eye.py (EyeBook), eye/activation.py (8); torch.
#  Description:
#    A part asked about its own classes reads every one of them, however many it has. The wake limit
#    (8) is the master's, for a read with no class list; a part with more classes than that
#    could never answer a picture whose class was not among the ones that woke. Measured 2026-11-05 (why6) on
#    fashion_mnist, 10 classes: every class read 55% of unseen right; through the wake limit 35-40%.
#  User intention (Andrew, 2026-11-05): "if it is not we need to figure out why and correct"; and his standing
#    rule, no set numbers.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402


def test_every_class_of_a_part_is_read(tmp_path):
    """Intention: two more classes than wake; a read of the part gives a strength for every one of them."""
    torch.manual_seed(0)
    classes = [f"c{i}" for i in range(10)]
    inputs = torch.rand(len(classes), 3, 16, 16)
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: many", inputs, list(classes), classes, "image")
    part = book.pair("task: many", classes, "image")
    names = [part.concept(c) for c in classes]
    array, modality = part._as_piece(inputs[0])
    # Intention (BUILD_LOG 2971): the part reads back its own kept example, so it says so at the door and is counted.
    strengths, _ = book.warp.eye.readings(book.warp.piece(array, modality, not_dehydrated=True), names, part="task: many")
    assert sorted(strengths) == sorted(names), f"only {len(strengths)} of {len(names)} classes were read"


def test_the_master_reads_what_its_rule_woke(tmp_path):
    """Intention: a read with no class list reads the pairs the activation rule woke - no set number of them."""
    torch.manual_seed(0)
    classes = [f"c{i}" for i in range(10)]
    inputs = torch.rand(len(classes), 3, 16, 16)
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: many", inputs, list(classes), classes, "image")
    part = book.pair("task: many", classes, "image")
    array, modality = part._as_piece(inputs[0])
    strengths, _ = book.warp.eye.readings(book.warp.piece(array, modality, not_dehydrated=True))  # its own kept example
    # Intention (Andrew, 19:11: no hard cap anywhere): what woke is what the activation rule said, nothing more.
    assert strengths and set(strengths) <= set(book.warp.eye.concepts.pairs)
