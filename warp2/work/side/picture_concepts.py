# WARP2/warp2/work/side/picture_concepts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/picture_concepts.py
#  Used by   : warp2/work/side/turns.py (one of the side steps).
#  Uses      : warp2/ask/concept_worth.py, warp2/ask/visual.py
#              (VisualLearning: the references and the picture model),
#              warp2/work/side/step.py.
#  Description:
#    Measures which picture concepts have learned anything (concept_worth.py)
#    over every usable reference picture, and writes the report the picture
#    round's side part reads. The machine's own work: it waits its turn and
#    is spaced by what it costs.
#  User intention (Andrew, 2026-10-03): "These questions should be answered by
#    testing what is best."
#    This step only measures. The concept pairs get their datasets from their
#    own step (concept_datasets_step.py, BUILD_LOG 868), chosen by how many
#    pictures each is named on — one step measures, one feeds (smallest parts).
# ============================================================================
"""The picture concepts measured."""
from __future__ import annotations

from warp2.work.side.step import Step


class PictureConceptsStep(Step):
    """Which picture concepts have learned anything, measured on the reference pictures."""

    verb = "measure_picture_concepts"
    target = "eye:concepts"
    produced = ("state:reports",)

    def body(self) -> dict:
        """Intention: every usable reference read once by the Eye; the report written; what it found said."""
        from warp2.ask import concept_worth
        from warp2.ask.visual import VisualLearning
        learning = VisualLearning(self.shared.root, self.shared.state)
        references = concept_worth.references_of(learning)
        if not references:
            return {"measured": 0, "why": "no reference pictures yet"}
        # Intention (2026-10-04, review): this step read every picture each
        # turn; it now keeps to the same rule as the round's own part — read
        # again only when the report no longer stands (concept_worth.is_current).
        if concept_worth.is_current(learning.state, concept_worth.mark_of(references), len(references)):
            return {"measured": 0, "why": "the last report still stands for these pictures"}
        model = learning._model()
        if not hasattr(model, "eye"):
            return {"measured": 0, "why": "the picture model has no Eye to read with"}
        # Intention (BUILD_LOG 868, 936): the report is written and nothing else — the dataset ask is its own step
        # (concept_datasets_step.py), chosen by pictures, so measuring and feeding are two small parts, not one.
        return concept_worth.refresh(learning, model, references)
