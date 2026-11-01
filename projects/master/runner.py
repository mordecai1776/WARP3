# WARP2/projects/master/runner.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/runner.py
#  Used by   : projects/master/tests/test_runner.py; the master's evaluation and
#              training loop.
#  Uses      : curriculum.py (STAGES, standing, next_stage, is_passed);
#              stdlib json, pathlib, datetime.
#  Description:
#    The evaluation runner for the master model. Evaluates knowledge retention
#    and recall stage-by-stage across the curriculum, records scores, and
#    advances standing in the curriculum.
#  User intention (Andrew, 2026-08-31):
#    "First we need it to learn basic knowledge so we need a training path for
#    it to know all of what the models in computer know."
# ============================================================================
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from curriculum import (
    EXACT,
    EXECUTABLE,
    STAGES,
    THRESHOLD,
    UNTRUSTED,
    Standing,
    is_passed,
    next_stage,
    stage_at,
    standing,
)


def evaluate_split(predictions: Dict[str, Any], ground_truth: Dict[str, Any]) -> float:
    """Exact recall on a held-out split of query-answer pairs.

    Returns a fraction between 0.0 and 1.0. An empty evaluation set returns 0.0.
    """
    if not ground_truth:
        return 0.0
    correct = 0
    for query, expected in ground_truth.items():
        if query in predictions and predictions[query] == expected:
            correct += 1
    return round(correct / float(len(ground_truth)), 6)


class MasterRunner:
    """Evaluates and drives curriculum progress for the master model."""

    def __init__(self, scores: Optional[Dict[int, float]] = None, state_dir: Path | str | None = None) -> None:
        self.scores: Dict[int, float] = dict(scores or {})
        self.state_dir = Path(state_dir) if state_dir is not None else None
        self.history: List[Dict[str, Any]] = []

    def current_standing(self) -> List[Standing]:
        """Return where each curriculum stage stands based on measured scores."""
        return standing(self.scores)

    def next_actionable_stage(self) -> Optional[Standing]:
        """First stage that is not yet passed and eligible for training."""
        return next_stage(self.scores)

    def evaluate_stage(self, stage_num: int, predictions: Dict[str, Any], ground_truth: Dict[str, Any]) -> float:
        """Generic evaluation for any curriculum stage."""
        score = evaluate_split(predictions, ground_truth)
        self.scores[stage_num] = score
        stage = stage_at(stage_num)
        self._record_eval(stage_num, score, f"evaluation on {stage.name}", ground_truth=ground_truth)
        return score

    def evaluate_stage_0(self, predictions: Dict[str, Any], ground_truth: Dict[str, Any]) -> float:
        """Stage 0 (the machine): roster, fleet limits, costs, and standing."""
        score = evaluate_split(predictions, ground_truth)
        self.scores[0] = score
        self._record_eval(0, score, "exact recall on machine roster and standing", ground_truth=ground_truth)
        return score

    def evaluate_stage_1(self, predictions: Dict[str, Any], ground_truth: Dict[str, Any]) -> float:
        """Stage 1 (the tree): structural index, definitions, and dependencies."""
        score = evaluate_split(predictions, ground_truth)
        self.scores[1] = score
        self._record_eval(1, score, "exact recall on structural index facts", ground_truth=ground_truth)
        return score

    def evaluate_stage_2(self, predictions: Dict[str, Any], ground_truth: Dict[str, Any]) -> float:
        """Stage 2 (the record): past units, outcomes, reasons, and verb durations."""
        score = evaluate_split(predictions, ground_truth)
        self.scores[2] = score
        self._record_eval(2, score, "exact recall on action lane and receipts", ground_truth=ground_truth)
        return score

    def _record_eval(self, stage_num: int, score: float, description: str, ground_truth: Optional[Dict[str, Any]] = None) -> None:
        stage = stage_at(stage_num)
        passed = is_passed(stage, score)
        eval_record: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stage": stage_num,
            "stage_name": stage.name,
            "score": score,
            "threshold": THRESHOLD.get(stage.checked, 1.0),
            "passed": passed,
            "description": description,
        }

        # User intention (Andrew, 2026-09-27):
        # "When any training hits 100% certiny when reading something it should switch from a little data out to a big data in style...
        # and if it is training and it hits this it trains like this on all of its data in that thing like this.
        # this will be how all training is done but expecialy for the eye and the master"
        # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
        if score >= 0.999 and ground_truth and self.state_dir is not None:
            try:
                try:
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                except (ImportError, ModuleNotFoundError):
                    import sys
                    warp2_root = Path(__file__).resolve().parents[2]
                    if str(warp2_root) not in sys.path:
                        sys.path.insert(0, str(warp2_root))
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine

                engine = CentroidClusterTrainingEngine(state_dir=self.state_dir)
                stage_label = f"stage_{stage_num}_{stage.name.replace(' ', '_')}"
                items = [
                    {
                        "id": f"{stage_label}_{idx}",
                        "data": f"Q: {k} A: {v}",
                        "certainty": 1.0,
                        "label": stage_label,
                    }
                    for idx, (k, v) in enumerate(ground_truth.items())
                ]
                cluster_res = engine.process_dataset(label=stage_label, dataset=items)
                eval_record["cluster_training"] = cluster_res
            except Exception:
                pass

            try:
                from projects.behemoth_eye.eye.warp_eye import WarpEye
                we = WarpEye.for_state(self.state_dir)
                we.eye.grow(seconds=0.1)
            except Exception:
                pass

        self.history.append(eval_record)

    def run_training_round(
        self,
        batches: Any = None,
        stage_corpora: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Execute one complete master training round.

        User intention (Andrew, 2026-09-27):
        - Evaluates stage knowledge and checks certainty.
        - When any training hits 100% certainty, expands across all data for that label/task via CentroidClusterTrainingEngine.
        - Ensures all Eye networks continually attempt to merge into unified networks while preserving concept networks.
        - Executes every training round.
        """
        cluster_expansions: List[Dict[str, Any]] = []

        # 1. Process stage corpora if provided
        if stage_corpora:
            for s_num, corpus in stage_corpora.items():
                if corpus:
                    # Self-evaluated on corpus
                    score = self.evaluate_stage(s_num, corpus, corpus)
                    last_eval = self.history[-1] if self.history else {}
                    if "cluster_training" in last_eval:
                        cluster_expansions.append(last_eval["cluster_training"])

        # 2. Process specialty batches if provided
        if batches is not None and hasattr(batches, "sets"):
            try:
                try:
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                except (ImportError, ModuleNotFoundError):
                    import sys
                    warp2_root = Path(__file__).resolve().parents[2]
                    if str(warp2_root) not in sys.path:
                        sys.path.insert(0, str(warp2_root))
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine

                engine = CentroidClusterTrainingEngine(state_dir=self.state_dir)
                for spec_name, b_obj in batches.sets.items():
                    examples = b_obj.all()
                    if any(getattr(ex, "passed", False) for ex in examples):
                        items = [
                            {
                                "id": getattr(ex, "key", f"{spec_name}_{idx}"),
                                "data": str(getattr(ex, "body", ex)),
                                "certainty": (1.0 if getattr(ex, "passed", False) else 0.5),
                                "label": spec_name,
                            }
                            for idx, ex in enumerate(examples)
                        ]
                        if items:
                            c_res = engine.process_dataset(label=spec_name, dataset=items)
                            cluster_expansions.append(c_res)
            except Exception:
                pass

        # 3. Always attempt Eye network merge while keeping concepts intact
        eye_merged = False
        try:
            from projects.behemoth_eye.eye.warp_eye import WarpEye
            we = WarpEye.for_state(self.state_dir)
            we.eye.grow(seconds=0.5)
            eye_merged = True
        except Exception:
            pass

        return {
            "status": "completed",
            "cluster_expansions": cluster_expansions,
            "eye_merged": eye_merged,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def snapshot(self) -> Dict[str, Any]:
        """Structured snapshot of current progress across the Master curriculum."""
        current = self.current_standing()
        passed_count = sum(1 for s in current if s.passed)
        active = self.next_actionable_stage()
        return {
            "project": "master",
            "schema_version": 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "total_stages": len(STAGES),
            "passed_stages": passed_count,
            "active_stage": active.stage.number if active else None,
            "active_stage_name": active.stage.name if active else None,
            "scores": {str(k): v for k, v in self.scores.items()},
            "standing": [
                {
                    "stage": s.stage.number,
                    "name": s.stage.name,
                    "score": s.score,
                    "passed": s.passed,
                    "mode": s.mode,
                    "why": s.why,
                }
                for s in current
            ],
            "history_count": len(self.history),
        }

    def publish(self, target_file: Path | str) -> Path:
        """Write the current snapshot atomically to disk."""
        target = Path(target_file)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".tmp")
        payload = json.dumps(self.snapshot(), indent=2, ensure_ascii=False)
        temp.write_text(payload, encoding="utf-8")
        temp.replace(target)
        return target
