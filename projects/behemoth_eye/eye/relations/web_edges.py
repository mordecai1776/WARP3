# WARP3/projects/behemoth_eye/eye/relations/web_edges.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/web_edges.py
#  Used by   : eye/concept_web_parts.py (WebParts.edges); eye/tests.
#  Uses      : eye/relations/pair_rows.py (drawn_rows - the drawn twos, a name at a time); numpy, torch.
#  Description:
#    The edges of the Eye's concept web, for one relation book.
#    Each reading (value, synonym, opposite, broader, shared, stands, and
#    the load order) is read out of its tensor ONCE as plain numbers, and
#    only the twos that are drawn are visited. The old way read every
#    number of every two, one tensor index at a time, and held the runner
#    for more than two minutes after a child (stuck_stacks 2026-11-05
#    23:50:47, eye.py line 773). Same edges, same numbers, same order.
#    Each row's drawn twos are read at once (BUILD_LOG 2751). A book whose
#    table is held as its pairs is walked through its pairs alone (BUILD_LOG
#    2931): two names that never shared a look have no edge.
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

from .pair_rows import drawn_rows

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
    order = _plain(book.order.of())
    where = book.order.index
    # Intention: each name's place in the order table, -1 where it has none (then the edge has no "order").
    place = np.array([where[a] if a in where else -1 for a in names], dtype=np.int64)
    # Intention (BUILD_LOG 2931): the drawn twos come a name at a time from pair_rows.drawn_rows - through the
    # table's pairs when it is held as pairs, so two names that never shared a look have no edge.
    for i, js, t in drawn_rows(raw, n, min_weight, _KINDS):
        a = names[i]
        # Intention (BUILD_LOG 2842): vectorize rounding per row in NumPy instead of 6 Python round() calls per edge
        # (~318M round() calls on 53M edges), preserving identical float values and order.
        val_col = np.round(t["value"], 4).tolist()
        syn_col = np.round(t["synonym"], 4).tolist()
        opp_col = np.round(t["opposite"], 4).tolist()
        brd_col = np.round(t["broader"], 4).tolist()
        shr_col = np.round(t["shared"], 1).tolist()
        std_col = t["stands"].astype(bool).tolist()
        pa = int(place[i])
        if pa >= 0:
            pbs = place[js]
            has = (pbs >= 0).tolist()
            ords = np.round(order[pa, np.where(pbs >= 0, pbs, 0)].astype(np.float64), 4).tolist()
        else:
            has = None
            ords = None
        for at, j in enumerate(js.tolist()):
            edge = {
                "source": a,
                "target": names[j],
                "side": side,
                "value": val_col[at],
                "synonym": syn_col[at],
                "opposite": opp_col[at],
                "broader": brd_col[at],
                "shared": shr_col[at],
                "stands": std_col[at],
            }
            if has is not None and has[at]:
                edge["order"] = ords[at]
            yield edge


def edges_of(book, side: str, min_weight: float = 0.0) -> list:
    """Intention: every drawn edge of one book, all at once (each_edge_of, gathered)."""
    return list(each_edge_of(book, side, min_weight))
