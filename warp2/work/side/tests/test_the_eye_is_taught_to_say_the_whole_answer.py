# WARP3/warp2/work/side/tests/test_the_eye_is_taught_to_say_the_whole_answer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_is_taught_to_say_the_whole_answer.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_from_models.py (links_of, say_on, one_turn, Progress).
#  Description:
#    A passed answer is taught to the Eye whole: its words in windows, in order, every word in one of them, each
#    window said after what was asked and the window before it. A turn that runs out of time stops between
#    windows, keeps where it stopped, and the next turn goes on from there before it takes a new answer; the
#    answer's grade is not taught a second time. A failed answer is never taught to be said.
#  User intention (Andrew, 2026-12-03 20:49): "train the eye parts to replace it"; (23:01) "Then correct it and
#    do not leave things like that form not on" - until now only how an answer opens was taught.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.work.side import eye_from_models


class _Piece:
    """Intention: a stand-in for what the door hands back - it only carries the text it was made from."""

    def __init__(self, text: str) -> None:
        self.text = text


class _Warp:
    """Intention: a stand-in Eye that keeps what it was asked to say after what."""

    def __init__(self) -> None:
        self.parts, self.said, self.saved = {}, [], 0

    def piece(self, text, kind):
        return _Piece(str(text))

    def learn_to_say(self, prompt, words, conveys=()):
        self.said.append((prompt.text, list(words)))
        return 1

    def save(self, force=False):
        self.saved += 1


class _Book:
    """Intention: a stand-in book that counts the grade lessons it is given."""

    def __init__(self) -> None:
        self.warp, self.lessons = _Warp(), []

    def read(self, part, given, measure=False):
        return []

    def learn(self, part, inputs, labels, classes, kind, everything=False):
        self.lessons.append((part, labels[0]))
        self.warp.parts[part] = True


def _answer(name: str, words: int, passed: bool = True) -> dict:
    """Intention: one graded answer of a known length."""
    return {"source": "outputs", "output": name, "kind": "build", "passed": passed, "model": "m",
            "instruction": "write the reader so it is exact", "response": " ".join(f"w{n}" for n in range(words))}


def test_the_whole_answer_is_links_in_order_and_every_word_is_in_one():
    """Intention: nothing of the answer is left out, and each link is said after the one before it."""
    answer = _answer("a", 30)
    links = eye_from_models.links_of(answer)
    assert [word for _prompt, words in links for word in words] == answer["response"].split()
    asked = eye_from_models.windows_of(answer["instruction"])[0]
    assert len(links) > 1 and links[0][0] == asked
    assert links[1][0] == asked + "\n" + " ".join(links[0][1])
    assert eye_from_models.links_of(_answer("f", 30, passed=False)) == []
    assert eye_from_models.links_of({"passed": True, "response": "  "}) == []


def test_a_turn_with_time_says_the_whole_answer_and_teaches_its_grade_once(tmp_path):
    """Intention: with the time for it, every link of every passed answer is taught; a failed one is graded only."""
    pytest.importorskip("torch")   # the grade lesson names the Eye's vector front, which needs it
    book = _Book()
    said = eye_from_models.one_turn(tmp_path, 0.0, book=book, examples=[_answer("a", 30), _answer("b", 30, False)])
    assert said["taught"] == 2 and said["links_said"] == len(eye_from_models.links_of(_answer("a", 30)))
    assert said["answers_still_being_said"] == 0 and len(book.lessons) == 2
    assert [w for _p, words in book.warp.said for w in words] == _answer("a", 30)["response"].split()
    again = eye_from_models.one_turn(tmp_path, 0.0, book=book, examples=[_answer("a", 30), _answer("b", 30, False)])
    assert again["taught"] == 0 and again["nothing_waiting"]


def test_an_answer_cut_short_goes_on_from_where_it_stopped_before_a_new_one_is_taken(tmp_path):
    """Intention: a turn stops between links, keeps its place, and the grade is not taught again."""
    pytest.importorskip("torch")   # the grade lesson names the Eye's vector front, which needs it
    book, answer = _Book(), _answer("a", 30)
    links = eye_from_models.links_of(answer)
    two = iter([True, False])
    reached = eye_from_models.say_on(book, links, 0, lambda: next(two))
    assert reached == 2 and len(book.warp.said) == 2
    progress = eye_from_models.Progress(tmp_path)
    progress.note(answer, None)
    progress.saying_at(answer["output"], reached, len(links))
    progress.keep()
    assert eye_from_models.Progress(tmp_path).saying() == {"a": 2}
    said = eye_from_models.one_turn(tmp_path, 0.0, book=book, examples=[answer, _answer("c", 4)])
    assert book.lessons == [("models: build", "passed")], "only the new answer's grade is taught"
    assert said["taught"] == 1 and said["answers_still_being_said"] == 0
    whole = answer["response"].split()
    assert [w for _p, words in book.warp.said for w in words][:len(whole)] == whole
    assert eye_from_models.Progress(tmp_path).saying() == {}
