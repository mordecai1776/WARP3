# WARP2/warp2/work/side/maths.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/maths.py
#  Used by   : warp2/work/side/turns.py (ORDER), warp2/work/side/logic.py
#              (MathStep.owns — logic leaves maths claims to this step).
#  Uses      : warp2/ask/math_learning.py (MathLearning.learn_pass,
#              TOPIC_PROOFS), warp2/store/logic.py (LogicStore.attach — the
#              same concept tags logic writes), warp2/work/side/skill_work.py
#              (build work for topics with no proof; taking back unbacked
#              claims), warp2/train/training_blocks.py (ingest_math),
#              warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    Learn one maths topic, prove it, and write it as a training block. The
#    twin of warp2/work/side/logic.py: a topic with a hand-written proof is
#    proven by it; one with none becomes build work in the skills project
#    (projects/skills/math/<topic>.py) and is proven only when a test
#    verifies what the build lane wrote.
#  User intention (Andrew, 2026-10-08):
#    "we need to add in math in the same way as logic is in there."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step

# Intention: the folder the build lane writes maths topics into, one file each.
KIND = "math"


class MathStep(Step):
    """One pass of maths learning.

    Intention: the same rules as LogicStep — "proven" only when a proof for
    exactly this topic held; a topic with no proof becomes build work; claims
    in the KG no proof stands behind are taken back every turn.
    """

    verb = "learn_math"
    target = "practice:math"
    produced = ("state:knowledge", "state:training_blocks", "store:facts")
    learning = True

    def body(self) -> dict:
        """Intention: learn, then record, then tell — in that order, as logic does."""
        from warp2.ask.math_learning import MathLearning
        from warp2.work.side.skill_work import SkillWork
        got = MathLearning(self.shared.root, self.shared.state).learn_pass()
        status = str(got.get("status") or "")
        proof, text = got.get("proof_name", ""), got.get("proof_text", "")
        work = SkillWork(self.shared.loop, KIND)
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
            self.shared.ingestor.ingest_math(
                concept=got["topic"], domain=got["domain"], proof_name=proof,
                proof=text, test_msg=got.get("message", ""),
                proven=proven, time_ms=float(got.get("execution_time_ms", 0.0)))
        tags = self._tag(got["topic"], got.get("domain", ""), proof, proven)
        taken_back = work.retract_unbacked(lambda name, concept: self._backed(work, name, concept))
        self.shared.tell(
            f"Math Skill: {proof} [{got['topic']}] — {status.upper()}",
            concept=got["topic"], proof=proof, status=status)
        return {"concept": got["topic"], "proof": proof, "status": status,
                "math_tags": tags, "taken_back": taken_back}

    @staticmethod
    def owns(proof: str) -> bool:
        """Whether a proof name is one of maths' own — a hand-written maths proof or a built maths module.

        Intention: maths and logic write the same kind of claim
        ("<proof> supports <concept>") into the one KG. Each step judges only
        its own claims and leaves the other's alone, so neither takes back
        what the other proved.
        """
        from warp2.ask.math_learning import TOPIC_PROOFS
        from warp2.work.side.skill_work import PROJECT
        name = str(proof)
        return name in set(TOPIC_PROOFS.values()) or name.startswith(f"projects/{PROJECT}/{KIND}/")

    @classmethod
    def _backed(cls, work, proof: str, concept: str) -> bool:
        """Whether a proof really stands behind "<proof> supports <concept>".

        Intention: a claim that is not maths' own is not this step's to judge,
        so it stands. A hand-written maths proof backs only the topics it is
        listed for; a built module backs its own topic while a test verifies it.
        """
        from warp2.ask.math_learning import TOPIC_PROOFS
        from warp2.work.side.skill_work import artifact_of
        if not cls.owns(proof):
            return True
        if TOPIC_PROOFS.get(concept) == proof:
            return True
        return (proof == artifact_of(KIND, concept)
                and bool(work.loop.store.current(subject=proof, attr="verified_by")))

    def _tag(self, topic: str, domain: str, proof: str, proven: bool) -> int:
        """State what was learned as concept tags in the KG; how many were stated.

        Intention: the same tags logic states, so maths topics join the one
        concept web: the topic is PART OF its field, and a proof that held
        SUPPORTS its topic at full temperature. A proof that did not hold
        states nothing — failing to prove is not evidence against.
        """
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return 0
        from warp2.store.logic import LogicStore
        tags = LogicStore(store)
        concept = f"concept:{topic}"
        stated = 0
        if domain:
            tags.attach(concept, f"domain:{domain}", "part_of")
            stated += 1
        if proven and proof:
            tags.attach(f"proof:{proof}", concept, "supports", temp=1.0)
            stated += 1
        return stated
