# WARP2/projects/behemoth_eye/eye/tests/test_the_eyes_own_files_are_read_from_the_tensor_book.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_the_eyes_own_files_are_read_from_the_tensor_book.py
#  Used by   : pytest.
#  Uses      : eye/keeping.py, eye/warp_eye.py (_atomic_torch),
#              eye/held_small/{door,same}.py, eye/eye.py; torch.
#  Description:
#    Proves that the Eye's own files - eye.pt, the master and activation
#    layers held apart, and the torch files the warp's Eye writes beside
#    them - are kept small in the same book as the pairs and read from there:
#      - saving writes a small form beside eye.pt and beside each layer held
#        apart; loading reads them from the book, and the Eye that comes back
#        is the Eye its files give;
#      - eye.pt written under a temporary name and moved into place (as the
#        warp's Eye writes it) is found by its small form after the move;
#      - a file written by something that did not come through the door is
#        read from the file, never from an older small form;
#      - one of the warp Eye's own torch files written with `_atomic_torch`
#        reads back from the book exactly as its file reads.
#  User intention (Andrew, 2026-11-12 09:49): "ok now for the models all of
#    them". 09:09: "all of them stored and working from the dehydrated tag
#    form". (BUILD_LOG 1570.)
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.held_small.door import DOORS, SMALL, door_of, read_home  # noqa: E402
from behemoth_eye.eye.held_small.same import parts  # noqa: E402


def _saved(names="ab"):
    """Intention: an Eye with a few used pairs, saved to a folder of its own."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for name in names:
        eye.concepts.add_synthetic(name, "a test")
        eye.concepts.pairs[name].pair
    keeping.save(eye, home / "eye.pt")
    return home


def _door(home):
    """Intention: the door of this Eye's folder."""
    return door_of(home / keeping.PAIRS)


def test_the_eyes_own_file_and_its_layers_held_apart_are_read_from_the_book():
    """Intention: small forms beside eye.pt and each layer held apart; the Eye from the book is the Eye from its files."""
    home = _saved()
    assert (home / SMALL / "eye.tags").is_file()
    for file in keeping.APART.values():
        if (home / keeping.PAIRS / file).is_file():
            assert (home / SMALL / (Path(file).stem + ".tags")).is_file(), file
    door = _door(home)
    before = door.read_small
    from_book = keeping.load(home / "eye.pt", "cpu")
    assert door.read_small > before
    for tags in (home / SMALL).glob("*.tags"):
        tags.rename(tags.with_suffix(".put_aside"))
    from_files = keeping.load(home / "eye.pt", "cpu")
    assert parts(keeping.kept(from_files), keeping.kept(from_book)) == ""
    print("\n  [OK] the Eye's own file and its layers were read from the book, and the Eye is the one its files give")


def test_the_eyes_file_written_under_a_temporary_name_is_found_once_moved_into_place():
    """Intention: the warp's Eye writes eye.pt under a temporary name and moves it into place; the small form kept
    at the writing is the one read after the move."""
    import os
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    eye.concepts.add_synthetic("a", "a test")
    eye.concepts.pairs["a"].pair
    keeping.save(eye, home / "eye.pt.tmp")
    os.replace(home / "eye.pt.tmp", home / "eye.pt")
    assert (home / SMALL / "eye.tags").is_file()
    from_book = read_home(home / "eye.pt")
    from_file = torch.load(home / "eye.pt", weights_only=False, map_location="cpu")
    assert from_book is not None and parts(from_file, from_book) == ""
    print("\n  [OK] eye.pt written under a temporary name and moved into place was read from its small form")


def test_an_eye_file_written_by_something_else_is_read_from_the_file():
    """Intention: an older small form is never used for a file written again without it."""
    home = _saved()
    saved = torch.load(home / "eye.pt", weights_only=False, map_location="cpu")
    torch.save(saved, home / "eye.pt")
    door = _door(home)
    before = (door.read_small, door.read_file)
    assert read_home(home / "eye.pt") is None
    assert (door.read_small, door.read_file) == (before[0], before[1] + 1)
    print("\n  [OK] eye.pt written again by something else was not taken from its older small form")


def test_one_of_the_warp_eyes_own_torch_files_reads_back_from_the_book():
    """Intention: what `_atomic_torch` writes is kept small beside it and reads back as the file does."""
    from behemoth_eye.eye.warp_eye import _atomic_torch
    home = Path(tempfile.mkdtemp()) / "eye"
    kept = {"rows": [torch.randn(5, 3), torch.arange(4)], "head": {"w": torch.nn.Parameter(torch.randn(2, 2))},
            "note": "kept rows", "count": 7}
    _atomic_torch(home / "pending.pt", kept)
    assert (home / SMALL / "pending.tags").is_file()
    from_book = read_home(home / "pending.pt")
    from_file = torch.load(home / "pending.pt", weights_only=False, map_location="cpu")
    assert from_book is not None and parts(from_file, from_book) == ""
    for door in list(DOORS.values()):
        door.close()
    DOORS.clear()
    print("\n  [OK] a torch file of the warp Eye's own came back from the book exactly as from its file")
