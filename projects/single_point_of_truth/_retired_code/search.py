# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/search.py
#
# Adaptive, multi-fidelity search over the complete registered model space.
# The search network never labels images and never supplies training data to a
# candidate. It only maps configuration vectors to validation outcome vectors
# so scarce optimizer steps can be allocated intelligently.
from __future__ import annotations

import datetime as dt
import json
import math
import shutil
import statistics
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from spot.battery import model_config
from spot.config import SpotConfig


NODES = (1, 2, 3, 4, 6, 9, 13, 19, 28, 42, 63, 94, 141, 211, 256)
BATCHES = (1, 2, 4, 8, 16)
LEARNING_RATES = (0.01, 0.03)
MOMENTUMS = (0.0, 0.9)
ACTIVATIONS = ("gelu", "relu", "tanh")
NORMS = ("group", "none")
INIT_GAINS = (0.5, 1.0, 2.0)

# One and only one prospectively selected champion reaches 1,000,000.
RUNG_BUDGETS = (10_000, 100_000, 300_000, 1_000_000)
RUNG_COUNTS = (64, 16, 4, 1)
SEED_CONFIGS = 48
SURROGATE_CONFIGS = RUNG_COUNTS[0] - SEED_CONFIGS
EVALUATE_EVERY = 10_000

OUTCOME_NAMES = (
    "mastery",
    "weakest_presence_scale_mastery",
    "final_accuracy_excess",
    "recent_sustained_accuracy_excess",
    "final_separation_excess",
    "recent_sustained_separation_excess",
    "recent_geometry_score",
    "recent_centroid_order_stability",
    "accuracy_excess_trend_per_100k_steps",
    "separation_excess_trend_per_100k_steps",
)


def _jsonl(path: Path) -> list:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except (ValueError, json.JSONDecodeError):
            continue
    return rows


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, default=str), encoding="utf-8")


def _append_jsonl(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(value, default=str) + "\n")


def factor_dimension_names(truth_count: int = 6) -> list[str]:
    return (
        ["log_nodes", "log_batch", "learning_rate", "momentum"]
        + [f"activation_{name}" for name in ACTIVATIONS]
        + ["norm_group", "log_init_gain"]
        + [f"truth_{index}" for index in range(truth_count)]
        + ["replica"]
    )


def configuration_vector(
        cfg: SpotConfig, truth_index: int, replica: int,
        truth_count: int = 6) -> np.ndarray:
    """Mixed factors as a bounded vector for the search surrogate."""
    node = math.log2(max(1, cfg.n_nodes)) / math.log2(max(NODES))
    batch = math.log2(max(1, cfg.batch_size)) / math.log2(max(BATCHES))
    lr = LEARNING_RATES.index(cfg.lr) / max(1, len(LEARNING_RATES) - 1)
    momentum = MOMENTUMS.index(cfg.momentum) / max(1, len(MOMENTUMS) - 1)
    activation = [float(cfg.activation == name) for name in ACTIVATIONS]
    norm = float(cfg.norm == "group")
    gain = (math.log2(cfg.init_gain) - math.log2(min(INIT_GAINS))) / (
        math.log2(max(INIT_GAINS)) - math.log2(min(INIT_GAINS)))
    truth = [float(index == truth_index) for index in range(truth_count)]
    rep = float(replica)
    return np.asarray(
        [node, batch, lr, momentum, *activation, norm, gain, *truth, rep],
        dtype=np.float32)


def enumerate_candidates(
        truth_paths, base: SpotConfig, replicas: int = 2) -> list[dict]:
    truths = [Path(path) for path in truth_paths]
    candidates = []
    for (nodes, batch, lr, momentum, activation, norm, gain,
         truth_index, replica) in product(
            NODES, BATCHES, LEARNING_RATES, MOMENTUMS, ACTIVATIONS,
            NORMS, INIT_GAINS, range(len(truths)), range(replicas)):
        truth = truths[truth_index]
        cfg = model_config(
            base, truth.stem, nodes, lr, batch, activation, 1.0, replica,
            momentum=momentum, norm=norm, init_gain=gain)
        candidates.append({
            "id": cfg.sha256()[:16],
            "config_sha256": cfg.sha256(),
            "cfg": cfg,
            "truth_path": str(truth),
            "truth_index": truth_index,
            "replica": replica,
            "vector": configuration_vector(
                cfg, truth_index, replica, len(truths)),
            "factors": {
                "node": nodes, "batch_size": batch, "lr": lr,
                "momentum": momentum, "activation": activation,
                "norm": norm, "init_gain": gain,
                "truth": truth.stem, "replica": replica,
                "void_fraction": 1.0,
            },
        })
    return candidates


def space_filling_candidates(
        candidates: list[dict], count: int, seed: int,
        excluded: set[str] | None = None) -> list[dict]:
    """Balanced mixed-level design, with maximin fallback for generic vectors."""
    excluded = excluded or set()
    pool = [candidate for candidate in candidates
            if candidate["id"] not in excluded]
    if count >= len(pool):
        return pool
    factor_keys = (
        "node", "batch_size", "lr", "momentum", "activation", "norm",
        "init_gain", "truth", "replica")
    if pool and all(
            isinstance(candidate.get("factors"), dict)
            and all(key in candidate["factors"] for key in factor_keys)
            for candidate in pool):
        rng = np.random.default_rng(seed)
        levels = {
            key: sorted(
                {candidate["factors"][key] for candidate in pool},
                key=str)
            for key in factor_keys
        }
        columns = {}
        for key in factor_keys:
            values = (
                levels[key] * math.ceil(count / len(levels[key])))[:count]
            rng.shuffle(values)
            columns[key] = values
        lookup = {
            tuple(candidate["factors"][key] for key in factor_keys):
                candidate
            for candidate in pool
        }
        selected, used = [], set()
        for index in range(count):
            key = tuple(columns[name][index] for name in factor_keys)
            candidate = lookup.get(key)
            if candidate is None or candidate["id"] in used:
                remaining = [
                    item for item in pool if item["id"] not in used]
                if not selected:
                    candidate = remaining[int(rng.integers(0, len(remaining)))]
                else:
                    chosen = np.stack([item["vector"] for item in selected])
                    candidate = max(
                        remaining,
                        key=lambda item: float(np.min(np.sum(
                            (chosen - item["vector"]) ** 2, axis=1))))
            selected.append(candidate)
            used.add(candidate["id"])
        return selected
    matrix = np.stack([candidate["vector"] for candidate in pool])
    rng = np.random.default_rng(seed)
    chosen = [int(rng.integers(0, len(pool)))]
    min_distance = np.sum((matrix - matrix[chosen[0]]) ** 2, axis=1)
    min_distance[chosen[0]] = -1
    while len(chosen) < count:
        index = int(np.argmax(min_distance))
        chosen.append(index)
        distance = np.sum((matrix - matrix[index]) ** 2, axis=1)
        min_distance = np.minimum(min_distance, distance)
        min_distance[chosen] = -1
    return [pool[index] for index in chosen]


def outcome_vector(metrics: dict, progress: dict) -> np.ndarray:
    values = {
        "mastery": metrics.get("mastery"),
        "weakest_presence_scale_mastery":
            metrics.get("weakest_presence_scale_mastery"),
        **progress,
    }
    return np.asarray([
        float(values.get(name) if values.get(name) is not None else 0.0)
        for name in OUTCOME_NAMES
    ], dtype=np.float32)


def outcome_utility(vector) -> float:
    """Preregistered scalarization; the complete vector is always retained."""
    value = dict(zip(OUTCOME_NAMES, np.asarray(vector, dtype=float)))
    order = (max(-1.0, min(1.0, value[
        "recent_centroid_order_stability"])) + 1.0) / 2.0
    return float(
        0.10 * np.clip(value["mastery"], 0, 1)
        + 0.10 * np.clip(
            value["weakest_presence_scale_mastery"], 0, 1)
        + 0.15 * np.clip(value["final_accuracy_excess"], -1, 1)
        + 0.15 * np.clip(
            value["recent_sustained_accuracy_excess"], -1, 1)
        + 0.20 * np.clip(value["final_separation_excess"], -1, 1)
        + 0.20 * np.clip(
            value["recent_sustained_separation_excess"], -1, 1)
        + 0.05 * np.clip(value["recent_geometry_score"], 0, 1)
        + 0.05 * order)


class NeuralSurrogateEnsemble:
    """Small bootstrapped MLP ensemble: factor vector -> outcome vector."""

    def __init__(self, members: int = 5, seed: int = 271828):
        self.members = members
        self.seed = seed
        self.models = []
        self.y_mean = None
        self.y_scale = None

    def fit(self, x, y, epochs: int = 220):
        import torch
        import torch.nn as nn

        x = np.asarray(x, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        if len(x) < 4:
            raise ValueError("at least four observations train the surrogate")
        self.y_mean = y.mean(axis=0)
        self.y_scale = y.std(axis=0)
        self.y_scale[self.y_scale < 1e-4] = 1.0
        yz = (y - self.y_mean) / self.y_scale
        self.models = []
        for member in range(self.members):
            torch.manual_seed(self.seed + member)
            rng = np.random.default_rng(self.seed + member)
            sample = rng.integers(0, len(x), size=len(x))
            tx = torch.from_numpy(x[sample])
            ty = torch.from_numpy(yz[sample])
            net = nn.Sequential(
                nn.Linear(x.shape[1], 32), nn.Tanh(),
                nn.Linear(32, 32), nn.Tanh(),
                nn.Linear(32, y.shape[1]))
            optimizer = torch.optim.Adam(net.parameters(), lr=0.015)
            for _ in range(epochs):
                optimizer.zero_grad()
                loss = (net(tx) - ty).pow(2).mean()
                loss.backward()
                optimizer.step()
            net.eval()
            self.models.append(net)
        return self

    def predict(self, x):
        import torch

        x = np.asarray(x, dtype=np.float32)
        with torch.no_grad():
            tx = torch.from_numpy(x)
            predictions = np.stack([
                model(tx).numpy() * self.y_scale + self.y_mean
                for model in self.models
            ])
        return predictions.mean(axis=0), predictions.std(axis=0)


def surrogate_acquisition(
        candidates: list[dict], observations: list[dict], count: int,
        seed: int) -> list[dict]:
    """Outcome UCB plus distance: predicted winners and unexplored regions."""
    seen = {row["candidate_id"] for row in observations}
    pool = [candidate for candidate in candidates
            if candidate["id"] not in seen]
    x = np.stack([
        np.asarray(row["configuration_vector"], dtype=np.float32)
        for row in observations
    ])
    y = np.stack([
        np.asarray(row["outcome_vector"], dtype=np.float32)
        for row in observations
    ])
    surrogate = NeuralSurrogateEnsemble(seed=seed).fit(x, y)
    pool_x = np.stack([candidate["vector"] for candidate in pool])
    mean, std = surrogate.predict(pool_x)
    predicted = np.asarray([outcome_utility(row) for row in mean])
    uncertainty = np.mean(std, axis=1)
    distance = np.sqrt(
        np.min(np.sum((pool_x[:, None, :] - x[None, :, :]) ** 2, axis=2),
               axis=1))
    for values in (predicted, uncertainty, distance):
        span = float(values.max() - values.min())
        if span > 1e-12:
            values -= values.min()
            values /= span
        else:
            values[:] = 0
    acquisition = 0.60 * predicted + 0.25 * uncertainty + 0.15 * distance
    order = np.argsort(-acquisition, kind="stable")[:count]
    selected = []
    for index in order:
        item = dict(pool[int(index)])
        item["acquisition"] = {
            "predicted_utility": round(float(predicted[index]), 6),
            "uncertainty": round(float(uncertainty[index]), 6),
            "distance": round(float(distance[index]), 6),
            "score": round(float(acquisition[index]), 6),
        }
        selected.append(item)
    return selected


def promote_candidates(
        candidates: list[dict], observations: list[dict],
        count: int) -> tuple[list[dict], dict]:
    """Promote by measured utility, late trend, and factor-space diversity."""
    latest = {row["candidate_id"]: row for row in observations}
    pool = [candidate for candidate in candidates if candidate["id"] in latest]
    utility_n = 1 if count < 4 else max(1, round(count * 0.6))
    trend_n = 0 if count < 4 else max(1, round(count * 0.2))
    selected = sorted(
        pool, key=lambda item: latest[item["id"]]["utility"],
        reverse=True)[:utility_n]
    routes = {item["id"]: "measured_vector_utility" for item in selected}

    remaining = [item for item in pool if item["id"] not in routes]
    trend_key = "separation_excess_trend_per_100k_steps"
    for item in sorted(
            remaining,
            key=lambda candidate: latest[candidate["id"]]
            .get("outcomes", {}).get(trend_key) or -1e9,
            reverse=True)[:trend_n]:
        selected.append(item)
        routes[item["id"]] = "late_learning_trend"

    while len(selected) < min(count, len(pool)):
        remaining = [item for item in pool if item["id"] not in routes]
        selected_matrix = np.stack([item["vector"] for item in selected])
        choice = max(
            remaining,
            key=lambda item: float(np.min(np.sum(
                (selected_matrix - item["vector"]) ** 2, axis=1))))
        selected.append(choice)
        routes[choice["id"]] = "factor_space_diversity"
    return selected, routes


def _tag_geometry(signatures: dict, previous: dict | None):
    from spot.analysis import centroid_order_stability

    by_tag = {}
    outputs = []
    for probe in signatures.get("probes", {}).values():
        value = float(probe["signature"][0])
        by_tag.setdefault(probe["group"], []).append(value)
        outputs.append(value)
    tag_outputs, centroids, within = {}, [], []
    for tag, values in sorted(by_tag.items()):
        mean = statistics.fmean(values)
        std = statistics.pstdev(values) if len(values) > 1 else 0.0
        centroids.append(mean)
        within.append(std)
        tag_outputs[tag] = {
            "mean": round(mean, 6), "std": round(std, 6),
            "min": round(min(values), 6), "max": round(max(values), 6),
        }
    within_mean = statistics.fmean(within) if within else 0.0
    spread = statistics.pstdev(centroids) if len(centroids) > 1 else 0.0
    ratio = spread / max(within_mean, 1e-12)
    return {
        "tag_outputs": tag_outputs,
        "within_tag_std_mean": round(within_mean, 6),
        "between_tag_centroid_spread": round(spread, 6),
        "tag_consistency_ratio": round(ratio, 6),
        "label_geometry_score": round(ratio / (1.0 + ratio), 6),
        "centroid_order_stability": (
            centroid_order_stability(previous, tag_outputs)
            if previous else None),
        "output_mean": round(statistics.fmean(outputs), 6) if outputs else None,
        "output_std": (
            round(statistics.pstdev(outputs), 6) if len(outputs) > 1
            else 0.0),
    }


def evaluate_validation(candidate: dict, run_dir: Path, train_row: dict,
                        probe_dir, permutations: int = 199) -> dict:
    from spot.analysis import trajectory_progress
    from spot.labeling import labels_definable, read_outputs

    trajectory_path = run_dir / "label_trajectory.jsonl"
    existing = _jsonl(trajectory_path)
    step = int(train_row.get("step") or 0)
    for row in existing:
        if int(row.get("step") or 0) == step:
            return row
    anchor = {
        "label": candidate["cfg"].label, "cfg": candidate["cfg"],
        "dir": str(run_dir), "n_nodes": candidate["cfg"].n_nodes,
        "replica": candidate["replica"],
        "config_sha256": candidate["config_sha256"],
    }
    signatures = read_outputs([anchor], probe_dir)
    verdict = labels_definable(signatures, permutations=permutations)
    previous_tags = existing[-1].get("tag_outputs") if existing else None
    geometry = _tag_geometry(signatures, previous_tags)
    memorization_step = train_row.get("t_memorize")
    row = {
        "step": step, "samples": train_row.get("samples"),
        "phase": (
            "post_memorization" if memorization_step is not None
            else "pre_memorization"),
        "memorization_step": memorization_step,
        "mastery": train_row.get("mastery"),
        "dataset_role": "adaptive_search_validation",
        "inferential": False,
        "exploratory": True,
        **verdict, **geometry,
    }
    row["secondary_progress"] = trajectory_progress(existing + [row])
    _append_jsonl(trajectory_path, row)
    return row


def advance_candidate(candidate: dict, run_dir: Path, budget: int,
                      validation_probe_dir, eval_every: int = EVALUATE_EVERY):
    from spot.train import train

    run_dir.mkdir(parents=True, exist_ok=True)
    metrics = _jsonl(run_dir / "metrics.jsonl")
    step = int(metrics[-1].get("step") or 0) if metrics else 0
    final = metrics[-1] if metrics else {}
    while step < budget:
        target = min(budget, step + eval_every)
        final = train(
            candidate["cfg"], candidate["truth_path"], run_dir,
            steps=target)
        step = int(final.get("step") or target)
        evaluate_validation(
            candidate, run_dir, final, validation_probe_dir)
    trajectory = _jsonl(run_dir / "label_trajectory.jsonl")
    return final, trajectory


def observation_for(candidate: dict, metrics: dict, trajectory: list,
                    rung: int, budget: int, route: str) -> dict:
    from spot.analysis import trajectory_progress

    progress = trajectory_progress(trajectory)
    vector = outcome_vector(metrics, progress)
    return {
        "candidate_id": candidate["id"],
        "config_sha256": candidate["config_sha256"],
        "protocol_version": candidate["cfg"].experiment_version,
        "rung": rung, "budget": budget, "step": metrics.get("step"),
        "selection_route": route,
        **candidate["factors"],
        "configuration_vector": candidate["vector"].tolist(),
        "outcome_names": list(OUTCOME_NAMES),
        "outcome_vector": vector.tolist(),
        "outcomes": dict(zip(OUTCOME_NAMES, vector.tolist())),
        "utility": round(outcome_utility(vector), 8),
        "mastered": bool((metrics.get("mastery") or 0) >= 0.999),
        "memorization_step": metrics.get("t_memorize"),
        "loss": metrics.get("loss"),
        "run_dir": f"candidates/{candidate['id']}",
    }


def _serialize_candidate(candidate: dict) -> dict:
    return {
        key: value for key, value in candidate.items()
        if key not in {"cfg", "vector"}
    } | {
        "cfg": asdict(candidate["cfg"]),
        "vector": candidate["vector"].tolist(),
    }


def _existing_observation(observations, candidate_id, budget):
    matches = [
        row for row in observations
        if row.get("candidate_id") == candidate_id
        and int(row.get("budget") or 0) == int(budget)
    ]
    return matches[-1] if matches else None


def _evaluate_group(group, routes, rung, budget, out_root, validation_dir,
                    observations_path, report_path, status_path):
    observations = _jsonl(observations_path)
    for index, candidate in enumerate(group):
        if _existing_observation(observations, candidate["id"], budget):
            continue
        _write_json(status_path, {
            "state": "searching", "experiment_version": 5,
            "rung": rung, "budget": budget,
            "candidate_index": index + 1, "candidate_count": len(group),
            "candidate_id": candidate["id"],
            "factors": candidate["factors"],
            "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        })
        run_dir = out_root / "candidates" / candidate["id"]
        metrics, trajectory = advance_candidate(
            candidate, run_dir, budget, validation_dir)
        row = observation_for(
            candidate, metrics, trajectory, rung, budget,
            routes.get(candidate["id"], "unspecified"))
        _append_jsonl(observations_path, row)
        _append_jsonl(report_path, row)
        observations.append(row)
    return observations


def _final_confirmation(champion, out_root, confirmation_dir):
    from spot.labeling import labels_definable, read_outputs

    run_dir = out_root / "candidates" / champion["id"]
    anchor = {
        "label": champion["cfg"].label, "cfg": champion["cfg"],
        "dir": str(run_dir), "n_nodes": champion["cfg"].n_nodes,
        "replica": champion["replica"],
        "config_sha256": champion["config_sha256"],
    }
    signatures = read_outputs([anchor], confirmation_dir)
    verdict = labels_definable(signatures, permutations=9_999)
    baseline = labels_definable(
        read_outputs([anchor], confirmation_dir, use_checkpoint=False),
        permutations=999)
    result = {
        "role": "single_use_independent_confirmation",
        "candidate_id": champion["id"],
        "config_sha256": champion["config_sha256"],
        "factors": champion["factors"],
        **verdict,
        "untrained_full_accuracy": baseline.get("full_accuracy"),
        "untrained_p_value": baseline.get("p_value"),
        "confirmed": bool(
            verdict.get("full_accuracy") is not None
            and float(verdict["full_accuracy"]) >= 0.95
            and verdict.get("p_value") is not None
            and float(verdict["p_value"]) <= 0.01),
    }
    _write_json(out_root / "champion_confirmation.json", result)
    shutil.copy2(run_dir / "checkpoint.pt", out_root / "champion.pt")
    return result


def run_adaptive_search(
        truth_paths, base: SpotConfig, out_root,
        validation_probe_dir, confirmation_probe_dir,
        replicas: int = 2, seed: int = 271828) -> dict:
    """Run the preregistered search, resumably, then test one frozen champion."""
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    status_path = out_root / "status.json"
    observations_path = out_root / "observations.jsonl"
    report_path = out_root / "report.jsonl"
    candidates = enumerate_candidates(truth_paths, base, replicas)
    by_id = {candidate["id"]: candidate for candidate in candidates}
    design = {
        "protocol_version": base.experiment_version,
        "method": "neural-surrogate multi-fidelity configuration search",
        "premise_model": "one model, one truth image, 100% generated void",
        "search_controller_is_not_a_label_model": True,
        "configuration_dimensions": factor_dimension_names(len(truth_paths)),
        "outcome_dimensions": list(OUTCOME_NAMES),
        "utility_weights": {
            "mastery": 0.10, "weakest_presence_scale_mastery": 0.10,
            "final_accuracy_excess": 0.15,
            "recent_sustained_accuracy_excess": 0.15,
            "final_separation_excess": 0.20,
            "recent_sustained_separation_excess": 0.20,
            "recent_geometry_score": 0.05,
            "recent_centroid_order_stability": 0.05,
        },
        "rung_budgets": list(RUNG_BUDGETS),
        "rung_counts": list(RUNG_COUNTS),
        "initial_space_filling": SEED_CONFIGS,
        "surrogate_acquired_at_first_rung": SURROGATE_CONFIGS,
        "promotion_routes": (
            "60% measured outcome-vector utility; 20% late separation trend; "
            "remainder factor-space diversity"),
        "candidate_space": len(candidates),
        "final_models_at_one_million": 1,
        "confirmation": (
            "exactly one frozen champion; untouched test split; "
            "9,999 matched permutations"),
        "negative_claim_limit": (
            "failure rejects the searched protocol budget, not every point "
            "in the 64,800-cell space"),
        "references": {
            "Hyperband": "https://www.jmlr.org/papers/v18/16-558.html",
            "BOHB": "https://proceedings.mlr.press/v80/falkner18a.html",
            "Freeze-Thaw": "https://arxiv.org/abs/1406.3896",
        },
    }
    _write_json(out_root / "search_design.json", design)

    seed_path = out_root / "seed_candidates.json"
    if seed_path.exists():
        seed_ids = json.loads(seed_path.read_text(encoding="utf-8"))["ids"]
        seeds = [by_id[candidate_id] for candidate_id in seed_ids]
    else:
        seeds = space_filling_candidates(candidates, SEED_CONFIGS, seed)
        _write_json(seed_path, {
            "method": (
                "marginally balanced mixed-level design with maximin "
                "collision fallback"),
            "ids": [candidate["id"] for candidate in seeds],
            "candidates": [_serialize_candidate(item) for item in seeds],
        })
    routes = {candidate["id"]: "space_filling_seed" for candidate in seeds}
    observations = _evaluate_group(
        seeds, routes, 0, RUNG_BUDGETS[0], out_root,
        validation_probe_dir, observations_path, report_path, status_path)

    acquisition_path = out_root / "surrogate_candidates.json"
    if acquisition_path.exists():
        acquired_ids = json.loads(
            acquisition_path.read_text(encoding="utf-8"))["ids"]
        acquired = [by_id[candidate_id] for candidate_id in acquired_ids]
    else:
        rung_zero = [
            row for row in observations
            if int(row.get("budget") or 0) == RUNG_BUDGETS[0]]
        acquired = surrogate_acquisition(
            candidates, rung_zero, SURROGATE_CONFIGS, seed + 1)
        _write_json(acquisition_path, {
            "method": "bootstrapped neural outcome-surrogate UCB plus distance",
            "ids": [candidate["id"] for candidate in acquired],
            "candidates": [_serialize_candidate(item) for item in acquired],
        })
    routes.update({
        candidate["id"]: "neural_surrogate_acquisition"
        for candidate in acquired
    })
    rung_group = seeds + acquired
    observations = _evaluate_group(
        acquired, routes, 0, RUNG_BUDGETS[0], out_root,
        validation_probe_dir, observations_path, report_path, status_path)

    for rung in range(1, len(RUNG_BUDGETS)):
        promotion_path = out_root / f"promotion_rung_{rung}.json"
        if promotion_path.exists():
            payload = json.loads(
                promotion_path.read_text(encoding="utf-8"))
            promoted = [by_id[candidate_id] for candidate_id in payload["ids"]]
            promotion_routes = payload["routes"]
        else:
            prior_budget = RUNG_BUDGETS[rung - 1]
            prior_rows = [
                row for row in observations
                if int(row.get("budget") or 0) == prior_budget
                and row.get("candidate_id") in {
                    candidate["id"] for candidate in rung_group
                }
            ]
            promoted, promotion_routes = promote_candidates(
                rung_group, prior_rows, RUNG_COUNTS[rung])
            _write_json(promotion_path, {
                "from_budget": prior_budget,
                "to_budget": RUNG_BUDGETS[rung],
                "ids": [candidate["id"] for candidate in promoted],
                "routes": promotion_routes,
                "frozen_before_training_to_next_rung": True,
            })
        observations = _evaluate_group(
            promoted, promotion_routes, rung, RUNG_BUDGETS[rung],
            out_root, validation_probe_dir, observations_path, report_path,
            status_path)
        rung_group = promoted

    champion = rung_group[0]
    confirmation = _final_confirmation(
        champion, out_root, confirmation_probe_dir)
    final = {
        "state": "complete",
        "experiment_version": base.experiment_version,
        "champion_id": champion["id"],
        "champion_factors": champion["factors"],
        "confirmed": confirmation["confirmed"],
        "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "fallback_eligible": not confirmation["confirmed"],
        "fallback_note": (
            "eligibility means the preregistered adaptive budget failed; "
            "it is not proof that every untested configuration fails"),
    }
    _write_json(status_path, final)
    return final
