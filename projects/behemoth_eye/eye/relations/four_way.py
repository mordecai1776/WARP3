# WARP3/projects/behemoth_eye/eye/relations/four_way.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/four_way.py
#  Used by   : eye/relations/book.py (RelationBook.table - pair_readings; gap_of - readings of a small
#              block), eye/hierarchy/hierarchy.py (pair_readings of the held-back sums), eye/growth/
#              same_concept.py (readings), eye/tests/test_relations.py, eye/tests/
#              test_relations_are_read_a_band_of_rows_at_a_time.py, eye/tests/
#              test_relations_are_read_only_for_pairs_with_sums.py.
#  Uses      : eye/relations/gram.py (the sums), eye/relations/sparse_sums.py
#              (rows of the pairs kept; pack, unpack), eye/relations/pair_table.py (PairTable); torch.
#  Description:
#    Every relation between every two names, read from the sums at once.
#    `readings` gives them as full tables (names by names), worked a band of
#    rows at a time (BUILD_LOG 2930) - for a small block of names.
#    `pair_readings` gives the very same numbers held only for the pairs
#    that have sums (BUILD_LOG 2931): two names never written together have
#    no relation, and no table as wide as every name squared is made to say
#    so.
#    Two names A and B are compared four ways, each a correlation over the
#    looks they shared:
#      * A is  with B is      — they are on in the same places;
#      * A not with B not     — they are off in the same places;
#      * A is  with B not     — one is on where the other is off;
#      * A not with B is      — the other half of that.
#    From these:
#      * synonym  = the first two together;
#      * opposite = the last two together;
#      * value    = synonym less opposite, halved: -1 (opposite) .. 1 (same).
#        Every relation is a weight, never a label — a weighted opposite is
#        just a value below 0;
#      * broader  = how much of B's "is" A covers, less how much of A's "is"
#        B covers: above 0, A is the broader;
#      * shared   = the looks they shared (the evidence), and
#      * stands   = whether the value is further from 0 than its own
#        standard error (1 / √shared) — a relation measured, not guessed.
#  User intention (Andrew, 2026-09-25): "what does it do to derive
#    opposites and we need to be able to do combined opposites and weighted
#    opposites as well along with synonyms and other differentiations".
# ============================================================================
"""Synonym, opposite, broader and their weight, for every two names, from the sums."""
from __future__ import annotations

import torch

from .pair_table import PairTable
from .sparse_sums import pack, unpack


def _corr(xy: torch.Tensor, c: torch.Tensor, sx: torch.Tensor, sy: torch.Tensor,
          qx: torch.Tensor, qy: torch.Tensor, nx: torch.Tensor, ny: torch.Tensor) -> torch.Tensor:
    """Intention (BUILD_LOG 2847; Closes 2751): exact Pearson correlation on the consistent joint support
    N = max(c, nx, ny) for every two names, with Empirical Bayes shrinkage c / (c + 1).
    Before, xy / c (shared looks only) was mixed with marginal means/variances over all looks n (n >> c),
    violating Cauchy-Schwarz and clamping 258k/361k live concept_web rows to exact +-0.5 / +-0.25. On the
    joint support N, all five sums (xy, sx, sy, qx, qy) share the exact same denominator, so |r| <= 1 holds
    mathematically without clamp saturation, and reduces identically to standard Pearson when c == nx == ny."""
    denom = torch.maximum(c, torch.maximum(nx.unsqueeze(1), ny.unsqueeze(0))).clamp(min=1e-12)
    mx = sx.unsqueeze(1) / denom
    my = sy.unsqueeze(0) / denom
    vx = (qx.unsqueeze(1) / denom - mx * mx).clamp(min=0.0)
    vy = (qy.unsqueeze(0) / denom - my * my).clamp(min=0.0)
    cov = xy / denom - mx * my
    spread = (vx * vy).sqrt()
    shrink = c / (c + 1.0)
    out = torch.where((c > 0) & (spread > 1e-12), (cov / spread.clamp(min=1e-12)) * shrink, torch.zeros_like(cov))
    return out.clamp(-1.0, 1.0)


# Intention (BUILD_LOG 2930): how many table places one band of rows holds - a band's temporaries (about twenty-five
# tables this size) stay near 200 MB whatever the number of names.
BAND_POINTS = 2_000_000


def _band(p, key: str, a: int, b: int, size: int, columns: bool = False) -> torch.Tensor:
    """Intention (BUILD_LOG 2930): rows a..b of one pairwise sum as a (b - a) x size table - or, with `columns`, rows
    a..b of its transpose (the sum's columns a..b, turned). Read from the pairs kept (relations/sparse_sums.py), so the
    full table is never built; a plain dict of full tables (older grams, tests) is sliced as it is."""
    if not hasattr(p, "entries"):
        table = p[key]
        return table[:, a:b].T if columns else table[a:b]
    from .sparse_sums import SHIFT, unpack
    keys, vals = p.entries()
    v = vals[p.keys.index(key)]
    out = torch.zeros(b - a, size, device=v.device)
    if not keys.numel():
        return out
    rows, cols = unpack(keys)
    if columns:
        pick = (cols >= a) & (cols < b) & (rows < size)
        out[cols[pick] - a, rows[pick]] = v[pick]
    else:
        edges = torch.tensor([a << SHIFT, b << SHIFT], dtype=torch.long, device=keys.device)
        low, high = torch.searchsorted(keys, edges).tolist()
        r, c, w = rows[low:high], cols[low:high], v[low:high]
        pick = c < size
        out[r[pick] - a, c[pick]] = w[pick]
    return out


def readings(gram) -> dict:
    """Every relation between every two names, as n x n tensors in the gram's name order.

    Intention (BUILD_LOG 2930): worked a band of rows at a time - the same numbers, operation for operation, as
    working the whole table at once, but the sums are read only for the band and the many full-size temporaries of
    the correlations are never all held. Before, the save built every sum as a full table and about ten full-size
    temporaries per correlation: at 14,722 names the learn_depth and teach_eye_what_was_made children died there
    (exit 3221225477, peak 14.5 GB, 2026-12-14 01:50Z and 02:31Z). What is left at full size is the answer itself.
    """
    p, s = gram.pairwise, gram.single
    size = len(gram.names)
    n, si, sn, qi, qn = s["n"], s["si"], s["sn"], s["qi"], s["qn"]
    qi_kept = qi.clamp(min=1e-12)
    device = si.device
    step = max(1, BAND_POINTS // max(size, 1))
    out = None
    for a in range(0, size, step):
        b = min(size, a + step)
        c = _band(p, "c", a, b, size)
        c_t = _band(p, "c", a, b, size, columns=True)
        same = _corr(_band(p, "ii", a, b, size), c, si[a:b], si, qi[a:b], qi, n[a:b], n)
        miss = _corr(_band(p, "nn", a, b, size), c, sn[a:b], sn, qn[a:b], qn, n[a:b], n)
        cross = _corr(_band(p, "in", a, b, size), c, si[a:b], sn, qi[a:b], qn, n[a:b], n)
        # Intention: rows a..b of cross turned - the same correlation with the two sides' roles swapped.
        cross_t = _corr(_band(p, "in", a, b, size, columns=True), c_t, sn[a:b], si, qn[a:b], qi, n[a:b], n)
        synonym = (same + miss) / 2.0
        opposite = (cross + cross_t) / 2.0
        value = (synonym - opposite) / 2.0
        covered = _band(p, "ii", a, b, size) / qi_kept.unsqueeze(0)
        covered_t = _band(p, "ii", a, b, size, columns=True) / qi_kept[a:b].unsqueeze(1)
        broader = (covered - covered_t).clamp(-1.0, 1.0)
        error = 1.0 / c.clamp(min=1e-12).sqrt()
        stands = (c > 0) & (value.abs() > error)
        here = torch.arange(b - a, device=device)
        for m in (value, synonym, opposite, broader):
            m[here, here + a] = 0.0
        stands[here, here + a] = False
        if out is None:
            out = {k: torch.zeros(size, size, dtype=value.dtype, device=device)
                   for k in ("value", "synonym", "opposite", "broader")}
            out["shared"] = torch.zeros(size, size, dtype=c.dtype, device=device)
            out["stands"] = torch.zeros(size, size, dtype=torch.bool, device=device)
        for k, m in (("value", value), ("synonym", synonym), ("opposite", opposite), ("broader", broader),
                     ("shared", c), ("stands", stands)):
            out[k][a:b] = m
    if out is None:
        empty = torch.zeros(0, 0, device=device)
        out = {"value": empty, "synonym": empty.clone(), "opposite": empty.clone(), "broader": empty.clone(),
               "shared": empty.clone(), "stands": torch.zeros(0, 0, dtype=torch.bool, device=device)}
    return out


def _corr_at(xy: torch.Tensor, c: torch.Tensor, sx: torch.Tensor, sy: torch.Tensor,
             qx: torch.Tensor, qy: torch.Tensor, nx: torch.Tensor, ny: torch.Tensor) -> torch.Tensor:
    """Intention (BUILD_LOG 2931): `_corr` for a list of pairs - every sum given once a pair (the first name's as
    x, the second's as y). The same steps on the same numbers as `_corr` takes for that cell of its full table, so
    each pair reads the very same."""
    denom = torch.maximum(c, torch.maximum(nx, ny)).clamp(min=1e-12)
    mx = sx / denom
    my = sy / denom
    vx = (qx / denom - mx * mx).clamp(min=0.0)
    vy = (qy / denom - my * my).clamp(min=0.0)
    cov = xy / denom - mx * my
    spread = (vx * vy).sqrt()
    shrink = c / (c + 1.0)
    out = torch.where((c > 0) & (spread > 1e-12), (cov / spread.clamp(min=1e-12)) * shrink, torch.zeros_like(cov))
    return out.clamp(-1.0, 1.0)


def _sums_at(keys: torch.Tensor, vals: torch.Tensor, wanted: torch.Tensor) -> torch.Tensor:
    """Intention: the kept sums of each wanted pair (one row a sum), nothing where a pair has none."""
    out = torch.zeros(vals.shape[0], wanted.numel(), dtype=vals.dtype, device=vals.device)
    if keys.numel() and wanted.numel():
        place = torch.searchsorted(keys, wanted).clamp(max=keys.numel() - 1)
        hit = keys[place] == wanted
        out[:, hit] = vals[:, place[hit]]
    return out


def pair_readings(gram) -> dict:
    """Every relation between every two names that have sums, each kind a PairTable in the gram's name order.

    Intention (BUILD_LOG 2931; Andrew 2026-12-13 11:21: "It should have millions of concepts in the end and only a
    few should be tought or fire at any given time"): THE SAME NUMBERS AS `readings`, ONLY WHERE THERE ARE ANY.
    `readings` makes six tables as wide as every name squared, with as many again while it works - 14,721 names
    took 14.5 GB and ended the Eye's save (learn_depth, 2026-12-14 01:50Z) - when only 186,006 of those 216,707,841
    twos had ever been written together (measured on the live Eye the same night). Two names never written
    together read 0 on every kind in the full table; here they have no entry. A pair kept one way round only is
    read both ways (its other way round reads from nothing, as the full table read it).
    A gram whose sums are full tables (not kept as pairs) is read by `readings`.
    """
    p, s = gram.pairwise, gram.single
    if not hasattr(p, "entries"):
        return readings(gram)
    size = len(gram.names)
    keys, vals = p.entries()
    rows, cols = unpack(keys)
    both = torch.unique(torch.cat([keys, pack(cols, rows)]))
    a, b = unpack(both)
    order = {k: at for at, k in enumerate(p.keys)}
    here = _sums_at(keys, vals, both)
    back = _sums_at(keys, vals, pack(b, a))
    ii, c = here[order["ii"]], here[order["c"]]
    n, si, sn, qi, qn = s["n"], s["si"], s["sn"], s["qi"], s["qn"]
    same = _corr_at(ii, c, si[a], si[b], qi[a], qi[b], n[a], n[b])
    miss = _corr_at(here[order["nn"]], c, sn[a], sn[b], qn[a], qn[b], n[a], n[b])
    cross = _corr_at(here[order["in"]], c, si[a], sn[b], qi[a], qn[b], n[a], n[b])
    crossed = _corr_at(back[order["in"]], back[order["c"]], si[b], sn[a], qi[b], qn[a], n[b], n[a])
    synonym = (same + miss) / 2.0
    opposite = (cross + crossed) / 2.0
    value = (synonym - opposite) / 2.0
    wide = qi.clamp(min=1e-12)
    broader = (ii / wide[b] - back[order["ii"]] / wide[a]).clamp(-1.0, 1.0)
    error = 1.0 / c.clamp(min=1e-12).sqrt()
    stands = (c > 0) & (value.abs() > error)
    own = a == b
    for m in (value, synonym, opposite, broader):
        m.masked_fill_(own, 0.0)
    stands.masked_fill_(own, False)
    made = {"value": value, "synonym": synonym, "opposite": opposite, "broader": broader, "shared": c,
            "stands": stands}
    return {kind: PairTable(both, numbers, size) for kind, numbers in made.items()}
