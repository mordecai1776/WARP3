# WARP3/warp2/work/side/chat.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/chat.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/progress.py
#              (ChatStep.level).
#  Uses      : warp2/chat_learning/learning.py (ChatLearning),
#              projects/behemoth_eye/eye/warp_eye.py (WarpEye — the WARP's
#              one Eye), warp2/research/look.py (web_fetcher),
#              warp2/work/side/step.py, warp2/work/side/shared.py,
#              warp2/work/side/chat_child.py (ChatInChild — the turn in a child),
#              warp2/work/side/asked_child.py (put_down_picture_work).
#  Description:
#    One turn of the chat's learning (warp2/chat_learning): the real chat
#    turns waiting are acted out again, one scenario is acted out by the
#    models (from datasets, or made up), every answer is tagged by every
#    other model, the Eye learns from it, and the Eye is saved. It is
#    practice, so its share of the machine follows competence. The web is
#    only reached from a running loop; a step run on its own does not.
#    (2026-11-02, BUILD_LOG 1078) The turn runs in a child process
#    (warp2/work/side/chat_child.py), as train_eye does, on the seconds the
#    runner measured; WARP3_CHAT_INLINE=1 runs it here.
#  User intention (Andrew, 2026-09-20): "Lets make the learning system for
#    the chat. We need to make a simulation with the other models for it."
# ============================================================================
from __future__ import annotations

import time

from warp2.work.side.step import Step


class ChatStep(Step):
    """One turn of the chat's learning."""

    verb = "train_chat"
    target = "component:eye"
    produced = ("state:chat_learning", "state:models")
    learning = True

    def __init__(self, shared) -> None:
        """Intention: from here, the machine's own clock — what it spends between this step's turns."""
        super().__init__(shared)
        self._since = time.monotonic()
        # Intention (BUILD_LOG 1078): the seconds the runner measured, when this turn runs in a child; None here.
        self.given = None

    def _earned(self) -> float:
        """How long this turn may teach: its share of the time the machine has run since the last one.

        Intention (2026-10-15, fix 7.5): THE SAME RULE AS THE EYE'S TURN
        (warp2/work/side/eye.py `_earned`). The chat's teaching had no time
        limit: one turn's tensegrity maps ran over 10 minutes in the runner.
        The share is handed over by the turns (warp2/work/side/turns.py _run);
        a step run on its own has the whole time.
        """
        # Intention (BUILD_LOG 1078): in a child, the seconds the runner measured are the turn (as eye.py `_earned`).
        if self.given is not None:
            return max(0.0, float(self.given))
        # Intention (BUILD_LOG 929): and no more than one turn (eye.py `_earned` — the gap has no top).
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        return min(float(UNTRAINED_TURN_SECONDS),
                   max(0.0, time.monotonic() - self._since) * float(getattr(self, "share", 1.0) or 1.0))

    def body(self) -> dict:
        """Intention: the models act, tag and teach; the Eye is saved; what happened is said."""
        from projects.behemoth_eye.eye.warp_eye import WarpEye
        from warp2.chat_learning.learning import ChatLearning
        loop = getattr(self.shared, "loop", None)
        look = None
        if loop is not None:
            try:
                from warp2.research.look import web_fetcher as look
            except Exception:
                look = None
        warp = WarpEye.for_state(self.shared.state)
        earned = max(self._earned(), 1e-6)
        # Intention (BUILD_LOG 1001): the chat's turn, and every look the Eye takes inside it, ends at the turn's end
        # (eye/turn_clock.py). Measured 2026-10-30: a train_chat turn ran 72 minutes for four words taught.
        # Intention (BUILD_LOG 2714): the turn is also opened on the process's own turn clock (eye/turn_clock.py), which
        # is what the chat's lessons read to share their time (chat_learning/even_share.py) and to stop their looks
        # (eye/lesson_look.py TurnLeft). Only the Eye's clock was set, so live they saw no turn at all: the looks
        # took the whole turn and the Eye was given no time to learn to say anything (measured in a test 2026-12-06:
        # looks 302 s of 300, saying 0.3 s).
        from projects.behemoth_eye.eye.turn_clock import turn
        with turn(earned), warp.eye.within(earned):
            said = ChatLearning(self.shared.state, getattr(loop, "fleet", None), warp, look, seconds=earned).turn()
        # Intention: the next turn is given what the machine spends from here.
        self._since = time.monotonic()
        if "why" in said:
            return said
        # Intention (BUILD_LOG 1948; Codex-511): the save's start, total seconds and each part's seconds go in this
        # turn's receipt, so a long save shows which file write took the time (eye/save_phases.py).
        from datetime import datetime, timezone
        began, clock = datetime.now(timezone.utc).isoformat(), time.monotonic()
        warp.save()
        phases = dict(getattr(warp, "save_phases", None) or {})
        said["save"] = {"started": began, "seconds": round(time.monotonic() - clock, 3),
                        "written": bool(phases), "phases": phases,
                        # Intention (BUILD_LOG 1950; Codex-512): the mix work inside "hierarchy", per side, apart.
                        "mixes": dict(getattr(warp, "save_mixes", None) or {})}
        if said.get("chat_turn") is not None:
            from warp2.chat_learning.turns import ChatTurns
            ChatTurns(self.shared.state).complete(said["chat_turn"])
        taught = sum(len(a["taught"]) for a in said["acted"])
        eye = said["standing"].get("eye", {}).get("held", {})
        held = f"; the Eye on held-back scenarios {eye['mean']:.3f} over {eye['count']}" if eye.get("count") else ""
        self.shared.tell(f"Chat: {len(said['acted'])} conversation(s) acted out, {taught} tag(s) taught; "
                         f"{said['active_rows']} dataset row(s) in use, {said['dehydrated_rows']} dehydrated"
                         + held, acted=len(said["acted"]), taught=taught)
        return said

    def child(self):
        """The turn as a child process can run it: the root, the state and the seconds this turn earned.

        Intention (Andrew, 2026-11-02: "do the fix"; BUILD_LOG 1078): the seconds are measured here, from the
        runner's own clock, so moving the turn changes where it runs, not how long it has. A stand-in with no state,
        or WARP3_CHAT_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP3_CHAT_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.chat_child import ChatInChild
        return ChatInChild(self.shared.root, self.shared.state, self._earned())

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye has the card and reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's clock reset however the turn ended, and its old copy of the Eye dropped, not saved —
        the child's save is the newer one. The child said its own line in the thread."""
        self._since = time.monotonic()
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)

    def level(self, value) -> float | None:
        """The Eye's mean judged score on held-back scenarios, or None before any is judged.

        Intention (2026-10-09, fix 6.1): scenarios the Eye was never taught
        are the honest measure of the chat's learning; their rise is this
        step's progress (warp2/work/side/progress.py).
        """
        held = (((value or {}).get("standing") or {}).get("eye") or {}).get("held") or {}
        if not held.get("count") or not isinstance(held.get("mean"), (int, float)):
            return None
        return float(held["mean"])
