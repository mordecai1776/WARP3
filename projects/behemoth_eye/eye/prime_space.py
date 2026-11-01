# WARP2/projects/behemoth_eye/eye/prime_space.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/prime_space.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py.
#  Uses      : eye/space.py, eye/dependencies.py (linked_groups); torch;
#              (stdlib) hashlib.
#  Description:
#    The competitive prime vector space: a fixed number of slots (set when
#    the Eye is made), each as wide as the shared space. Every pair that
#    fires writes what it found into the slots at its own write position —
#    a spread over the slots its name gives it, by prime-number strides.
#    Competing is proportional: every writer keeps its share of the energy
#    (its strength times how much of its look was real data), nothing is
#    thresholded out and nothing wins outright. How much the space has
#    collapsed onto one voice is the sum of squared shares, a smooth number.
#    Across continual input, what each cascade wrote settles into the space
#    by the weight of its evidence against everything settled before. How
#    many writers share each slot is tracked (overlap). Write positions are
#    learned: writers that fire together move toward each other's slots,
#    each by its share of the evidence (a stable geometry), and writers
#    whose positions overlap more than average form clusters.
#  User intention (2026-09-08, 2026-06-03):
#    "the vector space should also be a competive prime vector space";
#    "fighting and getting along are the same in a math space" — no explicit
#    winner-take-all. Prime space size is fixed at startup.
# ============================================================================
"""The competitive prime vector space."""
from __future__ import annotations

import hashlib

import torch

from .dependencies import linked_groups
from .space import SPACE_WIDTH


def _primes(count: int) -> list:
    """Intention: the first `count` primes — each writer's slots are spaced by one of them."""
    found, n = [], 2
    while len(found) < count:
        if all(n % p for p in found if p * p <= n):
            found.append(n)
        n += 1
    return found


class PrimeSpace:
    """The slots, what is settled in them, and how much evidence that took."""

    def __init__(self, slots: int) -> None:
        """Intention: fixed at startup; it starts empty with no evidence."""
        self.slots = int(slots)
        if self.slots < 1:
            raise ValueError("the prime space needs at least one slot")
        self.settled = torch.zeros(self.slots, SPACE_WIDTH)
        self.mass = 0.0
        self.strides = _primes(self.slots)
        self.writers: dict = {}
        self.learned: dict = {}
        # Intention (BUILD_LOG 919): each writer's home spread is fixed by its
        # name and the slot count, so it is worked out once and kept; a long
        # cascade no longer re-works every writer's home on every cycle.
        self._homes: dict = {}

    def position(self, name: str) -> torch.Tensor:
        """Intention: where a writer writes now — its learned position once it has one, its home spread before."""
        learned = self.learned.get(str(name))
        return learned.clone() if learned is not None else self.home(name)

    def home(self, name: str) -> torch.Tensor:
        """Where a writer starts writing: a smooth spread over the slots.

        Intention: its home slot and its prime stride come from its name, so
        the same pair always writes to the same place on every machine; the
        spread falls off smoothly with how many strides a slot is from home
        (a slot its stride never reaches is as far as the space is wide).
        """
        kept = self._homes.get(str(name))
        if kept is None:
            kept = self._home_spread(str(name))
            self._homes[str(name)] = kept
        return kept.clone()

    def _home_spread(self, name: str) -> torch.Tensor:
        """Intention: the home spread itself, worked out in one tensor pass — the same numbers as hop-by-hop."""
        digest = hashlib.blake2b(str(name).encode("utf-8"), digest_size=8).digest()
        home = int.from_bytes(digest[:4], "little") % self.slots
        stride = self.strides[int.from_bytes(digest[4:], "little") % self.slots]
        hops = torch.arange(self.slots, dtype=torch.long)
        reached = (home + hops * stride) % self.slots
        order = torch.full((self.slots,), float(self.slots))
        # Intention: each slot keeps the fewest hops that reach it; a slot never reached stays as far as the space is wide.
        order = order.scatter_reduce(0, reached, hops.to(order.dtype), reduce="amin", include_self=True)
        weights = torch.exp(-order)
        return weights / weights.sum()

    def written(self, contributions: list) -> tuple:
        """What this cascade's writers put in the space, and how much energy they had.

        Intention: `contributions` is (name, content vector, energy); each
        writer's share is its energy over all of theirs.
        """
        if not contributions:
            return torch.zeros(self.slots, SPACE_WIDTH), 0.0, 0.0
        energy = torch.tensor([max(float(e), 0.0) for _, _, e in contributions])
        total = float(energy.sum())
        if total <= 0.0:
            return torch.zeros(self.slots, SPACE_WIDTH), 0.0, 0.0
        shares = energy / total
        space = torch.zeros(self.slots, SPACE_WIDTH)
        for (name, content, _), share in zip(contributions, shares):
            space += share * torch.outer(self.position(name), content.float())
        return space, total, float((shares ** 2).sum())

    def view(self, contributions: list) -> torch.Tensor:
        """Intention: the space as it stands now — what is settled, with this cascade weighed in by its evidence."""
        space, energy, _ = self.written(contributions)
        if energy <= 0.0:
            return self.settled.clone()
        weight = energy / (self.mass + energy)
        return self.settled + weight * (space - self.settled)

    def settle(self, contributions: list) -> float:
        """Intention: the cascade's writing becomes part of the conclusion; returns how collapsed it was."""
        space, energy, concentration = self.written(contributions)
        if energy > 0.0:
            self.settled = self.settled + (energy / (self.mass + energy)) * (space - self.settled)
            self.mass += energy
            self._learn_positions(contributions)
            for name, _, e in contributions:
                if float(e) > 0.0:
                    held = self.writers.get(name, torch.zeros(self.slots))
                    self.writers[name] = held + float(e) * self.position(name)
        return concentration

    def _learn_positions(self, contributions: list) -> None:
        """Writers that fired together move toward each other's slots.

        Intention: learned write positions with a stable geometry. Each
        writer's target is where the others in this cascade write, weighted
        by their energy; it moves toward it by this cascade's share of all
        the evidence it has ever written with, so a writer with a long record
        barely moves and a new one settles quickly. Nothing jumps.
        """
        energy: dict = {}
        for name, _, e in contributions:
            if float(e) > 0.0:
                energy[name] = energy.get(name, 0.0) + float(e)
        if len(energy) < 2:
            return
        where = {name: self.position(name) for name in energy}
        total = sum(energy.values())
        for name, mine in energy.items():
            others = total - mine
            target = sum(energy[o] * where[o] for o in energy if o != name) / others
            before = float(self.writers.get(name, torch.zeros(self.slots)).sum())
            rate = mine / (before + mine)
            moved = (1.0 - rate) * where[name] + rate * target
            self.learned[name] = moved / moved.sum()

    def clusters(self) -> list:
        """Writers whose positions overlap at least as much as writers' positions do on average.

        Intention: clustering by the same rule as dependency units, read
        from the learned geometry.
        """
        names = sorted(self.learned)
        weights = {}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                weights[(a, b)] = float((self.learned[a] * self.learned[b]).sum())
        return linked_groups(weights)

    def overlap(self) -> list:
        """How many writers share each slot, by the energy each has put there.

        Intention: overlap tracking. A slot one writer fills reads 1; a slot
        two writers fill equally reads 2; in between, smoothly (the
        effective number of writers: the square of the total over the sum of
        squares). An empty slot reads 0.
        """
        if not self.writers:
            return [0.0] * self.slots
        held = torch.stack(list(self.writers.values()))
        total, squares = held.sum(dim=0), (held ** 2).sum(dim=0)
        return [float(t * t / q) if q > 0 else 0.0 for t, q in zip(total, squares)]
