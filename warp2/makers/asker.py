# WARP3/warp2/makers/asker.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/makers/asker.py
#  Used by   : warp2/work/side/{games,game_work,make_code}.py,
#              warp2/makers/practise_skill.py, the tests beside them.
#  Uses      : the loop's fleet (warp2/models/fleet.py: names, choose, ask).
#  Description:
#    HOW A MAKER ASKS A MODEL. `ask(prompt) -> text`, one model the fleet
#    chooses for that kind of work each time it is asked ("build" for writing
#    code and reading games, as models.json names the kinds). No fleet, or no
#    model willing to take that kind of work, is None - the maker then does
#    what it can without a model and says so.
#    Every ask is put on the fleet's record for that model and kind (BUILD_LOG
#    2146): an answer that comes back empty - nothing usable came through the
#    tag door - counts as not answered, so a model that keeps giving nothing
#    cools for that work (its circuit opens after 3 in a row, with a probe
#    every fifth turn) and the fleet's choice moves to one that answers.
#  User intention (Andrew, 2026-11-08 23:40): "Build the whole system."
#    (BUILD_LOG 1466.) Andrew 2026-10-16: get everything in working order.
# ============================================================================
"""One way for every maker to ask the fleet's chosen model."""
from __future__ import annotations

import time


def model_asker(loop, kind: str):
    """Intention: `ask(prompt) -> text` from the loop's fleet for this kind of work; None when no model takes it."""
    fleet = getattr(loop, "fleet", None)
    if fleet is None or not fleet.names(kind):
        return None

    def ask(prompt: str) -> str:
        """Intention: the model the fleet chooses for this kind of work, asked once; "" when none is chosen."""
        name = fleet.choose(kind)
        if not name:
            return ""
        began = time.monotonic()
        said = str(fleet.ask(name, prompt) or "")
        _on_record(fleet, name, kind, said, time.monotonic() - began)
        return said
    return ask


def _on_record(fleet, name: str, kind: str, said: str, seconds: float) -> None:
    """Intention: the ask on the fleet's record - an empty answer is not answered; never stops the answer."""
    record = getattr(fleet, "record", None)
    if record is None:
        return
    try:
        if said.strip():
            record(name, kind, answered=True, accepted=None, seconds=seconds)
        else:
            record(name, kind, answered=False, accepted=None, seconds=seconds)
    except Exception as exc:  # noqa: BLE001 - the record must never be what stops an answer reaching its maker
        from warp2.record.swallowed import noted
        noted("warp2/makers/asker.py:_on_record", exc)
