# WARP3/warp2/tags/media/tests/test_moved_pictures_are_still_found.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_moved_pictures_are_still_found.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/pictures.py (SentNames, in_this_state), warp2/ask/visual.py (VisualLearning._load).
#  Description:
#    After the warp's state folder moved (WARP2 -> WARP3): a list of names sent to deep storage, written under the
#    old whole path, is still found for the same folder in the new state; a path named under the old state folder is
#    named under the new one; the visual ledger's references are read under the new names.
#  User intention (Andrew, 2026-11-23): "so you left out shit".
# ============================================================================
from __future__ import annotations

import json

from warp2.tags.media.pictures import SentNames, in_this_state


def test_a_list_written_under_the_old_path_is_found_in_the_new_state(tmp_path):
    state = tmp_path / "WARP3" / "state"
    sent = state / "store" / "media_small" / "sent"
    sent.mkdir(parents=True)
    old_folder = r"C:\APEX\WARP2\state\visual_learning\needs\x"
    (sent / "0123456789abcdef0123.json").write_text(json.dumps({"folder": old_folder, "names": ["a.png"]}),
                                                     encoding="utf-8")
    names = SentNames(state / "store" / "media_small")
    folder = state / "visual_learning" / "needs" / "x"
    assert names.has(folder / "a.png") and not names.has(folder / "b.png")
    names.add(folder / "b.png")
    assert names.has(folder / "b.png") and names.has(folder / "a.png")


def test_a_path_under_the_old_state_is_named_under_this_one(tmp_path):
    state = tmp_path / "WARP3" / "state"
    assert in_this_state(r"C:\APEX\WARP2\state\visual_learning\references\r.jpg", state) == \
        str(state / "visual_learning" / "references" / "r.jpg")
    mine = str(state / "images" / "p.png")
    assert in_this_state(mine, state) == mine
    assert in_this_state(r"D:\photos\q.jpg", state) == r"D:\photos\q.jpg"


def test_the_visual_ledger_reads_its_references_under_this_state(tmp_path):
    from warp2.ask.visual import VisualLearning
    root = tmp_path / "WARP3"
    (root / "state" / "visual_learning").mkdir(parents=True)
    (root / "state" / "visual_learning" / "learning.json").write_text(json.dumps(
        {"references": {"r1": {"path": r"C:\APEX\WARP2\state\visual_learning\references\r.jpg"}},
         "attempts": {}, "subjects": {}, "last_practice": 0}), encoding="utf-8")
    data = VisualLearning(root, root / "state")._load()
    assert data["references"]["r1"]["path"] == str(root / "state" / "visual_learning" / "references" / "r.jpg")
