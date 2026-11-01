# WARP2/warp2/refine/recipe.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/recipe.py
#  Used by   : warp2/train/runner.py (each round trains on the recipe's weights
#              for its run, and writes what the round reached back into it).
#  Uses      : warp2/refine/block.py (BlockFiles — the refinement's groups and
#              web), warp2/util.py (atomic_write_bytes); stdlib json, pathlib.
#  Description:
#    A training recipe: the whole path from a fresh model to a known ability.
#    The FIRST run trains on the refinery's weighted groups and is measured
#    job by job; each job is traced to the groups that teach its file. Every
#    run after is weighted in response to what the runs before it reached —
#    a group whose jobs are still failing weighs more, one whose jobs pass
#    weighs less — for a set number of runs or until the target ability is
#    reached. What each run reached and what it took (rows, runs) is kept, per
#    model, so a NEW model follows the same path from run one and the path is
#    refined by every model that walks it. Every group's record across every
#    run and model is kept too: data about each thing in each training set.
#  User intention (Andrew, 2026-09-23): "all of that should be treated like the
#    first training run and then all the same is done from that saved state
#    and the new training run is done with the knowledge of all of that ... a
#    system that can do a set amount of training runs with each one weighted in
#    response to the first training run to get to a known point of ability in
#    trained on thing and what it takes to do said thing. This is so we can
#    take any new model and use this training to get it to a working state. It
#    also gives us a lot of data about each thing in each training set".
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.settings import fraction, number
from warp2.util import atomic_write_bytes

# How many runs a recipe has before it is judged whole — the "set amount".
RUNS = number("WARP2_RECIPE_RUNS", 5, minimum=1)
# The ability a recipe aims at: the share of the benchmark's points. All of it
# unless Andrew sets another.
TARGET = fraction("WARP2_RECIPE_TARGET", 1.0, minimum=0.0)


class Recipe:
    """One skill's path to ability: the runs, what each reached, and every group's record."""

    def __init__(self, state_dir, skill: str) -> None:
        """Intention: load this skill's recipe file, or start a fresh one with the default target and runs."""
        self.state_dir = Path(state_dir)
        self.skill = str(skill)
        self.path = self.state_dir / "refine" / "recipes" / f"{self.skill}.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {"skill": self.skill, "target": float(TARGET), "runs": int(RUNS),
                         "models": {}, "groups": {}}

    def _save(self) -> None:
        """Intention: the recipe written whole each time it learns something."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Intention (check G3): written whole and moved into place — a torn
        # file read back as a brand-new recipe and lost every run.
        atomic_write_bytes(self.path, json.dumps(self.data, indent=1, sort_keys=True).encode("utf-8"))

    def _web(self) -> dict:
        """Intention: the refinement's training web — groups, their rows and the files they teach."""
        from warp2.refine.block import BlockFiles
        try:
            return json.loads((BlockFiles(self.state_dir, f"work:{self.skill}").home / "web.json")
                              .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def path_of(self, model: str) -> list:
        """Intention: this model's runs so far; [] for a model new to the recipe."""
        return list(self.data["models"].get(str(model), []))

    def done(self, model: str) -> bool:
        """Whether this model's path is finished: the set runs made, or the target reached."""
        runs = self.path_of(model)
        return len(runs) >= int(self.data["runs"]) or bool(runs and runs[-1]["reached"] >= self.data["target"])

    def weights(self, model: str, first: dict) -> dict:
        """{group: weight} for this model's next run, averaging one.

        Intention: RUN ONE IS THE REFINERY'S WEIGHTS (`first`). Every run after
        multiplies each group by (2 − its jobs' pass rate in the last run): a
        group whose jobs all failed doubles, one whose jobs all passed stays,
        so what is not learned yet pulls the weight. A model new to the recipe
        whose own run one is not made yet starts where the first model's
        path started — the saved state — and follows its own results after.
        """
        runs = self.path_of(model)
        weights = dict(runs[-1]["weights"]) if runs else dict(first)
        if runs:
            passed = runs[-1].get("groups", {})
            weights = {g: w * (2.0 - float(passed[g])) if g in passed else w for g, w in weights.items()}
        mean = sum(weights.values()) / len(weights) if weights else 1.0
        return {g: round(w / mean, 4) for g, w in weights.items()} if mean > 0 else weights

    def record(self, model: str, weights: dict, card: dict, rows: int) -> dict:
        """Write one run: what it reached, what each group's jobs did, and what it took.

        Intention: a job is traced to its groups through the file it is about
        (the web's `artifacts`); each group's pass rate is the share of points
        its jobs earned this run.
        """
        web = self._web().get("groups", {})
        per_group: dict = {}
        for result in (card.get("held_out") or {}).get("results") or []:
            artifact = str(result.get("task_id", "")).split(":", 2)[-1].split("::", 1)[0]
            earned = (int(bool(result.get("gate_passed"))) + int(bool(result.get("test_passed")))) / 2.0
            for group, found in web.items():
                if artifact in found.get("artifacts", []):
                    per_group.setdefault(group, []).append(earned)
        groups = {g: round(sum(v) / len(v), 4) for g, v in per_group.items()}
        runs = self.path_of(model)
        took = (runs[-1]["took"]["rows"] if runs else 0) + int(rows)
        run = {"run": len(runs) + 1, "weights": weights, "reached": float(card.get("pass_rate") or 0.0),
               "groups": groups, "took": {"rows": took, "runs": len(runs) + 1}}
        self.data["models"].setdefault(str(model), []).append(run)
        for group, rate in groups.items():
            self.data["groups"].setdefault(group, []).append({"model": str(model), "run": run["run"],
                                                             "weight": weights.get(group, 1.0), "passed": rate})
        self._save()
        return run

    def what_it_takes(self, model: str = "") -> dict:
        """The path to each level reached: runs and rows, for one model or the best of all.

        Intention: THE ANSWER A NEW MODEL IS PLANNED WITH — how far each run
        got and what it cost, so "what it takes to do said thing" is read
        from the record, not guessed.
        """
        paths = {m: runs for m, runs in self.data["models"].items() if not model or m == model}
        best = max(paths.items(), key=lambda kv: max([r["reached"] for r in kv[1]] or [0.0]), default=(None, []))
        return {"model": best[0], "target": self.data["target"],
                "path": [{"run": r["run"], "reached": r["reached"], **r["took"]} for r in best[1]]}
