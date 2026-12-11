# WARP3/projects/behemoth_eye/eye/tests/test_eye_files_keep_notes_and_headers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_eye_files_keep_notes_and_headers.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (header_problems, bare_parts).
#  Description:
#    The five Eye files that check_changed_source flagged on 2026-12-10
#    (BUILD_LOG 2849) keep their header and an intention note on every part.
#  User intention (Andrew, project standard): "Intention notes of what a part
#    of the code is meant to do and why it is there ... will be on every part
#    of the code ... Each file will also have a header."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.integrity.discipline import bare_parts, header_problems

ROOT = Path(__file__).resolve().parents[4]
FILES = [
    "projects/behemoth_eye/eye/growth/gaps.py",
    "projects/behemoth_eye/eye/growth/same_concept.py",
    "projects/behemoth_eye/eye/master_carry.py",
    "projects/behemoth_eye/eye/tests/test_checkpoint_save_and_graduation_and_depth_changes.py",
    "projects/behemoth_eye/eye/tests/test_four_way_rehearsal_delta_and_anytime_graduation.py",
]


# Intention: flagged eye files have headers and notes.
def test_flagged_eye_files_have_headers_and_notes():
    problems = []
    for rel in FILES:
        problems += header_problems(ROOT / rel, ROOT) + bare_parts(ROOT / rel, ROOT)
    assert problems == []
