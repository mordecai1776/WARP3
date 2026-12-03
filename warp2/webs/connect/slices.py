# WARP3/warp2/webs/connect/slices.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/slices.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy; the webs' `term_n` table (each thing's tags as numbers,
#              warp2/webs/held_small.py).
#  Description:
#    The next slice of things and their tags, after the last thing done, in
#    the order of their numbers - as many rows as were asked for, but only
#    whole things (a thing is never split between two slices; a thing with
#    more tags than were asked for is read whole on its own).
#  User intention (Andrew, 2026-11-12 15:19): memory used in the moment,
#    "not in chunks of time"; a slice is sized to the time the turn has left
#    (passes.py). BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np


def _rows(con, sql: str, args: tuple) -> tuple:
    """Intention: (things, tags) as numbers for a query of (subject, term) rows."""
    found = con.execute(sql, args).fetchall()
    if not found:
        return np.empty(0, np.int64), np.empty(0, np.int64)
    both = np.asarray(found, dtype=np.int64)
    return both[:, 0], both[:, 1]


def after(con, last: int, rows: int) -> tuple:
    """Intention: (things, tags, the last thing read) for whole things after `last`, about `rows` rows; empty when
    no thing is left."""
    things, tags = _rows(con, "SELECT subject, term FROM term_n WHERE subject > ? ORDER BY subject, term LIMIT ?",
                         (int(last), max(1, int(rows))))
    if len(things) == 0:
        return things, tags, int(last)
    if len(things) >= int(rows):
        edge = int(things[-1])
        whole = things < edge
        if whole.any():
            return things[whole], tags[whole], int(things[whole][-1])
        things, tags = _rows(con, "SELECT subject, term FROM term_n WHERE subject = ? ORDER BY term", (edge,))
        return things, tags, edge
    return things, tags, int(things[-1])


def starts(things: np.ndarray) -> np.ndarray:
    """Intention: where each thing's rows begin in a slice (rows come ordered by thing)."""
    if len(things) == 0:
        return np.empty(0, np.int64)
    return np.flatnonzero(np.r_[True, things[1:] != things[:-1]])
