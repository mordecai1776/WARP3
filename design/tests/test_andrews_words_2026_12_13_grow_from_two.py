# WARP3/design/tests/test_andrews_words_2026_12_13_grow_from_two.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_12_13_grow_from_two.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md; projects/behemoth_eye/eye/eye.py (Eye.see);
#              projects/behemoth_eye/eye/lesson_look.py (WholeTag - a lesson's label on a piece);
#              projects/behemoth_eye/eye/fed.py (given_with, Fed.askable through the Eye's concept cycle);
#              projects/behemoth_eye/eye/tree_bottom.py (is_bottom); projects/behemoth_eye/eye/tree_shape.py
#              (tree_shape); projects/behemoth_eye/eye/warp_eye.py (WEB).
#  Description:
#    His words on a tree growing from two looks are in his design, and the Eye does it (BUILD_LOG 2938): after
#    two looks at one piece with a lesson's label on it, the label is not a tree's bottom, it rests on what was
#    on the piece, the trees count it as fed, and it is asked on that piece with no label on it.
#  User intention (Andrew, 2026-12-13 23:48, to "No tree could grow from 28 looks taught that way"): "AND IT
#    COULD GROW FROM TWO"
# ============================================================================
"""A lesson's label grows a tree from two looks."""
from __future__ import annotations

from pathlib import Path

from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.fed import given_with
from projects.behemoth_eye.eye.lesson_look import WholeTag
from projects.behemoth_eye.eye.tree_bottom import is_bottom
from projects.behemoth_eye.eye.tree_shape import tree_shape
from projects.behemoth_eye.eye.warp_eye import WEB

ROOT = Path(__file__).resolve().parents[2]
LOOKS = 2  # fault: ok Andrew's own number - "AND IT COULD GROW FROM TWO"


def test_his_words_are_written_in_his_design():
    """Intention: his exact words are in ANDREW_DESIGN.md, with the time he said them."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "AND IT COULD GROW FROM TWO" in text and "(23:48" in text


def test_a_lessons_label_has_a_tree_after_two_looks():
    """Intention: two looks at one labelled piece, then the piece with no label - the label is asked there
    because what it rests on is there."""
    eye = Eye(slots=2, device="cpu")

    def piece(tokens):
        """Intention: a web piece with these tokens on it."""
        data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
        return eye.heads.take(WEB, data, meta)

    for _ in range(LOOKS):
        taken = piece(["ear", "tail"])
        eye.see(taken, person_tags=[WholeTag.of("cat", taken)])
    assert not is_bottom(eye.concepts.pairs["cat"]) and is_bottom(eye.concepts.pairs["ear"])
    assert set(eye.concept_dependencies.under("cat")) & {"ear", "tail"}
    assert tree_shape(eye)["above_tokens_fed"] >= 1
    assert "cat" in eye.concept_cycle.fed.askable(given_with(eye.token_layer(piece(["ear", "tail"]))[0]))
