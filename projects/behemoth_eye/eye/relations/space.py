# WARP3/projects/behemoth_eye/eye/relations/space.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/space.py
#  Used by   : eye/growth/close.py (which models are too close and merge),
#              eye/hierarchy/node_pairs.py (whether a group is far enough
#              from its sibling to be a concept of its own), eye/hierarchy/
#              summary.py (the scale, for the window), eye/tests/
#              test_merging.py.
#  Uses      : eye/relations/mixes.py (signed_corr, between — every two
#              names' whole answers, and any two combinations'); torch.
#  Description:
#    THE CONCEPTUAL SPACE, AND ITS SCALE. Every name the Eye has sits in one
#    space: two names are as far apart as their answers differ over the
#    looks they shared — the distance of their correlation, √(2(1 − r)): 0,
#    they always answer alike; √2, unrelated; 2, always opposite. Each
#    distance is only known to the looks' own error, 1/√(looks shared).
#    THE SCALE IS SET BY THE REAL CONCEPTS — the ones a person defined,
#    which are known to be different things, and which the Eye can already
#    tell from what they are not (better than chance on what they held back). How close two real concepts
#    ever come (`closest_real`) is how close two different concepts can be.
#    So:
#      * two models closer than that, surely (their distance plus its error
#        below it), are one concept held twice — they merge (growth/close.py);
#      * a group is a concept of its own only when it is at least that far
#        from what it was split from, surely (its distance less its error
#        above it) — then it gets its own hidden model.
#    With fewer than two real concepts that have shared looks there is no
#    scale yet, and neither is done by distance.
#  User intention (Andrew, 2026-09-26): "when two models are to close
#    together the merge into one." "The point is to fill out conceptional
#    space with the model. That should look like real known concepts that can
#    be derived from things we can give examples of ... Then the hidden
#    concepts are things that are as far away from each other as normal
#    concepts usually are down to the minim the real ones are."
# ============================================================================
"""Distances between the Eye's names, and the scale the real concepts set."""
from __future__ import annotations

import math

import torch

from .mixes import between, signed_corr

# Intention: the kind of pair a person defined — a known, different thing.
REAL = "concept"


def trusted(eye) -> set:
    """Intention: the real concepts whose own pair answers better than chance (one over its classes) on what it held back."""
    out = set()
    for name, pair in eye.concepts.pairs.items():
        if pair.kind == REAL:
            classes = max(len(pair.pair.classes), 1)
            if float(pair.pair.check()["normal"]["accuracy"]) > 1.0 / classes:
                out.add(name)
    return out


def distance(r: float) -> float:
    """Intention: how far apart two answers are, from their correlation — 0 alike, √2 unrelated, 2 opposite."""
    return math.sqrt(max(0.0, 2.0 * (1.0 - max(-1.0, min(1.0, float(r))))))


class ConceptSpace:
    """Where every name sits, read from one side's relations, with the real concepts as the scale."""

    def __init__(self, book, kinds: dict, trusted=None) -> None:
        """The relations and each name's kind (concept, hidden, synthetic) as they are now.

        Intention: `trusted` names the real concepts the Eye can already
        tell apart from what they are not (their own pair answers better than
        chance on what it held back). Only these set the scale: two real
        concepts the Eye reads the same are not two things that close, they
        are two things not learned yet (measured on the real Eye, 2026-09-26:
        "decide: gate_accepts: accept" and "refuse" read alike, which put the
        scale at 0). With `trusted` None every real concept counts.
        """
        self.book = book
        self.kinds = {str(k): str(v) for k, v in kinds.items()}
        self.trusted = None if trusted is None else {str(n) for n in trusted}
        # Intention: read from the models' own answers where there are any
        # (relations/book.py `own`), not the activation layer's.
        gram = book.own if book.own.names else book.train
        self.gram = gram
        self.names = [n for n in gram.names if n in self.kinds]
        # Intention (BUILD_LOG 2922): read from these names' own block - the same sums, never a table as wide as every
        # name the gram has.
        sub = gram.block(self.names) if self.names else None
        self.r = signed_corr(sub) if sub is not None else torch.zeros(0, 0)
        self.shared = sub.pairwise["c"] if sub is not None else torch.zeros(0, 0)

    def _real(self) -> torch.Tensor:
        """Intention: which names are real concepts the scale may rest on, as a mask in the space's order."""
        return torch.tensor([self.kinds.get(n) == REAL and (self.trusted is None or n in self.trusted)
                             for n in self.names], dtype=torch.bool)

    def _person(self) -> torch.Tensor:
        """Intention: which names a person defined at all — never merged into each other by distance."""
        return torch.tensor([self.kinds.get(n) == REAL for n in self.names], dtype=torch.bool)

    def _upper(self) -> tuple:
        """Intention: every two names that shared looks (above the diagonal), their correlation and its error — all at once."""
        n = len(self.names)
        seen = torch.triu(torch.ones(n, n, dtype=torch.bool), diagonal=1) & (self.shared.cpu() > 0)
        r = self.r.cpu().double()
        error = 1.0 / self.shared.cpu().double().clamp(min=1e-12).sqrt()
        return seen, r, error

    @staticmethod
    def _distance(r: torch.Tensor) -> torch.Tensor:
        """Intention: `distance` for a whole matrix of correlations."""
        return (2.0 * (1.0 - r.clamp(-1.0, 1.0))).clamp(min=0.0).sqrt()

    def closest_real(self) -> float | None:
        """How close two real concepts come — the least distance between two different known things; None with no two measured.

        Intention: taken at the near end of each distance's error, so the
        scale is never set further out than the real concepts surely are.
        """
        if not self.names:
            return None
        seen, r, error = self._upper()
        real = self._real()
        both = seen & real.unsqueeze(1) & real.unsqueeze(0)
        if not bool(both.any()):
            return None
        return float(self._distance(r + error)[both].min())

    def usual_real(self) -> float | None:
        """Intention: how far apart real concepts usually are — the middle of their distances; None with none measured."""
        if not self.names:
            return None
        seen, r, _error = self._upper()
        real = self._real()
        both = seen & real.unsqueeze(1) & real.unsqueeze(0)
        return float(self._distance(r)[both].median()) if bool(both.any()) else None

    def too_close(self) -> list:
        """Every two names surely closer than two real concepts ever are: [(a, b, distance)], closest first.

        Intention: SURELY — the far end of the distance's error is still
        inside the scale. Two real concepts are never merged this way; a
        person's concept only takes in a found one (hidden, synthetic).
        """
        scale = self.closest_real()
        if scale is None:
            return []
        seen, r, error = self._upper()
        person = self._person()
        found = seen & ~(person.unsqueeze(1) & person.unsqueeze(0)) & (self._distance(r - error) < scale)
        d = self._distance(r)
        out = [(self.names[i], self.names[j], float(d[i, j])) for i, j in found.nonzero().tolist()]
        return sorted(out, key=lambda t: t[2])

    def apart(self, one: dict, other: dict) -> dict:
        """How far two combinations of names are, and whether surely as far as two real concepts: {"distance", "scale", "enough"}.

        Intention: a group becomes a concept of its own only when it is at
        least as far from its sibling as the closest two real concepts are,
        at the near end of the error. With no scale yet, `enough` is None —
        nothing to judge by.
        """
        scale = self.closest_real()
        r = between(self.gram, one, other)
        names = [n for n in list(one) + list(other) if n in self.gram.index]
        looks = min((float(self.gram.single["n"][self.gram.index[n]]) for n in names), default=0.0)
        error = 1.0 / math.sqrt(looks) if looks > 0 else 1.0
        near = distance(min(1.0, r + error))
        return {"distance": distance(r), "scale": scale, "enough": None if scale is None else near >= scale}
