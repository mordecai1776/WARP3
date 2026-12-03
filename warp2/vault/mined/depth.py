# WARP3/warp2/vault/mined/depth.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/depth.py
#  Used by   : warp2/vault/mined/dig.py; tests/.
#  Uses      : warp2/number_mine/biggest.py (biggest_file, digits_of); warp2/pieces_book/cut.py (TOP); warp2/record/kept_file.py;
#              (stdlib) math, pathlib.
#  Description:
#    HOW DEEP THE MINE GOES: TWICE THE LENGTH OF THE LONGEST FILE. The longest
#    file in the warp is found and its length, written as one number, counted
#    in digits; the limit is twice that. A starter (its three boxes together)
#    is never longer than the limit, and a run is carried on only while all
#    the digits it has made are no more than the limit (`rows_from_to` says
#    which rows a pass keeps: the first pass as many rows as a field has
#    bits, each pass after it twice as many; a pass whose first row could not
#    be inside the limit is not allowed). The limit is kept in the vault
#    (depth.json) with the file it came from; it is measured when there is
#    none kept, and again each time the mining meets a group it does not
#    allow (the longest file may have changed by then).
#  User intention (Andrew, 2026-11-20 04:35): "We should have a limit on how deep things mine and
#    focus on new permutations. The limit should be 2 times the length of the
#    longest file." BUILD_LOG 0445x.
# ============================================================================
"""The limit on how deep the mine goes: twice the length of the longest file, kept in the vault."""
from __future__ import annotations

import math
from pathlib import Path

from warp2.number_mine.biggest import biggest_file, digits_of
from warp2.pieces_book.cut import TOP
from warp2.record.kept_file import read_kept, write_kept

NAME = "depth.json"
TIMES = 2  # fault: ok Andrew 2026-11-20 04:35: "The limit should be 2 times the length of the longest file"
BOXES = 3  # fault: ok a starter is three boxes


def limit_digits(longest_bytes: int) -> int:
    """Intention: the limit in digits for a longest file of this many bytes."""
    return TIMES * digits_of(longest_bytes)


def measure(home, warp) -> dict:
    """Intention: the longest file under the warp found now, and the limit it gives, written in the vault."""
    size, where = biggest_file(warp)
    kept = {"longest_bytes": int(size), "longest_file": str(where), "limit_digits": limit_digits(size)}
    write_kept(Path(home) / NAME, kept)
    return kept


def kept(home, warp) -> dict:
    """Intention: the limit as kept in the vault; measured first when none is kept."""
    return read_kept(Path(home) / NAME, None) or measure(home, warp)


# Intention: the rows of the first pass - as many as a rule that doubles takes to fill a field.
FIRST_ROWS = TOP.bit_length()
DIGITS_A_BIT = math.log10(2)


def rows_from_to(passed: int) -> tuple:
    """Intention: the rows pass `passed` keeps - from where the pass before stopped, to twice as far."""
    return (0 if passed == 0 else FIRST_ROWS << (passed - 1)), FIRST_ROWS << passed


def allows(limit: dict, digits: int, passed: int = 0) -> bool:
    """Intention: whether starters of this seed size (three boxes of `digits` digits), carried on this pass, are
    inside the limit - a row is three digits at the least, so a pass that begins past a third of the limit is not."""
    return BOXES * digits <= limit["limit_digits"] and BOXES * rows_from_to(passed)[0] <= limit["limit_digits"]


def bits_allowed(limit: dict) -> float:
    """Intention: the limit as bits - a run is stopped when the bits of all it has made pass this."""
    return limit["limit_digits"] / DIGITS_A_BIT
