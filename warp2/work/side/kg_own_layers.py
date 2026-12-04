# WARP3/warp2/work/side/kg_own_layers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_own_layers.py
#  Used by   : warp2/work/side/turns.py (ORDER); tests.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/own_notes.py (the first layer),
#              warp2/store/combine.py (every layer above it), warp2/store/bottom.py (the sources),
#              warp2/work/side/kg_notes.py (out_of_turn - the turn's own clock),
#              warp2/record/kept_file.py (what is still waiting, kept so `behind` costs a file read).
#  Description:
#    THE WARP BUILDING ITS OWN LAYERS, WITH ITS OWN TOOLS. Two turns:
#      write_the_warps_own_notes - the first layer: the smallest note on each
#        source, read out of what the store already holds and how it is
#        graded (own_notes.py). No model is asked.
#      combine_the_layers - every layer above: notes made by combining the
#        parts of the notes below them (combine.py), until what is left
#        shares nothing.
#    Both run by the turn's clock - as many as the turn has time for, never a
#    count worked out first - and both say when work is waiting, so the loop
#    gives them the turns to catch up. What is waiting is written down at the
#    end of each turn, so asking "are you behind" is one small file read and
#    not a read of the store on every pass.
#  User intention (Andrew, 2026-12-02 15:01 and 15:14): the first layer the smallest note on each thing; each
#    layer above made from combined parts of the layers before; "the warp should use the tools it already has".
#    BUILD_LOG 2534.
# ============================================================================
"""The warp's own turns that write the first layer of notes and combine the layers above it."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.work.side.step import Step

KEPT = ("work", "kg_own_layers.json")


def _kept(state) -> Path:
    """Intention: where what is still waiting is written between turns."""
    return Path(state).joinpath(*KEPT)


def _plan(state):
    """Intention: where the groups a reading found and a turn could not write are kept for the next turn."""
    return _kept(state).with_name("layer_groups_to_write.json")


def _waits(state) -> dict:
    """Intention: what the last turns said was still waiting; nothing known reads as nothing said."""
    from warp2.record.kept_file import read_kept
    return dict(read_kept(_kept(state), dict))


def _say_waiting(state, name: str, many: int) -> None:
    """Intention: one turn's own count of what is left, kept beside the other's."""
    from warp2.record.kept_file import write_kept
    held = _waits(state)
    held[name] = int(many)
    write_kept(_kept(state), held)


def say_waiting(state, name: str, many: int) -> None:
    """Intention: the same count kept, for the other turns of the web that say what they have left (the passes)."""
    _say_waiting(state, name, many)


def waiting_said(state, name: str) -> bool:
    """Intention: whether a turn of the web is known to have work waiting; nothing said is nothing known."""
    held = _waits(state).get(name)
    return isinstance(held, int) and held > 0


# Intention: the turns of the web that have work the moment new notes are written under them.
ABOVE = ("combine_the_layers", "check_the_inference_web", "judge_the_notes")


def notes_were_written(state) -> None:
    """Intention (BUILD_LOG 2603): NEW NOTES WAKE WHAT STANDS ON THEM. Measured 2026-12-03: the combining had said
    nothing was left at 12:21, 244 notes were written after that, 30 groups stood waiting to be combined - and
    nothing told the combining, so it waited for its turn to come round by itself (about ten hours)."""
    held = _waits(state)
    for name in ABOVE:
        if not waiting_said(state, name):
            held[name] = 1
    from warp2.record.kept_file import write_kept
    write_kept(_kept(state), held)


class KgOwnNotesStep(Step):
    """Intention: each turn, the warp's own first note on as many unread sources as the turn has time for."""

    verb = "write_the_warps_own_notes"
    target = "state:store"
    produced = ("state:store",)
    sizes_itself = True

    def behind(self) -> bool:
        """Intention: behind while the last turn left sources unread, or while no turn has yet said."""
        return int(_waits(self.shared.state).get(self.verb, 1)) > 0

    def body(self) -> dict:
        """Intention: the sources with no note of the warp's own, read one at a time while the turn has time."""
        from warp2.store import bottom, own_notes
        from warp2.work.side.kg_notes import out_of_turn
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"wrote": 0, "why": "no store on the loop"}
        began = time.monotonic()
        # Intention: THE LIST OF UNREAD SOURCES IS KEPT BETWEEN TURNS. Finding them is a read of every source and
        # every note in the store - measured 474 seconds on the live tree (2026-12-02), longer than a turn - so it
        # is worked out only when the kept list has run dry, and each turn takes from where the last one stopped.
        from warp2.record.kept_file import read_kept, write_kept
        listed = Path(self.shared.state).joinpath("work", "kg_own_layers_unread.json")
        left = list(read_kept(listed, list))
        if not left:
            left = own_notes.waiting(store, bottom.sources(store))
        wrote, nothing_said, at, a_note = 0, 0, 0, ""
        for at, source in enumerate(left):
            if out_of_turn():
                break
            note = own_notes.write_first(store, source)
            if note:
                wrote += 1
                a_note = a_note or note
            else:
                nothing_said += 1
        else:
            at = len(left)
        write_kept(listed, left[at:])
        still = len(left) - at
        _say_waiting(self.shared.state, self.verb, still)
        if wrote:
            notes_were_written(self.shared.state)
            self.shared.tell(f"The warp's own notes: {wrote:,} written, {still:,} sources still unread")
        # Intention (BUILD_LOG 2548; Codex 748 by Muse 2965): THE RECEIPT NAMES WHAT THE TURN READ. The unread list
        # is in order, so the first and last source read name the whole run of them, and the first note written
        # is one addressed record that can be checked against its source without a scan of the store.
        read = left[:at]
        return {"wrote": wrote, "said_nothing": nothing_said, "still_unread": still,
                "read_from": str(read[0]) if read else "", "read_to": str(read[-1]) if read else "",
                "a_note": a_note, "seconds": round(time.monotonic() - began, 1)}


class KgCombineStep(Step):
    """Intention: each turn, as much of the next layer as the turn has time for, made from the layers below."""

    verb = "combine_the_layers"
    target = "state:store"
    produced = ("state:store",)
    sizes_itself = True

    def behind(self) -> bool:
        """Intention: behind while the last turn left groups that share something uncombined."""
        return int(_waits(self.shared.state).get(self.verb, 1)) > 0

    def body(self) -> dict:
        """Intention: one layer up, by combining, and what is still waiting said for next time."""
        from warp2.store import combine
        from warp2.work.side.kg_notes import out_of_turn
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"wrote": 0, "why": "no store on the loop"}
        began = time.monotonic()
        # Intention (2026-12-03): THE GROUPS ONE READING FOUND ARE ALL WRITTEN FROM THAT READING, over as many turns
        # as it takes. What a turn could not write is kept (state, beside the waiting counts) and written first by
        # the next turn with no reading at all. Read again instead, the notes already built on drop out of the
        # other groups they were in, and those groups are lost. The store is read only when nothing is kept.
        from warp2.record.kept_file import read_kept, write_kept
        kept = list(read_kept(_plan(self.shared.state), list))
        took: dict = {}
        wrote, left = combine.write_groups(store, kept or combine.groups(store, took), until=out_of_turn)
        write_kept(_plan(self.shared.state), left)
        said = {"wrote": len(wrote)}
        # Intention: what is left of this reading is known. With none left and something written, the layer above
        # may now have groups - one is said, so the next turn looks. A turn that found nothing has nothing waiting.
        still = len(left) or (1 if wrote else 0)
        _say_waiting(self.shared.state, self.verb, still)
        if said["wrote"]:
            self.shared.tell(f"The layers: {said['wrote']:,} notes combined from the layers below; "
                             f"{len(left):,} groups of this reading still to write")
        # Intention: `reading` is empty when the turn wrote from what an earlier reading kept - it read nothing.
        return {"wrote": said["wrote"], "groups_still_waiting": still, "reading": took,
                "seconds": round(time.monotonic() - began, 1)}
