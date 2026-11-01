# WARP2/projects/master/tests/test_until.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_until.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/until.py, and through it trust.py and
#              confidence.py. Stdlib otherwise.
#  Description:
#    The loop held to its two bounds: it stops, and it may only be pointed at
#    an evaluator that has earned the right to say no. Plus the thing the loop
#    exists for — that a failed attempt comes back as an example carrying the
#    complaint that explains it.
#  User intention (Andrew, 2026-08-31):
#    Keep trying while a trusted evaluator says no; where there is none, train
#    once like everything else.
# ============================================================================
from __future__ import annotations

import trust
import until


def _sound():
    return [trust.standing("pytest", trust.EXECUTION, 200, 0, 0)]


def _exploitable():
    return [trust.standing("harness", trust.EXECUTION, 100, 45, 0)]


def _checker(passes_on):
    """A check that starts passing at a given attempt number."""
    state = {"n": 0}

    def check(produced):
        state["n"] += 1
        return [trust.Verdict("pytest" if passes_on else "harness",
                              trust.EXECUTION,
                              passed=state["n"] >= passes_on if passes_on else False,
                              ran_it=True)]
    return check


def test_it_stops():
    """THE FIRST BOUND.

    Intention: the gains from retrying were measured to fall away after two or
    three rounds. A loop that runs twenty times is not learning — it is
    searching for something that fools the check.
    """
    tried = []

    def attempt(number, complaints):
        tried.append(number)
        return f"attempt {number}"

    settled = until.until(attempt, _checker(0), _sound())
    assert settled.outcome == until.SPENT
    assert settled.tries == until.MAX_ATTEMPTS
    assert len(tried) == until.MAX_ATTEMPTS
    assert settled.worked is False
    assert "attempts spent" in settled.why


def test_it_stops_the_moment_it_passes():
    """Intention: the cap is a ceiling, not a quota. Work that passed on the
    first try must not be attempted twice to fill the allowance."""
    tried = []

    def attempt(number, complaints):
        tried.append(number)
        return f"attempt {number}"

    settled = until.until(attempt, _checker(2), _sound())
    assert settled.outcome == until.PASSED
    assert settled.tries == 2
    assert tried == [1, 2]
    assert settled.worked is True


def test_an_evaluator_that_has_not_earned_it_gets_exactly_one_try():
    """THE SECOND BOUND, AND THE ONE THAT MATTERS MOST.

    Intention: a loop pointed at a verifier that can be fooled does not
    converge on correct work, it converges on the exploit. So the question is
    asked BEFORE the first attempt — deciding afterwards would mean the
    expensive part already ran against a checker nobody vouched for.
    """
    assert until.may_loop(_sound()) is True
    assert until.may_loop(_exploitable()) is False
    assert until.tries_allowed(_exploitable()) == 1
    assert until.tries_allowed(_sound()) == until.MAX_ATTEMPTS

    tried = []

    def attempt(number, complaints):
        tried.append(number)
        return f"attempt {number}"

    settled = until.until(attempt, _checker(0), _exploitable())
    assert settled.outcome == until.ONCE
    assert tried == [1]
    assert "earned the right" in settled.why


def test_no_evaluator_at_all_is_also_one_try():
    """Intention: an empty roster is not permission. Nothing vouching for a
    check is the same situation as a check nobody trusts."""
    assert until.may_loop([]) is False
    assert until.tries_allowed([]) == 1


def test_each_failure_comes_back_carrying_what_it_was_told():
    """THE REASON THE LOOP EXISTS.

    Intention: a failed attempt is an example, not a discard. The next attempt
    is shown the complaint in the checker's own words, so it is told the thing
    it must fix rather than only that it was wrong.
    """
    seen = []

    def attempt(number, complaints):
        seen.append(complaints)
        return f"attempt {number}"

    settled = until.until(attempt, _checker(0), _sound(), tags=("gate", "test"))
    assert seen[0] == ()
    assert len(seen[1]) == 1 and seen[1][0], "the second try is shown the first complaint"
    assert len(seen[2]) == 2

    failures = [one for one in settled.attempts if not one.passed]
    assert len(failures) == until.MAX_ATTEMPTS
    assert all(one.complaint for one in failures)
    assert all(one.tags == ("gate", "test") for one in settled.attempts)


def test_a_failure_is_kept_as_a_lesson_and_weighed_by_the_check_not_the_answer():
    """Intention: a confident no is a strong example and an unreliable no is a
    weak one, whatever either was about. The weight is a fact about the check.
    """
    def attempt(number, complaints):
        return "x"

    settled = until.until(attempt, _checker(0), _sound())
    kept = until.lessons(settled)
    assert kept, "failures are the lessons here"
    assert all(one.weight > 0.0 for one in kept)


def test_nothing_is_kept_when_the_scale_it_would_be_weighed_on_is_stale():
    """Intention: training at an invented weight is how a calibration that has
    quietly drifted becomes an error trained in. No honest weight, no lesson.
    """
    import confidence
    stale = confidence.calibrate([(0.8, True)] * 6 + [(0.8, False)] * 24)
    assert confidence.is_stale(stale) is True

    def attempt(number, complaints):
        return "x"

    settled = until.until(attempt, _checker(2), _sound(), bins=stale)
    assert settled.outcome == until.PASSED, "it still runs and still passes"
    assert until.lessons(settled) == [], "but nothing is learned from it"


def test_escalation_is_a_report_and_not_another_try():
    """Intention: the loop has already established that trying again does not
    work. The useful act is naming what was tried and what it was told."""
    def attempt(number, complaints):
        return "x"

    spent = until.until(attempt, _checker(0), _sound())
    report = until.escalation(spent)
    assert report["escalate"] is True
    assert report["tries"] == until.MAX_ATTEMPTS
    assert len(report["complaints"]) == until.MAX_ATTEMPTS

    passed = until.until(attempt, _checker(1), _sound())
    assert until.escalation(passed)["escalate"] is False
