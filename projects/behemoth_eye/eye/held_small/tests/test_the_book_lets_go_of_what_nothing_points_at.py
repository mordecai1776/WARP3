# WARP2/projects/behemoth_eye/eye/held_small/tests/test_the_book_lets_go_of_what_nothing_points_at.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/tests/test_the_book_lets_go_of_what_nothing_points_at.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{book,pair_form,door}.py; torch, numpy.
#  Description:
#    Proves the tensor book does not grow with every save:
#      - a pair saved again and again with new values leaves the book's
#        pages at two savings' size however often it is saved (each freed
#        place is written over by the next tensor of its size), and the
#        newest saving reads back exactly;
#      - a tensor two pairs point at stays while either does;
#      - a book that grew before the counting began frees nothing until it
#        has been settled against everything that points into it, and after
#        settling holds only what is pointed at, every pair still reading
#        back exactly;
#      - a pair written again while it is being read from the book is not
#        used from the book (the file is read).
#  User intention (Andrew, 2026-11-12 09:49): "ok now for the models all of
#    them"; 2026-11-10 18:25: "The warp holds things in a dehydrated state so
#    their size on disk should be very small." (BUILD_LOG 1568.)
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import torch

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.door import PairDoor
from behemoth_eye.eye.held_small.pair_form import PairForm


def _pair(seed: int, shared=None) -> dict:
    """Intention: something shaped like a saved pair - a nest with tensors of a few sizes."""
    make = torch.Generator().manual_seed(seed)
    return {"weights": {"a": torch.randn(64, 32, generator=make), "b": torch.randn(32, generator=make)},
            "optimizer": [torch.randn(64, 32, generator=make)],
            "shared": shared if shared is not None else torch.randn(8, generator=make), "name": f"pair {seed}"}


def _same(a, b) -> bool:
    """Intention: two saved pairs equal, tensors bit for bit."""
    if torch.is_tensor(a):
        return torch.is_tensor(b) and a.dtype == b.dtype and torch.equal(a, b)
    if isinstance(a, dict):
        return isinstance(b, dict) and list(a) == list(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _write(target: Path, saved) -> None:
    """Intention: the pair file itself, as the Eye writes one."""
    torch.save(saved, target)


def test_a_pair_saved_again_and_again_does_not_make_the_book_grow(tmp_path):
    """Intention: the freed places are written over. The new saving is on disk before the old one is let go, so the
    pages come to two savings' worth and stay there however many times the pair is saved."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)
    target = pairs / "one.pt"
    size = lambda: sum(p.stat().st_size for p in (door.small / "book").glob("page-*.bin"))
    try:
        _write(target, _pair(0))
        assert door.keep(target, _pair(0))
        one = size()
        _write(target, _pair(1))
        assert door.keep(target, _pair(1))
        assert size() == 2 * one
        for seed in range(2, 12):
            _write(target, _pair(seed))
            assert door.keep(target, _pair(seed))
        book = door.form.book
        assert size() == 2 * one and book.count() == 4 and book.room() == one and book.used_again == 4 * 10
        assert _same(door.read(target), _pair(11))
    finally:
        door.close()
    print("\n  [OK] twelve savings of one pair left the book at two savings' size, and the last reads back exactly")


def test_a_tensor_two_pairs_point_at_stays_while_either_does(tmp_path):
    """Intention: letting go of one pair never frees what another still points at."""
    book = TensorBook(tmp_path / "book")
    form = PairForm(book)
    try:
        shared = torch.arange(8, dtype=torch.float32)
        one, two = form.small(_pair(1, shared)), form.small(_pair(2, shared))
        assert book.count() == 7
        assert form.let_go(one) == 3 and book.count() == 4
        assert _same(form.back(two), _pair(2, shared))
        assert form.let_go(two) == 4 and book.count() == 0 and book.room() > 0
    finally:
        book.close()
    print("\n  [OK] the shared tensor stayed until the last pair pointing at it let go")


def test_a_book_from_before_the_counting_frees_nothing_until_it_is_settled(tmp_path):
    """Intention: older kept things point into it uncounted - nothing is freed on a guess; settling reads them all."""
    home = tmp_path / "book"
    book = TensorBook(home)
    form = PairForm(book)
    try:
        kept = {name: form.small(_pair(seed)) for name, seed in (("x", 1), ("y", 2))}
        gone = form.small(_pair(3))
        book.index.execute("DELETE FROM held")       # as a book written before the counting began
        book.index.execute("DELETE FROM mark")
        assert not book.settled() and book.count() == 12
        newer = form.small(_pair(4))
        assert form.let_go(newer) == 0 and book.count() == 16      # nothing freed while unsettled
        pointed: dict = {}
        for structure in kept.values():
            for tag in form.tags(structure):
                pointed[tag] = pointed.get(tag, 0) + 1
        said = book.settle(pointed)
        assert said["kept"] == 8 and said["freed"] == 8 and book.settled() and book.count() == 8
        assert all(_same(form.back(kept[name]), _pair(seed)) for name, seed in (("x", 1), ("y", 2)))
        assert form.let_go(kept["x"]) == 4 and book.count() == 4
        del gone
    finally:
        book.close()
    print("\n  [OK] unsettled, nothing was freed; settled, only what is pointed at was kept and it reads back exactly")


def test_a_pair_written_again_while_it_is_read_is_read_from_its_file(tmp_path, monkeypatch):
    """Intention: a place read from may have been given away meanwhile, so what was read is not used."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)
    target = pairs / "one.pt"
    try:
        _write(target, _pair(0))
        door.keep(target, _pair(0))
        real = PairForm.back

        def written_meanwhile(self, kept):
            """Intention: the pair file is written again in the middle of the read."""
            saved = real(self, kept)
            _write(target, _pair(1))
            return saved
        monkeypatch.setattr(PairForm, "back", written_meanwhile)
        assert door.read(target) is None and door.read_file == 1
    finally:
        door.close()
    print("\n  [OK] a pair written again during its read was not taken from the book")
