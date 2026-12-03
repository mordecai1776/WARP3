# WARP3/projects/centering_image/concept_seeding.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/concept_seeding.py
#  Used by   : projects/centering_image/experiment.py,
#              projects/centering_image/tests/test_concept_seeding.py.
#  Uses      : projects/centering_image/concept_index.py (ConceptIndex,
#              concept_tag); (stdlib) typing.
#  Description:
#    The join between research and what learns from it. Every concept
#    research has grounded is a member from that moment, and one subject
#    becomes the data it is made of — its concepts, carried as attachments.
#  User intention (Andrew, 2026-09-08):
#    "Shared concepts that compose" — a subject the model has never seen must
#    be able to reuse the concepts it already holds.
#    2026-09-19: the Eye's concept population was taken out with the other
#    Eye parts. Members are kept here as names until the Eye is rebuilt; the
#    pictures themselves are learned by pairs of pop networks.
# ============================================================================
from __future__ import annotations

from typing import Any, Mapping

from concept_index import ConceptIndex, concept_tag


class ConceptSeeding:
    """Keeps every grounded concept as a member, and builds one subject's reading.

    Intention: the smallest part that turns an index of words into members.
    It adds and reads; it does not train or render.
    """

    def __init__(self, index: ConceptIndex) -> None:
        """Intention: members start empty and grow as research grounds concepts."""
        self.index = index
        self.members: list = []

    def seed(self) -> list[str]:
        """Add every grounded concept not yet a member; say which were new.

        Intention: membership follows evidence. A concept a reader has named
        is a member from that moment; one only proposed is not.
        """
        added = [name for name in self.index.concepts() if name not in self.members]
        self.members.extend(added)
        return added

    def reading(self, subject_tag: Mapping[str, Any]) -> dict[str, Any]:
        """Build the data one subject is presented as.

        Intention: the subject's own formed tag, with the concepts research
        grounded for it carried as attachments — so the same subject read
        twice, after more research, is a different reading.
        """
        concepts = self.index.for_subject(subject_tag["name"])
        return {"tag": dict(subject_tag),
                "concepts": concepts,
                "attachments": {concept_tag(name)["tag_id"]: 1.0
                                for name in concepts}}

    def population_state(self) -> dict[str, Any]:
        """Intention: what the window shows — how many members, and the latest of them."""
        return {"pairs": len(self.members), "members": list(self.members)[-60:]}


__all__ = ["ConceptSeeding"]
