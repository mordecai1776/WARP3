# WARP2/projects/behemoth_eye/eye/relations/mixes.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/relations/mixes.py
#  Used by   : eye/relations/book.py (RelationBook.mix), eye/tests/
#              test_relations.py.
#  Uses      : eye/relations/gram.py (the sums); torch.
#  Description:
#    COMBINED AND WEIGHTED RELATIONS. A name's strength can be explained as
#    a weighted mix of other names' strengths, with weights above and below
#    0 — cold = -1 × hot; lukewarm = ½ hot + ½ cold; "nearly X" = X less a
#    little of Y. The mix is found from the sums alone: every name's signed
#    strength correlated with every other's, then names are added one at a
#    time, each the one that explains most of what is still unexplained.
#    PROVEN, NOT CAPPED: a name joins the mix only while the mix explains
#    more of the held-back looks than it did without it. When a new name
#    stops helping on looks it never learned from, the mix is done — there
#    is no set number of parts.
#    The opposite of a mix is every part at the opposite weight
#    (`opposite_of`).
#    COMBINATIONS OF MODELS: the target can itself be a combination of
#    names with weights ({hot: 1, warm: 0.5}, or a whole group), read as one
#    weighted signal (`combined_corr`); and any two combinations can be
#    compared (`between`) — synonym above 0, opposite below — all from the
#    same sums.
#  User intention (Andrew, 2026-09-25): "we need to be able to do combined
#    opposites and weighted opposites as well along with synonyms and other
#    differentiations in all sorts of combinations." (2026-09-25) "it should
#    be able to do this with combinations of models as well".
# ============================================================================
"""A name as a weighted mix of others, with plus and minus weights, proven on held-back looks."""
from __future__ import annotations

import torch


def signed_cov(gram) -> tuple:
    """Intention: every two names' whole strengths (is less is not) — their covariance over the looks they shared, and where they shared any."""
    p, s = gram.pairwise, gram.single
    count = s["n"].clamp(min=1e-12)
    m = (s["si"] - s["sn"]) / count
    v = ((s["qi"] + s["qn"]) / count - m * m).clamp(min=0.0)
    ss = p["ii"] + p["nn"] - p["in"] - p["in"].T
    c = p["c"]
    cov = torch.where(c > 0, ss / c.clamp(min=1e-12) - m.unsqueeze(1) * m.unsqueeze(0), torch.zeros_like(ss))
    cov = cov.double()
    cov.diagonal().copy_(v.double())
    return cov, c > 0


def signed_corr(gram) -> torch.Tensor:
    """Intention: the correlation of every two names' whole strengths over the looks they shared."""
    cov, _ = signed_cov(gram)
    d = cov.diagonal().clamp(min=0.0).sqrt()
    spread = torch.outer(d, d)
    r = torch.where(spread > 1e-12, cov / spread.clamp(min=1e-12), torch.zeros_like(cov)).clamp(-1.0, 1.0)
    r.fill_diagonal_(1.0)
    return r.float()


def as_combination(target) -> dict:
    """Intention: a name, or a combination of names with weights ({name: weight}), as one combination."""
    if isinstance(target, dict):
        return {str(k): float(v) for k, v in target.items() if float(v) != 0.0}
    return {str(target): 1.0}


def combined_corr(gram, target) -> torch.Tensor:
    """How every name goes with a combination of names — the combination read as one weighted signal.

    Intention: COMBINATIONS OF MODELS. A combination (hot + ½ warm, or a
    whole group) is the weighted sum of its members' strengths; its
    correlation with every name comes from the same sums, so any
    combination can be compared with anything without seeing a look again.
    A name the gram never saw counts as nothing. Zeros when the combination
    never moved.
    """
    cov, _ = signed_cov(gram)
    combo = as_combination(target)
    w = torch.zeros(len(gram.names), dtype=torch.float64, device=cov.device)
    for name, weight in combo.items():
        if name in gram.index:
            w[gram.index[name]] = weight
    var = float(w @ cov @ w)
    d = cov.diagonal().clamp(min=0.0).sqrt()
    if var <= 1e-12:
        return torch.zeros(len(gram.names), dtype=torch.float64, device=cov.device)
    out = (cov @ w) / (var ** 0.5 * d.clamp(min=1e-12))
    return torch.where(d > 1e-12, out, torch.zeros_like(out)).clamp(-1.0, 1.0)


def between(gram, a, b) -> float:
    """Intention: how one combination goes with another, -1 (opposite) .. 1 (the same), from the sums alone."""
    cov, _ = signed_cov(gram)
    vecs = []
    for target in (a, b):
        w = torch.zeros(len(gram.names), dtype=torch.float64, device=cov.device)
        for name, weight in as_combination(target).items():
            if name in gram.index:
                w[gram.index[name]] = weight
        vecs.append(w)
    wa, wb = vecs
    va, vb = float(wa @ cov @ wa), float(wb @ cov @ wb)
    if va <= 1e-12 or vb <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, float(wa @ cov @ wb) / (va * vb) ** 0.5))


def _weights(r: torch.Tensor, parts: list, t: torch.Tensor, noise: float) -> torch.Tensor:
    """The mix weights that best explain the target from these parts (least squares on correlations).

    Intention: ONLY WHAT THE LOOKS CAN TELL APART. A correlation read from n
    looks is only known to about 1/√n; any direction of the parts that is
    weaker than that is noise, and solving along it gives weights without
    end (measured on the real Eye, 2026-09-26). So the solve drops every
    direction below `noise` — the looks' own error, not a set number.
    """
    a = r[parts][:, parts].double()
    b = t[parts].double()
    values, vectors = torch.linalg.eigh(a)
    keep = values > noise * float(values.abs().max().clamp(min=1e-300))
    inverse = (vectors[:, keep] / values[keep]) @ vectors[:, keep].T
    return inverse @ b


def _explained(r: torch.Tensor, parts: list, t: torch.Tensor, w: torch.Tensor) -> float:
    """Intention: the share of the target's spread the mix explains on these correlations."""
    a = r[parts][:, parts].double()
    b = t[parts].double()
    return float(2.0 * (w @ b) - w @ a @ w)


def mix(train, held, target) -> dict:
    """The target — a name, or a combination {name: weight} — as a proven weighted mix of other names: {"parts", "explained", "held"}; {} when nothing proves.

    Intention: a part joins while the held-back looks say the mix is better
    with it; the first name that does not help ends it. The target's own
    members are never parts of it.
    """
    combo = as_combination(target)
    if not any(n in train.index for n in combo) or not any(n in held.index for n in combo):
        return {}
    rt, rh = signed_corr(train).double(), signed_corr(held).double()
    # Intention: how well a correlation is known here — one over the root of
    # the fewest looks any of the target's members had (held-back ones: fewer).
    looks = [float(held.single["n"][held.index[n]]) for n in combo if n in held.index]
    noise = 1.0 / max(min(looks), 1.0) ** 0.5 if looks else 1.0
    tt, th = combined_corr(train, combo), combined_corr(held, combo)
    common = [n for n in train.names if n not in combo and n in held.index]
    ti = [train.index[n] for n in common]
    hi = [held.index[n] for n in common]
    chosen: list = []
    best_held = 0.0
    weights = None
    while len(chosen) < len(common):
        residual = tt[ti].clone()
        if chosen:
            w = _weights(rt, [ti[k] for k in chosen], tt, noise)
            residual -= rt[ti][:, [ti[k] for k in chosen]] @ w
        for k in chosen:
            residual[k] = 0.0
        pick = int(residual.abs().argmax())
        if float(residual[pick].abs()) <= 0.0:
            break
        trying = chosen + [pick]
        w = _weights(rt, [ti[k] for k in trying], tt, noise)
        now_held = _explained(rh, [hi[k] for k in trying], th, w)
        # Intention: a mix can explain at most all of the target; one that
        # claims more has gone past what the looks can tell, and ends here.
        if now_held <= best_held or now_held > 1.0:
            break
        chosen, best_held, weights = trying, now_held, w
    if not chosen:
        return {}
    return {"target": combo if isinstance(target, dict) else str(target),
            "parts": {common[k]: float(w) for k, w in zip(chosen, weights)},
            "explained": _explained(rt, [ti[k] for k in chosen], tt, weights),
            "held": best_held}


def opposite_of(found: dict) -> dict:
    """Intention: the opposite of a mix — every part at the opposite weight."""
    if not found:
        return {}
    return {**found, "parts": {n: -w for n, w in found["parts"].items()}}
