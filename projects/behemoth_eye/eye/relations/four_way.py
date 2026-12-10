# WARP3/projects/behemoth_eye/eye/relations/four_way.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/four_way.py
#  Used by   : eye/relations/book.py (RelationBook.table, gap), eye/tests/
#              test_relations.py.
#  Uses      : eye/relations/gram.py (the sums); torch.
#  Description:
#    Every relation between every two names, read from the sums at once.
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


def readings(gram) -> dict:
    """Every relation between every two names, as n × n tensors in the gram's name order."""
    p, s = gram.pairwise, gram.single
    n = s["n"]
    c = p["c"]
    same = _corr(p["ii"], c, s["si"], s["si"], s["qi"], s["qi"], n, n)
    miss = _corr(p["nn"], c, s["sn"], s["sn"], s["qn"], s["qn"], n, n)
    cross = _corr(p["in"], c, s["si"], s["sn"], s["qi"], s["qn"], n, n)
    synonym = (same + miss) / 2.0
    opposite = (cross + cross.T) / 2.0
    value = (synonym - opposite) / 2.0
    qi = s["qi"].clamp(min=1e-12)
    covered = p["ii"] / qi.unsqueeze(0)
    broader = (covered - covered.T).clamp(-1.0, 1.0)
    error = 1.0 / c.clamp(min=1e-12).sqrt()
    stands = (c > 0) & (value.abs() > error)
    eye = torch.eye(len(gram.names), dtype=torch.bool, device=value.device)
    for m in (value, synonym, opposite, broader):
        m.masked_fill_(eye, 0.0)
    stands.masked_fill_(eye, False)
    return {"value": value, "synonym": synonym, "opposite": opposite, "broader": broader,
            "shared": c, "stands": stands}
