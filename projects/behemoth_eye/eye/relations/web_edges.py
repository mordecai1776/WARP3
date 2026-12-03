# WARP3/projects/behemoth_eye/eye/relations/web_edges.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/web_edges.py
#  Used by   : eye/concept_web_parts.py (WebParts.edges); eye/tests.
#  Uses      : numpy, torch.
#  Description:
#    The edges of the Eye's concept web, for one relation book.
#    Each reading (value, synonym, opposite, broader, shared, stands, and
#    the load order) is read out of its tensor ONCE as plain numbers, and
#    only the twos that are drawn are visited. The old way read every
#    number of every two, one tensor index at a time, and held the runner
#    for more than two minutes after a child (stuck_stacks 2026-11-05
#    23:50:47, eye.py line 773). Same edges, same numbers, same order.
#    each_edge_of gives the same edges one at a time, so a save can write
#    each and let it go (BUILD_LOG 1574; Andrew, 2026-11-11 21:31: "It works
#    in chunks of time and not in the moment"); edges_of is all of them.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment" - the web's edges are read and saved in the moment.
# ============================================================================
"""The concept web's edges, read once from a relation book's tables."""

from __future__ import annotations

import numpy as np
import torch

_KINDS = ("value", "synonym", "opposite", "broader", "shared", "stands")


def _plain(x):
    """Intention: one tensor as plain numbers, read once. Floats are widened
    to 64-bit so each number is exactly what float() of that element gave."""
    if isinstance(x, torch.Tensor) or hasattr(x, "detach"):
        x = x.detach().cpu()
        return x.numpy() if x.dtype == torch.bool else x.double().numpy()
    return np.asarray(x)


def each_edge_of(book, side: str, min_weight: float = 0.0):
    """Every drawn edge between two names of one book, one at a time, as concept_web gives it.

    Intention: an edge is drawn when its value is at least `min_weight`
    away from 0, or when it stands. Rows are in the same order as the old
    two-loop walk (i, then j > i).
    """
    names = book.train.names
    n = len(names)
    if not n:
        return
    raw = book.table()
    t = {k: _plain(raw[k]) for k in _KINDS}
    order = _plain(book.order.of())
    where = book.order.index
    drawn = (np.abs(t["value"]) >= min_weight) | t["stands"].astype(bool)
    drawn = np.triu(drawn[:n, :n], k=1)
    for i, j in zip(*np.nonzero(drawn)):
        i, j = int(i), int(j)
        a, b = names[i], names[j]
        edge = {
            "source": a,
            "target": b,
            "side": side,
            "value": round(float(t["value"][i, j]), 4),
            "synonym": round(float(t["synonym"][i, j]), 4),
            "opposite": round(float(t["opposite"][i, j]), 4),
            "broader": round(float(t["broader"][i, j]), 4),
            "shared": round(float(t["shared"][i, j]), 1),
            "stands": bool(t["stands"][i, j]),
        }
        if a in where and b in where:
            edge["order"] = round(float(order[where[a], where[b]]), 4)
        yield edge


def edges_of(book, side: str, min_weight: float = 0.0) -> list:
    """Intention: every drawn edge of one book, all at once (each_edge_of, gathered)."""
    return list(each_edge_of(book, side, min_weight))
