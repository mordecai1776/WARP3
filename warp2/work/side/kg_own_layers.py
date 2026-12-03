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
        said = combine.one_layer_up(store, until=out_of_turn)
        still = combine.waiting(store)
        _say_waiting(self.shared.state, self.verb, still)
        if said["wrote"]:
            self.shared.tell(f"The layers: {said['wrote']:,} notes combined from the layers below; "
                             f"{still:,} groups still share something")
        return {"wrote": said["wrote"], "groups_still_waiting": still, "seconds": round(time.monotonic() - began, 1)}
