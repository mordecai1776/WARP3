# WARP2/warp2/room/wait.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/wait.py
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

    def wait_for(self, need: int, stop) -> dict:
        """{"room", "need", "waited", "fits", "halted"}: the bytes given once the need fits, or nothing more frees."""
        started = time.monotonic()
        reading = self.budget.reading(held=False)
        if int(need) <= reading["new"]:
            return {"room": reading["new"], "need": int(need), "waited": 0.0, "fits": True, "halted": False}
        reading = self.budget.reading()
        while int(need) > reading["new"]:
            if stop is not None and stop.raised():
                return {"room": 0, "need": int(need), "waited": round(time.monotonic() - started, 3), "fits": False,
                        "halted": True}
            self.sleep(self.every)
            before, reading = reading, self.budget.reading()
            if reading["new"] <= before["new"] and reading["held"] >= before["held"]:
                break
        return {"room": reading["new"], "need": int(need), "waited": round(time.monotonic() - started, 3),
                "fits": int(need) <= reading["new"], "halted": False}
