# WARP3/warp2/room/lets_go.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/lets_go.py
#  Used by   : warp2/room/give_back.py (OwnMemory.give_back: before any wait), warp2/work/card_beat.py (every
#              beat: `moment`), projects/behemoth_eye/eye/relations/book.py (the relation tables it works out),
#              anything else that holds what it can get back.
#  Uses      : warp2/room/budget.py (Budget - one reading of the room); stdlib threading, weakref.
#  Description:
#    MEMORY THAT ADAPTS MOMENT TO MOMENT. A process holds two kinds of things: what it cannot lose, and what it
#    can get back - a table worked out from sums it still has, something read from a book that can be read again.
#    Whatever is of the second kind is told here (`hold`): what it is, how to size it, how to let it go. Then:
#      * every beat of a process (`moment`), the room is read; if the rest of the machine is owed more than is
#        free, what is held is let go - the largest first, only as much as is short - at once, in the middle of
#        whatever step is running;
#      * before a process would wait for memory, all of it is let go (give_back.py).
#    What was let go comes back by itself the next time it is asked for. Nothing here is a set number: what is
#    short is measured (budget.py), and what is let go is measured by the holder.
#  User intention (Andrew, 2026-11-26 20:36): "the ram use should be adaptive and all the models should all be
#    spread out like air llm it should not ever have to paws for ram"; 21:36: "The memory should be able to be
#    adaptive moment to moment".
# ============================================================================
"""What a process holds and can get back, let go the moment memory is short."""
from __future__ import annotations

import threading
import weakref


class Holding:
    """Intention: one thing held that can be got back - who holds it (not kept alive by this), what it is, how to
    size it and how to let it go."""

    def __init__(self, holder, size_of, let_go, what: str, calm: bool = False) -> None:
        """Intention: only a weak hold on the holder - telling of it here must not keep it in memory. `calm`: it
        may only be let go when the process is between pieces of work (not from the beat, in the middle of one)."""
        self.holder = weakref.ref(holder)
        self.size_of, self.let_go, self.what, self.calm = size_of, let_go, str(what), bool(calm)

    def size(self) -> int:
        """Intention: the bytes it holds now; 0 when the holder is gone or holds nothing."""
        holder = self.holder()
        try:
            return max(0, int(self.size_of(holder))) if holder is not None else 0
        except Exception:  # fault: ok - a holder that cannot be sized is counted as holding nothing; it is never let go blind
            return 0

    def release(self) -> int:
        """Intention: let go; the bytes it held."""
        holder = self.holder()
        held = self.size()
        if holder is None or held <= 0:
            return 0
        self.let_go(holder)
        return held


class Holdings:
    """Intention: everything this process holds that it can get back."""

    def __init__(self) -> None:
        """Intention: nothing told yet; one lock, since the beat's thread lets go while the work's thread holds."""
        self._all: list = []
        self._lock = threading.Lock()

    def hold(self, holder, size_of, let_go, what: str, calm: bool = False) -> None:
        """Intention: `holder` holds something it can get back: `size_of(holder)` its bytes now, `let_go(holder)`
        drops it. `calm`: letting it go is only safe between pieces of work (a network's learning state, which a
        step in the middle of learning is using) - it is let go before a wait, never from the beat."""
        with self._lock:
            self._all = [h for h in self._all if h.holder() is not None]
            self._all.append(Holding(holder, size_of, let_go, what, calm))

    def held(self) -> list:
        """Intention: (what, bytes) for everything held now that may go at any moment, largest first."""
        with self._lock:
            sized = [(h.what, h.size()) for h in self._all if not h.calm]
        return sorted([s for s in sized if s[1] > 0], key=lambda s: -s[1])

    def held_all(self) -> list:
        """Intention (BUILD_LOG 2912; Muse 3695): (what, bytes) for everything told here and still held, calm
        holdings too, largest first - after a give-back it names, kind by kind, what stayed."""
        with self._lock:
            sized = [(h.what, h.size()) for h in self._all]
        return sorted([s for s in sized if s[1] > 0], key=lambda s: -s[1])

    def let_go(self, need: int = 0, calm: bool = False) -> dict:
        """Intention: let go, largest first, until `need` bytes are let go (0: everything). With `calm` (the
        process is between pieces of work) the holdings that need calm go too; without it they are not even
        sized. {"freed", "let_go"}."""
        with self._lock:
            order = sorted([h for h in self._all if calm or not h.calm], key=lambda h: -h.size())
        freed, gone = 0, []
        for holding in order:
            if need and freed >= need:
                break
            got = holding.release()
            if got:
                freed += got
                gone.append((holding.what, got))
        return {"freed": freed, "let_go": gone}


HOLDINGS = Holdings()


def moment(budget=None, holdings: Holdings | None = None) -> dict:
    """Intention: one look, now. If the rest of the machine is owed more than is free, let go that much of what
    this process holds and can get back. {"short", "freed", "let_go"} in bytes - all nought when nothing was short."""
    from warp2.room.budget import Budget
    reading = (budget or Budget()).reading(held=False)
    short = max(0, int(reading["owed"]) - int(reading["free"])) if reading.get("free_known", True) else 0
    if short <= 0:
        return {"short": 0, "freed": 0, "let_go": []}
    done = (holdings or HOLDINGS).let_go(short)
    return {"short": short, "freed": done["freed"], "let_go": done["let_go"]}
