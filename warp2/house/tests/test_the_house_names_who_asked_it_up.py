# WARP3/warp2/house/tests/test_the_house_names_who_asked_it_up.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_house_names_who_asked_it_up.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/server.py (Lifecycle, Asker).
#  Description:
#    The house's start line names who asked it up: the parent's pid, name and
#    start time (UTC). A parent that cannot be read, or one that started after
#    the house (a reused pid), is filed with "none", never guessed. Fails on
#    the old code: there was no Asker and the start line named only the
#    house's own pid (BUILD_LOG 2904; Muse 3656).
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
"""Tests that the house's start line names who asked it up."""
from __future__ import annotations

import os

from warp2.house import server


def test_the_start_line_names_the_asker(capsys):
    """Intention: pid, name and start time of the asker on the start line."""
    server.Lifecycle(0.0).started(5000, {"pid": 4242, "name": "python.exe", "started": "2026-12-12T17:08:00Z"})
    out = capsys.readouterr().out
    assert "asked up by pid 4242 (python.exe, started 2026-12-12T17:08:00Z)" in out


def test_the_real_parent_is_read():
    """Intention: this test run's own parent is read with its name and UTC start time."""
    seen = server.Asker.seen()
    assert seen["pid"] == os.getppid()
    assert seen["name"] and seen["started"].endswith("Z")


def test_an_unreadable_asker_is_none_not_guessed(capsys):
    """Intention: a pid that is not there gives None parts, and the line says none."""
    seen = server.Asker.seen(pid=2 ** 30)
    assert seen == {"pid": 2 ** 30, "name": None, "started": None}
    server.Lifecycle(0.0).started(5000, seen)
    assert "(none, started none)" in capsys.readouterr().out
