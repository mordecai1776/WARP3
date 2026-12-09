# WARP3/projects/behemoth_eye/eye/adapters.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/adapters.py
#  Used by   : eye/eye.py.
#  Uses      : eye/space_pair.py, eye/space.py, ladder/glimpse.py,
#              ladder/scale.py, heads/shapes.py; numpy, torch; (stdlib) hashlib.
#  Description:
#    One adapter pair per side of every head (a modality's data, and its
#    metadata), each reading what its looks see and where they are, and
#    answering in the shared space. A new modality needs no code here: the
#    first time its side is looked at, its adapter is made for its shape.
#    What a look lands on is a fixed map that keeps how different looks are
#    (a random projection seeded by the side's name) plus the adapter pair's
#    learned leaning, so the Eye can tell looks apart from the first piece.
#    The keeping map reads only what a look saw; its scale part (ladder/scale.py) goes in through the learned
#    leaning alone, so big whole numbers do not swamp the look (BUILD_LOG 2827).
#    Each retirement (an adapter kept at a width its side no longer has) is written as one line in
#    `retirements` (key, old width, new width, when), report only (BUILD_LOG 2828). The line also carries the
#    adapter's own last held-back score (its normal and inverse networks' accuracy on the pieces held back from
#    them, and how many), or "nothing held back" - never the round's whole score (BUILD_LOG 2830; Muse 3411).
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
from .ladder.glimpse import PLACE_FREQUENCIES, glimpse_width, place_width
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


def scale_signal(frame: torch.Tensor) -> tuple:
    """Smooth, bounded, multi-frequency encoding of the scale frame on dedicated shared-space places.

    Intention (closes 2832.1): keeping_map strips the frame so big raw numbers never
    swamp what a look saw, while SpacePair.leaning normalises its output by std so a
    1-node pair cannot tell two frames apart before align(). Encoding log1p(|f|)
    with magnitude plus sin/cos at PLACE_FREQUENCIES (the same harmonic basis
    glimpse.place uses for position) on the last 1 + 2*PLACE_FREQUENCIES places of
    SPACE_WIDTH leaves >93% of the shape landing untouched while giving brightness
    and loudness strong, noise-free SNR from piece 1.
    """
    f = frame.float().reshape(-1, 1)
    log_abs = torch.log1p(f.abs())
    mag = torch.sign(f) * (log_abs / (1.0 + log_abs))
    freqs = (2.0 ** torch.arange(PLACE_FREQUENCIES, dtype=torch.float32, device=f.device)).reshape(1, -1)
    angles = log_abs * freqs
    enc = torch.cat([mag, torch.sin(angles), torch.cos(angles)], dim=1)
    width = enc.size(1)
    sig = torch.zeros(f.size(0), SPACE_WIDTH, dtype=torch.float32, device=f.device)
    sig[:, SPACE_WIDTH - width:] = enc
    mask = torch.zeros(SPACE_WIDTH, dtype=torch.bool, device=f.device)
    mask[SPACE_WIDTH - width:] = True
    return sig, mask


def last_held_back(pair: SpacePair) -> dict:
    """The adapter's own score on the pieces held back from it, as it was when it was set aside.

    Intention (BUILD_LOG 2830; Muse 3411 / Claude 1018): the score a fresh adapter's climb is set beside is the
    retired part's own, one per part - not the round's whole score. With nothing held back, PopNet.check gives
    running figures, which are not a held-back score, so the line says so instead of a number.
    """
    try:
        pop = pair.pair
        held = min(len(pop.normal.held_x), len(pop.inverse.held_x))
        if held == 0:
            return {"held": 0, "said": "nothing held back"}
        checked = pop.check()   # a grown pair lets go held rows of its old shape here; count what was read
        held = min(len(pop.normal.held_x), len(pop.inverse.held_x))
        return {"held": int(held), "normal": round(float(checked["normal"]["accuracy"]), 4),
                "inverse": round(float(checked["inverse"]["accuracy"]), 4)}
    except Exception as error:  # fault: ok a report line; the retirement itself must go on whatever the check does
        return {"held": None, "said": f"not read: {type(error).__name__}: {error}"}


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
        # Intention (BUILD_LOG 2828; Muse 3409 / Claude 1017): one line per retirement - which adapter, its old
        # width, the width that replaced it, and when - so a round's receipt can say an adapter started fresh.
        self.retirements: list = []

    def _retire(self, key: str, have: SpacePair, width: int) -> None:
        """Intention: set an adapter aside (kept, saved, never read wrong) and write its line in `retirements`."""
        import time
        self.retired[key] = have
        self.pairs.pop(key, None)
        self.maps.pop(key, None)
        # An Adapters saved before BUILD_LOG 2828 has no list yet; it gains one here.
        self.__dict__.setdefault("retirements", []).append(
            {"key": str(key), "old_width": int(have.width), "new_width": int(width), "at": time.time(),
             "last_held_back": last_held_back(have)})

    def _made(self, key: str, width: int) -> SpacePair:
        """Intention: the adapter under `key` at `width`; one kept at another width is retired, never read wrong."""
        have = self.pairs.get(key)
        if have is not None and have.width != width:
            self._retire(key, have, width)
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
            self._retire(whole, self.pairs[whole], glimpse_width(shape) + place_width(shape) + scale_width(shape))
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

    def _landing(self, key: str, pair: SpacePair, inputs: torch.Tensor, scale: int) -> torch.Tensor:
        """One adapter's answer - the fixed keeping map plus its pair's learned leaning, in -1..1.

        Intention (BUILD_LOG 2827): the keeping map reads only what the look saw; the row's last `scale` numbers
        (its scale part, ladder/scale.py) go in through the learned leaning alone. Measured in the lab: with the
        scale part in the fixed map, its big whole numbers swamped what the look saw once each row was scaled to
        one spread (one network, a_mid 0.885 -> 0.595), while the pairs that read each modality gained from it.
        """
        look = inputs[:, :inputs.size(1) - int(scale)]
        have = self.maps.get(key)
        if have is None or have.size(0) != look.size(1):
            self.maps[key] = keeping_map(key, look.size(1))
        return torch.tanh(_scaled(look @ self.maps[key]) + pair.leaning(inputs))

    def read_each(self, modality: str, side: str, shape: Shape, rows: list) -> list:
        """Intention: each adapter's own answer for the looks - for a picture side, the flower's and the square's apart."""
        scale = scale_width(shape)
        out = []
        for k, p, x in zip(self.keys_for(modality, side, shape),
                           self.pairs_for(modality, side, shape),
                           self._parts(modality, shape, rows)):
            landed = self._landing(k, p, x, scale)
            if scale > 0 and x.size(1) >= scale:
                sig, mask = scale_signal(x[:, -scale:])
                sig = sig.to(landed.device)
                mask = mask.to(landed.device).unsqueeze(0).expand_as(landed)
                landed = torch.where(mask, sig, landed)
            out.append(landed)
        return out

    def read(self, modality: str, side: str, shape: Shape, rows: list) -> torch.Tensor:
        """Each look's row in the shared space.

        Intention: one adapter's answer, or for a picture side the flower's and the
        square's answers averaged - each has learned to land the concept on its own,
        so where they agree the row is sure and where one is lost the other carries it.
        """
        each = self.read_each(modality, side, shape, rows)
        return each[0] if len(each) == 1 else torch.stack(each).mean(0)
