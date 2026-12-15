# WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_keeps_its_draw_lesson.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_keeps_its_draw_lesson.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_pictures.py (EyePictures.generate), eye/warp_eye.py (save_actions, answers.json); stdlib json.
#  Description:
#    When the WARP draws a picture, the Eye's draw action is taught that drawing was right, and that lesson is
#    written to answers.json at once - even while the Eye's paced whole save is held back. Fails on the old code:
#    the lesson stayed in the child's memory and was lost when the child ended (draw "did" 0 after 13 drawn rounds).
#  User intention (Andrew, 2026-11-22 16:50): "we need to get the action side fixed". BUILD_LOG 2966.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def test_a_drawing_writes_its_draw_lesson_while_the_whole_save_is_held_back(tmp_path):
    """Intention: the paced save is held back (as in a live child); the draw lesson still reaches the disk."""
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path / "state", longest=32, device="cpu")
    pictures.warp.pace.due = lambda: False
    pictures.generate("sphere", tmp_path / "drawn.png", seed=1)
    answers = json.loads((pictures.warp.home / "answers.json").read_text(encoding="utf-8"))
    assert answers["draw"]["did"] == 1
