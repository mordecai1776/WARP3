# WARP2/warp2/settings.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/settings.py
#  Used by   : warp2/record/bounds.py, warp2/record/deadline.py, and every
#              other module that has a number a user may set.
#  Uses      : stdlib os.
#  Description:
#    The one way a setting is read: a user override from the environment, a
#    default, and a floor appropriate to what the number MEANS.
#  User intention (Andrew):
#    Adaptive — "other than those set by the user" is the whole exception, so
#    every number in the tree either derives from measurement or comes through
#    here. Built after a real mistake: the byte-cap reader, which floors at 256
#    because a 4-byte journal cap is meaningless, was reused for a count of
#    seconds and silently turned a 30-second floor into 256. A floor belongs to
#    the KIND of number, so the kind is now an argument.
# ============================================================================
from __future__ import annotations

import os


# Intention: read one setting. `minimum` is the floor for this kind of number —
# bytes floor at 256 because a smaller cap records nothing, a multiplier floors
# at 1 because a smaller one means "cancel before you start". Unset, empty and
# unparseable all fall back to the default rather than raising, because a
# mistyped environment variable must not stop the system from running.
def number(name: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(os.environ.get(name, "") or default))
    except ValueError:
        return max(minimum, default)


# Intention: the same, for a number that is a proportion or a rate rather than a
# count — kept separate so an integer setting can never be silently rounded from
# a float the user meant.
def fraction(name: str, default: float, minimum: float = 0.0) -> float:
    try:
        return max(minimum, float(os.environ.get(name, "") or default))
    except ValueError:
        return max(minimum, default)
