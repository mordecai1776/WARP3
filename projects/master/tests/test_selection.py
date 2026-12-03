# WARP3/projects/master/tests/test_selection.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/tests/test_selection.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/selection.py. Stdlib otherwise.
#  Description:
#    Selection held to the three signals it is allowed: execution decides
#    admission, coverage across every difficulty band and specialty decides the
#    shape, forgetting ranks within a band — and the estimate of how much an
#    example moves the model refuses rather than returning a weak number.
#  User intention (Andrew, 2026-08-31):
#    Correctness, coverage and forgetting; influence is not built.
# ============================================================================
from __future__ import annotations

import pytest

import selection


def one(specialty="coder", body="x", passed=True, band="ordinary", forgotten=0,
        parsed=True):
    return selection.Example(specialty=specialty, body=body, passed=passed,
                             band=band, forgotten=forgotten, parsed=parsed)


def test_execution_decides_admission_and_says_why_when_it_refuses():
    """Intention: whether it passed execution is the only signal here that
    OBSERVED the work being right rather than estimating it, so it is the one
    that decides. Every refusal names its own cause, because a set that dropped
    work silently could not be argued with later."""
    assert selection.admit(one()) == ""

    refusals = [
        selection.admit(one(parsed=False)),
        selection.admit(one(passed=False)),
        selection.admit(one(body="   ")),
        selection.admit(one(band="impossible")),
    ]
    assert all(refusals), "every one of these must be refused"
    assert len(set(refusals)) == 4, "and each for its own stated reason"
    assert "negative store" in selection.admit(one(passed=False)), (
        "a failure is not discarded, it is routed")


def test_the_same_lesson_arriving_twice_is_one_lesson():
    """Intention: content-addressed, so a duplicate is recognised however it was
    routed here and whichever run produced it — not counted, which would only
    catch the copies that arrived together."""
    twice = [one(body="def f(): return 1"), one(body="def f(): return 1")]
    assert len(selection.dedup(twice)) == 1

    # Same body, different specialty, is a different lesson.
    assert len(selection.dedup([one(body="b"), one(specialty="tester", body="b")])) == 2


def test_what_the_set_is_missing_is_the_question_that_gets_answered():
    """Intention: coverage is what actually breaks under selection, so the
    reading offers what is ABSENT rather than what scored best. A caller cannot
    fix a gap it was never shown."""
    thin = [one(band="trivial"), one(band="ordinary")]
    assert selection.gaps(thin) == ("hard", "hardest")
    assert selection.gaps([one(band=b) for b in selection.BANDS]) == ()


def test_a_set_that_has_quietly_become_all_one_thing_says_so():
    """Intention: the failure is a set that collapsed onto one band, and a total
    cannot show it. The bound is on the BAND rather than on the whole, because
    losing a band entirely is the damage and having a little too much of one is
    not."""
    lopsided = [one(band="hard", body=f"h{n}") for n in range(9)]
    lopsided.append(one(band="trivial", body="t"))
    reading = selection.spread(lopsided)

    assert reading["crowded"] == ("hard",)
    assert reading["missing"] == ("ordinary", "hardest")
    assert reading["by_band"]["hard"] == 9

    even = [one(band=b, body=b) for b in selection.BANDS]
    assert selection.spread(even)["crowded"] == ()


def test_scarcity_inverts_which_band_is_worth_keeping():
    """THE RULE A READER WILL THINK IS BACKWARDS.

    Intention: with plenty of data the hard examples carry the signal; with
    little, they stop being signal and become noise, because a scarce set cannot
    cover the outliers they represent. So the preference flips, and the flip is
    stated here rather than left in a comment nobody runs."""
    plentiful = selection.favoured(selection.SCARCE_BELOW * 10)
    scarce = selection.favoured(50)

    assert plentiful[0] == "trivial" and plentiful[-1] == "hardest"
    assert scarce[0] == "hardest" and scarce[-1] == "trivial"
    assert tuple(reversed(plentiful)) == scarce


def test_the_pick_goes_band_by_band_and_not_best_first():
    """Intention: selecting the top scores collapses coverage, and was measured
    BELOW random where taking turns across bands beat it. So with room for four
    out of a pool dominated by one band, the pick still carries every band."""
    pool = [one(band="hard", body=f"h{n}", forgotten=99) for n in range(20)]
    pool += [one(band=b, body=b) for b in ("trivial", "ordinary", "hardest")]

    picked = selection.choose(pool, room=4, pool_size=len(pool))
    assert len(picked) == 4
    assert {p.band for p in picked} == set(selection.BANDS), (
        "best-first would have returned four hard examples and no coverage")


def test_the_pick_never_returns_work_that_did_not_pass():
    """Intention: admission and selection are one road, not two — anything the
    door refused cannot reappear because the room was not full."""
    pool = [one(body="bad", passed=False), one(body="worse", parsed=False),
            one(body="good")]
    picked = selection.choose(pool, room=10, pool_size=3)
    assert [p.body for p in picked] == ["good"]
    assert selection.choose(pool, room=0, pool_size=3) == []


def test_within_a_band_what_is_forgotten_most_comes_first():
    """Intention: forgetting count is the most seed-stable score measured and,
    for a set meant to be permanent, the only one re-measured every epoch by
    construction — so it cannot go stale the way a fixed score would."""
    ranked = selection.rank_within([one(body="a", forgotten=1),
                                    one(body="b", forgotten=7),
                                    one(body="c", forgotten=3)])
    assert [r.forgotten for r in ranked] == [7, 3, 1]

    # Ties break on the content hash, so the order is the same every run.
    tied = [one(body=f"t{n}") for n in range(5)]
    assert selection.rank_within(tied) == selection.rank_within(list(reversed(tied)))


def test_scoring_by_how_much_an_example_moves_the_model_refuses_out_loud():
    """Intention: the door this file will not open, kept as something that can
    be CALLED so the refusal is findable from the thing somebody reaches for. A
    weak score would be used; a refusal states, once, why it is not there."""
    with pytest.raises(selection.NotMeasurable) as raised:
        selection.by_influence([one(), one(body="y")])

    said = str(raised.value)
    assert "0.1-7.3%" in said and "97.7%" in said, "the measurement is the argument"
    assert "choose()" in said, "and it names what to use instead"
