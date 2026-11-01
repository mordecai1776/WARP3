# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/triangulate.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/triangulate.py
#  Used by   : battery.py, gui.py, tests.
#  Uses      : numpy; torch (inside cross_score); spot/{model,truth}.
#  Description:
#    Triangulation, measured on FROZEN detectors. Each detector is one anchored
#    point of truth; an image's SIGNATURE is its vector of ratios across all of
#    them. cross_score(use_checkpoint=False) scores the UNTRAINED random-init
#    net = the step-0 baseline (understanding = lift over random features, not
#    over chance). accuracy_vs_detectors sweeps 1..max models — one alone to
#    the whole ensemble (a label is detected by a combination, never one).
#  User intention (Andrew 2026-07-20):
#    "Use just one model as well ... test against one to the max amount. The
#    models should be frozen ... a mapping of a change of features."
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np


def cross_score(trained: list, probe_dir, *, use_checkpoint: bool = True) -> dict:
    """Every probe scored by every FROZEN detector. use_checkpoint=False =
    untrained random-init = the step-0 baseline."""
    import torch
    from spot import model as spot_model
    from spot.truth import load_truth

    paths = [p for p in sorted(Path(probe_dir).glob("*"))
             if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp")]
    out = {"detectors": [f"{t['label']}-n{t['n_nodes']}-r{t['replica']}"
                         for t in trained],
           "probes": {}, "frozen": True, "baseline": not use_checkpoint}
    if not trained or not paths:
        return out
    # load every probe ONCE (image size/channels are constant across the run)
    c0 = trained[0]["cfg"]
    probe_arrs = [(p.name, p.stem.split("_")[0],
                   load_truth(p, c0.image_size, c0.channels)["array"]) for p in paths]
    batch = torch.from_numpy(np.stack([a for _, _, a in probe_arrs]))
    sigs = [[] for _ in probe_arrs]
    for t in trained:
        net = spot_model.build(t["cfg"])
        if use_checkpoint:
            saved = torch.load(Path(t["dir"]) / "checkpoint.pt",
                               map_location="cpu", weights_only=False)
            net.load_state_dict(saved["state"])
        net.eval()
        with torch.no_grad():
            col = net(batch)                       # score all probes in one pass
        for i, val in enumerate(col.tolist()):
            sigs[i].append(round(float(val), 4))
    for (name, group, _), sig in zip(probe_arrs, sigs):
        out["probes"][name] = {"group": group, "signature": sig}
    return out


def _loo_accuracy(groups: dict) -> float:
    """Leave-one-out nearest-centroid, fast at scale: the left-out point's own
    centroid is (group_sum - point)/(n-1); other centroids are full means."""
    labels = sorted(groups)
    arrs = {g: np.asarray(groups[g], dtype=np.float64) for g in labels}
    sums = {g: arrs[g].sum(axis=0) for g in labels}
    means = {g: arrs[g].mean(axis=0) for g in labels}
    counts = {g: len(arrs[g]) for g in labels}
    correct = total = 0
    for g in labels:
        for v in arrs[g]:
            best_g, best_d = None, None
            for g2 in labels:
                if g2 == g:
                    if counts[g] > 1:
                        cent = (sums[g] - v) / (counts[g] - 1)
                    else:
                        continue
                else:
                    cent = means[g2]
                d = float(np.dot(v - cent, v - cent))
                if best_d is None or d < best_d:
                    best_d, best_g = d, g2
            correct += int(best_g == g); total += 1
    return correct / max(1, total)


def accuracy_vs_detectors(signatures: dict, ks=None) -> dict:
    """Triangulation accuracy using the first k frozen detectors, k=1..max."""
    probes = signatures.get("probes") or {}
    n_det = len(signatures.get("detectors") or [])
    if n_det == 0 or not probes:
        return {}
    if ks is None:
        ks, k = [], 1
        while k <= n_det:
            ks.append(k); k = k * 2 if k > 1 else 2
        if n_det not in ks:
            ks.append(n_det)
    out = {}
    for k in ks:
        groups = {}
        for rec in probes.values():
            groups.setdefault(rec["group"], []).append(
                np.asarray(rec["signature"][:k], dtype=np.float64))
        if len(groups) >= 2:
            out[k] = round(_loo_accuracy(groups), 4)
    return out


def vector_analysis(signatures: dict) -> dict:
    """Treat each signature as a point in R^(#detectors) and return DECENT
    multivariate measures (Andrew 2026-07-20 'treat it as a multidimensional
    vector analysis'): the space dimension, a silhouette score (how well each
    point sits in its own label vs the nearest other — in [-1,1]), and the
    between/within scatter ratio (Fisher-like separability). Pure numpy."""
    probes = signatures.get("probes") or {}
    groups = {}
    for rec in probes.values():
        groups.setdefault(rec["group"], []).append(
            np.asarray(rec["signature"], dtype=np.float64))
    labels = sorted(groups)
    dim = len(signatures.get("detectors") or [])
    if len(labels) < 2:
        return {"dim": dim, "silhouette": None, "scatter_ratio": None}
    # silhouette (subsampled deterministically so 1000 probes stay fast)
    arrs = {g: np.asarray(groups[g], dtype=np.float64) for g in labels}
    rng = np.random.default_rng(271828)
    cap = 40   # points per group used for the O(n^2) silhouette estimate
    samp = {g: (arrs[g] if len(arrs[g]) <= cap
                else arrs[g][rng.choice(len(arrs[g]), cap, replace=False)])
            for g in labels}
    sils = []
    for g in labels:
        for v in samp[g]:
            same = np.linalg.norm(samp[g] - v, axis=1)
            a = float(same.sum() / max(1, len(samp[g]) - 1))
            b = min(float(np.linalg.norm(samp[g2] - v, axis=1).mean())
                    for g2 in labels if g2 != g)
            s = (b - a) / max(a, b) if max(a, b) > 0 else 0.0
            sils.append(s)
    # between/within scatter (trace form)
    grand = np.mean([v for g in labels for v in groups[g]], axis=0)
    cents = {g: np.mean(groups[g], axis=0) for g in labels}
    sw = sum(float(np.sum((v - cents[g])**2)) for g in labels for v in groups[g])
    sb = sum(len(groups[g]) * float(np.sum((cents[g] - grand)**2)) for g in labels)
    return {"dim": dim, "silhouette": round(float(np.mean(sils)), 4),
            "scatter_ratio": round(sb / sw, 4) if sw > 0 else None}


def pattern_report(signatures: dict) -> dict:
    probes = signatures.get("probes") or {}
    groups = {}
    for rec in probes.values():
        groups.setdefault(rec["group"], []).append(
            np.asarray(rec["signature"], dtype=np.float64))
    labels = sorted(groups)
    if len(labels) < 2 or sum(len(v) for v in groups.values()) < len(labels) + 1:
        return {"triangulation_accuracy": 0.0, "chance": None,
                "reason": "not enough labeled probes"}
    acc = _loo_accuracy(groups)
    intra, inter = [], []
    cent = {g: np.mean(groups[g], axis=0) for g in labels}
    for g in labels:
        for vec in groups[g]:
            intra.append(float(np.linalg.norm(vec - cent[g])))
            inter.extend(float(np.linalg.norm(vec - cent[g2])) for g2 in labels if g2 != g)
    mi, ma = float(np.mean(intra)), float(np.mean(inter))
    # degenerate (all signatures collapsed together, intra ~ 0) is NOT infinite
    # separation — it is NO separation. Report None, never inf (which also
    # keeps the JSON valid).
    ratio = round(ma / mi, 4) if mi > 1e-9 else None
    agree = {}
    for g in labels:
        mat = np.stack(groups[g])
        agree[g] = int(sum(1 for j in range(mat.shape[1])
                           if np.std(mat[:, j]) < 0.25 and abs(np.mean(mat[:, j])) > 0.2))
    return {"triangulation_accuracy": round(acc, 4),
            "chance": round(1.0 / len(labels), 4),
            "separation_ratio": ratio,
            "detection_is_ensemble": True,
            "labels_detected_by_combination": sorted(g for g, c in agree.items() if c >= 2),
            "agreeing_detectors_per_label": agree,
            "groups": {g: len(v) for g, v in groups.items()}}
