# WARP3/warp2/work/lanes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/lanes.py
#  Used by   : warp2/work/loop.py (Loop.lane — can_do, pass_once and run ask it
#              what this process may do), warp2/work/side/turns.py (which side
#              steps this process takes), warp2/work/sources.py through the
#              loop (which kinds are derived), warp2/web_lane.py (the web
#              lane's process beats here).
#  Uses      : warp2/record/heartbeat.py (SILENT_SECONDS, BEAT_SECONDS — the
#              same rule every child already lives by); stdlib os, threading,
#              time, pathlib.
#  Description:
#    Two lanes, each its own process. The card lane is the loop as it always
#    was: building, testing, models, training, the Eye. The web lane does the
#    work that only needs the web and the processor: research items, raising
#    new questions, and the dataset search. While the web lane is alive (its
#    beat file changed within the silence bound) the card lane leaves that
#    work to it; when the beat goes stale the card lane takes it back by
#    itself, so nothing waits on a lane that died.
#  User intention (Andrew):
#    2026-09-24: "plan it out first and make sure that it will work and be the
#    best that can be done" — then "ya go on and do so". Research had asked
#    108 questions and answered 6, waiting behind training on the card.
# ============================================================================
from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from warp2.record.swallowed import noted

# Intention: the work kinds the web lane owns — research needs only the web.
WEB_KINDS = ("research",)

# Intention: the side steps and quiet-time reads the web lane owns: the
# dataset search, raising new questions, and pulling labelled pictures.
WEB_STEPS = ("refine_datasets", "read_while_quiet", "read_the_frontier",
             # Intention (Andrew, 2026-10-03: "can we speed that up"): labelled
             # pictures for what a person waits on, pulled between rounds.
             "pull_pictures",
             # Intention (Andrew, 2026-10-28; BUILD_LOG 868): datasets for the
             # concept pairs are searched for in the web lane, not the runner.
             "feed_concept_datasets")


class WebBeat:
    """The web lane's beat: a file it touches while it runs.

    Intention: a check that it is still running, not a timeout on its work —
    Andrew, 2026-09-24: "there should not be a time out just a check to make
    sure it is still running."
    """

    def __init__(self, state_dir) -> None:
        """Intention: keep the path of the web lane's beat file and the flag that stops the beat thread."""
        self.path = Path(state_dir) / "lanes" / "web.beat"
        self._stop = threading.Event()

    def beat(self) -> None:
        """Intention: say "still here", with who, so a person can see which process it is."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(f"{os.getpid()} {time.time():.3f}\n", encoding="utf-8")

    def age(self) -> float:
        """Intention: seconds since the last beat; no beat ever is forever."""
        try:
            return max(0.0, time.time() - self.path.stat().st_mtime)
        except OSError:
            return float("inf")

    def alive(self) -> bool:
        """Intention: alive = beat within the silence bound every child lives by."""
        from warp2.record.heartbeat import SILENT_SECONDS
        return self.age() <= float(SILENT_SECONDS)

    def keep_beating(self) -> threading.Thread:
        """Beat every BEAT_SECONDS on a side thread until `stop`.

        Intention: the beat says the PROCESS is there, even while one research
        answer reads a slow site; a process that is gone stops beating.
        """
        from warp2.record.heartbeat import BEAT_SECONDS

        def beating():
            """Intention: the thread body: touch the beat and answer memory asks every BEAT_SECONDS until stopped."""
            while not self._stop.is_set():
                try:
                    self.beat()
                except OSError:
                    pass
                # Intention (2026-10-02): what this process holds, when asked
                # (warp2/control/inside.py), from the beat thread.
                try:
                    from warp2.control.inside import answer_memory
                    answer_memory(self.path.parent.parent, "web")
                except Exception as exc:
                    noted("warp2/work/lanes.py:WebBeat.keep_beating.beating", exc)
                # Intention (BUILD_LOG 2296; Andrew 2026-11-26 21:36: memory "adaptive moment to moment"): the web
                # lane looks at the room every beat too, on a thread of its own (warp2/work/card_beat.py
                # _room_moment) - it was left out at first, and only the runner looked.
                looking = getattr(self, "_room_look", None)
                if looking is None or not looking.is_alive():
                    from warp2.work.card_beat import _room_moment
                    self._room_look = threading.Thread(target=_room_moment, name="web-room-moment", daemon=True)
                    self._room_look.start()
                self._stop.wait(float(BEAT_SECONDS))

        thread = threading.Thread(target=beating, name="web-lane-beat", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        """Intention: stop beating and take the beat away, so the card lane takes the work back at once."""
        self._stop.set()
        try:
            self.path.unlink()
        except OSError:
            pass


class Lane:
    """What one process may do: the card lane or the web lane."""

    def __init__(self, name: str, state_dir) -> None:
        """Intention: keep this process's lane name and the web beat it reads or writes."""
        self.name = str(name)
        self.beat = WebBeat(state_dir)

    @property
    def web(self) -> bool:
        """Intention: this process is the web lane."""
        return self.name == "web"

    @property
    def card(self) -> bool:
        """Intention: this process is the card lane (the loop as it always was)."""
        return not self.web

    def _owns(self, name: str, owned: tuple) -> bool:
        """Intention: the web lane owns only its own; the card lane owns the rest, and the web's too when it is gone."""
        if self.web:
            return name in owned
        return name not in owned or not self.beat.alive()

    def takes_kind(self, kind: str) -> bool:
        """Intention: may this process take a work item of this kind now."""
        return self._owns(str(kind or ""), WEB_KINDS)

    def takes_step(self, verb: str) -> bool:
        """Intention: may this process run this side step or quiet-time read now."""
        return self._owns(str(verb or ""), WEB_STEPS)
