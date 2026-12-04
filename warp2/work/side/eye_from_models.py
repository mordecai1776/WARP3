# WARP3/warp2/work/side/eye_from_models.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_from_models.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/train/outputs_rows.py (OutputsRows - every answer every model
#              gave, with how it was graded); warp2/work/side/happenings.py (Happenings - the warp's own journal
#              as lessons, BUILD_LOG 2598); warp2/record/kept_file.py; warp2/work/side/media_lessons.py
#              (turn_seconds); warp2/work/side/asked_child.py (put_down_picture_work);
#              projects/behemoth_eye/eye/made_of/spread.py (windows, spread);
#              projects/behemoth_eye/eye/{warp_eye,turn_clock}.py and pairs/fronts.py - in the child only.
#  Description:
#    EVERYTHING A MODEL DOES TEACHES THE EYE THAT TASK. The nanny models (the fleet) are asked through one door
#    (Fleet.ask) and every answer they give is already kept with its prompt, the kind of work it was for, and -
#    when something judged it - whether it passed (warp2/train/outputs.py). Until now that record trained only the
#    nanny models themselves. This step gives it to the Eye, a few answers a turn, evenly across the kinds of work:
#      * THE EYE'S PART FOR THE KIND ("models: <kind>") IS ASKED FIRST, before it is taught: was this answer
#        right? What it says is set against what the judges said - the share it gets right is the measure of how
#        near it is to doing the judging the models do now;
#      * THEN IT IS TAUGHT the answer with its grade - passes and fails both ("the fails can be just as
#        important as the pass");
#      * and for an answer that passed, the Eye is taught TO SAY how it opens after the prompt, so the part learns
#        to do the work as well as to judge it.
#    Everything goes through the Eye's door as text, which the door dehydrates (BUILD_LOG 2581): no array, no
#    plain word. A prompt can be tens of thousands of characters, more than one look holds, so a lesson is the
#    text in windows spread evenly over it (the one rule of made_of/spread.py) and an answer to "was it right" is
#    the windows' answers added.
#    Which answers have been taught is kept (state/training/eye_from_models.json), so each is taught once and a
#    turn takes up where the last stopped.
#    AND EVERYTHING ELSE THE WARP DOES (BUILD_LOG 2598; happenings.py): the warp's own journal is read forward a
#    block a turn, and each act that has its outcome - the tag that says where it stands - is a lesson the same
#    way, for the part "models: did: <verb>".
#    WHAT IT DOES NOT DO YET, said so it is not mistaken for done: the Eye is not yet put in a model's place for
#    any kind of work - the share it gets right is measured and kept so that can be decided on evidence; and it
#    is taught to say only how an answer opens, not the whole of a long answer.
#  User intention (Andrew, 2026-12-03 20:49): "Everything that is done by a model should train the eye on that
#    task. EVERYTHING. It should use the nanny models to get the data for training and then train the eye parts
#    to replace it." (21:03): "Everything that happens in the warp should become training data after it has the
#    tags to let the model being trained know where it stands". (2026-09-25): "Everything every model does should be kept as training the fails can be just
#    as important as the pass."
# ============================================================================
"""The warp's step that teaches the Eye every kind of work the models do, from the record of their answers."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step

KEPT = "eye_from_models.json"
CLASSES = ["failed", "passed"]
# Intention (BUILD_LOG 2598): where lessons come from - the record of the models' graded answers, and the warp's
# own journal of everything it does (warp2/work/side/happenings.py).
SOURCES = ("outputs", "journal")


def part_of(kind: str) -> str:
    """Intention: the Eye's part for one kind of work the models do."""
    return f"models: {kind}"


def windows_of(text: str) -> list:
    """Intention: a text as the windows a lesson is made of - its words cut into as many windows as a window is
    long, and of those the whole root, spread evenly over the text (made_of/spread.py). A short text is itself."""
    import math
    from projects.behemoth_eye.eye.made_of.spread import spread, windows
    words = str(text).split()
    if math.isqrt(len(words)) < 2:   # fault: ok a window of one word says nothing of order - under four words the text is its own window
        return [str(text)]
    return [" ".join(window) for window in spread(windows(words))]


def lesson_of(example: dict) -> list:
    """Intention: what was asked and what was answered, as one text in windows."""
    return windows_of(f"{example.get('instruction', '')}\n\n{example.get('response', '')}")


def in_turn(examples: list, taught: set) -> list:
    """Intention: the answers not yet taught, one kind of work after another in turn, so no kind waits behind the
    kind the models do most."""
    by_kind: dict = {}
    for example in examples:
        if example.get("source") in SOURCES and example.get("output") not in taught:
            by_kind.setdefault(str(example.get("kind") or "answer"), []).append(example)
    out = []
    while any(by_kind.values()):
        for kind in sorted(by_kind):
            if by_kind[kind]:
                out.append(by_kind[kind].pop(0))
    return out


class Progress:
    """Intention: which answers have been taught, and for each kind of work how many and how often the Eye was right
    before it was taught."""

    def __init__(self, state) -> None:
        """Intention: read from the kept file; fresh when there is none."""
        from warp2.record.kept_file import read_kept
        self.path = Path(state) / "training" / KEPT
        self.said = read_kept(self.path, lambda: {"taught": [], "kinds": {}})

    def taught(self) -> set:
        """Intention: the ids of the answers already taught."""
        return set(self.said.get("taught") or [])

    def note(self, example: dict, eye_was_right) -> None:
        """Intention: one answer taught - its id kept, its kind's count moved on, and whether the Eye had it right
        before the lesson (None when the part did not exist yet to be asked)."""
        self.said.setdefault("taught", []).append(example["output"])
        kind = self.said.setdefault("kinds", {}).setdefault(str(example.get("kind") or "answer"),
                                                             {"taught": 0, "asked": 0, "right": 0})
        kind["taught"] += 1
        if eye_was_right is not None:
            kind["asked"] += 1
            kind["right"] += int(bool(eye_was_right))

    def keep(self) -> None:
        """Intention: written whole."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, self.said)


def _added(rows: list) -> dict:
    """Intention: the answers to a lesson's windows added into one - each class's share summed."""
    total: dict = {}
    for shares in rows:
        for name, share in (shares or {}).items():
            total[name] = total.get(name, 0.0) + float(share)
    return total


def teach_one(book, example: dict):
    """Intention: one answer - the Eye asked first whether it was right (when it has the part), then taught the
    answer with its grade, then taught to say how a passed answer opens; whether the Eye had it right before."""
    from projects.behemoth_eye.pairs.fronts import VECTOR
    part = part_of(str(example.get("kind") or "answer"))
    label = "passed" if example.get("passed") else "failed"
    given = lesson_of(example)
    was_right = None
    if part in book.warp.parts:
        shares = _added(book.read(part, given, measure=True))
        was_right = (max(shares, key=shares.get) == label) if shares else None
    book.learn(part, given, [label] * len(given), CLASSES, VECTOR, everything=False)
    if example.get("passed") and str(example.get("response") or "").strip():
        from projects.behemoth_eye.eye.heads.web import TOKEN, WEB
        opening = windows_of(example["response"])[0]
        asked = book.warp.piece(windows_of(example.get("instruction", ""))[0], WEB)   # the prompt, through the door
        book.warp.learn_to_say(asked, TOKEN.findall(opening), ())
    return was_right


def one_turn(state, seconds: float, book=None, examples=None) -> dict:
    """Intention: one turn - the next answers taught while the turn has time for one more (always one), the Eye
    saved, and what was done said. A plain function of plain values, so the child, the runner and a test share it."""
    import time
    progress = Progress(state)
    happened = None
    if examples is None:
        from warp2.train.outputs_rows import OutputsRows
        from warp2.work.side.happenings import Happenings
        # Intention (BUILD_LOG 2598; Andrew 2026-12-03 21:03: "Everything that happens in the warp should become
        # training data after it has the tags to let the model being trained know where it stands"): beside the
        # models' graded answers, the next block of the warp's own journal - each act that has its outcome. The
        # block is twice what the last turn taught (one more than nothing the first time), so the reading keeps
        # pace with the teaching and is not a number set here.
        happened = Happenings(state)
        examples = OutputsRows(state).examples() + happened.block(2 * int(progress.said.get("last_taught", 0)) + 1)
    waiting = in_turn(examples, progress.taught())
    if not waiting:
        return {"taught": 0, "nothing_waiting": True, "graded_answers": len(examples)}
    if book is None:
        from projects.behemoth_eye.eye.warp_eye import EyeBook
        book = EyeBook(Path(state))
    began, done, each = time.monotonic(), [], 0.0
    for example in waiting:
        left = float(seconds) - (time.monotonic() - began) if seconds and float(seconds) > 0 else None
        if done and left is not None and left < each:
            break
        started = time.monotonic()
        was_right = teach_one(book, example)
        each = max(each, time.monotonic() - started)
        progress.note(example, was_right)
        done.append({"kind": str(example.get("kind") or "answer"), "model": example.get("model"),
                     "passed": bool(example.get("passed")), "eye_was_right_before": was_right})
    book.warp.save(force=True)
    progress.said["last_taught"] = len(done)
    # Intention: the journal's block is passed by only when every lesson in it has been taught - else it is read
    # again next turn, and the lessons already taught are known by their ids.
    taught_now = progress.taught()
    if happened is not None and all(one["output"] in taught_now for one in examples if one.get("source") == "journal"):
        happened.passed_by()
    progress.keep()
    kinds = progress.said.get("kinds", {})
    asked = sum(kind["asked"] for kind in kinds.values())
    right = sum(kind["right"] for kind in kinds.values())
    return {"taught": len(done), "answers": done, "still_waiting": len(waiting) - len(done),
            "kinds": kinds, "right_before": (right / asked) if asked else None,
            "seconds_an_answer": round(each, 1)}


class EyeFromModelsInChild:
    """Intention: one turn as a callable of plain values, so it crosses into a child process."""

    def __init__(self, state, seconds: float) -> None:
        """Intention: the warp's state folder and the turn's seconds."""
        self.state, self.seconds = str(state), float(seconds)

    def __call__(self) -> dict:
        """Intention: the turn in the child, inside the Eye's own clock."""
        from projects.behemoth_eye.eye.turn_clock import turn
        with turn(max(self.seconds, 1e-6)):
            said = one_turn(Path(self.state), self.seconds)
        return {**said, "in_child": True}


class EyeFromModelsStep(Step):
    """Intention: teach the Eye every kind of work the models do, a few of their answers a turn."""

    verb = "teach_eye_what_models_did"
    sizes_itself = True
    target = "component:eye"
    produced = ("state:models",)
    learning = True

    def progress(self, value) -> float | None:
        """Intention: how often the Eye already had the judges' answer before it was taught - the nearer one, the
        nearer it is to doing the work itself. None until it has been asked."""
        if isinstance(value, dict) and isinstance(value.get("right_before"), (int, float)):
            return float(value["right_before"])
        return None

    def body(self) -> dict:
        """Intention: the turn run here - a stand-in with no state, or a test."""
        return one_turn(Path(self.shared.state), self._seconds())

    def child(self):
        """Intention: the turn in a child, so the Eye it opens and its memory end with it; none for a stand-in."""
        if getattr(self.shared, "state", None) is None:
            return None
        return EyeFromModelsInChild(self.shared.state, self._seconds())

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest and has the room."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)

    def _seconds(self) -> float:
        """Intention: the turn's time - the trainers' own share, as the Eye's other lessons get."""
        from warp2.work.side.media_lessons import turn_seconds
        return turn_seconds(self)
