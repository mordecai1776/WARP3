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
#    Each row's drawn twos are read at once (BUILD_LOG 2751).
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
    Intention (BUILD_LOG 2751): each row's drawn twos are read at once
    (tolist), not one number at a time - 13.2M edges made concept_web.json's
    part 168-206 s of every save (save_phases.jsonl 2026-12-06). tolist gives
    the same Python floats float() of each element gave, so the same edges.
    """
    names = book.train.names
    n = len(names)
    if not n:
        return
    raw = book.table()
    t = {k: _plain(raw[k]) for k in _KINDS}
    order = _plain(book.order.of())
    where = book.order.index
    # Intention: each name's place in the order table, -1 where it has none (then the edge has no "order").
    place = np.array([where[a] if a in where else -1 for a in names], dtype=np.int64)
    drawn = (np.abs(t["value"]) >= min_weight) | t["stands"].astype(bool)
    drawn = np.triu(drawn[:n, :n], k=1)
    for i in np.flatnonzero(drawn.any(axis=1)):
        i = int(i)
        js = np.flatnonzero(drawn[i])
        a = names[i]
        cols = {k: t[k][i, js].tolist() for k in _KINDS}
        pa = int(place[i])
        if pa >= 0:
            pbs = place[js]
            has = (pbs >= 0).tolist()
            ords = order[pa, np.where(pbs >= 0, pbs, 0)].tolist()
        else:
            has = None
        for at, j in enumerate(js.tolist()):
            b = names[j]
            edge = {
                "source": a,
                "target": b,
                "side": side,
                "value": round(cols["value"][at], 4),
                "synonym": round(cols["synonym"][at], 4),
                "opposite": round(cols["opposite"][at], 4),
                "broader": round(cols["broader"][at], 4),
                "shared": round(cols["shared"][at], 1),
                "stands": bool(cols["stands"][at]),
            }
            if has is not None and has[at]:
                edge["order"] = round(float(ords[at]), 4)
            yield edge


def edges_of(book, side: str, min_weight: float = 0.0) -> list:
    """Intention: every drawn edge of one book, all at once (each_edge_of, gathered)."""
    return list(each_edge_of(book, side, min_weight))
