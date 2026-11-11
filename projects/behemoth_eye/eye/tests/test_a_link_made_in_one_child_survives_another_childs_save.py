# WARP2/projects/behemoth_eye/eye/tests/test_a_link_made_in_one_child_survives_another_childs_save.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_link_made_in_one_child_survives_another_childs_save.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/prerequisites.py (PrerequisiteBook.merged), eye/warp_eye.py (WarpEye._prerequisites_to_save).
#  Description:
#    Several children have the Eye open at once (a lesson, a true-image try, the parts search). A link the parts
#    search made and saved is not wiped by a child that opened the Eye earlier and saves later: a save merges the
#    book with the file - every link on disk stays unless this process unlinked it. Measured 2026-11-07: sphere's
#    eight part links made 21:13 UTC were gone from prerequisites.json by 03:45 (the file held {}).
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind"; 19:07: the parts tree.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_a_save_keeps_the_links_on_disk_unless_this_process_unlinked_them():
    """Intention: the stale book has no coat; on disk coat has collar; after merging coat is there. A whole this
    book unlinked is not brought back from disk."""
    from projects.behemoth_eye.eye.prerequisites import PrerequisiteBook
    stale = PrerequisiteBook()
    stale.link("dress", ["hem"])
    stale.link("hat", ["brim"])
    stale.unlink("hat")
    merged = stale.merged({"coat": ["collar", "sleeves"], "dress": ["hem", "waist"], "hat": ["brim"]}).kept()
    assert merged == {"dress": ["hem", "waist"], "coat": ["collar", "sleeves"]}


def test_the_eye_saves_the_merged_book(tmp_path):
    """Intention: what WarpEye writes for prerequisites.json is the merge of its book and the file."""
    from projects.behemoth_eye.eye.prerequisites import PrerequisiteBook
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    (tmp_path / "prerequisites.json").write_text(json.dumps({"coat": ["collar"]}), encoding="utf-8")
    we = WarpEye.__new__(WarpEye)
    we.home = tmp_path
    we.eye = SimpleNamespace(prerequisites=PrerequisiteBook().restore({"dress": ["hem"]}))
    assert we._prerequisites_to_save() == {"dress": ["hem"], "coat": ["collar"]}
