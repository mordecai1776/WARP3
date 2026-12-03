# WARP3/warp2/train/tests/test_weights.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_weights.py
#  Used by   : pytest.
#  Uses      : warp2/train/weights.py, warp2/train/mistakes.py,
#              warp2/store/store.py.
#  Description:
#    That each training example is worth what the four readings say, and that
#    the average example still counts one.
#  User intention (Andrew, 2026-09-11):
#    "each thing should have its own weighting to where it prioritizes what is
#    needed for that task based off of previous actions and results along with
#    time factors along with anything else we can use to adjust each weighting."
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.store.store import Store
from warp2.train.mistakes import Mistakes
from warp2.train.weights import TAUGHT, Weighing

NOW = datetime(2026, 9, 11, 12, 0, 0, tzinfo=timezone.utc)


def refused(tmp_path, path: str, times: int, said: str = "no") -> Mistakes:
    """A record in which one file has been refused this many times.

    Intention: the count is kept in the store as a number, because the fact
    lane cannot hold a restatement and the write lane never sees a refusal at
    all. See warp2/train/mistakes.py.
    """
    seen = Mistakes(Store(tmp_path / "state"))
    for _ in range(times):
        seen.note(path, said)
    return seen


def example(artifact: str, test: str = "", at=None) -> dict:
    one = {"artifact": artifact, "test": test or (artifact + ".test"),
           "instruction": "do it", "response": "code", "kind": "test"}
    if at is not None:
        one["verified_at"] = at.isoformat()
    return one


def test_an_example_with_nothing_known_about_it_weighs_one():
    """Intention: every reading is a MULTIPLIER on one, so a corpus nobody has
    anything to say about trains exactly as it did before weighting existed."""
    got = Weighing(now=NOW).weigh(example("a/b.py"))
    assert got["weight"] == 1.0
    assert set(got["because"]) == {"mistake", "time", "task", "taught", "shape", "value", "temp", "own"}


def test_a_refused_file_outweighs_one_that_was_never_refused(tmp_path):
    """THE MISTAKE SETS THE WEIGHT — Andrew's own answer, and FGit's method.

    Intention: the text trained on is the CORRECTED code either way. What the
    refusal changes is how hard this example pulls, never what it says.
    """
    weighing = Weighing(mistakes=refused(tmp_path, "a/b.py", 3), now=NOW)
    sore = weighing.by_mistake(example("a/b.py"))
    quiet = weighing.by_mistake(example("c/d.py"))
    assert sore > quiet == 1.0


def test_the_mistake_lift_saturates_rather_than_running_away(tmp_path):
    """Intention: the file refused sixteen times is not sixteen times more
    important than the one refused once — it is the most important one, and so
    is the one refused four times. A linear count would hand one pathological
    file the whole corpus."""
    four = Weighing(mistakes=refused(tmp_path / "four", "a.py", 4), now=NOW)
    sixteen = Weighing(mistakes=refused(tmp_path / "sixteen", "a.py", 16), now=NOW)
    assert four.by_mistake(example("a.py")) < sixteen.by_mistake(example("a.py"))
    assert sixteen.by_mistake(example("a.py")) <= 4.0


def test_the_task_file_outweighs_a_neighbour_which_outweighs_a_stranger():
    """Intention: "prioritizes what is needed for that task". The same file IS
    the task; a neighbour is the shape of it; everything else is context, which
    is worth keeping and worth less."""
    weighing = Weighing(now=NOW)
    task = "warp2/work/queue.py"
    assert (weighing.by_task(example(task), task)
            > weighing.by_task(example("warp2/work/loop.py"), task)
            > weighing.by_task(example("projects/other/thing.py"), task))


def test_no_task_named_tilts_nothing():
    """Intention: a broad round is still a legitimate round. With nothing to
    prioritise, nothing is prioritised — exactly 1.0, so the other three
    readings decide on their own."""
    assert Weighing(now=NOW).by_task(example("a/b.py"), "") == 1.0


def test_older_proof_weighs_less_but_never_nothing():
    """Intention: "along with time factors". An old proven file is still true,
    and a corpus that forgets everything older than a weekend unlearns what it
    has already been taught."""
    weighing = Weighing(now=NOW)
    fresh = weighing.by_time(example("a.py", at=NOW))
    week = weighing.by_time(example("a.py", at=NOW - timedelta(days=7)))
    year = weighing.by_time(example("a.py", at=NOW - timedelta(days=365)))
    assert fresh > week > year > 0.0
    assert year >= 0.05


def test_an_example_taught_many_times_stops_pulling_so_hard(tmp_path):
    """Intention: "based off of previous actions". An example that has been in
    every round so far and has not fixed the problem is not the one that is
    going to, and leaving it at full weight is how a loop spends a hundred
    rounds re-teaching what it already knows."""
    store = Store(tmp_path / "state")
    store.assert_fact("a/b.py", "has", attr=TAUGHT, value="6")
    weighing = Weighing(store, now=NOW)
    assert weighing.by_teaching(example("a/b.py")) < 1.0
    assert weighing.by_teaching(example("never/taught.py")) == 1.0


def test_the_average_example_counts_one(tmp_path):
    """THE ONE THAT KEEPS THIS AN EXPERIMENT ABOUT WEIGHTING.

    Intention: scaling a loss scales the gradient, so a corpus whose weights
    average three trains at three times the learning rate. That is a different
    experiment from the one being run, and its result would be read as
    "weighting helped" or "weighting hurt" when all that changed was the step
    size.
    """
    weighing = Weighing(mistakes=refused(tmp_path, "a.py", 5), now=NOW)
    over = weighing.over([example("a.py"), example("b.py"), example("c.py")],
                         task="a.py")
    assert len(over) == 3
    # Intention: to within the rounding, not exactly. Weights are written to
    # four places because they go into a dataset file a person may read, and a
    # mean of 1.00003 is the rounding — a thousandth is far tighter than
    # anything a gradient could notice, and demanding more would be a test of
    # float printing rather than of the rule.
    assert abs(sum(one["weight"] for one in over) / 3.0 - 1.0) < 1e-3
    assert over[0]["weight"] > over[1]["weight"]


def test_no_examples_is_no_weights():
    """Intention: an empty corpus divides by nothing, and dividing by nothing
    in the budget of a training run is not a place to find out."""
    assert Weighing(now=NOW).over([]) == []


def test_every_weight_stays_inside_its_bounds(tmp_path):
    """Intention: no single reading may silence the corpus or drown it. Four
    multipliers can compound, and the clamp is what stops one example from
    being the only thing a round learns."""
    weighing = Weighing(mistakes=refused(tmp_path, "a.py", 50), now=NOW)
    got = weighing.weigh(example("a.py", at=NOW), task="a.py")
    assert 0.1 <= got["weight"] <= 8.0
