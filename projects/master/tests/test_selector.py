# WARP3/projects/master/tests/test_selector.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/tests/test_selector.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/selector.py. Stdlib otherwise.
#  Description:
#    The front held to the safeguard it was built around — it notices and
#    reserves and never commits — plus the two things that make the design
#    honest: the commit is reversible, and every decision is recorded beside
#    what a fixed schedule would have chosen instead.
#  User intention (Andrew, 2026-08-31):
#    Room to grow only when it has been reasonably proven impossible at the
#    size it has.
# ============================================================================
from __future__ import annotations

import selector


def _run(front, concept, uncertainty, times):
    last = None
    for _ in range(times):
        last = front.observe(concept, uncertainty)
    return last


def test_one_bad_answer_reserves_nothing():
    """Intention: uncertainty is tracked as a running magnitude rather than a
    count of bad answers, so a concept becomes a candidate along a curve
    instead of by tripping a switch. A trigger with no persistence thrashes."""
    front = selector.Selector()
    assert front.observe("shrink guard", 1.0) is None
    assert front.observe("shrink guard", 1.0) is None
    # Only once it has stayed uncertain does anything happen.
    assert front.observe("shrink guard", 1.0) is not None
    assert front.slice_for("shrink guard") == 0, "reserving is not committing"


def test_the_front_reserves_and_never_commits():
    """THE SAFEGUARD, AND IT IS STRUCTURAL.

    Intention: detection must not be able to grow the thing it is detecting on.
    The code that sees the need and the code that acts on it are different
    entry points, so no amount of observing changes a slice by itself.
    """
    front = selector.Selector()
    reservation = _run(front, "hard thing", 0.95, 50)
    assert reservation is not None
    assert front.slice_for("hard thing") == 0
    assert front.committed == []

    assert front.commit(reservation) is True
    assert front.slice_for("hard thing") == 1
    assert len(front.committed) == 1


def test_a_stale_reservation_is_refused_rather_than_applied_twice():
    """Intention: a reservation names the slice it was made from. Committing it
    twice would step a concept up on the strength of one observation, which is
    the persistence rule being got round by accident."""
    front = selector.Selector()
    reservation = _run(front, "hard thing", 0.95, 5)
    assert front.commit(reservation) is True
    assert front.commit(reservation) is False, "it is no longer at that slice"
    assert front.slice_for("hard thing") == 1
    assert len(front.refused) == 1


def test_a_concept_that_settles_is_handed_its_room_back():
    """Intention: growth-only is how a network ends up carrying dead capacity
    forever. This is safe precisely because the commit was a selection — the
    same reason the growth was cheap makes the shrink cheap.
    """
    front = selector.Selector()
    front.commit(_run(front, "was hard", 0.95, 5))
    assert front.slice_for("was hard") == 1

    # It stops being hard, but not instantly. TWO delays compound here and
    # both are wanted: the running average has to fall below the line at all,
    # and only then does the down-streak start counting. The first draft of
    # this test forgot the first delay and was wrong about the arithmetic.
    _run(front, "was hard", 0.05, selector.SETTLED)
    assert front.release("was hard") is False, "the average had to fall first"

    released = False
    for _ in range(selector.SETTLED * 2):
        front.observe("was hard", 0.05)
        if front.release("was hard"):
            released = True
            break
    assert released is True
    assert front.slice_for("was hard") == 0
    # And nothing goes below the smallest slice.
    assert front.release("was hard") is False


def test_it_stops_at_the_largest_slice():
    """Intention: the nest has a largest size and asking for more than it has
    is not a reservation, it is a mistake. Reporting None is how the front says
    "this concept needs something I cannot give it"."""
    front = selector.Selector()
    for _ in range(len(selector.SLICES) - 1):
        reservation = _run(front, "very hard", 0.99, selector.PERSISTENCE)
        assert reservation is not None
        assert front.commit(reservation) is True
    assert front.slice_for("very hard") == selector.SLICES[-1]
    assert _run(front, "very hard", 0.99, 20) is None, "nothing left to reserve"


def test_every_decision_is_recorded_beside_what_a_schedule_would_have_done():
    """THE HONESTY REQUIREMENT.

    Intention: growth triggered by a learned signal has no measured result
    above toy scale. So the alternative is recorded beside every decision, and
    the question "is this earning its complexity" is answerable from the record
    rather than from an opinion.
    """
    front = selector.Selector()
    # A hard concept, seen only a few times: the trigger goes up, a schedule
    # blind to the readings would not have.
    front.commit(_run(front, "hard early", 0.95, selector.PERSISTENCE))
    rows = {row["concept"]: row for row in selector.against_the_schedule(front)}
    hard = rows["hard early"]
    assert hard["chosen"] == 1
    assert hard["scheduled"] == 0
    assert hard["agrees"] is False

    reading = selector.standing(front)
    assert reading["ahead"] == 1
    assert reading["behind"] == 0
    assert "fixed schedule" in reading["why"]


def test_the_schedule_is_blind_to_the_readings_which_is_what_makes_it_a_control():
    """Intention: a control arm that looked at the same signal would not be a
    control. It steps up on observation count alone."""
    assert selector.scheduled_slice(0) == 0
    assert selector.scheduled_slice(63) == 0
    assert selector.scheduled_slice(64) == 1
    assert selector.scheduled_slice(1024) == selector.SLICES[-1]
    assert selector.scheduled_slice(10 ** 9) == selector.SLICES[-1]
    assert selector.scheduled_slice(-5) == 0


def test_an_easy_concept_is_never_reserved_however_long_it_is_watched():
    """Intention: the whole rule is that room is given when it has been proven
    necessary. A concept that answers well a thousand times has proven the
    opposite."""
    front = selector.Selector()
    assert _run(front, "easy", 0.05, 500) is None
    assert front.slice_for("easy") == 0
    # A schedule, blind to that, would have grown it anyway — which is exactly
    # the comparison worth having.
    row = selector.against_the_schedule(front)[0]
    assert row["scheduled"] > row["chosen"]
    assert selector.standing(front)["behind"] == 1


def test_nothing_observed_says_so_rather_than_reporting_zeros():
    """Intention: an empty report and a report of nothing happening are
    different, and a caller cannot tell them apart from counts alone."""
    reading = selector.standing(selector.Selector())
    assert reading["concepts"] == 0
    assert "nothing has been observed" in reading["why"]
