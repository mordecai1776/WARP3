# WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_is_a_look_that_makes_concepts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_is_a_look_that_makes_concepts.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/lesson_look.py (LessonSet, WholeTag, Fired, LessonGrowth),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook), projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A lesson is a whole look by the Eye with its label on it: the label becomes the Eye's own concept the first
#    time, no flat part with a class list is made, the master keeps the look, a check row is looked at with no label
#    and makes no concept, an answer is a quiet look that makes nothing, and the Eye's growth round (its merging and
#    dropping) runs after the looks inside the turn.
#  User intention (Andrew, 2026-12-05 13:18-13:53): "The eye works of of fucking concepts not god dam classes and
#    the concepts should feed into bigger concepts"; "it should also have a system to find more base concepts of
#    things and all the funtions of mergeing and droping that it had before". BUILD_LOG 2697.
# ============================================================================
"""A lesson is a look that makes concepts."""
from __future__ import annotations


def _windows(word: str) -> list:
    """Intention: a few small text windows - the dehydrated form the door takes - about one thing."""
    return [f"{word} {n} {word}" for n in range(3)]


def test_a_label_becomes_the_eyes_own_concept_and_no_flat_part_is_made(tmp_path):
    """Intention: looked at with "<task>: <label>" on it, the label is a concept of the Eye after the look."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    with turn(30.0):
        said = book.look("lessons: words", _windows("river"), "water", ["water", "stone"])
    eye = book.warp.eye
    assert said["looked"] >= 1 and said["new_concepts"] >= 1, said
    assert eye.named("lessons: words: water") in eye.concepts.pairs
    assert "lessons: words" not in book.warp.parts
    assert len(book.warp.master_practice.inputs) == said["looked"]


def test_a_check_row_is_looked_at_with_no_label_on_it(tmp_path):
    """Intention: the master's every fifth kept row is a check row - looked at bare, so no concept is made from it."""
    from projects.behemoth_eye.eye.lesson_look import LessonSet, MasterTaught
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    with turn(30.0):
        while not MasterTaught(book.warp).check_next():
            LessonSet(book.warp).look("lessons: words", ["warm up"], "other", ["other"])
        said = LessonSet(book.warp).look("lessons: words", ["only the check"], "never", ["never"])
    assert said["check_rows"] == 1 and said["new_concepts"] == 0
    assert book.warp.eye.named("lessons: words: never") not in book.warp.eye.concepts.pairs


def test_an_answer_is_a_quiet_look_that_makes_nothing(tmp_path):
    """Intention: answering adds no concept and keeps nothing for the master."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    with turn(30.0):
        book.look("lessons: words", _windows("river"), "water", ["water", "stone"])
        pairs, kept = set(book.warp.eye.concepts.pairs), len(book.warp.master_practice.inputs)
        shares = book.answer("lessons: words", _windows("river"), ["water", "stone"])
    assert set(book.warp.eye.concepts.pairs) == pairs and len(book.warp.master_practice.inputs) == kept
    assert set(shares) <= {"water", "stone"}


def test_the_growth_round_runs_inside_the_turn_and_not_after_it(tmp_path):
    """Intention: merging and dropping run after the looks while the turn has time; an ended turn grows nothing."""
    from projects.behemoth_eye.eye.lesson_look import LessonGrowth
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    with turn(30.0):
        book.look("lessons: words", _windows("river"), "water", ["water"])
        assert isinstance(book.grow(), list)
    with turn(1e-9):
        import time
        time.sleep(0.01)
        assert LessonGrowth(book.warp.eye).round() == []


def test_the_whole_tag_covers_the_whole_data_side():
    """Intention: the label's tag is centred on the data and spans all of it."""
    import numpy as np
    from projects.behemoth_eye.eye.lesson_look import WholeTag

    class Taken:
        """Intention: a stand-in piece - only its data's shape is read."""
        data = np.zeros((1, 4, 6))
    name, side, center, span, strength, by = WholeTag.of("x: y", Taken())
    assert (name, side, center, span, strength, by) == ("x: y", "data", (1.5, 2.5), (4.0, 6.0), 1.0, "lesson")


def test_a_piece_that_is_several_things_is_looked_at_once_with_every_label_on_it(tmp_path):
    """Intention (BUILD_LOG 2707): an answer the models agreed carries several tags - one look, each a concept."""
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    warp = book.warp
    with turn(30.0):
        said = warp.look_many(warp.piece("hello, what time is it", WEB), ["greeting", "question"])
    assert said["labels"] == ["greeting", "question"] and sorted(said["new"]) == ["greeting", "question"]
    assert len(warp.master_practice.inputs) == 1


def test_the_turn_gives_the_first_item_always_and_the_rest_while_it_has_time():
    """Intention (BUILD_LOG 2707): a turn always teaches one; past its end it teaches no more."""
    import time
    from projects.behemoth_eye.eye.lesson_look import TurnLeft
    from projects.behemoth_eye.eye.turn_clock import turn
    with turn(60.0):
        assert list(TurnLeft.each([1, 2, 3])) == [1, 2, 3]
    with turn(1e-9):
        time.sleep(0.01)
        assert list(TurnLeft.each([1, 2, 3])) == [1]


def test_right_and_strength_are_read_by_quiet_looks(tmp_path):
    """Intention (BUILD_LOG 2707): measuring makes nothing and keeps nothing for the master."""
    from projects.behemoth_eye.eye.lesson_look import LessonSet
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path / "state", device="cpu")
    lessons = LessonSet(book.warp)
    with turn(30.0):
        lessons.look("lessons: words", ["river water river"], "water", ["water", "stone"])
        pairs, kept = set(book.warp.eye.concepts.pairs), len(book.warp.master_practice.inputs)
        share = lessons.right("lessons: words", [(["river water river"], "water")], ["water", "stone"])
        strength = lessons.strength("lessons: words: water", ["river water river"])
    assert share in (0.0, 1.0) and -1.0 <= strength <= 1.0
    assert lessons.right("lessons: words", [], ["water"]) is None
    assert set(book.warp.eye.concepts.pairs) == pairs and len(book.warp.master_practice.inputs) == kept
