# WARP3/warp2/store/small_kg/codes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/codes.py
#  Used by   : warp2/store/small_kg/{walk,names,build,rows,kg,edge}.py.
#  Uses      : warp2/tags/dehydrated/time_value.py.
#  Description:
#    One number for each part of a fact, as the record holds it. A part is a
#    signature in the book (its number there), a time value (its microseconds,
#    as the record keeps every time), a name the book does not hold (one of the
#    small KG's own extra names), or nothing:
#      0            nothing
#      n*4 + 2      signature n of the book
#      us*2 + 1     a time value of us microseconds
#      (m+1)*4      extra name m
#    The low bits say which, so a column of parts is one column of numbers.
#  User intention (Andrew, 2026-11-15 13:22): "It should also run everything
#    through dehydrated tags."
# ============================================================================
"""A part of a fact as one number: a book signature, a time value, an extra name, or nothing."""
from __future__ import annotations

from warp2.tags.dehydrated.time_value import TimeValue

NOTHING = 0


class Codes:
    """Intention: between a part's number and what it is."""

    @staticmethod
    def book(number: int) -> int:
        """Intention: the code of the book's signature `number`."""
        return (int(number) << 2) | 2

    @staticmethod
    def time(micro: int) -> int:
        """Intention: the code of a time value (microseconds since the record's start, never below nothing)."""
        return (int(micro) << 1) | 1

    @staticmethod
    def extra(number: int) -> int:
        """Intention: the code of the small KG's own extra name `number`."""
        return (int(number) + 1) << 2

    @staticmethod
    def kind(code: int) -> str:
        """Intention: "nothing", "time", "book" or "extra"."""
        code = int(code)
        if code == NOTHING:
            return "nothing"
        if code & 1:
            return "time"
        return "book" if code & 3 == 2 else "extra"

    @staticmethod
    def number(code: int) -> int:
        """Intention: the number inside a code - the signature's, the extra name's, or the microseconds."""
        code = int(code)
        if code & 1:
            return code >> 1
        return (code >> 2) if code & 3 == 2 else (code >> 2) - 1

    @staticmethod
    def of_time_text(text):
        """Intention: the code of a text that is a time written the record's way, or None."""
        micro = TimeValue.of(text)
        return None if micro is None or micro < 0 else Codes.time(micro)

    @staticmethod
    def time_text(code: int) -> str:
        """Intention: a time value's code written the record's way."""
        return TimeValue.written(int(code) >> 1)
