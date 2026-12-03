# WARP3/warp2/room/tests/test_helpers_are_only_as_many_as_fit_in_free_memory.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_helpers_are_only_as_many_as_fit_in_free_memory.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/helpers.py, warp2/room/budget.py, warp2/pieces_book/many.py, parts.py, warp2/tags/dehydrated/kept_record.py.
#  Description:
#    Helper processes are counted by memory as well as by cores and jobs; with room for none the work is done in
#    the process itself; the three places that start helpers all ask.
#  User intention (Andrew, 2026-11-27 01:29): "Well fix it then". BUILD_LOG 2317.
# ============================================================================
"""No more helper processes than the free memory pays for."""
from __future__ import annotations

import os
from pathlib import Path

from warp2.room.budget import Budget
from warp2.room.helpers import helpers_that_fit

GB = 2 ** 30


def _room(free, owed):
    return Budget(free=lambda: free, owed=lambda: owed, held=lambda: 0)


def test_helpers_are_counted_by_memory_cores_and_jobs():
    cores = os.cpu_count() or 1
    assert helpers_that_fit(64, _room(100 * GB, 0), mine=GB // 2) == cores           # plenty of room: the cores
    assert helpers_that_fit(1, _room(100 * GB, 0), mine=GB // 2) == 1                # no more than the jobs
    assert helpers_that_fit(64, _room(5 * GB, 4 * GB), mine=GB // 2) == min(cores, 2)   # 1 GB spare, half a GB each
    assert helpers_that_fit(64, _room(2 * GB, 4 * GB), mine=GB // 2) == 0            # short: none - do it here


def test_every_place_that_starts_helpers_asks_first():
    root = Path(__file__).resolve().parents[2]
    for file in ("pieces_book/many.py", "pieces_book/parts.py", "tags/dehydrated/kept_record.py"):
        text = (root / file).read_text(encoding="utf-8")
        assert "helpers_that_fit(" in text, file
        assert "max_workers=min(os.cpu_count()" not in text and "max_workers=max(min(os.cpu_count()" not in text, file
