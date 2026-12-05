# WARP3/projects/behemoth_eye/eye/tests/test_a_test_without_the_conftest_still_files_nothing_live.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_test_without_the_conftest_still_files_nothing_live.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/concept_cycle.py `capture_archive_dir`.
#  Description:
#    Even with WARP3_RAW_CAPTURE_DIR unset (the tree's conftest.py not
#    loaded), a cascade run under pytest files its capture outside the tree's
#    state/archive/raw_capture. Outside pytest the live archive is used only
#    on the warp's own (Windows) host; a builder's plain script from a Linux
#    VM files nothing live (BUILD_LOG 2679).
#  User intention (Andrew, 2026-08-17 / 2026-09-18): running the suite can
#    never reach the live system. Found 2026-10-27 (BUILD_LOG 805): a test
#    run from a scratch Python filed 100+ test cascades as live generations
#    771 onward.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from projects.behemoth_eye.eye import concept_cycle
from projects.behemoth_eye.eye.concept_cycle import capture_archive_dir

TREE = Path(__file__).resolve().parents[4]
LIVE = (TREE / "state" / "archive" / "raw_capture").resolve()


def test_under_pytest_without_the_override_the_live_archive_is_not_used(monkeypatch):
    monkeypatch.delenv("WARP3_RAW_CAPTURE_DIR", raising=False)
    chosen = capture_archive_dir(TREE)
    assert chosen != LIVE
    assert LIVE not in chosen.parents


def test_the_override_still_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("WARP3_RAW_CAPTURE_DIR", str(tmp_path))
    assert capture_archive_dir(TREE) == tmp_path.resolve()


def test_outside_pytest_the_live_archive_is_kept(monkeypatch, tmp_path):
    monkeypatch.delenv("WARP3_RAW_CAPTURE_DIR", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(concept_cycle, "on_the_warps_own_host", lambda: True)
    (tmp_path / "state").mkdir()
    assert capture_archive_dir(tmp_path) == (tmp_path / "state" / "archive" / "raw_capture").resolve()


def test_a_plain_script_off_the_warps_host_files_nothing_live(monkeypatch, tmp_path):
    """BUILD_LOG 2679: a plain script (not pytest) run from a builder's Linux VM
    filed generation 769 child-8 into the live archive on 2026-12-05."""
    monkeypatch.delenv("WARP3_RAW_CAPTURE_DIR", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(concept_cycle.sys, "platform", "linux")
    (tmp_path / "state").mkdir()
    chosen = capture_archive_dir(tmp_path)
    assert (tmp_path / "state") not in chosen.parents
