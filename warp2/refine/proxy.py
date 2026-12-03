# WARP3/warp2/refine/proxy.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/proxy.py
#  Used by   : warp2/refine/value.py (what each group is worth), warp2/refine/
#              curve.py (the level a block trains to), warp2/refine/refinery.py.
#  Uses      : stdlib collections, math, re.
#  Description:
#    The fresh network the refinery measures with: a word n-gram model
#    trained on weighted rows in one pass and scored by how well it predicts
#    held-out rows (mean log-probability a word). Trained by adding counts, so
#    leaving one group out is subtracting that group's counts — every group
#    is measured without training again.
#  User intention (Andrew, 2026-09-23): a block that "will train a fresh
#    network of any kind to a expected level". This is the small, fast
#    stand-in the field uses to judge data before the real training (DoReMi,
#    arXiv 2305.10429, weighs domains with a small proxy model); any learner
#    with `fit`, `without` and `score` can take its place.
# ============================================================================
from __future__ import annotations

import math
import re
from collections import Counter

_WORD = re.compile(r"\w+|[^\w\s]")


def words(text: str) -> list:
    """Intention: a text as its words and marks, lower case, with a start and an end."""
    return ["<s>"] + _WORD.findall(str(text or "").lower()) + ["</s>"]


class Counts:
    """A trained n-gram model: weighted counts of each gram and of what it follows."""

    def __init__(self, order: int) -> None:
        """Intention: start an empty n-gram count of this order: grams, their heads, and the words seen."""
        self.order = int(order)
        self.grams: Counter = Counter()
        self.heads: Counter = Counter()
        self.vocab: set = set()

    def add(self, text: str, weight: float = 1.0) -> None:
        """Intention: one text's grams, counted at its weight."""
        seen = words(text)
        self.vocab.update(seen)
        for i in range(1, len(seen)):
            head = tuple(seen[max(0, i - self.order + 1):i])
            self.grams[head + (seen[i],)] += weight
            self.heads[head] += weight

    def minus(self, other: "Counts") -> "Counts":
        """Intention: this model with another's counts taken out — leaving a group out without training again."""
        out = Counts(self.order)
        out.grams, out.heads, out.vocab = self.grams.copy(), self.heads.copy(), self.vocab
        out.grams.subtract(other.grams)
        out.heads.subtract(other.heads)
        return out


class NgramLearner:
    """Fit, leave out, and score — the learner the refinery weighs data with."""

    def __init__(self, order: int = 2) -> None:
        """Intention: set the n-gram order and the shared vocabulary size used for smoothing (0 means
        use the model's own).
        """
        self.order = int(order)
        # Intention: ONE VOCABULARY FOR EVERY SCORE BEING COMPARED. Add-one
        # smoothing spreads its mass over the vocabulary; scored over each
        # model's own, a model that saw more words is charged more for every
        # word — measured 2026-09-23: more rows gave a WORSE level. Set with
        # `over(texts)` to the whole pool's words; 0 falls back to the model's.
        self.vocab_size = 0

    def over(self, texts) -> "NgramLearner":
        """Intention: fix the vocabulary to every word in these texts, so scores on them compare."""
        seen = set()
        for text in texts:
            seen.update(words(text))
        self.vocab_size = len(seen)
        return self

    def fit(self, texts, weights=None) -> Counts:
        """Intention: one pass; a row's weight is how many times it counts."""
        model = Counts(self.order)
        for index, text in enumerate(texts):
            model.add(text, float(weights[index]) if weights is not None else 1.0)
        return model

    def score(self, model: Counts, texts) -> float:
        """Mean log-probability a word of held-out texts — higher is better.

        Intention: ADD-ONE SMOOTHING over the model's own vocabulary, so a word
        it never saw costs, and is never impossible.
        """
        total, count = 0.0, 0
        size = (self.vocab_size or max(1, len(model.vocab))) + 1
        for text in texts:
            seen = words(text)
            for i in range(1, len(seen)):
                head = tuple(seen[max(0, i - model.order + 1):i])
                hit = max(0.0, model.grams.get(head + (seen[i],), 0.0))
                total += math.log((hit + 1.0) / (max(0.0, model.heads.get(head, 0.0)) + size))
                count += 1
        return total / count if count else 0.0
