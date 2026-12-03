# WARP3/warp2/vault/mined/permutations.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/permutations.py
#  Used by   : warp2/vault/mined/{rule,frontier}.py; tests/.
#  Uses      : warp2/number_mine/settings.py (COUNT, named - the first combinations, kept as they are).
#  Description:
#    EVERY PERMUTATION OF THE BOX RULE, BY NUMBER. The mine's first
#    combinations keep their numbers (a place already kept reads as it did).
#    After them comes every rule of the same kind: each of the three new
#    boxes is made from the three boxes of the row before and the row number,
#    each of the four added, taken away or left out; and the boxes are held
#    with their signs or as absolute values. A permutation's number says all
#    of that (two ways of holding, then three choices for each of the twelve
#    parts), so nothing is listed anywhere - `named` makes the rule from the
#    number. Rules that come to the same thing make the same numbers, and the
#    vault keeps only the cheapest place of a number.
#  User intention (Andrew, 2026-11-20 04:35): "We should have a limit on how deep things mine and
#    focus on new permutations." (2026-11-17 22:42): the permutations that
#    can be inside the rules of all kinds. BUILD_LOG 0445x.
# ============================================================================
"""Every permutation of the three-box rule, made from its number; the mine's first combinations keep theirs."""
from __future__ import annotations

from warp2.number_mine import settings

# Intention: what a part of a new box may do with a box of the row before (or the row number): left out, added, taken away.
CHOICES = (0, 1, -1)
BOXES, TERMS = 3, 4  # fault: ok three boxes; each made from the three before and the row number
HOLDS = (("signs kept", lambda x: x), ("absolute", abs))
FIRST = settings.COUNT
COUNT = FIRST + len(HOLDS) * len(CHOICES) ** (BOXES * TERMS)


def parts(index: int) -> tuple:
    """Intention: a made permutation's number as (which hold, the twelve choices - four for each new box)."""
    n = index - FIRST
    hold, n = n % len(HOLDS), n // len(HOLDS)
    chosen = []
    for _ in range(BOXES * TERMS):
        chosen.append(CHOICES[n % len(CHOICES)])
        n //= len(CHOICES)
    return hold, tuple(chosen)


def named(index: int) -> tuple:
    """Intention: permutation `index`: (its name, the rule, the hold, whether the rule uses the row number) - the
    same four the mine's own combinations give."""
    if index < FIRST:
        return settings.named(index)
    hold, c = parts(index)

    def rule(a, b, d, r):
        """Intention: the three new boxes, each its four chosen parts added up."""
        return tuple(c[k] * a + c[k + 1] * b + c[k + 2] * d + c[k + 3] * r for k in range(0, BOXES * TERMS, TERMS))

    uses_row = any(c[k + 3] for k in range(0, BOXES * TERMS, TERMS))
    return "permutation %d, %s" % (index, HOLDS[hold][0]), rule, HOLDS[hold][1], uses_row
