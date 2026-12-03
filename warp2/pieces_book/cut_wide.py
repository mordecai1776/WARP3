# WARP3/warp2/pieces_book/cut_wide.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/cut_wide.py
#  Used by   : warp2/pieces_book/cuts.py; tests/.
#  Uses      : warp2/pieces_book/cut.py (TOP); numpy.
#  Description:
#    A FILE CUT INTO NUMBERS OF ONE SET WIDTH. Every `width` bytes are one field,
#    low byte first; a width of one is the file byte by byte, which fits any
#    file. A file whose length is not a whole count of the width, or with a
#    number too big for the walk, is refused - never a guess.
#  User intention (Andrew, 2026-11-18 17:45): "we need to make sure it also covers itself
#    and the kg it needs to work on all parts of the warp." BUILD_LOG 1800c.
# ============================================================================
"""A file's bytes as numbers of one set width, and back."""
from __future__ import annotations

import numpy as np

from warp2.pieces_book.cut import TOP


def fields_wide(raw: bytes, width: int):
    """Intention: the bytes as fields of `width` bytes each, or None when this cut does not give the very bytes back."""
    if not raw or len(raw) % width:
        return None
    vals = np.frombuffer(raw, dtype=f"<u{width}")
    if int(vals.max()) >= TOP:
        return None
    vals = vals.astype(np.int64)
    return vals if bytes_wide(vals, width) == raw else None


def bytes_wide(fields, width: int) -> bytes:
    """Intention: the very bytes a list of set-width fields stands for."""
    return np.asarray(fields, dtype=np.int64).astype(f"<u{width}").tobytes()
