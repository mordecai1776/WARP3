# WARP3/warp2/webs/connect/sketches.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/sketches.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy, warp2/webs/connect/{hashing,tables}.py.
#  Description:
#    The first half of a pass: every tag's sixteen min-hashes of the things
#    that hold it, and how many hold it, taken in from one slice at a time
#    (the least mark of the slice merged with the least so far - a min-hash
#    of a union is the least of the parts' min-hashes, so a slice at a time
#    gives exactly what all at once would). Values of a count are taken as
#    their count (folded), so a count is one notion here too.
#  User intention (Andrew, 2026-11-15 01:43): "universal forms" - found from
#    what the things hold, never listed. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect.hashing import marks
from warp2.webs.connect.tables import HASHES

COLUMNS = ", ".join(f"h{k}" for k in range(HASHES))
MERGE = ", ".join(f"h{k} = min(h{k}, excluded.h{k})" for k in range(HASHES))


def take(con, things: np.ndarray, tags: np.ndarray) -> int:
    """Intention: one slice's things merged into each tag's min-hashes and count; how many tags were touched."""
    if len(tags) == 0:
        return 0
    order = np.argsort(tags, kind="stable")
    tags_sorted = tags[order]
    begins = np.flatnonzero(np.r_[True, tags_sorted[1:] != tags_sorted[:-1]])
    least = np.minimum.reduceat(marks(things[order]), begins, axis=0)
    counts = np.diff(np.r_[begins, len(tags_sorted)])
    rows = [(int(tag), *map(int, mins), int(n)) for tag, mins, n in zip(tags_sorted[begins], least, counts)]
    marks_at = ", ".join("?" * (HASHES + 2))
    con.executemany(f"INSERT INTO connect_sketch (tag, {COLUMNS}, df) VALUES ({marks_at}) "
                    f"ON CONFLICT(tag) DO UPDATE SET {MERGE}, df = df + excluded.df", rows)
    return len(rows)


def all_of(con) -> tuple:
    """Intention: (tags, their min-hashes (n, HASHES), how many hold each) for every tag held by two or more things -
    a tag one thing holds is in no form and in no link."""
    found = con.execute(f"SELECT tag, {COLUMNS}, df FROM connect_sketch WHERE df >= 2 ORDER BY tag").fetchall()
    if not found:
        return np.empty(0, np.int64), np.empty((0, HASHES), np.int64), np.empty(0, np.int64)
    both = np.asarray(found, dtype=np.int64)
    return both[:, 0], both[:, 1:1 + HASHES], both[:, 1 + HASHES]
