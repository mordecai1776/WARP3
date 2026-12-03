# WARP3/warp2/room/store_step_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/store_step_jobs.py
#  Used by   : warp2/room/side_step_jobs.py (BODIES: the side steps that need the store, done as odd jobs).
#  Uses      : warp2/store/store.py (Store, store_home), warp2/work/side/step.py (the step it is handed),
#              projects/behemoth_eye/eye/turn_clock.py (TurnClock, inside); stdlib pathlib, time.
#  Description:
#    A SIDE STEP THAT NEEDS THE STORE, DONE OUTSIDE THE RUNNER. The side steps done as odd jobs so far needed only
#    the state folder. Some steps need the knowledge graph as well and nothing else of the runner - no models, no
#    card. Here such a step is given what it reads of the runner's shared things (the state folder, the tree, a
#    loop that holds the store, a way to say a line), with a store opened for the turn and closed after it, so the
#    step's own body runs unchanged in spare memory.
#  Seen (2026-12-02, 48 hours of receipts): the 32 side steps that are not training had 46 turns between them in
#    the runner - about one turn each every 34 hours. The warp's own notes and the combining had none.
#  User intention (Andrew, 2026-12-02 16:50): "then get started and do them all" - the layers proven on the live
#    store, the papers on the shelf written in, and steps not waiting a day behind slow ones.
#    (2026-11-26 23:26): "do odd jobs that would be done other places".
# ============================================================================
"""Side steps that need only the state folder and the store, given what they need to run outside the runner."""
from __future__ import annotations

import time
from pathlib import Path

from projects.behemoth_eye.eye.turn_clock import TurnClock, inside


class FirstWriteSeen:
    """Intention (BUILD_LOG 2543): the store, with the moment its first write landed kept. Measured 2026-12-02 on the
    live store, twice: a process that has just opened the store reads at once (1 to 3 s) and pays 72 to 120 s for
    its FIRST write; every write after takes about a third of a second. Everything else is the store's own."""

    def __init__(self, store, clock=time.monotonic) -> None:
        """Intention: the store it stands in front of; no write has landed yet."""
        self._store, self._clock, self.landed = store, clock, None

    def assert_fact(self, *args, **more):
        """Intention: the store's own write, and when the first one came back."""
        key = self._store.assert_fact(*args, **more)
        if self.landed is None:
            self.landed = self._clock()
        return key

    def __getattr__(self, name):
        """Intention: every other thing asked of it is the store's."""
        return getattr(self._store, name)


class WarmTurn(TurnClock):
    """Intention (BUILD_LOG 2543): A TURN COUNTED FROM THE FIRST WRITE, AND ENDED AT ONCE BY THE ODD JOB'S STOP.
    A turn counted from the start was spent on the first write: on 2026-12-02 a 66 s turn wrote ONE note of 14,776
    and a 9 s turn kept one paper of 1,324. Until the first write lands the turn has no end of its own (only the
    stop the keeper of the odd jobs asks for - memory short, or a job higher on the list has work); from then it
    has the seconds it was given."""

    def __init__(self, seen: FirstWriteSeen, seconds, stop=None) -> None:
        """Intention: no end yet; the seconds to give once the store is warm; the odd job's stop."""
        super().__init__(None)
        self._seen, self._given, self._stop = seen, seconds, stop
        self._opened = time.monotonic()

    def _begin_when_warm(self) -> None:
        """Intention: the first time the first write is seen to have landed, the turn's seconds begin."""
        if self.deadline is None and self._seen.landed is not None and self._given:
            # Intention (BUILD_LOG 2543): THE WORK IS GIVEN AT LEAST AS LONG AS GETTING READY TOOK. Measured
            # 2026-12-02: the papers' turn is 9 s (its mean in the runner, where the store is warm) and getting
            # ready took about 90 s here, so one paper was kept for every 99 s. With the turn no shorter than the
            # warming, at least half of every run is work - by what this run itself measured, no number chosen.
            warming = self._seen.landed - self._opened
            TurnClock.__init__(self, max(float(self._given), warming))

    def left(self):
        """Intention: before the first write, the whole of what it will be given; after, what is left of it."""
        self._begin_when_warm()
        if self.deadline is None:
            return float(self._given) if self._given else None
        return super().left()

    def over(self) -> bool:
        """Intention: stopped by the keeper, or warm and out of its seconds."""
        if self._stop is not None and self._stop():
            return True
        self._begin_when_warm()
        return super().over()


class LoopStandIn:
    """Intention: what a store-only step reads of the loop - the store, and no fleet (a step that needs models
    says so itself and does nothing)."""

    def __init__(self, store) -> None:
        """Intention: hold the store opened for this turn."""
        self.store, self.fleet = store, None


class SharedStandIn:
    """Intention: what a store-only step reads of the runner's shared things."""

    def __init__(self, state, store, say) -> None:
        """Intention: the state folder, the tree it is in, the loop stand-in, and where a told line goes."""
        self.state = Path(state)
        self.root = self.state.resolve().parent
        self.loop = LoopStandIn(store)
        self._say = say

    def tell(self, said: str, **fields) -> None:
        """Intention: a line the step tells goes to the odd job's own voice (its log), not the Action Centre -
        the thread is the runner's to write."""
        self._say(str(said))


def _open(state):
    """Intention: the live store, opened by this process for one turn (writes are serialised by the store's own
    lock, as they are for the web lane)."""
    from warp2.store.store import Store, store_home
    return Store(store_home(Path(state)))


class StoreStepBody:
    """Intention: one turn of a store-only side step - open the store, run the step as the runner would, close."""

    # Intention (BUILD_LOG 2543): the odd job hands this body its seconds and its stop, and does not open a turn
    # round it (warp2/room/side_step_jobs.py SideStepJob.work) - the turn begins when the store is warm.
    keeps_its_own_turn = True

    def __init__(self, step_class, state, say=print, open_store=_open) -> None:
        """Intention: which step, where the state is, where its told lines go, and how the store is opened (a
        test hands its own)."""
        self.step_class, self.state, self.say, self.open_store = step_class, Path(state), say, open_store

    def __call__(self, seconds=None, stop=None) -> dict:
        """Intention: the step's own answer, inside a turn that begins at the store's first write; the store is
        closed whatever happens."""
        store = self.open_store(self.state)
        seen = FirstWriteSeen(store)
        try:
            with inside(WarmTurn(seen, seconds, stop)):
                return self.step_class(SharedStandIn(self.state, seen, self.say))()
        finally:
            store.close()
