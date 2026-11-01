"""Tests for the confidence artifact.

This module verifies that the confidence system correctly tags data with
verdicts, bins values into monotone bands, and handles the specific logic
of 'stale' calibration and 'self report' refusals.
"""

from projects.master.confidence import (
    VERIFIED, AGREEMENT, PROBE, SELF_REPORT,
    CEILING, BINS, DRIFT_ALLOWED, ENOUGH_TO_JUDGE,
    from_verdict, from_agreement, band, held,
    calibrate, is_stale, weigh, Reading, Bin,
    _stated, _group, _certainty,
    SelfReportRefused,
)


def test_from_verdict_pass():
    """Assert that a passed verdict yields a high confidence weight."""
    reading = from_verdict(passed=True, verdict_weight=1.0)
    assert reading.source == VERIFIED
    assert reading.value == 1.0
    assert reading.samples == 1
    assert reading.why == "a verifier ran it and it passed"


def test_from_verdict_fail():
    """Assert that a failed verdict yields zero confidence."""
    reading = from_verdict(passed=False, verdict_weight=1.0)
    assert reading.source == VERIFIED
    assert reading.value == 0.0
    assert reading.why == "a verifier ran it and it failed"


def test_from_agreement_perfect():
    """Assert that identical answers yield high agreement confidence."""
    answers = ["yes", "yes", "yes"]
    reading = from_agreement(answers)
    # With 3 samples and 1 distinct group, certainty is 1.0 * ceiling(0.75)
    expected = 0.75
    assert reading.source == AGREEMENT
    assert reading.value == expected
    assert reading.samples == 3


def test_from_agreement_diverse():
    """Assert that diverse answers yield lower agreement confidence."""
    answers = ["yes", "no", "maybe"]
    reading = from_agreement(answers)
    # 3 samples, 3 distinct groups -> entropy is high, certainty drops
    # 1 - (log(3)/log(3)) = 0.666... * 0.75 = 0.5
    expected = 0.5
    assert reading.source == AGREEMENT
    assert reading.value == expected


def test_band_none():
    """Assert that a low value bins to 'none'."""
    assert band(0.0) == "none"


def test_band_strong():
    """Assert that a mid-high value bins to 'strong'."""
    assert band(0.5) == "strong"


def test_band_settled():
    """Assert that a high value bins to 'settled'."""
    assert band(0.85) == "settled"


def test_held_clamp():
    """Assert that 'held' clamps a value to its source's ceiling."""
    reading = Reading(source=AGREEMENT, value=0.9)
    # Agreement ceiling is 0.75, so 0.9 should be clamped down
    result = held(reading)
    assert result == 0.75


def test_calibrate_simple():
    """Assert that calibrate correctly tallies observations."""
    # Create a bin for 'strong' (floor 0.45)
    # We feed it 20 samples where 15 were right.
    observations = [(0.5, True)] * 15 + [(0.5, False)] * 5
    bins = calibrate(observations)
    
    # Find the 'strong' bin
    strong_bin = next(b for b in bins if b.name == "strong")
    
    assert strong_bin.name == "strong"
    assert strong_bin.stated == 0.575  # (0.45 + 0.7) / 2
    assert strong_bin.observed == 0.75
    assert strong_bin.seen == 20
    assert strong_bin.stated < strong_bin.observed


def test_calibrate_stale():
    """Assert that a bin becomes 'trustworthy' when drift is low."""
    # Use a bin where observed matches stated closely
    # 'slight' is 0.2 to 0.45. Midpoint is 0.325.
    # 6 right out of 20 yields 0.30 observed accuracy
    observations = [(0.3, True)] * 6 + [(0.3, False)] * 14
    bins = calibrate(observations)
    
    slight_bin = next(b for b in bins if b.name == "slight")
    # Stated: (0.2 + 0.45)/2 = 0.325. Observed: 0.3. Drift: 0.025.
    assert slight_bin.drift == 0.025
    assert slight_bin.trustworthy is True


def test_is_stale_true():
    """Assert that is_stale returns True when bins are unmeasured."""
    # If we have a bin with < 20 samples, it's unmeasured.
    observations = [(0.5, True)] * 15 + [(0.5, False)] * 5
    bins = calibrate(observations)
    
    # The 'strong' bin is measured. Is it trustworthy?
    # Stated 0.575, Observed 0.75. Drift 0.175. Allowed 0.1.
    # So it should be NOT trustworthy.
    strong_bin = next(b for b in bins if b.name == "strong")
    assert strong_bin.trustworthy is False
    
    # Now check is_stale on the whole list
    assert is_stale(bins) is True


def test_weigh_with_stale():
    """Assert that weigh returns 0 weight when calibration is stale."""
    observations = [(0.5, True)] * 15 + [(0.5, False)] * 5
    bins = calibrate(observations)
    
    reading = Reading(source=AGREEMENT, value=0.5)
    result = weigh(reading, bins=bins)
    
    assert result["weight"] == 0.0
    assert result["usable"] is False
