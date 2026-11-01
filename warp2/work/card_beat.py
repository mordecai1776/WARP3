# WARP2/warp2/work/card_beat.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/card_beat.py
#  Used by   : warp2/run.py (go --continuous beats it and watches its own
#              silence), warp2/work/web_lane.py (the web lane ends when the
#              card lane is gone).
#  Uses      : warp2/record/heartbeat.py (BEAT_SECONDS, SILENT_SECONDS),
#              warp2/control/inside.py (requested heap census),
#              (given) warp2/work/web_lane.py WebKeeper.check, asked every beat,
#              stdlib faulthandler, threading.
#  Description:
#    The card lane's beat — the main runner saying "still here" from a side
#    thread — and its own stuck check: when the runner has been beating but
#    has written nothing to its journal for longer than the silence bound,
#    where every thread is gets written to state/diagnostics/stuck_stacks.txt,
#    once per silence, so a stall says exactly where it is.
#    An asked-for heap census runs on one separate daemon thread: inspecting
#    a large heap must not stop this beat or the web lane's keeper checks.
#  User intention (Andrew): "there should not be a time out just a check to
#    make sure it is still running" (2026-09-24). 2026-09-25: "go on make
#    improvements just make sure they can be proven to be better" — found that
#    morning: the runner went silent for 18 minutes with nothing to say where,
#    and the web lane carried on alone.
# ============================================================================
from __future__ import annotations

import faulthandler
import os
import threading
import time
from pathlib import Path

from warp2.util import atomic_write_bytes
from warp2.record.swallowed import noted


def beat_path(state) -> Path:
    """Intention: where the card lane's beat is kept."""
    return Path(state) / "lanes" / "card.beat"


def stacks_path(state) -> Path:
    """Intention: where a stall's thread stacks are written."""
    return Path(state) / "diagnostics" / "stuck_stacks.txt"


def _retire_stack_dump(state) -> None:
    """Keep a former latest dump as history, capped to ten incidents."""
    latest = stacks_path(state)
    if latest.is_file():
        archived = latest.with_name(f"stuck_stacks-{time.strftime('%Y%m%d-%H%M%S')}.txt")
        try:
            latest.replace(archived)
        except OSError:
            pass
    history = sorted(latest.parent.glob("stuck_stacks-*.txt"), key=lambda p: p.stat().st_mtime)
    for old in history[:-10]:
        try:
            old.unlink()
        except OSError:
            pass


def age(state) -> float | None:
    """Intention: seconds since the card lane last beat; None when there is no beat at all."""
    try:
        return max(0.0, time.time() - beat_path(state).stat().st_mtime)
    except OSError:
        return None


def gone(state) -> bool:
    """Whether the card lane was here and has stopped beating.

    Intention: a beat left behind and gone quiet is a card lane that died
    without cleaning up; no beat at all is one that stopped cleanly or never
    ran (a web lane started by hand), and that is not a reason to stop.
    """
    from warp2.record.heartbeat import SILENT_SECONDS
    seconds = age(state)
    return seconds is not None and seconds > float(SILENT_SECONDS)


class CardBeat:
    """The main runner's beat, and its watch on its own silence."""

    def __init__(self, state, moved=None, also=None) -> None:
        """Intention: `moved()` says when the runner last wrote to its journal (a time.time() value); `also()` is asked every beat too.

        `also` (2026-10-04): the web lane's keeper. Asked only between passes,
        a lane that ended during a long pass stayed down for the whole pass —
        found live: after a restart the web lane was not started for over 40
        minutes, the runner being inside one picture practice.
        """
        self.state = Path(state)
        self.moved = moved
        self.also = also
        self._stop = threading.Event()
        self._memory_thread = None
        self.dumped_for = None

    def _answer_memory(self) -> None:
        """Start one requested census without blocking liveness; later requests wait on disk."""
        if self._stop.is_set() or (self._memory_thread is not None and self._memory_thread.is_alive()):
            return
        if not (self.state / 'control' / 'memory.card.request').exists():
            return

        def answer():
            """Keep the existing report/request contract, including its failure reporting."""
            try:
                from warp2.control.inside import answer_memory
                answer_memory(self.state, 'card')
            except Exception as exc:
                noted('warp2/work/card_beat.py:CardBeat._answer_memory', exc)

        self._memory_thread = threading.Thread(target=answer, name='card-memory-census', daemon=True)
        self._memory_thread.start()

    def beat(self) -> None:
        """Intention: "still here", with which process it is."""
        path = beat_path(self.state)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(path, f"{os.getpid()} {time.time():.3f}\n".encode())

    def watch(self, now: float | None = None) -> bool:
        """Write the stacks once if the runner has been silent past the bound. Whether it wrote them.

        Intention: once per silence — a new silence (the runner moved, then
        went quiet again) is dumped again; one long silence is dumped once.
        """
        from warp2.record.heartbeat import SILENT_SECONDS
        if self.moved is None:
            return False
        try:
            last = float(self.moved())
        except Exception:
            return False
        now = time.time() if now is None else float(now)
        if now - last <= float(SILENT_SECONDS) or self.dumped_for == last:
            return False
        self.dumped_for = last
        path = stacks_path(self.state)
        path.parent.mkdir(parents=True, exist_ok=True)
        _retire_stack_dump(self.state)
        import tempfile
        with tempfile.TemporaryFile(mode="w+b", dir=path.parent) as out:
            out.write((f"the runner (process {os.getpid()}) has written nothing for "
                       f"{now - last:.0f} s; every thread, as it was at "
                       f"{time.strftime('%Y-%m-%d %H:%M:%S')}:\n\n").encode())
            faulthandler.dump_traceback(file=out, all_threads=True)
            out.flush()
            out.seek(0)
            atomic_write_bytes(path, out.read())
        return True

    def keep_beating(self) -> threading.Thread:
        """Intention: beat and watch every BEAT_SECONDS on a side thread until stop()."""
        from warp2.record.heartbeat import BEAT_SECONDS

        # A new sitting is proof that an older silence ended.  Remove the
        # previous dump before the first beat so the cockpit cannot present a
        # stale stack trace as the current runner's state.
        _retire_stack_dump(self.state)
        self.beat()
        try:
            if self.moved is not None:
                self.dumped_for = float(self.moved())
        except Exception:  # Intention: only the starting point for the first dump; watch() reads moved() again on every beat and steps past the same failure there.
            pass

        def beating():
            """Intention: the thread body: beat, watch, dispatch memory asks and run the extra job every
            BEAT_SECONDS until stopped.
            """
            while not self._stop.is_set():
                try:
                    self.beat()
                    self.watch()
                except OSError:
                    pass
                # Intention (2026-10-02): what this process holds, when asked
                # (warp2/control/inside.py) — dispatched here while main work
                # is busy, without making the heap walk stop liveness.
                try:
                    self._answer_memory()
                except Exception as exc:
                    noted("warp2/work/card_beat.py:CardBeat.keep_beating.beating", exc)
                if self.also is not None:
                    try:
                        self.also()
                    except Exception as exc:  # Intention: the beat never dies of what it was also asked; it says so.
                        print(f"card beat: {type(exc).__name__}: {exc}", flush=True)
                self._stop.wait(float(BEAT_SECONDS))

        thread = threading.Thread(target=beating, name="card-lane-beat", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        """Intention: stop beating and take the beat away — a clean end is not a death."""
        self._stop.set()
        try:
            beat_path(self.state).unlink()
        except OSError:
            pass
