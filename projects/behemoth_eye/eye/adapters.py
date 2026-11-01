# WARP2/projects/behemoth_eye/eye/adapters.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/adapters.py
#  Used by   : eye/eye.py.
#  Uses      : eye/space_pair.py, eye/space.py, ladder/glimpse.py,
#              heads/shapes.py; numpy, torch; (stdlib) hashlib.
#  Description:
#    One adapter pair per side of every head (a modality's data, and its
#    metadata), each reading what its looks see and where they are, and
#    answering in the shared space. A new modality needs no code here: the
#    first time its side is looked at, its adapter is made for its shape.
#    What a look lands on is a fixed map that keeps how different looks are
#    (a random projection seeded by the side's name) plus the adapter pair's
#    learned leaning, so the Eye can tell looks apart from the first piece.
#    Adapters can be taught to land a piece where its concepts are in the
#    shared space (training.align_heads), so a concept is the same place
#    from every head.
#  User intention (Andrew, 2026-09-19):
#    "It should always be able to take in new heads for new modalities and
#    adapt them to that system." "After the adapters it should go to the
#    continual activation system".
# ============================================================================
"""The adapters: every head side into the shared space."""
from __future__ import annotations

import numpy as np
import torch

from .heads.shapes import Shape
from .ladder.glimpse import glimpse_width, place_width
from .space import SPACE_WIDTH
from .space_pair import SpacePair


def keeping_map(key: str, width: int) -> torch.Tensor:
    """A fixed map from a side's rows into the shared space that keeps what it sees.

    Intention: a random projection (seeded from the side's name, so the same
    on every machine) keeps how different two looks are (the
    Johnson–Lindenstrauss property). An untrained adapter pair answers
    almost the same for every look (measured: 0.0008 apart on a scale of
    0.02), so without this nothing downstream could learn to tell looks
    apart. The pair's learned leaning is added to it.
    """
    import hashlib
    seed = int.from_bytes(hashlib.blake2b(str(key).encode("utf-8"), digest_size=8).digest(), "little") % (2**31)
    generator = torch.Generator().manual_seed(seed)
    return torch.randn(int(width), SPACE_WIDTH, generator=generator) / float(width) ** 0.5


def _scaled(values: torch.Tensor) -> torch.Tensor:
    """Intention: each row centred and scaled to one spread."""
    values = values - values.mean(dim=1, keepdim=True)
    return values / values.std(dim=1, keepdim=True).clamp(min=1e-12)


class Adapters:
    """The adapter pairs, by modality and side."""

    def __init__(self, device: str = "") -> None:
        """Intention: none yet; each is made the first time its side is seen."""
        self.device = str(device)
        self.pairs: dict = {}
        self.maps: dict = {}

    def pair_for(self, modality: str, side: str, shape: Shape) -> SpacePair:
        """Intention: the side's adapter, made for its shape's width the first time it is needed."""
        key = f"{modality}:{side}"
        if key not in self.pairs:
            width = glimpse_width(shape) + place_width(shape)
            self.pairs[key] = SpacePair(f"adapter:{key}", width, self.device)
        return self.pairs[key]

    def align(self, modality: str, side: str, shape: Shape, rows: list, where: torch.Tensor) -> dict:
        """Intention: teach a side's adapter to land these looks at this place in the shared space — where their concept is."""
        pair = self.pair_for(modality, side, shape)
        wanted = where.float().reshape(1, -1).expand(len(rows), -1)
        return pair.learn(torch.from_numpy(np.stack(rows)).float(), wanted)

    def read(self, modality: str, side: str, shape: Shape, rows: list) -> torch.Tensor:
        """Intention: each look's row in the shared space — the fixed keeping map plus the adapter pair's learned leaning."""
        pair = self.pair_for(modality, side, shape)
        inputs = torch.from_numpy(np.stack(rows)).float()
        key = f"{modality}:{side}"
        if key not in self.maps:
            self.maps[key] = keeping_map(key, inputs.size(1))
        return torch.tanh(_scaled(inputs @ self.maps[key]) + pair.leaning(inputs))
