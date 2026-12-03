# WARP3/warp2/record/tests/test_late_stacks_are_read_safely.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_late_stacks_are_read_safely.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/record/supervisor.py (Supervisor, LateStacks);
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A child that is busy running Python has its stacks written by a thread
#    that holds the interpreter lock, never by faulthandler's unlocked timed
#    walk; faulthandler fires only as a dead man, when the lock is never
#    given back.
#  User intention (Andrew, 2026-10-16): "get everything in working order".
#    Fix 317: five picture children in a row died with exit 0xC0000005 at the
#    tick of faulthandler's repeating 120 s dump, each dump cut off mid-line.
# ============================================================================
from __future__ import annotations

import time

from warp2.record.tests.test_supervisor import _supervisor


def _busy(seconds):
    """Intention: plain Python work that keeps changing its frames, as a picture child does."""
    end = time.monotonic() + seconds
    total = 0
    while time.monotonic() < end:
        # Intention: a plain loop, not a generator — a running generator's frame
        # can hide its callers on some Pythons, and the test reads the caller.
        for i in range(200):
            total += i * i
    return total


def test_a_busy_child_is_never_walked_by_the_unlocked_timer(tmp_path, monkeypatch):
    """Intention: the old code wrote faulthandler's "Timeout (...)!" dumps every period while the body ran."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=0.5, cancel_multiple=20)
    got = sup.run("busy", _busy, args=(3.0,), isolate=True)
    assert got["outcome"] == "ok", got
    said = open(got["dump"], encoding="utf-8").read()
    assert "Timeout (" not in said, said[:400]


def test_a_busy_child_still_says_where_it_is(tmp_path, monkeypatch):
    """Intention: the safe reader writes the body's own frame into the dump file."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=0.5, cancel_multiple=20)
    got = sup.run("busy", _busy, args=(3.0,), isolate=True)
    said = open(got["dump"], encoding="utf-8").read()
    assert "read under the lock" in said and "_busy" in said, said[:400]
