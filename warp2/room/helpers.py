# WARP3/warp2/room/helpers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/helpers.py
#  Used by   : warp2/pieces_book/many.py, warp2/pieces_book/parts.py, warp2/tags/dehydrated/kept_record.py (each
#              asks how many helper processes it may start), tests.
#  Uses      : warp2/room/budget.py (Budget), warp2/room/mine.py (_held_by_me); stdlib os.
#  Description:
#    HOW MANY HELPER PROCESSES FIT IN THE MEMORY THAT IS FREE. Work done side by side started as many helpers as
#    the machine has cores. Each helper is a whole new Python that loads what its parent loaded, so on this
#    machine a dozen helpers took about 5 GB the moment they started (seen 2026-11-27: the transfer's child held
#    5.3 GB within a minute; the door itself holds 0.7 GB). Here the count is set by memory as well: a helper is
#    reckoned to take what its parent holds now, and only as many are started as what a new piece of work may
#    take now can pay for. When not even one fits, the work is done in the process itself, with no helper.
#  User intention (Andrew, 2026-11-26 20:36): "the ram use should be adaptive ... it should not ever have to paws
#    for ram"; 2026-11-27 01:29: "Well fix it then". BUILD_LOG 2317.
# ============================================================================
"""As many helper processes as the cores, the jobs and the free memory all allow."""
from __future__ import annotations

import os


def helpers_that_fit(wanted: int, budget=None, mine=None) -> int:
    """Intention: how many helper processes may be started now - no more than wanted, than the machine's cores,
    or than the memory a new piece of work may take now pays for at one parent's size each. Nought means: do the
    work here, without helpers."""
    from warp2.room.budget import Budget
    from warp2.room.mine import _held_by_me
    most = max(0, min(int(wanted), os.cpu_count() or 1))
    each = _held_by_me() if mine is None else mine
    if not each:
        return most
    new = int((budget or Budget()).reading(held=False)["new"])
    return min(most, new // int(each))
