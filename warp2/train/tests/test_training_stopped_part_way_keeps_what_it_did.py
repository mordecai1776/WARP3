# WARP2/warp2/train/tests/test_training_stopped_part_way_keeps_what_it_did.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_training_stopped_part_way_keeps_what_it_did.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/train/block_pairs.py (BlockPairs.teach), warp2/make/eye_lessons.py (teach).
#  Description:
#    Training that is stopped part way keeps what it had already done: the
#    Eye is asked to save (paced by its own cost) after every domain of block
#    teaching and every level of lessons, not once at the very end. A stand-in
#    Eye stops the turn on its second part; the first part must already have
#    been saved, and the lessons must not be marked read. Fails on the old
#    code, which saved only at the end.
#  User intention (Andrew, 2026-11-08 20:24): "Make sure when it stops training
#    that it keeps the training it had already done." (BUILD_LOG 1453)
# ============================================================================
from __future__ import annotations

import pytest


class Stopped(Exception):
    """Intention: the turn stopped part way, as a deadline or a reset stops it."""


class _Pair:
    """Intention: the master pair, which only learns."""

    def learn(self, inputs, labels) -> dict:
        """Intention: nothing to keep in a stand-in."""
        return {}

    def check(self) -> dict:
        """Intention: a held-back check that says nothing."""
        return {}


class _Eye:
    """Intention: an Eye that records what it learned and when it was saved, and stops on the part named `stop_at`."""

    def __init__(self, stop_at: str) -> None:
        """Intention: nothing learned or saved yet."""
        self.stop_at = stop_at
        self.learned = []
        self.saved_with = []

    def learn(self, task, inputs, labels, classes, kind, weights=None, everything=True) -> dict:
        """Intention: the part learns, unless it is the one the turn stops on."""
        if task == self.stop_at:
            raise Stopped(task)
        self.learned.append(task)
        return {}

    def save(self) -> list:
        """Intention: what had been learned when the save came."""
        self.saved_with.append(list(self.learned))
        return []

    def tasks(self) -> set:
        """Intention: the parts it holds."""
        return set(self.learned)

    def read(self, task, inputs) -> list:
        """Intention: a reading per input."""
        return [{} for _ in inputs]

    def pair(self, name, classes, kind) -> _Pair:
        """Intention: the master pair."""
        return _Pair()

    @staticmethod
    def everything_name(kind) -> str:
        """Intention: the master's name."""
        return "everything"


def test_block_teaching_keeps_each_domain_as_it_goes(tmp_path):
    from warp2.train.block_pairs import BlockPairs

    eye = _Eye("blocks: second")

    class Pairs(BlockPairs):
        """Intention: block teaching with the stand-in Eye."""

        @property
        def book(self):
            """Intention: the stand-in Eye."""
            return eye

    rows = {"first": ([[1.0]], ["right"], [1.0]), "second": ([[2.0]], ["wrong"], [1.0])}
    with pytest.raises(Stopped):
        Pairs(tmp_path, None).teach(rows)
    assert ["blocks: first"] in eye.saved_with


def test_lessons_keep_each_level_and_stay_unread_when_stopped(tmp_path, monkeypatch):
    from warp2.make import eye_lessons

    marked = []

    class Lessons:
        """Intention: two passed lessons at two levels, none read yet."""

        def __init__(self, state_dir) -> None:
            """Intention: the rows."""
            self.all = [{"passed": True, "library_id": "a", "eye_tags": [1.0], "level": "one", "score": 1.0},
                        {"passed": True, "library_id": "b", "eye_tags": [2.0], "level": "two", "score": 1.0}]

        def unread(self, reader) -> list:
            """Intention: the lessons for the learner; no stages for the judge."""
            return list(self.all) if reader == eye_lessons.LEARNER else []

        def rows(self) -> list:
            """Intention: every lesson."""
            return list(self.all)

        def read(self, reader, count) -> None:
            """Intention: what was marked read."""
            marked.append((reader, count))

    class Library:
        """Intention: each level's answers."""

        def __init__(self, state_dir) -> None:
            """Intention: nothing to open."""

        @staticmethod
        def ids(level) -> list:
            """Intention: the two answers."""
            return ["a", "b"]

    eye = _Eye(eye_lessons.part_name("two"))
    monkeypatch.setattr(eye_lessons, "Lessons", Lessons)
    monkeypatch.setattr(eye_lessons, "Library", Library)
    import projects.behemoth_eye.eye.warp_eye as warp_eye
    monkeypatch.setattr(warp_eye, "EyeBook", lambda state_dir: eye)
    with pytest.raises(Stopped):
        eye_lessons.teach(tmp_path)
    assert [eye_lessons.part_name("one")] in eye.saved_with
    assert (eye_lessons.LEARNER, 2) not in marked
