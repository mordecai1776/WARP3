# WARP3/projects/behemoth_eye/eye/tests/test_prerequisites_every_part_noted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_prerequisites_every_part_noted.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (bare_parts).
#  Description:
#    BUILD_LOG 2939. check_changed_source named PrerequisiteBook.tree.walk as
#    a part with no intention note (2026-12-14 09:18Z). Every part of
#    prerequisites.py carries its note.
#  User intention (Andrew, project standard): "Intention notes of what a part
#    of the code is meant to do and why it is there ... will be on every part
#    of the code."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.integrity.discipline import bare_parts

ROOT = Path(__file__).resolve().parents[4]


def test_every_part_of_the_prerequisite_book_has_a_note():
    """Intention: the walk inside tree, and every other part, says why it is there."""
    path = ROOT / "projects" / "behemoth_eye" / "eye" / "prerequisites.py"
    assert bare_parts(path, ROOT) == []
