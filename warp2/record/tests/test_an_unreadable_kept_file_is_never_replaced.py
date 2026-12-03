# WARP3/warp2/record/tests/test_an_unreadable_kept_file_is_never_replaced.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_an_unreadable_kept_file_is_never_replaced.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/kept_file.py; the sites that read kept files (true_image_lessons.WellPlace,
#              capability.components.ComponentBook, work/side/refine.RefineStep, work/side/concept_datasets).
#  Description:
#    Only a missing file is a fresh start. A kept file that exists and is not readable stops the step with the
#    reason and is left exactly as it was - never written over with a fresh default.
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind"; 23:36: look at the rest of the
#    program for the errors that were talked about.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.record.kept_file import UnreadableKept, read_kept, write_kept  # noqa: E402


def test_missing_is_fresh_and_garbage_stops(tmp_path):
    """Intention: no file: the fresh value; a torn file: UnreadableKept naming the file, and the file untouched."""
    file = tmp_path / "kept.json"
    assert read_kept(file, {"n": 0}) == {"n": 0}
    assert read_kept(file, lambda: {"n": 1}) == {"n": 1}
    file.write_text("{torn", encoding="utf-8")
    with pytest.raises(UnreadableKept, match="kept.json"):
        read_kept(file, {})
    assert file.read_text(encoding="utf-8") == "{torn"
    write_kept(file, {"n": 2})
    assert json.loads(file.read_text(encoding="utf-8")) == {"n": 2} and not (tmp_path / "kept.json.tmp").exists()


def test_the_true_image_well_stops_on_a_torn_progress_file(tmp_path):
    """Intention: WellPlace.read raises on a torn progress.json; a missing one is a fresh start."""
    from warp2.work.side.true_image_lessons import WellPlace
    file = tmp_path / "progress.json"
    assert WellPlace(file).read()["lessons"] == 0
    file.write_text("{torn", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        WellPlace(file).read()


def test_the_components_book_stops_on_a_torn_book(tmp_path):
    """Intention: a torn components.json is not read as an empty book (and so never saved as one)."""
    from warp2.capability.components import ComponentBook
    (tmp_path / "capability").mkdir()
    (tmp_path / "capability" / "components.json").write_text("{torn", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        ComponentBook(tmp_path).pending()


def test_the_refine_step_writes_the_first_wanted_only_when_there_is_no_file(tmp_path):
    """Intention: a torn wanted.json (a person's edits) is not replaced by the defaults."""
    from warp2.work.side.refine import RefineStep
    step = RefineStep.__new__(RefineStep)
    step.shared = SimpleNamespace(state=tmp_path)
    first = step.wanted()
    assert first and json.loads((tmp_path / "refine" / "wanted.json").read_text(encoding="utf-8")) == first
    (tmp_path / "refine" / "wanted.json").write_text("[torn", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        step.wanted()
    assert (tmp_path / "refine" / "wanted.json").read_text(encoding="utf-8") == "[torn"


def test_the_depth_progress_stops_on_a_torn_file(tmp_path):
    """Intention: hypersim progress.json torn: the step stops; nothing taught is forgotten."""
    from warp2.work.side.depth_lessons import DepthLessonsStep
    step = DepthLessonsStep.__new__(DepthLessonsStep)
    step.shared = SimpleNamespace(state=tmp_path)
    assert step._progress()["taught"] == 0
    file = step._progress_file(); file.parent.mkdir(parents=True, exist_ok=True); file.write_text("{torn", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        step._progress()
