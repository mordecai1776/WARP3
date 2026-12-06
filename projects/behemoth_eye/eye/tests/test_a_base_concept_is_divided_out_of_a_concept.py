# WARP3/projects/behemoth_eye/eye/tests/test_a_base_concept_is_divided_out_of_a_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_base_concept_is_divided_out_of_a_concept.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/divide_out.py (PartScore, LessonRows, DivideOut),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook), projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A part of a concept is told from the concept itself by the lab's measure; a labelled look's rows are kept for
#    the turn and let go when the growth round takes them; every concept taught by a look is searched for a part,
#    and a part found is a hidden concept of the Eye linked under the concept.
#  User intention (Andrew, 2026-12-05 13:53): "it should also have a system to find more base concepts of things
#    and all the funtions of mergeing and droping that it had before"; (2026-11-27 18:12): "devide it out into a
#    hidden concept pair". BUILD_LOG 2697.
# ============================================================================
"""A base concept divided out of a concept."""
from __future__ import annotations

import torch


def test_a_part_is_pure_one_way_and_mixed_the_other():
    """Intention: where the node says no the concept is never there, where it says yes it sometimes is - a part."""
    from projects.behemoth_eye.eye.divide_out import PartScore
    is_it = torch.tensor([True, True, False, False, False, False])
    part = torch.tensor([True, True, True, True, False, False])
    assert PartScore.of(part, is_it) > 0.0


def test_the_concept_itself_and_a_node_that_says_one_thing_are_not_parts():
    """Intention: a node certain both ways is the concept (or its opposite); one that says the same of all is none."""
    from projects.behemoth_eye.eye.divide_out import PartScore
    is_it = torch.tensor([True, True, False, False])
    assert PartScore.of(is_it.clone(), is_it) == 0.0
    assert PartScore.of(~is_it, is_it) == 0.0
    assert PartScore.of(torch.ones(4, dtype=torch.bool), is_it) == 0.0


def test_a_turns_rows_are_kept_and_let_go_when_taken(tmp_path):
    """Intention: a labelled look keeps its rows under its lesson; the growth round takes them and the Eye holds
    none after."""
    from projects.behemoth_eye.eye.divide_out import LessonRows
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    with turn(120.0):
        book.look("lessons: words", ["river water river"], "water", ["water", "stone"])
        book.look("lessons: words", ["rock stone rock"], "stone", ["water", "stone"])
    held = getattr(book.warp.eye, LessonRows.ATTR)
    assert sorted(n for n, _r in held["lessons: words"]) == ["lessons: words: stone", "lessons: words: water"]
    assert all(r.dtype == torch.float16 and r.device.type == "cpu" for _n, r in held["lessons: words"])
    taken = LessonRows.take(book.warp.eye)
    assert "lessons: words" in taken and getattr(book.warp.eye, LessonRows.ATTR) == {}


def test_every_concept_taught_is_searched_and_a_part_found_is_linked_under_it(tmp_path):
    """Intention: the growth round's first step searches each concept the looks taught; a part found is a hidden
    concept of the Eye and one of the concept's parts."""
    from projects.behemoth_eye.eye.divide_out import DivideOut
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    eye = book.warp.eye
    with turn(240.0):
        for n in range(3):
            book.look("lessons: words", [f"river water {n} river"], "water", ["water", "stone"])
            book.look("lessons: words", [f"rock stone {n} rock"], "stone", ["water", "stone"])
        said = DivideOut(eye).run()
    assert sorted(one["concept"] for one in said) == ["lessons: words: stone", "lessons: words: water"]
    for one in said:
        if one["divided"]:
            assert one["divided"] in eye.concepts.pairs and eye.concepts.pairs[one["divided"]].kind == "hidden"
            assert one["divided"] in eye.prerequisites.of(one["concept"])
