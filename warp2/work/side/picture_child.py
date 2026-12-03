# WARP3/warp2/work/side/picture_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/picture_child.py
#  Used by   : warp2/work/side/images.py (ImagesStep.child / after_child),
#              warp2/work/side/true_image_lessons.py
#              (TrueImageLessonsStep.child / after_child),
#              warp2/work/side/depth_lessons.py (DepthLessonsStep.child),
#              warp2/work/side/eye.py (EyeStep.child - train_eye),
#              warp2/work/side/tests/test_picture_steps_run_in_a_child.py.
#  Uses      : warp2/work/side/asked_child.py (ChildShared, MistakeNotes,
#              replay — the same stand-in the asked picture child uses),
#              projects/behemoth_eye/eye/turn_clock.py (turn — the turn's
#              clock, opened where the work is), warp2/work/side/eye_facts.py
#              (TrueImageFacts — written by the runner, into its own store).
#              projects/behemoth_eye/eye/warp_pictures.py (FROZEN_READ - the
#              frozen snapshots a practice round read, for its receipt).
#  Description:
#    Image practice (practice_centering) and the true-image lessons
#    (learn_true_image) run in a child process of their own, the same way the
#    asked picture and the Blender turn do. Each body is a callable holding
#    only paths and the turn's time, so it crosses into a spawned child. In
#    the child the step's own body runs unchanged inside its turn clock; what
#    it would have written into the runner's store (practice blocks, mistake
#    notes, the Eye's facts) is handed back and written by the runner, so the
#    child never opens a second store on the same files.
#    When the child ends, the memory the Eye and the picture models took ends
#    with it, so the runner's own memory stays where it was.
#  User intention (Andrew, 2026-11-01): "I want you to fix everything that is
#    wrong" — measured that night: the runner grew 3.6 -> 6.2 GB in one
#    practice_centering turn and to ~5.9 GB in learn_true_image, and kept it.
#    Step.child's own intention (Andrew, 2026-10-08, "go on with 3"): a long,
#    heavy body runs in a child so the runner keeps beating.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.record.swallowed import noted
from warp2.record.child_startup import ChildStartup
from warp2.work.side.asked_child import ChildShared


class BlockNotes:
    """The practice blocks a turn would ingest, kept to hand back to the runner.

    Intention: the one call image practice makes on the shared ingestor
    (TrainingBlockIngestor.ingest_visual), recorded instead of written, so the
    runner writes each block with its own store (the block is in the KG too).
    """

    def __init__(self) -> None:
        """Intention: start with no blocks."""
        self.visual: list = []

    def ingest_visual(self, **fields) -> dict:
        """Intention: one practice block, kept as its fields."""
        self.visual.append(dict(fields))
        return {"kept": True}


class PracticeShared(ChildShared):
    """What image practice reads from `shared`, made of plain paths."""

    def __init__(self, root, state) -> None:
        """Intention: the asked child's stand-in, with the block notes and the last subject practice sets."""
        super().__init__(root, state, "")
        self.ingestor = BlockNotes()
        self.last_subject = ""


class PracticeInChild:
    """The image practice step's body, as a callable that crosses into a child process."""

    def __init__(self, root, state, seconds: float) -> None:
        """Intention: only paths and the turn's time, so it can be sent to a spawned child."""
        self.root, self.state, self.seconds = str(root), str(state), float(seconds)
        self.child_startup = ChildStartup(state)

    def __call__(self) -> dict:
        """Intention: the very same body the runner ran inline, inside its turn clock, and what it noted handed back."""
        self.child_startup.mark("child_entry")
        from projects.behemoth_eye.eye.turn_clock import turn
        from warp2.work.side.images import ImagesStep
        from projects.behemoth_eye.eye.picture_observation import PictureObservation
        shared = PracticeShared(self.root, self.state)
        with self.child_startup, PictureObservation() as observation:
            with turn(self.seconds):
                said = ImagesStep(shared).body()
        notes = shared.loop.mistakes
        # Intention (BUILD_LOG 2204, Codex 574): the receipt names the frozen evaluation snapshots this round really
        # read (digest and path, checked by bytes), so a live recovery is told apart from a test passing.
        from projects.behemoth_eye.eye.warp_pictures import FROZEN_READ
        return {**said, "blocks": shared.ingestor.visual, "mistake_notes": notes.notes,
                "accepted_notes": notes.accepted, "in_child": True,
                "picture_observation": observation.kept(), "frozen_read": FROZEN_READ.taken(),
                "picture_startup": self.child_startup.kept()}


class TrueImageInChild:
    """The true-image lessons step's body, as a callable that crosses into a child process."""

    def __init__(self, root, state) -> None:
        """Intention: only paths; the turn's time is the step's own (read from its progress on disk, in the child)."""
        self.root, self.state = str(root), str(state)

    def __call__(self) -> dict:
        """Intention: the very same body the runner ran inline, inside the clock of the time it gives itself."""
        from projects.behemoth_eye.eye.turn_clock import turn
        from warp2.work.side.true_image_lessons import TrueImageLessonsStep
        step = TrueImageLessonsStep(ChildShared(self.root, self.state, ""))
        with turn(float(step.turn_seconds())):
            said = step.body()
        return {**said, "in_child": True}


class DepthInChild:
    """The depth lessons step's body, as a callable that crosses into a child process."""

    def __init__(self, root, state, seconds: float) -> None:
        """Intention: only paths and the turn's time, so it can be sent to a spawned child."""
        self.root, self.state, self.seconds = str(root), str(state), float(seconds)

    def __call__(self) -> dict:
        """Intention: the very same body the runner ran inline, inside its turn clock (the depth pair saves itself)."""
        from projects.behemoth_eye.eye.turn_clock import turn
        from warp2.work.side.depth_lessons import DepthLessonsStep
        step = DepthLessonsStep(ChildShared(self.root, self.state, ""))
        with turn(self.seconds):
            said = step.body()
        return {**said, "in_child": True}


class EyeInChild:
    """The Eye's training turn (train_eye), as a callable that crosses into a child process."""

    def __init__(self, root, state, seconds: float) -> None:
        """Intention: only paths and the seconds the runner measured for this turn, so it can be sent to a spawned child."""
        self.root, self.state, self.seconds = str(root), str(state), float(seconds)

    def __call__(self) -> dict:
        """Intention: the very same turn the runner ran inline (raw concept, parts with their held-out gate, the masters,
        growth, the save), on the runner's seconds; it opens its own turn clock once the Eye is loaded (EyeStep._body).
        Asking a person and naming are left to the runner (EyeStep.after_child)."""
        from warp2.work.side.eye import EyeStep
        step = EyeStep(ChildShared(self.root, self.state, ""))
        step.given, step.in_child = self.seconds, True
        said = step.body()
        return {**said, "in_child": True}


def replay_blocks(value, ingestor) -> int:
    """Intention: the child's practice blocks written through the runner's own ingestor; how many."""
    if not isinstance(value, dict) or ingestor is None:
        return 0
    count = 0
    for fields in value.get("blocks") or []:
        try:
            ingestor.ingest_visual(**fields)
            count += 1
        except Exception as exc:
            noted("warp2/work/side/picture_child.py:replay_blocks", exc)
    return count


def write_true_image_facts(value, state, store) -> int:
    """Intention: what the Eye learned in the child written into the runner's KG (BUILD_LOG 794), from the progress the
    child saved — only after a turn that reached its end (its value says how many facts it wrote, 0 with no store)."""
    if not isinstance(value, dict) or not value.get("in_child") or "facts_written" not in value or store is None:
        return 0
    try:
        from warp2.work.side.eye_facts import TrueImageFacts
        from warp2.work.side.true_image_lessons import WellPlace
        progress = WellPlace(Path(state) / "visual_learning" / "true_image" / "progress.json").read()
        return TrueImageFacts().write(store, progress)
    except Exception as exc:
        noted("warp2/work/side/picture_child.py:write_true_image_facts", exc)
        return 0
