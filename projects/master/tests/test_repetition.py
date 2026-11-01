# WARP2/projects/master/tests/test_repetition.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_repetition.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/repetition.py. Stdlib otherwise.
#  Description:
#    How many times a fixed set may be trained on before the returns vanish and
#    the damage starts: the default held at four passes, saturation detected
#    from the training accuracy rather than assumed, and a held-out evaluation
#    that is never in any set so the cost of repeating stays visible.
#  User intention (Andrew, 2026-08-31):
#    "These batches will have all the training that the model will ever do in
#    one big run" — one big run, bounded, and shown its own cost.
# ============================================================================
from __future__ import annotations

import pytest

import repetition


def read(number, training, held_out=0.0, calibration=0.0):
    return repetition.Reading(pass_number=number, training_accuracy=training,
                              held_out_accuracy=held_out,
                              calibration_error=calibration)


def test_the_default_is_four_passes_and_it_is_what_runs_unasked():
    """Intention: up to four epochs of repeated data was measured essentially
    free across four hundred training runs. A default is what happens when
    nobody thought about it, so the measured number is the one sitting there."""
    assert repetition.PASSES == 4
    assert repetition.Repetition().bound == 4

    over = repetition.Repetition()
    for n in range(4):
        over.record(read(n + 1, 0.70, held_out=0.50))
    assert not over.may_continue()
    assert "bound at learning rate" in over.stop_because()


def test_a_slower_learning_rate_buys_passes_and_is_given_them():
    """Intention: the bound is not a constant because the damage is not.
    Over-memorisation began at the third pass at 2e-4 and was delayed past the
    tenth at a rate ten times smaller, so a caller who slowed down has bought
    passes it would be wrong to withhold."""
    assert repetition.bound_for(repetition.FAST_RATE) == 4
    assert repetition.bound_for(repetition.SLOW_RATE) == 10
    assert repetition.bound_for(1e-3) == 4, "faster than fast is not fewer than four"

    between = repetition.bound_for((repetition.FAST_RATE + repetition.SLOW_RATE) / 2)
    assert 4 < between < 10, "and in between it is in between"
    assert repetition.bound_for(0) == repetition.PASSES


def test_saturation_is_detected_from_the_training_accuracy_not_assumed():
    """THE MEASURED STOP, WHICH IS THE POINT OF THE FILE.

    Intention: the alternative is assuming a number of passes and running it,
    which cannot tell a set that saturated at pass two from one that had not.
    Training accuracy is produced by the pass that is already running, so this
    stop costs nothing to ask."""
    early = repetition.Repetition()
    early.record(read(1, 0.60, held_out=0.50))
    assert early.may_continue()

    early.record(read(2, repetition.SATURATED_AT, held_out=0.51))
    assert not early.may_continue(), "it stopped at two, well inside the bound of four"
    assert "recited, not learned from" in early.stop_because()
    assert early.taken < early.bound


def test_the_stop_that_was_measured_is_asked_before_the_one_that_was_counted():
    """Intention: if the counted bound were asked first, a set that saturated at
    pass two would be repeated to four out of obedience to a default. The order
    is the whole difference between a measured stop and a guessed one."""
    # BOTH stops apply at once: four passes taken AND the last one saturated.
    # If the counted bound were asked first, this would read as "four passes",
    # and nothing downstream would ever learn the set had been recited.
    both = repetition.Repetition()
    for n in range(3):
        both.record(read(n + 1, 0.60 + n * 0.05, held_out=0.50))
    both.record(read(4, 0.99, held_out=0.50))

    assert both.taken >= both.bound, "the counted stop applies"
    said = both.stop_because()
    assert "recited" in said, "and the measured one is what gets said"
    assert "pass(es) taken and the bound" not in said

    # The same when the cost, not the saturation, is what fired.
    cost = repetition.Repetition()
    cost.record(read(1, 0.60, held_out=0.55))
    for n in range(3):
        cost.record(read(n + 2, 0.70, held_out=0.50))
    assert cost.taken >= cost.bound
    assert "costing more" in cost.stop_because()


def test_held_out_accuracy_falling_stops_the_repeating():
    """Intention: heavy repetition buys in-distribution capability and pays for
    it out of distribution — measured -2.1 points. For a machine that must
    handle code it has never seen, that is the cost that bites, so the fall is
    the stop rather than a note in a report."""
    run = repetition.Repetition(learning_rate=repetition.SLOW_RATE)
    run.record(read(1, 0.60, held_out=0.500))
    run.record(read(2, 0.70, held_out=0.530))
    assert run.may_continue(), "still climbing"

    run.record(read(3, 0.80, held_out=0.500))
    assert not run.may_continue()
    assert "costing more" in run.stop_because()
    assert run.best_held_out == 0.530, "the fall is measured from the best, not the last"


def test_calibration_is_watched_on_its_own_and_not_trusted_to_follow_accuracy():
    """Intention: calibration error was measured rising from 0.145 to 0.204
    while accuracy still looked acceptable, and it decays faster than accuracy
    does. A run watching only accuracy would have kept going."""
    run = repetition.Repetition(learning_rate=repetition.SLOW_RATE)
    run.record(read(1, 0.60, held_out=0.50, calibration=0.145))
    run.record(read(2, 0.70, held_out=0.52, calibration=0.150))
    assert run.may_continue()

    run.record(read(3, 0.80, held_out=0.52, calibration=0.204))
    assert not run.may_continue()
    assert "confident faster than it is becoming right" in run.stop_because()


def test_an_example_held_out_for_evaluation_can_never_enter_a_set():
    """Intention: every reading here that says repeating has stopped paying
    comes from an evaluation the model has not seen. The moment one of those
    examples enters a set, all of those readings become the training accuracy
    again and the damage goes invisible — so the door refuses rather than
    warns."""
    held = repetition.HeldOut(["ood-1", "ood-2"])

    assert held.refuses("ood-1")
    assert held.refuses("ordinary") == ""
    with pytest.raises(repetition.NeverTrained) as raised:
        held.guard("ood-2")
    assert "hide the cost of repeating" in str(raised.value)

    held.add("ood-3")
    assert held.leaked_into(["a", "ood-3", "b", "ood-1"]) == ("ood-1", "ood-3")
    assert held.leaked_into(["a", "b"]) == ()


def test_nothing_measured_yet_means_carry_on_rather_than_stop():
    """Intention: a run that has taken no passes has no evidence either way, and
    reading no evidence as a stop would prevent the first pass from ever
    happening."""
    fresh = repetition.Repetition()
    assert fresh.stop_because() == ""
    assert fresh.may_continue()
    assert fresh.standing()["passes_taken"] == 0
    assert fresh.best_held_out == 0.0 and fresh.best_calibration == 0.0


def test_the_reading_shows_what_was_bought_and_what_it_cost_side_by_side():
    """Intention: a report showing only how much was learned is the exact
    blindness this file exists to prevent. Training accuracy and the held-out
    reading appear together, with the reason to stop in words."""
    run = repetition.Repetition()
    run.record(read(1, 0.62, held_out=0.51, calibration=0.145))
    standing = run.standing()

    assert standing["training_accuracy"] == 0.62
    assert standing["held_out_accuracy"] == 0.51
    assert standing["bound"] == 4 and standing["may_continue"] is True
    assert standing["saturated"] is False
    assert "nothing measured says stop" in standing["why"]
