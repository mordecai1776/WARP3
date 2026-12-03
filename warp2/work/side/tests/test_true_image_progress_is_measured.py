# WARP3/warp2/work/side/tests/test_true_image_progress_is_measured.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_true_image_progress_is_measured.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py, warp2/work/side/progress.py,
#              warp2/work/side/tests/test_true_image_lessons.py (_step).
#  Description:
#    The true-image step measures its own turn: the share of the turn's
#    lessons the concept fixed better than leaving them. Before, a turn that
#    ended well measured nothing, so the step's progress record kept only
#    the one turn that failed (score 0) for hours. BUILD_LOG 901.
#  User intention (Andrew): "is each step's measured progress rising against
#    its own history?" (the hourly check) — it can only be read if it is kept.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace


def _hook():
    """Intention: the step, only to call its progress hook (no state is touched)."""
    from warp2.work.side.true_image_lessons import TrueImageLessonsStep
    return TrueImageLessonsStep(SimpleNamespace(root=".", state="."))


def test_the_share_of_lessons_helped_is_the_turns_progress():
    """Intention: 3 of 4 lessons helped is 0.75; none taught or no count is nothing measured."""
    step = _hook()
    assert step.progress({"taught": 4, "helped": 3}) == 0.75
    assert step.progress({"taught": 2, "helped": 0}) == 0.0
    assert step.progress({"taught": 0, "helped": 0}) is None
    assert step.progress({"taught": 4}) is None
    assert step.progress({"taught": True, "helped": 1}) is None
    assert step.progress(None) is None


def test_a_turn_that_ended_well_is_measured_in_the_record():
    """Intention: through the turn book's own reader, an ok turn gives a number, not None."""
    from warp2.work.side import progress
    gain, _ = progress.turn_progress(_hook(), {"outcome": "ok", "value": {"taught": 5, "helped": 2}}, None)
    assert gain == 0.4


def test_a_real_turn_says_how_many_lessons_helped(tmp_path, monkeypatch):
    """Intention: the turn's answer carries `helped`, between 0 and the lessons taught, and the hook reads it."""
    from warp2.work.side.tests.test_true_image_lessons import _step
    _, step = _step(tmp_path, monkeypatch)
    said = step.body()
    assert isinstance(said["helped"], int) and 0 <= said["helped"] <= said["taught"]
    assert 0 <= said["judged_helped"] <= said["judged"] <= said["taught"]
    expected = None if said["judged"] == 0 else said["judged_helped"] / said["judged"]
    assert step.progress(said) == expected


def test_a_turn_is_measured_on_the_lessons_it_was_judged_on():
    """Intention (BUILD_LOG 845, 907): nothing-to-see lessons and lessons another learner took do not count either way;
    a turn judged on none measured nothing; an answer with no judged count is read as before."""
    step = _hook()
    assert step.progress({"taught": 44, "helped": 3, "judged": 12, "judged_helped": 3}) == 0.25
    assert step.progress({"taught": 5, "helped": 0, "judged": 0, "judged_helped": 0}) is None
    assert step.progress({"taught": 4, "helped": 3}) == 0.75
    assert step.progress({"taught": 4, "helped": 3, "judged": True, "judged_helped": 1}) == 0.75
