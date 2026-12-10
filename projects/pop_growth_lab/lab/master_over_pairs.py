# WARP3/projects/pop_growth_lab/lab/master_over_pairs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/master_over_pairs.py
#  Used by   : lab/stacked_run.py (main - after every concept of a seed is taught);
#              tests/test_the_master_reads_every_activated_pair.py.
#  Uses      : lab/stacked.py (NAMES, own_row, strength, raw_inputs, every_set, RawPair), lab/concept_world.py (WORLD,
#              WIDTH - every concept's rule on the same numbers), lab/modalities.py (MODALITIES); torch, numpy.
#  Description:
#    EVERY ACTIVATED PAIR FEEDS THE MASTER. Each concept has a pair in each modality and a raw pair above them
#    (stacked.py). Here one set of instances is met by every concept at once - the same two numbers shown in every
#    modality, each concept's rule saying whether it is there. For each instance and each set of modalities there,
#    the master reads what EVERY pair said: each concept's modality pairs (nought for a modality not there) and its
#    raw pair, and which modalities were there. It answers every concept at once, "is" or "is not" for each - so a
#    concept can be read with the help of every other concept's pairs (corner from a_high's and b_high's). It is
#    taught on the taught instances until its loss stops falling, and read on instances never shown, beside each
#    concept's own raw pair.
#  User intention (Andrew, 2026-12-07 16:16): "We also need all activated network pairs feed into the master as well
#    as what ever else it feeds into". (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.2).
# ============================================================================
"""A master that reads every concept's modality pairs and raw pair, and answers every concept at once."""
from __future__ import annotations

import numpy as np
import torch

from .concept_world import WIDTH, WORLD
from .modalities import MODALITIES
from .stacked import NAMES, every_set, own_row, raw_inputs, strength


class Shared:
    """Intention: instances every concept meets - the same numbers in every modality, each concept's answer on them."""

    def __init__(self, names: list, count: int, seed: int) -> None:
        """Intention: `count` instances drawn by the seed; each modality's own rows; each concept's truth."""
        draw = torch.Generator().manual_seed(int(seed))
        numbers = torch.randn(int(count), WIDTH, generator=draw)
        made = np.random.default_rng(abs(int(seed)) + 11)
        self.own = {m: torch.stack([own_row(m, MODALITIES[m](float(a), float(b), made))
                                    for a, b in numbers[:, :2].tolist()]) for m in NAMES}
        self.names = list(names)
        self.is_it = torch.stack([WORLD[n][0](numbers) == 1 for n in self.names], dim=1)

    def said(self, kept: dict) -> dict:
        """Intention: for each concept, its modality pairs' strengths on every instance ([instances, modalities])."""
        return {n: torch.stack([strength(kept[n][0][m], self.own[m]) for m in NAMES], dim=1) for n in self.names}


def raw_answer(raw, said: torch.Tensor, there: tuple) -> torch.Tensor:
    """Intention: how much more a concept's raw pair says "is" than "is not", with this set of modalities there."""
    with torch.no_grad():
        out = raw.model(raw_inputs(said, there))
    return out[:, 0] - out[:, 1]


def master_inputs(kept: dict, said: dict, there: tuple) -> torch.Tensor:
    """Intention: what the master reads for one set there - every concept's modality pairs (nought where not there)
    and its raw pair, then which modalities were there."""
    mask = torch.zeros(len(NAMES))
    mask[list(there)] = 1.0
    parts = []
    for name, (_nets, raw) in kept.items():
        parts += [said[name] * mask, raw_answer(raw, said[name], there).unsqueeze(1)]
    count = next(iter(said.values())).shape[0]
    return torch.cat(parts + [mask.expand(count, -1)], dim=1)


class Master:
    """Intention: one answer pair a concept, all read from every activated pair; taught until its loss is still."""

    def __init__(self, names: list, width: int) -> None:
        """Intention: from every pair's answer to "is" / "is not" for every concept."""
        torch.manual_seed(0)
        self.names = list(names)
        self.model = torch.nn.Linear(int(width), 2 * len(self.names))
        self.mean, self.spread = torch.zeros(int(width)), torch.ones(int(width))

    def weights(self) -> int:
        """Intention: the weights it reads with."""
        return sum(p.numel() for p in self.model.parameters())

    def _loss(self, rows: torch.Tensor, is_it: torch.Tensor) -> torch.Tensor:
        """Intention: each concept's "is" / "is not" loss, added (0 is "is", as the pairs answer)."""
        out = self.model(rows).view(rows.shape[0], len(self.names), 2)
        return torch.nn.functional.cross_entropy(out.reshape(-1, 2), (~is_it).long().reshape(-1))

    def scaled(self, rows: torch.Tensor) -> torch.Tensor:
        """Intention: the rows on the scale the master was taught on - each input less its taught mean, over its
        taught spread. Measured 2026-12-09: the pairs' strengths run to tens, and taught on them raw the master's
        steps blew up and it answered at chance (a_high 0.45 beside its raw pair's 1.00)."""
        return (rows - self.mean) / self.spread

    def teach(self, kept: dict, shared: Shared) -> int:
        """Intention: taught on every set of modalities there for every taught instance, until a step no longer
        lowers the loss by a thousandth of itself; how many steps it took."""
        said = shared.said(kept)
        raw_rows = torch.cat([master_inputs(kept, said, there) for there in every_set()])
        self.mean, self.spread = raw_rows.mean(0), raw_rows.std(0).clamp(min=1e-6)
        rows = self.scaled(raw_rows)
        is_it = shared.is_it.repeat(len(every_set()), 1)
        optim = torch.optim.LBFGS(self.model.parameters(), max_iter=20, line_search_fn="strong_wolfe")
        last, steps = None, 0
        while True:
            def loss_now():
                """Intention: the loss on every row, with its slope, for the step."""
                optim.zero_grad()
                loss = self._loss(rows, is_it)
                loss.backward()
                return loss
            loss = float(optim.step(loss_now).detach())
            steps += 1
            if last is not None and last - loss < last / 1000:
                return steps
            last = loss

    def right(self, kept: dict, said: dict, is_it: torch.Tensor, there: tuple) -> torch.Tensor:
        """Intention: each concept's share right with this set there."""
        with torch.no_grad():
            out = self.model(self.scaled(master_inputs(kept, said, there))).view(is_it.shape[0], len(self.names), 2)
        return ((out.argmax(2) == 0) == is_it).float().mean(0)


def compared(kept: dict, master: Master, held: Shared) -> dict:
    """Intention: for each concept on instances never shown - the master and the concept's own raw pair, with all
    modalities there and with one there (the mean over the four)."""
    said = held.said(kept)
    every = tuple(range(len(NAMES)))
    singles = [s for s in every_set() if len(s) == 1]
    out = {}
    for i, name in enumerate(held.names):
        raw = kept[name][1]
        own = lambda there: float(((raw_answer(raw, said[name], there) > 0) == held.is_it[:, i]).float().mean())
        out[name] = {"master_all": float(master.right(kept, said, held.is_it, every)[i]),
                     "master_one": sum(float(master.right(kept, said, held.is_it, s)[i]) for s in singles) / len(singles),
                     "raw_all": own(every), "raw_one": sum(own(s) for s in singles) / len(singles)}
    return out
