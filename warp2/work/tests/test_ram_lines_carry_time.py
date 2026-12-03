# WARP3/warp2/work/tests/test_ram_lines_carry_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_ram_lines_carry_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/memory_gate.py (wait_for_headroom),
#              warp2/progress/health.py (reads the same lines back).
#  Description:
#    2026-10-28: web.log held 318 "Low free RAM" lines, two of them down to
#    4 MB and 14 MB, with no time on any of them, so when they happened could
#    not be told. Each memory line now says the local time it was written, and
#    the health reading still finds the free MB in it.
#  User intention: keep the warp's own record readable (Andrew's rule: the
#    build log and the record must say what happened).
# ============================================================================
from __future__ import annotations

import re
from types import SimpleNamespace

from warp2.work import memory_gate

MB = 2 ** 20
STAMP = re.compile(r"^\[WARP3\] \d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")


def test_the_memory_line_carries_the_time(monkeypatch, capsys):
    """Intention: the line starts with the date and time, then the words. (BUILD_LOG 2439: there is one line now,
    not a low one and a recovered one, because the warp no longer waits for memory - a short room narrows the
    work and the pass goes on.)"""
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 500 * MB)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: None)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False)) == ""
    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    assert len(lines) == 1 and STAMP.match(lines[0])
    assert "Room is tight (500 MB free against 1536 MB" in lines[0]
    assert "the pass runs the work that sizes itself to the room." in lines[0]


def test_the_line_for_a_giving_back_that_made_the_room_carries_the_time(monkeypatch, capsys):
    """Intention: the other line the gate can write says the time too."""
    values = iter([500 * MB, 2000 * MB, 2000 * MB])
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: next(values))
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    assert memory_gate.fit_to_the_room(SimpleNamespace(raised=lambda: False)) == ""
    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    assert len(lines) == 1 and STAMP.match(lines[0])
    assert "Room was tight (500 MB free RAM against 1536 MB" in lines[0]
    assert "which made the room; the pass goes on." in lines[0]


def test_health_still_reads_the_timed_lines():
    """Intention: the stamp does not hide the MB from the health reading's patterns."""
    from warp2.progress import health
    low = "[WARP3] 2026-10-28 14:22:01 Low free RAM (14 MB); waiting for 1536 MB before starting more work."
    back = "[WARP3] 2026-10-28 14:22:09 RAM recovered (1700 MB free); resuming."
    assert health._LOW.search(low).group(1) == "14"
    assert health._BACK.search(back).group(1) == "1700"
