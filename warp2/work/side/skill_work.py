# WARP2/warp2/work/side/skill_work.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/skill_work.py
#  Used by   : warp2/work/side/code.py, warp2/work/side/logic.py,
#              warp2/work/side/maths.py.
#  Uses      : warp2/store/projects.py (the loop's Projects board: open,
#              add_area, names); the loop's store (verified_by, invalidate,
#              view.query).
#  Description:
#    A topic the code, logic or maths step has no hand-written proof for
#    becomes build work: an area of the `skills` project, whose artifact is
#    projects/skills/<code|logic|math>/<slug>.py. The loop's own build lane writes
#    it, the gate checks it, and a test proves it. Only then is the topic
#    proven, and its code is the training text.
#    Also takes back logic claims no proof stands behind.
#  User intention (Andrew, 2026-09-19):
#    "If shit like that is wrong fix it" — said of the code and logic steps
#    calling topics proven with tests of something else.
#    And 2026-09-18: bigger things should use the smaller things; it should
#    try to do every part of a task with smaller or simpler parts.
# ============================================================================
from __future__ import annotations

from warp2.settings import number

PROJECT = "skills"

# Intention: what the skills project is for, stated once when it is opened.
PROJECT_INTENTION = ("Code, logic and maths skills the machine can prove: each area is one topic, "
                     "written as a small module and proven by its own test.")

# Intention: how many unbacked logic claims one turn takes back. Each is one
# write to the lane, and writes in a loop are bounded on the writing.
RETRACT_PER_TURN = number("WARP2_SKILL_RETRACT_PER_TURN", 50, minimum=1)


def _slug_of(topic: str) -> str:
    """Intention: a file name from a topic — letters and digits, one underscore between."""
    kept = "".join(ch.lower() if ch.isalnum() else "_" for ch in str(topic).strip())
    while "__" in kept:
        kept = kept.replace("__", "_")
    return kept.strip("_") or "topic"


def artifact_of(kind: str, topic: str) -> str:
    """Intention: where the code for one topic is written — one file per topic."""
    return f"projects/{PROJECT}/{kind}/{_slug_of(topic)}.py"


def intention_of(kind: str, topic: str, summary: str) -> str:
    """Intention: what the module must do, in the topic's own words, and how it is checked."""
    # Intention: maths added 2026-10-08 (Andrew: "add in math in the same way as logic").
    what = {"code": "algorithm or pattern", "math": "mathematical method or theorem"}.get(
        kind, "rule of reasoning")
    return "\n".join([
        f"Implement the {what} '{topic}' as a small Python module.",
        f"What it is: {summary}".strip(),
        "Use the standard library only; no input, files or network.",
        "Name the main function or class after the topic, so a test can call it on its own cases.",
    ])


class SkillWork:
    """Build work for topics with no hand-written proof, and the code once it is proven."""

    def __init__(self, loop, kind: str) -> None:
        """Intention: the loop's own board and store, so the work lands with all other work."""
        self.loop = loop
        self.kind = str(kind)

    def proven_code(self, topic: str) -> tuple[str, str]:
        """(artifact, code) when the topic's module is built and a test verifies it, else ("", "").

        Intention: PROVEN MEANS VERIFIED. A file that is only on disk is a
        draft; `verified_by` is what the proof path writes when its test passed.
        """
        where = artifact_of(self.kind, topic)
        if not self.loop.store.current(subject=where, attr="verified_by"):
            return "", ""
        path = self.loop.root / where
        try:
            return where, path.read_text(encoding="utf-8")
        except OSError:
            return "", ""

    def commission(self, topic: str, summary: str) -> dict:
        """Make the topic's area once; say whether it was made this time.

        Intention: once. An area that already carries its intention is left
        alone, so asking again on every turn writes nothing.
        """
        where = artifact_of(self.kind, topic)
        if self.loop.store.current(subject=where, attr="user_intention"):
            return {"artifact": where, "made": False}
        if PROJECT not in self.loop.projects.names():
            self.loop.projects.open(PROJECT, intention=PROJECT_INTENTION,
                                    source="warp2/work/side/skill_work.py")
        self.loop.projects.add_area(PROJECT, f"{self.kind} skill {topic}",
                                    intention_of(self.kind, topic, summary), artifact=where)
        return {"artifact": where, "made": True}

    def retract_unbacked(self, backed) -> int:
        """End every `proof:* supports concept:*` claim that `backed(proof, concept)` refuses.

        Intention: THE KG MUST NOT KEEP A LIE ONCE IT IS KNOWN. The old step
        stated "<proof> supports <concept>" for proofs that never touched the
        concept. Those facts stay in the history, ended with the reason, and
        leave the live graph. Asked every turn, so a claim is taken back
        whenever the table behind it changes, not by a one-off clean-up.
        """
        view = getattr(self.loop.store, "view", None)
        if view is None:
            return 0
        rows = view.query("SELECT key, subject, attr FROM fact WHERE valid_to IS NULL"
                          " AND subject LIKE 'proof:%' AND attr LIKE 'logic:supports:concept:%'")
        ended = 0
        for row in rows:
            proof = str(row["subject"])[len("proof:"):]
            concept = str(row["attr"])[len("logic:supports:concept:"):]
            if backed(proof, concept):
                continue
            self.loop.store.invalidate(row["key"], reason=f"{proof} does not prove {concept}")
            ended += 1
            if ended >= int(RETRACT_PER_TURN):
                break
        return ended
