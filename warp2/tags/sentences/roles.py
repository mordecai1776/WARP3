# WARP3/warp2/tags/sentences/roles.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/roles.py
#  Used by   : warp2/tags/sentences/tag.py (the role of each word of a
#              sentence), warp2/tags/sentences/tests/.
#  Uses      : warp2/tags/sentences/places.py (each word's place as numbers);
#              numpy.
#  Description:
#    THE ROLES A WORD CAN HAVE, FOUND AND NOT DECLARED - and HOW MANY OF THEM
#    THERE ARE IS FOUND TOO.
#      * Every word starts in one class. The class that pays most to split is
#        split in two, and so on, WHILE A SPLIT PAYS.
#      * A SPLIT PAYS WHEN THE TWO HALVES ARE FURTHER APART THAN THE SPREAD
#        INSIDE THEM. That is a ratio of the text's own measures - no count,
#        no size and no number of classes is set anywhere. It is the same
#        sentence grammar.py (Re-Pair) makes about a higher tag: it is made
#        only when what it saves is more than what it costs.
#      * The split is by the class's own strongest direction, so it is exact
#        and repeatable - no seed, no random start, the same classes every
#        time from the same text.
#      * A ROLE IS NAMED BY ITS OWN MOST CENTRAL WORD. So the roles read
#        `written`, `part`, `each` rather than "class 3", and nothing had to
#        be named by hand. Andrew, 2026-09-23: things can be "just called by
#        where they are in the structure of what it works with".
#    What this gives, measured 2026-12-01 on the warp's own prose: words that
#    act fall together (built, done, taken, found, written, checked), words
#    that name fall together (part, rule, number, group, word, field), and the
#    finite verbs (wrote, gave, writes, leaves) fall apart from the
#    participles - a finer split than verb and noun, because the text supports
#    a finer one.
#  User intention (Andrew, 2026-12-01 01:20: "then lets get the sentence parts
#    in"). No word list and no outside tagger: "instead of hard limits there
#    should be a design to make the need to have said limit not exist."
#    BUILD_LOG 2482.
# ============================================================================
"""The roles a word can have, found from the places words sit in, as many as the text supports."""
from __future__ import annotations

import numpy as np


def spread_in(places: np.ndarray) -> float:
    """Intention: how far the words of one class sit from their own middle, as one number (root mean square).

    This is the measure a split has to beat: a class whose words are all in nearly the same place has little
    spread and splitting it would be inventing a difference that is not there.
    """
    if places.shape[0] < 2:
        return 0.0
    middle = places.mean(axis=0, keepdims=True)
    return float(np.sqrt(np.mean(np.sum((places - middle) ** 2, axis=1))))


def two_halves(places: np.ndarray) -> np.ndarray:
    """Intention: the class cut in two along its OWN strongest direction - which half each word falls in.

    By the strongest direction and not by a random start, so the same text always gives the same classes. The cut
    is at the middle of that direction's own spread, which is where the two sides of it part.
    """
    middle = places.mean(axis=0, keepdims=True)
    centred = places - middle
    _left, _spread, right = np.linalg.svd(centred, full_matrices=False)
    along = centred @ right[0]
    return along >= float(np.mean(along))


def _told(places: np.ndarray) -> float:
    """Intention: what it costs to tell where these words are, given their own middle - the exact cost of saying a
    spread-out set of places, in nats: half the count times the directions times the log of the mean square
    distance from the middle. Places all in one spot cost nothing to tell apart."""
    rows, wide = places.shape
    if rows < 1:
        return 0.0
    middle = places.mean(axis=0, keepdims=True)
    off = float(np.mean(np.sum((places - middle) ** 2, axis=1)))
    # Intention: TWO PLACES CAN NEVER BE TOLD APART MORE FINELY THAN ONE PART IN HOWEVER MANY PLACES THERE ARE.
    # Each place is one length long, so one part in `rows` is the finest difference this many of them can express;
    # a class tighter than that is counted as that tight and no tighter. Without this floor a class whose words
    # sit in exactly one spot came out costing NOTHING to tell apart (log of nothing is not a number, so it was
    # read as zero), which made a perfect split look dearer than no split at all - measured 2026-12-01 on a test
    # corpus whose two halves were exactly the acts and exactly the names, and the split was refused.
    off = max(off, 1.0 / float(rows))
    return 0.5 * rows * wide * float(np.log(off))


def split_pays(places: np.ndarray, side: np.ndarray) -> bool:
    """Intention: whether these two halves are really two places and not one place with noise.

    THE RULE, and the only one: TELLING THE TWO HALVES APART MUST COST LESS THAN TELLING THE WHOLE CLASS AT ONCE,
    counting what the second middle itself costs to keep. The cost of a middle is half its directions times the
    log of how many words it was worked out from - the exact price of a measure taken from that many things. So
    nothing is chosen here either: the comparison is arithmetic on the text's own places, and a split that only
    describes noise costs more than it saves and is refused.
    (Measured 2026-12-01: an earlier rule asked that the two middles be further apart than the spread inside the
    halves. On places made one length each, in thirty directions, the spread inside any half is near one while
    two real classes' middles are a third of that apart - so that rule refused every split and found one role for
    1,200 words. It was the wrong comparison, not the wrong idea: spread between is not the same measure as cost.)
    """
    here, there = places[side], places[~side]
    if here.shape[0] < 1 or there.shape[0] < 1:
        return False
    one_middle = _told(places)
    two_middles = _told(here) + _told(there) + 0.5 * places.shape[1] * float(np.log(places.shape[0]))
    return two_middles < one_middle


def grown(places: np.ndarray) -> list:
    """Intention: the classes, as lists of row numbers - split while splitting pays, worst spread first.

    Worst spread first because that is the class most likely to be two places; the loop ends when no class left
    can be split for a reason the text supports, so how many classes there are is the text's answer.
    """
    classes = [np.arange(places.shape[0])]
    while True:
        best, best_spread = None, 0.0
        for at, rows in enumerate(classes):
            if rows.size < 2:
                continue
            spread = spread_in(places[rows])
            if spread > best_spread:
                best, best_spread = at, spread
        if best is None:
            return classes
        rows = classes[best]
        side = two_halves(places[rows])
        if not split_pays(places[rows], side):
            # Intention: the widest class cannot be split for a reason the text supports, so no narrower one can
            # either - every remaining class has less spread to explain than this one. The classes are found.
            return classes
        classes[best:best + 1] = [rows[side], rows[~side]]


def named(places: np.ndarray, rows: np.ndarray, vocabulary, counts=None) -> str:
    """Intention: a class's name - ITS COMMONEST WORD, so the name says what the role is in a word a person
    already knows: `the` for the class `the` is in, `file` for the names, `read` for the participles.

    Why the commonest and not the most central: both are exact, but a class's commonest word is the one its role
    is most often played by, which is what a reader wants from a name, and it needs no tolerance around the
    middle - a tolerance would be a number somebody picked. With no counts to go by (a caller that has places
    and nothing else) the word nearest the middle is the name, which needs no number either.
    """
    if counts is not None:
        return str(max((vocabulary[int(row)] for row in rows), key=lambda word: int(counts[word])))
    here = places[rows]
    middle = here.mean(axis=0, keepdims=True)
    return str(vocabulary[int(rows[int(np.argmin(np.sum((here - middle) ** 2, axis=1)))])])


class Roles:
    """Intention: which role each word has, what each role is called, and where each role's middle is."""

    def __init__(self, of_word: dict, middles: dict) -> None:
        """Intention: the word-to-role names, and each role's middle place (so an unseen word can be placed)."""
        self.of_word = dict(of_word)
        self.middles = {str(name): np.asarray(middle, dtype=np.float64) for name, middle in middles.items()}

    @classmethod
    def found(cls, places: np.ndarray, vocabulary, counts=None) -> "Roles":
        """Intention: the roles found in these places - the classes grown, then each named by a word of its own."""
        of_word, middles = {}, {}
        for rows in grown(places):
            if rows.size == 0:
                continue
            name = named(places, rows, vocabulary, counts)
            while name in middles:   # Intention: two classes whose central word is the same word cannot both own it
                name = f"{name} {rows.size}"
            middles[name] = places[rows].mean(axis=0)
            for row in rows:
                of_word[str(vocabulary[int(row)])] = name
        return cls(of_word, middles)

    def role_of(self, word: object) -> str:
        """Intention: the role of a word the roles were found from, or "" for a word they were not."""
        return self.of_word.get(str(word or "").lower(), "")

    def nearest_role(self, place) -> str:
        """Intention: the role whose middle is nearest a place - how a word the roles never saw is placed, from
        where it sits in the sentence it is in - OR "" when being nearest means nothing.

        Nearest is only an answer if it is NEARER THAN THE ROLES ARE TO EACH OTHER. A word seen in one short
        sentence has almost no neighbours to go by, so its place lands in the middle of everything and the
        nearest role is whichever happens to be a hair closer. Measured 2026-12-01: "The gardener planted three
        enormous tomatoes beside the fence." gave gardener a name-role and tomatoes a participle-role off one
        sentence each. So the answer is given only when the word sits closer to that role than the roles
        typically sit from one another - the data's own scale, no number chosen - and "" otherwise, which says
        plainly that nothing is known yet instead of naming a role nothing supports.
        """
        if not self.middles:
            return ""
        place = np.asarray(place, dtype=np.float64)
        names = list(self.middles)
        off = {name: float(np.sum((self.middles[name] - place) ** 2)) for name in names}
        nearest = min(names, key=lambda name: off[name])
        if len(names) < 2:
            return nearest
        apart = [float(np.sum((self.middles[one] - self.middles[other]) ** 2))
                 for at, one in enumerate(names) for other in names[at + 1:]]
        return nearest if off[nearest] < float(np.mean(apart)) else ""

    def words_of(self, name: object) -> list:
        """Intention: every word of one role, sorted - what a person reads to see what a role turned out to be."""
        return sorted(word for word, role in self.of_word.items() if role == str(name))

    def said(self) -> dict:
        """Intention: what was found, in a form a turn can say and a file can keep: each role and how many words."""
        counts: dict = {}
        for role in self.of_word.values():
            counts[role] = counts.get(role, 0) + 1
        return {"roles": len(self.middles), "words": len(self.of_word),
                "each": dict(sorted(counts.items(), key=lambda pair: -pair[1]))}
