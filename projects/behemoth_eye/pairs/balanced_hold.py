# WARP3/projects/behemoth_eye/pairs/balanced_hold.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/balanced_hold.py
#  Used by   : pairs/pop_net.py (PopNet.hold, for a network of two answers);
#              pairs/tests/test_held_rows_keep_both_answers.py.
#  Uses      : torch.
#  Description:
#    A NETWORK'S HELD-BACK ROWS KEEP BOTH ANSWERS. A network checks itself on the rows it holds back. When its
#    hold is full the oldest row used to go, whatever it said - so a concept that meets one answer far more than
#    the other ended up holding almost only that answer, and a check on such rows says nothing: always saying the
#    commoner answer passes it. Measured on the live Eye 2026-11-28 (projects/pop_growth_lab results/RELATE.md):
#    of the 30 biggest pairs holding rows, the pair's own held check was a sound yardstick for 5; "dog" held 88%
#    one answer. Here, when the hold is full, room is made by letting go the oldest row OF THE COMMONER ANSWER.
#    The rarer answer's rows stay until the two are level; then it is the oldest row, as before. No more rows are
#    held than before and nothing is set: the balance comes from what arrives.
#  User intention (Andrew, 2026-11-01): "Measure what a proposed pair actually changed against data it was not
#    trained on"; 2026-11-28 12:15: "build the rest and fix it".
# ============================================================================
"""Which held-back row to let go so both answers stay held."""
from __future__ import annotations


def place_to_drop(held_t) -> int:
    """Intention: the place of the oldest held row whose answer is the commoner one among the held rows (the
    oldest row of all when the answers are level)."""
    tops = [int(t.argmax()) for t in held_t]
    counts = {top: tops.count(top) for top in set(tops)}
    most = max(counts.values())
    commoner = {top for top, count in counts.items() if count == most}
    return next(at for at, top in enumerate(tops) if top in commoner)
