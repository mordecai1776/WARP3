# WARP3/warp2/work/side/dehydrated_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/dehydrated_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/tags/structure/lessons.py (what is taught, and where it got
#              to); warp2/tags/structure/web_tags.py (the record's dehydrated form as a stream of parts);
#              warp2/tags/structure/made_of.py (Either - which form is smaller - and Made); warp2/work/side/media_lessons.py (turn_seconds);
#              warp2/work/side/asked_child.py (put_down_picture_work); warp2/room/mine.py (my_room, _held_by_me);
#              projects/behemoth_eye/eye/{warp_eye,turn_clock,sides_read_once}.py - in the child only.
#  Description:
#    THE WARP'S OWN STEP THAT TEACHES THE EYE THE DEHYDRATED FORM. One segment of the record a turn: its web
#    tags read BOTH WAYS - whole, and broken into the smaller things they are built from - and the lessons made
#    on whichever came out smaller, every part of it a lesson whose right answer (which of the dehydration's ways
#    said it most cheaply) cost nothing to make (warp2/tags/structure/lessons.py).
#    MEASURED ON THE LIVE RECORD, 2026-12-01, segment tags-0001, 97,105 tags: WHOLE WINS on web tags - 388,786
#    bits whole against 509,178 as its parts, 1.31 times worse apart, 5.38 parts a tag. Said whole the ways come
#    to 4.004 bits a tag where the record spends a flat index into 785,924 (19.58 bits), so the gain is real and
#    it is in the WAYS, not in the splitting. The splitting is kept because it wins on other streams and because
#    nothing here decides which without reading both.
#    WHY IT EARNS ITS TURN: once the Eye can call the way before the fact, it IS one more way in the mixture, and
#    a way that earns no weight costs the record nothing. So this step can only make the record smaller.
#    It runs in a child process, so the book it reads and the memory it takes end with the turn - the book is the
#    biggest thing the warp ever holds and it must not stay held. Its turn is one of the trainers' share, like
#    the Eye's other lessons, and being a learning step its share follows how much the part is still getting
#    better (`progress`), so when it stops learning it quietly stops being given time.
#    ROUND AND ROUND: when every segment has been read it starts again at the oldest. The lessons are not the
#    same the second time, because the Eye is not the same; and when it truly has nothing left to learn from them
#    `progress` says so and the share falls away on its own. Nothing here decides that with a number.
#    TAUGHT IN CHUNKS THAT FIT THE TURN (BUILD_LOG 2567): a lesson's cost is measured on the turn's first lesson
#    and every next chunk is what the time and room left hold, so a turn never again holds a whole segment's
#    pieces at once (seen 2026-12-03: 63 minutes and 17.7 GB on a turn of 436 s).
#    THE TURN SAYS HOW OFTEN A PIECE WAS BUILT (BUILD_LOG 2725): `read_once` in the receipt - for whole sides, made
#    rows and first reads, how many were built, handed out again, not kept and let go during the turn
#    (projects/behemoth_eye/eye/sides_read_once.py's tally), so a lesson's seconds can be read beside its builds.
#  User intention (Andrew, 2026-12-01 04:37): "Then lets get it in there and working and have the eye training on
#    the dehydrated form." His standing directive since 2026-11 was the same - train on the dehydrated tags of
#    all past work. BUILD_LOG 2483.
# ============================================================================
"""The warp's step that teaches the Eye which way the dehydration will trust, one segment a turn."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


def one_turn(state, seconds: float, most: int, warp=None) -> dict:
    """Intention: one turn of the dehydrated lessons, whole - the next segment read, its parts made into lessons,
    and the lessons taught. It is a plain function of plain values so the same body serves the child and the
    runner, and so a test can call it with a stand-in Eye.

    The ways rebuild themselves from the segment being read: nothing of them is written, which is the whole of
    why a turn is cheap and why where it got to is one small number.
    """
    from warp2.tags.structure import lessons, web_tags
    from warp2.tags.structure.made_of import Made
    lane = web_tags.lane_of(state)
    done = lane.record()
    names = web_tags.segment_names(done)
    if not names:
        return {"taught": 0, "nothing_waiting": True, "why": "the record has no segment yet"}
    at = lessons.where_it_got_to(state)
    read_so_far = int(at.get("segments_read", 0))
    name = names[read_so_far % len(names)]
    book = lane.book(done)
    tags = web_tags.tags_in(lane, book, done, name)
    # Intention: WHICH FORM THE EYE IS TAUGHT ON IS MEASURED, NEVER ASSUMED. The segment is read both ways first
    # - whole, and as the parts each tag is built from - and the lessons are then made on whichever came out
    # smaller. Measured on the live record 2026-12-01, segment tags-0001: whole 388,786 bits against 509,178 as
    # its parts, so on web tags the whole tag wins and the Eye is taught there. Teaching it on the losing form
    # would be teaching it about a representation the record does not use.
    made_of, how = better_form(book, tags)
    made = Made(made_of)
    rows = lessons.rows_of(made, tags)
    picked = spread(rows, most)
    if warp is None:
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        warp = WarpEye.for_state(Path(state))
    said = teach_while_the_turn_lasts(warp, evenly_first(picked), seconds)
    lessons.keep_where_it_got_to(state, {"segments_read": read_so_far + 1, "segments": len(names),
                                         "last_segment": str(name), "round": read_so_far // len(names) + 1})
    said.update({"segment": str(name), "of_segments": len(names), "round": read_so_far // len(names) + 1,
                 "lessons_in_the_segment": len(rows), "parts": made.parts, "tags": made.things,
                 "taught_on": how["better"], "parts_bits": how["parts_bits"], "whole_bits": how["whole_bits"],
                 "which_way_is_carrying_it": made.says()["leading"]})
    return said


def evenly_first(items: list) -> list:
    """Intention: the lessons in an order whose EVERY beginning is spread evenly across the segment.

    A turn may end before all its lessons are taught (teach_while_the_turn_lasts). Taught in the segment's own
    order, a cut-short turn would have taught only the segment's start - the ways' cold start that `spread`
    exists to avoid. Ordered by halving (first, middle, quarters, eighths ...), whatever part of the list a turn
    reaches is itself an even spread of the segment.
    """
    count = len(items)
    if count < 3:
        return list(items)
    width = max(1, (count - 1).bit_length())

    def halving(at: int) -> int:
        """Intention: `at` with its bits read backwards - its place in the order a halving visits the list."""
        return int(format(at, f"0{width}b")[::-1], 2)
    return [items[at] for at in sorted(range(count), key=halving)]


class TaughtSoFar:
    """Intention: what one turn has taught, chunk by chunk, and what a lesson has cost in time and in memory.

    Measured 2026-12-03 (late dump late_learn_the_dehydrated_form_1796316778.txt): the turn was handed every
    lesson of segment's spread at once - `most` counted a kilobyte a lesson, so the whole segment - and spent 60+
    minutes making pieces and reading their rows inside the Eye's train_set, which checks its clock only once
    training begins. It held 17.7 GB and was cut by a restart. The cost of a lesson is MEASURED here instead,
    on the turn's own first lesson, and every next chunk is as many lessons as the time and the room left hold.
    """

    def __init__(self) -> None:
        """Intention: nothing taught yet; no cost known yet."""
        self.taught, self.chunks, self.seconds, self.grew = 0, 0, 0.0, 0
        self.first, self.last = None, None

    def add(self, said: dict, lessons_in: int, seconds: float, grew) -> None:
        """Intention: one chunk taught - its readings kept (the first chunk's before, the last chunk's after) and
        its cost added to what a lesson is measured to cost."""
        self.taught += int(said.get("taught", lessons_in) or 0)
        self.chunks += 1
        self.seconds += max(0.0, float(seconds))
        if grew is not None:
            self.grew += max(0, int(grew))
        self.first = self.first or said
        self.last = said

    def how_many_fit(self, seconds_left: float, room) -> int:
        """Intention: the next chunk - the lessons the turn's time left holds at the measured seconds a lesson,
        and, when the room is known and a lesson was seen to take memory, the lessons that room holds. The first
        chunk, when nothing is measured yet, is one lesson."""
        if not self.taught:
            return 1
        fit = int(seconds_left / max(self.seconds / self.taught, 1e-9))
        if room is not None and self.grew > 0:
            fit = min(fit, int(int(room) / max(self.grew / self.taught, 1)))
        return max(0, fit)

    def says(self, offered: int) -> dict:
        """Intention: the turn's account in the same words lessons.teach uses, plus how far through it got."""
        out = dict(self.last or {"taught": 0, "part": lessons_name()})
        out.update({"taught": self.taught, "offered": offered, "chunks": self.chunks,
                    "seconds_a_lesson": round(self.seconds / self.taught, 4) if self.taught else None,
                    "bytes_a_lesson": int(self.grew / self.taught) if self.taught else None,
                    "right_before": (self.first or {}).get("right_before"),
                    "right_after": (self.last or {}).get("right_after")})
        return out


def lessons_name() -> str:
    """Intention: the Eye's part these lessons teach, named where lessons.py names it."""
    from warp2.tags.structure import lessons
    return lessons.NAME


def teach_while_the_turn_lasts(warp, picked: list, seconds: float) -> dict:
    """Intention: the picked lessons taught in chunks, each chunk sized by what the last ones measured to cost,
    and no new chunk begun once the turn's time is gone. The first chunk is one lesson, so a turn always teaches
    something; nothing is capped by a number chosen here - more time and more room teach more in a turn.
    """
    import time
    from warp2.room.mine import _held_by_me, my_room
    from warp2.tags.structure import lessons
    from projects.behemoth_eye.eye.sides_read_once import ReadOnceTally, tally
    counted = tally()  # Intention (BUILD_LOG 2725): the process's builds before this turn, to say this turn's.
    began = time.monotonic()
    ends = began + float(seconds) if seconds and float(seconds) > 0 else None
    so_far, at = TaughtSoFar(), 0
    while at < len(picked):
        left = (ends - time.monotonic()) if ends is not None else float("inf")
        if left <= 0:
            break
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; the time alone sizes the chunk
            room = None
        size = len(picked) - at if ends is None else min(len(picked) - at, so_far.how_many_fit(left, room))
        if size <= 0:
            break
        held, started = _held_by_me(), time.monotonic()
        said = lessons.teach(warp, picked[at:at + size], seconds=max(left, 1e-6) if ends else 0.0, limit=1)
        after = _held_by_me()
        so_far.add(said, size, time.monotonic() - started, (after - held) if held is not None and after is not None else None)
        at += size
    said = so_far.says(len(picked))
    said["read_once"] = ReadOnceTally.since(counted, tally())
    return said


def whole_tags(tag) -> tuple:
    """Intention: a tag as ONE part of no kind of its own - the form the record itself uses, and the thing the
    split has to beat before the Eye is taught on it."""
    return ((None, tag),)


def better_form(book, tags) -> tuple:
    """Intention: WHICH FORM IS SMALLER ON THIS SEGMENT, READ AND NOT ASSUMED - and the `parts_of` for it.

    The segment is read both ways with the same arithmetic and the smaller wins; nothing is kept from the
    reading but the answer, so it costs only the time. Measured on the live record, segment tags-0001, 97,105
    real tags: 388,786 bits whole against 509,178 as its parts, so whole wins on web tags and the Eye is taught
    there. Teaching it on the losing form would be teaching it about a representation the record does not use.
    """
    from warp2.tags.structure import web_tags
    from warp2.tags.structure.made_of import Either
    either = Either(web_tags.parts_of(book))
    for tag in tags:
        either.read(tag)
    how = either.says()
    return (web_tags.parts_of(book) if how["better"] == "its parts" else whole_tags), how


def spread(rows: list, most: int) -> list:
    """Intention: at most `most` lessons taken EVENLY across the segment, not the first few.

    The first lessons of a segment are the ways' cold start, where every way is still guessing; taking only those
    would teach the Eye the cold start and nothing else. An even stride takes the whole segment's shape at
    whatever size the turn can hold.
    """
    if most <= 0 or len(rows) <= most:
        return list(rows)
    stride = len(rows) / float(most)
    return [rows[int(at * stride)] for at in range(most)]


class DehydratedLessonsInChild:
    """Intention: one turn of the dehydrated lessons as a callable of plain values, so it crosses into a child."""

    def __init__(self, state, seconds: float, most: int) -> None:
        """Intention: the warp's state - where the record and the Eye both live - the turn's seconds, and how
        many lessons one turn holds."""
        self.state, self.seconds, self.most = str(state), float(seconds), int(most)

    def __call__(self) -> dict:
        """Intention: the turn run in the child, inside the Eye's own clock so it cannot outstay its seconds."""
        from projects.behemoth_eye.eye.turn_clock import turn
        with turn(max(self.seconds, 1e-6)):
            said = one_turn(Path(self.state), self.seconds, self.most)
        return {**said, "in_child": True}


class DehydratedLessonsStep(Step):
    """Intention: teach the Eye the dehydrated form, one segment of the record a turn."""

    verb = "learn_the_dehydrated_form"
    # Intention: its seconds and how many lessons a turn holds come from `my_room()` at the moment the turn
    # starts, so it fits whatever room there is rather than a size chosen now.
    sizes_itself = True
    target = "component:eye"
    produced = ("state:models",)
    learning = True

    def level(self, value) -> float | None:
        """Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "includes how things are doing"): how good it is now -
        the share it answered right (right_after); its need for training is worked out from it (need.py)."""
        from warp2.work.side.need import measured_share
        return measured_share(value, "right_after")

    def progress(self, value) -> float | None:
        """Intention: how much the part got better on this turn's lessons - right after the teaching against
        right before it. Nothing taught, nothing learned: None, so the step keeps its old score."""
        if not isinstance(value, dict):
            return None
        before, after = value.get("right_before"), value.get("right_after")
        if isinstance(before, (int, float)) and isinstance(after, (int, float)):
            return max(0.0, float(after) - float(before))
        return None

    def body(self) -> dict:
        """Intention: the turn run here - a stand-in with no state, or a test."""
        return one_turn(Path(self.shared.state), self._seconds(), self._most())

    def child(self):
        """Intention: the turn in a child, so the book it reads and its memory end with it; none for a stand-in."""
        if getattr(self.shared, "state", None) is None:
            return None
        return DehydratedLessonsInChild(self.shared.state, self._seconds(), self._most())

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

    def _most(self) -> int:
        """Intention: how many lessons one turn holds - as many as the room this process may use allows, a lesson
        being one small formed tag. Nothing is set: with more room, more of the segment is taught in a turn."""
        from warp2.room.mine import my_room
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; a turn of one lesson still teaches
            return 1
        # Intention: a kilobyte of room for each lesson taught in one turn, measured against the piece the Eye
        # holds while it trains on it; never fewer than one, so a turn always teaches something.
        return max(1, room // 1024)
