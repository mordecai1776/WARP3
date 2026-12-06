# WARP3/projects/behemoth_eye/eye/held_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_once.py
#  Used by   : eye/eye.py (Eye.held_once - held_pieces, train_set's watched rows, _watched_trainable),
#              eye/warp_eye.py (WarpEye._held_verdicts);
#              eye/tests/test_a_repeated_held_piece_is_measured_once.py.
#  Uses      : eye/held_tally.py (PieceMark - one held piece as a mark of its bytes, shape and is-it).
#  Description:
#    THE REPEAT RULE, WHERE THE SCORE IS READ. held_tally.py set the rule (Claude 2026-12-05, by the protocol):
#    a repeated held piece is KEPT and COUNTED ONCE when measuring. The tally wrote it down, but the readers did
#    not follow it: train_set, the block's reading and the growth score built their held rows from every held
#    piece, so a piece held three times was scored three times (Codex 807 via Muse 3189: "blocks:
#    concept_expansion" held 6 pieces, 2 distinct, on each side). This gives the readers the held pieces with each
#    byte-equal repeat left out of the reading, first one kept, in order. The held set itself is not touched.
#  User intention (Andrew, 2026-11-01): the held-back pieces, never trained on, are how training is judged.
#    Standing rule: nothing is thrown away.
# ============================================================================
"""A concept's held-back pieces with byte-equal repeats read once."""
from __future__ import annotations

from .held_tally import PieceMark


class HeldOnce:
    """Intention: the held pieces a measure reads - each distinct piece once, in the order first held."""

    @staticmethod
    def of(pieces) -> list:
        """Intention: (taken, is_it) pairs with every later byte-equal repeat left out; nothing in `pieces` changes."""
        seen, once = set(), []
        for item in pieces or ():
            taken, is_it = item[0], item[1]
            mark = PieceMark.of(taken, bool(is_it))
            if mark in seen:
                continue
            seen.add(mark)
            once.append(item)
        return once
