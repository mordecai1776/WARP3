# WARP3/warp2/work/side/mine_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/mine_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/mines/tests/test_a_part_of_the_eye_learns_from_both_mines.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/mines/lessons.py (what is
#              taught); warp2/work/side/asked_child.py (put_down_picture_work);
#              projects/behemoth_eye/eye/{warp_eye,turn_clock}.py - in the
#              child only.
#  Description:
#    THE WARP'S OWN STEP THAT TEACHES THE EYE WHAT THE MINES FIND. Each turn,
#    the readings neither mine has had taught yet are taught to one part of the
#    Eye - which mine it was, what was turned, which way it moved, and whether
#    it came out better (warp2/mines/lessons.py). It runs in a child process,
#    so the Eye it loads and the memory it uses end with the turn, and its
#    turn is one of the trainers' share, like the Eye's other lessons.
#    It is a learning step, so its share follows how well it is doing: the
#    part's held-back readings are what say that (`progress`).
#  User intention (Andrew, 2026-11-29 15:19): "we need to get a part of the eye
#    learning on both of them to internalize their results to the eye in case
#    we need them in the future." BUILD_LOG 2428.
# ============================================================================
"""The warp's step that teaches one part of the Eye what both mines have found."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


class MineLessonsInChild:
    """Intention: one turn of the mines' lessons as a callable of plain values, so it crosses into a child."""

    def __init__(self, root, state, seconds: float, most: int) -> None:
        """Intention: the warp's folder, its state, the turn's seconds and how many readings one lesson holds."""
        self.root, self.state, self.seconds, self.most = str(root), str(state), float(seconds), int(most)

    def __call__(self) -> dict:
        """Intention: the Eye read in the child, the waiting readings taught inside the turn's clock. With nothing
        waiting the Eye is not read at all - loading it to teach nothing is the whole cost of the turn for none of
        the good of it."""
        from warp2.mines.lessons import teach, waiting
        if not waiting(Path(self.root), Path(self.state)):
            return {"taught": 0, "won": 0, "lost": 0, "waiting": 0, "nothing_waiting": True, "in_child": True}
        from projects.behemoth_eye.eye.turn_clock import turn
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        warp = WarpEye.for_state(Path(self.state))
        with turn(max(self.seconds, 1e-6)):
            said = teach(warp, Path(self.root), Path(self.state), seconds=self.seconds, most=self.most)
        return {**said, "in_child": True}


class MineLessonsStep(Step):
    """Intention: teach the Eye what the mines found, a turn at a time."""

    verb = "learn_from_the_mines"
    # Intention (BUILD_LOG 2428, 2439): its seconds and how many readings one lesson holds come from `my_room()`
    # at the moment the turn starts, and it reads no Eye at all when nothing is waiting - so it fits any room.
    sizes_itself = True
    target = "component:eye"
    produced = ("state:models",)
    learning = True

    def level(self, value) -> float | None:
        """Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "includes how things are doing"): how good it is now -
        the share it answered right (right_after); its need for training is worked out from it (need.py)."""
        from warp2.work.side.need import measured_share
        return measured_share(value, "right_after")

    def progress(self, value) -> float | None:
        """Intention: how much the part got better on this turn's readings - what it answered right after the
        teaching against before it. Nothing taught, nothing learned: None, so the step keeps its old score."""
        if not isinstance(value, dict):
            return None
        before, after = value.get("right_before"), value.get("right_after")
        if isinstance(before, (int, float)) and isinstance(after, (int, float)):
            return max(0.0, float(after) - float(before))
        return None

    def body(self) -> dict:
        """Intention: the turn run here (a stand-in with no child, or a test); with nothing waiting the Eye is not
        read at all."""
        from warp2.mines.lessons import teach, waiting
        root, state = Path(self.shared.root), Path(self.shared.state)
        if not waiting(root, state):
            return {"taught": 0, "won": 0, "lost": 0, "waiting": 0, "nothing_waiting": True}
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        return teach(WarpEye.for_state(state), root, state, seconds=self._seconds(), most=self._most())

    def child(self):
        """Intention: the turn in a child, so the Eye it loads and its memory end with it; none for a stand-in."""
        if getattr(self.shared, "state", None) is None:
            return None
        return MineLessonsInChild(self.shared.root, self.shared.state, self._seconds(), self._most())

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest and has the room."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)

    def _seconds(self) -> float:
        """Intention: the turn's time - the trainers' own share, as the Eye's other lessons get."""
        from warp2.work.side.media_lessons import turn_seconds
        return turn_seconds(self)

    def _most(self) -> int:
        """Intention: how many readings one lesson holds - as many as the room this process may use allows, a
        piece of a reading being a handful of tags. Nothing is set: with more room, more readings a turn."""
        from warp2.room.mine import my_room
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; a lesson of one reading still teaches
            return 1
        # Intention: a megabyte of room for each reading taught in one lesson, measured against the pieces the
        # Eye holds while it trains on them; never fewer than one, so a turn always teaches something.
        return max(1, min(64, room // (1024 * 1024)))
