# WARP2/warp2/work/tests/test_ram_lines_carry_time.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_ram_lines_carry_time.py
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
STAMP = re.compile(r"^\[WARP2\] \d{4}-\d\d-\d\d \d\d:\d\d:\d\d ")


def test_low_and_recovered_lines_carry_the_time(monkeypatch, capsys):
    """Intention: both lines start with the date and time, then the old words."""
    values = iter([500 * MB, 500 * MB, 2000 * MB])
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: next(values))
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    monkeypatch.setattr(memory_gate.time, "sleep", lambda seconds: None)
    assert memory_gate.wait_for_headroom(SimpleNamespace(raised=lambda: False)) == ""
    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    assert len(lines) == 2
    assert all(STAMP.match(line) for line in lines)
    assert "Low free RAM (500 MB)" in lines[0]
    assert "RAM recovered (2000 MB free)" in lines[1]


def test_health_still_reads_the_timed_lines():
    """Intention: the stamp does not hide the MB from the health reading's patterns."""
    from warp2.progress import health
    low = "[WARP2] 2026-10-28 14:22:01 Low free RAM (14 MB); waiting for 1536 MB before starting more work."
    back = "[WARP2] 2026-10-28 14:22:09 RAM recovered (1700 MB free); resuming."
    assert health._LOW.search(low).group(1) == "14"
    assert health._BACK.search(back).group(1) == "1700"
