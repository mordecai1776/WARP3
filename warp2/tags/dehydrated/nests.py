# WARP3/warp2/tags/dehydrated/nests.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/nests.py
#  Used by   : warp2/tags/dehydrated/book.py (how a page holds its signatures).
#  Uses      : warp2/tags/dehydrated/varint.py; (stdlib) re.
#  Description:
#    NO TEXT KEPT WHOLE: A SIGNATURE IS A NEST OF PIECES. A signature that is
#    text is taken apart into its pieces - runs of letters, runs of digits,
#    runs of spaces, and each other mark alone - and each piece is kept once
#    for the whole lane. The signature is then the list of its pieces' numbers.
#    Joining the pieces gives back the text exactly; a text that would not
#    join back exactly is kept as one piece, never changed.
#    Measured 2026-11-10 on the signatures of 55 real segments (805,704 of
#    them, 33.3 MB as text): 309,328 pieces kept once (2.3 MB), the signatures
#    as nests 16.4 MB; every one joined back the same.
#  User intention (Andrew, 2026-11-10 18:30): "There should be no text at all
#    in the knowledge graph. It should all be in that format." (18:56): "tags,
#    which can nest, which means even the tags themselves get dehydrated."
#    BUILD_LOG 1505.
# ============================================================================
"""Signatures as nests of pieces kept once."""
from __future__ import annotations

import re

from warp2.tags.dehydrated.varint import Varint

_PIECE = re.compile(r"[A-Za-z]+|\d+|\s+|[^A-Za-z\d\s]")


class Nests:
    """Intention: every piece of text kept once; a signature as the numbers of its pieces."""

    def __init__(self) -> None:
        """Intention: no pieces yet."""
        self.pieces: list = []
        self._at: dict = {}

    @staticmethod
    def apart(text: str) -> list:
        """Intention: the pieces of a text, which join back to it exactly; the whole text as one piece otherwise."""
        pieces = _PIECE.findall(text)
        return pieces if "".join(pieces) == text else [text]

    def piece(self, text: str) -> int:
        """Intention: the number of this piece, added if it is new."""
        at = self._at.get(text)
        if at is None:
            at = self._at[text] = len(self.pieces)
            self.pieces.append(text)
        return at

    def write(self, signatures, raw: bytearray) -> None:
        """Intention: each signature as how many pieces it has and their numbers."""
        for text in signatures:
            parts = self.apart(text)
            Varint.put(len(parts), raw)
            for part in parts:
                Varint.put(self.piece(part), raw)

    def read(self, raw: bytes, count: int) -> list:
        """Intention: `count` signatures read back, each the text it was."""
        out, at = [], 0
        for _ in range(int(count)):
            many, at = Varint.get(raw, at)
            parts = []
            for _each in range(many):
                number, at = Varint.get(raw, at)
                parts.append(self.pieces[number])
            out.append("".join(parts))
        return out

    def forget_from(self, count: int) -> None:
        """Intention: the pieces added after the first `count` dropped (a segment that did not read back the same)."""
        for text in self.pieces[count:]:
            del self._at[text]
        del self.pieces[count:]
