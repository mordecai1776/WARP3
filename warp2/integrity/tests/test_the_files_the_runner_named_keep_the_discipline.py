# WARP3/warp2/integrity/tests/test_the_files_the_runner_named_keep_the_discipline.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/integrity/tests/test_the_files_the_runner_named_keep_the_discipline.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py.
#  Description:
#    check_changed_source (2026-12-04 07:06 and 09:02 UTC) named eleven parts
#    "breaking" (and the tree test two more): eleven functions with no intention note and two files with no
#    header. BUILD_LOG 2622 gave each its note and header; this keeps them.
#  User intention (Andrew, project standard):
#    "Intention notes of what a part of the code is meant to do and why it is
#    there ... will be on every part of the code ... Each file will also have
#    a header that will have all files that are using said file and what files
#    it uses."
# ============================================================================
"""Intention: the files the running machine named as breaking the discipline now keep it."""
from pathlib import Path

from warp2.integrity import discipline

ROOT = Path(__file__).resolve().parents[3]
NAMED = (
    "projects/behemoth_eye/eye/made_of/layer_tags.py",
    "projects/behemoth_eye/eye/made_of/layers.py",
    "projects/behemoth_eye/eye/made_of/tags.py",
    "projects/behemoth_eye/eye/made_of/web_tags.py",
    "warp2/models/patience.py",
    "projects/behemoth_eye/eye/made_of/tests/__init__.py",
    "warp2/room/tests/test_every_odd_job_look_has_its_reason.py",
    "warp2/corpus/parts.py",
    "warp2/store/small_kg/phase_clock.py",
)


def test_every_part_the_runner_named_has_its_intention_note():
    """Intention: no function or class in the named files is without its note."""
    bare = [problem for rel in NAMED for problem in discipline.bare_parts(ROOT / rel, ROOT)]
    assert bare == []


def test_every_file_the_runner_named_has_its_header():
    """Intention: each named file starts with its own pathway and has the five header fields."""
    wrong = [problem for rel in NAMED for problem in discipline.header_problems(ROOT / rel, ROOT)]
    assert wrong == []
