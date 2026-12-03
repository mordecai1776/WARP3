# WARP3/warp2/train/tests/test_repair.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_repair.py
#  Used by   : pytest.
#  Uses      : warp2/train/repair.py, warp2/store/store.py.
#  Description:
#    That a model gets a set number of train-and-try-again rounds on one unit,
#    and then the work changes hands.
#  User intention (Andrew, 2026-09-11):
#    "...that should repeat until a set amount of times has been met and it
#    changes models or it makes something useable."
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.repair import Repair


def test_a_unit_nothing_has_happened_to_owes_nothing(tmp_path):
    repair = Repair(Store(tmp_path / "state"))
    assert repair.rounds("work:build:a") == 0
    assert repair.may_try_again("work:build:a") is True
    assert repair.spent("work:build:a") is False
    assert repair.instead_of("work:build:a") == ""


def test_the_rounds_run_out_at_the_cap(tmp_path):
    """THE SET AMOUNT OF TIMES, AND WHY IT IS THREE.

    Intention: arXiv 2604.10508 measured iterative self-repair across model
    scales and benchmarks and found most gains concentrate in the first two
    rounds. Three gives the second round's gain, one round of slack, and then
    the answer to "this model is not going to get it".
    """
    repair = Repair(Store(tmp_path / "state"), cap=3)
    for expected in (1, 2, 3):
        assert repair.took_a_round("work:build:a", "it was refused") == expected
    assert repair.spent("work:build:a") is True
    assert repair.may_try_again("work:build:a") is False


def test_handing_over_names_the_spent_model_and_starts_the_count_again(tmp_path):
    """Intention: the count is a statement about a MODEL'S attempts at this
    unit, not about the unit. A fresh model inheriting a spent count would be
    handed the work and immediately judged to have failed at it."""
    repair = Repair(Store(tmp_path / "state"), cap=2)
    repair.took_a_round("work:build:a")
    repair.took_a_round("work:build:a")
    assert repair.spent("work:build:a") is True

    handed = repair.hand_over("work:build:a", "qwen3-4b")
    assert handed["handed_over"] is True
    assert repair.rounds("work:build:a") == 0
    assert repair.may_try_again("work:build:a") is True
    assert repair.instead_of("work:build:a") == "qwen3-4b"


def test_making_something_usable_clears_what_was_owed(tmp_path):
    """Intention: Andrew's other ending. A count that is only ever incremented
    sends every unit to a second model sooner or later, however well the first
    one is doing."""
    repair = Repair(Store(tmp_path / "state"), cap=3)
    repair.took_a_round("work:build:a")
    repair.took_a_round("work:build:a")
    repair.cleared("work:build:a")
    assert repair.rounds("work:build:a") == 0


def test_two_units_keep_their_own_count(tmp_path):
    """Intention: rounds are owed on one piece of work. Sharing a counter
    across the queue would spend one unit's chances on another's failures."""
    repair = Repair(Store(tmp_path / "state"), cap=3)
    repair.took_a_round("work:build:a")
    repair.took_a_round("work:build:a")
    repair.took_a_round("work:build:b")
    assert repair.rounds("work:build:a") == 2
    assert repair.rounds("work:build:b") == 1


def test_nothing_at_all_is_answered_rather_than_raised(tmp_path):
    """Intention: this is consulted inside the loop's own training turn, and a
    bookkeeper must not be the thing that stops the run."""
    repair = Repair(None)
    assert repair.rounds("x") == 0
    assert repair.took_a_round("x") == 0
    assert repair.hand_over("x", "m")["handed_over"] is False
    assert repair.instead_of("x") == ""
    repair.cleared("x")


def test_an_unreadable_count_reads_as_none_spent(tmp_path):
    """Intention: a value that will not parse must not make a unit permanently
    spent — that would be a unit no model is allowed to attempt."""
    store = Store(tmp_path / "state")
    store.assert_fact("work:build:a", "has", attr="repair_rounds", value="not a number")
    assert Repair(store).rounds("work:build:a") == 0
