# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/labeling.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/labeling.py
#  Used by   : battery.py (the premise test), gui.py, tests.
#  Uses      : numpy; torch (in read_outputs); spot/{model,truth}.
#  Description:
#    THE PREMISE, measured. Each model is trained on ONE image vs the void; this
#    reads its OUTPUT on many DIFFERENT labeled images. The MAIN question uses
#    exactly one frozen model: can its single scalar output define the labels?
#    `labels_definable` therefore begins at k=1. Curves for k>1 are combination
#    continuations, never substitutes for the exhaustive one-model result.
#  User intention (Andrew 2026-07-20):
#    "If a single model trained with a single image can be trained to a point
#    where its results on different images can be used to define labels ... and
#    can it be done with as little of them as possible." Trained against the void.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np


def read_outputs(trained: list, probe_dir, *, use_checkpoint: bool = True) -> dict:
    """Every probe scored by every FROZEN detector. use_checkpoint=False =
    untrained random-init = the step-0 baseline."""
    import torch
    from spot import model as spot_model
    from spot.truth import load_truth
    from spot.augment import presence_probe_set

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
    repeats = max(1, int(c0.label_context_repeats))
    contextual = [
        presence_probe_set(
            arr, c0, repeats, counter_start=50_000,
            stream="label-context")
        for _, _, arr in probe_arrs
    ]
    batch = torch.from_numpy(np.stack(
        [sample for variants in contextual for sample in variants]))
    sigs = [[] for _ in probe_arrs]
    for t in trained:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        net = spot_model.build(t["cfg"]).to(device)
        if use_checkpoint:
            saved = torch.load(Path(t["dir"]) / "checkpoint.pt",
                               map_location=device, weights_only=False)
            net.load_state_dict(saved["state"])
        net.eval()
        chunk_size = max(1, int(t["cfg"].label_eval_batch_size))
        with torch.no_grad():
            parts = [
                net(batch[start:start + chunk_size].to(device)).cpu()
                for start in range(0, len(batch), chunk_size)
            ]
            col = torch.cat(parts).reshape(
                len(probe_arrs), repeats).mean(dim=1)
        for i, val in enumerate(col.tolist()):
            sigs[i].append(round(float(val), 4))
    for (name, group, _), sig in zip(probe_arrs, sigs):
        out["probes"][name] = {"group": group, "signature": sig}
    out["context"] = {
        "repeats_per_probe": repeats,
        "canvas_multiplier": c0.aug_context_canvas_multiplier,
        "background": "fresh_uniform_void_rgb",
        "scale_levels": c0.aug_context_scales,
    }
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


def _signature_matrix(signatures: dict):
    """Return (labels_per_probe, normalized signature matrix). Each model
    (column) is z-normalized so anchors with different output scales weigh
    equally — the label geometry, not one loud anchor, decides."""
    probes = signatures.get("probes") or {}
    if not probes:
        return [], None
    names = list(probes)
    groups = [probes[n]["group"] for n in names]
    mat = np.array([probes[n]["signature"] for n in names], dtype=np.float64)
    mu = mat.mean(axis=0, keepdims=True)
    sd = mat.std(axis=0, keepdims=True); sd[sd < 1e-9] = 1.0
    return groups, (mat - mu) / sd


def _loo_from_matrix(groups: list, mat) -> float:
    by = {}
    for g, v in zip(groups, mat):
        by.setdefault(g, []).append(v)
    return _loo_accuracy({g: rows for g, rows in by.items()})


def _label_eta_squared(groups: list, mat) -> float:
    """Fraction of output variance explained by probe labels.

    For one scalar model this is ordinary one-way ANOVA eta squared. It is
    continuous, so it can move before nearest-centroid accuracy changes by
    another whole validation image.
    """
    if mat is None or len(groups) != len(mat) or not groups:
        return 0.0
    arr = np.asarray(mat, dtype=np.float64)
    overall = arr.mean(axis=0)
    total = float(np.sum((arr - overall) ** 2))
    if total <= 1e-18:
        return 0.0
    group_array = np.asarray(groups)
    between = 0.0
    for label in sorted(set(groups)):
        subset = arr[group_array == label]
        if len(subset):
            between += len(subset) * float(
                np.sum((subset.mean(axis=0) - overall) ** 2))
    return max(0.0, min(1.0, between / total))


def _curve_from_matrix(groups: list, mat, ks=None, *, subsets: int = 6,
                       seed: int = 271828) -> dict:
    """Internal curve calculator used for both real and permuted labels.
    Keeping the same seed means every null permutation evaluates the exact same
    model subsets as the real curve."""
    n = mat.shape[1]
    if ks is None:
        ks, k = [], 1
        while k <= n:
            ks.append(k); k = k * 2 if k > 1 else 2
        if n not in ks:
            ks.append(n)
    rng = np.random.default_rng(seed)
    mean_curve, best_curve = {}, {}
    for k in ks:
        if k > n:
            continue
        accs = []
        for _ in range(subsets):
            cols = rng.choice(n, size=k, replace=False)
            accs.append(_loo_from_matrix(groups, mat[:, cols]))
        mean_curve[k] = round(float(np.mean(accs)), 4)
        best_curve[k] = round(float(np.max(accs)), 4)
    return {"mean": mean_curve, "best": best_curve}


def minimal_models_curve(signatures: dict, ks=None, *, subsets: int = 6,
                         seed: int = 271828) -> dict:
    """Label-definition accuracy vs number of models, k = 1..N. For each k we
    average over `subsets` RANDOM k-subsets of the models (so 'fewest models'
    is not an artifact of ordering) AND keep the BEST subset. Signatures are
    normalized. Returns {'mean': {k:acc}, 'best': {k:acc}}."""
    groups, mat = _signature_matrix(signatures)
    if mat is None:
        return {"mean": {}, "best": {}}
    return _curve_from_matrix(groups, mat, ks, subsets=subsets, seed=seed)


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


def labels_definable(signatures: dict, *, permutations: int = 60,
                     seed: int = 12345) -> dict:
    """Can the models' outputs DEFINE LABELS, with how few — as a SIGNIFICANCE
    claim, not a threshold. A permutation null shuffles the probe labels
    `permutations` times to get the accuracy expected by chance with THIS
    geometry; labels are 'definable' only when the real (full-model) accuracy
    beats the null's 95th percentile. `min_models` is the fewest k whose mean
    accuracy also clears that null floor."""
    groups, mat = _signature_matrix(signatures)
    if mat is None or len(set(groups)) < 2:
        return {"definable": False, "min_models": None, "best_accuracy": None,
                "full_accuracy": None, "null_p95": None, "p_value": None,
                "null_mean": None, "null_std": None,
                "chance_corrected_accuracy": None,
                "permutation_percentile": None,
                "label_separation_eta2": None,
                "separation_null_mean": None,
                "separation_null_std": None,
                "separation_null_p95": None,
                "separation_excess": None,
                "separation_p_value": None,
                "curve": {}, "curve_best": {}, "curve_null_p95": {}}
    real_full = _loo_from_matrix(groups, mat)
    real_separation = _label_eta_squared(groups, mat)
    curves = _curve_from_matrix(groups, mat)
    mean_curve = curves["mean"]
    rng = np.random.default_rng(seed)
    null_full, null_separation = [], []
    null_by_k = {k: [] for k in mean_curve}
    g = np.array(groups)
    for _ in range(permutations):
        shuffled = list(rng.permutation(g))
        null_full.append(_loo_from_matrix(shuffled, mat))
        null_separation.append(_label_eta_squared(shuffled, mat))
        perm_curve = _curve_from_matrix(shuffled, mat, ks=list(mean_curve))["mean"]
        for k, acc in perm_curve.items():
            null_by_k[k].append(acc)
    null_p95 = float(np.percentile(null_full, 95))
    null_mean = float(np.mean(null_full))
    null_std = float(np.std(null_full))
    p_value = (1 + sum(v >= real_full for v in null_full)) / (len(null_full) + 1)
    separation_null_mean = float(np.mean(null_separation))
    separation_null_std = float(np.std(null_separation))
    separation_null_p95 = float(np.percentile(null_separation, 95))
    separation_p_value = (
        1 + sum(v >= real_separation for v in null_separation)
    ) / (len(null_separation) + 1)
    # Midrank percentile retains the direction and size of even a weak shift.
    # It is descriptive; the upper-tail p-value remains the inferential test.
    below = sum(v < real_full for v in null_full)
    tied = sum(v == real_full for v in null_full)
    percentile = (below + 0.5 * tied) / max(1, len(null_full))
    curve_null_p95 = {
        k: round(float(np.percentile(vals, 95)), 4)
        for k, vals in null_by_k.items()
    }
    fewest = None
    for k in sorted(mean_curve):
        if mean_curve[k] > curve_null_p95[k]:
            fewest = k; break
    n_groups = len(set(groups))
    return {"definable": fewest is not None,
            "min_models": fewest, "full_accuracy": round(real_full, 4),
            "best_accuracy": round(real_full, 4),  # backward-compatible field
            "null_p95": round(null_p95, 4), "chance": round(1.0 / n_groups, 4),
            "p_value": round(float(p_value), 6),
            "null_mean": round(null_mean, 6),
            "null_std": round(null_std, 6),
            "chance_corrected_accuracy":
                round(float(real_full - null_mean), 6),
            "permutation_percentile": round(float(percentile), 6),
            "label_separation_eta2": round(float(real_separation), 6),
            "separation_null_mean": round(separation_null_mean, 6),
            "separation_null_std": round(separation_null_std, 6),
            "separation_null_p95": round(separation_null_p95, 6),
            "separation_excess":
                round(float(real_separation - separation_null_mean), 6),
            "separation_p_value": round(float(separation_p_value), 6),
            "curve": mean_curve, "curve_best": curves["best"],
            "curve_null_p95": curve_null_p95}
