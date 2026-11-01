# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/semantics.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/semantics.py
#  Used by   : battery.py, gui.py, tests.
#  Uses      : numpy only.
#  Description:
#    Does signature space recover REAL meaning? A fixed taxonomy of the six
#    animal labels (tree path distance) is correlated (Spearman) against the
#    distances between label centroids in signature space, projected as a
#    scatter — cat should sit nearer dog than frog.
#  User intention (Andrew 2026-07-20):
#    "Add in the thing from before to be analyzed and tested for and projected
#    in a graph."
# ============================================================================
from __future__ import annotations

import numpy as np

_TAXO = {
    "cat":  ["animals", "mammals", "carnivora"],
    "dog":  ["animals", "mammals", "carnivora"],
    "deer": ["animals", "mammals", "ungulates"],
    "horse":["animals", "mammals", "ungulates"],
    "bird": ["animals", "nonmammals", "bird"],
    "frog": ["animals", "nonmammals", "frog"],
}


def taxonomy_distance(a: str, b: str) -> int:
    pa, pb = _TAXO.get(a), _TAXO.get(b)
    if pa is None or pb is None:
        return 0
    common = 0
    for x, y in zip(pa, pb):
        if x == y:
            common += 1
        else:
            break
    return (len(pa) - common) + (len(pb) - common)


def _spearman(x, y) -> float:
    def rank(v):
        return np.argsort(np.argsort(v)).astype(np.float64)
    rx, ry = rank(np.asarray(x)), rank(np.asarray(y))
    rx -= rx.mean(); ry -= ry.mean()
    denom = np.sqrt((rx**2).sum() * (ry**2).sum())
    return float((rx * ry).sum() / denom) if denom > 0 else 0.0


def semantic_report(signatures: dict) -> dict:
    probes = signatures.get("probes") or {}
    groups = {}
    for rec in probes.values():
        groups.setdefault(rec["group"], []).append(
            np.asarray(rec["signature"], dtype=np.float64))
    labels = sorted(groups)
    if len(labels) < 3:
        return {"correlation": None, "reason": "need >=3 labels", "points": []}
    cent = {g: np.mean(groups[g], axis=0) for g in labels}
    sig_d, tax_d, points = [], [], []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            sd = float(np.linalg.norm(cent[a] - cent[b]))
            td = taxonomy_distance(a, b)
            sig_d.append(sd); tax_d.append(td)
            points.append({"pair": f"{a}-{b}", "signature_distance": round(sd, 4),
                           "taxonomy_distance": td})
    return {"correlation": round(_spearman(tax_d, sig_d), 4),
            "n_pairs": len(points), "points": points}
