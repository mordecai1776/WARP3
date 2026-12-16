# WARP3/warp2/work/side/shelf_reread.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/shelf_reread.py
#  Used by   : warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
#  Uses      : warp2/work/side/step.py (Step); warp2/work/side/own_turn.py (turn_for);
#              warp2/pieces_book/reread.py (reread_all, due, longest_file);
#              projects/behemoth_eye/eye/turn_clock.py (current - the seconds left of the turn, in the child).
#  Description:
#    THE SHELF RE-READ AS THE WARP'S OWN SIDE STEP. Each turn, in a child
#    process, the re-read of the pieces book's shelves (warp2/pieces_book/
#    reread.py) is carried on for the seconds of the turn: every shelf file
#    read back again and checked against the sha256 it was kept with. Its own
#    step, not a share of the pieces book's turn, so when the book is sick the
#    check that would show it keeps running (Muse 3855). The turn is as long
#    as the longest one file has taken (measured), the cadence spaces it by
#    what its turns cost. A full re-read done, the step rests as long as that
#    re-read took, and reads again at once when it found any file not the
#    same. Read only on the shelves: nothing is set aside or re-kept here.
#  User intention (Andrew's protocol: keep everything, measure it, show it;
#    temperatures, not bars; BUILD_LOG 3004/3005; Muse 3850/3852/3855).
# ============================================================================
"""The warp's own turn of reading every pieces-book shelf file back again."""
from __future__ import annotations

import math
from pathlib import Path

from warp2.work.side.step import Step


def _seconds() -> float:
    """Intention: the seconds left of the turn this runs inside; with no turn there is no end here."""
    from projects.behemoth_eye.eye.turn_clock import current as clock
    left = clock().left() if clock() is not None else None
    return math.inf if left is None else float(left)


def _quiet(*said, **how) -> None:
    """Intention: each file's line is not printed inside the runner; the turn's answer says what was done."""


def reread_turn(state) -> dict:
    """Intention: one turn - rest when not due (and say why), else the re-read carried on for the turn's seconds."""
    from warp2.pieces_book.reread import due, reread_all
    now, why = due(state)
    if not now:
        return {"did": "resting", "why": why}
    done = reread_all(Path(state), _seconds(), say=_quiet, because=why)
    if done.get("done"):
        return {"did": "re-read finished", "why": why, "checked": done["checked"],
                "not_matching": done["not_matching"]}
    return {"did": "re-read going", "why": why, "had": done["had"], "of": done["of"]}


class ShelfRereadTurn:
    """Intention: one turn of it, as plain values (the state folder) so it crosses into a spawned child."""

    def __init__(self, state) -> None:
        """Intention: the state folder, kept as text."""
        self.state = str(state)

    def __call__(self) -> dict:
        """Intention: the turn done; what it did, handed back."""
        return reread_turn(self.state)


class ShelfRereadStep(Step):
    """Intention: each turn, more of the pieces book's shelves read back again and checked; a finish said."""

    verb = "reread_the_shelves"
    target = "state:store"
    produced = ("state:store",)

    def turn_seconds(self) -> float:
        """Intention: a turn as long as the longest one file has taken to read back (a file begun is finished), or
        the step's usual turn when that is longer (warp2/work/side/own_turn.py)."""
        from warp2.pieces_book.reread import longest_file
        from warp2.work.side.own_turn import turn_for
        return turn_for(self.shared.state, self.verb, longest_file(self.shared.state))

    def child(self):
        """Intention: the turn's work as a child body (plain values: the state folder)."""
        return ShelfRereadTurn(str(self.shared.state))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted (a stand-in loop); the same work."""
        value = reread_turn(self.shared.state)
        self.after_child(value)
        return value

    def after_child(self, value) -> None:
        """Intention: a finished re-read is said in the thread - how many were checked, how many not the same."""
        if not isinstance(value, dict) or value.get("did") != "re-read finished":
            return
        self.shared.tell(f"Shelf re-read: {value['checked']:,} files read back again, "
                         f"{value['not_matching']:,} not the same (named in store/pieces_book/reread.json).")
