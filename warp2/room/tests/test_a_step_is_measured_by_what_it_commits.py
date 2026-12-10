# WARP3/warp2/room/tests/test_a_step_is_measured_by_what_it_commits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_step_is_measured_by_what_it_commits.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/room/inline.py (committed, _own, InlineGrowth).
#  Description:
#    A step run inside the runner is measured by the memory the runner
#    commits (private bytes on Windows), not by its working set. Found live
#    2026-12-10: runner 19276 went from 4.3 GB to 20.2 GB private while
#    Windows had trimmed its working set to 54 MB, so every inline step said
#    it grew little and none was moved into a child (BUILD_LOG 2857).
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust. If it has more, it needs to
#    adjust to that."
# ============================================================================
"""An inline step's growth is what the runner commits, not its trimmed working set."""
from __future__ import annotations

import types

import psutil

from warp2.room import inline

GB = 1 << 30


class _Info:
    """Intention: a memory reading like Windows gives - a small working set, large private bytes."""

    def __init__(self, rss: int, private: int | None) -> None:
        """Intention: the two sizes the test sets."""
        self.rss = rss
        if private is not None:
            self.private = private


def test_private_bytes_are_read_where_the_system_says_them(monkeypatch):
    """Intention: the runner's size is its private bytes when they are there."""
    monkeypatch.setattr(psutil, "Process", lambda *a: types.SimpleNamespace(memory_info=lambda: _Info(54 << 20, 20 * GB)))
    assert inline._own() == 20 * GB


def test_resident_size_stands_in_where_there_are_no_private_bytes(monkeypatch):
    """Intention: on a system without private bytes (Linux), the resident size is used."""
    monkeypatch.setattr(psutil, "Process", lambda *a: types.SimpleNamespace(memory_info=lambda: _Info(3 * GB, None)))
    assert inline._own() == 3 * GB


def test_growth_hidden_by_a_trimmed_working_set_is_kept(monkeypatch):
    """Intention: a step that commits 16 GB while its working set shrinks is kept as needing 16 GB."""
    readings = iter([_Info(1588 << 20, 4 * GB), _Info(54 << 20, 20 * GB)])
    monkeypatch.setattr(psutil, "Process", lambda *a: types.SimpleNamespace(memory_info=lambda: next(readings)))
    kept = {}
    peaks = types.SimpleNamespace(record=lambda verb, grew: kept.__setitem__(verb, grew))
    budget = types.SimpleNamespace(reading=lambda held=False: {"new": 64 * GB})
    said = inline.InlineGrowth(peaks, "try_eye_on_tasks", budget=budget).ended()
    assert kept["inline:try_eye_on_tasks"] == 16 * GB
    assert said["grew_mb"] == 16 * 1024
