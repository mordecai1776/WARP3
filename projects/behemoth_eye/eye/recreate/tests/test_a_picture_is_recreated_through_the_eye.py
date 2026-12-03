# WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_through_the_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_through_the_eye.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye), eye/recreate/through_the_eye.py (EyeRecreation, difference_picture).
#  Description:
#    The recreating lesson goes through the Eye itself. Checks: a lesson sees the picture with the Eye (a master
#    answer, the Eye's own concept pairs and nodes), draws with the Eye's draw pair from the master's answer, and
#    the picture comes back exactly; taught on one picture, the drawing from the master gets nearer to it; a
#    difference of nothing is middle grey; the curriculum goes smallest first and says each pass.
#  User intention (Andrew, 2026-11-26 16:09): the trainer must use the Eye in its correct set up.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.recreate.through_the_eye import EyeRecreation, difference_picture  # noqa: E402


def _edge(side: int = 8) -> np.ndarray:
    picture = np.full((3, side, side), 40, dtype=np.uint8)
    picture[:, :, side // 2:] = 210
    return picture


def test_a_lesson_goes_through_the_eye_and_the_drawing_gets_nearer():
    eye = Eye(slots=4, device="cpu")
    course = EyeRecreation(eye, say=lambda line: None)
    first = course.lesson("edge", _edge())
    assert first["left"] > 0.0 and isinstance(first["fired"], list)
    assert course.painter.pair is not None and len(eye.activation_nodes) == len(eye.concepts.pairs) + len(eye.actions.pairs)
    for _ in range(5):
        last = course.lesson("edge", _edge())
    assert last["left"] < first["left"], "taught the picture from the master's answer, the drawing did not get nearer"


def test_no_difference_is_middle_grey():
    assert set(np.unique(difference_picture(np.zeros((3, 4, 4), dtype=np.int16)))) <= {127, 128}


def test_the_curriculum_goes_smallest_first_and_says_each_pass():
    said = []
    passes = EyeRecreation(Eye(slots=4, device="cpu"), say=said.append).run({"edge": _edge()}, stages=3)
    assert [p["stage"] for p in passes] == sorted(p["stage"] for p in passes) and passes[0]["stage"] == 0
    assert len(said) == len(passes) and all("back exactly" in line for line in said)
