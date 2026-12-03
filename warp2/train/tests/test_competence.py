# WARP3/warp2/train/tests/test_competence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_competence.py
#  Used by   : pytest.
#  Uses      : warp2/train/competence.py, warp2/train/mistakes.py,
#              warp2/store/store.py.
#  Description:
#    That training's share of the machine's time is one minus how much of its
#    work the door is accepting.
#  User intention (Andrew, 2026-09-11):
#    "Most of what it does should be training until it becomes more competent",
#    and: "it should be a training amount that is connected to how much it is
#    able to do when it is asked to do somthing. So it will be a lot at first
#    and then go down as it makes less mistakes."
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.competence import LEAST_TIME, MOST_TIME, Competence
from warp2.train.mistakes import Mistakes


def door(tmp_path, accepted: int, refused: int) -> Competence:
    """A door that has let this many through and turned this many away."""
    seen = Mistakes(Store(tmp_path / "state"))
    for _ in range(refused):
        seen.note("a.py", "no")
    for _ in range(accepted):
        seen.note_accepted()
    return Competence(mistakes=seen)


def test_a_machine_that_lands_nothing_trains_almost_all_the_time(tmp_path):
    """Intention: "a lot at first". Twenty attempts, none accepted — there is
    nothing this machine can usefully spend its time on except getting better
    at the thing it cannot do."""
    got = door(tmp_path, accepted=0, refused=20).share()
    assert got["share"] == MOST_TIME
    assert got["able"] == 0.0


def test_a_machine_that_lands_everything_trains_as_little_as_before(tmp_path):
    """Intention: "and then go down as it makes less mistakes". A twentieth is
    the cadence the loop already gave training, so a machine that no longer
    makes mistakes ends up exactly where this started."""
    got = door(tmp_path, accepted=20, refused=0).share()
    assert got["share"] == LEAST_TIME
    assert got["able"] == 1.0


def test_it_moves_between_the_two_ends_and_never_past_them(tmp_path):
    """Intention: a straight line, with nothing to tune. The only two numbers
    are the ends, and both mean something a person can say out loud."""
    seen = []
    for accepted in (0, 5, 10, 15, 20):
        got = door(tmp_path / f"n{accepted}", accepted=accepted,
                   refused=20 - accepted).share()
        seen.append(got["share"])
    assert seen == sorted(seen, reverse=True)
    assert max(seen) == MOST_TIME and min(seen) <= 0.2


def test_nothing_measured_trains_at_the_ceiling(tmp_path):
    """Intention: a machine that has not yet shown it can do anything is
    exactly the case Andrew described as "a lot at first". The unmeasured
    answer must not be the confident one."""
    for accepted, refused in ((0, 0), (1, 0), (0, 2)):
        got = door(tmp_path / f"a{accepted}r{refused}", accepted, refused).share()
        assert got["basis"] == "unmeasured"
        assert got["share"] == MOST_TIME


def test_no_store_at_all_trains_hard_rather_than_raising(tmp_path):
    """Intention: a training budget must never be the thing that stops the run,
    and the safe direction for a reading nobody could take is more training."""
    got = Competence(None).share()
    assert got["basis"] == "unmeasured"
    assert got["share"] == MOST_TIME


def test_a_tally_that_will_not_read_trains_hard_rather_than_raising(tmp_path):
    class Broken:
        def door(self):
            raise RuntimeError("no")

    got = Competence(mistakes=Broken()).share()
    assert got["basis"] == "unmeasured"
    assert got["share"] == MOST_TIME


def test_it_recovers_as_the_machine_improves(tmp_path):
    """THE ONE ANDREW ASKED FOR IN SO MANY WORDS.

    Intention: "it will be a lot at first and then go down as it makes less
    mistakes". A lifetime ratio would hold a bad first week against the machine
    for ever; the tally decays, so getting better is felt.
    """
    seen = Mistakes(Store(tmp_path / "state"))
    for _ in range(30):
        seen.note("a.py", "no")
    bad = Competence(mistakes=seen).share()["share"]
    for _ in range(200):
        seen.note_accepted()
    good = Competence(mistakes=seen).share()["share"]
    assert bad == MOST_TIME
    assert good < 0.1
