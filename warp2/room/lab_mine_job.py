# WARP3/warp2/room/lab_mine_job.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/lab_mine_job.py
#  Used by   : warp2/room/odd_jobs.py (JOBS - the list of odd jobs).
#  Uses      : warp2/room/odd_job.py (OddJob); warp2/room/mine.py (my_room -
#              the room this process may use now); projects/pop_growth_lab/
#              lab/mine.py (main, CAP) through the project path, in the child
#              the odd job already runs in; (stdlib) sys, time, pathlib.
#  Description:
#    THE LAB IS A MINE THE WARP DIGS. The lab looks for better settings for
#    the Eye's concept pairs: one changed setting at a time, read against the
#    current best on the Eye's own pairs, every reading kept, and what is
#    proven written where the Eye reads it. It was a side step, which is one
#    turn among fifty-five - it had had ONE turn in its life (12.7 hours
#    before this was written). As an odd job it is dug like the vault's mine:
#    a stretch at a time, in whatever memory is spare, going on from exactly
#    where the last stretch ended, and stopping at its next safe place when
#    the room is wanted. The side step stays as it is; whichever gets there
#    first does the next reading, and the mine's own record of readings keeps
#    them from doing the same one twice.
#    It sizes itself: one teaching is never longer than the stretch, and the
#    stretch is what the room this process may use allows - so it cannot take
#    the machine low (BUILD_LOG 2426).
#  User intention (Andrew, 2026-11-29 15:19): "The lab should be in the warp
#    now and be a mine." 2026-11-27 23:02: "make this lab a continued space to
#    mine for better configurations the future continuous improvement."
#    BUILD_LOG 2427.
# ============================================================================
"""The lab's mine, dug by the warp a stretch at a time in spare memory."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from warp2.room.odd_job import OddJob

# Intention: how long one stretch of digging lasts before the job looks at the room and the stop again - pace
# only; what is mined is the same whatever it is. A reading of the lab is one teaching, which ends when the
# network is at rest, so a stretch is not a cut: it is where the job comes back up for air.
STRETCH = 120.0   # fault: ok seconds between two looks at the room and the stop file


class DigTheLab(OddJob):
    """Intention: the lab's mine dug a stretch at a time while there is spare memory - the warp's own continuous
    search for better settings for the Eye's pairs."""

    name = "dig_the_lab"
    # Intention: it sizes its own work to the room at each moment, so whatever is spare is enough for it.
    adapts = True

    def waits(self, state) -> bool:
        """Intention: there is work while the lab is there and its mine has not said it is at its limit - and the
        runner is not running the same mine as a side step right now."""
        root = Path(state).parent
        if not (root / "projects" / "pop_growth_lab" / "lab" / "mine.py").is_file():
            return False
        from warp2.room.side_step_jobs import running_as_odd_job
        if running_as_odd_job(state, "mine_the_lab"):
            return False
        from warp2.record.kept_file import read_kept
        doing = read_kept(Path(state) / "lanes" / "continuous.now.json", dict) or {}
        return doing.get("doing") != "mine_the_lab"

    def work(self, state, stop, say) -> None:
        """Intention: stretch after stretch until the mine is at its limit or the stop is asked. Each stretch is
        as long as the room allows, and the cap on one teaching is the stretch itself, so nothing inside runs on
        after the job has been asked to stop."""
        root = Path(state).parent
        for folder in (root / "projects" / "behemoth_eye", root / "projects"):
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
        from pop_growth_lab.lab import mine
        while not stop():
            seconds = self._stretch()
            said = []
            done = mine.main(seconds, min(mine.CAP, seconds), say=said.append, steps=None, state=Path(state))
            for line in said[-3:]:
                say(str(line))
            readings = sum(1 for row in done if row.get("kind") in ("best", "reading"))
            won = [f"{row['setting']} = {row['value']!r}" for row in done if row.get("kind") == "won"]
            say(f"dig_the_lab: {readings} reading(s) in {seconds:.0f} s" + (f"; proven: {', '.join(won)}" if won else ""))
            if done and done[-1].get("kind") == "limit":
                say(f"dig_the_lab: the mine is at its limit - {done[-1].get('why')}")
                return

    @staticmethod
    def _stretch() -> float:
        """Intention: how long the next stretch digs - the usual stretch, cut short while the machine is tight, so
        the job comes back to look at the room sooner when there is little of it. Nothing is set: the share of the
        room this process may use is what decides."""
        from warp2.room.mine import my_room
        try:
            room = float(my_room())
        except Exception:  # fault: ok - the room cannot be read here; one plain stretch and it looks again
            return STRETCH
        # Intention: a gigabyte of room is a whole stretch; less room, a proportionally shorter one, never under a
        # second. The mine keeps every reading, so a short stretch loses nothing - it only looks up more often.
        return max(1.0, min(STRETCH, STRETCH * room / float(2 ** 30)))
