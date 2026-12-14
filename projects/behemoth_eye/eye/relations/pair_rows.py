# WARP3/projects/behemoth_eye/eye/relations/pair_rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/pair_rows.py
#  Used by   : eye/relations/web_edges.py (each_edge_of) and eye/concept_web_arrays.py (book_blocks) - the
#              drawn edges of the concept web; eye/hierarchy/summary.py (each_standing) and eye/hierarchy/
#              relations_file.py (each_row_block) - the relations that stand;
#              eye/tests/test_relations_are_read_only_for_pairs_with_sums.py.
#  Uses      : eye/relations/pair_table.py (PairTable); numpy; torch.
#  Description:
#    A relation table walked a name at a time: for each name, the later
#    names it has an edge to (`drawn_rows`) or a standing relation with
#    (`standing_rows`), and those numbers. A table held as its pairs
#    (PairTable) is walked through its pairs alone - what it costs is how
#    many pairs there are. A table held in full is walked as it always was
#    (every row of the full table), so small full tables read the same.
#    Two names with no pair have no edge: they never shared a look, and
#    every number of theirs would be nothing.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of
#    concepts in the end and only a few should be tought or fire at any given
#    time". (2026-11-11 21:31): "It works in chunks of time and not in the
#    moment" - the edges are read and saved in the moment.
# ============================================================================
"""A relation table's edges and standing relations, a name at a time - by its pairs when it is held as pairs."""
from __future__ import annotations

import numpy as np
import torch

from .pair_table import PairTable


def _plain(x):
    """Intention: one tensor as plain numbers, read once. Floats are widened to 64-bit so each number is exactly
    what float() of that element gave (the same rule as web_edges._plain)."""
    if isinstance(x, torch.Tensor) or hasattr(x, "detach"):
        x = x.detach().cpu()
        return x.numpy() if x.dtype == torch.bool else x.double().numpy()
    return np.asarray(x)


def _runs(rows: np.ndarray):
    """Intention: where each row's run begins and ends in a list of rows already in order."""
    if not len(rows):
        return
    starts = np.flatnonzero(np.diff(rows, prepend=rows[0] - 1))
    ends = np.append(starts[1:], len(rows))
    yield from zip(starts.tolist(), ends.tolist())


def drawn_rows(raw: dict, n: int, min_weight: float, kinds: tuple):
    """(i, js, {kind: numbers}) for each name with drawn edges to later names, rows in order, columns in order.

    Intention: an edge is drawn when its value is at least `min_weight` away from 0, or when it stands. The
    numbers are plain (floats widened to 64-bit, "stands" as it is held), not yet rounded.
    Intention (BUILD_LOG 2931): a table held as its pairs is walked through its pairs - only two names that shared
    a look can have an edge. Before, with `min_weight` 0 every two names were drawn: 108 million edges for 14,721
    names (3.6 GB of files rewritten each full save), of which 186,006 pairs had ever shared a look.
    """
    if isinstance(raw["value"], PairTable):
        value, stands = raw["value"], raw["stands"]
        rows, cols, entries = value.upper()
        keep = (value.vals[entries].double().abs() >= min_weight) | stands.at(rows, cols).bool()
        keep &= (rows < n) & (cols < n)
        rows, cols = rows[keep], cols[keep]
        taken = {k: _plain(raw[k].at(rows, cols)) for k in kinds}
        rows_at, cols_at = rows.cpu().numpy(), cols.cpu().numpy()
        for start, end in _runs(rows_at):
            yield int(rows_at[start]), cols_at[start:end], {k: taken[k][start:end] for k in kinds}
        return
    t = {k: _plain(raw[k]) for k in kinds}
    drawn = (np.abs(t["value"]) >= min_weight) | t["stands"].astype(bool)
    drawn = np.triu(drawn[:n, :n], k=1)
    for i in np.flatnonzero(drawn.any(axis=1)):
        i = int(i)
        js = np.flatnonzero(drawn[i])
        yield i, js, {k: t[k][i, js] for k in kinds}


def standing_rows(table: dict, n: int):
    """(i, js, values, shared) for each name that has standing relations with later names, rows in order.

    Intention: a row's standing twos read out at once, as tensors (BUILD_LOG 2749).
    Intention (BUILD_LOG 2931): a table held as its pairs is walked through its pairs; a full table a row at a
    time, as before.
    """
    if isinstance(table["stands"], PairTable):
        stands = table["stands"]
        rows, cols, entries = stands.upper()
        keep = stands.vals[entries].bool() & (rows < n) & (cols < n)
        rows, cols = rows[keep], cols[keep]
        values, shared = table["value"].at(rows, cols), table["shared"].at(rows, cols)
        for start, end in _runs(rows.cpu().numpy()):
            yield int(rows[start]), cols[start:end], values[start:end], shared[start:end]
        return
    for i in range(n):
        js = table["stands"][i, i + 1:].nonzero().flatten() + (i + 1)
        if not len(js):
            continue
        yield i, js, table["value"][i, js], table["shared"][i, js]
