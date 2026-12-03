# WARP3/warp2/store/unstated.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/unstated.py
#  Used by   : warp2/work/loop.py, which asks it what a unit of work is FOR
#              before it hands that unit to anybody.
#  Uses      : warp2/store/questions.py (the note to ask), warp2/research/
#              need.py (the going and looking), warp2/gate/contracts.py (what
#              this tree already holds to be the practice for a kind of work).
#  Description:
#    What to do when nobody has said what a thing is for. Three answers at
#    once: a note to ask, research raised to go and find the best known
#    practice, and — so the work is not blocked meanwhile — the best thing this
#    tree already knows, carried with its source so it can never be mistaken
#    for something a person said.
#  User intention (Andrew, 2026-09-07):
#    "When user intention is not known it needs to make a note to ask and use
#    the best known practice for the situation." And: "it should also do
#    research online for the best known practice at that point."
#    THE HOLE HE WAS POINTING AT, measured: with no `user_intention` for a
#    target, the loop set no `proves_intention`, so the gate's
#    `realizes_the_intention` clause said NOTHING to the work and then PASSED
#    it — `_intention_coverage` returns (0, 0) meaning no opinion. So a file
#    could be built for no stated reason, accepted, and nobody was ever asked.
#    That is the first file WARP ever built, re-opened from behind.
#  Principles: Clean — silence is recorded as silence, and a stand-in is never
#    written as the user's word. Adaptive — the work is not stopped for want of
#    a sentence; it proceeds on the best available answer and improves when a
#    better one arrives. Smooth — the answer degrades through named sources
#    rather than switching between "known" and "unknown".
# ============================================================================
from __future__ import annotations

from warp2.gate.contracts import contract_for
from warp2.research.need import NotAQuestion
from warp2.store.questions import TO_ASK

# Where a working intention came from, worst to best. Intention: THE SOURCE
# TRAVELS WITH THE TEXT, always. A stand-in that arrives looking like Andrew's
# words is the 198,047 model-written intentions all over again, and the whole
# rebuild exists because that happened once.
STATED = "stated"          # a person said it about this exact thing
INHERITED = "inherited"    # a person said it about the project this belongs to
PRACTICE = "practice"      # this tree's own proven statement for this kind of work
UNKNOWN = "unknown"        # nothing at all — and that is said out loud


class Unstated:
    """The answer to "nobody said what this is for".

    Intention: it does three things and they are not alternatives. It NOTES a
    question for Andrew, because he is the only source of a real intention. It
    RAISES research, because the best known practice for a situation is a thing
    the world may already have written down. And it ANSWERS NOW with the best
    the tree already holds, because a unit of work that stops for want of a
    sentence is a unit that never gets done and teaches nobody anything.
    """

    def __init__(self, store, questions, needs) -> None:
        """Intention: keep the store, the questions and the needs this class raises work through."""
        self.store = store
        self.questions = questions
        self.needs = needs

    # -- the answer ----------------------------------------------------------

    # Intention: ONE CALL, AND IT NEVER RETURNS NOTHING. The caller wants a
    # sentence to put in front of the work; what it gets back always says where
    # that sentence came from, so a reader downstream can tell the difference
    # between what Andrew wants and what this tree guessed was sensible.
    def working_intention(self, subject: str, kind: str = "",
                          project: str = "") -> dict:
        """What this thing is for, as well as anybody currently knows."""
        said = self.store.current(subject=str(subject), attr="user_intention")
        if said:
            return {"text": str(said[0]["value"]), "source": STATED,
                    "from": str(subject), "asked": "", "researching": ""}

        # A research unit already carries its purpose as a question. Asking
        # what the need is for recursively creates research about research.
        if kind == "research" and str(subject).startswith("need:"):
            question = self.store.current(subject=str(subject), attr="question")
            if question:
                return {"text": str(question[0]["value"]), "source": PRACTICE,
                        "from": str(subject), "asked": "", "researching": ""}

        # Nobody said. Note it and go looking, BEFORE answering, so the answer
        # below is never quietly the end of the matter.
        asked = self.note_to_ask(subject, kind)
        researching = self.look_into(subject, kind, project)

        held = self.store.current(subject=str(project), attr="user_intention") if project else []
        if held:
            # Intention: HIS WORDS ABOUT THE WHOLE are better than this tree's
            # words about the kind. An area of a project inherits what the
            # project is for, and that is still a person's sentence.
            return {"text": str(held[0]["value"]), "source": INHERITED,
                    "from": str(project), "asked": asked, "researching": researching}

        contract = contract_for(kind)
        if contract is not None and getattr(contract, "purpose", ""):
            # Intention: THE CONTRACT'S PURPOSE IS THE BEST KNOWN PRACTICE THIS
            # TREE HAS, and it is not a guess: it is the line every unit of this
            # kind is already judged against, with clauses that are tested.
            return {"text": str(contract.purpose), "source": PRACTICE,
                    "from": f"contract:{kind}", "asked": asked,
                    "researching": researching}

        return {"text": "", "source": UNKNOWN, "from": "", "asked": asked,
                "researching": researching}

    # -- the note ------------------------------------------------------------

    # Intention: A NOTE, NOT A HOLD. `Questions.ask` normally stops every
    # altering action aimed at the thing until Andrew answers, and that is
    # right when HE raised the doubt. This doubt is the machine's, and stopping
    # the work over it would turn "use the best known practice meanwhile" into
    # "do nothing until asked" — the opposite of what he said. So it is asked
    # under a kind the guards do not block on, and it waits for him rather than
    # standing in his way. Idempotent because the question's identity is the
    # hash of what it is about and what it says.
    def note_to_ask(self, subject: str, kind: str = "") -> str:
        """Put a question about this thing on the list for Andrew."""
        # Intention (BUILD_LOG 1811a): a unit of work with no thing named has
        # nothing to ask about. The question would hold nothing, and the store
        # refuses a "derives" fact with no object - that refusal ended the web
        # lane again and again on 2026-11-17/18 (state/lanes/web.log). So no
        # note, the same as look_into below already does for a blank subject.
        if not str(subject or "").strip():
            return ""
        doing = f" for the {kind} work on it" if kind else ""
        made = self.questions.ask(
            str(subject),
            f"nobody has said what this is for{doing} — what is it for?",
            kind=TO_ASK)
        return str(made["question"])

    # Intention: GO AND LOOK IT UP, ABOUT THE THING ITSELF. Andrew: "it should
    # also do research online for the best known practice at that point", and
    # "the need for research should come from literally everything." Raising a
    # need is how looking happens in this tree — the loop's `research` kind
    # takes open needs and `warp2/research/look.py` fetches and records the
    # sources with their digests.
    #
    # The first version raised the need about the PROJECT, because
    # `Needs.raise_need` refused a need about anything with no stated
    # intention, and this is the case where nothing is stated. Andrew corrected
    # that rule rather than the workaround: the need is about the unstated
    # thing, which is what a person reading it would expect, and the need
    # records that NOTHING WAS STATED as what seeded it — so research grown out
    # of a silence is visible as that instead of looking like research grown
    # out of somebody's words.
    def look_into(self, subject: str, kind: str = "", project: str = "") -> str:
        """Raise research for the best known practice for this thing."""
        import re
        sub = str(subject or "").strip()
        if not sub or sub.startswith(("need:", "work:", "receipt:", "finding:")):
            return ""
        bare = sub.rsplit(":", 1)[-1]
        if len(bare) >= 16 and re.fullmatch(r"[0-9a-fA-F]+", bare):
            return ""

        # If already generally proven, do not spawn another research need
        if any(f.get("value") == "generally_proven" for f in self.store.current(subject=sub, attr="research_status")):
            return ""

        name = sub.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        for ext in (".py", ".json", ".txt", ".md"):
            if name.endswith(ext):
                name = name[:-len(ext)]
        clean_name = " ".join(re.sub(r"[_:\-]+", " ", name).split()) or name
        doing = kind or "work"
        about = f" in {project.split(':', 1)[-1]}" if project else ""
        try:
            made = self.needs.raise_need(
                str(subject),
                f"what is the best known practice for {doing} of {clean_name}{about} "
                f"and what should it be for",
                seed="nobody has said what this is for")
        except (NotAQuestion, ValueError):
            # Intention: a question this tree will not accept as a question is
            # not an error in the caller. The note to ask still stands and the
            # work still proceeds on the practice, which is the arrangement.
            return ""
        return str(made["need"])

    # -- reading -------------------------------------------------------------

    # Intention: the list a person actually wants — every thing the machine had
    # to guess about, so answering them is one sitting rather than an
    # archaeology. Read from the questions, because that is where they were put.
    def waiting(self) -> list:
        """Everything the machine has had to work on without being told why."""
        return [row for row in self.questions.open_questions()
                if row.get("kind") == TO_ASK]
