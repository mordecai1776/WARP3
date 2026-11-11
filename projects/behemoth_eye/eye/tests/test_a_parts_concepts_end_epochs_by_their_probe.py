# WARP2/projects/behemoth_eye/eye/tests/test_a_parts_concepts_end_epochs_by_their_probe.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_parts_concepts_end_epochs_by_their_probe.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart), pairs/pop_pair.py (PopPair.whole_set), pairs/pop_net.py
#              (PopNet._epoch_due), eye/turn_clock.py (turn); torch.
#  Description:
#    A part's class concepts are taught their whole kept set in every step (EyePart._fit), as the say pair is
#    (BUILD_LOG 1094), so they are marked whole_set: an epoch ends when the ability probe has been filled, not after
#    500 batches of a stream they never see. Only at an epoch's end can a pair grow a node. Measured 2026-11-05
#    (why6): 768 steps in a 300 s turn left the pairs at 1-2 nodes and 72% of their own pictures right.
#  User intention (Andrew, 2026-11-05): "if it is not we need to figure out why and correct"; no set numbers.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.turn_clock import turn  # noqa: E402
from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402


def test_a_parts_concepts_are_taught_as_a_whole_set_and_their_epochs_turn(tmp_path):
    """Intention: after one lesson inside a turn, every class pair is whole_set and has ended at least one epoch."""
    torch.manual_seed(0)
    classes = ["left", "right"]
    inputs = torch.rand(12, 3, 16, 16)
    labels = [classes[i % 2] for i in range(12)]
    book = EyeBook(tmp_path, device="cpu")
    with turn(60.0):
        book.learn("task: sides", inputs, labels, classes, "image", everything=False)
    part = book.pair("task: sides", classes, "image")
    for c in classes:
        net = book.warp.eye.concepts.pairs[part.concept(c)].pair.normal
        assert net.whole_set is True, f"{c}: not taught as a whole set"
        assert net.epoch >= 1, f"{c}: no epoch ended in {net.batches} steps"
