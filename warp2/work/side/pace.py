# WARP3/warp2/work/side/pace.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/pace.py
#  Used by   : warp2/work/side/media_lessons.py (ClipTime is this, for clips
#              taught and held clips read); warp2/work/side/asked.py
#              (AskedImageStep - the parts of a picture); warp2/work/side/
#              tests/test_a_turn_is_not_a_chunk.py.
#  Uses      : projects/behemoth_eye/eye/turn_clock.py (current - the turn this
#              work runs inside); (stdlib) time.
#  Description:
#    HOW LONG ONE PIECE OF WORK TAKES, AND WHETHER THE TURN HAS ONE MORE.
#    A step that does the same small thing over and over - a clip taught, a
#    part of a picture made - should do as many as its turn has time for and
#    stop there, so the lane's other steps get their turns. Measured
#    2026-11-30 and 2026-12-01: two steps that never asked ran far past their
#    turns (make_asked_image 8,008 s a turn against its ~900, over 73 turns),
#    and a lane of 55 steps took 65 hours to come round, so the steps at the
#    back ran once in two or three days.
#      * THE FIRST PIECE OF A TURN IS MEASURED APART. It pays for whatever
#        the turn had to get ready - a model loaded, a part made ready in a
#        child process - which is paid ONCE A TURN, not once a piece. Folded
#        into the pace it says a piece costs ten times what it does (the
#        media lessons' first learn took 184.6 s and its next 17.8 s).
#      * THE PACE IS WEIGHTED TO THIS TURN: once a piece has been measured
#        here, this turn's own pieces are the pace, because they were measured
#        on this machine as it is now. The kept mean over every turn stands in
#        only before that, and the warm-up only when nothing else is known.
#      * EXACT: a plain mean of what was measured. No chosen weight, no
#        chosen floor, no set number anywhere.
#  User intention (Andrew, project rules): "smooth. This is where nothing is
#    done in chunks. Everything is done at a gradient that can be weighted or
#    done by exact mathematical principal for the situation." A turn that runs
#    until its work is finished is a chunk; a turn that does what it has time
#    for and leaves the rest where it can be picked up is the gradient.
#    BUILD_LOG 2472 (the clips), 2479 (the picture parts).
# ============================================================================
"""How long one piece of a turn's work takes, and whether the turn has one more."""
from __future__ import annotations

import time


class Pace:
    """Intention: the measured seconds of one kind of repeated work, and whether the turn has time for one more."""

    def __init__(self, kept: dict, name: str) -> None:
        """Intention: the dict the measures live in (a step's own kept progress) and the name of this work; the
        kept mean and its warm-up are made there if they are not there yet."""
        self.kept_in = kept
        self.name = str(name)
        self.mean = kept.setdefault(self.name, {"n": 0, "mean": 0.0})
        self.warm = kept.setdefault(f"{self.name}_warming", {"n": 0, "mean": 0.0})
        self.this_turn: list = []
        # Intention (BUILD_LOG 2887): the warm-up piece of THIS turn, when there was one.
        self.warmed_now = None

    @staticmethod
    def _fold(held: dict, seconds: float) -> None:
        """Intention: one measurement folded into a kept count and mean, exactly."""
        held["n"] = int(held["n"]) + 1
        held["mean"] = float(held["mean"]) + (float(seconds) - float(held["mean"])) / held["n"]

    def measured(self, seconds: float, warming: bool = False) -> None:
        """Intention: one piece of work's seconds - into the warm-up mean when it paid for getting ready, else
        into the pace and into this turn's own measurements."""
        self._fold(self.warm if warming else self.mean, seconds)
        if warming:
            self.warmed_now = float(seconds)
        else:
            self.this_turn.append(float(seconds))

    def pace(self) -> float:
        """Intention: the seconds one more piece is expected to take - this turn's own pieces when there are any,
        else this turn's warm-up piece, else the kept mean over every turn, else what getting ready cost."""
        if self.this_turn:
            return sum(self.this_turn) / len(self.this_turn)
        # Intention (BUILD_LOG 2887): THIS TURN'S OWN WARM-UP PIECE BEFORE ANY OLD MEAN. A piece that paid for getting
        # ready costs at least what one more will, and it is today's cost. Measured 2026-12-11: every sound turn
        # taught only its warm-up clip, so the plain mean was never measured (n 0) and the pace fell back to the
        # warm-up mean over all turns, 926 s - made when a look took 15 minutes - while today's look took 24 s; the
        # turn never had "time for one more", and could never learn that it had.
        if self.warmed_now is not None:
            return self.warmed_now
        if int(self.mean["n"]) > 0:
            return float(self.mean["mean"])
        return float(self.warm["mean"])

    def one_more(self) -> bool:
        """Intention: whether the open turn has the time one more piece takes; with no turn open, no more."""
        from projects.behemoth_eye.eye.turn_clock import current
        clock = current()
        if clock is None or clock.deadline is None:
            return False
        return clock.deadline - time.monotonic() >= self.pace()

    def said(self) -> dict:
        """Intention: what a turn can say about its pace - rounded, for a step's report."""
        return {"seconds_a_piece": round(self.pace(), 1), "pieces_this_turn": len(self.this_turn),
                "seconds_warming": round(float(self.warm["mean"]), 1)}
