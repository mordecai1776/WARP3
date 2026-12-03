# WARP3/projects/behemoth_eye/eye/tests/test_eye_saves_are_paced.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_eye_saves_are_paced.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye),
#              projects/behemoth_eye/eye/save_pace.py (SavePace).
#  Description:
#    A save that is not yet due is held back and marked; letting the Eye go
#    writes it; an unchanged map is not rewritten.
#  User intention (Andrew, 2026-10-16): "lets do that now and get everything
#    to a working state."
# ============================================================================
from __future__ import annotations

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.save_pace import SavePace  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        """Intention: time starts at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the current made-up time."""
        return self.now


def _opened(tmp_path):
    """Intention: a fresh Eye in its own folder, with a hand-moved clock and a save that cost 40 s."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    clock = Clock()
    warp.pace = SavePace(clock)
    warp.save()
    warp.pace.cost, warp.pace.last_end = 40.0, clock.now
    return warp, clock


def test_a_save_not_yet_due_is_held_back_and_written_when_let_go(tmp_path):
    """Intention: the fix — every save used to write about 1.2 GB however recent the last one was."""
    warp, clock = _opened(tmp_path)
    eye_file = tmp_path / "models" / "eye" / "pairs_small" / "eye.tags"   # 2026-11-21: the Eye is kept only small
    before = eye_file.stat().st_mtime_ns
    clock.now = 10.0
    warp.save()
    assert warp.unsaved and eye_file.stat().st_mtime_ns == before
    WarpEye.forget(tmp_path)
    assert not warp.unsaved


def test_a_due_save_skips_an_unchanged_map(tmp_path):
    """Intention: a due save still writes the Eye, but not a map whose contents did not move."""
    warp, clock = _opened(tmp_path)
    maps = tmp_path / "models" / "eye" / "maps.json"
    before = maps.stat().st_mtime_ns
    clock.now = 10_000.0
    warp.save()
    assert not warp.unsaved and maps.stat().st_mtime_ns == before
    WarpEye.forget(tmp_path)
