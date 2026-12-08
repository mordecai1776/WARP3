# WARP3/warp2/store/small_kg/tests/test_the_kg_file_has_every_note.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_the_kg_file_has_every_note.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (bare_parts), warp2/store/small_kg/kg.py.
#  Description:
#    The change check (check_changed_source) found _PartClock.__init__ in kg.py with no intention note after
#    BUILD_LOG 2788. This keeps every part of kg.py noted. BUILD_LOG 2789.
#  User intention (Andrew): an intention note on every part.
# ============================================================================
"""Intention: the change check (check_changed_source) found _PartClock.__init__ in kg.py with no intention note
after 2788. This keeps the whole kg.py file to Andrew's rule: an intention note on every part."""
from pathlib import Path

from warp2.integrity.discipline import bare_parts

ROOT = Path(__file__).resolve().parents[4]


def test_every_part_of_kg_py_has_an_intention_note():
    """Intention: no function or class in warp2/store/small_kg/kg.py is left without its note."""
    assert bare_parts(ROOT / "warp2" / "store" / "small_kg" / "kg.py", ROOT) == []
