# WARP3/projects/behemoth_eye/eye/relations/pair_table.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/pair_table.py
#  Used by   : eye/relations/four_way.py (pair_readings - every relation, for the pairs that have sums);
#              eye/relations/mixes.py (the covariance and correlation of the pairs that have sums);
#              eye/relations/book.py, eye/relations/pair_rows.py, eye/hierarchy/tree.py,
#              eye/concept_web_key.py (reads of one); eye/tests/test_relations_are_read_only_for_pairs_with_sums.py.
#  Uses      : eye/relations/sparse_sums.py (pack, unpack - a row and a column as one key); operator; torch.
#  Description:
#    One table as wide and as tall as every name, held only for the pairs of
#    names that have a number. A pair with no entry reads as nothing (0, or
#    False). It is read the ways a full table was read - one number
#    (`t[i, j]`), one row (`t[i]`), some columns of one row (`t[i, js]`),
#    a block of rows and columns (`block`, `index_select`), its diagonal -
#    and each read costs what the asked pairs hold, never the whole table.
#    `dense()` gives the full table for a small set of names. A table may
#    carry its own diagonal (`diag`): then the number of a name with itself
#    is read from there, whatever the entries say.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of
#    concepts in the end and only a few should be tought or fire at any given
#    time". (2026-12-13 19:44, to the list of what was left not done):
#    "continue".
# ============================================================================
"""A names-by-names table kept only for the pairs that have a number."""
from __future__ import annotations

import operator

import torch

from .sparse_sums import LOW, SHIFT, pack, unpack


def _one(index):
    """Intention: an index that is one whole number, as an int; None when it is anything else."""
    if isinstance(index, bool) or (torch.is_tensor(index) and (index.dim() or index.dtype == torch.bool)):
        return None
    try:
        return operator.index(index)
    except TypeError:  # fault: ok not one whole number - the caller reads it as many, or as a stretch
        return None


class PairTable:
    """A names-by-names table, held as its pairs."""

    def __init__(self, keys: torch.Tensor, vals: torch.Tensor, size: int, diag: torch.Tensor | None = None) -> None:
        """Intention: `keys` are the pairs (a row and a column in one number, sorted), `vals` one number a pair,
        `size` how many names there are, `diag` each name's number with itself when the table keeps that apart."""
        self.keys, self.vals, self.size, self.diag = keys, vals, int(size), diag

    # ---- what a full table says of itself ----------------------------------------------------------------------
    @property
    def shape(self) -> tuple:
        """Intention: as tall and as wide as every name."""
        return (self.size, self.size)

    @property
    def device(self):
        """Intention: where its numbers are held."""
        return self.vals.device

    @property
    def dtype(self):
        """Intention: the kind of number it holds."""
        return self.vals.dtype

    def count(self) -> int:
        """Intention: how many pairs have a number."""
        return int(self.keys.numel())

    def nbytes(self) -> int:
        """Intention: what it takes in memory."""
        held = [self.keys, self.vals] + ([self.diag] if self.diag is not None else [])
        return int(sum(t.numel() * t.element_size() for t in held))

    def with_vals(self, vals: torch.Tensor, diag: torch.Tensor | None = None) -> "PairTable":
        """Intention: another table over the same pairs."""
        return PairTable(self.keys, vals, self.size, diag)

    # ---- reading -----------------------------------------------------------------------------------------------
    def _many(self, index) -> torch.Tensor:
        """Intention: some rows or columns asked for, as whole numbers in one line (a mask gives where it is set)."""
        index = torch.as_tensor(index, device=self.device)
        if index.dtype == torch.bool:
            return index.reshape(-1).nonzero().reshape(-1)
        return index.long().reshape(-1)

    def at(self, rows, cols) -> torch.Tensor:
        """Intention: the number of each asked pair (rows[k], cols[k]) - nothing where a pair has no entry."""
        rows, cols = self._many(rows), self._many(cols)
        out = torch.zeros(rows.numel(), dtype=self.vals.dtype, device=self.device)
        if self.keys.numel() and rows.numel():
            wanted = pack(rows, cols)
            place = torch.searchsorted(self.keys, wanted).clamp(max=self.keys.numel() - 1)
            hit = self.keys[place] == wanted
            out[hit] = self.vals[place[hit]]
        if self.diag is not None:
            same = rows == cols
            out[same] = self.diag[rows[same]].to(out.dtype)
        return out

    def _of_rows(self, rows: torch.Tensor) -> tuple:
        """Intention: every entry of the asked rows, as (which asked row, which entry) - found by where each row's
        keys begin and end in the sorted list, never by going through every pair."""
        low = torch.searchsorted(self.keys, rows << SHIFT)
        high = torch.searchsorted(self.keys, (rows + 1) << SHIFT)
        counts = high - low
        which = torch.repeat_interleave(torch.arange(rows.numel(), device=self.device), counts)
        starts = torch.cumsum(counts, 0) - counts
        inside = torch.arange(int(counts.sum()), device=self.device) - torch.repeat_interleave(starts, counts)
        return which, torch.repeat_interleave(low, counts) + inside

    def block(self, rows=None, cols=None) -> torch.Tensor:
        """Intention: the asked rows by the asked columns as a full table of their own (every row or every column
        when None). It costs the entries of the asked rows, and makes only the block asked for."""
        every = torch.arange(self.size, device=self.device)
        rows_at = every if rows is None else self._many(rows)
        cols_at = every if cols is None else self._many(cols)
        out = torch.zeros(rows_at.numel(), cols_at.numel(), dtype=self.vals.dtype, device=self.device)
        if self.keys.numel() and out.numel():
            if rows is None:
                which, entry_cols = unpack(self.keys)
                vals = self.vals
            else:
                which, entries = self._of_rows(rows_at)
                entry_cols, vals = self.keys[entries] & LOW, self.vals[entries]
            if cols is None:
                out[which, entry_cols] = vals
            else:
                # Intention: a column asked for twice is read once and given twice.
                once, back = torch.unique(cols_at, return_inverse=True)
                place = torch.full((self.size,), -1, dtype=torch.long, device=self.device)
                place[once] = torch.arange(once.numel(), device=self.device)
                found = place[entry_cols]
                keep = found >= 0
                small = torch.zeros(rows_at.numel(), once.numel(), dtype=self.vals.dtype, device=self.device)
                small[which[keep], found[keep]] = vals[keep]
                out = small.index_select(1, back)
        if self.diag is not None and out.numel():
            same = rows_at.unsqueeze(1) == cols_at.unsqueeze(0)
            own = self.diag[rows_at].to(out.dtype).unsqueeze(1).expand_as(out)
            out = torch.where(same, own, out)
        return out

    def index_select(self, dim: int, index) -> torch.Tensor:
        """Intention: the asked rows (dim 0) or columns (dim 1) as a full block - what a full table's index_select
        gave."""
        return self.block(index, None) if int(dim) == 0 else self.block(None, index)

    def diagonal(self) -> torch.Tensor:
        """Intention: each name's number with itself."""
        if self.diag is not None:
            return self.diag
        out = torch.zeros(self.size, dtype=self.vals.dtype, device=self.device)
        rows, cols = unpack(self.keys)
        same = rows == cols
        out[rows[same]] = self.vals[same]
        return out

    def dense(self) -> torch.Tensor:
        """Intention: the whole table in full - for a small set of names."""
        return self.block(None, None)

    def upper(self) -> tuple:
        """Intention: the pairs whose column comes after their row, as (rows, columns, which entries) - in order of
        row, then column."""
        rows, cols = unpack(self.keys)
        keep = cols > rows
        return rows[keep], cols[keep], keep.nonzero().reshape(-1)

    def __getitem__(self, index):
        """Intention: read the ways a full table was read - t[i, j] one number, t[i] one row, t[i, js] some columns
        of one row, t[i, a:b] a stretch of one row, t[:, js] some columns, t[rows] some rows."""
        if isinstance(index, tuple):
            if len(index) != 2:
                raise IndexError("a pair table is read by a row and a column")
            row, col = index
            i, j = _one(row), _one(col)
            if i is not None and j is not None:
                return self.at([i], [j])[0]
            if i is not None:
                if isinstance(col, slice):
                    return self.block([i], None)[0][col]
                cols = self._many(col)
                return self.at(torch.full_like(cols, i), cols)
            if isinstance(row, slice) and row == slice(None):
                return self.block(None, [j])[:, 0] if j is not None else self.block(None, col)
            rows = self._many(row)
            return self.block(rows, [j])[:, 0] if j is not None else self.block(rows, None)[:, col]
        i = _one(index)
        return self.block([i], None)[0] if i is not None else self.block(index, None)

    def raw(self) -> tuple:
        """Intention: what it is made of, for a fingerprint - (its kind and size as text, its bytes as held)."""
        keys = self.keys.detach().cpu().contiguous().numpy()
        vals = self.vals.detach().cpu().contiguous()
        try:
            vals = vals.numpy()
        except TypeError:
            # Intention: a kind numpy has no type for is widened; the same numbers give the same bytes.
            vals = vals.float().numpy()
        said = f"pairs{vals.dtype.str}({self.size}, {self.size}):{keys.shape[0]}"
        return said, keys.tobytes() + vals.tobytes()


def block_of(table, rows, cols) -> torch.Tensor:
    """Intention: the rows-by-columns block of a table, whether it is held in full or as its pairs."""
    if isinstance(table, PairTable):
        return table.block(rows, cols)
    return table[rows][:, cols]
