# WARP3/warp2/work/side/practice_draw.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/practice_draw.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/work/side/tests/test_practice_draws_teach_draw.py.
#  Uses      : warp2/work/side/step.py, warp2/work/side/asked.py (_requests:
#              where a person's asks wait), warp2/work/side/asked_child.py
#              (ChildShared, put_down_picture_work), warp2/ask/visual.py
#              (VisualLearning: the picture Eye, loaded the way every picture
#              step does), projects/behemoth_eye/eye/warp_pictures.py
#              (EyePictures.generate, practice=True), warp2/ask/thread.py
#              (image_feed - the Pictures tab), warp2/record/kept_file.py.
#  Description:
#    THE EYE PRACTISES DRAWING. When no person's ask is waiting, the Eye draws
#    ONE subject it has pictures of, in a child of its own (the picture Eye
#    peaks near 6 GB, so its memory ends with the child). The subject drawn
#    least often by practice goes next. Drawing teaches the Eye's draw action
#    (EyePictures.generate -> answer_an_ask), marked as practice, so
#    answers.json keeps "practice_did" beside "did". The drawing is shown in
#    the Pictures tab and kept under state/visual_learning/practice_draws/.
#    Why: no drawing round has run since the picture lessons became "change
#    forms through the door" lessons, so the draw action's "did" stayed 0
#    after 1,100 answers - it could never learn when drawing is right.
#  User intention (Andrew, 2026-11-22 16:50): "we need to get the action side
#    fixed". (Andrew, 2026-10-25): "just get it training on the simplest
#    things and making pictures I can see in the picture tab".
#    Build by protocol: Muse 3801 / BUILD_LOG 2967, handoff 2026-12-17 00:57Z;
#    BUILD_LOG 3022. Each drawing names the drawing code it ran on (DrawnBy,
#    BUILD_LOG 3040, Muse 3911).
# ============================================================================
"""The Eye practises drawing one subject it has pictures of, when no person is waiting."""
from __future__ import annotations

import re
from pathlib import Path

from warp2.work.side.step import Step

PRACTICE_FILE = "practice_draws.json"


class PracticeChoice:
    """Which subject the Eye practises drawing next."""

    @staticmethod
    def next(seen: dict, known, drawn: dict) -> str:
        """Intention: of the subjects the Eye has pictures of and a concept for, the one practised least, by name
        when tied; "" when there is none. Nothing set by hand - only what is held and what was practised."""
        able = [s for s, pictures in (seen or {}).items() if pictures and s in known]
        if not able:
            return ""
        return min(able, key=lambda s: (int((drawn or {}).get(s, 0)), s))


class DrawnBy:
    """Which drawing code a practice drawing ran on (BUILD_LOG 3040)."""

    @staticmethod
    def of(model) -> dict:
        """Intention: the file of the class that drew, its sha256 and when it was saved, read from disk in the
        process that drew, right after it drew - so a later reader tells at a glance which drawings came before a
        fix to that file and which after (Muse 3911). Named "disk", because a file read is not proof of what was
        loaded. {} when the file cannot be read: a missing mark never undoes a drawing."""
        import hashlib
        import sys
        from datetime import datetime, timezone
        try:
            path = Path(sys.modules[type(model).__module__].__file__)
            data = path.read_bytes()
            saved = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (KeyError, AttributeError, TypeError, OSError):  # fault: ok - no mark; the drawing stands
            return {}
        return {"file": path.name, "sha256": hashlib.sha256(data).hexdigest(), "saved": saved,
                "is": "disk, read after the drawing - not proof of what was loaded"}


def _file_name(subject: str, count: int) -> str:
    """Intention: a plain file name for the drawing - letters, digits and _ only."""
    return f"{re.sub(r'[^a-z0-9]+', '_', subject.lower()).strip('_') or 'unnamed'}_{count:05d}.png"


class PracticeDrawInChild:
    """The practice drawing, as a callable that crosses into a child process."""

    def __init__(self, root, state) -> None:
        """Intention: only paths, so it can be sent to a spawned child."""
        self.root, self.state = str(root), str(state)

    def __call__(self) -> dict:
        """Intention: the very same body the runner would run inline."""
        from warp2.work.side.asked_child import ChildShared
        said = PracticeDrawStep(ChildShared(self.root, self.state, "")).draw()
        return {**said, "in_child": True}


class PracticeDrawStep(Step):
    """One practice drawing by the Eye, when no person's ask waits."""

    verb = "practise_drawing"
    target = "eye:draw"
    produced = ("state:visual_learning",)
    learning = True

    def _ask_waits(self) -> bool:
        """Intention: a person's ask waiting - the asked picture draws then, and practice gives way."""
        try:
            from warp2.work.side.asked import _requests
            folder = _requests(self.shared)
            return bool(folder and folder.waiting("request"))
        except Exception:  # fault: ok - no requests folder readable means none is known to wait
            return False

    def _book(self) -> Path:
        """Intention: where each subject's practice count is kept."""
        return Path(self.shared.state) / "visual_learning" / PRACTICE_FILE

    def _drawn(self) -> dict:
        """Intention: {subject: practice drawings}; a torn record starts again from nothing lost but counts."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            return dict(read_kept(self._book(), {}))
        except UnreadableKept:  # fault: ok - only the order of practice is lost
            return {}

    def child(self):
        """Intention: the drawing in a child of its own, so the picture Eye's memory ends with it; a stand-in with
        no state runs it here."""
        if getattr(self.shared, "state", None) is None:
            return None
        return PracticeDrawInChild(self.shared.root, self.shared.state)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest work and has the card."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)

    def body(self) -> dict:
        """Intention: the same drawing, here, when the runner runs the step itself."""
        return self.draw()

    def draw(self) -> dict:
        """Intention: one subject drawn by the Eye, the draw lesson marked practice; the drawing shown and kept."""
        if self._ask_waits():
            return {"did": "nothing", "why": "a person's ask waits; the asked picture draws"}
        from warp2.ask.visual import VisualLearning
        from warp2.record.kept_file import write_kept
        model = VisualLearning(self.shared.root, self.shared.state)._model()
        drawn = self._drawn()
        subject = PracticeChoice.next(getattr(model, "seen", {}), model.eye.concepts.pairs, drawn)
        if not subject:
            return {"did": "nothing", "why": "no subject with pictures and a concept"}
        count = int(drawn.get(subject, 0))
        before = dict((getattr(model.warp, "answers", {}) or {}).get("draw", {}))
        where = Path(self.shared.state) / "visual_learning" / "practice_draws" / _file_name(subject, count)
        generated = model.generate(subject, where, seed=count, practice=True)
        drawn[subject] = count + 1
        write_kept(self._book(), drawn)
        after = dict((getattr(model.warp, "answers", {}) or {}).get("draw", {}))
        self._show(subject, where)
        return {"did": "drew", "subject": subject, "image": str(where), "practice_count": count + 1,
                "draw_before": before, "draw_after": after, "drawn_by": DrawnBy.of(model),
                # Intention: keep the generator's concept reading or named refusal, without inventing a score.
                "reading": generated["reading"]}

    def _show(self, subject: str, where: Path) -> None:
        """Intention: the drawing in the Pictures tab; a failed line never undoes the lesson."""
        try:
            from warp2.ask.thread import WARP, image_feed
            image_feed(self.shared.state).add(WARP, f"Drawing practice: {subject}", system=False,
                                              subject=subject, image=str(where))
        except Exception as exc:
            from warp2.record.swallowed import noted
            noted("warp2/work/side/practice_draw.py:PracticeDrawStep._show", exc)

    def progress(self, value) -> float | None:
        """Intention: how much nearer the draw action came to choosing to draw when the WARP drew - the share of
        drawn pieces it got right, after against before; None when nothing was drawn."""
        value = value or {}
        if value.get("did") != "drew":
            return None
        def share(c):
            """Intention: right-when-drawn over drawn."""
            return float(c.get("did_same", 0)) / max(1.0, float(c.get("did", 0)))
        return max(0.0, share(value.get("draw_after") or {}) - share(value.get("draw_before") or {}))
