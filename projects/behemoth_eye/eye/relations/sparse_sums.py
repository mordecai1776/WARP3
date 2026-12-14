# WARP3/projects/behemoth_eye/eye/relations/sparse_sums.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/sparse_sums.py
#  Used by   : eye/relations/gram.py (Gram.pairwise - the sums every two names keep together);
#              eye/tests/test_relations_grow_only_with_what_fires_together.py.
#  Uses      : threading; torch.
#  Description:
#    The sums two names keep together, held only for the two names that were
#    ever written together. Each entry is one pair of names (a row and a
#    column, packed in one whole number) and its four sums (is with is, is
#    with is not, is not with is not, looks shared). A pair never written has
#    no entry and costs nothing; nothing here grows with how many names there
#    are, only with how many pairs fired together. New entries go to a small
#    sorted "fresh" list and are merged into the main sorted list once the
#    fresh list has grown to the square root of the main one - where merging
#    and searching cost about the same. Read back, the sums can be given as a
#    full table for a set of names (`dense`), or as a smaller store of their
#    own (`block`). `mirror` gives a pair kept one way round only its other
#    way round (BUILD_LOG 2931).
#  User intention (Andrew, 2026-12-13 11:21): "And when it learns something it
#    should learn that concept and its chain and run it a layer at a time. It
#    should have millions of concepts in the end and only a few should be
#    tought or fire at any given time".
# ============================================================================
"""The sums of every two names that fired together - and of no other two."""
from __future__ import annotations

import threading

import torch

# Intention: a row and a column packed in one int64 - the column in the low half. # fault: ok names are numbered
# below 2**32 (four billion), far past the millions Andrew named; the packing is how one number holds both.
SHIFT = 32
LOW = (1 << SHIFT) - 1


def pack(rows: torch.Tensor, cols: torch.Tensor) -> torch.Tensor:
    """Intention: two name numbers as one key."""
    return (rows.long() << SHIFT) | cols.long()


def unpack(keys: torch.Tensor) -> tuple:
    """Intention: a key back to its row and column."""
    return keys >> SHIFT, keys & LOW


class SparseSums:
    """Sums kept only for the pairs of names written together."""

    def __init__(self, keys: tuple, device: str = "cpu", size_of=None) -> None:
        """Intention: no pair yet. `keys` names the sums each pair keeps; `size_of` says how many names there are now
        (for full tables), read when asked, never stored."""
        self.keys = tuple(keys)
        self.device = str(device) or "cpu"
        self.size_of = size_of or (lambda: 0)
        self.main_key = torch.zeros(0, dtype=torch.long, device=self.device)
        self.main_val = torch.zeros(len(self.keys), 0, device=self.device)
        self.fresh_key = torch.zeros(0, dtype=torch.long, device=self.device)
        self.fresh_val = torch.zeros(len(self.keys), 0, device=self.device)
        # Intention: held while sums change, so nothing reads them half written (the same use the spilled tables had).
        self.busy = threading.RLock()

    # ---- writing ------------------------------------------------------------------------------------------------
    def add(self, rows: torch.Tensor, cols: torch.Tensor, amounts: torch.Tensor) -> None:
        """Intention: amounts (one row per sum key, one column per pair) added to the pairs (rows, cols); a pair seen
        for the first time gets its entry here and nowhere before."""
        if rows.numel() == 0:
            return
        with self.busy:
            keys = pack(rows.reshape(-1).to(self.device), cols.reshape(-1).to(self.device))
            amounts = amounts.reshape(len(self.keys), -1).float().to(self.device)
            keys, inverse = torch.unique(keys, sorted=True, return_inverse=True)
            vals = torch.zeros(len(self.keys), len(keys), device=self.device).index_add_(1, inverse, amounts)
            left = self._add_into("main", keys, vals)
            left_keys, left_vals = keys[left], vals[:, left]
            left = self._add_into("fresh", left_keys, left_vals)
            if bool(left.any()):
                self.fresh_key = torch.cat([self.fresh_key, left_keys[left]])
                self.fresh_val = torch.cat([self.fresh_val, left_vals[:, left]], dim=1)
                order = torch.argsort(self.fresh_key)
                self.fresh_key, self.fresh_val = self.fresh_key[order], self.fresh_val[:, order]
            # Intention: merged once the fresh list is as long as the square root of the main one - each add then
            # costs a search in each list, and a merge is paid for by the adds before it.
            if self.fresh_key.numel() ** 2 > self.main_key.numel():
                self._merge()

    def _add_into(self, which: str, keys: torch.Tensor, vals: torch.Tensor) -> torch.Tensor:
        """Intention: amounts for keys already in one list added there; the mask of keys that were not."""
        have = getattr(self, f"{which}_key")
        if have.numel() == 0 or keys.numel() == 0:
            return torch.ones(keys.numel(), dtype=torch.bool, device=self.device)
        at = torch.searchsorted(have, keys).clamp(max=have.numel() - 1)
        hit = have[at] == keys
        if bool(hit.any()):
            getattr(self, f"{which}_val")[:, at[hit]] += vals[:, hit]
        return ~hit

    def _merge(self) -> None:
        """Intention: the fresh entries joined to the main ones, kept sorted (no key is in both lists)."""
        keys = torch.cat([self.main_key, self.fresh_key])
        vals = torch.cat([self.main_val, self.fresh_val], dim=1)
        order = torch.argsort(keys)
        self.main_key, self.main_val = keys[order], vals[:, order]
        self.fresh_key = self.fresh_key[:0]
        self.fresh_val = self.fresh_val[:, :0]

    # ---- reading ------------------------------------------------------------------------------------------------
    def entries(self) -> tuple:
        """Intention: every pair kept and its sums, as (keys sorted, values) - one list."""
        with self.busy:
            if self.fresh_key.numel():
                self._merge()
            return self.main_key, self.main_val

    def count(self) -> int:
        """Intention: how many pairs have sums."""
        return int(self.main_key.numel() + self.fresh_key.numel())

    def nbytes(self) -> int:
        """Intention: what the sums take in memory."""
        return int(sum(t.numel() * t.element_size() for t in (self.main_key, self.main_val, self.fresh_key,
                                                             self.fresh_val)))

    def _places(self, at: torch.Tensor) -> tuple:
        """Intention: the entries whose row and column are both among `at`, and their places in at's order."""
        keys, vals = self.entries()
        rows, cols = unpack(keys)
        size = int(max(self.size_of(), int(rows.max()) + 1 if rows.numel() else 0,
                       int(cols.max()) + 1 if cols.numel() else 0, int(at.max()) + 1 if at.numel() else 0))
        place = torch.full((size,), -1, dtype=torch.long, device=self.device)
        place[at.to(self.device)] = torch.arange(at.numel(), device=self.device)
        r, c = place[rows], place[cols]
        inside = (r >= 0) & (c >= 0)
        return r[inside], c[inside], vals[:, inside]

    def row(self, at: int) -> list:
        """Intention (BUILD_LOG 2925): the columns one row has sums with - who was written together with one name -
        found by where its keys begin and end in the sorted list, never by going through every pair."""
        keys, _ = self.entries()
        if not keys.numel():
            return []
        edges = torch.tensor([int(at) << SHIFT, (int(at) + 1) << SHIFT], dtype=torch.long, device=self.device)
        low, high = torch.searchsorted(keys, edges).tolist()
        return (keys[low:high] & LOW).tolist()

    def dense(self, key: str, at: torch.Tensor | None = None) -> torch.Tensor:
        """Intention: one sum as a full table over `at` (every name when None) - for reading a set of names."""
        at = torch.arange(self.size_of(), device=self.device) if at is None else at.to(self.device)
        out = torch.zeros(at.numel(), at.numel(), device=self.device)
        r, c, vals = self._places(at)
        out[r, c] = vals[self.keys.index(key)]
        return out

    def block(self, at: torch.Tensor, size_of=None) -> "SparseSums":
        """Intention: the sums among `at` only, renumbered to at's order, as a store of their own."""
        out = SparseSums(self.keys, self.device, size_of or (lambda: int(at.numel())))
        r, c, vals = self._places(at)
        keys = pack(r, c)
        order = torch.argsort(keys)
        out.main_key, out.main_val = keys[order], vals[:, order].clone()
        return out

    def drop_names(self, bad: torch.Tensor) -> None:
        """Intention: every entry of the names marked bad taken out (their sums start over)."""
        with self.busy:
            keys, vals = self.entries()
            rows, cols = unpack(keys)
            keep = ~(bad[rows] | bad[cols]) if keys.numel() else torch.zeros(0, dtype=torch.bool)
            self.main_key, self.main_val = keys[keep], vals[:, keep]

    def mirror(self, same: tuple) -> int:
        """Intention (BUILD_LOG 2931): a pair kept one way round only is given its other way round, with the sums
        named in `same` - the sums that are the same both ways round by what they are (how much both were on, how
        much both were off, the looks they shared). Its other sums start from nothing. How many pairs were given.

        Every write puts in both ways round at once, so this finds nothing in sums written here. It mends sums
        read back from the old full tables (BUILD_LOG 2922), where a pair's way round whose is and is-not sums
        were all nothing was not taken - and with it went the looks the two shared: 26,771 of the live Eye's
        185,921 pairs (measured 2026-12-14), which then read as never seen together from one side."""
        with self.busy:
            keys, vals = self.entries()
            if not keys.numel():
                return 0
            rows, cols = unpack(keys)
            back = pack(cols, rows)
            place = torch.searchsorted(keys, back).clamp(max=keys.numel() - 1)
            alone = keys[place] != back
            given = int(alone.sum())
            if not given:
                return 0
            new = torch.zeros(len(self.keys), given, dtype=vals.dtype, device=self.device)
            for key in same:
                at = self.keys.index(key)
                new[at] = vals[at, alone]
            keys = torch.cat([keys, back[alone]])
            vals = torch.cat([vals, new], dim=1)
            order = torch.argsort(keys)
            self.main_key, self.main_val = keys[order], vals[:, order]
            return given

    def unreadable_rows(self, size: int) -> torch.Tensor:
        """Intention: the names (as a mask of `size`) in any entry whose sums are not all numbers."""
        keys, vals = self.entries()
        bad = torch.zeros(size, dtype=torch.bool, device=self.device)
        if keys.numel():
            spoiled = ~torch.isfinite(vals).all(dim=0)
            rows, cols = unpack(keys[spoiled])
            bad[rows] = True
            bad[cols] = True
        return bad

    # ---- keeping ------------------------------------------------------------------------------------------------
    def kept(self) -> dict:
        """Intention: the sums as plain data on the CPU - the keys and one row of values per sum."""
        keys, vals = self.entries()
        # Intention (BUILD_LOG 2924): with no pair, no tensor is kept at all - only the sums' names. An empty tensor
        # can sit at the same address as another empty one of another type (after a read-back, a pick, or the tensor
        # book's own reading), and torch then refuses to save them together ("view the same data as different
        # types") - measured on an Eye file read back from the book and written again with a side that had no pairs.
        if not keys.numel():
            return {"sums": list(self.keys)}
        return {"key": keys.detach().cpu(), "val": vals.detach().cpu(), "sums": list(self.keys)}

    def take(self, kept: dict) -> None:
        """Intention: sums kept by `kept` read back, exactly."""
        if "key" not in kept:
            return
        keys = kept["key"].long().to(self.device)
        vals = kept["val"].float().to(self.device)
        order = torch.argsort(keys)
        self.main_key, self.main_val = keys[order], vals[:, order]

    def take_where(self, tables: dict, keys: torch.Tensor) -> None:
        """Intention: from old full tables, only the given pairs' sums kept (the rest were never written together)."""
        rows, cols = unpack(keys.long())
        vals = torch.stack([tables[k].float().to(self.device)[rows, cols] for k in self.keys]) if keys.numel() \
            else torch.zeros(len(self.keys), 0, device=self.device)
        order = torch.argsort(keys)
        self.main_key, self.main_val = keys.long().to(self.device)[order], vals[:, order]

    # ---- the mapping the readers use ---------------------------------------------------------------------------
    def __getitem__(self, key: str) -> torch.Tensor:
        """Intention: one sum as the full table over every name - what the whole-table readers read."""
        return self.dense(key)

    def items(self):
        """Intention: each sum and its full table."""
        return [(k, self.dense(k)) for k in self.keys]

    def values(self):
        """Intention: each sum's full table."""
        return [self.dense(k) for k in self.keys]

    def __iter__(self):
        """Intention: the sum names."""
        return iter(self.keys)

    def __len__(self) -> int:
        """Intention: how many sums each pair keeps."""
        return len(self.keys)
