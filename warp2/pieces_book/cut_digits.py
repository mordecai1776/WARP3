# WARP3/warp2/pieces_book/cut_digits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/cut_digits.py
#  Used by   : warp2/pieces_book/cuts.py; tests/.
#  Uses      : numpy; (stdlib) re.
#  Description:
#    A FILE CUT AS WRITING WITH NUMBERS IN IT. Each run of digits that reads as
#    a number is one field holding that number; every other byte is a field of
#    its own. So a count written out in text (a time, a size, a place) is a
#    number the ways can add to and take from, as in the files that are numbers
#    already. Fits any file; checked by writing the bytes back.
#  User intention (Andrew, 2026-11-18 17:45): "we need to make sure it also covers itself
#    and the kg it needs to work on all parts of the warp." BUILD_LOG 1800c.
# ============================================================================
"""A file's bytes as text bytes and the numbers written in it, and back."""
from __future__ import annotations

import re

import numpy as np

# Intention: a field under this is one byte as it is; a field from here up is a written number, this much above it.
BYTE = 256  # fault: ok how many values a byte has
# Intention: a written number is read as far as it surely stays inside the walk's room (cut.py TOP); longer runs go on as the next field.
_NUMBER = re.compile(rb"[1-9][0-9]{0,17}|[\x00-\xff]", re.S)  # fault: ok eighteen digits is the most that always fits under TOP
_STARTS = b"123456789"


def fields_digits(raw: bytes):
    """Intention: the bytes as byte fields and number fields, or None when that does not give the very bytes back."""
    if not raw:
        return None
    vals = np.array([BYTE + int(t) if t[0] in _STARTS else t[0] for t in _NUMBER.findall(raw)], dtype=np.int64)
    return vals if bytes_digits(vals) == raw else None


def bytes_digits(fields) -> bytes:
    """Intention: the very bytes these fields stand for - a byte as it is, a number written out."""
    return b"".join(bytes((v,)) if v < BYTE else b"%d" % (v - BYTE) for v in np.asarray(fields, dtype=np.int64).tolist())
