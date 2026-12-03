# WARP3/warp2/work/side/pieces_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/pieces_book.py
#  Used by   : warp2/work/side/turns.py (ORDER, after dehydrate_what_is_not).
#  Uses      : warp2/work/side/step.py (Step); warp2/pieces_book/warp_turn.py (PiecesTurn - the turn's work, in a child;
#              one_turn - run here).
#  Description:
#    THE WARP'S OWN TURN OF THE PIECES BOOK. Each turn, in a child process (so
#    what it reads is let go when it ends and the runner keeps beating): the
#    next file of the KG's dehydrated folder is kept on the pieces book's
#    shelves and read back, or - when none waits - a shelf is kept again or
#    dug into (warp2/pieces_book/warp_turn.py). The warp's own files are only
#    read. What was kept is said in the thread, with xz beside it.
#  User intention (Andrew, 2026-11-18 16:03): "The idea is to have it mine a little each run and a
#    little each time it saves something and for it to try to do better when
#    it has not saved a file in a while." (17:45): "it also covers itself and
#    the kg". (2026-11-19 15:41): "well lets get the rest of it in there".
#    BUILD_LOG 1600w.
# ============================================================================
"""The warp's turn of keeping its own files in the pieces book."""
from __future__ import annotations

from warp2.work.side.step import Step


class PiecesBookStep(Step):
    """Intention: each turn, one more of the warp's files mapped onto the pieces book's shelves, or a shelf bettered."""

    verb = "keep_in_the_pieces_book"
    target = "state:store"
    produced = ("state:store",)

    def turn_seconds(self) -> float:
        """Intention (BUILD_LOG 2390): a turn as long as this step's turn usually takes (one file kept), never the 30 s a
        step with no measure of its own is given (warp2/work/side/own_turn.py)."""
        from warp2.work.side.own_turn import turn_for
        return turn_for(self.shared.state, self.verb)

    def child(self):
        """Intention: the turn's work as a child body (plain values: the state folder)."""
        from warp2.pieces_book.warp_turn import PiecesTurn
        return PiecesTurn(str(self.shared.state))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted (a stand-in loop); the same work."""
        from warp2.pieces_book.warp_turn import one_turn
        value = one_turn(self.shared.state)
        self.after_child(value)
        return value

    def after_child(self, value) -> None:
        """Intention: a file kept is said in the thread - its size as a percent, xz beside it, how many still wait."""
        if not isinstance(value, dict) or value.get("did") != "kept":
            return
        plain = max(int(value["plain"]), 1)
        self.shared.tell(f"Pieces book: kept {value['file']} at {value['kept'] / plain * 100:.1f}% of its size "
                         f"(xz {value['xz'] / plain * 100:.1f}%), {value['cut']} cut, read back the same; "
                         f"{value['waiting']:,} files still wait.")
