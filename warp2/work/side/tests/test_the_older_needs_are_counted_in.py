# WARP3/warp2/work/side/tests/test_the_older_needs_are_counted_in.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_older_needs_are_counted_in.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2720).
#  Uses      : warp2/work/side/need.py (answered_needs, joined_errors, need_factors),
#              warp2/make/training_needs.py (STEPS_FOR).
#  Description:
#    The ranked needs of training_needs.py (each maker's scored answers, the agents' trust, the gate's refusals,
#    the Eye's tasks, the skills) count in a step's need: a step that answers a big older need weighs as needy
#    even when its own measure says it is fine, and a step with no older need keeps its own measure.
#  User intention (Andrew, 2026-12-05 23:45): "There should have been systems to do it before did you take that
#    into account" - the need system builds on the needs ranking he asked for on 2026-09-24, not beside it.
# ============================================================================
from warp2.make.training_needs import STEPS_FOR
from warp2.work.side.need import answered_needs, joined_errors, need_factors


def test_each_step_gets_the_biggest_need_it_answers():
    """Intention: a step answering two needs takes the bigger one."""
    rows = [{"kind": "gate", "need": 0.3}, {"kind": "eye", "need": 0.9}]
    got = answered_needs(rows)
    assert got["practice_what_is_weakest"] == 0.9
    assert got["weigh_the_gate"] == 0.3
    assert set(STEPS_FOR["eye"]) <= set(got)


def test_an_older_need_lifts_a_step_its_own_measure_calls_fine():
    """Intention: train_eye says it is nearly done, but the Eye's answers scored badly - its need is the larger."""
    joined = joined_errors({"train_eye": 0.1, "learn_sounds": 0.5}, answered_needs([{"kind": "eye", "need": 0.8}]))
    assert joined["train_eye"] == 0.8
    assert joined["learn_sounds"] == 0.5
    factors = need_factors(joined)
    assert factors["train_eye"] > factors["learn_sounds"]


def test_a_step_with_no_measure_and_no_older_need_keeps_all_the_need():
    """Intention: never measured stays never measured (None), all the need there is."""
    assert joined_errors({"train_chat": None}, {})["train_chat"] is None


def test_rows_that_are_not_needs_name_nothing():
    """Intention: no rows, or rows of an unknown kind, add no need."""
    assert answered_needs(None) == {}
    assert answered_needs([{"kind": "nothing", "need": 1.0}, "junk"]) == {}
