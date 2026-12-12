# WARP3/warp2/record/tests/test_a_child_step_is_judged_only_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_child_step_is_judged_only_alone.py
#  Used by   : pytest (CHECK_FIXES.bat; the Linux VM).
#  Uses      : warp2/record/supervisor.py (Supervisor.run, judged_alone, steps_now),
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    The rise in the runner's lifetime peak around a child step is judged
#    against the bar only when no other step ran in the runner while the child
#    ran (BUILD_LOG 2886, Muse 3582). The raw rise is always kept; a child with
#    a step beside it is set aside with the reason, never passed or failed.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust." (BUILD_LOG 1482.)
# ============================================================================
from __future__ import annotations

import os
import threading
import time

from warp2.record import supervisor
from warp2.record.tests.test_supervisor import _supervisor


def _says_its_pid():
    """Intention: a small child body that finishes at once."""
    return os.getpid()


def _sleeps_a_little():
    """Intention: a child body that runs long enough for another step to begin beside it."""
    time.sleep(1.5)
    return os.getpid()


def test_a_child_alone_is_judged(tmp_path, monkeypatch):
    """Intention: the fix - the old line said the rise but never whether another step could have caused it."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("pid", _says_its_pid, isolate=True)
    assert got["outcome"] == "ok"
    assert got["memory"]["steps_beside"] == 0
    judged = got["memory"]["runner_peak_judged"]
    # BUILD_LOG 2888 (Muse 3586): a rise with no step beside it is set aside, cause unnamed - not passed.
    assert judged in ("alone", "unread: a runner peak could not be read") or "cause unnamed" in judged


def test_a_step_beside_the_child_sets_it_aside(tmp_path, monkeypatch):
    """Intention: a step begun on another thread while the child runs sets the child aside; the rise is kept."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    other, _, _ = _supervisor(tmp_path / "other", monkeypatch, late=30, cancel_multiple=10)
    beside = threading.Thread(target=lambda: (time.sleep(0.3), other.run("quick", lambda: 1, isolate=False)))
    beside.start()
    got = sup.run("slow", _sleeps_a_little, isolate=True)
    beside.join()
    assert got["memory"]["steps_beside"] >= 1
    assert "runner_peak_rose_mb" in got["memory"]
    if got["memory"]["runner_peak_rose_mb"] is not None:
        assert got["memory"]["runner_peak_judged"].startswith("set aside")


def test_judged_alone_reads_the_counts():
    """Intention: the judgement from the counts alone - nought beside is alone, a step beside is set aside,
    an unread peak is said unread, and a step waiting on the same thread is not counted."""
    read = {"runner_peak_rose_mb": 120}
    # BUILD_LOG 2888 (Muse 3586): alone and flat is judged; alone and risen is set aside, cause unnamed.
    assert supervisor.judged_alone({"runner_peak_rose_mb": 0}, {"begun": 5, "others_in_flight": 0},
                                   {"begun": 5, "others_in_flight": 0})["runner_peak_judged"] == "alone"
    assert "cause unnamed" in supervisor.judged_alone(read, {"begun": 5, "others_in_flight": 0},
                                                      {"begun": 5, "others_in_flight": 0})["runner_peak_judged"]
    aside = supervisor.judged_alone(read, {"begun": 5, "others_in_flight": 1}, {"begun": 7, "others_in_flight": 0})
    assert aside["steps_beside"] == 3 and aside["runner_peak_judged"].startswith("set aside: 3")
    unread = supervisor.judged_alone({"runner_peak_rose_mb": None}, {"begun": 1, "others_in_flight": 0},
                                     {"begun": 1, "others_in_flight": 0})
    assert unread["runner_peak_judged"].startswith("unread")
    assert supervisor.steps_now()["others_in_flight"] == 0
