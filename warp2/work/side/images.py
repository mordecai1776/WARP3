# WARP2/warp2/work/side/images.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/images.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/picture_child.py
#              (PracticeInChild — the same body, in a child process).
#  Uses      : warp2/ask/visual.py (VisualLearning.practice),
#              warp2/work/side/step.py, warp2/work/side/shared.py,
#              projects/centering_image/readers.py (measured_at — every reader
#              answered at the bar), warp2/record/swallowed.py (noted),
#              warp2/work/side/picture_child.py (the turn in a child process),
#              warp2/work/side/asked_child.py (put_down_picture_work, replay).
#  Description:
#    Practise one image subject until a reader accepts it, then write the
#    result into the training blocks.
#  User intention (Andrew, 2026-09-15):
#    "It shoud just look for images and games to make"
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step
from warp2.record.swallowed import noted


class ImagesStep(Step):
    """Take one image subject through practice.

    Intention: the verb is `practice_centering` on purpose. Loop.run already
    gave that name a competence share; the step that used it had been dropped,
    so the share was set and never read.
    """

    verb = "practice_centering"
    target = "practice:images"
    produced = ("state:images", "state:training_blocks")
    learning = True

    def child(self):
        """The turn as a child process can run it: the root, the state and the time it has.

        Intention (Andrew, 2026-11-01, "fix everything that is wrong"; Step.child, 2026-10-08 "go on with 3"): image
        practice loads the Eye and the picture models. Run in the runner, one turn took the runner from 3.6 to 6.2 GB
        and it kept it (measured 2026-11-01). In a child of its own (warp2/work/side/picture_child.py) that memory ends
        with the child, as the asked picture's and the Blender turn's do. A stand-in with no state, or
        WARP2_PRACTICE_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP2_PRACTICE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.picture_child import PracticeInChild
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        # Intention: the same time the turns would clock it with here (turns.py _turn_of) — the one-turn cap by this
        # step's share — so moving it changes where it runs, not how long it has.
        seconds = float(UNTRAINED_TURN_SECONDS) * float(getattr(self, "share", 1.0) or 1.0)
        return PracticeInChild(self.shared.root, self.shared.state, seconds)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye has the card and reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: what the child noted written by the runner — its blocks through the one ingestor (and so the
        KG), its mistakes into the loop's own — and the runner's copies dropped (not saved: the child's save is the
        newer one) so the next use reads the child's work from disk."""
        from warp2.work.side.asked_child import put_down_picture_work, replay
        from warp2.work.side.picture_child import replay_blocks
        put_down_picture_work(save=False)
        if not isinstance(value, dict):
            return
        if value.get("subject"):
            self.shared.last_subject = str(value["subject"])
        replay_blocks(value, self.shared.ingestor)
        replay(value, getattr(getattr(self.shared, "loop", None), "mistakes", None))

    def body(self) -> dict:
        """Intention: `every=0` because the loop's cadence is the gate, not a clock in here."""
        from warp2.ask.visual import VisualLearning
        loop = self.shared.loop
        got = VisualLearning(self.shared.root, self.shared.state).practice(
            every=0, mistakes=loop.mistakes) or {}
        subject = str(got.get("subject") or "")
        said = {"subject": subject, "status": str(got.get("status") or ""),
                "approved": bool(got.get("approved")), "rounds": int(got.get("rounds") or 0)}
        # Intention (Remy 2026-11-01): a turn that made nothing says why in its receipt (memory floor, reader).
        if not said["approved"] and got.get("said"):
            said["said"] = str(got.get("said"))[:300]
        if got.get("held_by"):
            said["held_by"] = str(got.get("held_by"))
        if subject:
            self.shared.last_subject = subject
            # Intention: WHAT THE READERS ACTUALLY SAID. This passed no score,
            # so every practice block was weighed at the ingestor's default
            # 0.8 whatever the readers thought, and it read a `reference_image`
            # that practice never returns, so no block said which picture it
            # was about (found 2026-09-18). The picture is `image_path`; the
            # readers' mean is `evidence.score`, 0 when no reader answered.
            score = (got.get("evidence") or {}).get("score")
            img_p = str(got.get("image_path") or "")
            v_ops = got.get("visual_operations") or {}
            if v_ops:
                c_data = v_ops.get("centering", {})
                e_data = v_ops.get("contours", {})
                guidance = v_ops.get("guidance", {})
                self.shared.tell(f"Visual ops for {subject}: centering score {c_data.get('score', 0):.2f} (offset {c_data.get('offset', [0, 0])}), "
                                 f"contours {e_data.get('score', 0):.2f}, composite {v_ops.get('composite_score', 0):.2f}; "
                                 f"guidance: sharpen {guidance.get('sharpen_factor', 1.0)}x, contrast {guidance.get('contrast_boost', 1.0)}x")
            self.shared.ingestor.ingest_visual(
                subject=subject, status=said["status"], approved=said["approved"],
                rounds=said["rounds"], reference_path=img_p,
                reader_score=float(score) if isinstance(score, (int, float)) else 0.0,
                # Intention (BUILD_LOG 837): the readers' own evidence rides
                # on the block beside the weight, so the weight can be checked.
                reader_evidence=got.get("evidence") if isinstance(got.get("evidence"), dict) else None)

            # User intention (Andrew, 2026-09-27): "the system should have a way to self comferm as well"
            # If the practice image is approved by reader verification or meets confidence (>= 0.70),
            # autonomously self-confirm the image into the kept gallery without human intervention.
            # Intention (2026-10-15, fix 7.7): the readers' mean alone let a
            # reader that was down pass the picture; every reader must answer
            # (`readers_passed`).
            if img_p and Path(img_p).is_file() and readers_passed(got, 0.70):
                try:
                    from warp2.ask.media import self_confirm_image
                    self_confirm_image(self.shared.root, self.shared.state, img_p,
                                       score=float(score) if isinstance(score, (int, float)) else 1.0,
                                       subject=subject)
                except Exception as exc:
                    noted("warp2/work/side/images.py:ImagesStep.body", exc)

            # User intention (Andrew, 2026-09-27): "When any training hits 100% certiny when reading something
            # it should switch from a little data out to a big data in style..."
            if readers_passed(got, 0.999) and isinstance(score, (int, float)):
                try:
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                    c_engine = CentroidClusterTrainingEngine(state_dir=self.shared.state, root_dir=self.shared.root)
                    c_engine.on_reading(
                        label=subject,
                        item_id=img_p,
                        certainty=float(score),
                        raw_data={"image_path": img_p, "subject": subject, "score": float(score)},
                    )
                except Exception as exc:
                    noted("warp2/work/side/images.py:ImagesStep.body", exc)

        # Regular concept score maintenance and dataset attachment updates
        try:
            from concept_separation import ConceptScoreUpdater
            ConceptScoreUpdater.update_step(root_dir=self.shared.root, state_dir=self.shared.state)
        except Exception as exc:
            noted("warp2/work/side/images.py:ImagesStep.body", exc)

        return said


def readers_passed(got: dict, bar: float) -> bool:
    """Whether the round passed the picture, or every reader answered at the bar with none saying no.

    Intention (2026-10-15, fix 7.7): a decision read the readers' mean, which
    covers only the readers that answered, so one reader down and one at 0.9
    confirmed a picture. A missing reader is a no (readers.py measured_at).
    """
    if bool((got or {}).get("approved")):
        return True
    from readers import measured_at
    return measured_at((got or {}).get("evidence"), bar)
