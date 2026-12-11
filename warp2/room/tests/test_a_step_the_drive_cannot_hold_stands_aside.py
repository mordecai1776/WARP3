# WARP3/warp2/room/tests/test_a_step_the_drive_cannot_hold_stands_aside.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_step_the_drive_cannot_hold_stands_aside.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/room/disk.py (DiskWatch, DiskTaken, fits_the_disk),
#              warp2/work/side/turns.py (SideTurns._fits_the_room, _disk_watch).
#  Description:
#    A step's take of the drive is measured while it runs (the most the free
#    bytes fell) and kept; a step that took more than is free now stands
#    aside, a step never measured is tried, and when nothing fits the one that
#    took least is left in. The step chooser asks the drive (old code did not:
#    every step was given its turn on a full drive).
#  User intention (Andrew, 2026-11-29 19:00): "it should adapt to what is there
#    with what it is doing". BUILD_LOG 2868.
# ============================================================================
from __future__ import annotations

import time
from types import SimpleNamespace

from warp2.room.disk import DiskTaken, DiskWatch, fits_the_disk
from warp2.work.side.turns import SideTurns

MB = 2 ** 20


class _Step:
    """Intention: a step with only a verb and the room flag."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, verb):
        self.verb = verb
        self.sizes_itself = False


def test_a_run_is_measured_by_the_most_the_free_bytes_fell(tmp_path):
    """Intention: free 900, falls to 300 mid-run, back to 800 at the end: the step took 600."""
    looks = iter([900 * MB, 300 * MB])
    with DiskWatch(tmp_path, "assemble_webs", look=lambda: next(looks, 800 * MB), every=0.01):
        time.sleep(0.1)
    assert DiskTaken(tmp_path).took("assemble_webs") == 600 * MB


def test_a_step_that_took_more_than_is_free_stands_aside_and_a_new_one_is_tried(tmp_path):
    """Intention: 600 taken against 500 free stands aside; 100 taken and never measured are in."""
    DiskTaken(tmp_path).keep("assemble_webs", {"took": 600 * MB})
    DiskTaken(tmp_path).keep("small", {"took": 100 * MB})
    steps = [_Step("assemble_webs"), _Step("small"), _Step("never_measured")]
    assert [s.verb for s in fits_the_disk(tmp_path, steps, free=500 * MB)] == ["small", "never_measured"]
    assert [s.verb for s in fits_the_disk(tmp_path, steps, free=700 * MB)] == ["assemble_webs", "small",
                                                                                "never_measured"]


def test_when_nothing_fits_the_least_taking_step_is_left_in(tmp_path):
    """Intention: the work narrows, it does not stop."""
    DiskTaken(tmp_path).keep("big", {"took": 600 * MB})
    DiskTaken(tmp_path).keep("less", {"took": 200 * MB})
    assert [s.verb for s in fits_the_disk(tmp_path, [_Step("big"), _Step("less")], free=50 * MB)] == ["less"]


def test_the_step_chooser_asks_the_drive(tmp_path, monkeypatch):
    """Intention: SideTurns leaves out the step the drive cannot hold (fails on the old code, which never asked)."""
    import shutil
    DiskTaken(tmp_path).keep("assemble_webs", {"took": 10 ** 18})
    monkeypatch.setattr(SideTurns, "__init__", lambda self, *a, **k: None)
    import warp2.room.tight as room
    monkeypatch.setattr(room, "tight", lambda: False)
    turns = SideTurns()
    turns.shared = SimpleNamespace(state=tmp_path)
    mine = [_Step("assemble_webs"), _Step("other")]
    assert shutil.disk_usage(str(tmp_path)).free < 10 ** 18
    assert [s.verb for s in turns._fits_the_room(mine)] == ["other"]
    assert hasattr(turns._disk_watch(mine[0]), "__enter__")
