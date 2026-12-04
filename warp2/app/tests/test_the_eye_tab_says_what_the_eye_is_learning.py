# WARP3/warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/app/parts/eye_learning_reads.py (rows - no Qt); warp2/app/lean/parts.py (PARTS).
#  Description:
#    The Eye tab's first lines are read from the Eye's own small files: pieces through the door as tags and as
#    arrays, parts taught and set aside, sound lessons with their held-apart score, the web-tag book's weight. A
#    file that is not there gives no line. And the side menu has the everyday pages at the top and the machinery
#    at the bottom, with every page still there.
#  User intention (Andrew, 2026-12-03 19:38): "clean it up and just have what a person would want to see on each tab".
# ============================================================================
from __future__ import annotations

import json

from warp2.app.parts import eye_learning_reads


def test_nothing_kept_gives_no_lines(tmp_path):
    """Intention: nothing is shown that has not happened."""
    assert eye_learning_reads.rows(tmp_path) == []


def test_the_lines_are_read_from_the_eyes_own_files(tmp_path):
    """Intention: the door's count, the parts, the lessons and the book, each in a plain line."""
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    (home / "door.json").write_text(json.dumps({"dehydrated": {"web": 1200}, "not_dehydrated": {"picture": 3}}))
    (home / "parts.json").write_text(json.dumps({"a": {}, "b": {}, "pictures": {}}))
    (home / "set_aside_parts.json").write_text(json.dumps({"parts": {"pictures": {"why": "arrays"}}}))
    (home / "array_web_tags.json").write_text("x" * 2_500_000)
    sounds = tmp_path / "sound_learning" / "esc50"
    sounds.mkdir(parents=True)
    (sounds / "progress_web_tags.json").write_text(json.dumps(
        {"taught": 7, "held_answers": {"a.wav": True, "b.wav": False, "c.wav": True}}))
    said = dict(eye_learning_reads.rows(tmp_path))
    assert said["Given to the Eye as tags"] == "1,200 pieces"
    assert said["Given to the Eye as arrays"] == "3 (picture 3)"
    assert said["Parts being taught"] == "2" and said["Parts set aside (taught on arrays)"] == "1"
    assert said["Sound lessons as web tags"] == "7 clips taught · 2 of 3 held-apart clips right"
    assert said["Web-tag book for sound and video"] == "2.5 MB"
    assert "Video lessons as web tags" not in said


def test_no_arrays_through_the_door_reads_as_none(tmp_path):
    """Intention: the line a person hopes to see."""
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    (home / "door.json").write_text(json.dumps({"dehydrated": {"web": 11}, "not_dehydrated": {}}))
    assert dict(eye_learning_reads.rows(tmp_path))["Given to the Eye as arrays"] == "none"


def test_the_everyday_pages_are_at_the_top_and_the_machinery_at_the_bottom():
    """Intention: every page is still in the menu; what a person looks at daily comes first."""
    from warp2.app.lean.parts import PARTS
    keys = [part[0] for part in PARTS]
    assert len(keys) == len(set(keys)) == 17   # fault: ok the pages the window has; one more page makes this say so
    assert keys[:4] == ["home", "improving", "chat", "eye_tree"]
    bottom = [part[0] for part in PARTS if part[4]]
    assert bottom == ["make", "webs", "connections", "structure", "system"]
    assert dict((part[0], part[1]) for part in PARTS)["eye_tree"] == "The Eye"
