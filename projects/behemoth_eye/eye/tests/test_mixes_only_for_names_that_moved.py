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

from behemoth_eye.eye.hierarchy.summary import drift_of, looks_of, mixes, own_looks_of  # noqa: E402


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


# Intention: looks of adds both sets of sums.
def test_looks_of_adds_both_sets_of_sums():
    book = _Book({"a": 3.0, "b": 1.0}, {"a": 1.0}, 1, _Clock(0.0))
    assert looks_of(book) == {"a": 4.0, "b": 1.0}


# Intention: only the names whose looks moved come due.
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


# Intention: a name never worked out under a count is due.
def test_a_name_never_worked_out_under_a_count_is_due():
    clock = _Clock(1000.0)
    book = _Book({"a": 1.0, "b": 1.0}, {}, 2, clock)
    found = mixes(book, {"mixes_sets": 1, "mixes_ended": 990.0, "mixes_looks": {"a": 1.0}}, clock)
    assert book.asked == ["b"] and found["mixes_due"] == 1


# Intention: a book that cannot say its counts puts every name due.
def test_a_book_that_cannot_say_its_counts_puts_every_name_due():
    clock = _Clock(1000.0)
    book = _Book({"a": 1.0, "b": 1.0}, {}, 2, clock)
    book.held = object()
    found = mixes(book, {"mixes_sets": 1, "mixes_ended": 990.0, "mixes_looks": {"a": 1.0, "b": 1.0}}, clock)
    assert book.asked == ["a", "b"] and found["mixes_due"] == 2


class _OwnBook(_Book):
    """Intention: a book that also keeps the models' own answers apart (book.own), as relations/book.py does."""

    def __init__(self, train: dict, held: dict, own: dict, sets: int, clock) -> None:
        """Intention: both sets of sums, the own answers' sums, how many sets, and the clock."""
        super().__init__(train, held, sets, clock)
        self.own = _Gram(own)


# Intention: own looks of reads the own answers only.
def test_own_looks_of_reads_the_own_answers_only():
    book = _OwnBook({"a": 9.0}, {"a": 1.0}, {"a": 2.0}, 1, _Clock(0.0))
    assert own_looks_of(book) == {"a": 2.0} and own_looks_of(_Book({"a": 1.0}, {}, 1, _Clock(0.0))) is None


def test_activation_looks_alone_do_not_put_a_name_due_and_its_drift_is_shown():
    # BUILD_LOG 2736/2738: the activation layer adds a look to every name each cycle, so every train+held count
    # moves; the old code put all of a, b, c due. Only b's OWN answers moved.
    clock = _Clock(1000.0)
    book = _OwnBook({"a": 7.0, "b": 7.0, "c": 7.0}, {"a": 1.0, "b": 1.0, "c": 1.0},
                    {"a": 2.0, "b": 3.0, "c": 2.0}, 9, clock)
    before = {"mixes_sets": 8, "mixes": {n: {"parts": {}, "held": 0.1} for n in "abc"},
              "mixes_left": [], "mixes_ended": 999.5,
              "mixes_looks": {"a": 6.0, "b": 6.0, "c": 4.0},
              "mixes_own_looks": {"a": 2.0, "b": 2.0, "c": 2.0}}
    found = mixes(book, before, clock)
    assert found["mixes_due"] == 1 and book.asked[0] == "b"
    # b took 1 s; that buys the hottest drifted mix one turn: c (4 of 8 looks new) before a (2 of 8).
    assert book.asked == ["b", "c"] and found["mixes_drift_worked"] == 1
    assert found["mixes"]["b"]["drift"] == 0.0 and found["mixes"]["c"]["drift"] == 0.0
    assert found["mixes"]["a"]["drift"] == drift_of(6.0, 8.0) == 0.25
    assert found["mixes_own_looks"] == {"a": 2.0, "b": 3.0, "c": 2.0}
    assert before["mixes"]["a"] == {"parts": {}, "held": 0.1}  # the prior write's mixes are not changed in place


# Intention: a name never worked out under an own count is due.
def test_a_name_never_worked_out_under_an_own_count_is_due():
    clock = _Clock(1000.0)
    book = _OwnBook({"a": 2.0, "b": 2.0}, {}, {"a": 1.0, "b": 1.0}, 2, clock)
    found = mixes(book, {"mixes_sets": 1, "mixes_ended": 990.0, "mixes_looks": {"a": 2.0, "b": 2.0},
                         "mixes_own_looks": {"a": 1.0}}, clock)
    assert book.asked == ["b"] and found["mixes_due"] == 1


# Intention: the own counts are carried to the next write.
def test_the_own_counts_are_carried_to_the_next_write():
    from behemoth_eye.eye.hierarchy import carry
    import inspect
    assert '"mixes_own_looks"' in inspect.getsource(carry.Carry.write if hasattr(carry, "Carry") else carry)
