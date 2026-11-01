# WARP2/projects/centering_image/concept_recurrence.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/concept_recurrence.py
#  Used by   : projects/centering_image/generator.py, experiment.py.
#  Uses      : projects/behemoth_eye/eye/tags.py,
#              projects/behemoth_eye/eye/action_cycle.py.
#  Description:
#    Attach the population's outputs onto the data and pass the enriched data
#    back through the SAME population, carrying each attachment forward, until
#    the population stops firing. Bridges to native Behemoth Eye TagLayer and
#    ActionCycle.
#  User intention (Andrew, 2026-09-07):
#    "Attach the population's outputs onto the data and pass the enriched data
#    back through the SAME population, carrying each attachment forward, until
#    the population stops firing. The rotation is the mechanism and not an
#    optimisation: nothing reaches the master until it has settled."
# ============================================================================
from __future__ import annotations

from behemoth_eye.eye.tags import TagLayer, Look
from behemoth_eye.eye.action_cycle import ActionCycle

__all__ = ["ConceptRecurrence", "ActionCycle", "TagLayer", "Look"]


class ConceptRecurrence:
    """Concept recurrence cycle using native Behemoth Eye mechanisms."""

    def __init__(self, cycle: ActionCycle | None = None) -> None:
        self.cycle = cycle or ActionCycle()
