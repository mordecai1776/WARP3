# WARP3/warp2/work/side/needs_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/needs_tags.py
#  Used by   : warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
#  Uses      : warp2/work/side/step.py (Step); warp2/tags/needing.py (look - the turn's work);
#              projects/behemoth_eye/eye/turn_clock.py (the time the turn has left).
#  Description:
#    THE WARP'S OWN TURN OF LOOKING FOR WHAT NEEDS DEHYDRATING AND WHAT NEEDS TAGS. Each turn, in a child process,
#    for the time the turn has: the look goes on from where the last one stopped (warp2/tags/needing.py) and what
#    it has found is kept in state/work/needs_tags.json. It changes nothing itself. Because a look is short, the
#    cadence brings its turn round often. What it found is said in the thread when a whole sweep finishes.
#  User intention (Andrew, 2026-11-20 02:47): "The warp should try to dehydrate everything and should apply tags to
#    everything continuesly it should have a step that is just trying to look for things that need the right tags."
#    BUILD_LOG 0250n.
# ============================================================================
"""The warp's turn of looking for what is not dehydrated yet and what has no tag yet."""
from __future__ import annotations

from warp2.work.side.step import Step


class NeedsLook:
    """Intention: the turn's work as a plain value a child can run - the state folder, and one look."""

    def __init__(self, state: str) -> None:
        """Intention: only the state's path is carried into the child."""
        self.state = state

    def __call__(self) -> dict:
        """Intention: one look for the time the turn has left (a share of a minute when no turn clock is set)."""
        from projects.behemoth_eye.eye.turn_clock import current as clock
        from warp2.tags.needing import look
        left = clock().left() if clock() is not None else None
        return look(self.state, float(left) if left is not None else 20.0)  # fault: ok seconds for a look run with no turn clock (a stand-in loop); the warp's own turn always has one


class NeedsTagsStep(Step):
    """Intention: each turn, a little more of the state and the KG looked over for what still needs dehydrating or
    tags, so the steps that do that work always have a list of what is waiting."""

    verb = "find_what_needs_tags"
    # Intention (BUILD_LOG 2426, 2439): what it takes in at once comes from the room at that moment, so it fits
    # whatever room there is and may take a turn when the room is short.
    sizes_itself = True
    target = "state:work"
    produced = ("state:work",)

    def turn_seconds(self) -> float:
        """Intention (BUILD_LOG 2390): a turn as long as this step's turn usually takes (one look), never the 30 s a
        step with no measure of its own is given (warp2/work/side/own_turn.py)."""
        from warp2.work.side.own_turn import turn_for
        return turn_for(self.shared.state, self.verb)

    def child(self):
        """Intention: the look as a child body."""
        return NeedsLook(str(self.shared.state))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted; the same look."""
        value = NeedsLook(str(self.shared.state))()
        self.after_child(value)
        return value

    def after_child(self, value) -> None:
        """Intention: a finished sweep is said in the thread - how much still needs dehydrating and tags."""
        if not isinstance(value, dict) or not value.get("finished"):
            return
        self.shared.tell(f"Looked over everything: {value['not_dehydrated']:,} of {value['files_seen']:,} files are not "
                         f"dehydrated yet; {value['no_tag']:,} of {value['things_seen']:,} things in the KG have no tag yet.")
