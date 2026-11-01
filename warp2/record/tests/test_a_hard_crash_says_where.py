# WARP2/warp2/record/tests/test_a_hard_crash_says_where.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_hard_crash_says_where.py
#  Used by   : pytest.
#  Uses      : warp2/record/supervisor.py (Supervisor, _child);
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A child process that dies hard — a memory access violation, which no
#    Python error handler sees — leaves the stack it died in, in its dump
#    file, and the journal row names that file.
#  User intention (Andrew): find why the picture work crashes. 2026-10-09,
#    "ok lets get it done" — fix 4.11 of claude/warp2_fix_plan_2026_10_09.md
#    (live: the picture process ended 8 times with exit 0xC0000005 and
#    nothing said where).
# ============================================================================
from __future__ import annotations

from warp2.record.tests.test_supervisor import _supervisor


def _crashes_hard():
    """Intention: reads memory at address nought — an access violation, as on the live machine."""
    import ctypes
    ctypes.string_at(0)


def test_a_hard_crash_leaves_the_stack_it_died_in(tmp_path, monkeypatch):
    """Intention: the dump names the function that crashed."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("crashes", _crashes_hard, isolate=True)
    assert got["outcome"] == "error" and got.get("dump")
    said = open(got["dump"], encoding="utf-8").read()
    assert "_crashes_hard" in said and "Fatal Python error" in said
