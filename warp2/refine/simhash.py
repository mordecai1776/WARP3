# WARP2/warp2/refine/simhash.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/simhash.py
#  Used by   : warp2/refine/merge.py (near repeats), warp2/refine/groups.py
#              (rows that read alike are grouped together).
#  Uses      : stdlib hashlib, re.
#  Description:
#    A 64-bit fingerprint of a text that changes little when the text changes
#    little (Charikar's SimHash over word 3-grams). Two texts whose
#    fingerprints differ in few bits are near repeats; texts whose leading
#    bits agree read alike.
#  User intention (Andrew, 2026-09-23): "combine them without repeats".
# ============================================================================
from __future__ import annotations

import hashlib
import re

BITS = 64
_WORD = re.compile(r"\w+")


def fingerprint(text: str) -> int:
    """The text's SimHash: every word 3-gram votes on each of 64 bits."""
    words = _WORD.findall(str(text or "").lower())
    grams = [" ".join(words[i:i + 3]) for i in range(max(1, len(words) - 2))] or [""]
    votes = [0] * BITS
    for gram in grams:
        value = int.from_bytes(hashlib.md5(gram.encode("utf-8")).digest()[:8], "big")
        for bit in range(BITS):
            votes[bit] += 1 if value >> bit & 1 else -1
    return sum(1 << bit for bit in range(BITS) if votes[bit] > 0)


def apart(one: int, other: int) -> int:
    """Intention: how many of the 64 bits differ."""
    return bin(one ^ other).count("1")
