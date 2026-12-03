# WARP3/projects/behemoth_eye/eye/tests/test_mixes_only_for_names_that_moved.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_mixes_only_for_names_that_moved.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/hierarchy/summary.py (mixes, looks_of); (stdlib) types.
#  Description:
#    When the relation sets move, only the names whose own count of looks
#    moved since their mix was worked out come due; the rest are carried
#    over. A name never worked out under a count is due. The write says
#    how many came due and how long its mixes took. Fails on the old code,
#    which put every name due whenever any set moved (BUILD_LOG 1720/1721:
#    about 3,555 names, most of a 37-minute save).
#  User intention (Andrew, 2026-11-08: "It says its still not running fix
#    it"): the main runner must not sit for hours in one step.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy.summary import looks_of, mixes  # noqa: E402


class _Counts:
    """Intention: a list that answers tolist(), as a tensor of counts does."""

    def __init__(self, values: list) -> None:
        """Intention: the counts in index order."""
        self.values = values

    def tolist(self) -> list:
        """Intention: the counts as a plain list."""
        return list(self.values)


class _Gram:
    """Intention: one set of sums: its names, where each sits, and each one's count of looks."""

    def __init__(self, counts: dict) -> None:
        """Intention: {name: looks}."""
        self.names = list(counts)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.single = {"n": _Counts([counts[n] for n in self.names])}


class _Clock:
    """Intention: time the test says."""

    def __init__(self, now: float) -> None:
        """Intention: the time it starts at."""
        self.now = now

    def __call__(self) -> float:
        """Intention: the time now."""
        return self.now


class _Book:
    """Intention: a book whose every mix costs one second and is recorded."""

    def __init__(self, train: dict, held: dict, sets: int, clock) -> None:
        """Intention: both sets of sums, how many sets it took in, and the clock."""
        self.train, self.held, self.sets, self.clock = _Gram(train), _Gram(held), sets, clock
        self.asked = []

    def mix(self, name: str) -> dict:
        """Intention: one second spent, and a mix of the name with itself."""
        self.asked.append(name)
        self.clock.now += 1.0
        return {"parts": {name: 1.0}, "held": 0.5}


def test_looks_of_adds_both_sets_of_sums():
    book = _Book({"a": 3.0, "b": 1.0}, {"a": 1.0}, 1, _Clock(0.0))
    assert looks_of(book) == {"a": 4.0, "b": 1.0}


def test_only_the_names_whose_looks_moved_come_due():
    clock = _Clock(1000.0)
    book = _Book({"a": 5.0, "b": 2.0, "c": 7.0}, {"a": 1.0}, 9, clock)
    before = {"mixes_sets": 8, "mixes": {n: {"parts": {}, "held": 0.1} for n in "abc"},
              "mixes_left": [], "mixes_ended": 900.0,
              "mixes_looks": {"a": 6.0, "b": 1.0, "c": 7.0}}
    found = mixes(book, before, clock)
    assert book.asked == ["b"]  # a (6) and c (7) did not move; b went 1 -> 2
    assert found["mixes_due"] == 1 and found["mixes_left"] == []
    assert found["mixes_looks"]["b"] == 2.0 and found["mixes_seconds"] == 1.0


def test_a_name_never_worked_out_under_a_count_is_due():
    clock = _Clock(1000.0)
    book = _Book({"a": 1.0, "b": 1.0}, {}, 2, clock)
    found = mixes(book, {"mixes_sets": 1, "mixes_ended": 990.0, "mixes_looks": {"a": 1.0}}, clock)
    assert book.asked == ["b"] and found["mixes_due"] == 1


def test_a_book_that_cannot_say_its_counts_puts_every_name_due():
    clock = _Clock(1000.0)
    book = _Book({"a": 1.0, "b": 1.0}, {}, 2, clock)
    book.held = object()
    found = mixes(book, {"mixes_sets": 1, "mixes_ended": 990.0, "mixes_looks": {"a": 1.0, "b": 1.0}}, clock)
    assert book.asked == ["a", "b"] and found["mixes_due"] == 2
