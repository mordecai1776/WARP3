# WARP3/projects/behemoth_eye/eye/tests/test_the_warps_door_to_the_eye_takes_dehydrated_tags_only.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_warps_door_to_the_eye_takes_dehydrated_tags_only.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye.piece - the warp's one door), eye/heads/web.py (WEB).
#  Description:
#    BUILD_LOG 2512. The warp's door to the Eye takes the DEHYDRATED TAG FORM and nothing else: a formed tag goes
#    through, a picture or a row of numbers is refused with the rule in the message, and the only way past is for
#    the caller to say `not_dehydrated=True`, which exists so that the Eye reading back one of its own kept
#    examples can be found by its own word instead of by reading every call. Nothing may say it to teach the Eye
#    something new.
#  User intention (Andrew, 2026-12-01 21:46): "the eye should only be able to learn on dehydrated tags it should
#    only be able to run in that form." And 2026-11-13: "everything should run from dehydrated forms."
# ============================================================================
"""The warp may only teach and read the Eye in the dehydrated tag form."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import numpy as np
import pytest

from behemoth_eye.eye.heads.web import WEB
from behemoth_eye.eye.warp_eye import WarpEye

A_TAG = [{"name": "the next part of kind value", "weight": 1.0,
          "why": "which of the dehydration's ways will say it most cheaply", "holds": []}]


def _door(tmp_path):
    """Intention: a WarpEye of its own, so nothing here touches a real Eye."""
    return WarpEye(tmp_path / "eye")


def test_a_formed_tag_goes_through(tmp_path):
    piece = _door(tmp_path).piece(A_TAG, WEB)
    assert piece is not None


def test_a_picture_is_refused_with_the_rule_in_the_message(tmp_path):
    door = _door(tmp_path)
    with pytest.raises(ValueError) as refused:
        door.piece(np.zeros((4, 4), dtype=np.float32), "picture")
    said = str(refused.value)
    assert "learns and runs on dehydrated tags" in said and "picture" in said and WEB in said
    assert "Dehydrate it into a formed tag first" in said


def test_rows_of_numbers_are_refused_too(tmp_path):
    door = _door(tmp_path)
    with pytest.raises(ValueError):
        door.piece(np.zeros((1, 8), dtype=np.float32), "records")


def test_the_only_way_past_is_to_say_so(tmp_path):
    """Intention: the Eye reading back one of its own kept examples says so in the name of the argument, so every
    such place is findable by that word and a new teacher cannot slip through by accident.

    What is asserted is the RULE and not the Eye's heads: without the word the form rule refuses it; with the word
    the form rule is silent and what comes next is the Eye's own business - a fresh Eye has no head called
    "records" at all, so a KeyError from the head registry is proof the gate let it by.
    """
    door = _door(tmp_path)
    rows = np.zeros((1, 8), dtype=np.float32)
    with pytest.raises(ValueError):
        door.piece(rows, "records")
    with pytest.raises(KeyError):
        door.piece(rows, "records", not_dehydrated=True)
