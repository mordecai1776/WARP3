# WARP3/projects/behemoth_eye/eye/tests/test_a_clips_rows_are_read_once_for_all_its_smaller_things.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_clips_rows_are_read_once_for_all_its_smaller_things.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/sides_read_once.py (SidesOnce, made_once, bytes_of); eye/eye.py read as text (ast); eye/warp_eye.py (EyeBook)
#              - no torch needed but for the last test, which builds a real Eye and is skipped where torch is not.
#  Description:
#    A piece's rows (Eye.piece_rows read whole) and its lesson reading (Eye.lesson) depend only on the piece, yet a
#    clip's smaller things made them again one concept after another: 7 of 11 stack samples of a 22-minute picture
#    turn (2026-12-04 10:56-11:16 UTC) were inside them. While a SidesOnce is open each is now made once per piece
#    and handed out again, within the same room; closed, made every time as before. BUILD_LOG 2623.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable".
# ============================================================================
from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import sides_read_once  # noqa: E402

EYE = Path(__file__).resolve().parents[1] / "eye.py"


class _Piece:
    """Intention: a stand-in piece; only its identity matters."""


class _Counted:
    """Intention: a stand-in for making a piece's rows, counting how often it is done."""

    def __init__(self) -> None:
        """Intention: nothing made yet."""
        self.times = 0

    def __call__(self, taken):
        """Intention: rows for the piece, counted."""
        self.times += 1
        return np.ones((3, 4), dtype=np.float32)


def test_inside_an_open_one_rows_are_made_once_per_piece():
    """Intention: 122 smaller things on the same 5 pieces make each piece's rows once, not 122 times."""
    make = _Counted()
    pieces = [_Piece() for _ in range(5)]
    with sides_read_once.SidesOnce(room_bytes=10 ** 9) as once:
        for _ in range(122):
            for piece in pieces:
                sides_read_once.made_once(piece, "piece_rows", make)
    assert make.times == 5
    assert once.handed == 5 * 121
    assert once.kept == {}  # closed, nothing is kept


def test_closed_they_are_made_every_time_as_before():
    """Intention: with no SidesOnce open nothing changes."""
    make = _Counted()
    piece = _Piece()
    for _ in range(3):
        sides_read_once.made_once(piece, "piece_rows", make)
    assert make.times == 3


def test_what_does_not_fit_the_room_is_made_again_and_a_lesson_dict_is_handed_out_fresh():
    """Intention: rows past the room are made and handed out but not kept; a dict handed out is a fresh one, so a
    caller adding to it changes nothing kept; rows and lessons of one piece are kept apart by kind."""
    make = _Counted()
    piece = _Piece()
    with sides_read_once.SidesOnce(room_bytes=10) as once:
        sides_read_once.made_once(piece, "piece_rows", make)
        sides_read_once.made_once(piece, "piece_rows", make)
    assert make.times == 2 and once.not_kept == 2
    with sides_read_once.SidesOnce(room_bytes=10 ** 9):
        first = sides_read_once.made_once(piece, "lesson", lambda p: {"inputs": 1})
        first["added"] = True
        again = sides_read_once.made_once(piece, "lesson", lambda p: {"inputs": 2})
        rows = sides_read_once.made_once(piece, "piece_rows", lambda p: "rows")
    assert again == {"inputs": 1} and rows == "rows"


def test_a_tensor_is_counted_by_its_own_size():
    """Intention: rows are torch tensors; they count toward the room by their bytes (a stand-in with the same calls)."""
    class Tensorish:
        """Intention: a stand-in tensor of 100 four-byte values."""

        def element_size(self):
            """Intention: four bytes a value."""
            return 4

        def nelement(self):
            """Intention: a hundred values."""
            return 100
    assert sides_read_once.bytes_of(Tensorish()) == 400


def _method(name: str) -> ast.FunctionDef:
    """Intention: one of the Eye's methods, read from its file."""
    tree = ast.parse(EYE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "Eye":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == name:
                    return item
    raise AssertionError(f"Eye.{name} not found")


def test_the_eye_asks_an_open_one_first_for_rows_and_lessons():
    """Intention: Eye.piece_rows (read whole) and Eye.lesson go through made_once; the work itself is kept in
    _piece_rows and _lesson."""
    for name in ("piece_rows", "lesson"):
        calls = {getattr(n.func, "id", getattr(n.func, "attr", "")) for n in ast.walk(_method(name))
                 if isinstance(n, ast.Call)}
        assert "made_once" in calls, name
    _method("_piece_rows")
    _method("_lesson")


def test_a_real_eye_reads_a_piece_once_inside_and_the_same_numbers(tmp_path):
    """Intention: with a real Eye (where torch is), rows made inside an open one equal rows made outside, and the
    second read inside is handed out, not made again."""
    torch = pytest.importorskip("torch")
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    torch.manual_seed(0)
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: t", torch.rand(4, 3, 16, 16), ["dress", "bag"] * 2, ["bag", "dress"], "image")
    eye = book.warp.eye
    array, modality = book.pair("task: t", ["bag", "dress"], "image")._as_piece(torch.rand(3, 16, 16))
    piece = book.warp.piece(array, modality, not_dehydrated=True)
    outside = eye.piece_rows(piece)
    with sides_read_once.SidesOnce(room_bytes=10 ** 9) as once:
        a = eye.piece_rows(piece)
        handed_before_rows = once.handed
        b = eye.piece_rows(piece)
        assert a is b and once.handed == handed_before_rows + 1
        lesson_a = eye.lesson(piece)
        handed_before_lesson = once.handed
        lesson_b = eye.lesson(piece)
        assert once.handed == handed_before_lesson + 1
    assert torch.equal(a, outside)
    assert lesson_a["inputs"] is lesson_b["inputs"] and lesson_a is not lesson_b
