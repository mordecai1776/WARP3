# WARP3/warp2/store/questions.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/questions.py
#  Used by   : warp2/record/guards.py (an open question holds its target);
#              warp2/run.py, which is how a person asks and answers.
#  Uses      : warp2/store/store.py, warp2/util.py.
#  Description:
#    The questions a person has open, and what they hold. An open question is a
#    hold on one thing: nothing may change it until the question is answered.
#  User intention (Andrew):
#    A refusal is a user-set hard limit — the only kind of hard limit allowed.
#    This is the surface where he sets one, on one thing, in his own words.
# ============================================================================
from __future__ import annotations

from warp2.util import now_iso, sha256_hex

OPEN = "open"
ANSWERED = "answered"
WITHDRAWN = "withdrawn"

# The two kinds of hold. They read the same to a guard and differently to a
# person: one is a question only Andrew can answer, the other is a piece of
# research the system itself must finish before it may build on the thing.
USER_QUESTION = "user_question"
REQUIRED_NEED = "required_need"

# The third kind, and the only one that holds NOTHING. Intention: Andrew,
# 2026-09-07 — "when user intention is not known it needs to make a note to ask
# and use the best known practice for the situation." The doubt is the
# machine's, not his, so stopping every altering action on the thing until he
# answers would turn "use the best known practice meanwhile" into "do nothing
# until asked". The guards block on the two kinds above and deliberately not on
# this one: it waits for him instead of standing in his way.
TO_ASK = "to_ask"


class Questions:
    """What is being held, by whom, and until what.

    Intention: a hold is a FACT about a thing, like everything else — so "what
    is blocked and why" is a question the store answers, and a hold that was
    lifted stays readable rather than disappearing. WARP kept these as graph
    nodes with a status; the shape is the same and the door is smaller.
    """

    def __init__(self, store) -> None:
        """Intention: keep the store every question is written to and read from."""
        self.store = store

    # -- asking --------------------------------------------------------------

    def ask(self, about: str, question: str, kind: str = USER_QUESTION) -> dict:
        """Hold one thing until this is answered.

        Intention: the hold is on the THING, not on a kind of work, because a
        person's doubt is about the thing. Every altering action aimed at it is
        refused while this is open, including the ones nobody has written yet.
        """
        text = " ".join(str(question or "").split())
        if not text:
            raise ValueError("a question with no words holds nothing")
        subject = f"question:{sha256_hex(f'{about}|{text}'.encode('utf-8'))[:16]}"
        self.store.assert_fact(subject, "has", attr="kind", value=str(kind))
        self.store.assert_fact(subject, "has", attr="question", value=text)
        self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        self.store.assert_fact(subject, "has", attr="asked", value=now_iso())
        self.store.assert_fact(subject, "derives", str(about))
        return {"question": subject, "about": str(about), "text": text, "kind": kind}

    def answer(self, question: str, said: str) -> dict:
        """Lift the hold, and keep what was said.

        Intention: the answer is kept ON the question, so a decision made a
        month ago is readable next to the thing it was about. A hold that
        vanishes when it is lifted takes its reason with it.
        """
        subject = question if str(question).startswith("question:") else f"question:{question}"
        if not self.store.current(subject=subject, attr="kind"):
            raise KeyError(f"there is no question called {question!r}")
        text = " ".join(str(said or "").split())
        if not text:
            raise ValueError("an answer with no words lifts nothing")
        self.store.assert_fact(subject, "has", attr="answer", value=text)
        self.store.assert_fact(subject, "has", attr="answered_at", value=now_iso())
        self.store.assert_fact(subject, "has", attr="state", value=ANSWERED)
        return {"question": subject, "state": ANSWERED, "answer": text}

    def withdraw(self, question: str, why: str = "") -> dict:
        """Intention: mark a question as no longer wanted, with the reason if given, without calling it answered.
        """
        # Intention: a question a person no longer wants asked. Different from
        # answered, because nothing was decided — and the difference matters
        # when somebody reads it back later.
        subject = question if str(question).startswith("question:") else f"question:{question}"
        self.store.assert_fact(subject, "has", attr="state", value=WITHDRAWN)
        if why:
            self.store.assert_fact(subject, "has", attr="withdrawn_because", value=why)
        return {"question": subject, "state": WITHDRAWN}

    # -- reading -------------------------------------------------------------

    def open_questions(self, about: str = "") -> list:
        """Intention: the open questions for a person, oldest first, optionally about one thing; research needs
        are left out.
        """
        from warp2.store.store import said_now_of
        out = []
        for fact in said_now_of(self.store, "state"):   # 2026-11-22: two columns, not every row whole
            subject = fact["subject"]
            if fact["value"] != OPEN or not str(subject).startswith("question:"):
                continue
            held = _object(self.store, subject, "derives")
            if about and held != about:
                continue
            if str(held).startswith("need:"):
                # A research need already carries its own question and proceeds autonomously
                continue
            out.append({"question": subject, "about": held,
                        "kind": _text(self.store, subject, "kind"),
                        "text": _text(self.store, subject, "question"),
                        "asked": _text(self.store, subject, "asked")})
        return sorted(out, key=lambda row: row["asked"])

    def standing(self) -> dict:
        """Intention: how many questions are open, answered and withdrawn, and how many were asked in all."""
        from warp2.store.store import said_now_of
        states: dict = {}
        for fact in said_now_of(self.store, "state"):   # 2026-11-22: two columns, not every row whole
            if not str(fact["subject"]).startswith("question:"):
                continue
            states[fact["value"]] = states.get(fact["value"], 0) + 1
        return {"open": states.get(OPEN, 0), "answered": states.get(ANSWERED, 0),
                "withdrawn": states.get(WITHDRAWN, 0),
                "asked": sum(states.values())}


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
