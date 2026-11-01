# WARP2/warp2/work/side/code.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/code.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/code_learning.py (CodeLearning.learn_pass),
#              warp2/work/side/skill_work.py (build work for topics with no
#              recipe), warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    Learn one coding concept, prove it runs, and write it as a training block.
#  User intention (Andrew, 2026-09-15):
#    Code and logic learning were added so the machine learns skills it can
#    prove, not only ones it is told.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class CodeStep(Step):
    """One pass of code learning.

    Intention: "proven" only when code written for exactly this topic passed
    its test — a hand-written recipe, or a module the build lane wrote and a
    test verified. A topic with neither becomes build work, and nothing is
    written as training until there is code that passed.
    """

    verb = "learn_code"
    target = "practice:code"
    produced = ("state:knowledge", "state:training_blocks", "store:facts")
    learning = True

    def body(self) -> dict:
        """Intention: learn, then record, then tell — in that order."""
        from warp2.ask.code_learning import CodeLearning
        from warp2.work.side.skill_work import SkillWork
        got = CodeLearning(self.shared.root, self.shared.state).learn_pass()
        status = str(got.get("status") or "")
        recipe, code = got.get("recipe_name", ""), got.get("code", "")
        if status == "no_recipe":
            work = SkillWork(self.shared.loop, "code")
            recipe, code = work.proven_code(got["topic"])
            if code:
                status = "proven"
            else:
                built = work.commission(got["topic"], got.get("summary", ""))
                status = "commissioned" if built["made"] else "being_built"
                recipe = built["artifact"]
        # Intention: a block only for code that ran. "being built" has none yet.
        if status in ("proven", "unproven"):
            self.shared.ingestor.ingest_code(
                concept=got["topic"], domain=got["domain"], recipe_name=recipe,
                code=code, test_msg=got.get("message", ""),
                proven=(status == "proven"), time_ms=float(got.get("execution_time_ms", 0.0)))
        self.shared.tell(
            f"Code Skill: {recipe} [{got['topic']}] — {status.upper()}",
            concept=got["topic"], recipe=recipe, status=status)
        return {"concept": got["topic"], "recipe": recipe, "status": status}
