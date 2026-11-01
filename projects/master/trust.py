# WARP2/projects/master/trust.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/trust.py
#  Used by   : projects/master/tests/test_trust.py; later, the master's
#              train-until-right loop, which may only retry against an
#              evaluator this file says can be trusted to say no honestly.
#  Uses      : stdlib only (dataclasses, math). NOTHING from warp2 — the proof
#              runner puts only this folder and the test folder on the path.
#  Description:
#    What each evaluator's verdict is worth, measured from its own record of
#    passing work that was wrong and failing work that was right, with an
#    honest prior before it has a record and execution gating everything.
#  User intention (Andrew, 2026-08-31):
#    "as long as their is an evaluator that is trusted and when not it will only
#    train once same as the other model." So trust cannot be a word somebody
#    applies to an evaluator — it has to be a number the evaluator earned, and
#    losing it has to change what the loop is allowed to do.
# ============================================================================
"""How much an evaluator's verdict counts, and whether it may authorise a retry.

A verifier is a program and it has bugs. One that passes work later shown to be
wrong is worse than no verifier at all, because a training loop pointed at it
stops being a search for a correct answer and becomes a search for the answer
that fools it. This file measures that, from the record, per evaluator.
"""
from __future__ import annotations

from dataclasses import dataclass

# The three kinds of evaluator, in the order they are believed. EXECUTION ran
# the thing and watched what happened. RULE read it and applied a fixed test.
# JUDGEMENT asked a model what it thought. They are not interchangeable and
# the order is not a preference — it is what each one can actually observe.
EXECUTION = "execution"
RULE = "rule"
JUDGEMENT = "judgement"

# What to assume before an evaluator has a record, per kind. These are priors
# from the measured field, not guesses, and they are deliberately unflattering:
# rule-based verifiers were measured rejecting correct answers at over 38%, and
# model judges accepting wrong ones at 35-68%. An evaluator starts out
# suspected and earns its way up, because the opposite default is how a loop
# spends a night optimising against a broken test.
UNMEASURED = {
    EXECUTION: 0.80,
    RULE: 0.55,
    JUDGEMENT: 0.25,
}

# What an evaluator of unknown kind is assumed to be worth. The lowest of the
# three, because an evaluator nobody has classified is one nobody has thought
# about.
UNKNOWN_KIND = 0.25

# How many observations an evaluator's prior is worth. Its record has to
# outweigh the prior rather than replace it on the first surprise: one lucky
# pass must not make a judge trustworthy, and one unlucky miss must not
# condemn an execution harness. A gradient, not a switch at some n.
PRIOR_WEIGHT = 8.0

# Below this an evaluator may not authorise a retry loop. Not because its
# verdict is worthless — it still weighs something — but because "keep going
# until this says yes" against a verifier that lies is a search for the lie.
RETRY_FLOOR = 0.5

# And the share of PASSES that may be wrong before it may not be retried
# against at all, whatever its overall trust says. THE TWO WAYS OF BEING WRONG
# ARE NOT THE SAME COST HERE, and treating them alike was a real defect in the
# first draft of this file, caught by its own test: an evaluator that wrongly
# FAILS good work only wastes attempts, and the loop still terminates on
# something correct. One that wrongly PASSES bad work makes the loop converge
# on whatever fools it, which is the measured failure — roughly a quarter of a
# self-built code suite accepts a wrong answer. So this is checked on its own,
# against passes only, and it is not smoothed by a flattering overall record.
FALSE_PASS_CEILING = 0.1

# What a verdict is worth when the thing that produced it never ran. A model
# judging code it did not execute was measured wrong about its own repairs
# most of the time, so it is not zero (it may still be a hint) and it may
# never be enough to close anything on its own.
UNEXECUTED_CEILING = 0.2


@dataclass(frozen=True)
class Verdict:
    """One evaluator's answer about one piece of work."""

    evaluator: str
    kind: str
    passed: bool
    ran_it: bool = False


@dataclass(frozen=True)
class Standing:
    """What an evaluator's record says it is worth, and how sure that is.

    Intention: `basis` travels with the number for the same reason it does
    everywhere else in this tree — a trust derived from three observations must
    not be presented with the authority of one derived from three hundred.
    """

    evaluator: str
    kind: str
    trust: float
    basis: str
    seen: int
    false_passes: int
    false_fails: int
    why: str = ""


# Intention: the prior for a kind of evaluator, held for the kinds nobody has
# classified too. Looked up rather than branched on, so adding a fourth kind is
# a line in the table above and not a change to the arithmetic.
def prior_for(kind: str) -> float:
    return UNMEASURED.get(str(kind), UNKNOWN_KIND)


# Intention: THE NUMBER, and it counts both ways it can be wrong. A verifier
# that passes bad work and one that fails good work are different failures with
# different costs, and an evaluator that never says no is as useless as one
# that never says yes — so both are subtracted rather than only the fashionable
# one. Smoothed toward the prior by PRIOR_WEIGHT observations so a short record
# moves the number a little and a long one moves it a lot.
def standing(evaluator: str, kind: str, seen: int,
             false_passes: int, false_fails: int) -> Standing:
    looked = max(0, int(seen))
    wrong = max(0, int(false_passes)) + max(0, int(false_fails))
    prior = prior_for(kind)
    if looked <= 0:
        return Standing(evaluator=str(evaluator), kind=str(kind), trust=prior,
                        basis="unmeasured", seen=0, false_passes=0, false_fails=0,
                        why=f"no record yet; assumed {prior:.2f} for a {kind} evaluator")
    right = max(0, looked - wrong)
    trust = (right + prior * PRIOR_WEIGHT) / (looked + PRIOR_WEIGHT)
    return Standing(
        evaluator=str(evaluator), kind=str(kind),
        trust=round(min(1.0, max(0.0, trust)), 6),
        basis="measured", seen=looked,
        false_passes=max(0, int(false_passes)), false_fails=max(0, int(false_fails)),
        why=(f"{right} of {looked} verdicts held up "
             f"({false_passes} passed work that was wrong, "
             f"{false_fails} failed work that was right)"),
    )


# Intention: what one verdict actually counts for. A verdict from something
# that did not RUN the work is capped however good its record is, because its
# record cannot include the thing it could not see. This is where "execution
# gates everything" stops being a slogan.
def weigh(verdict: Verdict, standing_of: Standing) -> float:
    weight = float(standing_of.trust)
    if not verdict.ran_it:
        weight = min(weight, UNEXECUTED_CEILING)
    return round(max(0.0, min(1.0, weight)), 6)


# Intention: whether the loop may keep retrying against this evaluator. The
# measured reason for the floor: verifier-driven training against an
# exploitable checker does not converge on correct work, it converges on the
# exploit, and roughly a quarter of a self-built code suite accepts a wrong
# answer. An evaluator below the floor still reports; it just may not be the
# thing a loop is told to satisfy.
def may_authorise_retry(standing_of: Standing) -> bool:
    if float(standing_of.trust) < RETRY_FLOOR:
        return False
    return false_pass_rate(standing_of) <= FALSE_PASS_CEILING


# Intention: how often this evaluator said yes when it should have said no,
# measured on its own and NOT blended with the times it was wrong the other
# way. An evaluator can look respectable overall and still be the one thing a
# loop must never be pointed at, and a single number hides exactly that.
def false_pass_rate(standing_of: Standing) -> float:
    looked = max(0, int(standing_of.seen))
    if looked <= 0:
        return 0.0
    return round(max(0, int(standing_of.false_passes)) / float(looked), 6)


# Intention: the order the verdicts are read in, and the veto. Execution first
# because it is the only one that observed the work happening; a judgement is
# discarded outright when execution has already said no, because a model that
# talks a failing artifact into passing is the exact failure this ordering
# exists to prevent. It is not weighted down in that case — it is not heard.
def settle(verdicts, standings) -> dict:
    by_name = {row.evaluator: row for row in standings}
    ran = [v for v in verdicts if v.kind == EXECUTION and v.ran_it]
    execution_failed = any(not v.passed for v in ran)

    heard = []
    ignored = []
    for verdict in verdicts:
        if execution_failed and verdict.kind == JUDGEMENT:
            ignored.append(verdict.evaluator)
            continue
        row = by_name.get(verdict.evaluator)
        if row is None:
            row = standing(verdict.evaluator, verdict.kind, 0, 0, 0)
        heard.append((verdict, weigh(verdict, row), row))

    passing = sum(weight for verdict, weight, _ in heard if verdict.passed)
    failing = sum(weight for verdict, weight, _ in heard if not verdict.passed)
    trusted = [row for _, _, row in heard if may_authorise_retry(row)]
    return {
        "passed": bool(ran) and not execution_failed and passing > failing,
        "for": round(passing, 6),
        "against": round(failing, 6),
        "heard": [verdict.evaluator for verdict, _, _ in heard],
        "ignored": ignored,
        "may_retry": bool(trusted) and any(row.kind == EXECUTION for row in trusted),
        "why": _why(bool(ran), execution_failed, ignored, passing, failing),
    }


# Intention: the sentence behind the verdict, because a caller handed only a
# boolean cannot tell "it ran and it failed" from "nothing ran at all", and
# those call for opposite responses.
def _why(anything_ran: bool, execution_failed: bool, ignored: list,
         passing: float, failing: float) -> str:
    if not anything_ran:
        return "nothing ran it, so nothing here can close it"
    if execution_failed:
        silenced = f"; {len(ignored)} judgement(s) not heard" if ignored else ""
        return f"execution said no{silenced}"
    if passing > failing:
        return f"execution passed it, and the weight behind it is {passing:.2f}"
    return f"execution passed it, but {failing:.2f} against {passing:.2f} says otherwise"
