# WARP3/warp2/webs/connect/forms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/forms.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy, warp2/webs/connect/tables.py (HASHES).
#  Description:
#    UNIVERSAL FORMS, LIFTED LEVEL AFTER LEVEL. Tags held by nearly the same
#    things always come together - the words of one sentence, one note
#    copied into many things. Each level joins tags (and the forms the
#    level before made) whose holders overlap closely enough, judged from
#    their sixteen min-hashes: the first level only those that agree on all
#    of them (held by the same things), each next level on one fewer, the
#    last on three quarters - below which two notions are as much apart as
#    together.
#    A form's min-hashes are the least of its parts' (the min-hash of their
#    holders put together), so the next level joins forms into forms. It
#    stops at the first level that joins nothing - the level gave nothing
#    back. Candidates are found in bands of two min-hashes (a pair agreeing
#    in a band is compared on all of them), never every pair of tags.
#    Each form is named by its smallest tag, so a form that stays the same
#    from pass to pass keeps its number.
#  User intention (Andrew, 2026-11-13 15:48): "find the average bases to a
#    point of resolution ... and do it all over again until there is no more
#    gain"; 2026-11-15 02:14: "a nested form"; 01:43: "universal forms".
#    BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect.tables import HASHES

# Intention: how many of the min-hashes must agree at each level - all, then one fewer each level, down to three
# quarters.
LEVELS = tuple(range(HASHES, HASHES - HASHES // 4 - 1, -1))
# Intention: the min-hashes looked at together to find candidates; HASHES // BAND bands.
BAND = 2


class Joins:
    """Intention: which tags are in which form so far (each form's members point at one of them)."""

    def __init__(self, count: int) -> None:
        """Intention: every tag its own form to begin with."""
        self.up = list(range(count))

    def root(self, i: int) -> int:
        """Intention: the member a form's members point at (paths shortened as they are walked)."""
        top = i
        while self.up[top] != top:
            top = self.up[top]
        while self.up[i] != top:
            self.up[i], i = top, self.up[i]
        return top

    def join(self, a: int, b: int) -> bool:
        """Intention: two forms made one; whether they were two."""
        ra, rb = self.root(a), self.root(b)
        if ra == rb:
            return False
        self.up[max(ra, rb)] = min(ra, rb)
        return True

    def roots(self) -> np.ndarray:
        """Intention: each tag's form, as the place of the member its form points at."""
        return np.asarray([self.root(i) for i in range(len(self.up))], dtype=np.int64)


def _sketch_of_forms(sketch: np.ndarray, roots: np.ndarray) -> tuple:
    """Intention: (the forms' places, each form's min-hashes - the least over its members)."""
    forms, inverse = np.unique(roots, return_inverse=True)
    out = np.full((len(forms), sketch.shape[1]), np.iinfo(np.int64).max, dtype=np.int64)
    order = np.argsort(inverse, kind="stable")
    begins = np.flatnonzero(np.r_[True, inverse[order][1:] != inverse[order][:-1]])
    out[:] = np.minimum.reduceat(sketch[order], begins, axis=0)
    return forms, out


def _candidates(sketch: np.ndarray) -> tuple:
    """Intention: (i, j) arrays of forms that agree on every min-hash of some band - neighbours in each band's
    order - each pair once."""
    found = []
    for band in range(0, sketch.shape[1], BAND):
        keys = sketch[:, band:band + BAND]
        order = np.lexsort(keys.T[::-1])
        same = np.flatnonzero(np.all(keys[order][1:] == keys[order][:-1], axis=1))
        if len(same):
            first, second = order[same], order[same + 1]
            found.append(np.stack([np.minimum(first, second), np.maximum(first, second)], axis=1))
    if not found:
        return np.empty(0, np.int64), np.empty(0, np.int64)
    pairs = np.unique(np.concatenate(found), axis=0)
    return pairs[:, 0], pairs[:, 1]


def units(tags: np.ndarray, sketch: np.ndarray, say=None) -> tuple:
    """Intention: (each tag's form, named by the form's smallest tag; how many forms each level made). Tags come
    ordered by their number."""
    if len(tags) == 0:
        return np.asarray(tags, dtype=np.int64), []
    joins = Joins(len(tags))
    made = []
    for need in LEVELS:
        roots = joins.roots()
        forms, form_sketch = _sketch_of_forms(sketch, roots)
        joined = 0
        first, second = _candidates(form_sketch)
        agree = np.sum(form_sketch[first] == form_sketch[second], axis=1) if len(first) else np.empty(0)
        for i, j in zip(first[agree >= need].tolist(), second[agree >= need].tolist()):
            if joins.join(int(forms[i]), int(forms[j])):
                joined += 1
        made.append(joined)
        if say is not None:
            say(f"forms: level needing {need} of {sketch.shape[1]} - {joined:,} joined")
        if joined == 0:
            break
    roots = joins.roots()
    # Intention: tags come ordered by number, and a form's root is its smallest member's place - so the root's tag
    # is the form's smallest tag.
    return tags[roots], made
