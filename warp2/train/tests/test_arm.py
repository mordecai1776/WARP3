# WARP2/warp2/train/tests/test_arm.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_arm.py
#  Used by   : pytest.
#  Uses      : warp2/train/arm.py.
#  Description:
#    That a control round has the same weights as a live one and no example
#    keeps its own, and that the same round always lands in the same arm.
#  User intention (Andrew, 2026-09-11):
#    Asked whether to build the weighting with a control arm, he chose to. A
#    preregistered placebo-controlled study of this exact idea (arXiv
#    2607.12962) found an eight-eight tie with baseline on small models; his
#    are larger, and this is how the machine finds out on its own evidence.
# ============================================================================
from __future__ import annotations

from warp2.train.arm import CONTROL, LIVE, Arm, derange


def test_nothing_keeps_its_own_place():
    """Intention: EVERY weight moves. One example keeping its own weight is a
    control round with a little treatment in it, and there is no honest way to
    read the result of that."""
    for count in range(2, 40):
        order = derange(count, f"seed-{count}")
        assert sorted(order) == list(range(count))
        assert all(order[at] != at for at in range(count))


def test_one_example_cannot_be_deranged_so_the_round_is_live():
    """Intention: saying "control" and then not moving anything puts a
    treatment round in the placebo's results, which is the one failure that
    makes the whole measurement lie."""
    always = Arm(share=1.0)
    assert always.which("any", count=1) == LIVE
    assert always.apply([2.0], "any")["arm"] == LIVE
    assert derange(1, "s") == [0]
    assert derange(0, "s") == []


def test_the_same_round_always_lands_in_the_same_arm():
    """Intention: rolling a die would make a rerun of a round a different
    experiment from the round itself, and there would be no way to check a
    result by repeating it."""
    arm = Arm(share=0.5)
    once = [arm.which(f"round-{n}", 9) for n in range(30)]
    twice = [Arm(share=0.5).which(f"round-{n}", 9) for n in range(30)]
    assert once == twice
    assert set(once) == {LIVE, CONTROL}


def test_a_control_keeps_the_weights_it_was_given():
    """THE WHOLE POINT OF A DERANGEMENT.

    Intention: same weights, same mean, same spread, same shape — everything
    except which example each one lands on. Random weights would test "weights
    against no weights"; this tests the only thing in question, which is
    whether the reading behind a weight is about the example it was computed
    for.
    """
    weights = [0.5, 1.0, 1.5, 2.0, 3.0]
    got = Arm(share=1.0).apply(weights, "a round")
    assert got["arm"] == CONTROL
    assert sorted(got["weights"]) == sorted(weights)
    assert got["weights"] != weights
    assert got["moved"] == len(weights)


def test_a_live_round_is_left_exactly_alone():
    weights = [0.5, 1.0, 1.5]
    got = Arm(share=0.0).apply(weights, "a round")
    assert got == {"arm": LIVE, "weights": weights, "seed": "a round", "moved": 0}


def test_about_the_share_of_rounds_asked_for_are_controls():
    """Intention: a quarter by default — enough rounds to compare over a few
    weeks while three in four still spend their training on the weighting that
    is meant to help."""
    arm = Arm(share=0.25)
    controls = sum(1 for n in range(2000) if arm.which(f"r{n}", 9) == CONTROL)
    assert 400 < controls < 600
