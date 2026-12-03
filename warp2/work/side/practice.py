# WARP3/warp2/work/side/practice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/practice.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/make/practice.py (turn), warp2/make/ledger.py,
#              warp2/work/side/step.py, warp2/work/side/practice_child.py
#              (EyeLevels, JudgeLevel, PracticeEyeInChild),
#              warp2/makers/judge_replay.py, warp2/work/side/asked_child.py
#              (put_down_picture_work).
#  Description:
#    The general training phase's practice: whatever needs training most, and
#    has something to practise on, is practised this turn.
#    BUILD_LOG (2026-11-05): when that is the Eye's part, it is practised in a
#    child process (practice_child.py), as every other step that opens the Eye
#    is, so the Eye's memory ends with the child; if the Eye had nothing to
#    practise, the runner goes on to the models and the gate rules as before.
#    BUILD_LOG 1466 (Andrew, 2026-11-08 20:44: "general practice"): the skills
#    table's needs are practised too - the Eye's judgement part in a child
#    (warp2/makers/judge_replay.py), games and code here (practise_skill.py).
#  User intention (Andrew, 2026-09-24): "have a system to what needs the most
#    training it should also look for what it needs to pratice on."
#    2026-11-05: "Let's do them all".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PracticeStep(Step):
    """Practice on the biggest need."""

    verb = "practice_what_is_weakest"
    target = "state:make"
    produced = ("state:make", "state:models")
    learning = True

    def child(self):
        """The Eye's practice as a child process runs it, or None to practise here.

        Intention (2026-11-05): measured that night, this step loaded the whole Eye inside the runner, ran ~48 min
        against its usual 8, and the runner grew 1.75 -> 4.19 GB. When the leading need is the Eye's, it goes to a
        child; anything else (models, gate rules) needs the runner's fleet and queue, and stays here. A stand-in with
        no state, or WARP3_PRACTICE_INLINE=1, runs it all here.
        """
        import os
        if os.environ.get("WARP3_PRACTICE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.make.ledger import make_ledger
        from warp2.work.side.practice_child import EyeLevels, PracticeEyeInChild
        loop = getattr(self.shared, "loop", None)
        store, fleet, ledger = getattr(loop, "store", None), getattr(loop, "fleet", None), make_ledger(self.shared.state)
        levels = EyeLevels.leading(self.shared.state, store, fleet, ledger)
        if levels:
            return PracticeEyeInChild(self.shared.state, levels)
        # Intention (BUILD_LOG 1466): the Eye's judgement part, when it is the biggest need, retaught in a child too.
        from warp2.makers.judge_replay import JudgeReplayInChild
        from warp2.work.side.practice_child import JudgeLevel
        level = JudgeLevel.leading(self.shared.state, store, fleet, ledger)
        return JudgeReplayInChild(self.shared.state, level) if level else None

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped (the child's save is newer); said in the thread; and when the Eye
        had nothing to practise, the rest practised here (models, gate rules)."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
        if isinstance(value, dict) and value.get("did") == "practised":
            self._tell(value)
            return
        self.practise_here(skip_kinds=("eye", "skill:judge"))

    def practise_here(self, skip_kinds=()) -> dict:
        """Intention: one practice turn in the runner; said in the thread."""
        from warp2.make.ledger import make_ledger
        from warp2.make.practice import turn
        loop = self.shared.loop
        said = turn(self.shared.state, getattr(loop, "store", None), getattr(loop, "fleet", None),
                    getattr(loop, "queue", None), make_ledger(self.shared.state), skip_kinds=skip_kinds,
                    root=getattr(self.shared, "root", None), loop=loop)
        if said["did"] == "practised":
            self._tell(said)
        return said

    def _tell(self, said: dict) -> None:
        """Intention: a practice turn said in the thread."""
        self.shared.tell(f"Practice on what needs it most ({said['area']}, need {said['need']:.2f}): "
                         + ", ".join(f"{k} {v}" for k, v in said.items()
                                     if k not in ("did", "area", "need", "in_child")))

    def body(self) -> dict:
        """Intention: one practice turn; said in the thread."""
        return self.practise_here()
