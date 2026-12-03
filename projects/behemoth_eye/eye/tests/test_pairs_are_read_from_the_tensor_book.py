# WARP3/projects/behemoth_eye/eye/tests/test_pairs_are_read_from_the_tensor_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_pairs_are_read_from_the_tensor_book.py
#  Used by   : pytest (light: a four-pair Eye on the processor).
#  Uses      : eye/keeping.py (save, load, the deferred load, ROOM),
#              eye/held_small/door.py and same.py, pairs/pop_pair.py.
#  Description:
#    Proves the Eye's own saving and loading go through the tensor book:
#    saving an Eye keeps every written pair only small (no pair file,
#    2026-11-21); a pair read back comes from the small form and is the same
#    pair that was saved; a pair file written again by something else is
#    read from the file, not from the older small form.
#  User intention (Andrew, 2026-11-11 18:40): "the important thing is that
#    ours are faster than normal files"; 20:24, on the Eye loading from the
#    book with the pair files kept as the fallback: "lets go with you
#    recommendation". BUILD_LOG 1547.
# ============================================================================
"""The Eye keeps each pair small beside its file when saving, and reads it from there while it matches."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.held_small.door import SMALL  # noqa: E402
from behemoth_eye.eye.held_small.same import parts  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def _saved_eye(names="abcd"):
    """Intention: an Eye whose pairs were each used and written, read back on the processor - every pair waits in
    the book as its small form."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
        eye.concepts.pairs[n].pair  # used once, so it is in memory and the save writes its file
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home


def _from_book() -> int:
    """Intention: how many pairs this process has read from the small form so far."""
    return int(keeping.ROOM.get("read_from_book", 0))


def test_saving_keeps_each_pair_only_small_and_reading_uses_it():
    """Intention (2026-11-21: the Eye from its book alone): each pair is kept as a small form only - no pair file -
    and reading a pair takes it from the book, the same pair that was saved."""
    eye, home = _saved_eye()
    for name in "abcd":
        file = home / keeping.PAIRS / keeping.pair_file(name)
        assert not file.exists() and (home / SMALL / (file.stem + ".tags")).is_file(), name
    before = _from_book()
    back = eye.concepts.pairs["a"].pair
    assert _from_book() == before + 1
    again = keeping.load(home / "eye.pt", "cpu").concepts.pairs["a"].pair
    assert parts(again.kept(), back.kept()) == ""


def test_a_pair_file_written_again_by_something_else_is_read_from_the_file():
    eye, home = _saved_eye()
    file = home / keeping.PAIRS / keeping.pair_file("b")
    other = PopPair("synthetic:b", [keeping.IS, keeping.IS_NOT], keeping.VECTOR, "cpu", width=keeping.CONCEPT_INPUT)
    other.seen = 41
    torch.save(other.kept(), file)  # not through the Eye's own saving, so the small form is now the older one
    before = _from_book()
    back = eye.concepts.pairs["b"].pair
    assert _from_book() == before
    assert back.seen == 41


def test_a_pair_written_on_leaving_is_kept_small_too():
    eye, home = _saved_eye()
    pair = eye.concepts.pairs["c"].pair
    pair.seen += 5  # it has changed since it was written, so letting it go writes it first
    folder = home / keeping.PAIRS
    keeping.release(eye, folder, "c", "cpu")
    before = _from_book()
    back = eye.concepts.pairs["c"].pair
    assert _from_book() == before + 1 and back.seen == pair.seen
