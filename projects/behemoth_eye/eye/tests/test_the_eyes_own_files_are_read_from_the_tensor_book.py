# WARP3/projects/behemoth_eye/eye/tests/test_the_eyes_own_files_are_read_from_the_tensor_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eyes_own_files_are_read_from_the_tensor_book.py
#  Used by   : pytest.
#  Uses      : eye/keeping.py, eye/warp_eye.py (_atomic_torch),
#              eye/held_small/{door,same}.py, eye/eye.py; torch.
#  Description:
#    Proves that the Eye's own files - eye.pt, the master and activation
#    layers held apart, and the torch files the warp's Eye writes beside
#    them - are kept ONLY small, in the same book as the pairs, and read
#    from there (2026-11-21: the Eye runs from its book alone):
#      - saving writes a small form for eye.pt and for each layer held apart
#        and no .pt file at all; loading reads the Eye from the book, and it
#        is the Eye that was saved;
#      - a save asked for under a temporary name is kept under the final
#        name, with nothing left at the temporary one;
#      - a file written by something that did not come through the door is
#        read from the file, never from an older small form;
#      - one of the warp Eye's own torch files kept with `_atomic_torch`
#        reads back from the book exactly as it was given.
#  User intention (Andrew, 2026-11-12 09:49): "ok now for the models all of
#    them". 09:09: "all of them stored and working from the dehydrated tag
#    form". (BUILD_LOG 1570.) 2026-11-21 19:10: "then do so" - the Eye
#    from its dehydrated book only.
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


def test_the_eyes_own_file_and_its_layers_held_apart_are_kept_only_in_the_book():
    """Intention: small forms for eye.pt and each layer held apart, no .pt files; the Eye from the book is the Eye."""
    home = _saved()
    assert (home / SMALL / "eye.tags").is_file()
    assert not list(home.glob("*.pt")) and not list((home / keeping.PAIRS).glob("*.pt"))
    door = _door(home)
    before = door.read_small
    from_book = keeping.load(home / "eye.pt", "cpu")
    assert door.read_small > before
    again = keeping.load(home / "eye.pt", "cpu")
    assert parts(keeping.kept(again), keeping.kept(from_book)) == ""
    print("\n  [OK] the Eye's own file and its layers were kept only in the book and read back from it")


def test_a_save_under_a_temporary_name_is_kept_under_its_final_name():
    """Intention: an Eye saved under eye.pt.tmp is kept as eye.pt, and nothing is left at either name on disk."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    eye.concepts.add_synthetic("a", "a test")
    eye.concepts.pairs["a"].pair
    keeping.save(eye, home / "eye.pt.tmp")
    assert (home / SMALL / "eye.tags").is_file()
    assert not (home / "eye.pt.tmp").exists() and not (home / "eye.pt").exists()
    assert read_home(home / "eye.pt") is not None
    print("\n  [OK] eye.pt saved under a temporary name was kept under its own name, small only")


def test_an_eye_file_written_by_something_else_is_read_from_the_file():
    """Intention: an older small form is never used for a file written again without it."""
    home = _saved()
    saved = read_home(home / "eye.pt")
    torch.save(saved, home / "eye.pt")
    door = _door(home)
    before = (door.read_small, door.read_file)
    assert read_home(home / "eye.pt") is None
    assert (door.read_small, door.read_file) == (before[0], before[1] + 1)
    print("\n  [OK] eye.pt written again by something else was not taken from its older small form")


def test_one_of_the_warp_eyes_own_torch_files_reads_back_from_the_book():
    """Intention: what `_atomic_torch` keeps is held only small and reads back as it was given."""
    from behemoth_eye.eye.warp_eye import _atomic_torch
    home = Path(tempfile.mkdtemp()) / "eye"
    kept = {"rows": [torch.randn(5, 3), torch.arange(4)], "head": {"w": torch.nn.Parameter(torch.randn(2, 2))},
            "note": "kept rows", "count": 7}
    _atomic_torch(home / "pending.pt", kept)
    assert (home / SMALL / "pending.tags").is_file() and not (home / "pending.pt").exists()
    from_book = read_home(home / "pending.pt")
    assert from_book is not None and parts(kept, from_book) == ""
    for door in list(DOORS.values()):
        door.close()
    DOORS.clear()
    print("\n  [OK] a torch file of the warp Eye's own came back from the book exactly as it was given")
