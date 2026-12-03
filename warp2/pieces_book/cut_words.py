# WARP3/warp2/pieces_book/cut_words.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/cut_words.py
#  Used by   : warp2/pieces_book/cuts.py; tests/.
#  Uses      : numpy; (stdlib) re.
#  Description:
#    A FILE CUT AS WRITING: WORDS, WRITTEN NUMBERS, AND EVERY OTHER BYTE. A run
#    of letters is one field (its own bytes read as one number, set far above
#    the rest so the three kinds never meet), a run of digits is one field
#    holding that number, and any other byte is a field of its own. A word
#    seen before is then one field the ways can point back at, not a letter
#    at a time. Nothing is looked up in a list: the field is the word. Fits
#    any file; checked by writing the bytes back.
#  User intention (Andrew, 2026-11-18 17:45): "we need to make sure it also covers itself
#    and the kg it needs to work on all parts of the warp." BUILD_LOG 1320a.
# ============================================================================
"""A file's bytes as words, written numbers and single bytes, and back."""
from __future__ import annotations

import re

import numpy as np

# Intention: under BYTE a field is one byte; from BYTE up a written number, that much above it; from WORD up a word.
BYTE = 256  # fault: ok how many values a byte has
WORD = 1 << 60  # fault: ok above every eighteen-digit number, and a seven-byte word above it still fits the walk's room (cut.py TOP)
# Intention: a word is read as far as surely fits (seven bytes); a longer run of letters goes on as the next field.
_PIECE = re.compile(rb"[A-Za-z_]{2,7}|[1-9][0-9]{0,17}|[\x00-\xff]", re.S)  # fault: ok seven bytes and eighteen digits are what always fit
_STARTS = b"123456789"


def _field(piece: bytes) -> int:
    """Intention: one piece of the file as its field."""
    if len(piece) == 1:
        return piece[0]
    return BYTE + int(piece) if piece[0] in _STARTS else WORD + int.from_bytes(piece, "little")


def _piece(v: int) -> bytes:
    """Intention: the bytes one field stands for (a word's length is its number's own length - letters are never nought)."""
    if v < BYTE:
        return bytes((v,))
    return b"%d" % (v - BYTE) if v < WORD else (v - WORD).to_bytes(((v - WORD).bit_length() + 7) // 8, "little")


def fields_words(raw: bytes):
    """Intention: the bytes as word, number and byte fields, or None when that does not give the very bytes back."""
    if not raw:
        return None
    vals = np.array([_field(p) for p in _PIECE.findall(raw)], dtype=np.int64)
    return vals if bytes_words(vals) == raw else None


def bytes_words(fields) -> bytes:
    """Intention: the very bytes these fields stand for."""
    return b"".join(_piece(v) for v in np.asarray(fields, dtype=np.int64).tolist())
