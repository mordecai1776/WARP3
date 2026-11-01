# WARP2/warp2/record/tests/test_deadline.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_deadline.py
#  Used by   : pytest.
#  Uses      : warp2/record/deadline.py.
#  Description:
#    Holds the deadline to being derived rather than chosen: it learns what a
#    verb costs, widens for a verb that varies, and never exceeds the one limit
#    the user sets.
#  User intention (Andrew):
#    Adaptive and Smooth, together, on the exact surface where WARP had a fixed
#    120-second notice and 9,312 stalls nobody could act on.
# ============================================================================
from __future__ import annotations

from warp2.record.deadline import Deadlines


def test_a_verb_nobody_has_measured_gets_room_and_says_so(tmp_path):
    d = Deadlines(tmp_path / "deadlines.json")
    budget = d.budget("model-generate")
    assert budget["basis"] == "unmeasured"
    assert budget["seconds"] >= 900


def test_the_deadline_is_learned_from_what_the_verb_actually_costs(tmp_path):
    d = Deadlines(tmp_path / "deadlines.json")
    for _ in range(20):
        d.observe("source_work", 2.0)
    budget = d.budget("source_work")
    assert budget["basis"] == "measured"
    # Steady 2-second work: the floor is what protects it, not a guess.
    assert budget["seconds"] <= 40


def test_a_verb_that_varies_widely_gets_a_wider_deadline_than_a_steady_one(tmp_path):
    steady = Deadlines(tmp_path / "a.json")
    erratic = Deadlines(tmp_path / "b.json")
    for i in range(30):
        steady.observe("v", 60.0)
        erratic.observe("v", 60.0 if i % 2 else 240.0)
    # Intention: the spread does the work. This is the difference between a
    # limit and a design that removes the need for one.
    assert erratic.budget("v")["seconds"] > steady.budget("v")["seconds"]


def test_nothing_may_exceed_the_one_limit_the_user_sets(tmp_path, monkeypatch):
    monkeypatch.setattr("warp2.record.deadline.CEILING_SECONDS", 600)
    d = Deadlines(tmp_path / "d.json")
    for _ in range(10):
        d.observe("v", 100000.0)
    assert d.budget("v")["seconds"] == 600


def test_a_deadline_says_what_a_verb_costs_and_not_how_long_it_may_run(tmp_path):
    """WHAT THIS FILE IS FOR CHANGED, 2026-09-11.

    Intention: it used to answer `stages()` — `late_at` and `cancel_at` — and
    the supervisor killed bodies by them. That is a prediction from a measured
    mean, used as grounds to end work that was still doing it, and it killed
    training twice in one run with a complete dataset. Andrew: "take away the
    deadlines and have it more reactive." What is left is the measurement,
    which is a fact, and it is read by two things that are not cancellation:
    whether a body is worth isolating, and how often a repeating step has
    earned its turn.
    """
    d = Deadlines(tmp_path / "d.json")
    for _ in range(10):
        d.observe("v", 100.0)

    assert not hasattr(d, "stages"), "the prediction is gone, not hidden"
    assert d.cost("v")["basis"] == "measured"
    assert d.cost("v")["seconds"] >= 90.0
    assert d.budget("v")["seconds"] >= 100.0


def test_the_history_survives_a_restart_and_stays_small(tmp_path):
    path = tmp_path / "deadlines.json"
    first = Deadlines(path)
    for i in range(500):
        first.observe("v", float(i))
    first.save()
    reopened = Deadlines(path)
    assert reopened.budget("v")["basis"] == "measured"
    # A mean and a spread, not 500 durations.
    assert path.stat().st_size < 500


def test_typical_cost_and_deadline_answer_different_questions(tmp_path, monkeypatch):
    # Intention: the mistake this test exists to prevent. The deadline is
    # floored so a fast verb is not on a hair trigger; the COST must not be, or
    # every cheap verb looks expensive and gets watched from another process it
    # did not need.
    monkeypatch.setattr("warp2.record.deadline.FLOOR_SECONDS", 30)
    d = Deadlines(tmp_path / "d.json")
    for _ in range(10):
        d.observe("cheap", 0.0005)
    assert d.budget("cheap")["seconds"] == 30
    assert d.cost("cheap")["seconds"] < 0.01


def test_two_processes_measuring_keep_each_others_measurements(tmp_path):
    """Intention: found 2026-10-09 (check G1). The runner and the web lane each
    loaded deadlines.json once and wrote their whole copy back, so the second
    save wiped the first one's measurements."""
    from warp2.record.deadline import Deadlines
    path = tmp_path / "deadlines.json"
    runner, lane = Deadlines(path), Deadlines(path)
    runner.observe("train", 100.0)
    runner.save()
    lane.observe("read_the_frontier", 2.0)
    lane.save()
    fresh = Deadlines(path)
    assert "train" in fresh._history and "read_the_frontier" in fresh._history
