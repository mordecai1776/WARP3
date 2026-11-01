# WARP2/projects/behemoth_eye/eye/tensegrity/counts.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tensegrity/counts.py
#  Used by   : tensegrity/trainer.py.
#  Uses      : nothing.
#  Description:
#    The pattern of how many trains each round tries: 1, 2, 3, 5, then ten
#    times those — 10, 20, 30, 50 — then 100, 200, 300, 500, and on. The same
#    pattern gives the group sizes.
#  User intention (Andrew, 2026-09-19): "1 time 2 times 3 times 5 times then
#    10 then 20 and on in that patten". "in small groups in numbers of the
#    same pattern".
# ============================================================================
"""The 1-2-3-5 pattern."""
from __future__ import annotations

STEPS = (1, 2, 3, 5)


def pattern():
    """Intention: 1, 2, 3, 5, 10, 20, 30, 50, 100 ... without end; the caller says when to stop."""
    scale = 1
    while True:
        for step in STEPS:
            yield step * scale
        scale *= 10
