# WARP2/projects/behemoth_eye/eye/errors/tests/test_nothing_to_see.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_nothing_to_see.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/nothing_to_see.py.
#  Description:
#    A lesson is "nothing to see" only when its error changed the picture
#    less than the step's own lowest quarter of recent lessons — same kind,
#    strength, shrink and size; rechecks and other steps are not counted;
#    with too few earlier lessons nothing is left out.
#  User intention (Andrew, 2026-10-28 03:16): "...then look into wiring the
#    dataset generation system to this part of the eye"; (2026-10-27) "we
#    need to leave some parts unknown so we dont have it feed weird answers
#    at times". BUILD_LOG 845.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.errors.nothing_to_see import FEWEST, NothingToSee  # noqa: E402

STEP = {"why": "lesson", "kind": "lens bending", "strength": 0.1, "smaller_by": 1, "rung": 2}


def _rows(values, **change):
    return [dict(STEP, off_shown=v, **change) for v in values]


def test_a_lesson_under_the_steps_own_lowest_quarter_is_nothing_to_see():
    results = _rows([0.01 * (i + 1) for i in range(40)])
    assert NothingToSee().of(results, dict(STEP, off_shown=0.005)) is True
    assert NothingToSee().of(results, dict(STEP, off_shown=0.30)) is False


def test_too_few_earlier_lessons_leave_nothing_out():
    results = _rows([0.5] * (FEWEST - 1))
    assert NothingToSee().of(results, dict(STEP, off_shown=0.0001)) is False


def test_only_the_same_step_and_size_and_real_lessons_set_the_mark():
    other = _rows([0.0001] * 40, rung=1) + _rows([0.0001] * 40, why="recheck") + _rows([0.0001] * 40, strength=0.2)
    mine = _rows([0.5] * 40)
    assert NothingToSee().mark(other, dict(STEP)) is None
    assert NothingToSee().of(other + mine, dict(STEP, off_shown=0.1)) is True


def test_the_lesson_itself_is_not_counted_in_its_own_mark():
    said = dict(STEP, off_shown=0.0001)
    results = _rows([0.5] * (FEWEST - 1)) + [said]
    assert NothingToSee().mark(results, said) is None
