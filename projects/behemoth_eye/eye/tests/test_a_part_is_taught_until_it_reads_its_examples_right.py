# WARP3/projects/behemoth_eye/eye/tests/test_a_part_is_taught_until_it_reads_its_examples_right.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_part_is_taught_until_it_reads_its_examples_right.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart.learn, EyePart._fit), eye/turn_clock.py (turn); torch.
#  Description:
#    Inside a turn, a part's lesson teaches its kept examples step after step until every one is read right or the
#    turn ends (as the say pair does since BUILD_LOG 1102); with no turn open it is one step, as before. Measured
#    2026-11-05: one step a lesson left the Eye at chance on fashion_mnist after 20 lessons while a small CNN on the
#    same pictures took 300 steps.
#  User intention (Andrew, 2026-11-05): "make sure that the eye learns at the rate of the current standard ... if it
#    is not we need to figure out why and correct"; 12:02 "Let's get all of this done then".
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


def _pictures(seed):
    """Intention: a bar on the left or on the right, on the same grey."""
    torch.manual_seed(seed)
    out, labels = [], []
    for i in range(16):
        x = torch.full((3, 16, 16), 0.5) + 0.02 * torch.randn(3, 16, 16)
        side = i % 2
        x[:, 2:14, (1 if side == 0 else 11):(5 if side == 0 else 15)] += 0.25
        out.append(x.clamp(0, 1))
        labels.append("left" if side == 0 else "right")
    return out, labels


def test_with_no_turn_a_lesson_is_one_step(tmp_path):
    """Intention: nothing changes outside a turn."""
    book = EyeBook(tmp_path, device="cpu")
    x, y = _pictures(0)
    said = book.learn("task: bars", x, y, ["left", "right"], "image", everything=False)
    assert said["task"]["steps"] == 1


def test_inside_a_turn_the_part_reads_its_own_examples_right(tmp_path):
    """Intention: one lesson inside a turn, and the part reads the pictures it was taught right."""
    book = EyeBook(tmp_path, device="cpu")
    x, y = _pictures(1)
    with turn(240.0):
        said = book.learn("task: bars", x, y, ["left", "right"], "image", everything=False)
    assert said["task"]["steps"] > 1
    got = [max(r, key=r.get) for r in book.read("task: bars", x)]
    assert sum(g == t for g, t in zip(got, y)) / len(y) >= 0.8
