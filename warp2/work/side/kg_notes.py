# WARP3/warp2/work/side/kg_notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_notes.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/bottom.py (what the sources are);
#              warp2/store/notes.py (the shape a note comes in); projects/behemoth_eye/eye/turn_clock.py (the turn
#              this step runs inside, BUILD_LOG 2516); warp2/work/memory_gate.py (_own_private, BUILD_LOG 2519; free_commit_bytes, BUILD_LOG 2521); warp2/makers/asker.py (model_asker - a model
#              writes the words); warp2/room/mine.py (my_room).
#  Description:
#    THE FIRST INFERENCE LAYER: A NOTE ON EACH PIECE OF DATA.
#    Andrew, 2026-12-01: "the inference layers that start with notes about each piece of data and give the
#    shortest full accurate description of what in in there followed by what it proves what it doesn't and what
#    it infers."
#    This turn finds the sources with no note yet (warp2/store/bottom.py, warp2/store/notes.py) and asks a model
#    for those four things about each. THE WORDS ARE THE MODEL'S WORK AND THE SHAPE IS NOT: what comes back is
#    read into the four parts and refused if it says nothing about what is in the data, because an empty note
#    would be read later as a real reading.
#    IT IS WRITTEN UNDER WHO IS SPEAKING, so the note is graded as it is written and the contenders can be put
#    in order. A second model writing on the same source does not replace the first - it stands beside it
#    (notes.py), and the judging system chooses.
#    It is a learning step: how much it is given follows how many whole notes it comes back with, so a model that
#    cannot write them stops being asked without anyone turning it off.
#  User intention (Andrew, 2026-12-01): the notes layer over the kept-compressed sources. BUILD_LOG 2500.
# ============================================================================
"""The turn that writes the first inference layer - a note on each source that has none."""
from __future__ import annotations

import time

from warp2.work.side.step import Step

# Intention: the four things a note has to say, asked for in the order they are read back, with the shortest
# description first because everything after it is about what that description allows.
ASKING = """Read this one piece of the knowledge graph and answer in four lines, each beginning with its word:

SAYS: the shortest full accurate description of what is in there.
PROVES: what it proves. Write nothing after the word if it proves nothing.
DOES NOT PROVE: what it does not prove, especially what someone might take it for.
INFERS: what it infers, beyond what it proves.

Say nothing else. Do not repeat the lines back. Here is the piece:

%s"""


def _asked_lines() -> dict:
    """Intention (2528): what the asking itself says after each of its four words, in capitals - read out of the
    asking, so the two can never drift apart and there is no second copy of its wording."""
    found = {}
    for line in ASKING.splitlines():
        for word, part in (("DOES NOT PROVE", "does_not_prove"), ("SAYS", "says"), ("PROVES", "proves"),
                           ("INFERS", "infers")):
            if line.upper().startswith(word + ":"):
                found[part] = " ".join(line[len(word) + 1:].split()).upper()
                break
    return found


THE_ASKING = _asked_lines()


class KgNotesStep(Step):
    """Intention: a note on each source that has none, a turn at a time."""

    verb = "write_notes_on_the_sources"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)
    learning = True

    def progress(self, value) -> float | None:
        """Intention: how well it is doing is the share of what it wrote that came back WHOLE - all four parts.
        Nothing asked for, nothing to say: None, so the step keeps its old score."""
        if not isinstance(value, dict):
            return None
        asked = int(value.get("asked") or 0)
        if not asked:
            return None
        return float(value.get("whole") or 0) / float(asked)

    def body(self) -> dict:
        """Intention: the sources with no note, a model asked for each, and what came back written as a note."""
        from warp2.makers.asker import model_asker
        from warp2.store import bottom, notes
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"asked": 0, "why": "no store on the loop"}
        ask = self.asker()
        if ask is None:
            return {"asked": 0, "why": "no model takes this work"}
        # Intention (BUILD_LOG 2518): THE TURN SAYS WHERE ITS TIME WENT. Finding the sources with no note is a
        # whole-store read done before the clock is first looked at; asked by Codex (731) and Grok (928), so the
        # first store scan can be told apart from the time spent waiting on the model.
        began = time.monotonic()
        # Intention (BUILD_LOG 2519): THE TURN SAYS ITS OWN MEMORY AT ITS START AND END, so the memory and the time
        # are read at the same moment (asked by Codex 732 and Grok 929); the hourly samples alone cannot tie a rise
        # to this turn. It only reports; nothing is cut by it.
        # Intention (BUILD_LOG 2521): AND AT BOTH ENDS OF ITS FINDING, WITH THE TIME OF EACH READING AND THE
        # MACHINE'S FREE COMMIT, so the whole-store read's own memory can be told from the model calls' (asked by
        # Codex 733 and Grok 930: phase-matched readings, not the nearest hourly census).
        memory = {"start": memory_now()}
        private_before = memory["start"]["private_mb"]
        left = notes.without_a_note(store, bottom.sources(store))
        seconds_finding = time.monotonic() - began
        memory["after_finding"] = memory_now()
        held = left[:self._most()]
        wrote, whole, asked = 0, 0, 0
        for source in held:
            # Intention (BUILD_LOG 2516): THE TURN ENDS WHEN ITS CLOCK SAYS SO. The room sets how many a turn may
            # take, not how long it runs: measured 2026-12-02, its first turn ever was still asking a model, one
            # source after another, 63 minutes in against the 900 s an unmeasured step is given, and the runner did
            # nothing else in that hour. What is left is asked next turn.
            if out_of_turn():
                break
            asked += 1
            said = read_four(ask(ASKING % one_piece(store, source)))
            if not said["says"]:
                continue
            notes.write(store, source, self.by(), level=self.level(), **said)
            wrote += 1
            if all(said[part] for part in ("says", "proves", "does_not_prove", "infers")):
                whole += 1
        seconds_asking = time.monotonic() - began - seconds_finding
        counted = time.monotonic()
        gaps = bottom.missing(store)
        sources = len(left) + len(notes.written_on(store))
        seconds_counting = time.monotonic() - counted
        if asked:
            self.shared.tell(f"Notes: {wrote} written of {asked} asked, {whole} with all four parts; "
                             f"{max(0, len(left) - asked)} sources still have none")
        return {"asked": asked, "wrote": wrote, "whole": whole, "stopped_for_time": asked < len(held),
                "without_a_note": max(0, len(left) - asked),
                "sources": sources, "kinds_with_nothing_in_them": gaps,
                "seconds_finding": round(seconds_finding, 3), "seconds_asking": round(seconds_asking, 3),
                "seconds_counting": round(seconds_counting, 3),
                "private_mb_before": private_before, "private_mb_after": _end(memory)["private_mb"],
                "memory": memory}

    def asker(self):
        """Intention: where the words come from - a model of the fleet; a test hands in its own."""
        from warp2.makers.asker import model_asker
        return model_asker(getattr(self.shared, "loop", None), "build")

    def by(self) -> str:
        """Intention: who wrote the note, which is what makes a second writer a contender and not a replacement."""
        return "maker:the fleet"

    def level(self) -> int:
        """Intention: who is speaking, so the note is graded as it is written. A model's reading of data is a
        claim and not a proof, so it speaks at the level the store keeps for a model's own word."""
        from warp2.tags import grounding
        # Intention (BUILD_LOG 2526): ONE MODEL'S WORD, by the ladder's own name. This reached for two names the
        # ladder never had and fell through to 40 - on a ladder that ends at 5, "Andrew said it". Every note
        # would have been written above his own word and weighed as ground truth in every context.
        return int(grounding.ONE_MODEL)

    def _most(self) -> int:
        """Intention: how many sources one turn notes - as many as the room allows, a note being one short ask
        and a handful of facts. Nothing is set: with more room, more notes a turn."""
        from warp2.room.mine import my_room
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; one note a turn still builds the layer
            return 1
        # Intention: four megabytes of room for each note in a turn, because the cost of one is a model call and
        # not the bytes; never fewer than one, so a turn always writes something.
        return max(1, room // (4 * 1024 * 1024))


def private_mb():
    """Intention (BUILD_LOG 2519): this process's own memory in MB, read the way the memory gate reads it; None
    when it cannot be read, so a machine that cannot say never stops the turn."""
    from warp2.work.memory_gate import _own_private
    private = _own_private()
    return None if private is None else round(private / (1024 * 1024))


def commit_free_mb():
    """Intention (BUILD_LOG 2521): the machine's free commit in MB, read the way the memory gate reads it; None
    where it cannot say (not Windows), never a made-up number."""
    from warp2.work.memory_gate import free_commit_bytes
    free = free_commit_bytes()
    return None if free is None else round(free / (1024 * 1024))


def memory_now() -> dict:
    """Intention (BUILD_LOG 2521): one memory reading with the moment it was taken - this process's own memory
    and the machine's free commit - so two readings can be lined up with the turn's times without guessing."""
    from datetime import datetime, timezone
    return {"at": datetime.now(timezone.utc).isoformat(), "private_mb": private_mb(), "commit_free_mb": commit_free_mb()}


def _end(memory: dict) -> dict:
    """Intention (BUILD_LOG 2521): the reading at the turn's end, taken once and kept in the turn's memory readings."""
    memory["end"] = memory_now()
    return memory["end"]


def out_of_turn() -> bool:
    """Intention (BUILD_LOG 2516): whether the turn this step runs inside has ended - the side lane opens one for
    every step run in the runner (warp2/work/side/turns.py `_turn_of`). No turn open (a test, a stand-in loop): never."""
    from projects.behemoth_eye.eye.turn_clock import current
    clock = current()
    return clock is not None and clock.over()


def one_piece(store, source: str) -> str:
    """Intention: the piece of data as a model sees it - what is true of it now, in plain lines, and nothing
    else. It is the store's own words, so the note is a reading of the data and not of a summary of it."""
    lines = [f"name: {source}"]
    for row in store.current(subject=source):
        if row.get("attr"):
            lines.append(f"{row['attr']}: {row.get('value')}")
        elif row.get("object"):
            lines.append(f"{row['relation']} {row['object']}")
    return "\n".join(lines)


def read_four(said: str) -> dict:
    """Intention: the four parts read out of what a model wrote, by the words it was asked to begin with.

    Anything before the first word is dropped and anything after a part runs on into that part, so a model that
    writes a sentence and then its four lines still gives four parts. A part whose line is empty stays empty -
    "it proves nothing" is said by writing nothing, which is what the asking asks for.
    """
    words = (("DOES NOT PROVE", "does_not_prove"), ("SAYS", "says"), ("PROVES", "proves"), ("INFERS", "infers"))
    out = {"says": "", "proves": "", "does_not_prove": "", "infers": ""}
    where = []
    upper = str(said or "").upper()
    for word, part in words:
        # Intention (BUILD_LOG 2528): THE LAST TIME THE WORD IS WRITTEN, not the first. A model that copies the
        # four lines of the asking back and then answers has its ANSWER read, not the copy.
        at = upper.rfind(word + ":")
        if at >= 0:
            where.append((at, len(word) + 1, part))
    where.sort()
    for number, (at, width, part) in enumerate(where):
        ends = where[number + 1][0] if number + 1 < len(where) else len(said)
        text = " ".join(str(said)[at + width:ends].split()).strip()
        # Intention (BUILD_LOG 2528, measured 2026-12-02): THE ASKING'S OWN WORDS GIVEN BACK ARE NOT AN ANSWER.
        # All fifteen notes on the live store said, word for word, "the shortest full accurate description of
        # what is in there." - the line of the asking that says what SAYS should hold. Sixty-three minutes of a
        # model's time and not one real note. No list of bad phrases: a part is dropped when it is found in the
        # line of the asking that belongs to the same word - the whole line, word for word, so a short honest
        # answer that happens to share a phrase with the asking is still an answer.
        out[part] = "" if text and text.upper() == THE_ASKING.get(part) else text
    return out
