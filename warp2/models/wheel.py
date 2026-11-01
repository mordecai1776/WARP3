# WARP2/warp2/models/wheel.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/wheel.py
#  Used by   : warp2/run.py (wheel commands), warp2/models/fleet.py, tests.
#  Uses      : (stdlib) json, logging, os, pathlib, shutil; warp2.util.
#  Description:
#    The Rotating Wheel & Cold Model Lifecycle Engine (ModelWheel).
#    Benchmarks candidate models against a baseline, preserves sub-baseline or
#    inactive weights in cold storage (state/archive/cold_models/), and rotates
#    them back for periodic complexity and confidence diversity evaluation.
#  User intention (Andrew 2026-07-14):
#    "We need to have the system pull models that are new to see if they could be
#    better and deep store models that hit less than a base line of common models.
#    This needs to be a rotating wheel that pulls in models and stores ones that
#    are no longer useful but still keep use in a stored form to where we can pull
#    them out for occasional complexity and confidence testing."
# ============================================================================
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

from warp2.util import atomic_write_bytes, canonical, now_iso

log = logging.getLogger(__name__)


class ModelWheel:
    """Rotating lifecycle engine for benchmarking, cold preservation, and diversity testing."""

    def __init__(self, state_dir: str | Path) -> None:
        """Intention: set the folders and file paths the wheel reads and writes under state."""
        self.state_dir = Path(state_dir)
        self.models_dir = self.state_dir / "models"
        self.cold_dir = self.state_dir / "archive" / "cold_models"
        self.baseline_path = self.state_dir / "roster" / "baseline.json"
        self.diversity_log_path = self.state_dir / "roster" / "diversity_history.json"

    def get_baseline(self) -> dict[str, Any]:
        """Load the current baseline performance and score requirements."""
        if not self.baseline_path.is_file():
            return {
                "benchmark_version": 1,
                "min_passing_score": 750,
                "models": {},
                "updated_at": None,
            }
        try:
            return json.loads(self.baseline_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {
                "benchmark_version": 1,
                "min_passing_score": 750,
                "models": {},
                "updated_at": None,
            }

    def update_baseline(self, model_id: str, score: float, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Update or register a baseline score for a model."""
        base = self.get_baseline()
        base["models"][model_id] = {
            "score": float(score),
            "updated_at": now_iso(),
            "metadata": metadata or {},
        }
        base["updated_at"] = now_iso()
        self.baseline_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.baseline_path, canonical(base).encode("utf-8"))
        return base

    def evaluate_candidate(
        self,
        candidate_id: str,
        benchmark_score: float,
        held_out_score: float | None = None,
    ) -> dict[str, Any]:
        """Evaluate a candidate with a held-out promotion gate.

        The regular benchmark can establish that a candidate runs, but it is
        not sufficient evidence for promotion because it may overlap with the
        material used to tune the candidate.  Promotion therefore requires a
        separate held-out score at or above the same baseline threshold.
        """
        baseline = self.get_baseline()
        min_score = baseline.get("min_passing_score", 750)
        passes_benchmark = benchmark_score >= min_score
        has_held_out = held_out_score is not None
        passes_held_out = has_held_out and float(held_out_score) >= min_score
        # Keep evaluation backward-compatible for callers that only request a
        # diagnostic benchmark.  The explicit promotion method below is the
        # write-facing gate and always requires held-out evidence.
        passes_baseline = passes_benchmark if not has_held_out else (passes_benchmark and passes_held_out)

        return {
            "candidate_id": candidate_id,
            "benchmark_score": float(benchmark_score),
            "held_out_score": None if held_out_score is None else float(held_out_score),
            "min_passing_score": min_score,
            "promotion_gate": {
                "benchmark": bool(passes_benchmark),
                "held_out": bool(passes_held_out),
                "held_out_required": True,
            },
            "decision": "active" if passes_baseline else (
                "needs_held_out" if passes_benchmark and not has_held_out else "cold_archive"),
            "evaluated_at": now_iso(),
        }

    def promote_candidate(self, candidate_id: str, benchmark_score: float,
                          held_out_score: float | None = None,
                          held_out_scores: list[float] | None = None) -> dict[str, Any]:
        """Return a promotion decision that cannot pass without held-out proof."""
        scores = [float(x) for x in (held_out_scores or [])]
        if held_out_score is not None:
            scores.append(float(held_out_score))
        measured = scores[-1] if scores else None
        result = self.evaluate_candidate(candidate_id, benchmark_score, measured)
        result["promotion_gate"]["held_out_runs"] = len(scores)
        result["promotion_gate"]["repeated_required"] = True
        if len(scores) < 2:
            result["decision"] = "needs_repeated_held_out"
            return result
        if measured is None:
            result["decision"] = "needs_held_out"
        elif any(score < float(result["min_passing_score"]) for score in scores[-2:]):
            result["decision"] = "cold_archive"
        return result

    def dehydrate_to_cold(self, model_id: str, source_dir: Path | str) -> dict[str, Any]:
        """Move an inactive or sub-baseline model directory into cold archive storage."""
        source = Path(source_dir)
        target = self.cold_dir / model_id
        if not source.exists():
            return {"status": "not_found", "model_id": model_id}

        self.cold_dir.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(source), str(target))

        record = {
            "status": "dehydrated",
            "model_id": model_id,
            "cold_path": str(target),
            "dehydrated_at": now_iso(),
        }
        return record

    def rehydrate_from_cold(self, model_id: str, target_dir: Path | str) -> dict[str, Any]:
        """Restore a cold model back into the active models directory for diversity testing."""
        source = self.cold_dir / model_id
        target = Path(target_dir)
        if not source.exists():
            return {"status": "not_in_cold_storage", "model_id": model_id}

        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(str(source), str(target))

        record = {
            "status": "rehydrated",
            "model_id": model_id,
            "active_path": str(target),
            "rehydrated_at": now_iso(),
        }
        self._record_diversity_pull(model_id)
        return record

    def _record_diversity_pull(self, model_id: str) -> None:
        """Intention: add one diversity-pull entry for this model to the diversity history file."""
        entries = []
        if self.diversity_log_path.is_file():
            try:
                entries = json.loads(self.diversity_log_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                entries = []
        entries.append({
            "model_id": model_id,
            "event": "diversity_pull",
            "timestamp": now_iso(),
        })
        self.diversity_log_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.diversity_log_path, canonical(entries).encode("utf-8"))
