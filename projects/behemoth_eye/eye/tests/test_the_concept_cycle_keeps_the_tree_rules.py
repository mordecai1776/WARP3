# WARP3/projects/behemoth_eye/eye/tests/test_the_concept_cycle_keeps_the_tree_rules.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_concept_cycle_keeps_the_tree_rules.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (bare_parts), warp2/integrity/silence.py (silent_handlers).
#  Description:
#    The changed-source check at the 2026-12-04 22:32 start named
#    eye/concept_cycle.py as breaking: ConceptCycle.run._tag_read_pace had no
#    intention note, and the catch around the capture's noting dropped an
#    error without a word. This keeps both from coming back.
#  User intention (Andrew, project standard): "Intention notes of what a part
#    of the code is meant to do and why it is there ... will be on every part
#    of the code."; defect rule 7: no silent degradation.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.integrity.discipline import bare_parts
from warp2.integrity.silence import silent_handlers

ROOT = Path(__file__).resolve().parents[4]
CYCLE = ROOT / "projects" / "behemoth_eye" / "eye" / "concept_cycle.py"


def test_every_part_of_the_concept_cycle_has_a_note():
    assert bare_parts(CYCLE, ROOT) == []


def test_the_concept_cycle_drops_no_error_without_a_word():
    assert silent_handlers(CYCLE, ROOT) == []
