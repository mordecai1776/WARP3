# WARP3/projects/game_builder/tests/test_a_found_copy_says_why_it_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/tests/test_a_found_copy_says_why_it_is_kept.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/game_builder/fetch_copy.py (FoundFolder), warp2/builders/notes.py (missing_in).
#  Description:
#    A game copy the warp finds is kept with a header in Andrew's form - where it came from, its licence, why it is
#    kept - and the copy's own text after it, unchanged. The notes check reads that header, and does not ask for
#    notes inside the other author's own functions. On the old code the copy was written bare and the check
#    failed on every new copy (found 2026-12-07: found/pong.py, BUILD_LOG 2758).
#  User intention (Andrew, 2026-12-04 22:32): "We need to make sure every part on GitHub has a not for reason and
#    the code is commented."
# ============================================================================
"""A found game copy is kept with a header saying why, and its own text unchanged."""
from __future__ import annotations

from projects.game_builder.fetch_copy import FoundFolder
from warp2.builders import notes

COPY = '''import pygame


def run():
    return 1
'''
FOUND = {"text": COPY, "repo": "https://example.org/r", "licence": "MIT", "author": "someone", "url": "u",
         "file": "main.py"}


def test_a_found_copy_is_kept_with_his_header_and_its_own_text(tmp_path):
    """Intention: the kept copy has every header field and ends with the found text, unchanged."""
    path = FoundFolder(tmp_path / "projects" / "game_builder" / "found").keep("pong", FOUND)
    text = path.read_text(encoding="utf-8")
    assert notes.header_gaps(text.splitlines()) == []
    assert text.endswith(COPY)
    assert "MIT" in text and "https://example.org/r" in text


def test_the_notes_check_finds_nothing_missing_in_a_kept_copy(tmp_path):
    """Intention: a kept copy passes the notes check - its header is there, its author's functions are its own."""
    path = FoundFolder(tmp_path / "projects" / "game_builder" / "found").keep("pong", FOUND)
    assert notes.missing_in(path) == []


def test_our_own_files_still_need_their_part_notes(tmp_path):
    """Intention: the same functions in a file of our own still count as missing their notes."""
    path = tmp_path / "projects" / "game_builder" / "ours.py"
    path.parent.mkdir(parents=True)
    path.write_text(FoundFolder.headed("ours", FOUND) + COPY, encoding="utf-8")
    assert [kind for kind, _line, _what in notes.missing_in(path)] == ["part"]
