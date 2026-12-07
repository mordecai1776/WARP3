# WARP3/projects/behemoth_eye/eye/tests/test_real_sides_are_counted_in_the_room.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_real_sides_are_counted_in_the_room.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/sides_read_once.py (SidesOnce, sides_once, bytes_of); eye/concept_cycle.py (_sides_built, the
#              real build, only when torch is there); numpy.
#  Description:
#    bytes_of looked only 4 steps deep. A real built side keeps its arrays deeper (sides dict -> Side -> fields ->
#    ValueLadder/Levels -> fields -> arrays), so real sides counted 0 bytes, the room never filled and an open
#    SidesOnce kept every piece. Measured 2026-12-06 02:45 UTC: learn_the_dehydrated_form died with MemoryError at
#    a 43 GB peak inside SidesOnce.read. Now real sides are counted and a small room keeps none of them.
#    BUILD_LOG 2712.
#  User intention (Andrew, 2026-11-09): "All work on the warp should use a set amount of compute and be built
#    to do so."
# ============================================================================
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import sides_read_once  # noqa: E402


class _Levels:
    """Intention: holds its arrays in a list, the way Levels does."""

    # Intention: the stand-in made with arrays of the given size.
    def __init__(self, size: int) -> None:
        self.arrays = [np.zeros(size, dtype=np.float64), np.zeros(size // 2, dtype=np.float64)]


class _Ladder:
    """Intention: holds its arrays in its fields, the way ValueLadder does."""

    # Intention: the stand-in made with arrays of the given size.
    def __init__(self, size: int) -> None:
        self.mant = np.zeros(size, dtype=np.int64)


@dataclass
class _Side:
    """Intention: shaped like concept_cycle.Side - the ladder and levels in its fields."""

    name: str
    ladder: _Ladder
    levels: _Levels


def _built(size: int) -> dict:
    """Intention: sides nested as deep as real ones."""
    return {"data": _Side("data", _Ladder(size), _Levels(size))}


def test_sides_nested_like_real_ones_are_counted():
    """Intention: every array down in the ladder and the levels is counted (old code: 0)."""
    assert sides_read_once.bytes_of(_built(100)) == 800 + 800 + 400


def test_a_small_room_keeps_no_deep_sides():
    """Intention: with room for less than one piece, nothing is kept, however deep its arrays sit."""
    pieces = [object() for _ in range(5)]
    with sides_read_once.SidesOnce(room_bytes=1000) as once:
        for piece in pieces:
            sides_read_once.sides_once(piece, False, "", lambda *_: _built(1000))
        assert not once.kept and once.kept_bytes == 0 and once.not_kept == 5


def test_real_built_sides_are_counted():
    """Intention: a real built side counts at least its picture's bytes."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye.concept_cycle import _sides_built

    # Intention: a stand-in taken picture: one real side shaped like a picture's data.
    class _Taken:
        modality = "image"

        # Intention: the taken picture's one side - its name, shape and array.
        def sides(self):
            array = np.random.default_rng(0).random((3, 64, 64))
            return [("data", array.shape, array)]

    assert sides_read_once.bytes_of(_sides_built(_Taken())) >= 3 * 64 * 64 * 8
