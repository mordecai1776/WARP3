# WARP3/warp2/tags/dehydrated/varint.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/varint.py
#  Used by   : warp2/tags/dehydrated/{segment_writer,segment_reader}.py.
#  Uses      : nothing.
#  Description:
#    Whole numbers written in as few bytes as they need (seven bits a byte),
#    and a signed number folded so small ones either side of nothing stay small.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""Whole numbers in as few bytes as they need."""
from __future__ import annotations


class Varint:
    """Intention: write and read whole numbers, small ones in one byte."""

    @staticmethod
    def put(number: int, out: bytearray) -> None:
        """Intention: a number that is not negative, added to the bytes."""
        number = int(number)
        if number < 0:
            raise ValueError("a negative number is folded first")
        while True:
            low = number & 0x7F
            number >>= 7
            out.append(low | (0x80 if number else 0))
            if not number:
                return

    @staticmethod
    def get(raw, at: int) -> tuple:
        """Intention: the number that starts at this place, and the place after it."""
        number = shift = 0
        while True:
            byte = raw[at]
            at += 1
            number |= (byte & 0x7F) << shift
            shift += 7
            if not byte & 0x80:
                return number, at

    @staticmethod
    def fold(number: int) -> int:
        """Intention: a number that may be negative as one that is not (0, -1, 1, -2 ... become 0, 1, 2, 3 ...)."""
        number = int(number)
        return number * 2 if number >= 0 else -number * 2 - 1

    @staticmethod
    def unfold(number: int) -> int:
        """Intention: the number `fold` was given."""
        return number // 2 if not number & 1 else -((number + 1) // 2)
