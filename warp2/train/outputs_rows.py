# WARP3/warp2/train/outputs_rows.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/outputs_rows.py
#  Used by   : warp2/train/runner.py (TrainingRunner.run_training — every
#              graded answer joins the round's examples), warp2/refine/
#              sources.py (Sources.outputs — the same rows, so the refinery
#              weighs them and thins the ones that teach least),
#              warp2/work/side/eye_from_models.py (one_turn — light rows,
#              read whole only when taught; BUILD_LOG 2892).
#  Uses      : warp2/train/outputs.py (the record of every answer and grade,
#              and the evidence its bytes are in).
#  Description:
#    Every graded answer as a training example. One that was accepted
#    teaches its answer to its ask, weighted by how good the other models
#    judged it. One that was not accepted is NEVER taught as an answer to
#    copy: it teaches judging it — the ask and the answer in, how good it
#    was and every fault out — weighted by how far it fell short. An answer
#    no one has graded yet stays in the record and the web, and is not
#    trained on until something says how it did.
#  User intention (Andrew, 2026-09-25): "Everything every model does should
#    be kept as training the fails can be just as important as the pass. How
#    much did it fail and in what way all of that should be looked at when
#    breaking down training." And his rule since 2026-09-11: "the mistake
#    sets the weight and is never the lesson" — the old WARP trained on rows
#    82% failing and its models diverged.
# ============================================================================
from __future__ import annotations

from warp2.train.outputs import GRADED, KEPT, Outputs

# Intention: what a failed answer is turned into — a question about it.
JUDGE_IT = ("An answer was given for this{what}. It was not accepted. Say how good it is, from 0 to 1, "
            "and everything that is wrong with it.\n\nThe ask:\n{prompt}\n\nThe answer:\n{answer}")


def combined(grades: list) -> dict:
    """All the grades one answer was given, as one.

    Intention: THE LAST WORD ON PASSING, EVERY FAULT, THE MEAN SCORE. A file
    the gate took and the judges then scored low is known by both; nothing
    any grade said is dropped.
    """
    out = {"faults": [], "by": {}, "how": []}
    scores = []
    for grade in grades:
        if "passed" in grade:
            out["passed"] = bool(grade["passed"])
        if grade.get("score") is not None:
            scores.append(float(grade["score"]))
        for fault in grade.get("faults") or []:
            if fault not in out["faults"]:
                out["faults"].append(fault)
        out["by"].update(grade.get("by") or {})
        out["how"].append(str(grade.get("how") or ""))
        for key in ("kind", "about"):
            if grade.get(key):
                out[key] = grade[key]
    if scores:
        out["score"] = sum(scores) / len(scores)
    if "passed" not in out and scores:
        out["passed"] = out["score"] > 0.5
    return out



# Intention (check A4): the grades given by the checks a round is judged on —
# warp2/train/held_out.py and warp2/train/evaluator.py. Their answers are kept
# in the record, never as training.
CHECK_GRADES = ("held-out check", "benchmark check")

class OutputsRows:
    """The record of every answer, read as training examples."""

    def __init__(self, state_dir) -> None:
        """Intention: the one record for this state folder."""
        self.outputs = Outputs.for_state(state_dir)

    def examples(self, light: bool = False) -> list:
        """Every graded answer as one example, pass or fail; ungraded ones wait. With `light`, each is only what
        picks and orders it (id, kind, model, passed) and its words are read by `whole` when it is used."""
        kept = {row["id"]: row for row in self.outputs.rows(KEPT)}
        grades: dict = {}
        for row in self.outputs.rows(GRADED):
            grades.setdefault(row["id"], []).append(row)
        out = []
        for oid, given in grades.items():
            answer = kept.get(oid)
            if answer is None:
                continue
            example = (self.light(answer, combined(given)) if light else self.example(answer, combined(given)))
            if example:
                out.append(example)
        return out

    def light(self, answer: dict, grade: dict) -> dict | None:
        """Intention (BUILD_LOG 2892): one answer as `example` would take it, WITHOUT reading its words from the
        evidence store - the same answers are kept or left out (`taken`), and `whole` reads the words later. The
        Eye's teaching step read all ~26,000 graded answers' words (two files each) every turn to teach one or
        two; the turn's 150 s ran after 1,000-2,900 s of reading."""
        if not self.taken(grade):
            return None
        kind = str(grade.get("kind") or answer.get("kind") or "answer")
        return {"kind": kind, "source": "outputs", "output": answer["id"], "model": answer.get("model"),
                "passed": grade["passed"], "rows": (answer, grade)}

    def whole(self, example: dict) -> dict:
        """Intention: a light example with its words read; any other example is already whole and comes back as is."""
        rows = example.get("rows")
        if not rows:
            return example
        return self.example(*rows) or example

    @staticmethod
    def taken(grade: dict) -> bool:
        """Intention: whether a grade makes an example at all - it says how the answer did, and it is not a check's."""
        return "passed" in grade and str(grade.get("how") or "") not in CHECK_GRADES

    def _text(self, digest) -> str:
        """Intention: bytes from the evidence store as text; "" when there are none."""
        try:
            return self.outputs.evidence.text(str(digest)) if digest else ""
        except Exception:
            return ""

    def example(self, answer: dict, grade: dict) -> dict | None:
        """One answer and its grade as a training example, or None when it did not say how it did."""
        # Intention (2026-10-09, check A4): AN ANSWER TO A CHECK IS NEVER
        # TRAINED ON. Answers to held-out and benchmark jobs went into the next
        # round's training, so the round after was judged on jobs it had been
        # taught the answers to — the check stopped being a check. (`taken`
        # also turns away a grade that does not say how the answer did.)
        if not self.taken(grade):
            return None
        kind = str(grade.get("kind") or answer.get("kind") or "answer")
        about = str(grade.get("about") or answer.get("about") or "")
        prompt = self._text(answer.get("prompt")) or (f"Write {about}" if about else f"Answer this {kind}")
        said = self._text(answer.get("answer"))
        score = grade.get("score")
        base = {"kind": kind, "artifact": about or f"output:{kind}", "source": "outputs",
                "output": answer["id"], "model": answer.get("model"), "passed": grade["passed"],
                "score": score, "faults": list(grade["faults"]), "graded_by": grade["how"]}
        if grade["passed"]:
            # Intention: the better the others judged it, the more it teaches.
            # Intention (check A6): with no score there is no temperature —
            # a made-up 1.0 gave every gate-passed answer double weight.
            return {**base, "instruction": prompt, "response": said,
                    **({"temp_weight": float(score)} if score is not None else {})}
        what = f" ({kind}{': ' + about if about else ''})"
        told = f"Score: {float(score or 0.0):.2f}\n" + ("\n".join(f"- {f}" for f in grade["faults"])
                                                         or "- it was not accepted")
        # Intention: the further it fell short, the more its judging teaches.
        return {**base, "instruction": JUDGE_IT.format(what=what, prompt=prompt, answer=said or "(nothing)"),
                "response": told, **({"temp_weight": 1.0 - float(score)} if score is not None else {})}
