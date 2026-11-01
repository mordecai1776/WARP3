# WARP2/warp2/work/side/logic.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/logic.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/logic_learning.py (LogicLearning.learn_pass),
#              warp2/store/logic.py (LogicStore.attach — the logic tags),
#              warp2/work/side/skill_work.py (build work for topics with no
#              proof; taking back unbacked claims),
#              warp2/work/side/maths.py (MathStep.owns — maths claims are
#              left to the maths step), warp2/work/side/step.py,
#              warp2/work/side/shared.py.
#  Description:
#    Learn one logic rule, prove it, and write it as a training block.
#  User intention (Andrew, 2026-09-15):
#    Code and logic learning were added so the machine learns skills it can
#    prove, not only ones it is told.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class LogicStep(Step):
    """One pass of logic learning.

    Intention: "proven" only when a proof written for exactly this topic
    held — a hand-written proof, or a module the build lane wrote and a test
    verified. A topic with neither becomes build work. And every turn, claims
    in the KG that no proof stands behind are taken back.
    """

    verb = "learn_logic"
    target = "practice:logic"
    produced = ("state:knowledge", "state:training_blocks", "store:facts")
    learning = True

    def body(self) -> dict:
        """Intention: learn, then record, then tell — in that order."""
        from warp2.ask.logic_learning import LogicLearning
        from warp2.work.side.skill_work import SkillWork
        got = LogicLearning(self.shared.root, self.shared.state).learn_pass()
        status = str(got.get("status") or "")
        proof, text = got.get("proof_name", ""), got.get("proof_text", "")
        work = SkillWork(self.shared.loop, "logic")
        if status == "no_proof":
            proof, text = work.proven_code(got["topic"])
            if text:
                status = "proven"
            else:
                built = work.commission(got["topic"], got.get("summary", ""))
                status = "commissioned" if built["made"] else "being_built"
                proof = built["artifact"]
        proven = status == "proven"
        # Intention: a block only for a proof that ran. "being built" has none yet.
        if status in ("proven", "unproven"):
            self.shared.ingestor.ingest_logic(
                concept=got["topic"], domain=got["domain"], proof_name=proof,
                rule_or_proof=text, test_msg=got.get("message", ""),
                proven=proven, time_ms=float(got.get("execution_time_ms", 0.0)))
        tags = self._tag(got["topic"], got.get("domain", ""), proof, proven)
        taken_back = work.retract_unbacked(lambda name, concept: self._backed(work, name, concept))
        self.shared.tell(
            f"Logic Skill: {proof} [{got['topic']}] — {status.upper()}",
            concept=got["topic"], proof=proof, status=status)
        return {"concept": got["topic"], "proof": proof, "status": status,
                "logic_tags": tags, "taken_back": taken_back}

    @staticmethod
    def _backed(work, proof: str, concept: str) -> bool:
        """Whether a proof really stands behind "<proof> supports <concept>".

        Intention: a hand-written proof backs only the topics it is listed
        for; a built module backs its own topic while a test verifies it.
        """
        from warp2.ask.logic_learning import TOPIC_PROOFS
        from warp2.work.side.maths import MathStep
        from warp2.work.side.skill_work import artifact_of
        # Intention (2026-10-08): maths writes the same kind of claim into the
        # same KG; a maths claim is the maths step's to judge, not this one's.
        if MathStep.owns(proof):
            return True
        if TOPIC_PROOFS.get(concept) == proof:
            return True
        return (proof == artifact_of("logic", concept)
                and bool(work.loop.store.current(subject=proof, attr="verified_by")))

    def _tag(self, topic: str, domain: str, proof: str, proven: bool) -> int:
        """State what was learned as logic tags in the KG; how many were stated.

        Intention: THE LOGIC WEB'S FIRST WRITER. `LogicStore.attach` was built
        so the tag system could say how concepts connect, and nothing called
        it — the observer's Logic Web was always empty (found 2026-09-18).
        A proof that held SUPPORTS its topic at full temperature; the topic
        is PART OF its domain. A proof that did not hold states nothing:
        failing to prove is not evidence against. The concept is named by the
        topic, not the web page's title, so the same thing has one name.
        """
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return 0
        from warp2.store.logic import LogicStore
        logic = LogicStore(store)
        concept = f"concept:{topic}"
        stated = 0
        if domain:
            logic.attach(concept, f"domain:{domain}", "part_of")
            stated += 1
        if proven and proof:
            logic.attach(f"proof:{proof}", concept, "supports", temp=1.0)
            stated += 1
        return stated
