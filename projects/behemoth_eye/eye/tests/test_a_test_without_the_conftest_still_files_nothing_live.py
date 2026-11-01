# WARP2/projects/behemoth_eye/eye/tests/test_a_test_without_the_conftest_still_files_nothing_live.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_test_without_the_conftest_still_files_nothing_live.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/concept_cycle.py `capture_archive_dir`.
#  Description:
#    Even with WARP2_RAW_CAPTURE_DIR unset (the tree's conftest.py not
#    loaded), a cascade run under pytest files its capture outside the tree's
#    state/archive/raw_capture. Outside pytest the live archive is unchanged.
#  User intention (Andrew, 2026-08-17 / 2026-09-18): running the suite can
#    never reach the live system. Found 2026-10-27 (BUILD_LOG 805): a test
#    run from a scratch Python filed 100+ test cascades as live generations
#    771 onward.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from projects.behemoth_eye.eye.concept_cycle import capture_archive_dir

TREE = Path(__file__).resolve().parents[4]
LIVE = (TREE / "state" / "archive" / "raw_capture").resolve()


def test_under_pytest_without_the_override_the_live_archive_is_not_used(monkeypatch):
    monkeypatch.delenv("WARP2_RAW_CAPTURE_DIR", raising=False)
    chosen = capture_archive_dir(TREE)
    assert chosen != LIVE
    assert LIVE not in chosen.parents


def test_the_override_still_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("WARP2_RAW_CAPTURE_DIR", str(tmp_path))
    assert capture_archive_dir(TREE) == tmp_path.resolve()


def test_outside_pytest_the_live_archive_is_kept(monkeypatch, tmp_path):
    monkeypatch.delenv("WARP2_RAW_CAPTURE_DIR", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    (tmp_path / "state").mkdir()
    assert capture_archive_dir(tmp_path) == (tmp_path / "state" / "archive" / "raw_capture").resolve()
