# WARP3/warp2/room/side_step_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/side_step_jobs.py
#  Used by   : warp2/room/odd_jobs.py (JOBS), warp2/work/side/turns.py (_run: a step being done as an odd job is
#              not also given a turn), tests.
#  Uses      : warp2/room/odd_job.py (OddJob, room_folder), warp2/record/kept_file.py,
#              warp2/room/store_step_jobs.py (StoreStepBody: the steps that need the store, BUILD_LOG 2538),
#              warp2/work/side/{kg_own_layers,whole_papers}.py (their steps), warp2/work/side/eye_book_small.py
#              (EyeBookTurn: the tensor books kept compressed, 2026-12-03),
#              warp2/corpus/convert/rest.py (DehydrateRest), warp2/work/side/needs_tags.py (NeedsLook),
#              warp2/pieces_book/warp_turn.py (PiecesTurn), projects/behemoth_eye/eye/turn_clock.py (turn);
#              psutil; stdlib json, os, time, pathlib.
#  Description:
#    SIDE STEPS DONE AS ODD JOBS. Some side steps are whole in themselves - their work needs only the state
#    folder and already runs in a child (BODIES). Inside the runner they wait for a turn, and a step can wait
#    for days. Here each is an odd job: it has work when it has waited longer than the side steps wait on the
#    whole (the mean wait in the runner's own book of turns), and the runner is not doing it now. Its work is one
#    turn of the step's own body, inside a turn as long as the step usually takes (its measured mean). When it was
#    last done here is kept (state/room/side_step_turns.json), and while it runs it says so
#    (state/room/side_step.now.json), so the runner does not give the same step a turn at the same time.
#  User intention (Andrew, 2026-11-26 23:26): "do odd jobs that would be done other places"; 23:44: "then keep
#    building". (2026-11-20 02:47): "The warp should try to dehydrate everything and should apply tags to
#    everything continuesly". BUILD_LOG 2311.
#  (BUILD_LOG 2382; Andrew 2026-11-28 14:23: "We need to keep the warp files dehydrated") A SIDE STEP THAT SAID MORE
#    IS LEFT HAS WORK. Each turn done here keeps what the step's own answer said (state/room/side_step_said.json).
#    A step whose last answer said more is left (`more_left`) - or that has given no answer here yet - has work
#    when it is the one of these steps that has gone longest without a turn, so they take the spare memory in
#    turn until each says nothing is left. Before, a step had work only when it had waited longer than the mean
#    of every step in the runner's book (about ten hours), and with 41,822 files not dehydrated the spare memory
#    went to the jobs below it.
# ============================================================================
"""Side steps that are whole in themselves, given a turn in spare memory when they have waited too long."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.room.odd_job import OddJob, room_folder


def _dehydrate(state):
    """Intention: the body of dehydrate_what_is_not."""
    from warp2.corpus.convert.rest import DehydrateRest
    return DehydrateRest(str(state))


def _needs_tags(state):
    """Intention: the body of find_what_needs_tags."""
    from warp2.work.side.needs_tags import NeedsLook
    return NeedsLook(str(state))


def _pieces(state):
    """Intention: the body of keep_in_the_pieces_book."""
    from warp2.pieces_book.warp_turn import PiecesTurn
    return PiecesTurn(str(state))


def _own_notes(state):
    """Intention (BUILD_LOG 2538): the body of write_the_warps_own_notes, with a store of its own for the turn."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.kg_own_layers import KgOwnNotesStep
    return StoreStepBody(KgOwnNotesStep, state)


def _combine(state):
    """Intention (BUILD_LOG 2538): the body of combine_the_layers, with a store of its own for the turn."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.kg_own_layers import KgCombineStep
    return StoreStepBody(KgCombineStep, state)


def _checks(state):
    """Intention (BUILD_LOG 2603): the body of check_the_inference_web, with a store of its own for the turn. In
    the runner it had two turns in two days and checked nothing."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.kg_checks import KgChecksStep
    return StoreStepBody(KgChecksStep, state)


def _tag_repair(state):
    """Intention (BUILD_LOG 2613): the body of repair_the_tags - the deep tag repair of older things - with a store
    of its own for the turn."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.tag_repair import TagRepairStep
    return StoreStepBody(TagRepairStep, state)


def _eye_book(state):
    """Intention (Andrew, 2026-12-03 16:45: "IT NEEDS TO RUN IN A DEHYDRATED FOR"): the body of keep_eye_book_small -
    the Eye's book and the other tensor books kept compressed and their room given back, in spare memory. In the
    runner the step had 23 turns in ten days and the book the Eye runs from stood uncompressed."""
    from warp2.work.side.eye_book_small import EyeBookTurn
    return EyeBookTurn(str(state))


def _papers(state):
    """Intention (BUILD_LOG 2538): the body of keep_papers_whole, with a store of its own for the turn."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.whole_papers import WholePapersStep
    return StoreStepBody(WholePapersStep, state)


# Intention: the side steps whose body needs only the state folder, by the step's own name.
# Intention (BUILD_LOG 2538; Andrew, 2026-12-02 16:50: "then get started and do them all"): AND THE ONES THAT NEED
# ONLY THE STATE FOLDER AND THE STORE (warp2/room/store_step_jobs.py). Measured over 48 hours: the 32 side steps
# that are not training had 46 turns between them in the runner, and the warp's own notes and the combining had
# none; 1,289 fetched papers sat on the shelf.
BODIES = {"dehydrate_what_is_not": _dehydrate, "find_what_needs_tags": _needs_tags, "keep_in_the_pieces_book": _pieces,
          "write_the_warps_own_notes": _own_notes, "combine_the_layers": _combine, "keep_papers_whole": _papers,
          "keep_eye_book_small": _eye_book, "check_the_inference_web": _checks,
          "repair_the_tags": _tag_repair}
SAID = "side_step_said.json"


def more_left(verb: str, said) -> bool:
    """Intention (BUILD_LOG 2382): whether a step's own last answer says more is left for it to do - read from the
    words each step already hands back, so no count is set here. No answer yet is "not known": the step is given
    its turn to find out."""
    if not isinstance(said, dict):
        return True
    if verb == "dehydrate_what_is_not":
        return (said.get("walk_pass_ended") is False or bool(said.get("kinds_waiting"))
                or bool(said.get("text_files_not_looked_at")) or bool(said.get("facts_waiting")))
    if verb == "find_what_needs_tags":
        return said.get("finished") is False
    if verb == "keep_in_the_pieces_book":
        return bool(said.get("waiting"))
    # Intention (BUILD_LOG 2538): the layer turns say what is left themselves; the papers turn has more to write
    # while its last turn wrote some (an empty shelf writes none).
    if verb == "write_the_warps_own_notes":
        return bool(said.get("still_unread"))
    if verb == "combine_the_layers":
        return bool(said.get("groups_still_waiting"))
    if verb == "keep_papers_whole":
        return bool(said.get("wrote"))
    # Intention (BUILD_LOG 2603): the passes have more to read while their last turn left notes waiting.
    if verb == "check_the_inference_web":
        return bool(said.get("waiting"))
    # Intention (BUILD_LOG 2613): the deep tag repair has more to do while its round has things left.
    if verb == "repair_the_tags":
        return bool(said.get("left_in_round"))
    # Intention (2026-12-03): the Eye's book has more to do while its last turn made a tensor smaller, gave room
    # back, or holds more room than tensors (its pages over twice what it keeps).
    if verb == "keep_eye_book_small":
        return (bool(said.get("made_smaller")) or bool(said.get("room_given_back"))
                or int(said.get("room_after") or 0) > int(said.get("tensor_bytes") or 0))
    return False


def has_more(state, verb: str) -> bool:
    """Intention (BUILD_LOG 2603): whether a step has work left - by its own last answer here, or because a turn
    of the web said work is waiting for it (new notes wake the combining and the passes: kg_own_layers.py)."""
    said = read_kept(room_folder(state) / SAID, dict) or {}
    if more_left(verb, said.get(verb)):
        return True
    # Intention (BUILD_LOG 2864): the Eye's book is asked as it is NOW, not only by its last answer here.
    if verb == "keep_eye_book_small" and eye_book_behind(state):
        return True
    from warp2.work.side.kg_own_layers import ABOVE, waiting_said
    return verb in ABOVE and waiting_said(state, verb)


# Intention (BUILD_LOG 2864): the Eye's book's index, where it is under the state folder.
EYE_BOOK_INDEX = ("models", "eye", "pairs_small", "book", "index.sqlite3")
# Intention: the last answer read from that index, by (path, size, mtime) - asked again only when the index moved.
_BEHIND_SEEN: dict = {}


def eye_book_behind(state) -> bool:
    """Intention (BUILD_LOG 2864, measured 2026-12-10 19:00 UTC): WHETHER THE EYE'S BOOK HOLDS MORE ROOM THAN
    TENSORS, READ FROM ITS INDEX AS IT IS NOW - the same test as the step's own `behind` (eye_book_small.py).
    The odd job used to judge the book only by its last answer here (side_step_said.json). That answer was from
    2026-12-04, just after a compaction, with no room; so the job never had work again, while the book's room grew
    to 56.3 GB on 68 GB of pages (12.7 GB of tensors) and the disk filled: four Eye saves rolled back with
    "No space left on device" that afternoon. The index is opened read-only (no door, so no other door in this
    process is let go and no write lock is taken); a book that cannot be read is not called behind."""
    import sqlite3
    path = Path(state).joinpath(*EYE_BOOK_INDEX)
    try:
        seen = path.stat()
    except OSError:  # fault: ok - no book yet, so nothing to give back
        return False
    key = (str(path), seen.st_size, seen.st_mtime_ns)
    if key in _BEHIND_SEEN:
        return _BEHIND_SEEN[key]
    try:
        index = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=5.0)
        try:
            kept = int(index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor").fetchone()[0])
            room = int(index.execute("SELECT COALESCE(SUM(bytes), 0) FROM room").fetchone()[0])
        finally:
            index.close()
    except sqlite3.Error:  # fault: ok - a book that cannot be read now is not called behind; it is asked next look
        return False
    _BEHIND_SEEN.clear()
    _BEHIND_SEEN[key] = room > kept
    return _BEHIND_SEEN[key]


def _read_json(path: Path) -> dict:
    """Intention: only a missing scheduling file is fresh; unreadable state stops and stays intact."""
    return read_kept(path, dict)


def running_as_odd_job(state, verb: str) -> bool:
    """Intention: whether this side step is being done as an odd job right now (its process still there)."""
    now = _read_json(room_folder(state) / "side_step.now.json")
    if now.get("verb") != verb or not now.get("pid"):
        return False
    try:
        import psutil
        return psutil.pid_exists(int(now["pid"]))
    except Exception:  # fault: ok with no reading of the process list the runner takes its turn as before
        return False


# Intention (BUILD_LOG 2426; Andrew, 2026-11-29 15:19: "The warp should not be able to run low on RAM because of
# the moment to moment adaptation"): the side steps whose work SIZES ITSELF to the room free at each moment. A job
# that does needs no lump of memory spare before it may start - whatever is spare is enough for it, and it takes
# no more than that (OddJob.adapts, BUILD_LOG 2316). These two keep what they keep through the corpus, whose lift
# is bounded by the room system and asked again for every thing it takes in (warp2/corpus/convert/memory.py).
# Measured, and the reason this matters: dehydrate_what_is_not peaked at 5.4 GB on 2026-11-28 and 7.3 GB on
# 2026-11-29, so on a 16 GB machine shared with other programs it could never be started again - and the evidence
# take-out, which is below it on the list, waited with it. A job that adapts cannot be shut out that way.
SIZE_THEMSELVES = ("dehydrate_what_is_not", "find_what_needs_tags")


class SideStepJob(OddJob):
    """Intention: one side step as an odd job - it has work when it has waited longer than the side steps wait on
    the whole; its work is one turn of the step's own body."""

    def __init__(self, verb: str, clock=time.time) -> None:
        """Intention: the step's name is the job's name; the clock can be given by a test."""
        self.name, self.clock = verb, clock
        self.adapts = verb in SIZE_THEMSELVES

    def last(self, state) -> float:
        """Intention: when the step last had a turn - in the runner (its book of turns) or here."""
        book = _read_json(Path(state) / "work" / "side_turns.json").get(self.name)
        here = (read_kept(room_folder(state) / "side_step_turns.json", dict) or {}).get(self.name)
        return max(float(book) if isinstance(book, (int, float)) else 0.0, float(here or 0.0))

    def waits(self, state) -> bool:
        """Intention: behind the others - it has waited longer than the mean wait of every step in the runner's
        book - and the runner is not doing it now."""
        book = _read_json(Path(state) / "work" / "side_turns.json")
        waits = [self.clock() - float(v) for k, v in book.items() if isinstance(v, (int, float)) and not str(k).startswith("phase:")]
        if _read_json(Path(state) / "lanes" / "continuous.now.json").get("doing") == self.name:
            return False
        if waits and self.clock() - self.last(state) > sum(waits) / len(waits):
            return True
        return self.next_with_more_left(state)

    def next_with_more_left(self, state) -> bool:
        """Intention (BUILD_LOG 2382): this step's last answer said more is left (or it has given none here yet), and
        of the side steps done as odd jobs it is the one that has gone longest without a turn - so the steps with
        work left take the spare memory in turn, and one that says nothing is left stands aside."""
        if not has_more(state, self.name):
            return False
        mine = self.last(state)
        # Intention (BUILD_LOG 2546, measured 2026-12-03 02:14 UTC): THE LONGEST WAITING OF THE ONES WITH MORE LEFT.
        # This used to ask whether it had gone longest of ALL these steps. keep_in_the_pieces_book had gone
        # longest (725 min) and said nothing was left, so it stood aside - and dehydrate_what_is_not and
        # find_what_needs_tags (724 min, more left) were never the longest, so none of the six had work and no
        # side step had been done in spare memory for twelve hours. A step with nothing left is not in the line.
        return all(mine <= SideStepJob(verb, self.clock).last(state) for verb in BODIES
                   if verb != self.name and has_more(state, verb))

    def usual(self, state) -> float | None:
        """Intention: how long the step usually takes (its measured mean), or None when it was never measured."""
        book = _read_json(Path(state) / "deadlines.json")
        row = book.get(self.name) or {}
        if isinstance(row.get("mean"), (int, float)):
            return float(row["mean"])
        # Intention (BUILD_LOG 2538): A STEP NEVER MEASURED TAKES THE MIDDLE TURN OF THE ONES THAT WERE. With no end
        # to its turn, a step that works "while the turn has time" (the warp's own notes: 14,776 sources) would run
        # until everything was done. The middle of the measured means is a turn the machine itself has shown to be
        # usual; the step's own mean replaces it after its first turn in the runner.
        means = sorted(float(one["mean"]) for one in book.values()
                       if isinstance(one, dict) and isinstance(one.get("mean"), (int, float)))
        return means[len(means) // 2] if means else None

    def work(self, state, stop, say) -> None:
        """Intention: one turn of the step's own body, inside a turn as long as the step usually takes; that it
        runs is said while it does, and when it was done is kept. BUILD_LOG 2568: bodies declaring accepts_stop
        receive the scheduler callback; other ordinary bodies retain their no-argument call."""
        home = room_folder(state)
        write_kept(home / "side_step.now.json", {"verb": self.name, "pid": os.getpid(), "since": self.clock()})
        try:
            body, usual = BODIES[self.name](state), self.usual(state)
            if getattr(body, "keeps_its_own_turn", False):
                # Intention (BUILD_LOG 2543): a store step counts its turn from its first write, and ends at the
                # keeper's stop (warp2/room/store_step_jobs.py WarmTurn); it is handed both.
                value = body(usual, stop)
            elif usual is None:
                value = body(stop=stop) if getattr(body, "accepts_stop", False) else body()
            else:
                from projects.behemoth_eye.eye.turn_clock import turn
                with turn(usual):
                    value = body(stop=stop) if getattr(body, "accepts_stop", False) else body()
            say(f"{self.name}: {json.dumps(value, default=str)}")
            # Intention (BUILD_LOG 2382): what the step said, kept - whether it has work next time is read from it.
            said = read_kept(home / SAID, dict) or {}
            said[self.name] = value if isinstance(value, dict) else {}
            write_kept(home / SAID, json.loads(json.dumps(said, default=str)))
        finally:
            done = read_kept(home / "side_step_turns.json", dict) or {}
            done[self.name] = self.clock()
            write_kept(home / "side_step_turns.json", done)
            write_kept(home / "side_step.now.json", {})


# Intention: every side step that can be done as an odd job.
SIDE_STEP_JOBS = tuple(SideStepJob(verb) for verb in BODIES)
