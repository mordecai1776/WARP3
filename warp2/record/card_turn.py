# WARP2/warp2/record/card_turn.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/card_turn.py
#  Used by   : warp2/record/supervisor.py (a step's child takes the warp's share of the card),
#              run_tests.py (the start gate asks for the card and holds it alone).
#  Uses      : warp2/record/heartbeat.py (SILENT_SECONDS: how old a mark may be before its holder is taken as gone);
#              stdlib itertools, os, threading, time, pathlib.
#  Description:
#    Who has the graphics card. Two kinds of user share it: the warp's own steps (many at once, one mark each,
#    state/locks/card/use.<pid>.<n>) and a start gate (one, alone, state/locks/card/gate.<pid>). A gate first
#    leaves a "wanted" mark; from then no new step starts; the gate waits until the steps already running end,
#    then holds the card alone and runs. A step writes its mark FIRST and then looks for a gate; a gate writes
#    "wanted" FIRST and then looks for steps. So two that start at the same moment always see one another, and
#    the step is the one that steps back. Every mark is kept fresh while it is held; a mark older than the
#    heartbeat's silence belongs to a holder that is gone and is not obeyed, so a crash never leaves the card shut.
#    Nothing is cut off and no time is set: the gate waits as long as the running steps take, a step waits as
#    long as the gate takes, and each says how long it waited and for whom.
#  User intention (Andrew): the start gate keeps the warp from going down on broken code; it must judge the code,
#    not the machine. BUILD_LOG 1470: a deploy's gate failed 7 tests on "CUDA error: out of memory" while the
#    warp's train_chat step and another deploy's gate were on the card. Muse-1517 found no rule on record for who
#    has the card during a gate, and backed the gate going first, the whole test run covered, the holder named.
# ============================================================================
"""Who has the graphics card: the warp's steps together, or one start gate alone."""
from __future__ import annotations

import itertools
import os
import threading
import time
from pathlib import Path

from warp2.record import heartbeat

# Intention: a child of a step that holds the card is part of that step; it does not ask again (it would wait for
# itself). The supervisor's child sets this, and the gate sets it for its pytest, so nothing under a holder waits.
INSIDE_ENV = "WARP2_CARD_TURN_HELD"

_COUNT = itertools.count(1)


def card_dir(state: Path) -> Path:
    """Intention: the one folder every holder writes its mark in."""
    return Path(state) / "locks" / "card"


def _silent() -> float:
    """Intention: read at the time of asking, so a test's shorter silence is the one obeyed."""
    return float(heartbeat.SILENT_SECONDS)


def _fresh(folder: Path, prefix: str, besides: Path | None = None) -> list:
    """Intention: the names of the marks with this prefix whose holder is still there (written within the silence).
    A mark that went away while it was being looked at is simply not there any more."""
    now = time.time()
    out = []
    if not folder.is_dir():
        return out
    for mark in folder.glob(prefix + "*"):
        if besides is not None and mark == besides:
            continue
        try:
            written = mark.stat().st_mtime
        except FileNotFoundError:
            continue
        if now - written <= _silent():
            out.append(mark.name)
    return sorted(out)


class _Mark:
    """One holder's mark, kept fresh by a quiet thread until it is let go.

    Intention: the smallest thing that says "I am here": a file whose time is renewed every quarter of the silence.
    It reads nothing and decides nothing.
    """

    def __init__(self, path: Path, says: str) -> None:
        """Intention: where the mark goes and the words written in it (who holds it, for a person reading)."""
        self.path = Path(path)
        self.says = says
        self._done = threading.Event()
        self._thread = None

    def put(self) -> "_Mark":
        """Intention: write the mark and start renewing it."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(f"{self.says}\npid {os.getpid()}\nsince {time.strftime('%Y-%m-%d %H:%M:%S')}\n",
                             encoding="utf-8")
        self._thread = threading.Thread(target=self._renew, name="card-turn-mark", daemon=True)
        self._thread.start()
        return self

    def _renew(self) -> None:
        """Intention: renew the mark's time while it is held; a renewal that cannot be written is tried again."""
        while not self._done.wait(max(_silent() / 4.0, 0.01)):
            try:
                os.utime(self.path)
            except FileNotFoundError:
                self.path.write_text(f"{self.says}\npid {os.getpid()}\n", encoding="utf-8")
            except OSError as exc:  # a held file (sync, scan) is renewed at the next turn; said once here
                print(f"[card turn] could not renew {self.path.name}: {exc}", flush=True)

    def take_away(self) -> None:
        """Intention: stop renewing and remove the mark; a mark already gone is already let go."""
        self._done.set()
        if self._thread is not None:
            self._thread.join(timeout=_silent())
        self.path.unlink(missing_ok=True)


class CardTurn:
    """The card's two kinds of user, in one place.

    Intention: the warp's steps share the card; a gate has it alone; a gate that asks is let in once the running
    steps end, and no new step starts while it waits or runs.
    """

    def __init__(self, state: Path, every: float = 0.0) -> None:
        """Intention: the state folder whose locks/card holds the marks; `every` is how often a waiter looks again
        (the heartbeat's beat when not given)."""
        self.folder = card_dir(state)
        self.every = float(every or heartbeat.BEAT_SECONDS)

    # -- what is there --------------------------------------------------------

    def steps(self, besides: Path | None = None) -> list:
        """Intention: the warp steps on the card now."""
        return _fresh(self.folder, "use.", besides)

    def gates(self, besides: Path | None = None) -> list:
        """Intention: a gate that is waiting for the card or holding it."""
        return _fresh(self.folder, "wanted.", besides) + _fresh(self.folder, "gate.", besides)

    # -- a warp step ----------------------------------------------------------

    def step(self, verb: str, stop=None) -> tuple:
        """Take the warp's share of the card for one step.

        Intention: returns (mark, seconds waited, the gates waited for). The mark is put first and then the gates
        are looked at; with a gate there, the mark is taken away again and the step waits, so a gate is never
        joined by a step that started beside it. `stop` (with .raised()) ends the wait: then the mark is None.
        Inside a holder (INSIDE_ENV) nothing is taken and nothing waited for.
        """
        if os.environ.get(INSIDE_ENV):
            return None, 0.0, []
        started = time.monotonic()
        waited_for: list = []
        while True:
            mark = _Mark(self.folder / f"use.{os.getpid()}.{next(_COUNT)}", f"warp step {verb}").put()
            gates = self.gates()
            if not gates:
                return mark, round(time.monotonic() - started, 3), waited_for
            mark.take_away()
            waited_for = sorted(set(waited_for) | set(gates))
            while self.gates():
                if stop is not None and stop.raised():
                    return None, round(time.monotonic() - started, 3), waited_for
                time.sleep(self.every)

    # -- a start gate ---------------------------------------------------------

    def gate(self, who: str, say=None) -> tuple:
        """Take the card alone for a start gate.

        Intention: returns (mark, seconds waited, the steps and gates waited for). "wanted" is put first, so no
        new step starts; then the gate waits for the steps already on the card, and for another gate, to end.
        Two gates that ask together both see each other's "wanted"; the one whose name sorts first goes, and the
        other waits for it. `say` hears one line when the wait starts and one when it ends.
        """
        started = time.monotonic()
        wanted = _Mark(self.folder / f"wanted.{os.getpid()}.{next(_COUNT)}", f"start gate {who}").put()
        waited_for: list = []
        try:
            while True:
                others = [g for g in self.gates(besides=wanted.path) if g.startswith("gate.") or g < wanted.path.name]
                busy = self.steps() + others
                if not busy:
                    break
                if not waited_for and say is not None:
                    say(f"card turn: waiting for {', '.join(busy)} to end before the gate runs")
                waited_for = sorted(set(waited_for) | set(busy))
                time.sleep(self.every)
            held = _Mark(self.folder / f"gate.{os.getpid()}.{next(_COUNT)}", f"start gate {who}").put()
        finally:
            wanted.take_away()
        seconds = round(time.monotonic() - started, 3)
        if waited_for and say is not None:
            say(f"card turn: the gate has the card after {seconds:.0f} s")
        return held, seconds, waited_for
