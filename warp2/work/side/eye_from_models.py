# WARP3/warp2/work/side/eye_from_models.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_from_models.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py.
#  Receipt scope (BUILD_LOG 2722): right_before is cumulative history; current_before_known/current_before_total
#    and current_right_before describe only this turn's answers. Missing readings are never backfilled.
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
#        important as the pass") - as a whole look by the Eye with the grade on it, so the grade is a concept and
#        the Eye makes its own hidden concepts under it (BUILD_LOG 2697, eye/lesson_look.py; no flat part);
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


def links_of(example: dict) -> list:
    """Intention (BUILD_LOG 2604; Andrew 2026-12-03 23:01: "do not leave things like that"): THE WHOLE OF A PASSED
    ANSWER, AS LINKS TO SAY IN ORDER. Its words are cut into windows (made_of/spread.py `windows`: as many as a
    window is long), every word in one of them; each link is (what it is said after, its words) - the first after
    what was asked, each one after that after what was asked and the window before it. Until now only how an
    answer opens was taught. A failed answer, or one with no words, has no links: it is never taught to be said."""
    if not example.get("passed"):
        return []
    from projects.behemoth_eye.eye.heads.web import TOKEN
    from projects.behemoth_eye.eye.made_of.spread import windows
    asked = windows_of(example.get("instruction", ""))[0]
    links, before = [], ""
    for words in windows(TOKEN.findall(str(example.get("response") or ""))):
        links.append((f"{asked}\n{before}" if before else asked, list(words)))
        before = " ".join(words)
    return links


def say_on(book, links: list, start: int, go_on) -> int:
    """Intention: the links of one answer taught to be said from `start`, while the turn may go on; how far it
    got. The first link asked for is always taught, so a turn with little time still moves the answer on."""
    from projects.behemoth_eye.eye.heads.web import WEB
    at = int(start)
    while at < len(links) and (at == int(start) or go_on()):
        after, words = links[at]
        book.warp.learn_to_say(book.warp.piece(after, WEB), words, ())   # the prompt, through the door
        at += 1
    return at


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

    def saying(self) -> dict:
        """Intention: the answers the Eye is part way through being taught to say, each with how many links are
        done."""
        return dict(self.said.get("saying") or {})

    def saying_at(self, output: str, reached: int, of: int) -> None:
        """Intention: where the saying of one answer stands - kept while links are left, let go when all are done."""
        held = self.said.setdefault("saying", {})
        if int(reached) < int(of):
            held[str(output)] = int(reached)
        else:
            held.pop(str(output), None)

    def keep(self) -> None:
        """Intention: written whole."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, self.said)


def standing_of(kind_record: dict) -> dict:
    """Intention (Andrew 2026-12-03 20:49: "train the eye parts to replace it"; BUILD_LOG 2846 & 2847):
    anytime-valid evidence-gated graduation for one kind of work. Because standing is checked on every turn
    (sequential peeking), a fixed-horizon 1-SE margin inflates false-positive graduations. We scale the
    Laplace-smoothed standard error by the Law-of-the-Iterated-Logarithm factor sqrt(1 + ln(1 + ln(n)))
    (Howard et al. 2021, time-uniform confidence sequences), requiring asked >= 2 and lower_bound > 1 / len(CLASSES)
    with zero arbitrary sample caps."""
    import math
    asked = int(kind_record.get("asked") or 0)
    right = int(kind_record.get("right") or 0)
    chance = 1.0 / len(CLASSES)
    if asked < 2:   # fault: ok a single trial has no variance to compare against guessing
        return {"asked": asked, "right": right, "rate": (right / asked) if asked else None,
                "lower_bound": None, "chance": chance, "graduated": False}
    n_eff = asked + len(CLASSES)
    smoothed = (right + 1.0) / n_eff
    se = math.sqrt(smoothed * (1.0 - smoothed) / n_eff)
    lil = math.sqrt(1.0 + math.log(1.0 + math.log(float(asked))))
    lower = smoothed - se * lil
    return {"asked": asked, "right": right, "rate": round(right / asked, 4),
            "lower_bound": round(lower, 4), "chance": chance, "graduated": lower > chance}


def graduated_kinds(kinds: dict) -> dict:
    """Intention: every kind whose Eye part has statistically beaten guessing on held-out pre-lesson checks."""
    out = {}
    for kind, record in sorted((kinds or {}).items()):
        if not isinstance(record, dict):
            continue
        standing = standing_of(record)
        if standing["graduated"]:
            out[str(kind)] = standing
    return out


def can_eye_judge(state, kind: str) -> bool:
    """Intention: whether the Eye part for `kind` has graduated on measured evidence in `eye_from_models.json`."""
    kinds = Progress(state).said.get("kinds") or {}
    record = kinds.get(str(kind))
    return bool(isinstance(record, dict) and standing_of(record)["graduated"])


def eye_generation(state) -> str:
    """Intention (BUILD_LOG 2602; Codex 771 via Muse 3056): which Eye was taught - the stamp of the last time the
    Eye was started again from nothing (state/control/eye_reset.done.jsonl), or "first" when it never was."""
    import json
    path = Path(state) / "control" / "eye_reset.done.jsonl"
    try:
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return str(json.loads(lines[-1]).get("when") or "first") if lines else "first"
    except (OSError, ValueError):  # fault: ok no record of a reset - the Eye is the first one
        return "first"


def teach_one(book, example: dict):
    """Intention: one answer - the Eye asked first, by a quiet look, whether it was right (each grade's share is how
    strongly its concept fired; nothing fired is no answer), then the answer looked at by the whole Eye with its
    grade on it, so the grade is a concept and the Eye's own hidden concepts are made under it (BUILD_LOG 2697;
    Andrew 2026-12-05: "The eye works of of fucking concepts not god dam classes"); whether the Eye had it right
    before. Saying the answer is `say_on`, link by link."""
    part = part_of(str(example.get("kind") or "answer"))
    label = "passed" if example.get("passed") else "failed"
    given = lesson_of(example)
    shares = book.answer(part, given, CLASSES)
    was_right = (max(shares, key=shares.get) == label) if shares else None
    book.look(part, given, label, CLASSES)
    return was_right


def _as_is(example: dict) -> dict:
    """Intention: an example given whole (a test's, or a journal lesson) is used as it is."""
    return example


def one_turn(state, seconds: float, book=None, examples=None) -> dict:
    """Intention: one turn - the next answers taught while the turn has time for one more (always one), the Eye
    saved, and what was done said. A plain function of plain values, so the child, the runner and a test share it."""
    import time
    progress = Progress(state)
    happened = None
    whole = _as_is
    if examples is None:
        from warp2.train.outputs_rows import OutputsRows
        from warp2.work.side.happenings import Happenings
        # Intention (BUILD_LOG 2598; Andrew 2026-12-03 21:03: "Everything that happens in the warp should become
        # training data after it has the tags to let the model being trained know where it stands"): beside the
        # models' graded answers, the next block of the warp's own journal - each act that has its outcome. The
        # block is twice what the last turn taught (one more than nothing the first time), so the reading keeps
        # pace with the teaching and is not a number set here.
        happened = Happenings(state)
        # Intention (BUILD_LOG 2892): the graded answers come LIGHT - id, kind, passed - and only the ones this turn
        # teaches have their words read (`whole`, below). Reading all ~26,000 answers' words first made each step
        # 1,000-2,900 s for a 150 s turn.
        rows = OutputsRows(state)
        whole = rows.whole
        examples = rows.examples(light=True) + happened.block(2 * int(progress.said.get("last_taught", 0)) + 1)
    # Intention (BUILD_LOG 2604): AN ANSWER THE EYE IS PART WAY THROUGH SAYING GOES FIRST, from where it stopped,
    # before any new answer is taken - so a long answer is finished over as many turns as it needs.
    part_said = progress.saying()
    unfinished = [one for one in examples if one.get("output") in part_said]
    waiting = unfinished + in_turn(examples, progress.taught())
    if not waiting:
        return {"taught": 0, "nothing_waiting": True, "graded_answers": len(examples)}
    if book is None:
        from projects.behemoth_eye.eye.warp_eye import EyeBook
        book = EyeBook(Path(state))
    began, done, each, links_said, a_link = time.monotonic(), [], 0.0, 0, [0.0]

    def time_left():
        """Intention: the seconds this turn still has, or None when it was given no end."""
        return float(seconds) - (time.monotonic() - began) if seconds and float(seconds) > 0 else None

    def one_more_link() -> bool:
        """Intention: whether the turn has time for a link as long as the longest it has taught."""
        left = time_left()
        return left is None or left >= a_link[0]

    for example in waiting:
        left = time_left()
        if (done or links_said) and left is not None and left < each:
            break
        started = time.monotonic()
        example = whole(example)
        graded = example.get("output") not in progress.taught()
        was_right = teach_one(book, example) if graded else None
        links = links_of(example)
        start = int(part_said.get(example.get("output"), 0))
        link_began = time.monotonic()
        reached = say_on(book, links, start, one_more_link) if start < len(links) else len(links)
        if reached > start:
            a_link[0] = max(a_link[0], (time.monotonic() - link_began) / (reached - start))
        links_said += reached - start
        progress.saying_at(example.get("output"), reached, len(links))
        if not graded:
            continue
        each = max(each, time.monotonic() - started)
        progress.note(example, was_right)
        # Intention (BUILD_LOG 2602; Codex 771 via Muse 3056): each lesson names what it was - its id, where it
        # came from and, for an act of the warp, the act's receipt - so what reached the Eye is evidence, not inference.
        done.append({"kind": str(example.get("kind") or "answer"), "model": example.get("model"),
                     "passed": bool(example.get("passed")), "eye_was_right_before": was_right,
                     "id": example.get("output"), "source": example.get("source"),
                     "receipt": example.get("receipt") or ""})
    # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:53: "all the funtions of mergeing and droping that it had
    # before"): after the looks, the Eye's own growth round in what is left of the turn - merges, drops, folds.
    from projects.behemoth_eye.eye.turn_clock import turn
    with turn(time_left()):
        grew = book.grow()
    book.warp.save(force=True)
    progress.said["last_taught"] = len(done)
    # Intention: the journal's block is passed by only when every lesson in it has been taught - else it is read
    # again next turn, and the lessons already taught are known by their ids.
    taught_now = progress.taught()
    if happened is not None and all(one["output"] in taught_now for one in examples if one.get("source") == "journal"):
        happened.passed_by()
    kinds = progress.said.get("kinds", {})
    graduated = graduated_kinds(kinds)
    progress.said["graduated"] = sorted(graduated)
    progress.keep()
    asked = sum(kind["asked"] for kind in kinds.values())
    right = sum(kind["right"] for kind in kinds.values())
    # Intention (BUILD_LOG 2722): history is not this batch's baseline. Unknown current readings stay unknown;
    # name both scopes without changing the existing historical measure used by the step's level/progress.
    current_before = [one["eye_was_right_before"] for one in done if one["eye_was_right_before"] is not None]
    return {"taught": len(done), "answers": done,
            "still_waiting": len(in_turn(examples, progress.taught())),
            "links_said": links_said, "answers_still_being_said": len(progress.saying()),
            "eye_generation": eye_generation(state),
            "kinds": kinds, "graduated": graduated, "right_before": (right / asked) if asked else None,
            "right_before_scope": "cumulative_history", "right_before_known": asked,
            "current_before_total": len(done), "current_before_known": len(current_before),
            "current_right_before": sum(current_before) / len(current_before) if current_before else None,
            "seconds_an_answer": round(each, 1), "grew": grew}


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

    def level(self, value) -> float | None:
        """Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "includes how things are doing"): how good it is now -
        the share it answered right (right_before); its need for training is worked out from it (need.py)."""
        from warp2.work.side.need import measured_share
        return measured_share(value, "right_before")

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
