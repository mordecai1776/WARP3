# WARP3/warp2/tags/sentences/places.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/places.py
#  Used by   : warp2/tags/sentences/roles.py (the classes are found from these
#              profiles), warp2/tags/sentences/tag.py (an unknown word's place
#              in the sentence it is in), warp2/tags/sentences/tests/.
#  Uses      : warp2/tags/sentences/words.py (sentences_of); numpy.
#  Description:
#    WHERE A WORD SITS, AS A NUMBER. A word's place is which words come
#    immediately before it and immediately after it, counted over a FRAME: the
#    commonest words of the text itself, which are the words that frame every
#    other word (the, a, is, of, to ...). The frame is taken from the text and
#    never listed, so a corpus in another language or another subject brings
#    its own frame.
#      * Left and right are kept apart. "the record" and "record the" put
#        `record` in different places, and that difference is most of what
#        tells a word that names from a word that acts.
#      * ^ and $ stand for the start and end of a sentence, which are places
#        like any other: a word that often opens a sentence sits differently
#        from one that never does.
#      * The counts become SHARES of that word's own places, so a word seen a
#        thousand times and one seen ten can be compared at all.
#      * Then each frame place is divided by how much it varies across words
#        (whitened), because a place every word shares says nothing about any
#        of them, and one only a few words have says a great deal.
#    How big the frame is and how many words are profiled are not set here:
#    they are asked for by the caller, which works them out from the text
#    (roles.py), so nothing in this file is a number anybody chose.
#  User intention (Andrew, 2026-12-01): a word's role found from where it sits.
#    "Earn meaning from use" is already how the tag network weighs a tag; this
#    is the same idea one level down, inside a sentence. BUILD_LOG 2482.
# ============================================================================
"""Each word's place in a sentence, as a profile of the words around it."""
from __future__ import annotations

import collections

import numpy as np

START = "^"     # Intention: before the first word of a sentence - a place, not a word.
END = "$"       # Intention: after the last word of a sentence.


def worth_measuring(counts) -> list:
    """Intention: THE WORDS COMMON ENOUGH TO HAVE A PLACE WORTH MEASURING - the ones said more often than the
    average word, commonest first.

    One rule, no number: a word seen fewer times than the average word has a profile that is mostly empty, and an
    empty profile is noise wearing a word's name. Measured 2026-12-01 on the warp's own prose: 18,531 distinct
    words, average count 55.5, and the 1,762 words above it cover 90.7% of everything written.
    """
    if not counts:
        return []
    average = sum(counts.values()) / len(counts)
    return sorted((word for word, many in counts.items() if many > average), key=lambda word: -counts[word])


def frame_words(counts, vocabulary) -> list:
    """Intention: THE FRAME - the same rule once more, one level in: of the words worth measuring, the ones said
    more often than those average out at. The words that frame the words.

    Measured the same day: of the 1,762 worth measuring, 341 are above their own average and they cover 67.1% of
    all tokens - which is what a frame should be, the handful of words everything else sits beside.
    """
    inside = [counts[word] for word in vocabulary]
    if not inside:
        return [START, END]
    average = sum(inside) / len(inside)
    return [START, END] + [word for word in vocabulary if counts[word] > average]


def counted(sentences) -> collections.Counter:
    """Intention: how often each word appears across every sentence - what the frame and the vocabulary come from."""
    found: collections.Counter = collections.Counter()
    for sentence in sentences:
        found.update(sentence)
    return found


def frame_of(counts, how_many: int) -> list:
    """Intention: the frame - the commonest words, which are what every other word sits beside. START and END are
    always in it, because the edges of a sentence are places too."""
    return [START, END] + [word for word, _ in counts.most_common(int(how_many))]


def profiles(sentences, vocabulary, frame) -> np.ndarray:
    """Intention: one row a word, holding how often each frame word was on its left and on its right.

    The row is twice the frame's length: left places first, then right places. A neighbour that is not in the
    frame is not counted - it is a word being profiled itself, and counting it would make the profile depend on
    how common that word happens to be rather than on the shape of the place.
    """
    place = {word: at for at, word in enumerate(frame)}
    where = {word: at for at, word in enumerate(vocabulary)}
    wide = len(frame)
    found = np.zeros((len(vocabulary), 2 * wide), dtype=np.float64)
    for sentence in sentences:
        for at, word in enumerate(sentence):
            row = where.get(word)
            if row is None:
                continue
            before = place.get(sentence[at - 1] if at else START)
            after = place.get(sentence[at + 1] if at + 1 < len(sentence) else END)
            if before is not None:
                found[row, before] += 1.0
            if after is not None:
                found[row, wide + after] += 1.0
    return found


def shares(found: np.ndarray) -> np.ndarray:
    """Intention: each word's counts as shares of its own total, so a common word and a rare one can be compared."""
    return found / np.maximum(found.sum(axis=1, keepdims=True), 1.0)


def whitened(share: np.ndarray) -> np.ndarray:
    """Intention: each place divided by how much it varies across words, and centred - a place every word shares
    says nothing, a place few words have says much. A place no word varies in is left alone rather than divided
    by nothing."""
    spread = share.std(axis=0, keepdims=True)
    out = share / np.where(spread > 0.0, spread, 1.0)
    return out - out.mean(axis=0, keepdims=True)


def directions(whitened_rows: np.ndarray, how_many: int) -> np.ndarray:
    """Intention: the profiles turned to their own strongest directions and made one length each, so two words are
    near when their places are alike and not when one word is simply more common.

    `how_many` directions are kept - asked for by the caller, which works it out from the text. Fewer rows or
    places than that keeps what there is.
    """
    kept = max(1, min(int(how_many), *whitened_rows.shape))
    left, spread, _right = np.linalg.svd(whitened_rows, full_matrices=False)
    turned = left[:, :kept] * spread[:kept]
    return turned / np.maximum(np.linalg.norm(turned, axis=1, keepdims=True), 1e-12)


class Turn:
    """Intention: the very same way from raw counts to a place, KEPT - so a word the roles never saw can be put in
    the same space as the words they were found from, instead of a space of its own where no middle means anything.

    It holds the frame, how much each place varied, where the middle of them all was, and the directions. A word
    met later in a sentence is counted over the same frame and sent the same way through.
    """

    def __init__(self, frame, spread, middle, directions_kept) -> None:
        """Intention: the frame words, each place's spread and middle, and the directions to turn to."""
        self.frame = list(frame)
        self.spread = np.asarray(spread, dtype=np.float64)
        self.middle = np.asarray(middle, dtype=np.float64)
        self.directions = np.asarray(directions_kept, dtype=np.float64)

    def place_of(self, counted_row) -> np.ndarray:
        """Intention: one word's raw counts sent the same way through - shares, whitened, turned, one length."""
        row = np.asarray(counted_row, dtype=np.float64).reshape(1, -1)
        row = row / max(float(row.sum()), 1.0)
        row = row / np.where(self.spread > 0.0, self.spread, 1.0) - self.middle
        out = row @ self.directions
        return (out / max(float(np.linalg.norm(out)), 1e-12))[0]


def _whitened_from(counted_rows: np.ndarray) -> tuple:
    """Intention: the one way from raw counts to centred, whitened places - used for the real counts and for the
    shuffled ones alike, so the noise floor is measured through exactly the same arithmetic the data goes through."""
    share = shares(counted_rows)
    spread = share.std(axis=0, keepdims=True)
    scaled = share / np.where(spread > 0.0, spread, 1.0)
    middle = scaled.mean(axis=0, keepdims=True)
    return scaled - middle, spread, middle


def above_noise(counted_rows: np.ndarray) -> int:
    """Intention: HOW MANY DIRECTIONS CARRY SOMETHING RATHER THAN NOTHING - MEASURED, not chosen.

    The same profiles are shuffled along each row: every word keeps its own counts and its own total, and only
    which PLACE each count belonged to is destroyed. Whatever structure survives that is structure the data never
    had - it is what chance alone makes out of these totals. The directions kept are the ones stronger than the
    strongest of those. So the cut is the data's own noise floor and no number is picked.
    The shuffle is seeded from the counts themselves, so the same text always gives the same floor and the same
    roles; a seed somebody chose would be a number in the design.
    Measured 2026-12-01 on the warp's own prose: 686 directions, chance's strongest 64.7, and 35 above it.
    (Rules tried first and refused, all on the same text: every direction - 7 roles, with prepositions and verbs
    in one class and `should` among the prepositions; those above the average singular value - 325 directions and
    the same 7; the biggest drop - one direction and one role. The noise floor gave 22 roles that hold up word by
    word, which is why it is the rule.)
    """
    centred, _spread, _middle = _whitened_from(counted_rows)
    _left, along, _right = np.linalg.svd(centred, full_matrices=False)
    maker = np.random.default_rng(int(np.rint(counted_rows.sum())) % (2 ** 63))
    chance = np.array([maker.permutation(row) for row in counted_rows])
    shuffled, _s, _m = _whitened_from(chance)
    _l, noise, _r = np.linalg.svd(shuffled, full_matrices=False)
    return max(1, int(np.sum(along > float(noise.max()))))


def places_of(sentences, vocabulary, frame) -> tuple:
    """Intention: the whole way through in one call - counts, shares, whitened, as many directions as carry
    something - one row a word, AND the way itself (a Turn), so the same way can be walked again for a word met
    later. Nothing here is given a number: every size comes from the text."""
    counted_rows = profiles(sentences, vocabulary, frame)
    centred, spread, middle = _whitened_from(counted_rows)
    kept = min(above_noise(counted_rows), *centred.shape)
    left, along, right = np.linalg.svd(centred, full_matrices=False)
    turned = left[:, :kept] * along[:kept]
    rows = turned / np.maximum(np.linalg.norm(turned, axis=1, keepdims=True), 1e-12)
    return rows, Turn(frame, spread, middle, right[:kept].T)
