# WARP2/warp2/work/side/images.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/images.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/visual.py (VisualLearning.practice),
#              warp2/work/side/step.py, warp2/work/side/shared.py,
#              projects/centering_image/readers.py (measured_at — every reader
#              answered at the bar), warp2/record/swallowed.py (noted).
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

    def body(self) -> dict:
        """Intention: `every=0` because the loop's cadence is the gate, not a clock in here."""
        from warp2.ask.visual import VisualLearning
        loop = self.shared.loop
        got = VisualLearning(self.shared.root, self.shared.state).practice(
            every=0, mistakes=loop.mistakes) or {}
        subject = str(got.get("subject") or "")
        said = {"subject": subject, "status": str(got.get("status") or ""),
                "approved": bool(got.get("approved")), "rounds": int(got.get("rounds") or 0)}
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
