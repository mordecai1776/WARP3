# WARP2/warp2/record/tests/test_a_hard_crash_says_where.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_hard_crash_says_where.py
#  Used by   : pytest.
#  Uses      : warp2/record/supervisor.py (Supervisor, _child);
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A child process that dies hard — a crash no Python error handler sees —
#    leaves the stack it died in, in its dump file, and the journal row names
#    that file.
#    2026-11-09 (BUILD_LOG 1472): the crash is now a real one on Windows too.
#    ctypes.string_at(0) is caught on Windows and turned into an ordinary
#    OSError, so the child did not die there and the test failed on the
#    live machine. faulthandler._sigsegv() ends the process on every system.
#    A real access violation on Windows writes "Windows fatal exception";
#    either heading counts as the crash being said.
#  User intention (Andrew): find why the picture work crashes. 2026-10-09,
#    "ok lets get it done" — fix 4.11 of claude/warp2_fix_plan_2026_10_09.md
#    (live: the picture process ended 8 times with exit 0xC0000005 and
#    nothing said where).
# ============================================================================
from __future__ import annotations

from warp2.record.tests.test_supervisor import _supervisor


def _crashes_hard():
    """Intention: ends the process with a real crash that no Python handler can catch, on every system."""
    import faulthandler
    faulthandler._sigsegv()


def test_a_hard_crash_leaves_the_stack_it_died_in(tmp_path, monkeypatch):
    """Intention: the dump names the function that crashed and says it was a crash."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("crashes", _crashes_hard, isolate=True)
    assert got["outcome"] == "error" and got.get("dump")
    said = open(got["dump"], encoding="utf-8").read()
    assert "_crashes_hard" in said
    assert "Fatal Python error" in said or "Windows fatal exception" in said
    assert "OSError" not in said, "the child must die, not catch the crash as an ordinary error"
