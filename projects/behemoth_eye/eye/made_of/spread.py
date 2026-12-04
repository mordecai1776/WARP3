# WARP3/projects/behemoth_eye/eye/made_of/spread.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/spread.py
#  Used by   : eye/made_of/door_form.py (a lesson's windows), eye/made_of/web_tags.py (the stretch an array's cut is
#              priced on); eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
#  Uses      : (stdlib) math.
#  Description:
#    A RUN CUT EVENLY, AND A FEW OF ITS PARTS TAKEN EVENLY - with no length set. A run is cut into as many
#    windows as a window is long (the whole root of its length); of many windows the whole root of them is taken,
#    evenly across the whole, so what is taken sees the start, the middle and the end and grows only slowly with
#    the run. One rule for a lesson's windows and for the stretch a big array's cut is priced on.
#  User intention (Andrew, project rule): no set numbers - "the design of the program itself is the limitation".
# ============================================================================
"""A run cut into root-many windows, and root-many of those taken evenly."""
from __future__ import annotations

import math


def windows(run) -> list:
    """Intention: the run in windows, as many windows as a window is long (the whole root of the count)."""
    if len(run) == 0:
        return []
    side = max(1, math.isqrt(len(run)))
    return [run[at:at + side] for at in range(0, len(run), side)]


def spread(items: list) -> list:
    """Intention: of many items, the whole root of them, taken evenly across the whole."""
    if not items:
        return []
    take = max(1, math.isqrt(len(items)))
    return [items[at * len(items) // take] for at in range(take)]
