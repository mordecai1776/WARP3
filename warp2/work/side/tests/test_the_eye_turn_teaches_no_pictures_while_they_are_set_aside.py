# WARP3/warp2/work/side/tests/test_the_eye_turn_teaches_no_pictures_while_they_are_set_aside.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_turn_teaches_no_pictures_while_they_are_set_aside.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._pictures_set_aside, _retrain_owed_raw); (stdlib) types.
#  Description:
#    The Eye's training step asks the Eye's own list whether its picture part is set aside. When it is, the
#    retraining of raw picture concepts does not read one owed row; when it is not, or the Eye has no list (a
#    stand-in), the step goes on as before.
#  User intention (Andrew, 2026-12-03 17:12): "IF PARTS OF THE EYE ARE NOT BEING TRAINED IN THAT FORM THEY ARE
#    USELESS ... YOU HAVE JUST BEEN HAVEING IT MAKE THINGS THAT WILL HAVE TO BE THROWN AWAY".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.side.eye import EyeStep


def _warp(names):
    """Intention: a stand-in Eye whose list of parts set aside holds these names."""
    return SimpleNamespace(set_aside=SimpleNamespace(names=lambda: set(names)))


def test_the_step_reads_the_eyes_own_list():
    """Intention: set aside means the picture part is named in the list; no list means nothing is set aside."""
    assert EyeStep._pictures_set_aside(_warp(["pictures", "parts: dog"]))
    assert not EyeStep._pictures_set_aside(_warp(["sounds: esc50"]))
    assert not EyeStep._pictures_set_aside(SimpleNamespace())


def test_no_owed_picture_retrain_is_read_while_pictures_are_set_aside():
    """Intention: the retraining of raw picture concepts stops before it reads anything."""
    def never(warp):
        raise AssertionError("an owed picture row was read while the picture part is set aside")
    step = SimpleNamespace(_pictures_set_aside=EyeStep._pictures_set_aside, _owed_raw_row=never)
    said = {}
    assert EyeStep._retrain_owed_raw(step, _warp(["pictures"]), None, said, 10.0, 0.0) is None
    assert "retrained_after_master_use" not in said
