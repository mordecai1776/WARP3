# WARP3/warp2/tests/test_a_crashed_test_run_is_not_a_pass.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_crashed_test_run_is_not_a_pass.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : run_tests.py (Counts, verdict).
#  Description:
#    BUILD_LOG 607. A pytest that crashed or was cut off has no FAILED line;
#    the old run_tests said ALL TESTS PASSED over it. Now it says INCOMPLETE.
#  User intention (Andrew, 2026-09-24): "who builds tests with no visual
#    cues — how do you expect anyone to see when anything goes wrong."
# ============================================================================
from __future__ import annotations

import run_tests


def _counts(passed=0, failed_names=()):
    """Intention: a score as pytest's own lines would have built it."""
    counts = run_tests.Counts()
    for i in range(passed):
        counts.read(f"t.py::test_{i} PASSED")
    for name in failed_names:
        counts.read(f"{name} FAILED")
    return counts


def test_a_crash_with_no_failed_line_is_incomplete():
    """Intention: Windows access violation mid-run is not a pass."""
    line = run_tests.verdict(_counts(passed=40), 3221225477)
    assert "INCOMPLETE" in line and "3221225477" in line and "PASSED" not in line


def test_a_run_where_nothing_ran_is_incomplete():
    """Intention: zero tests run is not a pass either."""
    assert "INCOMPLETE" in run_tests.verdict(_counts(), 0)


def test_failures_are_named_failed():
    """Intention: a failed test still reads as failed, whatever the code."""
    assert "FAILED" in run_tests.verdict(_counts(passed=3, failed_names=["t.py::bad"]), 1)


def test_a_clean_run_still_passes():
    """Intention: tests ran, none failed, every pytest ended with 0."""
    assert run_tests.verdict(_counts(passed=5), 0) == "ALL TESTS PASSED"
