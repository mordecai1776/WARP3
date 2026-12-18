# WARP3/warp2/nexus/control.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/control.py
#  Used by   : warp2/nexus/coins.py (serves), warp2/nexus/tests/; the work
#              lane between machines will ask may_direct before it sends work.
#  Uses      : warp2/nexus/levels.py (Standing, PERSONAL).
#  Description:
#    Levels of control, by the rules of the nexus layers plan (muse-99):
#    within a family the person's own nexus is in control — his intention is
#    law there — and it directs the nexuses layered above it and the golems
#    below; a nexus higher in the family directs the levels beneath it but
#    never the personal nexus; a golem directs nothing. Across families
#    nobody directs anybody: control does not funnel down past a family's
#    trust boundary. Serving is wider than directing: a family serves
#    itself, and across families a higher layer serves a lower one that asks.
#  User intention (Andrew, 2026-11-04 00:01): "the system recognizes levels of
#    control. The nexuses should be able to layer in levels."
# ============================================================================
"""Who may direct whom, and who serves whom."""
from __future__ import annotations

from warp2.nexus.levels import PERSONAL, Standing


def may_direct(asker: Standing, doer: Standing) -> bool:
    """Intention: only within one family; the personal nexus directs all of it, a higher nexus only what is beneath it."""
    if asker is None or doer is None or asker.family != doer.family or not asker.is_nexus():
        return False
    if asker.level == PERSONAL:
        return asker.machine != doer.machine
    return doer.level < asker.level and doer.level != PERSONAL


def serves(doer: Standing, asker: Standing) -> bool:
    """Intention: a family's machines serve each other as its control allows; across families only upward, by asking."""
    if asker is None or doer is None or asker.machine == doer.machine:
        return False
    if asker.family == doer.family:
        return may_direct(asker, doer) or may_direct(doer, asker)
    return doer.is_nexus() and doer.level > asker.level
