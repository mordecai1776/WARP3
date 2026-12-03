# WARP3/warp2/webs/connect/sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/sources.py
#  Used by   : warp2/webs/connect/counting.py.
#  Uses      : numpy, warp2/webs/connect/hashing.py.
#  Description:
#    WHICH SOURCE A THING IS. A thing whose words are mostly (at least half)
#    one form is a copy of that form: every copy is the same source, named
#    by the form (an odd number). Any other thing is its own source, named
#    by its words (an even number from the marks of its words added up), so
#    two things with exactly the same words are one source too. A thing
#    with no words is named by all its tags.
#  User intention (Andrew, 2026-11-15 01:56): recall what failed before - the
#    "your dog" failure: one source said many times taken for many agreeing
#    (measured 03:20: one note copied into 1,357 things). Copies count once.
#    BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect.hashing import one_mark

# Intention: "mostly" - at least half of a thing's words in one form makes it a copy of the form.
COPY_SHARE = 0.5


def source_of(tags: np.ndarray, words: np.ndarray, units: np.ndarray, form_size: dict) -> int:
    """Intention: one thing's source - its form (odd) when at least half its words are in one form of two or more
    tags, else its words' own mark (even)."""
    own = tags[words] if words.any() else tags
    if words.any():
        held, counts = np.unique(units[words], return_counts=True)
        sizes = np.asarray([form_size.get(int(u), 1) for u in held])
        counts = np.where(sizes >= 2, counts, 0)
        best = int(np.argmax(counts))
        if counts[best] > 0 and counts[best] >= COPY_SHARE * int(words.sum()):
            return int(held[best]) * 2 + 1
    total = int(np.sum(one_mark(np.unique(own)).astype(np.uint64), dtype=np.uint64) >> np.uint64(2))
    return total * 2
