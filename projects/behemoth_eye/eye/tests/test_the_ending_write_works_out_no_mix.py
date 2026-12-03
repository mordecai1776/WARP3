# WARP3/projects/behemoth_eye/eye/tests/test_the_ending_write_works_out_no_mix.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_ending_write_works_out_no_mix.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/hierarchy/summary.py (mixes), eye/warp_eye.py (_flush_all).
#  Description:
#    When the process is ending, the Eye's last write works out no new mix:
#    every due name keeps its place for the next process, and the mixes
#    already found are kept. The end-of-process flush marks each Eye as
#    ending before it writes. Fails on the old code, which still worked out
#    at least one mix (and up to the whole time since the last write) at
#    exit: 2026-11-20 06:31 UTC the runner was still in combined_corr 120 s
#    after its run ended (state/diagnostics/exit_stacks.txt).
#  User intention (Andrew, 2026-10-16 standing grant: get everything in
#    working order; BUILD_LOG 2135).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy.summary import mixes  # noqa: E402
from behemoth_eye.eye import warp_eye  # noqa: E402


class _Names:
    """Intention: the relations' names, as the book's train side holds them."""

    def __init__(self, names: list) -> None:
        """Intention: the names in order."""
        self.names = names


class _Book:
    """Intention: a book that says which names it was asked to mix."""

    def __init__(self, names: list, sets: int) -> None:
        """Intention: the names and how many sets of looks it has taken in."""
        self.train = _Names(names)
        self.sets = sets
        self.asked = []

    def mix(self, name: str) -> dict:
        """Intention: a mix of the name with itself, and the ask remembered."""
        self.asked.append(name)
        return {"parts": {name: 1.0}, "held": 0.5}


def test_an_ending_write_works_out_no_mix_and_keeps_the_queue():
    book = _Book(["a", "b", "c"], 2)
    before = {"mixes_sets": 1, "mixes": {"a": {"parts": {}, "held": 0.1}},
              "mixes_left": ["b"], "mixes_ended": 10.0}
    found = mixes(book, before, lambda: 1000.0, work=False)
    assert book.asked == []
    assert found["mixes"] == {"a": {"parts": {}, "held": 0.1}}
    assert found["mixes_left"][0] == "b" and set(found["mixes_left"]) == {"a", "b", "c"}
    assert found["mixes_ended"] == 10.0 and found["mixes_seconds"] == 0.0


def test_a_normal_write_still_works_out_at_least_one():
    book = _Book(["a", "b"], 1)
    found = mixes(book, {}, lambda: 5.0)
    assert book.asked == ["a"]


class _Held:
    """Intention: an open Eye with a held-back save, that records whether it was ending when it wrote."""

    def __init__(self) -> None:
        """Intention: unsaved, not yet ending."""
        self.unsaved = True
        self.saw = None

    def save(self, force: bool = False) -> list:
        """Intention: remember whether the flush marked it ending first."""
        self.saw = getattr(self, "ending", False)
        return []


def test_the_end_of_process_flush_marks_each_eye_ending(monkeypatch):
    held = _Held()
    monkeypatch.setattr(warp_eye, "_registry", lambda: {"x": held})
    warp_eye._flush_all()
    assert held.saw is True
