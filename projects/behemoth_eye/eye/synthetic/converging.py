# WARP2/projects/behemoth_eye/eye/synthetic/converging.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/synthetic/converging.py
#  Used by   : synthetic/__init__.py, eye/eye.py (after each piece is seen),
#              eye/growing.py (merges tried through the creation cycle),
#              eye/keeping.py; eye/tests.
#  Uses      : eye/tags.py (_overlap); numpy; (stdlib) math.
#  Description:
#    When a tag-token nobody owns has converged into a concept. Each time a
#    piece is seen, every held token's tags are compared with every known
#    concept's tags on the same side: how much the places and strengths
#    agree, by a smooth overlap (a kernel cosine, -1..1: 1 is the same
#    places with the same sign). The agreement of every token with every
#    concept is kept as a running mean, and so is the usual agreement of
#    all of them and its spread. A token has converged into a concept when
#    it has agreed with it in more than one piece, and on average more than
#    tokens usually agree with concepts, by more than that usually varies —
#    judged against what was seen, never a set number. The merge itself is
#    tried through the creation cycle (growing.py): kept only if the Eye
#    does no worse on its held-back pieces.
#  User intention (the KG, synthetic pairs): "hold, process, and ultimately
#    merge these unassigned tokens into the canonical concepts they belong
#    to once convergence is reached."
# ============================================================================
"""Tokens converging into the concepts they belong to."""
from __future__ import annotations

import math

import numpy as np

from ..tags import _overlap


def _kernel(a: list, b: list) -> float:
    """Intention: the summed agreement of two sets of tags — strength times strength times how much they overlap."""
    if not a or not b:
        return 0.0
    centers = np.array([t.center for t in b], dtype=np.float64)
    spans = np.array([t.span for t in b], dtype=np.float64)
    strengths = np.array([t.strength for t in b], dtype=np.float64)
    return float(sum(t.strength * float((strengths * _overlap(centers, spans, t.center, t.span)).sum())
                     for t in a))


def agreement(a: list, b: list) -> float:
    """Intention: how much two sets of tags agree, -1..1 — a cosine in the overlap kernel."""
    size = math.sqrt(max(_kernel(a, a), 0.0) * max(_kernel(b, b), 0.0))
    return _kernel(a, b) / size if size > 0.0 else 0.0


class Convergence:
    """What every held token has agreed with, and how much tokens usually agree."""

    def __init__(self) -> None:
        """Intention: nothing measured yet."""
        self.pairs: dict = {}
        self.count, self.usual, self.square = 0, 0.0, 0.0

    @property
    def spread(self) -> float:
        """Intention: how much agreement usually varies (its standard deviation so far)."""
        return math.sqrt(self.square / self.count) if self.count > 1 else 0.0

    def _learn(self, value: float) -> None:
        """Intention: the usual agreement and its spread, updated by one more measure (Welford's way, exact)."""
        self.count += 1
        before = self.usual
        self.usual += (value - before) / self.count
        self.square += (value - before) * (value - self.usual)

    def offer(self, tags: list, held: set, known: set) -> None:
        """One piece's tags: every held token against every known concept that fired on the same side.

        Intention: `held` are the tokens synthetic pairs hold; `known` are
        concept and hidden pairs. A concept's tags count where a pair put
        them (it fired there); a token's where it was given.
        """
        by: dict = {}
        for tag in tags:
            if tag.name in held and tag.by == "token":
                by.setdefault(("token", tag.name, tag.side), []).append(tag)
            elif tag.name in known and tag.by.startswith("pair:"):
                by.setdefault(("concept", tag.name, tag.side), []).append(tag)
        tokens = [k for k in by if k[0] == "token"]
        concepts = [k for k in by if k[0] == "concept"]
        for _, token, side in tokens:
            for _, concept, other in concepts:
                if other != side:
                    continue
                value = agreement(by[("token", token, side)], by[("concept", concept, side)])
                self._learn(value)
                total, pieces = self.pairs.get((token, concept), (0.0, 0))
                self.pairs[(token, concept)] = (total + value, pieces + 1)

    def ready(self, held: set, known: set) -> list:
        """Every held token that has converged, with the concept it belongs to: (token, concept, why).

        Intention: each token goes to the one concept it agrees with most,
        and only past the usual agreement by its spread, in more than one
        piece.
        """
        bar = self.usual + self.spread
        best: dict = {}
        for (token, concept), (total, pieces) in self.pairs.items():
            if token not in held or concept not in known or pieces < 2:
                continue
            mean = total / pieces
            if mean > bar and (token not in best or mean > best[token][1]):
                best[token] = (concept, mean, pieces)
        return [(token, concept, f"agreed {mean:.3f} over {pieces} pieces (usual {self.usual:.3f}"
                 f" + spread {self.spread:.3f})") for token, (concept, mean, pieces) in sorted(best.items())]

    def forget(self, token: str) -> None:
        """Intention: a token that merged (or was defined) is no longer watched, so nothing old crowds what is new."""
        self.pairs = {k: v for k, v in self.pairs.items() if k[0] != str(token)}

    def kept(self) -> dict:
        """Intention: as plain data, for saving."""
        return {"pairs": [[t, c, total, n] for (t, c), (total, n) in self.pairs.items()],
                "count": self.count, "usual": self.usual, "square": self.square}

    def restore(self, kept: dict) -> None:
        """Intention: back exactly as saved."""
        self.pairs = {(t, c): (float(total), int(n)) for t, c, total, n in kept.get("pairs", [])}
        self.count, self.usual = int(kept.get("count", 0)), float(kept.get("usual", 0.0))
        self.square = float(kept.get("square", 0.0))
