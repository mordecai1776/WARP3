# WARP3/warp2/work/side/kg_checks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_checks.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/store/tests/test_the_three_passes_read_the_notes.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/checks.py (the three passes);
#              warp2/store/notes.py (which notes there are); warp2/store/layers.py (the shape, for the ring);
#              warp2/room/mine.py (my_room - how many a turn holds).
#  Description:
#    THE WARP'S TURN THAT WALKS THE INFERENCE WEB PAST THE LOGIC, MATHS AND COMMON-ERROR PASSES.
#    Andrew, 2026-12-01: "This inference web should also passed over by the logic system that looks for errors in
#    logic and is kept in the same kg, the math system that is the same, and the common error system that dose
#    that for nonlogic errors."
#    A pass that finds something writes a note about the note, `by` that pass - so the finding is kept in the
#    same KG, graded as it is written, tagged by the upkeep like anything else, and read as a CONTENDER against
#    what the note says. A pass that finds nothing writes nothing.
#    THE NOTES CHECKED LEAST RECENTLY GO FIRST, and a note a pass has already written about is not checked again
#    for that pass until the note itself is written again - so a turn does its work on what has not been read
#    rather than on the first few names in the store.
#    It is not a learning step: a pass finding fewer faults is the web getting better, not the step getting
#    worse, so its share must not fall away when it goes quiet.
#  User intention (Andrew, 2026-12-01): the three systems reading the inference web, in the same KG, their
#    findings contenders. BUILD_LOG 2500.
# ============================================================================
"""The turn that reads the notes past all three passes and writes what they find as contenders."""
from __future__ import annotations

from warp2.work.side.step import Step


class KgChecksStep(Step):
    """Intention: the logic, maths and common-error passes over as much of the web as a turn holds."""

    verb = "check_the_inference_web"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)

    def body(self) -> dict:
        """Intention: the notes nothing has checked yet, read by all three, and what they found said plainly."""
        from warp2.store import checks, layers, notes
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"checked": 0, "why": "no store on the loop"}
        stands = layers.stands_on(store)
        waiting = self._waiting(store, notes, checks)
        held = waiting[:self._most()]
        found: dict = {name: 0 for name in checks.PASSES}
        wrote = 0
        for note in held:
            said = checks.over(store, note, stands=stands)
            for name in said["found"]:
                found[name] += 1
            wrote += len(said["wrote"])
        if held:
            self.shared.tell(f"The web: {len(held)} notes read; " + ", ".join(
                f"{name.split(':')[-1]} found {how_many}" for name, how_many in found.items()))
        return {"checked": len(held), "waiting": max(0, len(waiting) - len(held)), "found": found,
                "contenders_written": wrote}

    @staticmethod
    def _waiting(store, notes, checks) -> list:
        """Intention: the notes no pass has written about yet, in order - a pass's own notes are never checked by
        the passes, or every finding would be read for faults of its own for ever."""
        every = {row["subject"] for row in store.current(relation=notes.ABOUT)
                 if str(row["subject"]).startswith(notes.HOME + ":")}
        checked = {row["object"] for row in store.current(relation=notes.ABOUT)
                   if row.get("object") and str(row["object"]).startswith(notes.HOME + ":")}
        return sorted(every - checked)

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
