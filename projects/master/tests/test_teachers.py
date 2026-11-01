# WARP2/projects/master/tests/test_teachers.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_teachers.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/teachers.py. Stdlib otherwise.
#  Description:
#    Routing held to the finding it exists for: exactly one teacher per task,
#    chosen per KIND from what that teacher has actually been worth, with the
#    record moving on what happened rather than on what the teacher claimed.
#  User intention (Andrew, 2026-08-31):
#    Learn what the models already on this machine know — which turns out to
#    mean "learn from the right one, one task at a time", not "learn from all".
# ============================================================================
from __future__ import annotations

import pytest

import teachers


def _roster():
    return teachers.Roster(teachers=(
        teachers.Teacher("coder", kinds=("test", "build")),
        teachers.Teacher("prose", kinds=("describe",)),
        teachers.Teacher("generalist"),
    ))


def test_the_router_returns_one_teacher_and_no_shape_an_ensemble_fits_in():
    """THE FINDING THIS FILE EXISTS FOR.

    Intention: on students of 77M, 248M and 783M — the closest published scale
    to this master — adding teachers made the student monotonically WORSE at
    every size, because teachers hallucinate differently and the student
    averages the contradiction. So the return type is the safeguard: one
    teacher, or nothing, and no list a caller could be tempted to blend.
    """
    choice = teachers.choose("test", _roster())
    assert isinstance(choice, teachers.Choice)
    assert isinstance(choice.teacher, str)
    assert choice.teacher in ("coder", "generalist")
    # `considered` is a record of what was weighed, not a shortlist to combine.
    assert isinstance(choice.considered, tuple)
    assert choice.considered[0] == choice.teacher


def test_offering_more_than_one_teacher_for_one_task_is_refused():
    """Intention: a refusal and not a warning, because the failure it prevents
    is invisible — a student averaging two teachers that disagree produces a
    confident answer that is neither teacher's."""
    choice = teachers.choose("test", _roster())
    with pytest.raises(teachers.Ensembled) as raised:
        teachers.grade(choice, "x", True, teachers=["coder", "generalist"])
    assert "exactly one" in str(raised.value)
    # One is fine, and so is not saying.
    assert teachers.grade(choice, "x", True, teachers=["coder"]).accepted is True
    assert teachers.grade(choice, "x", True).accepted is True


def test_standing_is_per_kind_because_a_model_is_not_one_number():
    """Intention: a model excellent at tests and poor at prose has no single
    number, and giving it one is how the wrong teacher gets picked for half the
    work."""
    roster = _roster()
    for _ in range(30):
        roster.record("generalist", "test", helped=True)
        roster.record("generalist", "describe", helped=False)
    assert roster.standing("generalist", "test") > 0.9
    assert roster.standing("generalist", "describe") < 0.2
    assert teachers.choose("test", roster).teacher == "generalist"
    assert teachers.choose("describe", roster).teacher == "prose"


def test_a_teacher_that_waves_work_through_loses_standing_as_fast_as_a_bad_one():
    """Intention: the record moves on what HAPPENED, not on what the teacher
    claimed. A grader that accepts everything and a teacher that teaches badly
    produce the same outcome, so they must cost the same."""
    roster = _roster()
    for _ in range(40):
        roster.record("coder", "build", helped=False)
    assert roster.standing("coder", "build") < 0.15
    assert teachers.choose("build", roster).teacher == "generalist", (
        "a teacher whose work does not hold up is not the one to route to")


def test_a_teacher_nobody_has_watched_is_neither_trusted_nor_shut_out():
    """Intention: not so low that a new teacher can never be tried, not so high
    that it displaces one that has actually proven itself."""
    roster = _roster()
    assert roster.standing("coder", "test") == teachers.UNPROVEN
    for _ in range(40):
        roster.record("generalist", "test", helped=True)
    assert teachers.choose("test", roster).teacher == "generalist"
    # But an unproven teacher still beats one that has been measured bad.
    for _ in range(40):
        roster.record("generalist", "build", helped=False)
    assert teachers.choose("build", roster).teacher == "coder"


def test_a_kind_nobody_can_teach_returns_nothing_rather_than_a_wrong_answer():
    """Intention: "no teacher for this" is a real answer and the caller has to
    be able to see it. Returning the least-bad teacher would silently teach the
    student from something that does not know the subject."""
    narrow = teachers.Roster(teachers=(teachers.Teacher("prose", kinds=("describe",)),))
    assert teachers.choose("describe", narrow) is not None
    assert teachers.choose("test", narrow) is None
    assert teachers.choose("test", teachers.Roster()) is None


def test_only_work_the_teacher_accepted_becomes_a_lesson():
    """Intention: on-policy — the student generates and the teacher grades what
    the student actually said. What it rejected is not a lesson to train on, it
    is a thing that did not work."""
    choice = teachers.choose("test", _roster())
    kept = teachers.lesson(teachers.grade(choice, "good work", accepted=True, weight=0.8))
    assert kept["keep"] is True and kept["weight"] == 0.8
    assert kept["from"] == choice.teacher, "which teacher it came from is answerable"

    dropped = teachers.lesson(teachers.grade(choice, "bad work", accepted=False, weight=0.8))
    assert dropped["keep"] is False and dropped["weight"] == 0.0


def test_a_router_that_always_picks_the_same_name_is_not_routing():
    """Intention: coverage is the reading that shows whether the routing is
    actually discriminating. One teacher taking everything is a fact worth
    seeing, not a success."""
    roster = _roster()
    for _ in range(30):
        roster.record("coder", "test", helped=True)
        roster.record("coder", "build", helped=True)
        roster.record("prose", "describe", helped=True)
    spread = teachers.coverage(roster, ("test", "build", "describe"))
    assert spread["teachers_used"] == 2
    assert spread["by_kind"]["describe"] == "prose"

    nobody = teachers.coverage(teachers.Roster(), ("test",))
    assert nobody["teachers_used"] == 0
    assert "no teacher" in nobody["why"]
