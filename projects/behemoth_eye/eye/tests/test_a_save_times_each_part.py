# WARP3/projects/behemoth_eye/eye/tests/test_a_save_times_each_part.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_save_times_each_part.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye),
#              projects/behemoth_eye/eye/save_phases.py (SavePhases),
#              projects/behemoth_eye/eye/save_pace.py (SavePace).
#  Description:
#    A written save records the seconds of each of its parts (the Eye's
#    file, the books, hierarchy.json, concept_web.json); a save that was not
#    due records none. Fails on the old code: no part was timed.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts" (BUILD_LOG 1948).
# ============================================================================
from __future__ import annotations

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.save_pace import SavePace  # noqa: E402
from projects.behemoth_eye.eye.save_phases import SavePhases  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        """Intention: time starts at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the current made-up time."""
        return self.now


def test_phases_add_up_by_name():
    """Intention: each mark takes the time since the last one, under its name."""
    clock = Clock()
    phases = SavePhases(clock)
    clock.now = 2.0
    phases.mark("eye_pt")
    clock.now = 2.5
    phases.mark("books")
    assert phases.seconds == {"eye_pt": 2.0, "books": 0.5}
    assert phases.total() == 2.5


def test_a_written_save_times_each_part_and_a_held_save_none(tmp_path):
    """Intention: the fix — a long save showed only its end time; now each file write shows apart."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    clock = Clock()
    warp.pace = SavePace(clock)
    warp.save(force=True)
    assert set(warp.save_phases) == {"resting", "eye_pt", "actions_built", "actions_file", "books", "hierarchy_before", "hierarchy_summary", "hierarchy",
                                     "concept_web"}
    assert all(value >= 0.0 for value in warp.save_phases.values())
    warp.pace.cost, warp.pace.last_end = 40.0, clock.now
    clock.now = 10.0
    warp.save()
    assert warp.unsaved and warp.save_phases == {}
    WarpEye.forget(tmp_path)


def test_the_hierarchy_part_is_split_into_read_summary_and_write(tmp_path):
    """Intention (BUILD_LOG 2201): the hierarchy took 203 s of a 306 s save with only 100 s of it its mixes; the
    rest shows apart as the prior read, the summary and the write. Fails on the old code: one "hierarchy" only."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    warp.save(force=True)
    order = list(warp.save_phases)
    assert order.index("hierarchy_before") < order.index("hierarchy_summary") < order.index("hierarchy")
    WarpEye.forget(tmp_path)
