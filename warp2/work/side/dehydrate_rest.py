# WARP3/warp2/work/side/dehydrate_rest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/dehydrate_rest.py
#  Used by   : warp2/work/side/turns.py (ORDER, after keep_the_kg_small).
#  Uses      : warp2/work/side/step.py (Step); warp2/corpus/convert/rest.py
#              (DehydrateRest - the turn's work, in a child; rest - run here).
#  Description:
#    THE WARP'S OWN TURN OF FINDING WHAT IS NOT DEHYDRATED AND DEHYDRATING IT.
#    Each turn, in a child process (so what it reads is let go when it ends
#    and the runner keeps beating), inside the turn's time: the KG's new
#    facts, the state's text not yet kept or written since, the connection
#    web when it is due, and (1652c) every other kind of file - pictures,
#    weights, arrays, databases - each kept small and read back the same
#    before it counts (warp2/corpus/convert/rest.py). What was kept is said in
#    the thread; what still waits is in
#    state/corpus/rest.json and in the turn's journal entry. The cadence
#    spaces the turns by what each one cost, so training keeps the machine.
#  User intention (Andrew, 2026-11-14 22:25): "Let's get a system to look for
#    nondehydrated things and dehydrates them and puts them in the smaller
#    kg." BUILD_LOG 1651c. 23:42: "Then we need to adapt it to adapt it to
#    everything" (BUILD_LOG 1652c).
# ============================================================================
"""The warp's turn of finding what is not small yet and keeping it small."""
from __future__ import annotations

from warp2.work.side.step import Step


class DehydrateRestStep(Step):
    """Intention: each turn, what is not in its small form yet - found, kept small, read back, and what waits said."""

    verb = "dehydrate_what_is_not"
    # Intention (BUILD_LOG 2426, 2439): every lift this step takes is sized by the room at that moment
    # (warp2/corpus/convert/memory.py room_for_a_lift), and a part can only shrink while it fills - so this step
    # can take a turn in any room there is, and it is one of the turns the pass gives when the room is short.
    sizes_itself = True
    target = "state:corpus"
    produced = ("state:corpus",)

    def turn_seconds(self) -> float:
        """Intention (BUILD_LOG 2390): a turn long enough for this step's biggest single unit - the picture of the
        connection web, by what the last one took (310 s on 2026-11-28, against a 30 s turn: "not now" every turn) -
        or its usual turn when that is longer (warp2/work/side/own_turn.py).
        BUILD_LOG 2820: since 2440 a picture goes on from where it stopped, block by block, so its biggest single
        unit is its longest block (longest_block_seconds: 2663 s on 12-09), not the whole picture (11848 s) - the
        whole picture as the unit gave this step 3.6 h turns that held the runner (12-09 00:50-04:29 UTC) and kept
        the KG's upkeep from its turn. A picture kept before blocks were timed still says its whole seconds."""
        from warp2.corpus.convert.webs import kept_now
        from warp2.work.side.own_turn import turn_for
        kept = kept_now(self.shared.state) or {}
        unit = kept.get("longest_block_seconds") or kept.get("seconds") or 0.0
        return turn_for(self.shared.state, self.verb, float(unit))

    def child(self):
        """Intention: the turn's work as a child body (plain values: the state folder)."""
        from warp2.corpus.convert.rest import DehydrateRest
        return DehydrateRest(str(self.shared.state))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted (a stand-in loop); the same work."""
        from warp2.corpus.convert.rest import rest
        value = rest(self.shared.state)
        self.after_child(value)
        return value

    def after_child(self, value) -> None:
        """Intention: what the turn kept, said in the thread - only when it kept something."""
        if not isinstance(value, dict) or value.get("did") != "kept small":
            return
        parts = []
        if value.get("facts_kept"):
            parts.append(f"{value['facts_kept']:,} new facts")
        if value.get("text_files_kept"):
            parts.append(f"{value['text_files_kept']:,} text files, {value['text_bytes_were'] / 2**20:.1f} MB as "
                         f"{value['text_bytes_now'] / 2**20:.2f} MB")
        if value.get("webs") == "kept":
            parts.append("a new picture of the connection web")
        if value.get("kinds_files_kept"):
            parts.append(f"{value['kinds_files_kept']:,} other files (pictures, weights, arrays...), "
                         f"{value['kinds_bytes_were'] / 2**20:.1f} MB as {value['kinds_bytes_now'] / 2**20:.1f} MB")
        waiting = (f"; still to look at: {value.get('text_files_not_looked_at', 0):,} text files, "
                   f"{value.get('kinds_waiting', 0):,} other files; facts waiting: {value.get('facts_waiting', 0):,}")
        self.shared.tell("Dehydrated: " + ", ".join(parts) + waiting + ".")
