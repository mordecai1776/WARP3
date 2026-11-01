from __future__ import annotations

import math
from projects.master.trust import (
    EXECUTION,
    RULE,
    JUDGEMENT,
    UNMEASURED,
    UNKNOWN_KIND,
    PRIOR_WEIGHT,
    RETRY_FLOOR,
    FALSE_PASS_CEILING,
    UNEXECUTED_CEILING,
    Verdict,
    Standing,
    prior_for,
    standing,
    weigh,
    may_authorise_retry,
    false_pass_rate,
    settle,
)


def test_prior_for_unknown_kind_returns_default() -> None:
    """Assert that an unclassified evaluator gets the unknown kind prior."""
    result = prior_for("weird_kind")
    expected = UNKNOWN_KIND
    assert result == expected, f"Expected {expected} for unknown kind, got {result}"


def test_standing_handles_zero_seen() -> None:
    """Assert that standing returns the prior when no verdicts have been seen."""
    verdict = Verdict(evaluator="eval1", kind=EXECUTION, passed=True, ran_it=True)
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=0,
        false_passes=0,
        false_fails=0,
    )
    
    # Assert the object exists and has the right prior
    assert standing_obj.trust == UNMEASURED[EXECUTION], \
        f"Standing trust should be {UNMEASURED[EXECUTION]} for zero seen, got {standing_obj.trust}"
    assert standing_obj.basis == "unmeasured", \
        f"Basis should be 'unmeasured' for zero seen, got {standing_obj.basis}"


def test_false_pass_rate_is_correct_ratio() -> None:
    """Assert that false_pass_rate calculates the ratio of false passes correctly."""
    # Create a standing object with 100 seen, 10 false passes, 0 false fails
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=100,
        false_passes=10,
        false_fails=0,
    )
    
    rate = false_pass_rate(standing_obj)
    expected = 0.10  # 10/100
    assert rate == expected, f"Expected false pass rate {expected}, got {rate}"


def test_false_pass_rate_is_zero_when_unseen() -> None:
    """Assert that false_pass_rate returns 0.0 when the evaluator has seen nothing."""
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=0,
        false_passes=5,  # Should be ignored
        false_fails=0,
    )
    
    rate = false_pass_rate(standing_obj)
    assert rate == 0.0, f"Expected 0.0 for unseen evaluator, got {rate}"


def test_weigh_passes_full_weight_when_ran() -> None:
    """Assert that weigh returns the full standing trust when the verdict ran."""
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=10,
        false_passes=0,
        false_fails=0,
    )
    
    verdict = Verdict(
        evaluator="eval1",
        kind=EXECUTION,
        passed=True,
        ran_it=True,
    )
    
    weight = weigh(verdict, standing_obj)
    # The weight should be the standing trust, capped at 1.0
    assert weight == standing_obj.trust, \
        f"Weight should match standing trust {standing_obj.trust}, got {weight}"


def test_weigh_caps_unexecuted_verdict() -> None:
    """Assert that weigh caps the weight when the verdict didn't actually run."""
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=10,
        false_passes=0,
        false_fails=0,
    )
    
    verdict = Verdict(
        evaluator="eval1",
        kind=EXECUTION,
        passed=True,
        ran_it=False,  # The key difference
    )
    
    weight = weigh(verdict, standing_obj)
    expected_cap = UNEXECUTED_CEILING
    assert weight == expected_cap, \
        f"Weight should be capped at {expected_cap} for unexecuted verdict, got {weight}"


def test_may_authorise_retry_checks_floor() -> None:
    """Assert that may_authorise_retry returns False when trust is below the floor."""
    # Create a standing object with trust just below the floor
    standing_obj = standing(
        evaluator="eval1",
        kind=EXECUTION,
        seen=10,
        false_passes=0,
        false_fails=0,
    )
    
    # Manually adjust trust to be just under the floor (0.5)
    # We need to construct a standing where the calculated trust is < 0.5
    # Formula: (right + prior * 8) / (looked + 8)
    # Let's just use the function and assert it works with a specific constructed object
    # Or simpler: assert it works with the default standing we just made, 
    # but we need to force a low trust.
    
    # Let's construct a specific standing with low trust
    low_trust_standing = Standing(
        evaluator="eval1",
        kind=EXECUTION,
        trust=0.49,
        basis="low_trust",
        seen=10,
        false_passes=0,
        false_fails=0,
    )
    
    result = may_authorise_retry(low_trust_standing)
    assert result == False, \
        f"May authorise retry should be False for trust 0.49, got {result}"


def test_settle_filters_out_judgement_when_execution_passes() -> None:
    """Assert that settle ignores judgement verdicts when execution has passed."""
    # Setup: One execution verdict that passed, and one judgement verdict.
    # The execution verdict should dominate.
    
    execution_verdict = Verdict(
        evaluator="exec",
        kind=EXECUTION,
        passed=True,
        ran_it=True,
    )
    
    judgement_verdict = Verdict(
        evaluator="judge",
        kind=JUDGEMENT,
        passed=True,
        ran_it=True,
    )
    
    # We need standings for both. The execution one has a high prior (0.8).
    # The judge has a lower prior (0.25).
