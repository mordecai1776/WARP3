# WARP2/projects/master/tests/test_batches.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_batches.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/batches.py, projects/master/selection.py.
#  Description:
#    The named permanent sets held to the two rules that are structural: a set
#    accumulates and is never replaced, and the master is assembled by taking
#    turns across the specialty sets rather than pooled or written to.
#  User intention (Andrew, 2026-08-31):
#    "we need the master batch and a batch for each specialty. These batches
#    will have all the training that the model will ever do in one big run."
# ============================================================================
from __future__ import annotations

import pytest

import batches
import selection


def one(specialty="coder", body="x", band="ordinary", forgotten=0, passed=True):
    return selection.Example(specialty=specialty, body=body, passed=passed,
                             band=band, forgotten=forgotten)


def test_a_set_only_ever_grows_and_nothing_can_be_taken_out():
    """THE ONE STRUCTURAL CLAIM WITH A THEOREM BEHIND IT.

    Intention: a system that trains on data REPLACING what came before has an
    error that grows without bound; one whose data ACCUMULATES has an error
    bounded by a constant, however many rounds are run. So removal is not a
    missing feature here — it is the operation the result does not cover, and
    it refuses by name."""
    every = batches.Batches()
    every.add(one(body="first"))
    every.add(one(body="second"))
    assert len(every.of("coder")) == 2

    with pytest.raises(batches.Sealed) as raised:
        every.drop("coder", "whatever")
    assert "bounded by a constant" in str(raised.value)
    assert len(every.of("coder")) == 2, "and the refusal changed nothing"


def test_adding_says_which_of_the_three_things_happened():
    """Intention: "it went in", "it was already here" and "it was refused" are
    three different facts, and a caller that cannot tell them apart cannot tell
    a full set from a rejecting one."""
    every = batches.Batches()
    assert every.add(one(body="a")) == ""
    assert every.add(one(body="a")) == "already here"

    why = every.add(one(body="bad", passed=False))
    assert why and "negative store" in why
    assert every.of("coder").refused[0][1] == why, "and the refusal is kept, not dropped"


def test_the_master_cannot_be_written_to_because_it_is_a_view():
    """Intention: a master somebody can write to is one that will drift away
    from the sets it is supposed to be a view of. The refusal points at what to
    do instead rather than only saying no."""
    every = batches.Batches()
    with pytest.raises(batches.Sealed) as raised:
        every.of(batches.MASTER)
    assert "write to a specialty" in str(raised.value)


def test_the_master_is_built_by_taking_turns_across_the_specialty_sets():
    """Intention: round-robin across per-specialty rankings measured 50.9 where
    pooling and scoring together measured 47.9 and a hand-curated mixture 49.5.
    So with room for three across three specialties, one comes from each — a
    pool would have taken all three from whichever set scored highest."""
    every = batches.Batches()
    for name in ("coder", "tester", "reader"):
        for n in range(10):
            every.add(one(specialty=name, body=f"{name}{n}", forgotten=n))

    taken = every.master(room=3)
    assert len(taken) == 3
    assert {t.specialty for t in taken} == {"coder", "tester", "reader"}


def test_an_unstated_quota_is_equal_shares_and_a_stated_one_is_obeyed():
    """Intention: an unstated quota must not quietly encode somebody's guess
    about which specialty matters, so the default is even. A stated one is the
    place that guess belongs, said out loud."""
    assert batches.even_quota(["a", "b", "c", "c"]) == {"a": 1 / 3, "b": 1 / 3,
                                                        "c": 1 / 3}
    assert batches.even_quota([]) == {}

    every = batches.Batches()
    for name in ("coder", "tester"):
        for n in range(40):
            every.add(one(specialty=name, body=f"{name}{n}", forgotten=n))

    lopsided = every.master(room=20, quota={"coder": 0.9, "tester": 0.1})
    from_tester = [t for t in lopsided if t.specialty == "tester"]
    assert 0 < len(from_tester) < 10, (
        "the stated quota was obeyed, and the small share was not zeroed")


def test_the_master_carries_every_band_and_not_just_the_deepest_set():
    """Intention: the whole reason for turns instead of a pool is coverage. A
    set with twenty hard examples and one of every other band must still put
    the other bands into the master."""
    every = batches.Batches()
    for n in range(20):
        every.add(one(body=f"h{n}", band="hard", forgotten=99))
    for band in ("trivial", "ordinary", "hardest"):
        every.add(one(specialty="tester", body=band, band=band))

    taken = every.master(room=8)
    assert set(selection.BANDS) <= {t.band for t in taken}


def test_the_standing_names_what_is_wrong_rather_than_leaving_it_to_be_counted():
    """Intention: a report of totals is the blindness this design exists to
    avoid. A band missing entirely and a band crowding the others out are the
    two failures, so both are named in the reading."""
    every = batches.Batches()
    for n in range(9):
        every.add(one(body=f"h{n}", band="hard"))
    every.add(one(body="t", band="trivial"))

    standing = every.standing()
    assert standing["specialties"] == 1 and standing["examples"] == 10
    assert standing["over_all"]["crowded"] == ("hard",)
    assert standing["over_all"]["missing"] == ("ordinary", "hardest")
    assert "never written to" in standing["why"]


def test_an_empty_master_is_empty_rather_than_an_error():
    """Intention: nothing trained yet is a normal state on a machine that
    accumulates from zero, and it must read as empty rather than as a fault."""
    assert batches.Batches().master(room=5) == []
    assert batches.Batches().standing()["examples"] == 0
