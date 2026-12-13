# WARP3/warp2/work/tests/test_the_open_says_if_step_code_changed_after_start.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_open_says_if_step_code_changed_after_start.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/came_up_through.py.
#  Description:
#    The open's step-code hash is source on disk at open, not the loaded
#    bytes. The open must say so, and say per file whether it changed after
#    this process started (BUILD_LOG 2909).
#  User intention: Andrew's standing grant (2026-10-16); asked by Muse 3676:
#    "when in the open sequence is the hash read, against when loop.py was
#    imported?"
# ============================================================================
from __future__ import annotations

import time

from warp2.work.came_up_through import CameUpThrough


class _At(CameUpThrough):
    """Intention: a reading with a chosen process start time."""

    def __init__(self, state, started):
        """Intention: hold the chosen start time."""
        super().__init__(state)
        self._at = started

    def started(self):
        """Intention: the chosen start time."""
        return self._at


def test_the_open_says_the_hash_is_disk_source_and_if_it_changed_after_start(tmp_path):
    """Intention: an old start shows the files as changed after it; a future start shows them unchanged."""
    name = "warp2.work.loop"
    late = _At(tmp_path, 0.0).read()["code_age"]
    assert late["is"].startswith("source bytes on disk at open")
    assert late[name]["changed_after_start"] is True and "may not be the loaded code" in late[name]["said"]
    early = _At(tmp_path, time.time() + 3600).read()["code_age"]
    assert early[name]["changed_after_start"] is False and early[name]["said"] == ""
    unknown = _At(tmp_path, None).read()["code_age"]
    assert unknown[name]["changed_after_start"] is None
