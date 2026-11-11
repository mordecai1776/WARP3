# WARP2/projects/behemoth_eye/eye/tests/test_mixes_are_worked_out_a_few_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_mixes_are_worked_out_a_few_at_a_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/hierarchy/summary.py (mixes).
#  Description:
#    The hierarchy summary works out mixes a few at a time: no longer than
#    the time since the last write's mixes ended, at least one name, oldest
#    first, every name coming round, and carried over while the relations
#    have not moved. Fails on the old code, which worked out every name in
#    one write (hours inside the Eye's save, 2026-11-08).
#  User intention (Andrew, 2026-11-08 19:49: "How is it doing now", after
#    "It says its still not running fix it"): the main runner must not sit
#    for hours in one step (BUILD_LOG 1451).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy.summary import mixes  # noqa: E402


class _Names:
    """Intention: the relations' names, as the book's train side holds them."""

    def __init__(self, names: list) -> None:
        """Intention: the names in order."""
        self.names = names


class _Book:
    """Intention: a book whose every mix costs one second of the test's clock, and which says which names it worked out."""

    def __init__(self, names: list, sets: int, clock) -> None:
        """Intention: the names, how many sets of looks it has taken in, and the clock each mix moves on."""
        self.train = _Names(names)
        self.sets = sets
        self.clock = clock
        self.asked = []

    def mix(self, name: str) -> dict:
        """Intention: one second spent, and a mix of the name with itself at weight 1."""
        self.asked.append(name)
        self.clock.now += 1.0
        return {"parts": {name: 1.0}, "held": 0.5}


class _Clock:
    """Intention: time the test says."""

    def __init__(self, now: float) -> None:
        """Intention: the time it starts at."""
        self.now = now

    def __call__(self) -> float:
        """Intention: the time now."""
        return self.now


def test_the_first_write_works_out_one_name_and_the_rest_wait():
    clock = _Clock(1000.0)
    book = _Book(["a", "b", "c", "d"], 1, clock)
    found = mixes(book, {}, clock)
    assert book.asked == ["a"]
    assert found["mixes_left"] == ["b", "c", "d"] and set(found["mixes"]) == {"a"}


def test_a_write_takes_no_longer_than_the_time_since_the_last():
    clock = _Clock(1000.0)
    book = _Book(["a", "b", "c", "d", "e"], 1, clock)
    before = {"sets": 1, "mixes_sets": 1, "mixes": {"a": {"parts": {}, "held": 0.1}},
              "mixes_left": ["b", "c", "d", "e"], "mixes_ended": 998.0}
    found = mixes(book, before, clock)
    assert book.asked == ["b", "c"]  # two seconds since the last: two mixes of one second
    assert found["mixes_left"] == ["d", "e"] and found["mixes_ended"] == 1002.0


def test_moved_relations_keep_the_waiting_names_first():
    clock = _Clock(1000.0)
    book = _Book(["a", "b", "c"], 2, clock)
    before = {"sets": 1, "mixes_sets": 1, "mixes": {"a": {"parts": {}, "held": 0.1}},
              "mixes_left": ["b", "c"], "mixes_ended": 999.0}
    found = mixes(book, before, clock)
    assert book.asked == ["b"]
    assert found["mixes_left"] == ["c", "a"]  # a was worked out under the old relations: due again, last


def test_unchanged_relations_with_nothing_waiting_are_carried_over():
    clock = _Clock(1000.0)
    book = _Book(["a"], 3, clock)
    before = {"sets": 3, "mixes_sets": 3, "mixes": {"a": {"parts": {"a": 1.0}, "held": 0.5}},
              "mixes_left": [], "mixes_ended": 900.0}
    found = mixes(book, before, clock)
    assert book.asked == [] and found["mixes"] == before["mixes"]


def test_a_summary_written_before_this_change_still_reads():
    clock = _Clock(1000.0)
    book = _Book(["a", "b"], 4, clock)
    found = mixes(book, {"sets": 4, "mixes": {"a": {"parts": {}, "held": 0.2}}}, clock)
    assert book.asked == [] and set(found["mixes"]) == {"a"}
    found = mixes(book, {"sets": 3, "mixes": {"gone": {"parts": {}, "held": 0.2}}}, clock)
    assert book.asked == ["a"] and "gone" not in found["mixes"] and found["mixes_left"] == ["b"]
