# WARP3/warp2/number_mine/settings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/settings.py
#  Used by   : warp2/number_mine/{mine,run}.py; tests.
#  Uses      : stdlib math.
#  Description:
#    THE COMBINATIONS OF SETTINGS. A combination is one rule for making the next row of boxes
#    from the row before, and one way of holding the boxes: signs kept, or held as absolute
#    values. Nothing here wraps a box round. The mine works through one combination at a time.
#  User intention (Andrew, 2026-11-17 16:51):
#    "It should do this for one combination of settings at a time out to a point of starter size
#    and then move onto the next combination of settings."
# ============================================================================
"""The combinations of settings the mine works through, one at a time."""
from __future__ import annotations

import math

_RULES = (
    ("add and subtract between boxes", False, lambda a, b, c, r: (a + b - c, b + c - a, c + a - b)),
    ("add the two other boxes", False, lambda a, b, c, r: (b + c, c + a, a + b)),
    ("add with the row number", True, lambda a, b, c, r: (a + b + r, b + c - r, c + a + 2 * r)),
    ("subtract and add, row number in", True, lambda a, b, c, r: (a - b + c, b - c + a, c - a + b + r)),
)
_HOLDS = (("signs kept", lambda x: x), ("absolute", abs))

COUNT = len(_RULES) * len(_HOLDS)
NAME_DIGITS = math.log10(COUNT)


def named(index: int) -> tuple:
    """Intention: combination `index`: (its name, the rule, the hold, whether the rule uses the row number)."""
    name, uses_row, rule = _RULES[index // len(_HOLDS)]
    hold_name, hold = _HOLDS[index % len(_HOLDS)]
    return "%s, %s" % (name, hold_name), rule, hold, uses_row
