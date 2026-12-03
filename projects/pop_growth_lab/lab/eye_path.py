# WARP3/projects/pop_growth_lab/lab/eye_path.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/eye_path.py
#  Used by   : lab/modalities.py (ConceptRung), tests.
#  Uses      : behemoth_eye/eye - heads/registry.py (Heads), heads/readers.py (ArrayReader), heads/shapes.py (Shape),
#              heads/metadata.py (Metadata), adapters.py (Adapters), concept_cycle.py (sides_of, first_looks,
#              ConceptCycle.read_looks), concepts.py (IS, IS_NOT, CONCEPT_INPUT), space.py (SPACE_WIDTH);
#              behemoth_eye/pairs/pop_pair.py (PopPair), fronts.py (VECTOR); torch, numpy.
#  Description:
#    THE LAB'S NETWORKS ARE THE EYE'S. In the Eye a network belongs to a CONCEPT, never to a modality: a piece of
#    any modality is taken by its head, looked at, and read by its side's adapter into the one shared space; a
#    concept's pair - two pop networks, "is" and "is not" - reads that place with the tags on it. This file is
#    that same road, by the Eye's own code, for the lab:
#      place(modality, data)  - the piece taken by the Eye's own head, its first looks read through the Eye's own
#                               adapters (ConceptCycle.read_looks), the looks' places averaged, and room for the
#                               tags (none on a fresh piece) - the row a concept pair reads;
#      concept_network(name)  - the pair made exactly as eye/concepts.py makes one; the lab works on its "is"
#                               network, as it does on the Eye's kept pairs.
#    The adapters are new ones, made as the Eye makes them: their fixed map (from the side's name, the same on
#    every machine) is the Eye's; what the live Eye's adapters have LEARNED since is not in them.
#  User intention (Andrew, 2026-11-27 17:02): "The test and the eye should be using the same networks. They should
#    not be separated by modality only concept."
# ============================================================================
"""A piece of any modality brought to a concept pair by the Eye's own road; the pair made as the Eye makes it."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import torch

from behemoth_eye.eye.adapters import Adapters
from behemoth_eye.eye.concept_cycle import ConceptCycle, first_looks, sides_of
from behemoth_eye.eye.concepts import CONCEPT_INPUT, IS, IS_NOT
from behemoth_eye.eye.heads.metadata import Metadata
from behemoth_eye.eye.heads.readers import ArrayReader
from behemoth_eye.eye.heads.registry import Heads
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.space import SPACE_WIDTH
from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_pair import PopPair

VOLUME = "volume"


class EyePath:
    """Intention: the Eye's heads and adapters, held once, and the road a piece takes through them."""

    def __init__(self, device: str = "cpu") -> None:
        """Intention: the Eye's own heads, and a head for 3-D volumes (a new modality comes in by its reader -
        heads/registry.py add); adapters made the first time a side is seen, as in the Eye."""
        self.heads = Heads()
        self.heads.add(ArrayReader(VOLUME, Shape(3, False)))
        self.adapters = Adapters(device)
        self._cycle = SimpleNamespace(adapters=self.adapters)

    def place(self, modality: str, data) -> torch.Tensor:
        """Intention: the row a concept pair reads for this piece - where its first looks land in the shared
        space (their mean), then the room for the tags on it."""
        taken = self.heads.take(modality, np.asarray(data), Metadata(modality))
        sides = sides_of(taken)
        adapted, _coverage = ConceptCycle.read_looks(self._cycle, sides, first_looks(sides))
        return torch.cat([adapted.detach().float().mean(dim=0).cpu(), torch.zeros(SPACE_WIDTH)])


def concept_network(name: str, device: str = "", kind: str = "concept"):
    """Intention: a concept's network as the Eye makes it (eye/concepts.py _made: the pair is named
    "<kind>:<name>"): a pair of pop networks answering "is" / "is not" over the concept input; the lab's moves are
    made on its "is" network. `kind` is the Eye's own: "concept", or "hidden" for a concept found in the data and
    not yet put into words."""
    return PopPair(f"{kind}:{name}", [IS, IS_NOT], VECTOR, device, width=CONCEPT_INPUT).normal
