# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/analysis.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/analysis.py
#  Used by   : battery.py (the sweep), gui.py, tests.
#  Uses      : torch (guarded, only in random_baseline); spot/{model,truth,
#              negatives,augment,config}; numpy.
#  Description:
#    The measures that lay out HOW/WHEN/IN WHAT CIRCUMSTANCE a single point of
#    truth learns against the void, and what the VOID RATIO does. Two pieces:
#      random_baseline — the same architecture UNTRAINED (a random network):
#        its mem-void separation is the floor. A trained model that does no
#        better than this has not learned (the prune criterion).
#      circumstance_summary / void_ratio_effect — post-hoc rollups over the
#        report rows: which factors learn, and what lowering the void does.
#  User intention (Andrew 2026-07-20):
#    "Lay out how and when and in what circumstance it learns against the void
#    and what increasing or decreasing that void ratio does ... stop when it
#    does no better than a random network."
# ============================================================================
from __future__ import annotations

from collections import defaultdict
import statistics


SECONDARY_FACTORS = (
    "node", "batch_size", "lr", "momentum", "activation", "norm",
    "init_gain", "label", "replica",
)


def _mean(values):
    vals = [float(v) for v in values if v is not None]
    return round(statistics.fmean(vals), 6) if vals else None


def _median(values):
    vals = sorted(float(v) for v in values if v is not None)
    return round(statistics.median(vals), 6) if vals else None


def _rank(values):
    """Average ranks, including ties, without requiring scipy."""
    indexed = sorted(enumerate(values), key=lambda item: item[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i + 1
        while j < len(indexed) and indexed[j][1] == indexed[i][1]:
            j += 1
        rank = (i + j - 1) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = rank
        i = j
    return ranks


def _pearson(left, right):
    if len(left) != len(right) or len(left) < 2:
        return None
    ml, mr = statistics.fmean(left), statistics.fmean(right)
    dl = [v - ml for v in left]
    dr = [v - mr for v in right]
    denom = sum(v * v for v in dl) * sum(v * v for v in dr)
    if denom <= 1e-18:
        return None
    return sum(a * b for a, b in zip(dl, dr)) / denom ** 0.5


def centroid_order_stability(previous: dict, current: dict):
    """Spearman stability of tag-centroid ordering between two checks.

    Persistent label geometry should eventually retain its ordering despite
    fresh void batches. A random spike can separate labels for one check while
    failing this retention measurement.
    """
    tags = sorted(set(previous) & set(current))
    if len(tags) < 3:
        return None
    left = [float(previous[tag]["mean"]) for tag in tags]
    right = [float(current[tag]["mean"]) for tag in tags]
    value = _pearson(_rank(left), _rank(right))
    return round(float(value), 6) if value is not None else None


def _accuracy_excess(row: dict):
    exact = row.get("chance_corrected_accuracy")
    if exact is not None:
        return float(exact)
    accuracy = row.get("full_accuracy")
    if accuracy is None:
        return None
    chance = row.get("chance")
    if chance is None:
        tags = row.get("tag_outputs") or {}
        chance = 1.0 / len(tags) if tags else 0.0
    return float(accuracy) - float(chance)


def trajectory_progress(rows: list, *, sustained_window: int = 5) -> dict:
    """Continuous secondary evidence from a label trajectory.

    This deliberately retains subthreshold changes. It reports signed excess
    accuracy, persistence, trend, geometry, and retention across fresh void
    batches. None of these fields changes the primary success rule.
    """
    post = [
        row for row in rows
        if row.get("phase") == "post_memorization"
        and row.get("full_accuracy") is not None
    ]
    if not post:
        return {
            "analysis_role": "exploratory_secondary_not_primary",
            "post_memorization_checks": 0,
            "sustained_window_checks": sustained_window,
            "final_accuracy_excess": None,
            "mean_accuracy_excess": None,
            "positive_excess_fraction": None,
            "longest_positive_excess_streak": 0,
            "best_sustained_accuracy_excess": None,
            "recent_sustained_accuracy_excess": None,
            "single_spike_gap": None,
            "accuracy_excess_trend_per_100k_steps": None,
            "mean_geometry_score": None,
            "recent_geometry_score": None,
            "mean_centroid_order_stability": None,
            "recent_centroid_order_stability": None,
            "post_peak_positive_retention_fraction": None,
            "separation_checks": 0,
            "final_label_separation_eta2": None,
            "final_separation_excess": None,
            "mean_separation_excess": None,
            "positive_separation_excess_fraction": None,
            "longest_positive_separation_streak": 0,
            "best_sustained_separation_excess": None,
            "recent_sustained_separation_excess": None,
            "separation_single_spike_gap": None,
            "separation_excess_trend_per_100k_steps": None,
            "post_peak_separation_retention_fraction": None,
        }

    excess = [_accuracy_excess(row) for row in post]
    valid = [(row, value) for row, value in zip(post, excess)
             if value is not None]
    post = [row for row, _ in valid]
    excess = [value for _, value in valid]
    if not excess:
        return trajectory_progress([], sustained_window=sustained_window)

    window = min(max(1, sustained_window), len(excess))
    # Median windows prevent one lucky validation spike from masquerading as
    # sustained weak learning.
    rolling = [
        statistics.median(excess[i:i + window])
        for i in range(len(excess) - window + 1)
    ]
    best_roll = max(rolling)
    best_roll_end = rolling.index(best_roll) + window - 1
    recent = statistics.median(excess[-window:])
    positive_fraction = sum(value > 0 for value in excess) / len(excess)
    longest = run = 0
    for value in excess:
        run = run + 1 if value > 0 else 0
        longest = max(longest, run)

    steps = [float(row.get("step") or 0) / 100_000.0 for row in post]
    trend = None
    if len(steps) >= 2:
        mean_step = statistics.fmean(steps)
        mean_excess = statistics.fmean(excess)
        denom = sum((step - mean_step) ** 2 for step in steps)
        if denom > 1e-18:
            trend = sum(
                (step - mean_step) * (value - mean_excess)
                for step, value in zip(steps, excess)
            ) / denom

    geometry = []
    stability = []
    for row in post:
        score = row.get("label_geometry_score")
        if score is None:
            ratio = row.get("tag_consistency_ratio")
            if ratio is not None and float(ratio) >= 0:
                score = float(ratio) / (1.0 + float(ratio))
        if score is not None:
            geometry.append(float(score))
        if row.get("centroid_order_stability") is not None:
            stability.append(float(row["centroid_order_stability"]))

    after_peak = excess[best_roll_end + 1:]
    retention = (
        sum(value > 0 for value in after_peak) / len(after_peak)
        if after_peak else None
    )
    separation_rows = [
        row for row in post if row.get("separation_excess") is not None]
    separation = [
        float(row["separation_excess"]) for row in separation_rows]
    separation_summary = {
        "separation_checks": len(separation),
        "final_label_separation_eta2": None,
        "final_separation_excess": None,
        "mean_separation_excess": None,
        "positive_separation_excess_fraction": None,
        "longest_positive_separation_streak": 0,
        "best_sustained_separation_excess": None,
        "recent_sustained_separation_excess": None,
        "separation_single_spike_gap": None,
        "separation_excess_trend_per_100k_steps": None,
        "post_peak_separation_retention_fraction": None,
    }
    if separation:
        sep_window = min(max(1, sustained_window), len(separation))
        sep_rolling = [
            statistics.median(separation[i:i + sep_window])
            for i in range(len(separation) - sep_window + 1)
        ]
        sep_best = max(sep_rolling)
        sep_best_end = sep_rolling.index(sep_best) + sep_window - 1
        sep_run = sep_longest = 0
        for value in separation:
            sep_run = sep_run + 1 if value > 0 else 0
            sep_longest = max(sep_longest, sep_run)
        sep_steps = [
            float(row.get("step") or 0) / 100_000.0
            for row in separation_rows
        ]
        sep_trend = None
        if len(sep_steps) >= 2:
            mx = statistics.fmean(sep_steps)
            my = statistics.fmean(separation)
            denom = sum((value - mx) ** 2 for value in sep_steps)
            if denom > 1e-18:
                sep_trend = sum(
                    (x - mx) * (y - my)
                    for x, y in zip(sep_steps, separation)
                ) / denom
        sep_after = separation[sep_best_end + 1:]
        sep_retention = (
            sum(value > 0 for value in sep_after) / len(sep_after)
            if sep_after else None
        )
        separation_summary.update({
            "final_label_separation_eta2":
                separation_rows[-1].get("label_separation_eta2"),
            "final_separation_excess": round(separation[-1], 6),
            "mean_separation_excess":
                round(statistics.fmean(separation), 6),
            "positive_separation_excess_fraction": round(
                sum(value > 0 for value in separation)
                / len(separation), 6),
            "longest_positive_separation_streak": sep_longest,
            "best_sustained_separation_excess": round(sep_best, 6),
            "recent_sustained_separation_excess": round(
                statistics.median(separation[-sep_window:]), 6),
            "separation_single_spike_gap":
                round(max(separation) - sep_best, 6),
            "separation_excess_trend_per_100k_steps":
                round(float(sep_trend), 6)
                if sep_trend is not None else None,
            "post_peak_separation_retention_fraction":
                round(sep_retention, 6)
                if sep_retention is not None else None,
        })
    return {
        "analysis_role": "exploratory_secondary_not_primary",
        "post_memorization_checks": len(excess),
        "sustained_window_checks": window,
        "final_accuracy_excess": round(excess[-1], 6),
        "mean_accuracy_excess": round(statistics.fmean(excess), 6),
        "positive_excess_fraction": round(positive_fraction, 6),
        "longest_positive_excess_streak": longest,
        "best_sustained_accuracy_excess": round(best_roll, 6),
        "recent_sustained_accuracy_excess": round(recent, 6),
        "single_spike_gap": round(max(excess) - best_roll, 6),
        "accuracy_excess_trend_per_100k_steps":
            round(float(trend), 6) if trend is not None else None,
        "mean_geometry_score": _mean(geometry),
        "recent_geometry_score": _mean(geometry[-window:]),
        "mean_centroid_order_stability": _mean(stability),
        "recent_centroid_order_stability": _mean(stability[-window:]),
        "post_peak_positive_retention_fraction":
            round(retention, 6) if retention is not None else None,
        **separation_summary,
    }


def factor_progress_summary(rows: list, *, expected_primary_cells=None) -> dict:
    """Compare continuous secondary progress across every registered factor.

    Group means become balanced factor comparisons only when the exhaustive
    primary grid is complete. During the sweep they are descriptive snapshots
    and may be confounded by execution order.
    """
    primary = [
        row for row in rows
        if abs(float(row.get("void_fraction", 1.0)) - 1.0) < 1e-12
    ]
    metric_names = (
        "final_accuracy_excess", "mean_accuracy_excess",
        "positive_excess_fraction", "best_sustained_accuracy_excess",
        "recent_sustained_accuracy_excess",
        "accuracy_excess_trend_per_100k_steps", "mean_geometry_score",
        "recent_geometry_score", "mean_centroid_order_stability",
        "post_peak_positive_retention_fraction",
        "final_label_separation_eta2", "final_separation_excess",
        "mean_separation_excess",
        "positive_separation_excess_fraction",
        "best_sustained_separation_excess",
        "recent_sustained_separation_excess",
        "separation_excess_trend_per_100k_steps",
        "post_peak_separation_retention_fraction",
    )
    complete = (
        expected_primary_cells is not None
        and len(primary) >= int(expected_primary_cells)
    )
    factors = {}
    for factor in SECONDARY_FACTORS:
        grouped = defaultdict(list)
        for row in primary:
            if row.get(factor) is not None:
                grouped[str(row[factor])].append(row)
        levels = {}
        for level, group in sorted(grouped.items()):
            rec = {
                "cells": len(group),
                "training_limit_complete": sum(
                    bool(row.get("training_limit_complete")) for row in group),
                "memorized_fraction": round(
                    sum(bool(row.get("mastered")) for row in group)
                    / max(1, len(group)), 6),
                "median_memorization_step": _median(
                    row.get("memorization_step") for row in group),
                "validation_success_fraction": round(
                    sum(bool(row.get("validation_success")) for row in group)
                    / max(1, len(group)), 6),
            }
            for metric in metric_names:
                rec[f"mean_{metric}"] = _mean(
                    row.get(metric) for row in group)
            levels[level] = rec
        ranking = sorted(
            levels,
            key=lambda level: (
                levels[level].get(
                    "mean_best_sustained_accuracy_excess") is not None,
                levels[level].get(
                    "mean_best_sustained_accuracy_excess") or float("-inf"),
            ),
            reverse=True,
        )
        separation_ranking = sorted(
            levels,
            key=lambda level: (
                levels[level].get(
                    "mean_best_sustained_separation_excess") is not None,
                levels[level].get(
                    "mean_best_sustained_separation_excess")
                or float("-inf"),
            ),
            reverse=True,
        )
        factors[factor] = {
            "levels": levels,
            "ranking_by_mean_best_sustained_accuracy_excess": ranking,
            "ranking_by_mean_best_sustained_separation_excess":
                separation_ranking,
        }
    return {
        "analysis_role": "exploratory_secondary_not_primary",
        "question":
            "Which factors support small, persistent movement toward label "
            "geometry and retention during continued void training?",
        "primary_cells_observed": len(primary),
        "primary_cells_expected": expected_primary_cells,
        "primary_grid_complete": complete,
        "balanced_factor_interpretation_allowed": complete,
        "incomplete_grid_warning": (
            None if complete else
            "Factor rankings are provisional and execution-order confounding "
            "is possible until the exhaustive primary grid is complete."
        ),
        "factors": factors,
    }


def random_baseline(cfg, truth_path, *, n_inits: int = 20) -> dict:
    """The RANDOM-NETWORK NULL: the separation you get from `n_inits` untrained
    networks of this exact architecture. A trained model has learned only when
    it beats this null's high percentile — not a single noisy sample and not an
    arbitrary epsilon (Andrew 2026-07-20, rigor). Returns mean + p95 floor."""
    import numpy as np
    import torch
    from dataclasses import replace
    from spot import model as spot_model
    from spot.truth import load_truth
    from spot.augment import presence_probe_set
    from spot import negatives

    ta = load_truth(truth_path, cfg.image_size, cfg.channels)["array"]
    k = max(cfg.mem_probe_k, 20)
    mem = presence_probe_set(
        ta, cfg, k, counter_start=10_000, stream="mem-presence")
    pure = replace(cfg, void_fraction=1.0)
    void = [negatives.generate(pure, ta, 20_000 + i) for i in range(cfg.mem_probe_k)]
    mem_t = torch.from_numpy(np.stack(mem)); void_t = torch.from_numpy(np.stack(void))
    seps = []
    for j in range(n_inits):
        net = spot_model.build(replace(cfg, seed=cfg.seed + 7919 * (j + 1))); net.eval()
        with torch.no_grad():
            seps.append(float(net(mem_t).mean().item()) - float(net(void_t).mean().item()))
    seps = np.array(seps)
    return {"mean": round(float(seps.mean()), 4),
            "p95": round(float(np.percentile(np.abs(seps), 95)), 4),
            "std": round(float(seps.std()), 4), "n_inits": n_inits}


def void_ratio_effect(rows: list) -> dict:
    """What increasing/decreasing the void does: per void_fraction, the share
    of models that learned, the median learning-onset, and the mean mastery."""
    by_v = defaultdict(list)
    for r in rows:
        by_v[r.get("void_fraction")].append(r)
    out = {}
    for vf, rs in sorted(by_v.items(), key=lambda kv: -(kv[0] or 0)):
        learned = [r for r in rs if r.get("learned")]
        onsets = [r["learning_start_step"] for r in learned if r.get("learning_start_step")]
        out[vf] = {"models": len(rs),
                   "learned_fraction": round(len(learned) / max(1, len(rs)), 3),
                   "median_onset": (sorted(onsets)[len(onsets)//2] if onsets else None),
                   "mean_mastery": round(sum(r.get("mastery", 0) for r in rs) / max(1, len(rs)), 3)}
    return out


def circumstance_summary(rows: list) -> dict:
    """In what circumstance it learns: learned-fraction broken out by each
    registered factor. The richer continuous label-progress comparison lives
    in `factor_progress_summary`."""
    out = {}
    for factor in SECONDARY_FACTORS:
        by = defaultdict(list)
        for r in rows:
            if factor in r:
                by[r[factor]].append(1 if r.get("learned") else 0)
        out[factor] = {str(k): round(sum(v) / len(v), 3) for k, v in sorted(by.items(), key=lambda kv: str(kv[0]))}
    return out
