# WARP2/projects/master/tests/test_negatives.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_negatives.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/negatives.py. Stdlib otherwise.
#  Description:
#    Every failed attempt kept in a store of its own and never as training
#    text: only the near misses that ran and failed an assertion are admitted,
#    and they serve exactly three things — the verifier, a binary preference
#    signal with the too-alike pairs dropped, and corrections that train as
#    positives.
#  User intention (Andrew, 2026-08-31):
#    "these batches will have all of the positive and negative examples."
# ============================================================================
from __future__ import annotations

import pytest

import negatives


def failed(task="t1", body="assert 1 == 2", how=negatives.RAN_AND_FAILED,
           specialty="coder", complaint=""):
    return negatives.Failure(specialty=specialty, task=task, body=body, how=how,
                             complaint=complaint)


def test_a_failure_is_never_offered_as_training_text():
    """THE MISTAKE THIS FILE EXISTS TO PREVENT.

    Intention: a small model trained on negatively-framed text reproduces the
    thing it was warned about, and nothing in the loss curve says so. Because
    the damage is silent, the refusal has to be loud, and it has to name the
    three uses that are sanctioned instead."""
    store = negatives.Negatives()
    store.keep(failed())

    with pytest.raises(negatives.NotALesson) as raised:
        store.as_training_text()

    said = str(raised.value)
    for use in ("for_verifier", "for_preference", "for_correction"):
        assert use in said, "the refusal points at the real uses"


def test_only_work_that_ran_and_failed_an_assertion_is_kept():
    """Intention: near-miss negatives gained about two points across seven
    benchmarks where negatives dominated by obvious errors did WORSE than none
    at all — and hurt small models most, which is what this machine has. The
    distinction is free from the execution trace, so it is made at the door."""
    store = negatives.Negatives()
    assert store.keep(failed(how=negatives.RAN_AND_FAILED)) == ""

    for how in (negatives.DID_NOT_PARSE, negatives.DID_NOT_IMPORT,
                negatives.TIMED_OUT):
        why = store.keep(failed(task=how, how=how))
        assert "not a near miss" in why

    assert len(store) == 1
    assert len(store.turned_away) == 3, "turned away is recorded, not forgotten"


def test_the_verifier_gets_the_failures_because_that_is_the_evidenced_use():
    """Intention: the closest published system produced 491 successes against
    5,557 failures, trained on the successes, and used the failures ONLY to
    train the thing that judges. Every row carries a false label and the
    complaint that earned it."""
    store = negatives.Negatives()
    store.keep(failed(task="t1", complaint="expected 2, got 1"))
    store.keep(failed(task="t2", specialty="tester", body="assert x"))

    rows = store.for_verifier()
    assert len(rows) == 2
    assert all(row["label"] is False for row in rows)
    assert any(row["why"] == "expected 2, got 1" for row in rows)
    assert len(store.for_verifier("tester")) == 1, "and it can be asked per specialty"


def test_a_wrong_answer_too_like_the_right_one_is_dropped_from_the_preference():
    """Intention: preference training on near-identical pairs collapsed a small
    model's refusal rate from 80.5% to 54.8%. Filtering the most-similar few
    percent prevented it and beat adding a regulariser, so the filter is here
    rather than a term in a loss nobody can see."""
    store = negatives.Negatives()
    store.keep(failed(task="close", body="return alpha beta gamma delta"))
    store.keep(failed(task="far", body="import socket listen forever loop"))

    winners = [
        negatives.Failure(specialty="coder", task="close",
                          body="return alpha beta gamma delta",
                          how=negatives.RAN_AND_FAILED),
        negatives.Failure(specialty="coder", task="far",
                          body="return alpha beta gamma delta",
                          how=negatives.RAN_AND_FAILED),
    ]
    signal = store.for_preference(winners)

    assert signal["dropped_too_alike"] == ("close",)
    assert all(pair["task"] == "far" for pair in signal["pairs"])
    assert {pair["desirable"] for pair in signal["pairs"]} == {True, False}


def test_likeness_is_asked_of_the_smaller_so_a_quote_is_recognised():
    """Intention: a long wrong answer that quotes a short right one whole is
    close to it, and asking the share of the larger would have called that
    pair distant. The measure is crude on purpose — it gates, it does not
    judge."""
    assert negatives.likeness("alpha beta gamma", "alpha beta gamma") == 1.0
    assert negatives.likeness("alpha beta gamma",
                              "alpha beta gamma and much more besides") == 1.0
    assert negatives.likeness("alpha beta", "socket listen") == 0.0
    assert negatives.likeness("", "anything") == 0.0


def test_the_third_use_turns_a_failure_into_a_positive_example():
    """Intention: this is what makes the file more than a filter. Wrong attempt,
    why it was wrong, and the fix is a POSITIVE example, and that shape measured
    +1.5 to +3.4 points where feeding the failure in as text did not. It needs
    the complaint, so a failure with none is not a correction."""
    store = negatives.Negatives()
    store.keep(failed(task="t1", complaint="off by one"))
    store.keep(failed(task="t2", complaint=""))

    made = store.for_correction({"t1": "return n + 1", "t2": "return n"})
    assert len(made) == 1, "t2 has no complaint, so there is nothing to correct from"
    assert made[0]["trains_as"] == "positive"
    assert made[0]["why"] == "off by one" and made[0]["fix"] == "return n + 1"


def test_a_low_yield_is_reported_rather_than_hidden():
    """Intention: a yield near 8% is normal — the closest published system ran
    there — and a yield near one would mean the checks had stopped checking. So
    the number is put in front of a person rather than left to be inferred."""
    store = negatives.Negatives()
    for n in range(11):
        store.keep(failed(task=f"t{n}", body=f"body {n}"))

    standing = store.standing(winners=1)
    assert standing["kept"] == 11 and standing["winners"] == 1
    assert standing["yield"] == round(1 / 12, 4)
    assert negatives.Negatives().standing()["yield"] == 0.0
