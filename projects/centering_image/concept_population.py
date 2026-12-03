# WARP3/projects/centering_image/concept_population.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/concept_population.py
#  Used by   : projects/centering_image/concept_recurrence.py, generator.py.
#  Uses      : projects/behemoth_eye/pairs/pop_net.py,
#              projects/behemoth_eye/eye/tags.py,
#              projects/behemoth_eye/eye/eye.py.
#  Description:
#    The persistent population of concept models for image generation and
#    representation. Bridges to the native Behemoth Eye ConceptBook and
#    PopNet architecture.
#  User intention (Andrew, 2026-09-07):
#    "Hold a persistent model for every concept, so that what the data passes
#    through is a population of concepts rather than one network per output role."
# ============================================================================
from __future__ import annotations

from behemoth_eye.pairs.pop_net import AbilityProbe, BATCHES_PER_EPOCH
from behemoth_eye.eye.tags import Tag, TagLayer
from behemoth_eye.eye.eye import ConceptBook

__all__ = ["ConceptPopulation", "AbilityProbe", "ConceptBook", "Tag", "TagLayer"]


class ConceptPopulation:
    """Persistent population of concept models bridging to the Behemoth Eye."""

    def __init__(self, book: ConceptBook | None = None) -> None:
        self.book = book or ConceptBook()
