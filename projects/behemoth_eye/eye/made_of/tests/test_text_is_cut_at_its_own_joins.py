# WARP3/projects/behemoth_eye/eye/made_of/tests/test_text_is_cut_at_its_own_joins.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_text_is_cut_at_its_own_joins.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/made_of/words.py.
#  Description:
#    Text is cut into lines, sentences and words, never through a word; every piece is where it says it is in
#    the whole text; a level that makes nothing smaller is left out; a full stop inside a number does not end a
#    sentence; and bottom-up gives the words first and the whole text last.
#  User intention (Andrew, 2026-12-03 16:30): "get that system set up for every modality".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import words  # noqa: E402

TEXT = "The eye reads. It cost 3.5 seconds!\nA second line"


def test_lines_then_sentences_then_words_each_where_it_says_it_is():
    made = words.levels(TEXT)
    assert [level[0].kind for level in made] == ["text", "line", "sentence", "word"]
    assert [piece.text for piece in made[1]] == ["The eye reads. It cost 3.5 seconds!", "A second line"]
    assert [piece.text for piece in made[2]] == ["The eye reads.", "It cost 3.5 seconds!", "A second line"]
    assert [piece.text for piece in made[3]][:4] == ["The", "eye", "reads.", "It"]
    for level in made:
        for piece in level:
            assert TEXT[piece.where[0]:piece.where[1]] == piece.text


def test_a_level_that_makes_nothing_smaller_is_left_out():
    assert [level[0].kind for level in words.levels("one two")] == ["text", "word"]
    assert [level[0].kind for level in words.levels("word")] == ["text"]
    assert [[piece.text for piece in level] for level in words.levels("")] == [[""]]


def test_bottom_up_gives_the_words_first_and_the_whole_text_last():
    order = words.smallest_first(TEXT)
    assert order[0].kind == "word" and order[0].name() == "word at 0:3"
    assert order[-1].kind == "text" and order[-1].text == TEXT
