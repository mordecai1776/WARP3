# WARP3/warp2/work/side/tests/test_the_front_list_shares_its_turns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_front_list_shares_its_turns.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns.take_round, _one_for_the_rest); the stand-ins of
#              warp2/work/side/tests/test_a_round_turn_is_once.py.
#  Description:
#    The list of training steps a round opens with gives every other turn to the step that is not training and
#    has waited longest. Before BUILD_LOG 2540 the whole list ran first; measured 2026-12-01/02, with the runner
#    started 18 times in 30 hours, most rounds ended inside it and the steps that are not training had one turn
#    each every 34 hours.
#  User intention (Andrew, 2026-12-02 16:50): "then get started and do them all"; (2026-10-29, BUILD_LOG 903):
#    after a training turn the other steps get one each, "so the machine's other work never starves".
# ============================================================================
from __future__ import annotations

from warp2.work.side.tests.test_a_round_turn_is_once import _Cadence, _Step, _lane

FRONT = ("learn_a", "learn_b", "learn_c")
STEPS = [("learn_a", True), ("learn_b", True), ("learn_c", True), ("learn_d", True),
         ("keep_a", False), ("keep_b", False), ("keep_c", False), ("keep_d", False)]


def test_after_each_front_training_step_a_step_that_is_not_training_has_a_turn():
    turns = _lane([_Step(v, l) for v, l in STEPS])
    turns.take_round(_Cadence(), first=FRONT)
    opening = turns.ran[:len(FRONT) * 2]
    assert opening[0::2] == list(FRONT), turns.ran                     # the front list keeps its order
    assert all(verb.startswith("keep_") for verb in opening[1::2]), turns.ran
    assert len(turns.ran) == len(set(turns.ran)) == len(STEPS), turns.ran   # every step once, none twice


def test_a_round_cut_after_two_front_steps_has_still_given_the_rest_two_turns():
    """The measured case: a restart ends the round inside the front list."""
    turns = _lane([_Step(v, l) for v, l in STEPS])
    plain = turns._run

    def run_then_cut(step, cadence, occurrence):
        done = plain(step, cadence, occurrence)
        if len(turns.ran) >= 4:                                         # the fourth turn is the last before the cut
            turns.loop = type("Loop", (), {"lane": None, "pathway": type("P", (), {"stop": type(
                "S", (), {"raised": staticmethod(lambda: True)})()})()})()
        return done

    turns._run = run_then_cut
    turns.take_round(_Cadence(), first=FRONT)
    assert [verb for verb in turns.ran if verb.startswith("keep_")][:2] == turns.ran[1:4:2], turns.ran
    assert sum(verb.startswith("keep_") for verb in turns.ran[:4]) == 2, turns.ran


def test_while_a_person_waits_the_front_list_is_not_held_up():
    turns = _lane([_Step(v, l) for v, l in STEPS])
    turns.someone_waiting = lambda: True
    assert turns._one_for_the_rest(_Cadence(), "r", set()) is None


def test_a_front_step_that_is_not_training_takes_no_extra_turn_with_it():
    turns = _lane([_Step(v, l) for v, l in STEPS])
    turns.take_round(_Cadence(), first=("keep_a",))
    assert turns.ran[0] == "keep_a" and turns.ran[1].startswith("learn_"), turns.ran
