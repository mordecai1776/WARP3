# WARP3/projects/behemoth_eye/eye/tests/test_a_label_a_lesson_gave_is_not_the_bottom_of_a_tree.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_label_a_lesson_gave_is_not_the_bottom_of_a_tree.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/tree_bottom.py (is_bottom, given_label, LESSON); eye/fed.py (Fed, given_with);
#              eye/dependencies.py (Dependencies); eye/tree_shape.py (tree_shape); eye/lesson_look.py (WholeTag);
#              the Eye and its web head (two real looks, end to end).
#  Description:
#    A label a lesson put on a piece is above the tokens (BUILD_LOG 2938). Checked: who is a bottom and who is
#    not, by who gave the pair; a lesson's label is asked until its first link, then only where what feeds it
#    is, while a token's own pair is still asked by its own token only; and on a real Eye, after TWO looks at a
#    piece with its label on it, the label rests on that piece's tokens, is counted above the tokens as fed, is
#    asked on the same piece with no label on it, and is not asked on a piece that has none of what feeds it.
#  User intention (Andrew): "every concept is bore out of smaller and smaller concepts"; 2026-12-05 13:18: "EVERY
#    PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO BASIC CONCEPTS"; 2026-12-13 23:48: "AND IT COULD GROW
#    FROM TWO".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.fed import Fed, given_with  # noqa: E402
from behemoth_eye.eye.lesson_look import WholeTag  # noqa: E402
from behemoth_eye.eye.tree_bottom import LESSON, given_label, is_bottom  # noqa: E402
from behemoth_eye.eye.tree_shape import tree_shape  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402

LOOKS = 2  # fault: ok Andrew's own number - "AND IT COULD GROW FROM TWO"


def _pair(kind: str, by: str = "", holds=()) -> SimpleNamespace:
    """Intention: just what the trees read of a pair - its kind, who gave it, and the tokens it holds."""
    return SimpleNamespace(kind=kind, defined_by=by, holds={t: 0 for t in holds})


def test_who_is_the_bottom_of_a_tree_goes_by_who_gave_the_pair():
    """Intention: a token's pair is a bottom whoever made the data; a label a lesson, a subject tag or a person's
    confirmed word gave is not, and neither is a hidden or a defined concept, nor no pair at all."""
    assert WholeTag.BY == LESSON
    for by in ("the WARP", "the Eye: a token it keeps seeing", "the data", ""):
        assert is_bottom(_pair("synthetic", by)) and not given_label(_pair("synthetic", by))
    for by in (LESSON, "subject", "a person's confirmed reference",
               "a person's confirmed reference, again: the master used it"):
        assert given_label(_pair("synthetic", by)) and not is_bottom(_pair("synthetic", by))
    assert not is_bottom(_pair("hidden")) and not is_bottom(_pair("concept")) and not is_bottom(None)


def test_a_lessons_label_waits_for_what_feeds_it_and_a_tokens_pair_still_does_not():
    """Intention: with nothing under it yet the label is asked on any piece; once it rests on a token it is asked
    where that token is and nowhere else. A link into a token's own pair still asks nothing."""
    deps = Dependencies()
    book = SimpleNamespace(pairs={"t1": _pair("synthetic", "the WARP"), "t8": _pair("synthetic", "the WARP"),
                                  "t9": _pair("synthetic", "the WARP"), "cat": _pair("synthetic", LESSON)})
    fed = Fed(book, deps)
    assert "cat" in fed.askable({"t8"}) and fed.above == ["cat"]
    deps.saw("cat", {"t1": 1.0})
    deps.saw("t9", {"t1": 1.0})
    assert fed.askable({"t1"}) == ["t1", "cat"]
    assert fed.askable({"t8"}) == ["t8"]


def test_after_two_looks_a_label_rests_on_its_piece_and_is_asked_where_that_is():
    """Intention: two looks at one piece with the label on it are enough for the label to have a tree - it rests
    on the piece's tokens, it is counted above the tokens as fed, it is asked on the piece with no label on it,
    and it is not asked on a piece with none of what feeds it."""
    eye = Eye(slots=2, device="cpu")

    def piece(tokens):
        """Intention: a web piece with these tokens on it."""
        data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
        return eye.heads.take(WEB, data, meta)

    for _ in range(LOOKS):
        taken = piece(["ear", "tail"])
        eye.see(taken, person_tags=[WholeTag.of("cat", taken)])
    eye.see(piece(["gear"]))
    cat = eye.concepts.pairs["cat"]
    assert cat.kind == "synthetic" and cat.defined_by == LESSON and not is_bottom(cat)
    assert is_bottom(eye.concepts.pairs["ear"]) and is_bottom(eye.concepts.pairs["gear"])
    under = set(eye.concept_dependencies.under("cat"))
    assert under & {"ear", "tail"}, under
    shape = tree_shape(eye)
    assert shape["above_tokens"] >= 1 and shape["above_tokens_fed"] >= 1, shape
    fed = eye.concept_cycle.fed
    assert "cat" in fed.askable(given_with(eye.token_layer(piece(["ear", "tail"]))[0]))
    assert "cat" not in fed.askable(given_with(eye.token_layer(piece(["gear"]))[0]))
