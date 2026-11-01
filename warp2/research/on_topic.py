# WARP2/warp2/research/on_topic.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/on_topic.py
#  Used by   : warp2/research/look.py (how much each source is about its
#              question, kept on the source as a signal for review and training).
#  Uses      : stdlib math, re.
#  Description:
#    Whether a source is about the question it was found for. A word's weight
#    is how rare it is among every question the warp has asked (inverse
#    document frequency): words every question has — "what", "usual", "best",
#    "practices" — weigh almost nothing, and the question's own subject weighs
#    most. The share is how much of the weight of the question's distinctive
#    words a source carries, 0 to 1. There is no list of words.
#    Nothing is thrown away by it (Andrew, 2026-09-25: "of course most are
#    nonsense they go to training"); the share is kept on the source.
#  User intention (Andrew): "There is no list of junk words and there must not
#    be one." 2026-09-25: "so are you saying that the amount of new thing was
#    real" — measured that morning: 176 questions "answered", nearly all with
#    papers on other subjects (hurricanes, foster care, the Bechdel test).
# ============================================================================
from __future__ import annotations

import math
import re

def _one(word: str) -> str:
    """Intention: a plural folded to its one — "engines" is "engine", "libraries" is "library" — by its shape, not a list."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def words(text: str) -> list:
    """Intention: a text's words — lower case, letters and digits, names split at _ . : - /, plurals folded."""
    return [_one(w) for w in re.findall(r"[a-z0-9]+", str(text or "").lower())]


def rarity(questions) -> dict:
    """Intention: each word's weight over all questions: log of how many questions there are over how many use it."""
    asked = [set(words(q)) for q in questions if str(q or "").strip()]
    count: dict = {}
    for seen in asked:
        for word in seen:
            count[word] = count.get(word, 0) + 1
    total = len(asked)
    weights = {word: math.log((total + 1) / (n + 0.5)) for word, n in count.items()}
    # Intention: a key no word can be — the weight of a word never seen.
    return weights | {"": math.log(total + 2)}


def distinctive(question: str, weight: dict) -> dict:
    """The question's own words: those weighing at least the mean of its words. {word: weight}.

    Intention: the mean is the question's own — a question of common words and
    one rare name keeps the name; one of all rare words keeps most of them.
    A word never seen before weighs as much as the rarest can.
    """
    unseen = weight.get("", 1.0)
    own = {w: weight.get(w, unseen) for w in set(words(question))}
    if not own:
        return {}
    mean = sum(own.values()) / len(own)
    return {w: v for w, v in own.items() if v >= mean}


def share(text: str, question: str, weight: dict) -> float:
    """Intention: the part of the question's distinctive weight the text carries, 0 to 1."""
    own = distinctive(question, weight)
    total = sum(own.values())
    if total <= 0:
        return 0.0
    present = set(words(text))
    return sum(v for w, v in own.items() if w in present) / total
