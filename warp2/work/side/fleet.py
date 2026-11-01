# WARP2/warp2/work/side/fleet.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/fleet.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/model_learning.py (ModelLearning.evaluate_fleet_round),
#              warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    Give every model in the fleet the same small task, and write each result
#    as a training block, with the flaw when it failed.
#  User intention (Andrew, 2026-09-15):
#    Test all fleet models on the regular, so what each one gets wrong is known.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class FleetStep(Step):
    """One round of the fleet test.

    Intention: this runs every model, so it is the dearest side step. The
    cadence spaces it by what it measured, so it is not given a clock here.
    """

    verb = "test_the_fleet"
    target = "component:models"
    produced = ("state:evaluations", "state:training_blocks")

    def body(self) -> dict:
        """Intention: every model's result is written, pass or fail."""
        from warp2.ask.model_learning import ModelLearning
        rows = ModelLearning(self.shared.root, self.shared.state).evaluate_fleet_round() or []
        for r in rows:
            self.shared.ingestor.ingest_fleet_trial(
                model=r["model"], task=r["task"], domain=r.get("kind", "code"),
                outcome=r["outcome"], failure_type=r.get("failure_type", ""),
                score=1.0 if r["outcome"] == "ok" else 0.0,
                prompt=r.get("prompt", ""), response=r.get("response", ""))
        passed = sum(1 for r in rows if r["outcome"] == "ok")
        task = rows[0]["task"] if rows else ""
        if rows:
            self.shared.tell(f"Fleet Test: {task} — {passed}/{len(rows)} passed",
                             task=task, passed=passed, total=len(rows))
        return {"task": task, "passed": passed, "total": len(rows)}
