# WARP3/warp2/train/tests/test_worst_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_worst_first.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/train/front.py, warp2/train/worst_first.py; (stdlib) math.
#  Description:
#    The front weighs by place with no set numbers; worst times front picks
#    the heaviest; never measured is as bad as it gets; waiting makes a thing
#    heavier until it wins; nothing is gated.
#  User intention (Andrew, 2026-10-29): "constantly train everything, but
#    you're constantly trying to train the thing that was worst in accordance
#    with training the things that are closest to the front."
# ============================================================================
"""Tests for the front and worst times front."""
from __future__ import annotations

import math

from warp2.train.front import Front, training_front
from warp2.train.worst_first import Candidate, WorstFirst


def test_the_front_weighs_by_place_from_its_own_length():
    front = Front(["a", "b", "c", "d"])
    assert front.weight("a") == 1.0 and front.weight("d") == 0.25 and front.weight("zzz") == 0.0
    assert front.position("b") == 1 and "c" in front and len(Front(["a", "a", "b"])) == 2


def test_the_training_front_starts_at_the_true_image_and_ends_at_the_games():
    front = training_front()
    assert front.order[0] == "learn_true_image"
    assert front.position("learn_code") > front.position("train_eye") > front.position("learn_true_image")


def test_never_measured_is_as_bad_as_it_gets_so_unproven_is_tried():
    pick = WorstFirst(Front(["a", "b", "c"]))
    assert pick.error_of(Candidate("x")) == 1.0 and pick.error_of(Candidate("x", 2.5)) == 1.0
    assert pick.error_of(Candidate("x", float("nan"))) == 1.0 and pick.error_of(Candidate("x", -1)) == 0.0
    assert pick.pick([Candidate("a", 0.5, 10.0), Candidate("b", None, 10.0)]) == "b"


def test_the_worst_near_the_front_wins_and_ties_go_to_the_front():
    pick = WorstFirst(Front(["a", "b", "c", "d"]))
    assert pick.pick([Candidate("a", 0.9, 10.0), Candidate("c", 1.0, 10.0)]) == "a"
    assert pick.pick([Candidate("b", 1.0, 10.0), Candidate("a", 1.0, 10.0)]) == "a"
    assert pick.pick([Candidate("a", 0.0, 10.0), Candidate("d", 0.1, 10.0)]) == "d"


def test_waiting_makes_a_thing_heavier_until_it_wins_so_everything_trains():
    pick = WorstFirst(Front(["a", "b", "c", "d"]))
    just_ran = [Candidate("a", 1.0, 10.0), Candidate("d", 0.5, 10.0)]
    assert pick.pick(just_ran) == "a"
    long_wait = [Candidate("a", 1.0, 10.0), Candidate("d", 0.5, 1000.0)]
    assert pick.pick(long_wait) == "d"


def test_never_run_waits_longer_than_the_longest_and_nothing_outside_the_front_is_picked():
    """Intention (BUILD_LOG 2508): it used to say "as long as the longest", and `a` here weighed 2.0 - the same as
    if it had run `longest` ago. That made every tie between "never run" and "ran a while ago" come down to
    error x front, which a step at the back of the front always loses; three steps on the live machine never ran at
    all because of it. A thing never trained waits one MEAN longer than the longest measured."""
    pick = WorstFirst(Front(["a", "b"]))
    weights = pick.weights([Candidate("a", 1.0, math.inf), Candidate("b", 1.0, 100.0)])
    assert weights["a"] == 3.0 and abs(weights["b"] - 1.5) < 1e-9
    assert pick.pick([Candidate("zzz", 1.0, 1.0)]) is None
    assert pick.ordered([Candidate("b", 1.0, 1.0), Candidate("a", 0.1, 1.0)]) == ["b", "a"]


def test_a_step_that_has_never_run_wins_even_from_the_back_of_the_front():
    """Intention (BUILD_LOG 2508): the live case, in small. `last` is at the back of the front and has never run;
    `first` is at the very front and has waited longer than anything measured. Before, `first` won and `last` never
    ran. Now `last` goes once, and once it has a wait of its own it takes its place by the same weighing."""
    pick = WorstFirst(Front(["first", "middle", "last"]))
    pool = [Candidate("first", 1.0, 45000.0), Candidate("middle", 1.0, 700.0), Candidate("last", None, math.inf)]
    assert pick.pick(pool) == "last"
    ran = [Candidate("first", 1.0, 45000.0), Candidate("middle", 1.0, 700.0), Candidate("last", 1.0, 1.0)]
    assert pick.pick(ran) == "first"
