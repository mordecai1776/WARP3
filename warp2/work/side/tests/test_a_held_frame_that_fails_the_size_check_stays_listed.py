# WARP3/warp2/work/side/tests/test_a_held_frame_that_fails_the_size_check_stays_listed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_held_frame_that_fails_the_size_check_stays_listed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py (HeldApartAverage, take_photo),
#              projects/behemoth_eye/eye/made_of/size_check.py (NotSmallerThanRaw); numpy.
#  Description:
#    BUILD_LOG 3043. The never-taught frames the depth drawing is measured on
#    are a fixed set. A frame whose form fails the size check (not smaller
#    than its raw bytes) stays in the set, listed as not read with the
#    reason; the step does not fail, the set's count does not move, and the
#    averages are over the frames read only and say so (Muse 3944).
#  User intention (Andrew, 2026-12-03): "TAKE IN AND GIVE DEHYDRATED FORMS" -
#    the guard is kept; (2026-11-22) nothing is thrown away.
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
from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402


class Frames:
    """Intention: three frames beside the named one: one fine, one too noisy to dehydrate, one not had."""

    def held_apart_beside(self, count):
        """Intention: the fixed rows, (photo, depth, name)."""
        return [("good.png", "d1", "ai_w frame 0000 (never taught)"),
                ("noisy.png", "d2", "ai_x frame 0000 (never taught)"),
                (None, None, "ai_y: not had (OSError: gone)")]


def _measured(monkeypatch):
    """Intention: HeldApartAverage run with a door that refuses the noisy frame by the size check."""
    # Intention: refuse the noisy frame by the size check; take every other one as it is.
    def take(warp, photo):
        if photo == "noisy.png":
            raise NotSmallerThanRaw("a picture form of 1.34 of its raw bytes is not a dehydrated form")
        return photo
    monkeypatch.setattr(depth_lessons, "take_photo", take)
    monkeypatch.setattr(depth_lessons, "depth_in_metres", lambda depth: np.array([[1.0, 6.0]]))
    warp = SimpleNamespace(eye=None, depth=SimpleNamespace(draw_depth=lambda eye, taken: np.full((1, 2), 3.5)))
    return depth_lessons.HeldApartAverage().measured(warp, Frames(), named_off=1.0, named_flat=2.5)


def test_the_step_does_not_fail_on_a_frame_refused_by_the_size_check(monkeypatch):
    """Intention: the old code let NotSmallerThanRaw end the whole measuring."""
    got = _measured(monkeypatch)
    assert got["frames_measured"] == 2


def test_the_set_count_stays_fixed_and_the_refused_frame_is_listed_with_why(monkeypatch):
    """Intention: frames in the set 4 (named + 3), read 2, not read 2 each with its reason."""
    got = _measured(monkeypatch)
    assert got["frames_in_set"] == 4
    assert got["frames_read"] == 2
    whys = {row["frame"]: row["why"] for row in got["frames_not_read"]}
    assert whys["ai_x frame 0000 (never taught)"].startswith("size check:")
    assert whys["ai_y: not had (OSError: gone)"] == "not had"


def test_the_averages_are_over_the_frames_read_and_say_so(monkeypatch):
    """Intention: off over the named frame (1.0) and the good one (2.5) only."""
    got = _measured(monkeypatch)
    assert got["averaged_over"] == "the frames read only"
    assert got["off_m_all"] == round((1.0 + 2.5) / 2, 3)
