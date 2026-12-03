# WARP3/warp2/work/side/step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/step.py
#  Used by   : every step in warp2/work/side/, warp2/work/side/turns.py,
#              warp2/work/side/progress.py (Step.progress).
#  Uses      : warp2/work/side/shared.py (Shared), traceback (where a body
#              broke, for warp2/work/side/self_repair.py).
#  Description:
#    What every side step is: a verb, a target, what it produces, whether its
#    time share follows competence, and one body the pathway runs.
#  User intention (Andrew, 2026-09-18):
#    "make sure all of the parts are hooked up inside of it" — one shape, so
#    the loop can take any step's turn the same way.
# ============================================================================
from __future__ import annotations

import traceback
from pathlib import Path


class Step:
    """One side step. Subclasses set the names and write `body`.

    Intention: `learning` marks a step that is practice. Its share of the
    machine follows competence, the same as training: a lot while the work is
    being refused, less as it lands. Andrew, 2026-09-11: "a training amount
    that is connected to how much it is able to do".
    """

    verb = ""
    target = ""
    produced: tuple = ()
    learning = False
    # Intention (Andrew, 2026-11-29 19:00: "it should adapt to what is there with what it is doing"; BUILD_LOG
    # 2439): a step that sizes its own work to the room it has, piece by piece, as it goes - so it can take a turn
    # in any room at all. When the room is short these are the steps that get the turns (warp2/work/side/turns.py),
    # which is how the warp keeps working instead of waiting for memory. A step says this of itself only when its
    # body really asks the room for every piece it takes on; the default is that it does not.
    sizes_itself = False

    def __init__(self, shared) -> None:
        """Intention: every step reads the same shared ingestor, Eye and thread."""
        self.shared = shared

    def __call__(self) -> dict:
        """Intention: the pathway runs this. It returns a small plain dict for the journal.

        Intention: AND IF THE BODY BREAKS, WHERE. The pathway keeps only the
        error's words, and "Expected all tensors to be on the same device" says
        nothing about which file to fix. The deepest line inside this tree is
        kept on the step, so the turn can offer that file as work. The error
        itself is raised on unchanged — the pathway still records it.
        """
        self.broke_at = {}
        from warp2.train.focus import step_paused
        if step_paused(getattr(self.shared, "state", None), self.verb):
            return {"did": "paused", "why": "Andrew's Eye/images focus", "verb": self.verb}
        try:
            return self.body()
        except Exception as exc:
            self.broke_at = where_it_broke(exc, getattr(self.shared, "root", ""))
            raise

    def untrained(self) -> bool:
        """Intention: whether this learning step's work is still untrained, so its training goes first.

        Intention (Andrew, 2026-10-26: "Set training as priaiorty if things are
        untrained"; BUILD_LOG 671): a learning step says so itself, from what
        it has measured; one that cannot tell says no, and keeps its usual
        place.
        """
        return False

    def urgent(self) -> bool:
        """Whether a person is waiting on this step right now.

        Intention: most steps are the machine's own work and wait their turn.
        A step that answers something a person asked for says so here, and it
        goes first — Andrew, 2026-09-12: "it is fine if it spends the entire
        process if it is a user need".
        """
        return False

    def behind(self) -> bool:
        """Whether this step's own upkeep has fallen behind what the machine needs now.

        Intention (2026-11-22, measured: the knowledge graph's record was five segments ahead of its small form, so
        every process held 349,361 facts as plain rows - about 2 GB each - and took 9 minutes to open the store, while
        the step that folds them in waited 36 hours for its turn): a step whose work, left waiting, costs the whole
        machine says so here, from what it can see; it is given the next turn that is not training. Most steps cannot
        fall behind and say no.
        """
        return False

    def body(self) -> dict:
        """Intention: each step says here what it does."""
        raise NotImplementedError(f"{type(self).__name__} has no body")

    def progress(self, value) -> float | None:
        """How much this turn's answer (`value`) says was learned, 0 to 1, or None.

        Intention (2026-10-09, fix 6.1, check E4): a step whose answer has its
        own words for progress reads them here, so the turn book
        (warp2/work/side/progress.py) needs no list of every step's words.
        None means "use the common words" (progress, gain, a score's rise).
        """
        return None

    def level(self, value) -> float | None:
        """How good the learner is now by this turn's answer (`value`), 0 to 1, or None.

        Intention (2026-10-09, fix 6.1): a step whose answer reports a level
        (a held-back accuracy) says where it is here; the turn book counts
        how much it rose since the last turn as progress. None means "use the
        answer's own `score`, if it has one".
        """
        return None

    def child(self):
        """A callable to run this step's body in a child process, or None to run it here.

        Intention (2026-10-08, Andrew: "go on with 3"): most steps run in the
        runner; a step whose body is long and heavy (the asked picture) hands
        back a body made of plain paths, and the turn runs it in a child so the
        runner keeps beating.
        """
        return None

    def before_child(self) -> None:
        """Intention: what the runner lets go of before the child starts; nothing by default."""
        return None

    def after_child(self, value) -> None:
        """Intention: what the runner takes back from the child's result; nothing by default."""
        return None


def where_it_broke(exc: BaseException, root) -> dict:
    """The deepest frame of this error that is in the tree's own code.

    Intention: the deepest one, because the top frames are only the step
    calling down. Frames outside the tree (torch, the standard library) and
    in tests are skipped: those are not files the machine should rewrite.
    Empty when nothing in the tree is on the stack.
    """
    try:
        base = Path(root).resolve()
        frames = traceback.extract_tb(exc.__traceback__)
    except Exception:
        return {}
    found = {}
    for frame in frames:
        try:
            rel = Path(frame.filename).resolve().relative_to(base)
        except (ValueError, OSError):
            continue
        if rel.suffix != ".py" or "tests" in rel.parts:
            continue
        found = {"path": rel.as_posix(), "line": int(frame.lineno or 0),
                 "function": str(frame.name or "")}
    return found
