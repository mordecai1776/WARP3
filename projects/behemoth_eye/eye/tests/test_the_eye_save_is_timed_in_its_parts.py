# WARP3/projects/behemoth_eye/eye/tests/test_the_eye_save_is_timed_in_its_parts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eye_save_is_timed_in_its_parts.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all),
#              projects/behemoth_eye/eye/save_pace.py (SavePace).
#  Description:
#    The part of a save once logged as one "eye_pt" (57-90 s live) is timed
#    as resting, the Eye's save, building the actions' kept form and writing
#    it, in that order. Fails on the old code: only "eye_pt" was logged.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts" (BUILD_LOG 1948, 2526; Codex 736 via Muse 2923).
# ============================================================================
from __future__ import annotations

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


def test_the_eye_part_of_a_save_shows_its_four_parts_in_order(tmp_path):
    """Intention: a written save names resting, eye_pt, actions_built, actions_file first, in the order they ran."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    warp.save(force=True)
    names = list(warp.save_phases)
    assert names[:4] == ["resting", "eye_pt", "actions_built", "actions_file"]
    assert all(warp.save_phases[name] >= 0.0 for name in names[:4])
    WarpEye.forget(tmp_path)
