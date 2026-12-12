# WARP3/warp2/record/tests/test_a_child_step_says_the_runner_peak_around_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_child_step_says_the_runner_peak_around_it.py
#  Used by   : pytest (CHECK_FIXES.bat; the Linux VM).
#  Uses      : warp2/record/supervisor.py (Supervisor.run, runner_peaks),
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A step run in a child says the runner's lifetime peak read right before
#    the child starts and right after it ends, with both read times, on the
#    same line as the child's own peak (BUILD_LOG 2885, Muse 3579), so the
#    bar "under 1 GB kept by the runner" (Muse 3577) is read from one line.
#    An unread peak is said as None, never as a size.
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


def test_a_child_outcome_says_the_runner_peak_before_and_after(tmp_path, monkeypatch):
    """Intention: the fix - the old child outcome said the runner's bytes now, never its peak around the child."""
    reads = iter([(4 * 2**30, "2026-12-11T20:00:00Z"), (4 * 2**30 + 300 * 2**20, "2026-12-11T20:05:00Z")])
    monkeypatch.setattr(supervisor, "_runner_peak", lambda: next(reads))
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("pid", _says_its_pid, isolate=True)
    assert got["outcome"] == "ok" and got["isolated"] is True
    memory = got["memory"]
    assert memory["runner_peak_before_mb"] == 4096 and memory["runner_peak_after_mb"] == 4396
    assert memory["runner_peak_rose_mb"] == 300
    assert memory["runner_peak_before_at"] == "2026-12-11T20:00:00Z"
    assert memory["runner_peak_after_at"] == "2026-12-11T20:05:00Z"
    assert "peak_mb" in memory and "runner_before_mb" in memory


def test_an_unread_peak_is_said_as_none():
    """Intention: an unread peak is never reported as a runner peak of 0 MB, and no rise is guessed from it."""
    got = supervisor.runner_peaks((None, "a"), (2**30, "b"))
    assert got["runner_peak_before_mb"] is None and got["runner_peak_after_mb"] == 1024
    assert got["runner_peak_rose_mb"] is None
