# WARP3/warp2/work/side/eye_needs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_needs.py
#  Used by   : warp2/work/side/eye.py (EyeStep); warp2/work/side/tests.
#  Uses      : projects/behemoth_eye/eye (Eye.needed_actions, approve_need,
#              activation.REST), warp2/store/questions.py (through the
#              loop: ask a person, read their answer); (stdlib) json,
#              pathlib.
#  Description:
#    The Eye's needs for actions, carried to a person and back. Every
#    turn, each need the Eye proposes (the WARP keeps doing the same thing
#    after answers that are alike, and no action of the Eye's does it) is
#    asked as a question about that one action ("eye action: <what>"), once.
#    When the person answers yes, the action is
#    made and taught the answers it missed (Eye.approve_need); when they
#    answer anything else, the need is let go and not asked again. An
#    action that touches the world is only ever made with a person's yes.
#    Which needs were asked, and how they were answered, is kept beside the
#    Eye (state/models/eye/needs_asked.json).
#    2026-11-22: a question still open from before needs came only from what
#    was done (an example's label) is withdrawn; new rows say "from": "done".
#  User intention (Andrew, 2026-09-19): "the production will be handled by
#    a action pair. Which should be able to be created and trained by
#    need." "lets do all but the chat ... The rest we need to get in there."
# ============================================================================
"""The Eye's needs, asked of a person and made on their yes."""
from __future__ import annotations

import json
from pathlib import Path


class EyeNeeds:
    """Proposed needs, the questions asked for them, and what was answered."""

    def __init__(self, state, loop) -> None:
        """Intention: the questions go through the WARP's own question door; without it nothing is asked."""
        self.path = Path(state) / "models" / "eye" / "needs_asked.json"
        self.loop = loop

    def _read(self) -> dict:
        """Intention: every need asked so far: its question and, once answered, what was decided."""
        if not self.path.is_file():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, asked: dict) -> None:
        """Intention: kept whole, beside the Eye."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asked, ensure_ascii=False, indent=1), encoding="utf-8")

    def _withdraw_label_questions(self, asked: dict) -> None:
        """Intention (2026-11-22): a question still open from before needs came only from what was done ("from" not
        "done") was asked about an example's label, not a need - it is withdrawn and never asked again. Measured: all
        55 open on 2026-11-22 were labels ("blocks: text: right", "pictures: dog")."""
        questions = getattr(self.loop, "questions", None)
        for what, row in asked.items():
            if row.get("state") != "asked" or row.get("from") == "done":
                continue
            if questions is not None:
                try:
                    questions.withdraw(row["question"], "asked about an example's label, not about something done")
                except Exception:  # noqa: BLE001 - a question already gone needs no withdrawing
                    pass
            row["state"] = "withdrawn"

    def run(self, eye) -> dict:
        """Intention: ask what is newly needed, then act on every answer that has come back."""
        from projects.behemoth_eye.eye.activation import REST
        questions = getattr(self.loop, "questions", None)
        store = getattr(self.loop, "store", None)
        if questions is None or store is None:
            return {"asked": 0, "made": [], "why": "no question door on this loop"}
        asked = self._read()
        self._withdraw_label_questions(asked)
        new = 0
        for need in eye.needed_actions():
            if need["what"] in asked:
                continue
            # Intention: THE QUESTION HOLDS WHAT IT IS ABOUT, AND NOTHING
            # MORE (#127). It used to be asked about `component:eye`, and the
            # hold — rightly — stops every altering action on the thing a
            # person has asked about. So four questions about whether to MAKE
            # AN ACTION froze all of the Eye's training and the chat's with
            # it: measured 2026-09-20, `train_eye` and `train_chat` refused
            # every turn for a day. The question is about one proposed
            # action, so it is asked about that action.
            said = questions.ask(f"eye action: {need['what']}", (
                f"The Eye's answers keep being followed by \"{need['what']}\" "
                f"({need['times']} times, done by {', '.join(need['by'])}). Should the Eye get its own "
                f"action for it? Answer yes to make it, or no."))
            asked[need["what"]] = {"question": said["question"], "state": "asked", "from": "done"}
            new += 1
        made = []
        for what, row in asked.items():
            if row["state"] != "asked":
                continue
            answer = store.current(subject=row["question"], attr="answer")
            if not answer:
                continue
            text = str(answer[0]["value"]).strip().lower()
            if text.startswith("yes"):
                eye.approve_need(what, [what, REST], what, "a person's yes")
                row["state"] = "made"
                made.append(what)
            else:
                eye.needs.met(what)
                row["state"] = "declined"
        self._write(asked)
        return {"asked": new, "made": made}
