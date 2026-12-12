# WARP3/warp2/room/wait.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/wait.py
#  Used by   : warp2/record/supervisor.py (before each step's child starts).
#  Uses      : warp2/room/budget.py; warp2/work/memory_gate.py (CHECK_SECONDS:
#              how often the free memory is looked at while waiting).
#  Description:
#    A step waits until what it needs (its measured peak) fits in what a new
#    piece of work may take now, then is given ALL of that as its room - the
#    fence is the room, not the guess. It waits only while the room is getting
#    bigger (the WARP's other work giving memory back, or another program
#    closing); when a look shows no change toward it fitting, it starts fenced
#    to what there is and says it did not fit, so it can be split. A step never
#    measured starts at once with the room there is. ALL_STOP ends the wait.
#    (BUILD_LOG 2282) The kept look also says free_known and free_from.
#    (BUILD_LOG 2276) Every answer carries the last reading it was decided on
#    ("reading": free, owed, held, new), so a refusal can say why from the
#    same look, not from a later one.
#    (BUILD_LOG 2458) A STEP THAT SIZES ITS OWN WORK DOES NOT WAIT AT ALL:
#    `room_there_is` gives it the room there is this moment, and its body takes
#    a piece that fits and asks again. Waiting is for a step that needs a lump
#    before it can start.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to. That way when it is on a bigger or smaller machine it can
#    still run." (BUILD_LOG 1481.)
# ============================================================================
"""A step waits for its measured need to fit, then is given the room there is."""
from __future__ import annotations

import time


class RoomWait:
    """Waits for a need to fit the room, and says what room was given."""

    def __init__(self, budget=None, sleep=time.sleep, every: float | None = None) -> None:
        """Intention: the budget to read, and how often to look again while waiting."""
        from warp2.room.budget import Budget
        from warp2.work.memory_gate import CHECK_SECONDS
        self.budget = budget or Budget()
        self.sleep = sleep
        self.every = CHECK_SECONDS if every is None else float(every)

    def room_there_is(self) -> dict:
        """{"room", "need", "waited", "fits", "halted", "reading"}: the room there is right now, with no waiting
        at all and nothing refused.

        Intention (Andrew, 2026-11-29 19:00: "it should adapt to what is there with what it is doing"; BUILD_LOG
        2458): a step that sizes its own work to the room has nothing to wait for - whatever there is, it takes
        a piece that fits and asks again (warp2/room/mine.py my_room). So it is handed the room there is, even
        when that is almost nothing: then it crawls, which is work, where waiting is not.
        """
        reading = self.budget.reading(held=False)
        return {"room": max(0, int(reading["new"])), "need": 0, "waited": 0.0, "fits": True, "halted": False,
                "reading": _kept(reading)}

    def wait_for(self, need: int, stop) -> dict:
        """{"room", "need", "waited", "fits", "halted", "reading"}: the bytes given once the need fits, or nothing
        more frees, and the look it was decided on."""
        started = time.monotonic()
        reading = self.budget.reading(held=False)
        if int(need) <= reading["new"]:
            return {"room": reading["new"], "need": int(need), "waited": 0.0, "fits": True, "halted": False,
                    "reading": _kept(reading)}
        reading = self.budget.reading()
        while int(need) > reading["new"]:
            if stop is not None and stop.raised():
                return {"room": 0, "need": int(need), "waited": round(time.monotonic() - started, 3), "fits": False,
                        "halted": True, "reading": _kept(reading)}
            self.sleep(self.every)
            before, reading = reading, self.budget.reading()
            if reading["new"] <= before["new"] and reading["held"] >= before["held"]:
                break
        return {"room": reading["new"], "need": int(need), "waited": round(time.monotonic() - started, 3),
                "fits": int(need) <= reading["new"], "halted": False, "reading": _kept(reading)}


def _kept(reading: dict) -> dict:
    """Intention: the parts of one look that decide the room (bytes), kept beside the answer made from it."""
    kept = {name: int(reading.get(name, 0)) for name in ("free", "owed", "held", "new")}
    kept.update({"free_known": reading.get("free_known", True), "free_from": reading.get("free_from")})
    # Intention (BUILD_LOG 2900): whom the owed part is kept for travels with the look that used it.
    if isinstance(reading.get("owed_to"), dict):
        kept["owed_to"] = dict(reading["owed_to"])
    return kept
