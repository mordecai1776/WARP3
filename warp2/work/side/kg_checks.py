# WARP3/warp2/work/side/kg_checks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_checks.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/room/side_step_jobs.py (BODIES: done in spare memory too);
#              warp2/store/tests/test_the_three_passes_read_the_notes.py;
#              warp2/work/side/tests/test_the_web_is_kept_going.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/checks.py (the three passes);
#              warp2/store/notes.py (which notes there are); warp2/store/layers.py (STANDS_ON - the links a ring
#              is made of); warp2/room/mine.py (my_room - how many a turn holds);
#              warp2/work/side/kg_notes.py (out_of_turn); warp2/work/side/kg_own_layers.py (say_waiting);
#              (BUILD_LOG 2844) the ring is walked from both sides - what a note stands on and what stands on it;
#              (stdlib) hashlib.
#  Description:
#    THE WARP'S TURN THAT WALKS THE INFERENCE WEB PAST THE LOGIC, MATHS AND COMMON-ERROR PASSES.
#    Andrew, 2026-12-01: "This inference web should also passed over by the logic system that looks for errors in
#    logic and is kept in the same kg, the math system that is the same, and the common error system that dose
#    that for nonlogic errors."
#    A pass that finds something writes a note about the note, `by` that pass - so the finding is kept in the
#    same KG, graded as it is written, tagged by the upkeep like anything else, and read as a CONTENDER against
#    what the note says. A pass that finds nothing writes nothing.
#    A NOTE THAT HAS BEEN READ IS MARKED AS READ, ON THE NOTE (`passes_read`: a mark made from its four parts), so
#    a clean note is not read again until it is written again, and a turn does its work on what has not been read.
#    (BUILD_LOG 2603) THE NOTES ARE FOUND BY WHO WROTE THEM, AND THE RING IS LOOKED FOR FROM THE NOTE. Measured on
#    the live store 2026-12-03: finding the notes by asking for every `derives` link read 3,135,934 links in 295 s,
#    and the turn asked twice and then read the whole graph for the ring - so in two turns it checked nothing,
#    with 140 notes waiting. The notes' own `by` lines are a few hundred rows, and what a note stands on is asked
#    note by note.
#    It is not a learning step: a pass finding fewer faults is the web getting better, not the step getting
#    worse, so its share must not fall away when it goes quiet.
#  User intention (Andrew, 2026-12-01): the three systems reading the inference web, in the same KG, their
#    findings contenders. BUILD_LOG 2500. (2026-12-03 23:01): "Then correct it and do not leave things like that
#    form not on".
# ============================================================================
"""The turn that reads the notes past all three passes and writes what they find as contenders."""
from __future__ import annotations

import hashlib

from warp2.work.side.step import Step

READ = "passes_read"


def mark_of(held: dict, parts: tuple) -> str:
    """Intention: a short mark of what a note says now, so a note written again is told from one already read."""
    text = "\n".join(str(held.get(part) or "") for part in parts)
    return hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()


class StandsAsAsked:
    """Intention: what a thing stands on, asked of the store one thing at a time and kept for the turn - the ring
    a logic pass looks for starts at a note, so only what a note reaches is ever read."""

    def __init__(self, store, relations: tuple) -> None:
        """Intention: the store is only read; nothing is known until it is asked."""
        self.store, self.relations, self._held = store, tuple(relations), {}

    def __bool__(self) -> bool:
        """Intention: there is always a shape to ask, so the ring is always looked for."""
        return True

    def get(self, thing, default=()):
        """Intention: what this thing was made from, by the links the layers stand on."""
        if thing not in self._held:
            found = set()
            for relation in self.relations:
                for row in self.store.current(subject=thing, relation=relation):
                    if row.get("object") and row["object"] != thing:
                        found.add(row["object"])
            self._held[thing] = found
        return self._held[thing] or default


class StoodOnByAsAsked(StandsAsAsked):
    """Intention (BUILD_LOG 2844): what stands ON a thing, asked one thing at a time and kept for the turn - the
    other side of the ring, which from a new note is a handful of things where what it stands on is the whole web."""

    def get(self, thing, default=()):
        """Intention: the things made from this thing, by the links the layers stand on."""
        if thing not in self._held:
            found = set()
            for relation in self.relations:
                for row in self.store.current(obj=thing, relation=relation):
                    if row.get("subject") and row["subject"] != thing:
                        found.add(row["subject"])
            self._held[thing] = found
        return self._held[thing] or default


class KgChecksStep(Step):
    """Intention: the logic, maths and common-error passes over as much of the web as a turn holds."""

    verb = "check_the_inference_web"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)

    def behind(self) -> bool:
        """Intention: behind while notes are known to be waiting for the passes (said by the last turn, or by the
        turn that wrote new notes)."""
        from warp2.work.side.kg_own_layers import waiting_said
        return waiting_said(self.shared.state, self.verb)

    def body(self) -> dict:
        """Intention: the notes nothing has checked yet, read by all three, and what they found said plainly."""
        from warp2.store import checks, layers, notes
        from warp2.work.side.kg_notes import out_of_turn
        from warp2.work.side.kg_own_layers import say_waiting
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"checked": 0, "why": "no store on the loop"}
        stands = StandsAsAsked(store, layers.STANDS_ON)
        stood_on = StoodOnByAsAsked(store, layers.STANDS_ON)
        waiting = self._waiting(store, notes, checks)
        found: dict = {name: 0 for name in checks.PASSES}
        wrote, checked = 0, 0
        for note in waiting[:self._most()]:
            if out_of_turn():
                break
            said = checks.over(store, note, stands=stands, stood_on=stood_on)
            store.assert_fact(note, "has", attr=READ, value=mark_of(notes.read(store, note), notes.PARTS))
            self.on_the_writers_record(store, notes, note, said)
            for name in said["found"]:
                found[name] += 1
            wrote += len(said["wrote"])
            checked += 1
        left = len(waiting) - checked
        say_waiting(self.shared.state, self.verb, left)
        if checked:
            self.shared.tell(f"The web: {checked} notes read; " + ", ".join(
                f"{name.split(':')[-1]} found {how_many}" for name, how_many in found.items()))
        return {"checked": checked, "waiting": left, "found": found, "contenders_written": wrote}

    def on_the_writers_record(self, store, notes, note: str, said: dict) -> None:
        """Intention (BUILD_LOG 2615; Andrew 2026-12-04 01:30: "All the wrong should be added to eye and lora
        training"): what the passes found in a note goes on the record of whoever wrote the note - the record
        the models' training and the Eye's lessons are made from. A note with a fault is a wrong, with every fault
        named; a clean one is a pass. Never the thing that stops the turn."""
        try:
            from warp2.store.note_contest import line_of
            from warp2.train.outputs import Outputs
            held = notes.read(store, note)
            about = ", ".join(notes.about(store, note))
            faults = [f"{name}: {fault}" for name, found in (said.get("found") or {}).items() for fault in found]
            outputs = Outputs.for_state(self.shared.state)
            oid = outputs.keep(str(held.get(notes.BY) or "unknown"), f"a note on {about}", line_of(held),
                               kind="note", about=about)
            clean = not faults
            outputs.graded(oid, passed=clean, score=float(clean), faults=tuple(faults),
                           by={"the passes": float(clean)}, how="the logic, maths and common-error passes",
                           kind="note", about=about, target=note)
        except Exception as exc:  # noqa: BLE001 - fault: ok the record is beside the check, never in its way
            from warp2.record.swallowed import noted
            noted("warp2/work/side/kg_checks.py:on_the_writers_record", exc)

    @staticmethod
    def _waiting(store, notes, checks) -> list:
        """Intention: the notes the passes have not read as they stand now, never-read first - a pass's own notes
        are never checked by the passes, or every finding would be read for faults of its own for ever."""
        by = {str(row["subject"]): str(row.get("value")) for row in store.current(attr=notes.BY)
              if str(row.get("subject") or "").startswith(notes.HOME + ":")}
        passes = {note for note, who in by.items() if who in checks.PASSES}
        doubted = {under for finding in passes for under in notes.about(store, finding)}
        marks = {str(row["subject"]): str(row.get("value")) for row in store.current(attr=READ)}
        never = sorted(set(by) - passes - doubted - set(marks))
        if never:
            return never
        # Intention: with nothing unread, the notes written again since they were read wait - told by the mark.
        return sorted(note for note in set(marks) & set(by) - passes
                      if marks[note] != mark_of(notes.read(store, note), notes.PARTS))

    def _most(self) -> int:
        """Intention: how many notes one turn reads - as many as the room this process may use allows, a note
        being a handful of short lines. Nothing is set: with more room, more of the web a turn."""
        from warp2.room.mine import my_room
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; one note a turn still reads the web
            return 1
        # Intention: a kilobyte of room for each note read in a turn, measured against the lines a note holds
        # and the facts a finding writes; never fewer than one, so a turn always reads something.
        return max(1, room // 1024)
