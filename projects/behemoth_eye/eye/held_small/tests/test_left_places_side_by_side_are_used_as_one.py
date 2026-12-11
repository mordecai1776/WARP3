# WARP3/projects/behemoth_eye/eye/held_small/tests/test_left_places_side_by_side_are_used_as_one.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_left_places_side_by_side_are_used_as_one.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/held_small/book.py (TensorBook); numpy.
#  Description:
#    Proves (BUILD_LOG 2865):
#      - a tensor bigger than every single left place, but not bigger than places side by side on one page, is
#        written over them and the page does not grow (before, it went to the page's end every time);
#      - what is over of the run stays room, and every tensor reads back bit for bit;
#      - left places with a tensor between them are not taken as one;
#      - each left place still keeps its own row until it is taken (nothing is merged ahead of time).
#  User intention (Andrew, 2026-11-25 08:24): "We need to make space and figure out what is not dehydrated and
#    compressing right or what is holding on to useless data"; 08:32: "Get it done".
# ============================================================================
"""Intention: left places next to each other on one page hold a tensor none of them holds alone."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402


def _bytes(rows: int, wide: int, seed: int) -> np.ndarray:
    """Intention: bytes no form makes smaller, every row different."""
    return np.random.default_rng(seed).integers(0, 256, size=(rows, wide), dtype=np.uint8)


def _page_bytes(book, name: str) -> int:
    """Intention: the size of one page on disk."""
    return (book.home / name).stat().st_size


def _same_page_tensors(book, count: int, rows: int, start_seed: int):
    """Intention: `count` tensors on ONE page (their tags share a first byte), placed one after the other."""
    found, seed, byte = [], start_seed, None
    while len(found) < count:
        values = _bytes(rows, 64, seed)
        seed += 1
        at = book.place(values)
        if byte is None:
            byte = at[1]
        if at[1] == byte:
            found.append((values, at))
    return found


def test_a_tensor_bigger_than_any_left_place_goes_over_places_side_by_side(tmp_path):
    """Intention: two places of 1024 side by side let go; a tensor of 1500 goes over them, the page stays the size it
    was, and 548 bytes stay room."""
    book = TensorBook(tmp_path / "book")
    try:
        (a, at_a), (b, at_b), (c, at_c) = _same_page_tensors(book, 3, 16, 1)
        assert at_a[2] + at_a[3] == at_b[2], "the first two sit side by side"
        book.hold([at_a[0], at_b[0]])
        assert book.let_go([at_a[0], at_b[0]]) == 2 and book.room() == 2048
        assert book.index.execute("SELECT COUNT(*) FROM room").fetchone()[0] == 2, "each left place keeps its row"
        before = _page_bytes(book, at_a[1])
        new = _bytes(1, 1500, 999)
        at_new = book.place(new)
        if at_new[1] == at_a[1]:
            assert _page_bytes(book, at_a[1]) == before
        assert (at_new[1], at_new[2]) == (at_a[1], at_a[2]), "written over the run, not at a page's end"
        assert book.room() == 548
        assert book.get(at_new[0]).tobytes() == new.tobytes()
        assert book.get(at_c[0]).tobytes() == c.tobytes()
    finally:
        book.close()


def test_left_places_with_a_tensor_between_are_not_one(tmp_path):
    """Intention: places 1 and 3 let go, place 2 still kept; a tensor of 1500 fits neither and goes to a page's end."""
    book = TensorBook(tmp_path / "book")
    try:
        (a, at_a), (b, at_b), (c, at_c) = _same_page_tensors(book, 3, 16, 1)
        book.hold([at_a[0], at_c[0]])
        assert book.let_go([at_a[0], at_c[0]]) == 2 and book.room() == 2048
        at_new = book.place(_bytes(1, 1500, 999))
        assert (at_new[1], at_new[2]) not in {(at_a[1], at_a[2]), (at_c[1], at_c[2])}
        assert book.room() == 2048
        assert book.get(at_b[0]).tobytes() == b.tobytes()
    finally:
        book.close()


def test_only_a_run_long_enough_is_taken(tmp_path):
    """Intention: a run of two places (2048), a kept tensor, then a run of three (3072); a tensor of 2500 is held only
    by the run of three and goes over its first place; 572 bytes stay room there and the run of two is untouched."""
    book = TensorBook(tmp_path / "book")
    try:
        six = _same_page_tensors(book, 6, 16, 1)
        ats = [at for _, at in six]
        let = [ats[0][0], ats[1][0], ats[3][0], ats[4][0], ats[5][0]]
        book.hold(let)
        assert book.let_go(let) == 5
        new = _bytes(1, 2500, 999)
        at_new = book.place(new)
        assert (at_new[1], at_new[2]) == (ats[3][1], ats[3][2])
        assert book.room() == 5 * 1024 - 2500
        rows = book.index.execute("SELECT place, bytes FROM room ORDER BY place").fetchall()
        assert [tuple(map(int, r)) for r in rows] == [(ats[0][2], 1024), (ats[1][2], 1024), (ats[3][2] + 2500, 572)]
        assert book.get(at_new[0]).tobytes() == new.tobytes()
        assert book.get(ats[2][0]).tobytes() == six[2][0].tobytes()
    finally:
        book.close()
