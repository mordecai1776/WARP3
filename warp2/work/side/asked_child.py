# WARP3/warp2/work/side/asked_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/asked_child.py
#  Used by   : warp2/work/side/asked.py (AskedImageStep.child / after_child),
#              warp2/work/side/tests/test_asked_child.py.
#  Uses      : warp2/work/side/asked.py (AskedImageStep — the same body, run
#              in the child), warp2/ask/thread.py (Thread — the child speaks
#              into the same conversation file), warp2/models/free_card.py
#              (_put_down_the_eye), warp2/ask/picture_round.py (_MODELS),
#              warp2/work/side/picture_device.py (DeviceTrial — card or
#              processor for this child, on the record).
#  Description:
#    A picture a person asked for is made in a child process of its own, so
#    the runner keeps beating and the other steps keep their turns while the
#    Eye works. Everything the child needs is plain paths, so it crosses the
#    process boundary: the root, the state folder and the request folder. In
#    the child, the step's thread messages go straight to the conversation
#    file, and the mistakes it would note are kept in a list and handed back,
#    so the runner writes them into its own store (the child never opens a
#    second store on the same files).
#    Around the child, the runner puts its own Eye down (off the card, before
#    the child loads one) and drops its picture model, so after the child has
#    saved, the next use reads the child's work from disk — never an old copy
#    saved over the new. The picture model's record of which pictures each
#    subject was taught on is in its saved note (EyePictures.save/load), so it
#    carries from round to round through the disk.
#  User intention (Andrew, 2026-10-08): "go on with 3" — run the cat picture
#    work in its own process, after the costs (card memory, two copies of the
#    Eye, the picture model's memory) were set out to him.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from warp2.record.swallowed import noted


class MistakeNotes:
    """The mistakes a picture round would note, kept to hand back to the runner.

    Intention: the only two calls the picture round makes on the loop's
    Mistakes (warp2/ask/until.py), recorded instead of written.
    """

    def __init__(self) -> None:
        """Intention: start with no mistake notes and no accepted rounds."""
        self.notes: list = []
        self.accepted = 0

    def note(self, target: str, said: str) -> dict:
        """Intention: one refusal, kept."""
        self.notes.append([str(target), str(said)])
        return {"noted": True}

    def note_accepted(self) -> None:
        """Intention: one acceptance, counted."""
        self.accepted += 1


class _Taking:
    """Intention: where requests wait, as the runner found it."""

    def __init__(self, requests: str) -> None:
        """Intention: keep the path where requests wait, as text."""
        self.requests = str(requests or "")

    def where_requests_wait(self):
        """Intention: the requests folder as a Path, or None when none was given."""
        return Path(self.requests) if self.requests else None


class _Loop:
    """Intention: the two things of the loop the picture step reads — its mistakes and where requests wait."""

    def __init__(self, requests: str) -> None:
        """Intention: make the mistake notes and the requests place the picture step reads."""
        self.mistakes = MistakeNotes()
        self.taking = _Taking(requests)


class ChildShared:
    """What the picture step reads from `shared`, made of plain paths."""

    def __init__(self, root, state, requests: str) -> None:
        """Intention: keep the root and state paths and the small loop stand-in the picture step reads."""
        self.root, self.state = Path(root), Path(state)
        self.loop = _Loop(requests)

    def tell(self, said: str, **fields) -> None:
        """Intention: the same line the runner's tell would write, written from here; a failed write never undoes the step."""
        try:
            from warp2.ask.thread import WARP, Thread
            system = fields.pop("system", True)
            Thread(self.state).add(WARP, said, system=system, **fields)
        except Exception as exc:
            noted("warp2/work/side/asked_child.py:ChildShared.tell", exc)


class AskedInChild:
    """The asked-picture step's body, as a callable that crosses into a child process."""

    def __init__(self, root, state, requests: str) -> None:
        """Intention: only paths, so it can be sent to a spawned child."""
        self.root, self.state, self.requests = str(root), str(state), str(requests or "")

    def __call__(self) -> dict:
        """Intention: run the very same body the runner ran inline, and hand back what it noted.

        Intention (2026-10-17, BUILD_LOG 304): THE DEVICE IS A TRIAL ON THE
        RECORD (warp2/work/side/picture_device.py). Before anything starts the
        card, this child draws the card or the processor from each one's
        record of finishing, and writes a start line; when the body comes back
        it writes the end line. A native crash leaves a start without an end,
        so the record tells memory from the card over the runs.
        """
        from warp2.work.side.picture_device import DeviceTrial
        trial = DeviceTrial(self.state)
        device = trial.choose()
        mark = trial.begin(device, trial.apply(device))
        from warp2.work.side.asked import AskedImageStep
        shared = ChildShared(self.root, self.state, self.requests)
        try:
            said = AskedImageStep(shared).body()
        except BaseException:
            trial.end(mark, "raised")
            raise
        trial.end(mark, "returned")
        notes = shared.loop.mistakes
        return {**said, "mistake_notes": notes.notes, "accepted_notes": notes.accepted,
                "in_child": True, "device": device}


def put_down_picture_work(save: bool = True) -> None:
    """The runner's own Eye and picture model, let go.

    Intention: before the child, so the card has room for the child's Eye;
    after it, so the runner reads the child's saved work from disk the next
    time anything asks.
    Intention (Andrew, 2026-11-01, "fix everything that is wrong"): before the
    child, an Eye with work its save pace held back is saved first (WarpEye.forget),
    so the child reads it and nothing is lost; after the child (`save=False`) the
    runner's copy is only dropped — the child's save is the newer one, and an
    old copy is never saved over it.
    """
    try:
        from warp2.ask import picture_round
        picture_round._MODELS.clear()
    except Exception:  # Intention: if picture_round cannot load, the runner holds no picture models to let go.
        pass
    try:
        from warp2.models.free_card import _put_down_the_eye
        _put_down_the_eye(save=save)
    except Exception as exc:
        noted("warp2/work/side/asked_child.py:put_down_picture_work", exc)


def replay(value, mistakes) -> int:
    """Intention: the child's noted mistakes written into the runner's own Mistakes; how many."""
    if not isinstance(value, dict) or mistakes is None:
        return 0
    count = 0
    for target, said in value.get("mistake_notes") or []:
        try:
            mistakes.note(target, said)
            count += 1
        except Exception as exc:
            noted("warp2/work/side/asked_child.py:replay", exc)
    for _ in range(int(value.get("accepted_notes") or 0)):
        try:
            mistakes.note_accepted()
        except Exception as exc:
            noted("warp2/work/side/asked_child.py:replay", exc)
    return count
