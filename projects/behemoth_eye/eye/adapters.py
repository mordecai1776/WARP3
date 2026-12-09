# WARP3/projects/behemoth_eye/eye/adapters.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/adapters.py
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
from .ladder.scale import scale_width
from .ladder.two_reads import reads_width, split_reads, two_ways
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
        # Intention (BUILD_LOG 1373): adapters kept at a width their side no longer has (a picture side is read two
        # ways now) - set aside, saved, never read with the wrong width.
        self.retired: dict = {}

    def _made(self, key: str, width: int) -> SpacePair:
        """Intention: the adapter under `key` at `width`; one kept at another width is retired, never read wrong."""
        have = self.pairs.get(key)
        if have is not None and have.width != width:
            self.retired[key] = have
            del self.pairs[key]
            self.maps.pop(key, None)
        if key not in self.pairs:
            self.pairs[key] = SpacePair(f"adapter:{key}", width, self.device)
        return self.pairs[key]

    def keys_for(self, modality: str, side: str, shape: Shape) -> list:
        """The adapter keys of a side: one, or for a picture look read two ways, one per read.

        Intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374): each read answers on its own -
        the flower and the square each have their own adapter and their own lesson.
        """
        key = f"{modality}:{side}"
        if two_ways(modality, shape):
            return [f"{key}:flower", f"{key}:square"]
        return [key]

    def pair_for(self, modality: str, side: str, shape: Shape) -> SpacePair:
        """Intention: the side's adapter (for a picture side read two ways, the flower read's), made the first time it is needed."""
        return self.pairs_for(modality, side, shape)[0]

    def pairs_for(self, modality: str, side: str, shape: Shape) -> list:
        """Intention: every adapter of a side, each made for its read's width; a picture side's one-adapter pair is retired."""
        keys = self.keys_for(modality, side, shape)
        if len(keys) == 1:
            # Intention (Andrew 2026-12-08 23:46; ladder/scale.py): every row ends with its scale part; an adapter
            # kept at the old width is retired by _made, never read with the wrong width.
            return [self._made(keys[0], reads_width(shape, modality) + place_width(shape) + scale_width(shape))]
        whole = f"{modality}:{side}"
        if whole in self.pairs:
            self.retired[whole] = self.pairs.pop(whole)
            self.maps.pop(whole, None)
        return [self._made(k, glimpse_width(shape) + place_width(shape) + scale_width(shape)) for k in keys]

    def _parts(self, modality: str, shape: Shape, rows: list) -> list:
        """Intention: the rows as each adapter of the side reads them - whole, or split into the flower and the square."""
        inputs = np.stack(rows)
        if two_ways(modality, shape):
            return [torch.from_numpy(part).float() for part in split_reads(inputs, shape)]
        return [torch.from_numpy(inputs).float()]

    def align(self, modality: str, side: str, shape: Shape, rows: list, where: torch.Tensor) -> dict:
        """Teach a side's adapters to land these looks at this place in the shared space - where their concept is.

        Intention: for a picture side read two ways, each read is taught on its own,
        toward the same place, so each must find the concept by itself.
        """
        said = {}
        wanted = where.float().reshape(1, -1).expand(len(rows), -1)
        for key, pair, inputs in zip(self.keys_for(modality, side, shape), self.pairs_for(modality, side, shape),
                                     self._parts(modality, shape, rows)):
            said[key] = pair.learn(inputs, wanted.to(inputs.device) if wanted.device != inputs.device else wanted)
        return said

    def _landing(self, key: str, pair: SpacePair, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: one adapter's answer - the fixed keeping map plus its pair's learned leaning, in -1..1."""
        if key not in self.maps:
            self.maps[key] = keeping_map(key, inputs.size(1))
        return torch.tanh(_scaled(inputs @ self.maps[key]) + pair.leaning(inputs))

    def read_each(self, modality: str, side: str, shape: Shape, rows: list) -> list:
        """Intention: each adapter's own answer for the looks - for a picture side, the flower's and the square's apart."""
        return [self._landing(k, p, x) for k, p, x in zip(self.keys_for(modality, side, shape),
                                                          self.pairs_for(modality, side, shape),
                                                          self._parts(modality, shape, rows))]

    def read(self, modality: str, side: str, shape: Shape, rows: list) -> torch.Tensor:
        """Each look's row in the shared space.

        Intention: one adapter's answer, or for a picture side the flower's and the
        square's answers averaged - each has learned to land the concept on its own,
        so where they agree the row is sure and where one is lost the other carries it.
        """
        each = self.read_each(modality, side, shape, rows)
        return each[0] if len(each) == 1 else torch.stack(each).mean(0)
