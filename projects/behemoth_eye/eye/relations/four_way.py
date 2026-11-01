# WARP2/projects/behemoth_eye/eye/relations/four_way.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/relations/four_way.py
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


def _corr(xy: torch.Tensor, c: torch.Tensor, mx: torch.Tensor, my: torch.Tensor,
          vx: torch.Tensor, vy: torch.Tensor) -> torch.Tensor:
    """Intention: a correlation for every two names, 0 where they never shared a look or one never moved."""
    shared = c.clamp(min=1e-12)
    cov = xy / shared - mx.unsqueeze(1) * my.unsqueeze(0)
    spread = (vx.clamp(min=0.0).unsqueeze(1) * vy.clamp(min=0.0).unsqueeze(0)).sqrt()
    out = torch.where((c > 0) & (spread > 1e-12), cov / spread.clamp(min=1e-12), torch.zeros_like(cov))
    return out.clamp(-1.0, 1.0)


def readings(gram) -> dict:
    """Every relation between every two names, as n × n tensors in the gram's name order."""
    p, s = gram.pairwise, gram.single
    count = s["n"].clamp(min=1e-12)
    mi, mn = s["si"] / count, s["sn"] / count
    vi, vn = s["qi"] / count - mi * mi, s["qn"] / count - mn * mn
    c = p["c"]
    same = _corr(p["ii"], c, mi, mi, vi, vi)
    miss = _corr(p["nn"], c, mn, mn, vn, vn)
    cross = _corr(p["in"], c, mi, mn, vi, vn)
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
