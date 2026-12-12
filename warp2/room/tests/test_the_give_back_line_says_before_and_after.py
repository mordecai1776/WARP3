# WARP3/warp2/room/tests/test_the_give_back_line_says_before_and_after.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_give_back_line_says_before_and_after.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/room/inline.py (InlineGrowth).
#  Description:
#    BUILD_LOG 2893 (Muse 3597). An inline step's line said only grew_mb and gave_back_mb. A give-back above
#    nought next to a runner still holding most of what the step grew read as a pass. Now the same line says
#    the runner's committed size before the step, at its end, and after the give-back - so a second holder
#    shows as a large remainder. With no give-back the after-size is None (not read), never a made-up number.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if it doesn't have enough, it needs
#    to adjust. If it has more, it needs to adjust to that."
# ============================================================================
from __future__ import annotations

import types

from warp2.room import inline

GB = 1 << 30


def _growth(sizes: list, room_gb: int) -> dict:
    """Intention: one step measured with the runner's sizes read in turn and the room the budget says."""
    readings = iter(sizes)
    peaks = types.SimpleNamespace(record=lambda verb, grew: None)
    budget = types.SimpleNamespace(reading=lambda held=False: {"new": room_gb * GB})
    return inline.InlineGrowth(peaks, "do_work", budget=budget, give_back=lambda: None,
                               own=lambda: next(readings)).ended()


def test_a_small_give_back_beside_a_large_remainder_shows_on_one_line():
    """Intention: 4 GB before, 32 GB at the end, 31 GB after the give-back - gave back 1 GB, still holding 27 GB more."""
    said = _growth([4 * GB, 32 * GB, 31 * GB], room_gb=1)
    assert said["gave_back_mb"] == 1024
    assert (said["private_before_mb"], said["private_end_mb"], said["private_after_give_back_mb"]) == (4096, 32768, 31744)


def test_with_no_give_back_the_after_size_is_not_made_up():
    """Intention: room enough - nothing given back, nothing read after, so the after-size is None."""
    said = _growth([4 * GB, 5 * GB], room_gb=64)
    assert said["gave_back_mb"] == 0
    assert said["private_before_mb"] == 4096 and said["private_end_mb"] == 5120
    assert said["private_after_give_back_mb"] is None
