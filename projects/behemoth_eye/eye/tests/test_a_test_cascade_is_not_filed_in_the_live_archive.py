# WARP3/projects/behemoth_eye/eye/tests/test_a_test_cascade_is_not_filed_in_the_live_archive.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_test_cascade_is_not_filed_in_the_live_archive.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : WARP3/conftest.py (the per-test environment); the place
#              eye/concept_cycle.py `_in_flight_capture_hook` writes to.
#  Description:
#    Under pytest, the Eye's in-flight capture folder is the test's own, never
#    the tree's state/archive/raw_capture.
#  User intention (Andrew, 2026-08-17 / 2026-09-18): running the suite can
#    never reach the live system. Found 2026-10-25 (BUILD_LOG 596): test
#    cascades were filed as live capture generations (child-6, child-14, and
#    the pids of start-up test runs).
# ============================================================================
from __future__ import annotations

import os
from pathlib import Path


def test_the_capture_folder_under_test_is_not_the_live_archive():
    live = (Path(__file__).resolve().parents[4] / "state" / "archive" / "raw_capture").resolve()
    chosen = os.environ.get("WARP3_RAW_CAPTURE_DIR")
    assert chosen, "a test must not fall back to the tree's own capture archive"
    assert Path(chosen).resolve() != live
    assert live not in Path(chosen).resolve().parents
