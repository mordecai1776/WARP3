# WARP3/warp2/train/outputs_web.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/outputs_web.py
#  Used by   : warp2/work/side/keep_outputs.py (KeepOutputsStep — a turn at a
#              time, beside the other side steps).
#  Uses      : warp2/train/outputs.py (the record of every answer and grade),
#              warp2/train/training_blocks.py (TrainingBlock, the training web
#              in the KG, infer_modality_from_domain), warp2/store/action/
#              answers.py (each graded answer as an outcome in the action
#              web), the store; stdlib json, pathlib.
#  Description:
#    Every answer in the record goes into the training web in the KG as a
#    training block, and every grade it is given afterwards goes onto that
#    block as facts: passed or not, its score, how many faults and which,
#    and what graded it. Read from where the last turn stopped, so each line
#    is taken in once, in batches — the KG is written as the record grows,
#    not once per model call.
#  User intention (Andrew, 2026-09-25): "everything the warp dose should go to
#    the kg in one web or another for training or example or other use."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.train.outputs import GRADED, KEPT, Outputs

# Intention: what kind of work maps to which training domain — the gate's
# kinds are code; everything else is read by the training web's own rule.
CODE_KINDS = ("build", "test", "revise", "connect", "update", "improve", "practice")


def block_id(oid: str) -> str:
    """Intention: the training block an answer is, named from the answer."""
    return f"out-{oid}"


class OutputsWeb:
    """The record of every answer, taken into the training web as it grows."""

    def __init__(self, state_dir, ingestor, store=None, procedural=None) -> None:
        """Intention: the record, the web's ingestor, the action web, and where the last turn stopped."""
        self.outputs = Outputs.for_state(state_dir)
        self.ingestor = ingestor
        # Intention: THE ACTION WEB (warp2/store/action/answers.py) — every
        # graded answer is an action's outcome too. None leaves it out.
        self.procedural = procedural
        self.store = store if store is not None else getattr(ingestor, "store", None)
        self.cursor_path = Path(state_dir) / "training" / "outputs_web.json"

    def _cursor(self) -> int:
        """Intention: the byte in the record the last turn stopped at; 0 before the first."""
        try:
            return int(json.loads(self.cursor_path.read_text(encoding="utf-8"))["at"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    def _save(self, at: int) -> None:
        """Intention: where this turn stopped, written whole."""
        from warp2.util import atomic_write_bytes
        self.cursor_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.cursor_path, json.dumps({"at": int(at)}).encode("utf-8"))

    def _new_lines(self) -> tuple:
        """Intention: the whole lines written since the last turn, and the byte after the last of them."""
        path = self.outputs.path
        if not path.is_file():
            return [], 0
        start = self._cursor()
        with path.open("rb") as stream:
            stream.seek(start)
            data = stream.read()
        end = data.rfind(b"\n") + 1
        rows = []
        for raw in data[:end].splitlines():
            try:
                rows.append(json.loads(raw.decode("utf-8", "replace")))
            except ValueError:
                continue
        return rows, start + end

    def kept_block(self, row: dict) -> str:
        """One kept answer as a training block in the web.

        Intention: THE ANSWER ITSELF IS NAMED, NOT COPIED — its prompt and
        answer by their digests in the evidence store, beside who gave it.
        Its weight is one: how much it teaches is for the refinery to measure,
        not for this to guess.
        """
        from warp2.train.training_blocks import TrainingBlock, infer_modality_from_domain
        kind = str(row.get("kind") or "")
        domain = "code" if kind in CODE_KINDS else infer_modality_from_domain(kind or "text")
        return self.ingestor.record_block(TrainingBlock(
            block_id=block_id(row["id"]), domain=domain,
            subject=str(row.get("about") or kind or "answer"),
            intent=f"what {row.get('model')} answered" + (f" for {kind}" if kind else ""),
            positive={"model": row.get("model"), "prompt": row.get("prompt"), "answer": row.get("answer")},
            negative="", weight=1.0,
            provenance={"model": row.get("model"), "kind": kind, "chars": row.get("chars"),
                        "kept_at": row.get("at")}))

    def grade_facts(self, row: dict) -> int:
        """One grade as facts on the answer's block; how many were written.

        Intention: EVERY WAY IT DID — passed or not, the score, each fault by
        name and how many, and what graded it — on the block, where training
        reads it.
        """
        if self.store is None:
            return 0
        subject = f"block:{block_id(row['id'])}"
        said = {"graded_by": row.get("how"), "passed": row.get("passed"), "score": row.get("score"),
                "fault_count": len(row.get("faults") or []) if "faults" in row or "passed" in row else None,
                "faults": " | ".join(row.get("faults") or []) or None,
                "judged_by": json.dumps(row["by"], sort_keys=True) if row.get("by") else None}
        written = 0
        for attr, value in said.items():
            if value is None:
                continue
            try:
                self.store.assert_fact(subject, "has", attr=attr, value=str(value))
                written += 1
            except Exception as exc:
                self.ingestor.kg_errors.append(f"{subject} {attr}: {type(exc).__name__}: {exc}")
        return written

    def turn(self) -> dict:
        """Take in every line since the last turn; what went in.

        Intention: A TURN TAKES WHAT IS THERE. However much the record grew
        since the last turn is what this one takes — the record's own growth
        sets the size of the batch.
        """
        rows, end = self._new_lines()
        blocks = facts = actions = 0
        kinds = {}
        for row in rows:
            if row.get("e") == KEPT:
                self.kept_block(row)
                kinds[row["id"]] = row.get("kind") or ""
                blocks += 1
            elif row.get("e") == GRADED:
                facts += self.grade_facts(row)
                actions += int(self.action_outcome(row, row.get("kind") or kinds.get(row["id"], "")))
        if rows:
            self._save(end)
        return {"lines": len(rows), "blocks": blocks, "grade_facts": facts, "actions": actions}

    def action_outcome(self, row: dict, kind: str) -> bool:
        """Intention: a graded answer as its action's outcome in the action web; whether it moved."""
        from warp2.train.block_sides import measurement_only
        if measurement_only({**row, "kind": row.get("kind") or kind}):
            return False  # Intention (Codex237): stored diagnostic grades never become action direction.
        if self.procedural is None:
            return False
        passed = row.get("passed")
        if passed is None and row.get("score") is not None:
            passed = float(row["score"]) > 0.5
        if passed is None:
            return False
        from warp2.store.action.answers import record
        try:
            return bool(record(self.procedural, row["id"], kind, bool(passed), row.get("faults") or ()).get("moved"))
        except Exception as exc:
            self.ingestor.kg_errors.append(f"action web {row['id']}: {type(exc).__name__}: {exc}")
            return False
