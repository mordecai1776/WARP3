# WARP3/warp2/record/tests/test_a_child_step_says_the_runner_bytes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_child_step_says_the_runner_bytes.py
#  Used by   : pytest (CHECK_FIXES.bat; the Linux VM).
#  Uses      : warp2/record/supervisor.py (Supervisor.run, runner_bytes),
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A step run in a child says the runner's own committed memory before and
#    after it, beside "isolated" (BUILD_LOG 2859, Codex 850), so one record
#    shows whether moving a step to a child (2858) kept its growth out of
#    the runner. An unread size is said as None, never as a number.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust." (BUILD_LOG 1482.)
# ============================================================================
from __future__ import annotations

import os

from warp2.record import supervisor
from warp2.record.tests.test_supervisor import _supervisor


def _says_its_pid():
    """Intention: a small child body that finishes at once."""
    return os.getpid()


def test_a_child_outcome_says_the_runner_before_and_after(tmp_path, monkeypatch):
    """Intention: the fix - the old child outcome's memory had the child's peak only, not the runner's bytes."""
    sizes = iter([3 * 2**30, 3 * 2**30 + 5 * 2**20])
    monkeypatch.setattr(supervisor, "_runner_now", lambda: next(sizes))
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("pid", _says_its_pid, isolate=True)
    assert got["outcome"] == "ok" and got["isolated"] is True
    assert got["memory"]["runner_before_mb"] == 3072
    assert got["memory"]["runner_after_mb"] == 3077
    assert "peak_mb" in got["memory"]


def test_an_unread_size_is_said_as_none():
    """Intention: nought means unread - it is never reported as a runner of 0 MB."""
    assert supervisor.runner_bytes(0, 0) == {"runner_before_mb": None, "runner_after_mb": None}
    assert supervisor.runner_bytes(2**30, 2 * 2**30) == {"runner_before_mb": 1024, "runner_after_mb": 2048}
