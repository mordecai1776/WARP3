# WARP2/warp2/work/tests/test_cadence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_cadence.py
#  Used by   : pytest.
#  Uses      : warp2/work/cadence.py, warp2/record/deadline.py.
#  Description:
#    What fires, and how often, decided by what it costs rather than by a
#    counter of passes.
#  User intention (Andrew, 2026-09-11):
#    "adjust what fires by how much time it takes." `index_tree` costs about
#    20 s and training costs ten minutes, and both fired on `number_of % 20` —
#    one far too rarely, the other so often it took half the machine and
#    finished nothing.
# ============================================================================
from __future__ import annotations

import time

from warp2.record.deadline import Deadlines
from warp2.work.cadence import Cadence, by_cost


def test_the_first_turn_is_always_free(tmp_path):
    """Intention: a step that has never run has no measured cost, and refusing
    it until it has one is a rule that can never be satisfied."""
    pace = Cadence(Deadlines(tmp_path / "d.json"))
    assert pace.due("never-run") is True
    assert pace.wait("never-run") == 0.0


def test_an_expensive_step_waits_longer_than_a_cheap_one(tmp_path):
    """THE WHOLE POINT, IN ONE ASSERTION.

    Intention: both of these fired every twentieth pass. One costs twenty
    seconds and the other costs ten minutes, and a pass is not a unit of time —
    time is what was being shared out.
    """
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("index_tree", 20.0)
        keeper.observe("train", 600.0)
    pace = Cadence(keeper, share=0.05)

    assert pace.wait("index_tree") == 20.0 / 0.05
    assert pace.wait("train") == 600.0 / 0.05
    assert pace.wait("train") > pace.wait("index_tree") * 25


def test_a_step_that_just_ran_waits_and_one_that_has_waited_is_due(tmp_path):
    """Intention: the turn is taken when the step runs, and the wait is counted
    from then — not from when it was first offered."""
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("cheap", 0.01)
    pace = Cadence(keeper, share=0.5)      # 0.01s cost, share a half -> 0.02s wait

    pace.took_its_turn("cheap")
    assert pace.due("cheap") is False
    time.sleep(0.05)
    assert pace.due("cheap") is True


def test_a_placeholder_cost_is_never_used_as_if_it_were_a_measurement(tmp_path):
    """Intention: the timing record hands back an allowance for a verb it has
    seen fewer than three times, and that number is a placeholder, not a
    reading. Waiting on it would be waiting on a guess — which is the whole
    thing this change was made to stop.

    A step that has run but whose turn nobody timed is in the same position as
    one that has never run: there is nothing true to wait on yet.
    """
    keeper = Deadlines(tmp_path / "d.json")
    keeper.observe("barely", 5.0)          # one observation is not measured
    pace = Cadence(keeper)
    pace.took_its_turn("barely")
    assert pace.wait("barely") == 0.0
    assert pace.due("barely") is True


def test_cost_tilts_what_is_chosen_and_never_excludes_it(tmp_path):
    """Intention: a MULTIPLIER, not a sort of its own. Dividing by cost outright
    makes a kind that costs a hundred times more worth a hundredth, which is not
    a tilt — it is an exclusion, and the point is to prefer cheap work while it
    is equal, not to stop doing dear work."""
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("do_test", 4.0)
        keeper.observe("do_build", 100.0)

    cheap, dear = by_cost(keeper, "test"), by_cost(keeper, "build")
    assert cheap > dear > 0.0
    # 25x the cost is 5x the tilt, not 25x — dear work still gets its turn.
    assert 4.5 < cheap / dear < 5.5


def test_nothing_measured_tilts_nothing(tmp_path):
    """Intention: exactly 1.0 while nothing is known, so a guess moves nothing
    and the existing rank-and-wait rule is left exactly as it was."""
    assert by_cost(None, "test") == 1.0
    assert by_cost(Deadlines(tmp_path / "d.json"), "test") == 1.0


def test_an_unmeasured_step_waits_on_what_its_last_turn_actually_took(tmp_path):
    """FOUND BEFORE IT BIT, 2026-09-11.

    Intention: "the first turn is always free" fell straight through to "no
    wait" on EVERY turn while a step was unmeasured — and the timing record
    says nothing until it has seen a verb three times. `train` had never been
    measured because it had never once finished, so the step that most needed
    spacing out was the one guaranteed to have none: it would have fired on
    every pass.

    One run is not a measurement, and this does not pretend it is. It is a
    FACT about the step, which is all that is needed to stop it asking for
    another turn a second later.
    """
    pace = Cadence(Deadlines(tmp_path / "d.json"), share=0.5)

    assert pace.due("train") is True          # the first turn really is free
    pace.took_its_turn("train")
    time.sleep(0.2)
    assert pace.that_took("train") >= 0.15

    # 0.2s spent at a share of a half is a 0.4s wait, and 0.2 of it is served.
    assert pace.due("train") is False
    assert pace.wait("train") >= 0.3
    time.sleep(0.35)
    assert pace.due("train") is True


def test_the_record_wins_over_the_step_s_own_reading_once_it_has_one(tmp_path):
    """Intention: one run is not a measure. The moment the timing record will
    answer, it is the answer — the step's own memory of its last turn is the
    stand-in, not the truth."""
    keeper = Deadlines(tmp_path / "d.json")
    pace = Cadence(keeper, share=0.5)

    pace.took_its_turn("train")
    pace._took["train"] = 1.0
    assert pace.wait("train") == 2.0

    for _ in range(4):
        keeper.observe("train", 10.0)
    assert pace.wait("train") == 20.0


def test_one_step_may_have_its_own_share_of_the_machine(tmp_path):
    """Intention: Andrew, 2026-09-11 — "Most of what it does should be training
    until it becomes more competent." Training's share is not the share every
    other repeating step gets, and one number for all of them cannot say that.
    """
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("train", 600.0)
        keeper.observe("index_tree", 20.0)
    pace = Cadence(keeper, share=0.05, shares={"train": 0.8})

    assert pace.wait("train") == 600.0 / 0.8
    assert pace.wait("index_tree") == 20.0 / 0.05
    assert pace.share_for("train") == 0.8
    assert pace.share_for("index_tree") == 0.05


def test_a_step_s_share_may_be_read_fresh_every_time(tmp_path):
    """THE WHOLE POINT OF THE CHANGE.

    Intention: the share has to MOVE. Andrew asked for a training amount
    "connected to how much it is able to do when it is asked to do somthing.
    So it will be a lot at first and then go down as it makes less mistakes" —
    a number fixed when the loop started could only ever describe the machine
    the loop started with.
    """
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("train", 600.0)
    able = {"share": 0.8}
    pace = Cadence(keeper, shares={"train": lambda: able["share"]})

    assert pace.wait("train") == 750.0
    able["share"] = 0.05
    assert pace.wait("train") == 12000.0


def test_a_share_that_cannot_be_read_falls_back_rather_than_raising(tmp_path):
    """Intention: this is asked on every pass of the loop, and a budget must
    never be the thing that stops the run. Nought is not a share either — it
    would divide by zero, which is an infinite wait dressed as a setting."""
    keeper = Deadlines(tmp_path / "d.json")
    for _ in range(5):
        keeper.observe("train", 600.0)

    def broken():
        raise RuntimeError("no")

    assert Cadence(keeper, share=0.05, shares={"train": broken}).wait("train") == 12000.0
    assert Cadence(keeper, share=0.05, shares={"train": 0.0}).wait("train") == 12000.0
    assert Cadence(keeper, share=0.05, shares={"train": "half"}).wait("train") == 12000.0
