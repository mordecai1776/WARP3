# WARP3/warp2/control/tests/test_a_wait_line_says_what_its_hash_leaves_out.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_wait_line_says_what_its_hash_leaves_out.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/reload_wait_count.py (writer_stamp).
#  Description:
#    The writer stamp's loaded_code_is says in words that the hash covers three functions only, and that
#    helpers and globals are not covered, so nobody spends it as a whole-module claim. Fails on the old text.
#    BUILD_LOG 3080, Muse 4017.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes.
# ============================================================================
from __future__ import annotations

from warp2.control import reload_wait_count as rwc


def test_the_stamp_names_the_three_functions_only_limit():
    """Intention: the face says what the hash leaves out (helpers, globals), not only what it covers."""
    said = rwc.writer_stamp()["loaded_code_is"]
    assert "three functions only" in said
    assert "helpers" in said and "globals" in said and "NOT covered" in said
    assert "not a whole-module claim" in said
