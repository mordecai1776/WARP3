# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/battery.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/battery.py
#  Used by   : run_all.py, RUN_SPOT.bat, tests.
#  Uses      : spot/{config,train,analysis}; (stdlib) argparse, json, shutil,
#              pathlib, dataclasses.
#  Description:
#    THE MAIN TEST. Start at a single node and train ONE image against 100%
#    generated void across the network's changeable factors. For each model:
#      - compare against a RANDOM network (same architecture, untrained);
#      - train every registered factor cell to a validation success gate or the
#        absolute optimizer-step ceiling; 100% discrimination is memorization,
#        not an endpoint;
#      - screen every 2,000 steps on validation probes;
#      - open an independent confirmation split once, and only for a frozen
#        model that passes three consecutive strong validation checks;
#      - control the final family of candidate tests with Benjamini-Hochberg;
#      - save learned checkpoints for registered conditional fallbacks.
#    Lower void and multiple-model analyses remain locked until the exhaustive
#    one-model/pure-void family is complete and has no confirmed success.
#  User intention (Andrew 2026-07-20):
#    Every clause of "it should first test a single node ... across the
#    changeable factors ... stopped when no better than a random network ...
#    any improvement should let it continue ... save the models ... test up to
#    where it trains up to 100% with the augments."
# ============================================================================
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import statistics
from dataclasses import replace
from itertools import product
from pathlib import Path

from spot.config import SpotConfig


def node_clusters(limit: int) -> list:
    if limit < 1:
        return []
    clusters, n, width = [], 1, 1
    while n <= limit:
        cluster = []
        for _ in range(width):
            if n > limit:
                break
            cluster.append(n); n = n + max(1, n // 2)
        if cluster:
            clusters.append(cluster)
        width += 1
    # `limit` is an actual tested level, not merely an upper bound. The
    # geometric ladder previously stopped at 211 when configured for 256.
    if clusters and clusters[-1][-1] != limit:
        clusters.append([limit])
    return clusters


def batch_ladder(max_batch: int) -> list:
    """The batch-size progression: start at 1 (one set image/augment + one
    random), then 2, and climb — 1,2,4,8,… — up to a set maximum. Intention
    (Andrew 2026-07-20): batch grows as its own ladder at each node."""
    ladder, b = [], 1
    while b <= max_batch:
        ladder.append(b); b *= 2
    if ladder and ladder[-1] != max_batch:
        ladder.append(max_batch)
    return ladder or [1]


def model_config(base, label, n, lr, bs, act, vf, replica,
                 momentum=0.0, norm="group", init_gain=1.0) -> SpotConfig:
    return replace(base, label=label, n_nodes=n, lr=lr, batch_size=bs,
                   activation=act, momentum=momentum, norm=norm,
                   init_gain=init_gain, void_fraction=vf,
                   seed=base.seed + 1000003 * replica)


def _jsonl(path: Path) -> list:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def single_model_summary(rows: list) -> dict:
    """Multiplicity-aware answer to the PRIMARY question. Only 100%-void
    single-model tests enter this summary. Benjamini-Hochberg q-values keep a
    large factor sweep from declaring success merely because it tried many
    models."""
    primary = [r for r in rows if r.get("primary") is True]
    eligible = [r for r in primary if r.get("eligible") and r.get("p_value") is not None]

    def meets_raw_confirmation(row):
        accuracy = row.get("full_accuracy")
        p_value = row.get("p_value")
        return (
            bool(row.get("definable"))
            and accuracy is not None
            and float(accuracy) >= float(
                row.get("confirmation_accuracy_threshold", 0.95))
            and p_value is not None
            and float(p_value) <= float(
                row.get("confirmation_p_value_threshold", 0.01)))

    ranked = sorted(eligible, key=lambda r: float(r["p_value"]))
    q_by_sha, running, m = {}, 1.0, len(ranked)
    for rank in range(m, 0, -1):
        row = ranked[rank - 1]
        running = min(running, float(row["p_value"]) * m / rank)
        q_by_sha[row["config_sha256"]] = round(min(1.0, running), 6)

    by_level = {}
    for row in primary:
        key = (row.get("node"), row.get("batch_size"), row.get("lr"),
               row.get("momentum"), row.get("activation"), row.get("norm"),
               row.get("init_gain"))
        rec = by_level.setdefault(key, {"tested": 0, "eligible": 0,
                                        "raw_significant": 0, "confirmed": 0,
                                        "best_accuracy": None, "best_q": None})
        rec["tested"] += 1
        rec["eligible"] += int(bool(row.get("eligible")))
        rec["raw_significant"] += int(meets_raw_confirmation(row))
        q = q_by_sha.get(row.get("config_sha256"))
        rec["confirmed"] += int(
            meets_raw_confirmation(row) and q is not None and q <= 0.05)
        acc = row.get("full_accuracy")
        if acc is not None:
            rec["best_accuracy"] = max(rec["best_accuracy"] or 0.0, float(acc))
        if q is not None:
            rec["best_q"] = min(rec["best_q"] if rec["best_q"] is not None else 1.0, q)

    levels = [
        {"node": key[0], "batch_size": key[1], "lr": key[2],
         "momentum": key[3], "activation": key[4], "norm": key[5],
         "init_gain": key[6], **rec}
        for key, rec in sorted(by_level.items())
    ]
    confirmed = [
        {**row, "q_value": q_by_sha[row["config_sha256"]]}
        for row in eligible
        if meets_raw_confirmation(row)
        and q_by_sha.get(row["config_sha256"], 1.0) <= 0.05
    ]
    confirmed.sort(key=lambda r: (
        r.get("node", 10**9), r.get("batch_size", 10**9),
        r.get("lr", 10**9), r.get("momentum", 10**9),
        r.get("activation", ""), r.get("norm", ""),
        r.get("init_gain", 10**9),
        r.get("q_value", 1.0)))
    return {
        "question": "Can ONE model trained on ONE image versus 100% void define the labels?",
        "primary_models_seen": len(primary),
        "validation_candidates": len(eligible),
        "eligible_learned_models": len(eligible),
        "raw_significant_models": sum(
            meets_raw_confirmation(r) for r in eligible),
        "confirmed_models_fdr_0_05": len(confirmed),
        "happens": bool(confirmed),
        "first_confirmed": confirmed[0] if confirmed else None,
        "levels": levels,
        "q_values": q_by_sha,
    }


def train_to_mastery(cfg, tp, rd, *, pool_dir, chunk, max_steps, floor,
                     eps, patience, max_seconds, post_mastery_steps=None,
                     progress_callback=None, prune_nonlearners=False,
                     label_success_accuracy=0.95,
                     label_success_p_value=0.01,
                     label_success_consecutive=3) -> dict:
    """Chunked training through the absolute experiment limit. By default even
    a flat model continues, because late memorization/label structure is part
    of the question. `prune_nonlearners=True` retains the legacy patience mode
    only for targeted diagnostics. 100% discrimination is a memorization
    milestone; tag-output trajectories continue to the ceiling."""
    from spot.train import train
    rd = Path(rd)
    step, best, onset, stall, stopped, last = 0, None, None, 0, None, {}
    mastery_onset = label_onset = None
    label_success_streak = 0
    metrics_path = rd / "metrics.jsonl"
    for old in _jsonl(metrics_path):
        step = max(step, int(old.get("step") or 0))
        last = old
        if mastery_onset is None and old.get("mastery", 0) >= 0.999:
            mastery_onset = old.get("step")
        if onset is None and old.get("t_memorize"):
            onset = old.get("t_memorize")
    for old in _jsonl(rd / "label_trajectory.jsonl"):
        if label_onset is None and old.get("label_structure"):
            label_onset = old.get("step")
        qualifies = (
            old.get("phase") == "post_memorization"
            and old.get("full_accuracy") is not None
            and float(old["full_accuracy"]) >= label_success_accuracy
            and old.get("p_value") is not None
            and float(old["p_value"]) <= label_success_p_value
            and bool(old.get("label_structure")))
        label_success_streak = label_success_streak + 1 if qualifies else 0
    while step < max_steps:
        step += chunk
        row = train(cfg, tp, rd, steps=step, nonvoid_pool_dir=pool_dir,
                    max_seconds=max_seconds)
        last = row
        if row.get("stopped"):
            stopped = row["stopped"]; break
        actual_step = int(row.get("step") or step)
        sep = row.get("separation", 0.0)
        if row.get("t_memorize") and onset is None:
            onset = row["t_memorize"]
        if best is None or sep > best + eps:
            best = sep; stall = 0
        else:
            stall += 1
        learned = sep > floor                       # beats the random-network null
        if row.get("mastery", 0) >= 0.999 and mastery_onset is None:
            mastery_onset = actual_step
        label_state = {}
        if progress_callback is not None:
            label_state = progress_callback(
                cfg, rd, row, actual_step, mastery_onset) or {}
            if label_onset is None and label_state.get("label_structure"):
                label_onset = actual_step
            qualifies = (
                mastery_onset is not None
                and actual_step >= mastery_onset
                and label_state.get("full_accuracy") is not None
                and float(label_state["full_accuracy"])
                >= label_success_accuracy
                and label_state.get("p_value") is not None
                and float(label_state["p_value"]) <= label_success_p_value
                and bool(label_state.get("label_structure")))
            label_success_streak = label_success_streak + 1 if qualifies else 0
            if label_success_streak >= label_success_consecutive:
                return {
                    "learned": True,
                    "reason": "sustained validation label learning",
                    "learning_start_step": onset or actual_step,
                    "final": row, "steps": actual_step,
                    "samples": row.get("samples"), "mastered": True,
                    "memorization_step": mastery_onset,
                    "label_learning_step": label_onset,
                    "post_memorization_steps":
                        actual_step - mastery_onset,
                    "post_memorization_complete": True,
                    "training_limit_steps": max_steps,
                    "training_limit_complete": False,
                    "label_success": True,
                    "label_success_step": actual_step,
                    "label_success_streak": label_success_streak,
                    "validation_success": True,
                    "validation_success_step": actual_step,
                    "validation_success_streak": label_success_streak,
                    "label_success_accuracy_threshold":
                        label_success_accuracy,
                    "label_success_p_value_threshold":
                        label_success_p_value,
                    "label_success_consecutive_required":
                        label_success_consecutive,
                    "label_state": label_state,
                }
        # 100% is the MEMORIZATION milestone, not the endpoint. Continue for a
        # long fixed window so any later organization of unseen images by tag
        # is measured rather than cut off.
        if post_mastery_steps is not None and mastery_onset is not None \
                and actual_step >= mastery_onset + max(0, post_mastery_steps):
            return {"learned": True,
                    "reason": "completed post-memorization learning window",
                    "learning_start_step": onset or step, "final": row,
                    "steps": actual_step, "samples": row.get("samples"),
                    "mastered": True, "memorization_step": mastery_onset,
                    "label_learning_step": label_onset,
                    "post_memorization_steps": actual_step - mastery_onset,
                    "post_memorization_complete": True,
                    "label_state": label_state}
        if (prune_nonlearners and mastery_onset is None
                and not learned and stall >= patience):
            return {"learned": False, "reason": "no better than random network (patience exhausted)",
                    "learning_start_step": onset, "final": row,
                    "steps": actual_step, "samples": row.get("samples"),
                    "mastered": False, "memorization_step": None,
                    "label_learning_step": label_onset,
                    "post_memorization_complete": False}
    final_step = int(last.get("step") or step)
    limit_complete = stopped is None and final_step >= max_steps
    return {"learned": (mastery_onset is not None
                        or last.get("separation", 0) > floor),
            "reason": ("wall-clock stop" if stopped
                       else f"completed {max_steps:,}-step learning limit"
                       if limit_complete else "ceiling"),
            "learning_start_step": onset, "final": last,
            "steps": final_step,
            "samples": last.get("samples"), "stopped": stopped,
            "mastered": mastery_onset is not None,
            "memorization_step": mastery_onset,
            "label_learning_step": label_onset,
            "post_memorization_steps":
                max(0, final_step - mastery_onset)
                if mastery_onset is not None else 0,
            "post_memorization_complete":
                limit_complete and mastery_onset is not None,
            "training_limit_steps": max_steps,
            "training_limit_complete": limit_complete,
            "label_success": False,
            "label_success_step": None,
            "label_success_streak": label_success_streak,
            "validation_success": False,
            "validation_success_step": None,
            "validation_success_streak": label_success_streak,
            "label_success_accuracy_threshold": label_success_accuracy,
            "label_success_p_value_threshold": label_success_p_value,
            "label_success_consecutive_required": label_success_consecutive}


def run_sweep(truth_paths, base, out_root, *, node_limit=256, replicas=2,
              void_fractions=None, learning_rates=None, batch_sizes=None,
              activations=None, momentums=None, norms=None, init_gains=None,
              pool_dir=None, probe_dir=None, validation_probe_dir=None,
              confirmation_probe_dir=None, chunk=2000,
              max_steps=1_000_000, eps=0.02, patience=4,
              max_seconds_per_model=120.0,
              post_mastery_steps=None, prune_nonlearners=False,
              label_success_accuracy=0.95,
              label_success_p_value=0.01,
              label_success_consecutive=3,
              confirmation_permutations=9_999) -> dict:
    from spot.analysis import (
        random_baseline, void_ratio_effect, circumstance_summary,
        centroid_order_stability, trajectory_progress,
        factor_progress_summary,
    )
    from spot.labeling import read_outputs, labels_definable

    void_fractions = void_fractions or [1.0, 0.5, 0.0]
    learning_rates = learning_rates or [0.01, 0.03]
    batch_sizes = batch_sizes or batch_ladder(16)
    activations = activations or ["gelu", "relu", "tanh"]
    momentums = momentums or [0.0, 0.9]
    norms = norms or ["group", "none"]
    init_gains = init_gains or [1.0, 0.5, 2.0]
    validation_probe_dir = validation_probe_dir or probe_dir
    confirmation_probe_dir = confirmation_probe_dir or probe_dir
    out_root = Path(out_root); out_root.mkdir(parents=True, exist_ok=True)
    saved = out_root / "saved_models"; saved.mkdir(exist_ok=True)
    report_path = out_root / "report.jsonl"          # precondition: per-model learn-vs-void
    single_path = out_root / "single_model_report.jsonl"  # PRIMARY PREMISE
    single_summary_path = out_root / "single_model_levels.json"
    label_path = out_root / "label_report.jsonl"     # continuation: combinations
    secondary_path = out_root / "secondary_progress.jsonl"
    factor_progress_path = out_root / "factor_progress.json"
    status_path = out_root / "status.json"
    primary_nodes = [
        n for cluster in node_clusters(node_limit) for n in cluster]
    expected_primary_cells = (
        len(primary_nodes) * len(batch_sizes) * len(learning_rates)
        * len(momentums) * len(activations) * len(norms) * len(init_gains)
        * replicas * len(truth_paths))
    study_design = {
        "registered_before_experiment": True,
        "experiment_version": base.experiment_version,
        "primary_question":
            "Can one model trained on one image versus pure generated void "
            "define unseen labels from one scalar output?",
        "node_levels": primary_nodes,
        "node_limit_inclusive": node_limit,
        "batch_sizes": sorted(batch_sizes),
        "learning_rates": learning_rates,
        "momentums": momentums,
        "activations": activations,
        "norms": norms,
        "init_gains": init_gains,
        "truth_images": len(truth_paths),
        "replicas": replicas,
        "primary_cells": expected_primary_cells,
        "maximum_steps_per_cell": max_steps,
        "maximum_primary_optimizer_steps":
            expected_primary_cells * max_steps,
        "positive_distribution": {
            "meaning": "the single truth concept is present in the image",
            "sampling":
                "fresh counter-seeded random augmentation for every positive "
                "in every optimizer step",
            "base_transforms":
                "rotation, affine scale/shift, reflection, brightness, contrast",
            "context_background": "fresh independent uniform-pixel void",
            "truth_source_size": base.image_size,
            "context_canvas_size":
                base.image_size * base.aug_context_canvas_multiplier,
            "context_canvas_multiplier":
                base.aug_context_canvas_multiplier,
            "context_min_linear_occupancy":
                base.aug_context_min_scale,
            "context_scale_levels": base.aug_context_scales,
            "context_includes_full_frame": True,
            "truth_never_downscaled_below_source_size": True,
            "context_location": "uniform over every valid patch location",
            "context_edge_feather_fraction":
                base.aug_context_feather_fraction,
            "label_context_repeats": base.label_context_repeats,
        },
        "validation_every_steps": chunk,
        "validation_gate": {
            "accuracy_at_least": label_success_accuracy,
            "permutation_p_at_most": label_success_p_value,
            "consecutive_checks": label_success_consecutive,
            "permutations_per_check": 199,
        },
        "confirmation": {
            "independent_split": True,
            "single_use_per_validation_candidate": True,
            "permutations": confirmation_permutations,
            "accuracy_at_least": label_success_accuracy,
            "raw_p_at_most": label_success_p_value,
            "family_control": "Benjamini-Hochberg FDR q <= 0.05",
        },
        "fallback_rule":
            "unlock only after all primary cells complete and no confirmation "
            "survives the registered gate and FDR control",
        "secondary_analysis": {
            "role": "exploratory; never changes primary stopping or confirmation",
            "purpose":
                "retain subthreshold label-geometry movement, distinguish "
                "persistent progress from isolated chance spikes, measure "
                "retention during continued void training, and compare every "
                "registered factor after the grid is complete",
            "sustained_window_checks": 5,
            "factor_interpretation":
                "provisional until the exhaustive primary grid is complete",
        },
    }
    (out_root / "study_design.json").write_text(
        json.dumps(study_design, indent=1), encoding="utf-8")
    status_path.write_text(json.dumps({
        "state": "running",
        "experiment_version": base.experiment_version,
        "primary_expected_cells": expected_primary_cells,
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }, indent=1), encoding="utf-8")
    prior_by_sha = {
        row["config_sha256"]: row for row in _jsonl(report_path)
        if row.get("config_sha256")
    }
    prior_single_by_sha = {
        row["config_sha256"]: row for row in _jsonl(single_path)
        if row.get("config_sha256")
    }
    manifest_path = saved / "manifest.jsonl"
    manifested = {row.get("model") for row in _jsonl(manifest_path)}
    anchors_by_vf = {vf: [] for vf in void_fractions}
    anchor_shas_by_vf = {vf: set() for vf in void_fractions}
    result = {}
    prior_premise = _jsonl(label_path)
    premise_look = len(prior_premise)

    def premise_key(row):
        return tuple(row.get(k) for k in (
            "fallback_stage", "void_fraction", "anchors"))

    emitted_premise = {premise_key(row) for row in prior_premise}

    def register_anchor(cfg, label, rd, n, replica, vf):
        if cfg.sha256() in anchor_shas_by_vf[vf]:
            return next(a for a in anchors_by_vf[vf]
                        if a["config_sha256"] == cfg.sha256())
        anchor = {"label": label, "cfg": cfg, "dir": str(rd),
                  "n_nodes": n, "replica": replica,
                  "config_sha256": cfg.sha256()}
        anchors_by_vf[vf].append(anchor)
        anchor_shas_by_vf[vf].add(cfg.sha256())
        return anchor

    def emit_single_model(cfg, model_row, anchor):
        """One-time confirmation test for a validation-selected frozen model.

        The repeatedly viewed validation probes are never used for the paper's
        confirmatory claim. Only a model that passes the sustained validation
        gate is opened on the independent CIFAR-10 test-split probes.
        """
        sha = cfg.sha256()
        validation_success = bool(model_row.get(
            "validation_success", model_row.get("label_success")))
        if model_row.get("learned") and not (
                model_row.get("training_limit_complete")
                or validation_success):
            return None
        previous = prior_single_by_sha.get(sha)
        if previous and int(previous.get("training_step") or 0) >= int(
                model_row.get("steps") or 0):
            return previous
        primary = abs(float(cfg.void_fraction) - 1.0) < 1e-12
        base_row = {
            "primary": primary,
            "phase": "primary_pure_void" if primary else "void_ratio_continuation",
            "eligible": bool(
                validation_success and anchor and confirmation_probe_dir),
            "validation_success": validation_success,
            "validation_success_step": model_row.get(
                "validation_success_step", model_row.get("label_success_step")),
            "confirmation_set_role": "untouched_confirmation",
            "confirmation_permutations": confirmation_permutations,
            "confirmation_accuracy_threshold": label_success_accuracy,
            "confirmation_p_value_threshold": label_success_p_value,
            "node": cfg.n_nodes, "batch_size": cfg.batch_size, "lr": cfg.lr,
            "momentum": cfg.momentum, "activation": cfg.activation,
            "norm": cfg.norm, "init_gain": cfg.init_gain,
            "void_fraction": cfg.void_fraction,
            "replica": model_row.get("replica"), "label": model_row.get("label"),
            "config_sha256": sha, "run_dir": model_row.get("run_dir"),
            "learning_start_step": model_row.get("learning_start_step"),
            "memorization_step": model_row.get("memorization_step"),
            "label_learning_step": model_row.get("label_learning_step"),
            "training_step": model_row.get("steps"),
            "post_memorization_steps":
                model_row.get("post_memorization_steps", 0),
            "post_memorization_complete":
                model_row.get("post_memorization_complete", False),
            "training_limit_steps": model_row.get("training_limit_steps"),
            "training_limit_complete":
                model_row.get("training_limit_complete", False),
            "validation_success_streak":
                model_row.get("validation_success_streak",
                              model_row.get("label_success_streak", 0)),
            "mastery": model_row.get("mastery"),
        }
        if not validation_success:
            verdict = {
                "definable": False, "min_models": None, "full_accuracy": None,
                "best_accuracy": None, "null_p95": None, "p_value": None,
                "chance": None, "curve": {}, "curve_best": {},
                "curve_null_p95": {},
                "confirmation_evaluated": False,
                "reason": "did not reach the preregistered validation gate",
            }
        elif anchor is None or not confirmation_probe_dir:
            verdict = {
                "definable": False, "min_models": None, "full_accuracy": None,
                "best_accuracy": None, "null_p95": None, "p_value": None,
                "chance": None, "curve": {}, "curve_best": {},
                "curve_null_p95": {}, "confirmation_evaluated": False,
                "reason": "confirmation set or frozen checkpoint unavailable",
            }
        else:
            try:
                sigs = read_outputs([anchor], confirmation_probe_dir)
                verdict = {
                    **labels_definable(
                        sigs, permutations=confirmation_permutations),
                    "confirmation_evaluated": True,
                }
                random_sigs = read_outputs(
                    [anchor], confirmation_probe_dir, use_checkpoint=False)
                random_verdict = labels_definable(
                    random_sigs, permutations=min(
                        999, confirmation_permutations))
                verdict.update({
                    "untrained_full_accuracy":
                        random_verdict.get("full_accuracy"),
                    "untrained_p_value": random_verdict.get("p_value"),
                })
            except Exception as exc:
                verdict = {
                    "definable": False, "min_models": None,
                    "full_accuracy": None, "best_accuracy": None,
                    "null_p95": None, "p_value": None, "chance": None,
                    "curve": {}, "curve_best": {}, "curve_null_p95": {},
                    "confirmation_evaluated": False,
                    "reason":
                        f"single-model confirmation error: {repr(exc)[:180]}",
                }
        row = {**base_row, **verdict}
        with single_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, default=str) + "\n")
        prior_single_by_sha[sha] = row
        single_summary_path.write_text(
            json.dumps(single_model_summary(list(prior_single_by_sha.values())),
                       indent=1, default=str),
            encoding="utf-8")
        return row

    def trace_label_progress(cfg, rd, train_row, actual_step,
                             mastery_onset, replica):
        """Repeated validation trajectory used for screening and stopping.

        These p-values are descriptive screening statistics, not the final
        inferential claim; confirmation uses a different image split once.
        """
        if not validation_probe_dir or not (
                Path(rd) / "checkpoint.pt").exists():
            return {}
        path = Path(rd) / "label_trajectory.jsonl"
        existing = _jsonl(path)
        for old in existing:
            if old.get("step") == actual_step:
                return old
        anchor = {"label": cfg.label, "cfg": cfg, "dir": str(rd),
                  "n_nodes": cfg.n_nodes, "replica": replica,
                  "config_sha256": cfg.sha256()}
        sigs = read_outputs([anchor], validation_probe_dir)
        verdict = labels_definable(sigs, permutations=199)
        by_tag = {}
        all_outputs = []
        for probe in sigs.get("probes", {}).values():
            value = float(probe["signature"][0])
            by_tag.setdefault(probe["group"], []).append(value)
            all_outputs.append(value)
        tag_outputs = {}
        centroids, within = [], []
        for tag, vals in sorted(by_tag.items()):
            mean = statistics.fmean(vals)
            sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
            centroids.append(mean); within.append(sd)
            tag_outputs[tag] = {
                "mean": round(mean, 5), "std": round(sd, 5),
                "min": round(min(vals), 5), "max": round(max(vals), 5),
            }
        within_mean = statistics.fmean(within) if within else None
        between_spread = (
            statistics.pstdev(centroids) if len(centroids) > 1 else 0.0)
        consistency = (
            between_spread / max(1e-9, within_mean)
            if within_mean is not None else None)
        geometry_score = (
            between_spread / (between_spread + within_mean)
            if within_mean is not None
            and between_spread + within_mean > 1e-12 else 0.0)
        previous_tags = (
            existing[-1].get("tag_outputs") or {} if existing else {})
        ordering_stability = centroid_order_stability(
            previous_tags, tag_outputs) if previous_tags else None
        output_mean = statistics.fmean(all_outputs) if all_outputs else None
        output_std = (
            statistics.pstdev(all_outputs) if len(all_outputs) > 1 else 0.0)
        output_range = (
            max(all_outputs) - min(all_outputs) if all_outputs else None)
        trace = {
            "step": actual_step, "samples": train_row.get("samples"),
            "phase": ("post_memorization"
                      if mastery_onset is not None
                      and actual_step >= mastery_onset
                      else "pre_memorization"),
            "memorization_step": mastery_onset,
            "mastery": train_row.get("mastery"),
            "mem_score": train_row.get("mem_score"),
            "void_score": train_row.get("void_score"),
            "full_accuracy": verdict.get("full_accuracy"),
            "chance": verdict.get("chance"),
            "null_p95": verdict.get("null_p95"),
            "p_value": verdict.get("p_value"),
            "null_mean": verdict.get("null_mean"),
            "null_std": verdict.get("null_std"),
            "chance_corrected_accuracy":
                verdict.get("chance_corrected_accuracy"),
            "permutation_percentile":
                verdict.get("permutation_percentile"),
            "label_separation_eta2":
                verdict.get("label_separation_eta2"),
            "separation_null_mean":
                verdict.get("separation_null_mean"),
            "separation_null_std":
                verdict.get("separation_null_std"),
            "separation_null_p95":
                verdict.get("separation_null_p95"),
            "separation_excess":
                verdict.get("separation_excess"),
            "separation_p_value":
                verdict.get("separation_p_value"),
            "label_structure": bool(verdict.get("definable")),
            "success_accuracy_threshold": label_success_accuracy,
            "success_p_value_threshold": label_success_p_value,
            "within_tag_std_mean":
                round(within_mean, 6) if within_mean is not None else None,
            "between_tag_centroid_spread": round(between_spread, 6),
            "tag_consistency_ratio":
                round(consistency, 6) if consistency is not None else None,
            "label_geometry_score": round(geometry_score, 6),
            "centroid_order_stability": ordering_stability,
            "output_mean":
                round(output_mean, 6) if output_mean is not None else None,
            "output_std": round(output_std, 6),
            "output_range":
                round(output_range, 6) if output_range is not None else None,
            "output_saturation_positive_fraction": round(
                sum(value >= 0.9 for value in all_outputs)
                / max(1, len(all_outputs)), 6),
            "output_saturation_negative_fraction": round(
                sum(value <= -0.9 for value in all_outputs)
                / max(1, len(all_outputs)), 6),
            "tag_outputs": tag_outputs,
            "factors": {
                "node": cfg.n_nodes, "batch_size": cfg.batch_size,
                "lr": cfg.lr, "momentum": cfg.momentum,
                "activation": cfg.activation, "norm": cfg.norm,
                "init_gain": cfg.init_gain, "truth": cfg.label,
                "replica": replica, "void_fraction": cfg.void_fraction,
            },
            "dataset_role": "repeated_validation_and_stopping",
            "inferential": False,
            "exploratory": True,
        }
        trace["secondary_progress"] = trajectory_progress(existing + [trace])
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(trace) + "\n")
        (out_root / "secondary_live.json").write_text(
            json.dumps({
                "config_sha256": cfg.sha256(),
                "run_dir": Path(rd).name,
                "step": actual_step,
                "memorization_step": mastery_onset,
                "latest_accuracy": verdict.get("full_accuracy"),
                "latest_p_value": verdict.get("p_value"),
                "latest_label_separation_eta2":
                    verdict.get("label_separation_eta2"),
                "latest_separation_excess":
                    verdict.get("separation_excess"),
                "latest_separation_p_value":
                    verdict.get("separation_p_value"),
                "factors": trace["factors"],
                **trace["secondary_progress"],
            }, indent=1),
            encoding="utf-8")
        return trace

    def emit_secondary_progress(cfg, model_row, rd):
        """Persist the added subthreshold analysis without touching the
        registered primary gate."""
        progress = trajectory_progress(
            _jsonl(Path(rd) / "label_trajectory.jsonl"))
        secondary = {
            "config_sha256": cfg.sha256(),
            "run_dir": Path(rd).name,
            "void_fraction": cfg.void_fraction,
            "node": cfg.n_nodes,
            "batch_size": cfg.batch_size,
            "lr": cfg.lr,
            "momentum": cfg.momentum,
            "activation": cfg.activation,
            "norm": cfg.norm,
            "init_gain": cfg.init_gain,
            "label": cfg.label,
            "replica": model_row.get("replica"),
            "steps": model_row.get("steps"),
            "mastered": model_row.get("mastered", False),
            "memorization_step": model_row.get("memorization_step"),
            "training_limit_complete":
                model_row.get("training_limit_complete", False),
            "validation_success":
                model_row.get("validation_success", False),
            **progress,
        }
        prior_secondary = {
            row.get("config_sha256"): row for row in _jsonl(secondary_path)
            if row.get("config_sha256")
        }
        prior_secondary[cfg.sha256()] = secondary
        secondary_rows = list(prior_secondary.values())
        secondary_path.write_text(
            "".join(json.dumps(row) + "\n" for row in secondary_rows),
            encoding="utf-8")
        # Early cells are useful for live inspection. At scale, refresh every
        # 100 cells to avoid an O(n^2) rewrite while retaining an end-of-grid
        # report.
        if len(secondary_rows) <= 10 or len(secondary_rows) % 100 == 0:
            factor_progress_path.write_text(
                json.dumps(factor_progress_summary(
                    secondary_rows,
                    expected_primary_cells=expected_primary_cells),
                    indent=1),
                encoding="utf-8")
        return progress

    def emit_combination(vf, fallback_stage):
        """Conditional fallback: combine saved models only after the exhaustive
        one-model/pure-void grid has proven that no single model passes."""
        nonlocal premise_look
        anchors = anchors_by_vf[vf]
        if (not validation_probe_dir or not confirmation_probe_dir
                or len(anchors) < 2):
            return
        key = (fallback_stage, vf, len(anchors))
        if key in emitted_premise:
            return
        try:
            validation_sigs = read_outputs(anchors, validation_probe_dir)
            validation_verdict = labels_definable(
                validation_sigs, permutations=199)
            confirmation_sigs = read_outputs(
                anchors, confirmation_probe_dir)
            verdict = labels_definable(
                confirmation_sigs,
                permutations=confirmation_permutations)
            (out_root / "signatures_latest.json").write_text(
                json.dumps(confirmation_sigs), encoding="utf-8")
            premise_look += 1
            lrow = {"phase": "conditional_fallback_multi_model",
                    "fallback_stage": fallback_stage,
                    "primary_pure_void_single_model_failed": True,
                    "void_fraction": vf,
                    "anchors": len(anchors), "look_index": premise_look,
                    "validation_full_accuracy":
                        validation_verdict.get("full_accuracy"),
                    "validation_p_value":
                        validation_verdict.get("p_value"),
                    "confirmation_set_role": "untouched_confirmation",
                    "confirmation_permutations":
                        confirmation_permutations,
                    **verdict}
            with label_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(lrow, default=str) + "\n")
            emitted_premise.add(key)
        except Exception as exc:
            (out_root / "label_error.txt").write_text(
                repr(exc)[:300], encoding="utf-8")

    def primary_gate():
        primary = {
            sha: row for sha, row in prior_by_sha.items()
            if abs(float(row.get("void_fraction", -1.0)) - 1.0) < 1e-12
        }
        completed = {
            sha: row for sha, row in primary.items()
            if row.get("validation_success")
            or (row.get("training_limit_complete")
                and int(row.get("steps") or 0) >= max_steps)
        }
        summary = single_model_summary(
            list(prior_single_by_sha.values()))
        succeeded = summary.get("confirmed_models_fdr_0_05", 0)
        exhaustive = len(completed) >= expected_primary_cells
        return {
            "primary_expected_cells": expected_primary_cells,
            "primary_completed_cells": len(completed),
            "primary_validation_candidates":
                summary.get("validation_candidates", 0),
            "primary_successful_cells": succeeded,
            "primary_exhaustive": exhaustive,
            "primary_succeeded": succeeded > 0,
            "primary_proven_failed": exhaustive and not succeeded,
            "fallback_unlocked": exhaustive and not succeeded,
        }

    # PRIMARY phase first. Lower void and multiple models remain locked unless
    # the complete one-model/100%-void grid reaches a negative conclusion.
    ordered_vfs = sorted(
        void_fractions,
        key=lambda v: (0 if abs(float(v) - 1.0) < 1e-12 else 1, -float(v)))
    for vf in ordered_vfs:
        if abs(float(vf) - 1.0) >= 1e-12:
            gate = primary_gate()
            if not gate["fallback_unlocked"]:
                break
        for ci, cluster in enumerate(node_clusters(node_limit)):
            for n in cluster:
                for bs in sorted(batch_sizes):
                    for lr, momentum in product(learning_rates, momentums):
                        for act, norm, init_gain in product(
                                activations, norms, init_gains):
                            for replica in range(replicas):
                                for tp in truth_paths:
                                    label = Path(tp).stem
                                    cfg = model_config(
                                        base, label, n, lr, bs, act, vf,
                                        replica, momentum, norm, init_gain)
                                    if (momentum, norm, init_gain) == (
                                            0.0, "group", 1.0):
                                        # Preserve the original path for the
                                        # default factor cell so its compatible
                                        # checkpoint resumes toward 1,000,000.
                                        rd = out_root / (
                                            f"n{n}-v{vf:.2f}-lr{lr}-b{bs}-"
                                            f"{act}-{label}-r{replica}-"
                                            f"{cfg.sha256()[:8]}")
                                    else:
                                        rd = out_root / (
                                            f"n{n}-v{vf:.2f}-lr{lr}-"
                                            f"m{momentum}-b{bs}-{act}-{norm}-"
                                            f"g{init_gain}-{label}-r{replica}-"
                                            f"{cfg.sha256()[:8]}")
                                    prior = prior_by_sha.get(cfg.sha256())
                                    prior_complete = (
                                        prior and not prior.get("stopped")
                                        and (
                                            prior.get("validation_success")
                                            or (
                                                prior.get(
                                                    "training_limit_complete")
                                                and int(
                                                    prior.get("steps") or 0)
                                                >= max_steps)))
                                    if prior_complete:
                                        result = prior
                                        progress = emit_secondary_progress(
                                            cfg, prior, rd)
                                        prior["secondary_analysis"] = progress
                                        anchor = None
                                        if prior.get("learned") and (rd / "checkpoint.pt").exists():
                                            anchor = register_anchor(
                                                cfg, label, rd, n, replica, vf)
                                        emit_single_model(cfg, prior, anchor)
                                        continue
                                    try:
                                        null = random_baseline(cfg, tp)
                                        res = train_to_mastery(
                                            cfg, tp, rd, pool_dir=pool_dir, chunk=chunk,
                                            max_steps=max_steps, floor=null["p95"], eps=eps,
                                            patience=patience,
                                            max_seconds=max_seconds_per_model,
                                            post_mastery_steps=post_mastery_steps,
                                            prune_nonlearners=prune_nonlearners,
                                            label_success_accuracy=
                                                label_success_accuracy,
                                            label_success_p_value=
                                                label_success_p_value,
                                            label_success_consecutive=
                                                label_success_consecutive,
                                            progress_callback=(
                                                lambda c, d, r, s, m, rep=replica:
                                                trace_label_progress(
                                                    c, d, r, s, m, rep)))
                                    except Exception as exc:
                                        with (out_root / "failures.jsonl").open(
                                                "a", encoding="utf-8") as fh:
                                            fh.write(json.dumps({
                                                "dir": str(rd),
                                                "error": repr(exc)[:300]}) + "\n")
                                        continue
                                    fin = res.get("final") or {}
                                    row = {
                                        "node": n, "void_fraction": vf, "lr": lr,
                                        "batch_size": bs, "momentum": momentum,
                                        "activation": act, "norm": norm,
                                        "init_gain": init_gain,
                                        "replica": replica, "label": label,
                                        "null_floor": null["p95"],
                                        "null_mean": null["mean"],
                                        "separation": fin.get("separation"),
                                        "augment_mastery": fin.get("augment_mastery"),
                                        "presence_scale_mastery":
                                            fin.get("presence_scale_mastery"),
                                        "weakest_presence_scale_mastery":
                                            fin.get(
                                                "weakest_presence_scale_mastery"),
                                        "void_reject": fin.get("void_reject"),
                                        "mastery": fin.get("mastery"),
                                        "learned": res["learned"],
                                        "reason": res["reason"],
                                        "learning_start_step":
                                            res.get("learning_start_step"),
                                        "learning_start_samples":
                                            (res.get("learning_start_step") or 0) * 2 * bs,
                                        "steps": res.get("steps"),
                                        "mastered": res.get("mastered", False),
                                        "memorization_step":
                                            res.get("memorization_step"),
                                        "label_learning_step":
                                            res.get("label_learning_step"),
                                        "post_memorization_steps":
                                            res.get("post_memorization_steps", 0),
                                        "post_memorization_complete":
                                            res.get("post_memorization_complete",
                                                    False),
                                        "training_limit_steps": max_steps,
                                        "training_limit_complete":
                                            res.get("training_limit_complete",
                                                    False),
                                        "validation_success":
                                            res.get("label_success", False),
                                        "validation_success_step":
                                            res.get("label_success_step"),
                                        "validation_success_streak":
                                            res.get("label_success_streak", 0),
                                        "validation_accuracy_threshold":
                                            label_success_accuracy,
                                        "validation_p_value_threshold":
                                            label_success_p_value,
                                        "validation_consecutive_required":
                                            label_success_consecutive,
                                        "stopped": res.get("stopped"),
                                        "config_sha256": cfg.sha256(),
                                        "run_dir": rd.name,
                                        "experiment_version":
                                            cfg.experiment_version,
                                    }
                                    row["secondary_analysis"] = (
                                        emit_secondary_progress(cfg, row, rd))
                                    if res.get("stopped"):
                                        with (out_root / "stops.jsonl").open(
                                                "a", encoding="utf-8") as fh:
                                            fh.write(json.dumps({
                                                "run_dir": rd.name,
                                                "config_sha256": cfg.sha256(),
                                                "stopped": res["stopped"]}) + "\n")
                                    anchor = None
                                    if res["learned"] and (rd / "checkpoint.pt").exists():
                                        shutil.copy(
                                            rd / "checkpoint.pt",
                                            saved / f"{rd.name}.pt")
                                        anchor = register_anchor(
                                            cfg, label, rd, n, replica, vf)
                                        model_name = f"{rd.name}.pt"
                                        if model_name not in manifested:
                                            with manifest_path.open(
                                                    "a", encoding="utf-8") as fh:
                                                fh.write(json.dumps({
                                                    "model": model_name,
                                                    "truth": label,
                                                    "n_nodes": n, "lr": lr,
                                                    "momentum": momentum,
                                                    "batch_size": bs,
                                                    "activation": act,
                                                    "norm": norm,
                                                    "init_gain": init_gain,
                                                    "void_fraction": vf,
                                                    "separation":
                                                        fin.get("separation"),
                                                    "mastery": fin.get("mastery"),
                                                    "config_sha256":
                                                        cfg.sha256()}) + "\n")
                                            manifested.add(model_name)
                                    confirmation = emit_single_model(
                                        cfg, row, anchor) or {}
                                    row.update({
                                        "confirmation_evaluated":
                                            confirmation.get(
                                                "confirmation_evaluated",
                                                False),
                                        "confirmation_full_accuracy":
                                            confirmation.get("full_accuracy"),
                                        "confirmation_null_p95":
                                            confirmation.get("null_p95"),
                                        "confirmation_p_value":
                                            confirmation.get("p_value"),
                                        "confirmation_definable":
                                            confirmation.get(
                                                "definable", False),
                                        "confirmation_untrained_accuracy":
                                            confirmation.get(
                                                "untrained_full_accuracy"),
                                    })
                                    with report_path.open(
                                            "a", encoding="utf-8") as fh:
                                        fh.write(json.dumps(row) + "\n")
                                    prior_by_sha[cfg.sha256()] = row
                                    result = row
        if abs(float(vf) - 1.0) < 1e-12:
            gate = primary_gate()
            (out_root / "fallback_gate.json").write_text(
                json.dumps(gate, indent=1), encoding="utf-8")
            if gate["fallback_unlocked"]:
                # Relax only the one-model constraint first while preserving
                # 100% void. Lower-void single models follow in the outer loop.
                emit_combination(
                    vf, "multiple_models_pure_void")
        else:
            # Both assumptions are relaxed only after this lower-void
            # one-model arm has completed.
            emit_combination(
                vf, "multiple_models_loosened_void")
    rows = _jsonl(report_path)
    (out_root / "void_ratio_effect.json").write_text(json.dumps(void_ratio_effect(rows), indent=1))
    (out_root / "circumstances.json").write_text(json.dumps(circumstance_summary(rows), indent=1))
    factor_progress_path.write_text(
        json.dumps(factor_progress_summary(
            _jsonl(secondary_path),
            expected_primary_cells=expected_primary_cells), indent=1),
        encoding="utf-8")
    gate = primary_gate()
    status_path.write_text(json.dumps({
        "state": ("primary_succeeded" if gate["primary_succeeded"]
                  else "fallback_finished" if gate["fallback_unlocked"]
                  else "primary_incomplete"),
        "experiment_version": base.experiment_version,
        "finished_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "model_rows": len(rows),
        "learned_models": sum(1 for row in rows if row.get("learned")),
        "single_model_premise_rows": len(_jsonl(single_path)),
        "combination_continuation_rows": len(_jsonl(label_path)),
        **gate,
    }, indent=1), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(prog="spot.battery")
    ap.add_argument("--truths", nargs="+", required=True)
    ap.add_argument("--pool-dir", default=None)
    ap.add_argument("--probe-dir", default=None,
                    help="legacy: use one probe directory for both roles")
    ap.add_argument("--validation-probe-dir", default=None)
    ap.add_argument("--confirmation-probe-dir", default=None)
    ap.add_argument("--node-limit", type=int, default=256)
    ap.add_argument("--replicas", type=int, default=2)
    ap.add_argument("--void-fractions", nargs="+", type=float, default=[1.0, 0.5, 0.0])
    ap.add_argument("--learning-rates", nargs="+", type=float, default=[0.01, 0.03])
    ap.add_argument("--batch-sizes", nargs="+", type=int, default=[1, 16])
    ap.add_argument("--activations", nargs="+", default=["gelu", "relu", "tanh"])
    ap.add_argument("--momentums", nargs="+", type=float, default=[0.0, 0.9])
    ap.add_argument("--norms", nargs="+", default=["group", "none"])
    ap.add_argument("--init-gains", nargs="+", type=float,
                    default=[1.0, 0.5, 2.0])
    args = ap.parse_args()
    out = Path(__file__).resolve().parent.parent / "runs" / "sweep"
    res = run_sweep(args.truths, SpotConfig(), out, node_limit=args.node_limit,
                    replicas=args.replicas, void_fractions=args.void_fractions,
                    learning_rates=args.learning_rates, batch_sizes=args.batch_sizes,
                    activations=args.activations, momentums=args.momentums,
                    norms=args.norms, init_gains=args.init_gains,
                    pool_dir=args.pool_dir, probe_dir=args.probe_dir,
                    validation_probe_dir=args.validation_probe_dir,
                    confirmation_probe_dir=args.confirmation_probe_dir)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
