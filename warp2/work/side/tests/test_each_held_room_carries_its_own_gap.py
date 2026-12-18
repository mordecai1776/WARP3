# WARP3/warp2/work/side/tests/test_each_held_room_carries_its_own_gap.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_held_room_carries_its_own_gap.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py (HeldApartAverage); numpy.
#  Description:
#    BUILD_LOG 3046. The depth drawing's record names every held room with
#    its own off, its own flat guess and its own gap, the named frame first,
#    and says what the flat guess is; the average stays beside them
#    unchanged (Muse 3946: four gaps show what one average hides).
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

from warp2.work.side import depth_lessons  # noqa: E402


class Frames:
    """Intention: two rooms beside the named one, one not had."""

    def held_apart_beside(self, count):
        """Intention: the fixed rows, (photo, depth, name)."""
        return [("good.png", "d1", "ai_w frame 0000 (never taught)"), (None, None, "ai_y: not had")]


def _measured(monkeypatch):
    """Intention: the named frame off 1.0 / flat 2.5; the room beside off 2.5 / flat 2.5."""
    monkeypatch.setattr(depth_lessons, "take_photo", lambda warp, photo: photo)
    monkeypatch.setattr(depth_lessons, "depth_in_metres", lambda depth: np.array([[1.0, 6.0]]))
    warp = SimpleNamespace(eye=None, depth=SimpleNamespace(draw_depth=lambda eye, taken: np.full((1, 2), 3.5)))
    return depth_lessons.HeldApartAverage().measured(warp, Frames(), named_off=1.0, named_flat=2.5,
                                                     named_frame="ai_v frame 0000 (never taught)")


def test_every_room_is_listed_with_its_own_gap_named_frame_first(monkeypatch):
    """Intention: the old record had no per-room gap and left the named frame out of the list."""
    rows = _measured(monkeypatch)["per_frame"]
    assert [r["frame"] for r in rows] == ["ai_v frame 0000 (never taught)", "ai_w frame 0000 (never taught)",
                                          "ai_y: not had"]
    assert rows[0]["gap_m"] == -1.5
    assert rows[1]["gap_m"] == 0.0
    assert rows[2]["read"] is False


def test_the_flat_guess_is_said_and_the_average_stays(monkeypatch):
    """Intention: the face says the flat is each room's own; off_m_all keeps its old meaning."""
    got = _measured(monkeypatch)
    assert "each room's own" in got["flat_is"]
    assert got["off_m_all"] == 1.75 and got["gap_m_all"] == round(1.75 - 2.5, 3)
