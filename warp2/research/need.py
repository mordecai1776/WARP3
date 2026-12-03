# WARP3/warp2/research/need.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/need.py
#  Used by   : warp2/research/look.py, which only looks when one of these says
#              to; the loop, which raises them.
#  Uses      : warp2/store/store.py; stdlib re.
#  Description:
#    What a need is, where one may come from, and the shape a question must
#    have before it is allowed to be asked.
#  User intention (Andrew):
#    Need-gated. And the audit's line: the 220 intentions Andrew wrote come
#    across; the 198,047 the machine invented do not.
#    AMENDED 2026-09-07: "the need for research should come from literally
#    everything." A need may now be raised about anything — the old rule let a
#    need come only from a stated intention, which stopped the machine looking
#    things up at the exact moment it knew least. The audit's line is held by
#    RECORDING what seeded each need rather than by refusing to raise one, so
#    research grown from an invention stays visible as that.
# ============================================================================
from __future__ import annotations

import re

from warp2.settings import number
from warp2.util import now_iso, sha256_hex

# The shortest and longest a question may be. Short enough to be a fragment,
# long enough to be a paste — both are the shape of a question nobody wrote.
LEAST_WORDS = number("WARP3_NEED_LEAST_WORDS", 4, minimum=2)
MOST_WORDS = number("WARP3_NEED_MOST_WORDS", 40, minimum=5)

# How many times a need may come back with nothing before it is set down. A
# question that cannot be answered this way is a real answer about the
# question, not a reason to keep asking it.
MOST_ATTEMPTS = number("WARP3_NEED_MOST_ATTEMPTS", 3, minimum=1)

# The shapes that mean somebody's error message became somebody's question.
# Taken from the real one WARP asked, which contained every single one.
NOT_A_QUESTION = ("{", "}", "[", "]", "\\", "```", "unavailable this run",
                  "None", "null", "Traceback", "  ")

OPEN = "open"
ANSWERED = "answered"
SET_DOWN = "set_down"
PROVEN = "proven"


class NotAQuestion(ValueError):
    """The question is not one. Refusing costs a length check.

    Intention: WARP asked, verbatim, an error message quoted into itself —
    `What current external evidence should inform intention 'alternate':
    {"alt_research": "OUTSIDE-SOURCE ALT RESEARCH unavailable this run; …` —
    and recorded the answer as verified against an excerpt about larval
    zebrafish behaviour. One rule would have stopped all 469 records: a
    question that is not a sentence is not a question.
    """


def phrase(question: str) -> str:
    """The question, checked for being one, or a refusal.

    Intention: this is the cheapest guard in the tree and it is worth more than
    anything downstream of it. A pipeline that turns a malformed string into a
    literature search will find literature — there is always literature.
    """
    text = " ".join(str(question or "").split())
    if not text:
        raise NotAQuestion("there is no question")
    for shape in NOT_A_QUESTION:
        if shape in text:
            raise NotAQuestion(f"that is not a question, it contains {shape!r}")
    words = text.split()
    if len(words) < int(LEAST_WORDS):
        raise NotAQuestion(f"that is a fragment, not a question: {text!r}")
    if len(words) > int(MOST_WORDS):
        raise NotAQuestion(f"that is a paste, not a question ({len(words)} words)")
    return text


class Needs:
    """What the system does not know, and wants to.

    Intention: a need is a fact like everything else, so "what have we gone
    looking for and what came of it" is a question the store answers rather
    than a second index nobody reads. WARP kept a 3 MB file of these and
    nothing ever read the 92.3% failure rate off it.
    """

    def __init__(self, store) -> None:
        """Intention: keep the store every need is written to and read from."""
        self.store = store

    def raise_need(self, about: str, question: str, seed: str = "") -> dict:
        """Record a need about anything, and record what raised it.

        Intention: THE LAW CHANGED ON 2026-09-07 AND THE REASON FOR IT DID NOT.
        This refused a need about anything with no stated intention — "a need
        may come from a user_intention and from nothing else" — because WARP's
        research asked its questions FROM machine-written intentions and the
        questions inherited the invention.

        Andrew: "the need for research should come from literally everything."
        He is right, and the old rule was protecting the wrong edge. The danger
        was never that a thing got researched; it was that a MODEL'S SENTENCE
        got treated as HIS and then quietly became the seed of everything
        downstream. Refusing to research an unstated thing did not prevent
        that — it only stopped the machine looking things up at the exact
        moment it knew least, which is when looking up is worth most.

        So the protection is kept and moved: a need may be raised about
        anything, and it RECORDS WHAT IT CAME FROM. `seeded_by` says whether
        the question grew out of something a person stated, out of the absence
        of one, or out of whatever the caller names — so research seeded by an
        invention is visible as that, and can be invalidated with it, instead
        of being indistinguishable after the fact.
        """
        stated = self.store.current(subject=about, attr="user_intention")
        came_from = str(seed or ("a stated intention" if stated
                                 else "nothing was stated about it"))
        asked = phrase(question)
        subject = f"need:{sha256_hex(f'{about}|{asked}'.encode('utf-8'))[:16]}"
        self.store.assert_fact(subject, "has", attr="kind", value="need")
        self.store.assert_fact(subject, "has", attr="question", value=asked)
        # Intention (2026-10-09, fix 5.6, R4): the same question raised again
        # keeps the state it has — answered, set down or proven — and only a
        # question never asked opens. Raising set it open every time, and the
        # frontier raises its questions on every pass, so the web lane looked
        # one question up 19 times, answering it each time. A failed review
        # still opens a question on purpose (warp2/make/research_review.py).
        if not self.store.current(subject=subject, attr="state"):
            self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        self.store.assert_fact(subject, "has", attr="raised", value=now_iso())
        self.store.assert_fact(subject, "has", attr="seeded_by", value=came_from)
        self.store.assert_fact(subject, "derives", str(about))
        return {"need": subject, "question": asked, "about": about,
                "seeded_by": came_from}

    def open_needs(self) -> list:
        """Intention: every need still open, with its question, what it is about, who raised it and how often it
        was tried.
        """
        return list(self.each_open_need())

    def each_open_need(self):
        """Intention (2026-11-22, measured: unanswered_needs was 25.6 s of every derive_work pass): the open needs one
        at a time, in the same order - a caller that wants only the first few (sourcing asks for 25) reads only
        those, not four facts of every open need."""
        # Intention (2026-11-22, measured on the PC: current(attr="state") took 15-33 s a pass, 92 s cold, building
        # every thing's whole row to keep the open needs): who says which state is read from the attribute's own two
        # columns (store.said_now - 0.03 s warm, 5.5 s cold), the newest statement for each, in the same order.
        from warp2.store.store import said_now_of
        for fact in said_now_of(self.store, "state"):
            subject = fact["subject"]
            if fact["value"] != OPEN or not str(subject).startswith("need:"):
                continue
            yield {"need": subject,
                   "question": _text(self.store, subject, "question"),
                   "about": _object(self.store, subject, "derives"),
                   "seeded_by": _text(self.store, subject, "seeded_by"),
                   "attempts": _count(self.store, subject, "attempts")}

    def attempted(self, need: str, found: bool, why: str = "") -> dict:
        """One attempt at a need, and what it produced.

        Intention: INSUFFICIENT IS A REAL ANSWER AND IT IS RECORDED. 92.3% of
        WARP's records were insufficient and that was the pipeline being
        honest; what was missing is that nothing read the number. A need that
        keeps coming back empty is a question that cannot be answered this way,
        and it is set down like any other unit of work.
        """
        attempts = _count(self.store, need, "attempts") + 1
        self.store.assert_fact(need, "has", attr="attempts", value=str(attempts))
        if found:
            self.store.assert_fact(need, "has", attr="state", value=ANSWERED)
            return {"need": need, "state": ANSWERED, "attempts": attempts}
        if attempts >= int(MOST_ATTEMPTS):
            self.store.assert_fact(need, "has", attr="state", value=SET_DOWN)
            self.store.assert_fact(need, "has", attr="set_down_because",
                                   value=why or f"nothing found in {attempts} attempts")
            return {"need": need, "state": SET_DOWN, "attempts": attempts}
        return {"need": need, "state": OPEN, "attempts": attempts}

    def mark_proven(self, need: str, why: str = "") -> dict:
        """Mark a need settled because its subject is generally proven."""
        self.store.assert_fact(need, "has", attr="state", value=PROVEN)
        if why:
            self.store.assert_fact(need, "has", attr="settled_because", value=why)
        return {"need": need, "state": PROVEN}

    def standing(self) -> dict:
        """How research is doing, in the one form that matters.

        Intention: WARP's 7.2% was in a file nobody read. This is the same
        number, in the place the ledger and the gate's scoreboard already are.
        """
        states: dict = {}
        # Intention (2026-11-22, as each_open_need): the states are read from the attribute's own columns
        # (store.said_now), not as whole rows - every work item and need has a state, and derive_work read them all
        # on every pass (a 41 s pass whose timed parts added to 0.09 s).
        from warp2.store.store import said_now_of
        for fact in said_now_of(self.store, "state"):
            if not str(fact["subject"]).startswith("need:"):
                continue
            states[fact["value"]] = states.get(fact["value"], 0) + 1
        answered = states.get(ANSWERED, 0)
        proven = states.get(PROVEN, 0)
        total = sum(states.values())
        settled_positive = answered + proven
        return {"answered": answered, "proven": proven, "open": states.get(OPEN, 0),
                "set_down": states.get(SET_DOWN, 0), "asked": total,
                "share_answered": round(settled_positive / total, 4) if total else 0.0}


# Intention: one attribute of one subject, read as text. A fact that is not
# there reads as "", because a caller asking what something says should not
# have to know the difference between silent and absent.
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: the other side of a fact — what the subject points at. Same
# reading rule: absent is "".
def _object(store, subject: str, relation: str) -> str:
    facts = store.current(subject=subject, relation=relation)
    return str(facts[0]["object"]) if facts else ""


# Intention: a count that is absent reads as zero, and a count that is nonsense
# reads as zero too — a corrupt number must not make a need immortal.
def _count(store, subject: str, attr: str) -> int:
    try:
        return int(_text(store, subject, attr) or 0)
    except (TypeError, ValueError):
        return 0
