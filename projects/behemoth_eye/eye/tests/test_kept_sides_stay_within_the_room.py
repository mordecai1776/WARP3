# WARP3/projects/behemoth_eye/eye/tests/test_kept_sides_stay_within_the_room.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_kept_sides_stay_within_the_room.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/sides_read_once.py (SidesOnce, sides_once, bytes_of); numpy. No torch.
#  Description:
#    A SidesOnce keeps built sides only while they fit its room (a share of free memory). Sides that do not fit
#    are built and handed out, not kept - so a video's big frames cannot fill the machine. BUILD_LOG 2620;
#    measured 2026-12-04 10:47 UTC: learn_videos died with MemoryError after BUILD_LOG 2617 kept every frame.
#  User intention (Andrew, 2026-11-09): "All work on the warp should use a set amount of compute and be built
#    to do so."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import sides_read_once  # noqa: E402


class _Ladder:
    """Intention: a stand-in ladder holding arrays the way ValueLadder does (in its attributes)."""

    def __init__(self, size: int) -> None:
        self.mant = np.zeros(size, dtype=np.int64)
        self.expo = self.mant  # the same array twice is counted once


class _Build:
    """Intention: builds sides of `size` int64 numbers each, counting the builds."""

    def __init__(self, size: int) -> None:
        self.size, self.times = size, 0

    def __call__(self, taken, alongside, prefix):
        self.times += 1
        return {"data": _Ladder(self.size)}


def test_bytes_of_counts_arrays_inside_objects_once():
    """Intention: the bytes of built sides are the arrays they hold, each once."""
    assert sides_read_once.bytes_of({"data": _Ladder(100)}) == 800


def test_sides_too_big_for_the_room_are_handed_out_but_not_kept():
    """Intention: with room for one piece, the second piece is built every time and nothing beyond the room is kept."""
    build = _Build(1000)  # 8,000 bytes a piece
    one, two = object(), object()
    with sides_read_once.SidesOnce(room_bytes=10_000) as once:
        for _ in range(3):
            sides_read_once.sides_once(one, False, "", build)
            sides_read_once.sides_once(two, False, "", build)
        assert once.kept_bytes <= 10_000
    assert once.built == 4 and once.handed == 2 and once.not_kept == 3
    assert build.times == 4


def test_no_room_keeps_nothing():
    """Intention: a room of 0 (no reading of free memory) keeps nothing: every read builds, as before 2617."""
    build, piece = _Build(10), object()
    with sides_read_once.SidesOnce(room_bytes=0) as once:
        for _ in range(3):
            sides_read_once.sides_once(piece, False, "", build)
    assert build.times == 3 and once.handed == 0 and not once.kept
