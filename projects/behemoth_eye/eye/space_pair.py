# WARP3/projects/behemoth_eye/eye/space_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/space_pair.py
#  Used by   : eye/adapters.py (one per head side), eye/eye.py (the master).
#  Uses      : pairs/pop_pair.py, pairs/fronts.py, pairs/inverse_share.py,
#              eye/space.py; torch.
#  Description:
#    A pair whose answer is a place in the shared space rather than a class:
#    two separate pop networks, no gate between them — one trained normally,
#    one on the inverse — and the answer is the normal one plus the inverse
#    one reversed at its earned share, each number squashed into -1..1. It
#    is how a head's side is adapted into the shared space, and what the
#    master is. An adapter is taught to land a piece where its concept is in
#    the shared space (so a concept is the same whichever head it came by);
#    the master is taught the conclusion the whole unit came to
#    (training/stages.py).
#  User intention (Andrew, 2026-09-19):
#    "every network in the fucking eye should be that fucking network" — a
#    pair of pop networks; "If things dont fit we will just build universal
#    adapters for input and output but we should only do that were needed."
# ============================================================================
"""A pop-network pair that answers with a vector in -1..1."""
from __future__ import annotations

import torch

from ..pairs.fronts import VECTOR
from ..pairs.inverse_share import combine
from ..pairs.pop_pair import PopPair
from .space import SPACE_WIDTH


class SpacePair:
    """A pair reading `width` numbers and answering SPACE_WIDTH numbers in -1..1."""

    def __init__(self, name: str, width: int, device: str = "") -> None:
        """Intention: one output per place in the shared space; both networks seeded from the name."""
        self.name, self.width = str(name), int(width)
        self.pair = PopPair(self.name, [f"place {i}" for i in range(SPACE_WIDTH)],
                            VECTOR, device, width=self.width)

    def leaning(self, inputs: torch.Tensor) -> torch.Tensor:
        """The pair's combined answer for each input, centred and scaled to one spread.

        Intention: a spread over places does not change when every number
        moves together, so the answer is centred; it is scaled by its own
        spread so it says WHERE the input sits whatever the networks'
        starting scale (an untrained pop network answers very quietly).
        """
        inputs = inputs.float()
        normal = self.pair.normal.logits(inputs)
        inverse = self.pair.inverse.logits(inputs)
        both = combine(normal, inverse, self.pair.share.share)
        both = both - both.mean(dim=1, keepdim=True)
        return both / both.std(dim=1, keepdim=True).clamp(min=1e-12)

    def read(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: the pair's answer for each input as a vector in -1..1."""
        return torch.tanh(self.leaning(inputs))

    def learn(self, inputs: torch.Tensor, wanted: torch.Tensor, weights=None, holdable=None) -> dict:
        """Teach both networks where each input should land.

        Intention: the wanted vector (-1..1) becomes a spread over the places
        (lifted to 0..1 and made to sum to one); the inverse network is
        taught the rest of it, by the pair's own rule.
        """
        lifted = (wanted.float().clamp(-1.0, 1.0) + 1.0) / 2.0
        total = lifted.sum(dim=1, keepdim=True)
        spread = torch.where(total > 0, lifted / total.clamp(min=1e-12),
                             torch.full_like(lifted, 1.0 / lifted.size(1)))
        # Intention (2026-10-09, fix 4.4): `holdable` passed on, so a caller
        # that keeps its own check rows can say none of these is to be held.
        return self.pair.learn_soft(inputs.float(), spread, weights, holdable=holdable)
