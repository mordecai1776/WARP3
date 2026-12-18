# WARP3/warp2/work/side/tests/test_each_room_carries_signed_gap_and_spread.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_room_carries_signed_gap_and_spread.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py (HeldApartAverage, DepthShape); numpy.
#  Description:
#    BUILD_LOG 3047. Each held room's row carries, beside its gap, the
#    signed mean gap (mean drawn minus mean true depth, sign kept) and the
#    spread ratio (drawn spread over true spread), so fitting toward a middle
#    depth can be told apart from depth learning (Muse 3948).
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
    """Intention: one room beside the named one."""

    def held_apart_beside(self, count):
        """Intention: the fixed row, (photo, depth, name)."""
        return [("good.png", "d1", "ai_w frame 0000 (never taught)")]


def _measured(monkeypatch):
    """Intention: true depth 1 m and 6 m; the Eye draws 3 m and 4 m (too far by 0 on average, spread 0.2 of true)."""
    monkeypatch.setattr(depth_lessons, "take_photo", lambda warp, photo: photo)
    monkeypatch.setattr(depth_lessons, "depth_in_metres", lambda depth: np.array([[1.0, 6.0]]))
    warp = SimpleNamespace(eye=None, depth=SimpleNamespace(draw_depth=lambda eye, taken: np.array([[3.0, 4.5]])))
    shape = depth_lessons.DepthShape.of(np.array([[2.0, 2.0]]), np.array([[1.0, 5.0]]))
    return depth_lessons.HeldApartAverage().measured(warp, Frames(), named_off=1.0, named_flat=2.0,
                                                     named_frame="ai_v frame 0000", named_shape=shape)


def test_each_room_has_its_signed_gap_and_spread_ratio(monkeypatch):
    """Intention: the old rows had no signed gap or spread ratio."""
    named, beside = _measured(monkeypatch)["per_frame"]
    assert named["signed_m"] == -1.0 and named["spread_ratio"] == 0.0
    assert beside["signed_m"] == 0.25 and beside["spread_ratio"] == 0.3
    assert "sign kept" in _measured(monkeypatch)["shape_is"]


def test_a_room_with_no_true_spread_says_none():
    """Intention: no divide by zero; the ratio is said as unknown."""
    assert depth_lessons.DepthShape.of(np.array([[1.0, 2.0]]), np.array([[3.0, 3.0]]))["spread_ratio"] is None
