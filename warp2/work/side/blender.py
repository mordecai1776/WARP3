# WARP3/warp2/work/side/blender.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/blender.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : projects/image_video_to_blender/random_training.py
#              (RandomTraining — shapes and colours),
#              projects/photogrammetry_to_blender_adoption/random_materials.py
#              (RandomMaterials — surface finishes), warp2/models/patience.py
#              (how long Blender may take, learned), warp2/work/side/step.py,
#              warp2/work/side/shared.py, warp2/work/side/blender_child.py
#              (the turn in a child process), warp2/work/side/asked_child.py
#              (put_down_picture_work), warp2/util.py; stdlib json, pathlib, time.
#  Description:
#    Gives the two Blender projects their random training, one project a
#    turn in turn. Each project's model is the Eye; the project renders random
#    scenes in Blender, asks the Eye what they are, and teaches it what they
#    really are. The turn is given as long as the rest of the machine has run
#    since this step last finished, the same rule as the Eye's own turn.
#  User intention (Andrew):
#    2026-09-24: "The eye should train on the blender stuff as well" — then:
#    "no it should be in the 2 blender projects as a model and those should
#    be doing random training."
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.util import atomic_write_bytes
from warp2.work.side.step import Step

# Intention: the name the learned wait for one batch is kept under.
WAIT_NAME = "blender batch"


class BlenderStep(Step):
    """One turn of random training in one of the two Blender projects."""

    verb = "train_eye_blender"
    target = "component:eye"
    produced = ("state:models",)
    learning = True

    def __init__(self, shared) -> None:
        """Intention: from here, the machine's own clock — what it spends between this step's turns."""
        super().__init__(shared)
        self._since = time.monotonic()

    def body(self) -> dict:
        """Intention: one project's random turn, here in the runner (tests and stand-ins); a slow Blender gets more time next turn."""
        said = blender_turn(self.shared, self._earned())
        self._since = time.monotonic()
        return said

    def _earned(self) -> float:
        """Intention: the time this turn has — what the machine ran since this step last finished."""
        # Intention (BUILD_LOG 929): its SHARE of the gap (fix 4.9 in eye.py was never applied here), and no more
        # than one turn.
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        return min(float(UNTRAINED_TURN_SECONDS),
                   max(0.0, time.monotonic() - self._since) * float(getattr(self, "share", 1.0) or 1.0))

    def child(self):
        """The turn as a child process can run it: the root, the state and the time it has.

        Intention (2026-10-09, check R1): BLENDER NEVER HOLDS THE RUNNER.
        The render and the Eye's lesson run in a child of their own, so the
        runner keeps beating and the other steps keep their turns. A stand-in
        loop with no state, or WARP3_BLENDER_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP3_BLENDER_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.blender_child import BlenderInChild
        return BlenderInChild(self.shared.root, self.shared.state, self._earned())

    def before_child(self) -> None:
        """Intention: the runner's Eye let go, so the child's Eye has the card and saves the one copy."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped again so the child's saved Eye is what is read next; the clock restarts."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)  # the child's save is the newer one
        self._since = time.monotonic()


def blender_turn(shared, earned: float) -> dict:
    """One project's random turn, told to the thread; what the turn said.

    Intention: the one body, run in the runner or in a child alike. `shared`
    needs only `state` and `tell` (warp2/work/side/asked_child.py ChildShared
    has both). Which project is next is kept on disk, so a child and the
    runner agree.
    """
    from warp2.models.patience import Patience
    from projects.image_video_to_blender.random_training import RandomTraining
    from projects.photogrammetry_to_blender_adoption.random_materials import RandomMaterials
    state = Path(shared.state)
    projects = [RandomTraining, RandomMaterials]
    place = state / "visual_learning" / "blender_turn.json"
    try:
        at = int(json.loads(place.read_text(encoding="utf-8"))["at"]) % len(projects)
    except (OSError, ValueError, KeyError, TypeError):
        at = 0
    training = projects[at](state)
    patience = Patience(state / "models" / "patience.json")
    # Intention (BUILD_LOG 1008): the Eye's looks inside this turn end with the turn (eye/turn_clock.py) — the body
    # runs in a child process, so the clock is opened here, where the child is. Measured 2026-10-31: a Blender turn
    # of 10 minutes ran 90 minutes inside one look at a dense tag side.
    from projects.behemoth_eye.eye.turn_clock import turn
    with turn(earned):
        said = training.turn(seconds=earned, wait=patience.silence(WAIT_NAME),
                             seed=time.time_ns() % (2 ** 31))
    if said.get("rendered"):
        patience.answered(WAIT_NAME)
        place.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(place, json.dumps({"at": (at + 1) % len(projects)}).encode("utf-8"))
    elif said.get("timed_out"):
        patience.went_silent(WAIT_NAME)
    right = ", ".join(f"{q} {round(100 * v)}%" for q, v in (said.get("right_before") or {}).items())
    shared.tell(f"Blender random training ({said['project']}): {said.get('rendered', 0)} of "
                f"{said.get('of', 0)} scenes rendered; {said.get('taught', 0)} taught to the Eye"
                + (f"; it was already right on {right}" if right else "")
                + (f"; stopped: {said['why']}" if said.get("why") else ""),
                project=said["project"], taught=said.get("taught", 0))
    return said
