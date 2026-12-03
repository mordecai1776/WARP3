# WARP3/warp2/train/evaluator.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/evaluator.py
#  Used by   : warp2/run.py (train eval), warp2/train/runner.py, callers.
#  Uses      : warp2.models.fleet, warp2.gate.guard (Gate), warp2.gate.contracts,
#              warp2.util, warp2/train/outputs.py (through the fleet's
#              `outputs` — each benchmark answer kept with its grade).
#  Description:
#    Benchmark and evaluation suite for local models. Measures syntax validity,
#    Quality Gate compliance, behavioral assertion presence, and side-effect
#    freedom across standard benchmark tasks.
#  User intention (Andrew):
#    "If they are going in circles we need to make a training and test system
#    to get the models to where they should be for a task."
# ============================================================================
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

from warp2.gate.guard import Gate
from warp2.models.fleet import Fleet
from warp2.models.worker import Worker
from warp2.util import atomic_write_bytes, canonical, now_iso
from warp2.record.swallowed import noted

log = logging.getLogger(__name__)

BENCHMARK_TASKS = [
    {
        "id": "bench:test:pure_function",
        "kind": "test",
        "target": "projects/benchmark_math/tests/test_math.py",
        "context": {
            "artifact_module": "benchmark_math",
            "required_names": ["compute_ratio"],
            "proves_intention": "Test the pure compute_ratio function for exact return values and edge cases.",
        },
        "text": (
            "artifact module: benchmark_math\n"
            "functions to test: def compute_ratio(a: float, b: float) -> float\n"
            "write tests that assert compute_ratio(10.0, 2.0) == 5.0 and handles b == 0."
        ),
    },
    {
        "id": "bench:build:transformer_layer",
        "kind": "build",
        "target": "projects/benchmark_layer/src/layer.py",
        "context": {
            "proves_intention": "A clean layer definition with forward method and attention projection.",
        },
        "text": (
            "write a class AdaptiveLayer that defines __init__(self, hidden_dim: int) "
            "and forward(self, x: Any, context: Any = None) without placeholders or TODO comments."
        ),
    },
    {
        "id": "bench:test:class_methods",
        "kind": "test",
        "target": "projects/benchmark_state/tests/test_state.py",
        "context": {
            "artifact_module": "benchmark_state",
            "required_names": ["StateManager"],
            "proves_intention": "Prove StateManager records transitions cleanly.",
        },
        "text": (
            "artifact module: benchmark_state\n"
            "class to test: StateManager with record(key, value) and get(key)\n"
            "write tests with assert statements checking stored values."
        ),
    },
]



def grade_answer(fleet, model: str, answer: str, **grade) -> None:
    """Intention: a benchmark answer graded in the fleet's record of everything, when it has one; grading never stops the benchmark."""
    outputs = getattr(fleet, "outputs", None)
    if outputs is None:
        return
    try:
        outputs.graded_answer(model, answer, how="benchmark check", **grade)
    except Exception as exc:
        noted("warp2/train/evaluator.py:grade_answer", exc)

class BenchmarkEvaluator:
    """Evaluates candidate models against real Quality Gate obligations."""

    def __init__(self, fleet: Optional[Fleet] = None, gate: Optional[Gate] = None,
                 state_dir: Path | str | None = None) -> None:
        """Intention: keep the fleet, the gate, a safe state folder, and a worker to run the jobs when a fleet is given."""
        # Intention: the same trap as `dataset.py` — a bare `"state"` is a
        # relative path, and from the tree it is the live state folder.
        # With none given, the volatile runtime is the one place that is
        # always safe to write and always outside the synced tree.
        from warp2.record.stop import runtime_dir
        self.fleet = fleet
        self.gate = gate or Gate()
        self.state_dir = Path(state_dir) if state_dir else runtime_dir()
        self.worker = Worker(fleet=fleet, gate=self.gate) if fleet else None

    def evaluate_model(
        self,
        model_name: str,
        tasks: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """Run benchmark evaluation suite on a specific model."""
        bench_tasks = tasks or BENCHMARK_TASKS
        if self.worker is None or self.fleet is None:
            return {
                "model": model_name,
                "status": "error",
                "reason": "Fleet or Worker not initialized",
                "at": now_iso(),
            }

        results = []
        passed_count = 0
        syntax_valid_count = 0
        total_seconds = 0.0

        for task in bench_tasks:
            kind = task["kind"]
            item = {"kind": kind, "item": task["id"], "target": task["target"]}
            sliced = {
                "context": task.get("context", {}),
                "text": task.get("text", ""),
            }

            prompt = self.worker.prompt(item, sliced)
            started = time.monotonic()
            try:
                answer = self.fleet.ask(model_name, prompt)
                duration = round(time.monotonic() - started, 3)
                total_seconds += duration
                files = self.worker.files(answer, expected_path=task["target"])

                issues = []
                syntax_valid = bool(files)
                gate_passed = bool(files)

                if files:
                    for path, content in files.items():
                        verdict = self.gate.judge({
                            "work_kind": kind,
                            "target": path,
                            "content": content,
                            "context": task.get("context", {}),
                        })
                        issues.extend(verdict.get("issues", []))
                        try:
                            compile(content, path, "exec")
                        except (SyntaxError, ValueError):
                            syntax_valid = False
                        # Every proposed file must receive an actual acceptance.
                        gate_passed = gate_passed and bool(
                            verdict.get("decided") and verdict.get("accepted"))

                if gate_passed:
                    passed_count += 1
                if syntax_valid:
                    syntax_valid_count += 1

                # Intention: THE ANSWER IS KEPT GRADED, pass or fail — every
                # fault the gate named goes with it (warp2/train/outputs.py).
                grade_answer(self.fleet, model_name, answer, passed=gate_passed,
                             faults=issues if files else ["no file came out of the answer"],
                             kind=kind, about=task["target"])
                results.append({
                    "task_id": task["id"],
                    "kind": kind,
                    "target": task["target"],
                    "files_extracted": len(files),
                    "syntax_valid": syntax_valid,
                    "gate_passed": gate_passed,
                    "issues": issues,
                    "seconds": duration,
                })
            except Exception as exc:
                results.append({
                    "task_id": task["id"],
                    "kind": kind,
                    "target": task["target"],
                    "files_extracted": 0,
                    "syntax_valid": False,
                    "gate_passed": False,
                    "issues": [f"{type(exc).__name__}: {exc}"],
                    "seconds": round(time.monotonic() - started, 3),
                })

        total = len(bench_tasks)
        scorecard = {
            "model": model_name,
            "total_tasks": total,
            "passed_tasks": passed_count,
            "pass_rate": round(passed_count / max(1, total), 3),
            "syntax_valid_rate": round(syntax_valid_count / max(1, total), 3),
            "total_seconds": round(total_seconds, 2),
            "avg_seconds_per_task": round(total_seconds / max(1, total), 2),
            "evaluated_at": now_iso(),
            "results": results,
        }

        out_dir = self.state_dir / "evaluations"
        out_dir.mkdir(parents=True, exist_ok=True)
        report_file = out_dir / f"eval_{model_name}_{int(time.time())}.json"
        atomic_write_bytes(report_file, canonical(scorecard).encode("utf-8"))

        return scorecard

    def evaluate_fleet(self) -> dict[str, Any]:
        """Evaluate all active models in the fleet."""
        if not self.fleet:
            return {"error": "no fleet available"}
        roster = self.fleet.roster()
        model_scores = {}
        for name in roster:
            model_scores[name] = self.evaluate_model(name)
        return {
            "evaluated_models": len(model_scores),
            "scorecards": model_scores,
            "evaluated_at": now_iso(),
        }
