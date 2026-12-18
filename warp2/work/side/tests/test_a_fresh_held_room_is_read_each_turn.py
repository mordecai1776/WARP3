# WARP3/warp2/work/side/tests/test_a_fresh_held_room_is_read_each_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_fresh_held_room_is_read_each_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py (FreshHeldRoom); warp2/ask/depth_frames.py (HypersimFrames); numpy.
#  Description:
#    BUILD_LOG 3048. Beside the fixed held rooms, one more never-taught
#    validation room - a different one each turn, never one of the fixed set -
#    is drawn and measured the same way and kept apart (Muse 3950).
#  User intention (Andrew, 2026-11-22): nothing is thrown away.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.ask import depth_frames  # noqa: E402
from warp2.work.side import depth_lessons  # noqa: E402


class Hypersim(depth_frames.HypersimFrames):
    """Intention: six validation scenes, no hub."""

    # Intention: nothing to set up; the scenes are fixed.
    def __init__(self) -> None:
        pass

    def scenes(self, split="train"):
        """Intention: the named one, three beside, two past them."""
        return [f"ai_{i}" for i in range(6)]

    def frames(self, split, scene):
        """Intention: one frame each."""
        return ["0000"]

    def fetched(self, split, scene, frame):
        """Intention: the scene's name as both files."""
        return scene + ".png", scene + "_d"


def test_the_fresh_room_is_past_the_held_set_and_changes_each_turn():
    """Intention: the old frames had no fresh room at all."""
    frames = Hypersim()
    seen = [frames.held_apart_fresh(3, turn)[2].split()[0] for turn in range(4)]
    assert seen == ["ai_4", "ai_5", "ai_4", "ai_5"]


def test_the_fresh_room_is_measured_and_kept_apart(monkeypatch):
    """Intention: off, flat, gap, signed and spread for the fresh room, read true."""
    monkeypatch.setattr(depth_lessons, "take_photo", lambda warp, photo: photo)
    monkeypatch.setattr(depth_lessons, "depth_in_metres", lambda depth: np.array([[1.0, 6.0]]))
    warp = SimpleNamespace(eye=None, depth=SimpleNamespace(draw_depth=lambda eye, taken: np.array([[3.0, 4.5]])))
    row = depth_lessons.FreshHeldRoom().measured(warp, Hypersim(), 1)
    assert row["read"] and row["frame"].startswith("ai_5")
    assert row["off_m"] == 1.75 and row["flat_guess_m"] == 2.5 and row["gap_m"] == -0.75
    assert row["signed_m"] == 0.25 and row["spread_ratio"] == 0.3


def test_frames_with_no_fresh_room_say_so():
    """Intention: read false with why, never an error."""
    row = depth_lessons.FreshHeldRoom().measured(None, object(), 0)
    assert row["read"] is False and row["why"]
