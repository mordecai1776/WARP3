# WARP3/projects/behemoth_eye/eye/tests/test_the_eye_files_keep_their_notes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eye_files_keep_their_notes.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (check); pathlib.
#  Description:
#    The Eye files the runner's changed-source check named on 2026-11-29
#    (BUILD_LOG 2419) keep the tree's rules: the pathway on the first line,
#    the five header fields, a note on every part, no error dropped without
#    a word. The rest of projects/behemoth_eye is not yet clean; these stay so.
#  User intention (Andrew, project standard): "Intention notes of what a part
#    of the code is meant to do and why it is there ... will be on every part
#    of the code ... Each file will also have a header".
# ============================================================================
from pathlib import Path

from warp2.integrity.discipline import check

ROOT = Path(__file__).resolve().parents[4]
FIXED = (
    "projects/behemoth_eye/eye/depth_painter.py",
    "projects/behemoth_eye/eye/eye.py",
    "projects/behemoth_eye/eye/heads/web.py",
    "projects/behemoth_eye/eye/hierarchy/carry.py",
    "projects/behemoth_eye/eye/keeping.py",
    "projects/behemoth_eye/eye/relations/web_edges.py",
    "projects/behemoth_eye/eye/tests/test_nested_saves_release_each_relation.py",
    "projects/behemoth_eye/eye/warp_eye.py",
    "projects/behemoth_eye/pairs/pop_net.py",
)


def test_the_eye_files_named_on_the_changed_source_check_keep_the_rules():
    found = check([ROOT / rel for rel in FIXED], ROOT)
    assert found == {}, found
