# WARP3/projects/behemoth_eye/eye/tests/test_a_held_pieces_first_read_is_kept_small.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_held_pieces_first_read_is_kept_small.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/first_read.py (FirstRead), eye/sides_read_once.py (SidesOnce.first), eye/eye.py (Eye.readings),
#              eye/warp_eye.py (EyeBook, for a real Eye); torch.
#  Description:
#    Growth trials score every held piece before and after each change. Once the kept whole sides filled their
#    room (BUILD_LOG 2712), every score built the held pieces' sides again: one dehydrated lesson took 1,779 s
#    (2026-12-06 04:47-05:20 UTC). A reading needs only the piece's first read (data side size, first looks, their
#    rows), a few KB: it is now made once per piece inside an open SidesOnce, ahead of whole sides, and the
#    numbers read are the same. BUILD_LOG 2723.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye import concept_cycle, sides_read_once  # noqa: E402
from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402


def _eye_and_piece(tmp_path):
    """Intention: a small real Eye with a part of three classes, and one piece of it."""
    torch.manual_seed(0)
    classes = ["a", "b", "c"]
    inputs = torch.rand(len(classes), 3, 16, 16)
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: three", inputs, list(classes), classes, "image")
    part = book.pair("task: three", classes, "image")
    names = [part.concept(c) for c in classes]
    array, modality = part._as_piece(inputs[1])
    return book.warp.eye, book.warp.piece(array, modality, not_dehydrated=True), names


def test_a_full_room_still_builds_a_held_piece_once(tmp_path, monkeypatch):
    """Intention: a room too small for the whole sides but big enough for the first read; 6 readings of one piece
    (3 trials, before and after) build its sides once (old code: 6 times)."""
    eye, piece, names = _eye_and_piece(tmp_path)
    whole = sides_read_once.bytes_of(concept_cycle._sides_built(piece))
    built = []
    real = concept_cycle._sides_built

    def counted(taken, alongside=False, prefix=""):
        """Intention: the real build, counted."""
        built.append(1)
        return real(taken, alongside, prefix)

    monkeypatch.setattr(concept_cycle, "_sides_built", counted)
    with sides_read_once.SidesOnce(room_bytes=whole - 1):
        for _ in range(6):
            eye.readings(piece, names, aside=False)
    assert len(built) == 1, f"the held piece's sides were built {len(built)} times"


def test_the_numbers_read_are_the_same(tmp_path):
    """Intention: a reading from a kept first read gives the same strengths and the same pick as one built now."""
    eye, piece, names = _eye_and_piece(tmp_path)
    plain = eye.readings(piece, names, aside=False)
    with sides_read_once.SidesOnce(room_bytes=10 ** 9):
        eye.readings(piece, names, aside=False)
        kept = eye.readings(piece, names, aside=False)
    assert plain[1] == kept[1]
    assert plain[0].keys() == kept[0].keys()
    for name in plain[0]:
        assert abs(plain[0][name] - kept[0][name]) < 1e-6


def test_a_first_read_makes_way_by_letting_whole_sides_go():
    """Intention: whole sides kept earlier are let go, oldest first, so a first read fits; first reads stay."""
    import numpy as np

    class _Piece:
        """Intention: a stand-in piece."""

    once = sides_read_once.SidesOnce(room_bytes=1000)
    with once:
        big = [_Piece() for _ in range(2)]
        for piece in big:
            once.read(piece, False, "", lambda t, a, p: {"data": np.zeros(60, dtype=np.float64)})  # 480 bytes each
        assert once.kept_bytes == 960
        small = _Piece()
        made = once.first(small, lambda t: {"rows": np.zeros(10, dtype=np.float64)})  # 80 bytes
        assert (id(small), "first") in once.kept
        assert (id(big[0]), False, "") not in once.kept and (id(big[1]), False, "") in once.kept
        assert once.kept_bytes == 560
        assert once.first(small, lambda t: 1 / 0) is made  # handed out again, not made again
