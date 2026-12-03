# WARP3/warp2/tags/saving.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/saving.py
#  Used by   : warp2/store/overgraph.py (which form a term's name is kept in);
#              warp2/tags/tests/test_how_a_tag_is_saved_is_on_the_improvement_line.py;
#              warp2/improve/ - the models' own route for proposing a better form (see below).
#  Uses      : warp2/tags/worth.py (naming, saying - the same arithmetic the keeping rule uses);
#              warp2/tags/structure/ways.py (plainly).
#  Description:
#    HOW A TAG IS SAVED - ONE PLACE, SEVERAL WAYS, THE SMALLEST WINS, AND A NEW WAY IS A CLASS.
#    Andrew, 2026-12-01: "lets have how it is saved on the self improvement line."
#    THE SELF-IMPROVEMENT LINE is warp2/improve/: a model writes a changed part of the warp into
#    projects/_warp_self/, it is proven in a full copy of the warp with the new part in place, and it is swapped
#    into the live tree at the next restart with the old file archived. For that line to be able to improve HOW A
#    TAG IS SAVED, two things have to be true of this file, and they are what it is built for:
#      1. THE DECISION IS IN ONE PLACE. Nothing else in the tree decides a tag's saved form, so a model has one
#         file to change and the change cannot be half-made.
#      2. THERE IS A TEST A NEW WAY MUST PASS. `reads_back` is it: a way that cannot give the name back exactly,
#         for every name it claims to take, is not a way. The improvement line proves a proposed way with that,
#         and `smallest` then uses it only where it really is smaller - so a worse way costs nothing but the
#         reading, and a better one is taken up with nobody deciding to.
#    THE WAYS, each a small class: AS IT IS (the characters); AS ITS WORDS (the names of the tags its own words
#    already are - a phrase of three known words costs three names, not nineteen characters); AFTER ONE BEFORE
#    (the characters it does not share with a tag already held, for names that come in families).
#    WHICH IS USED IS MEASURED, NEVER ASSUMED - the same rule as everywhere else in this tree: read them all,
#    keep the smallest, and say which won so a reader can see the choice being made.
#  User intention (Andrew, 2026-12-01): "lets have how it is saved on the self improvement line". BUILD_LOG 2501.
# ============================================================================
"""How a tag's name is saved: several ways, each read back exactly, the smallest kept."""
from __future__ import annotations

from warp2.tags.worth import naming, saying


class Book:
    """Intention: the little a way needs to know about the tags already held - a word's number and a number's
    word, and how many there are. A store hands in its own; a test hands in a dict."""

    def __init__(self, words=()) -> None:
        """Intention: the words already tags, in order, so a number is a place in that order."""
        self.words = list(words)
        self._at = {word: at for at, word in enumerate(self.words)}

    def number_of(self, word: str):
        """Intention: the number of a word already a tag, or nothing when it is not one yet."""
        return self._at.get(str(word))

    def word_of(self, number: int) -> str:
        """Intention: the word of a number; the empty string when there is none, so a reader never raises."""
        at = int(number)
        return self.words[at] if 0 <= at < len(self.words) else ""

    def how_many(self) -> int:
        """Intention: how many tags there are - what naming one of them costs."""
        return len(self.words)


class AsItIs:
    """Intention: the name written out, character by character. The way that always works, and the floor the
    others have to beat."""

    name = "as it is"

    def takes(self, name: str, book: Book) -> bool:
        """Intention: every name."""
        return True

    def bits(self, name: str, book: Book) -> float:
        """Intention: the bits of writing it with nothing known."""
        return saying(name)

    def keep(self, name: str, book: Book) -> str:
        """Intention: itself."""
        return str(name)

    def back(self, kept: str, book: Book) -> str:
        """Intention: itself."""
        return str(kept)


class AsItsWords:
    """Intention: THE NAME AS THE NAMES OF THE TAGS ITS OWN WORDS ALREADY ARE.

    A phrase is made of words and the words are tags too (the overgraph's points), so a phrase of three known
    words costs three names and not nineteen characters. This is the way that pays on the real store, where a
    phrase's words are nearly always already there, and it is why "how it is saved" was worth asking about.
    """

    name = "as its words"

    def takes(self, name: str, book: Book) -> bool:
        """Intention: a name whose every word is already a tag - one unknown word and this way cannot say it."""
        words = str(name).split()
        return bool(words) and all(book.number_of(word) is not None for word in words)

    def bits(self, name: str, book: Book) -> float:
        """Intention: how many words there are, said, and then one name each."""
        words = str(name).split()
        return saying(str(len(words))) + len(words) * naming(book.how_many())

    def keep(self, name: str, book: Book) -> str:
        """Intention: the numbers of its words, in order."""
        return " ".join(str(book.number_of(word)) for word in str(name).split())

    def back(self, kept: str, book: Book) -> str:
        """Intention: the words of those numbers, in order."""
        return " ".join(book.word_of(int(one)) for one in str(kept).split() if one)


class AfterOneBefore:
    """Intention: the characters a name does NOT share with a tag already held, for names that come in families -
    "the fields form" after "the fields way" is four characters and a name, not fifteen characters."""

    name = "after one before"

    def __init__(self) -> None:
        """Intention: nothing held; the nearest is found per name."""
        self._nearest = {}

    def _best(self, name: str, book: Book):
        """Intention: the held tag sharing the longest beginning with this name, and how much it shares."""
        best, shared = None, 0
        for at, word in enumerate(book.words):
            common = 0
            for one, other in zip(str(name), str(word)):
                if one != other:
                    break
                common += 1
            if common > shared:
                best, shared = at, common
        return best, shared

    def takes(self, name: str, book: Book) -> bool:
        """Intention: a name that shares a beginning with something held, and is not that thing."""
        at, shared = self._best(name, book)
        self._nearest[str(name)] = (at, shared)
        return at is not None and 0 < shared < len(str(name))

    def bits(self, name: str, book: Book) -> float:
        """Intention: the name of the one it follows, how much it shares, and the rest written out."""
        at, shared = self._nearest.get(str(name)) or self._best(name, book)
        if at is None:
            return float("inf")
        return naming(book.how_many()) + saying(str(shared)) + saying(str(name)[shared:])

    def keep(self, name: str, book: Book) -> str:
        """Intention: which one it follows, how much it shares, and the rest."""
        at, shared = self._nearest.get(str(name)) or self._best(name, book)
        return f"{at} {shared} {str(name)[shared:]}"

    def back(self, kept: str, book: Book) -> str:
        """Intention: the beginning of the one it follows, and the rest."""
        at, shared, rest = str(kept).split(" ", 2)
        return book.word_of(int(at))[:int(shared)] + rest


def ways() -> tuple:
    """Intention: THE ONE PLACE A WAY IS ADDED. The improvement line changes this file and nothing else, and a
    way it adds here is read like the rest and used only where it is smaller."""
    return (AsItIs(), AsItsWords(), AfterOneBefore())


def reads_back(way, name: str, book: Book) -> bool:
    """Intention: THE TEST A NEW WAY MUST PASS - it gives the name back exactly, or it is not a way.

    This is what the improvement line proves a proposed way with, so a model may try anything at all as long as
    nothing is lost by it.
    """
    try:
        if not way.takes(name, book):
            return True   # Intention: a way that does not claim a name is not wrong about it
        return way.back(way.keep(name, book), book) == str(name)
    except Exception:  # fault: ok a way that raises has failed its own test, which is the answer
        return False


def smallest(name: str, book: Book) -> dict:
    """Intention: every way read, the smallest kept, and WHICH WON SAID OUT LOUD - so a reader can see the
    choice being made instead of trusting it.

    A way that cannot take the name, or cannot give it back, is not used however small it claims to be: smaller
    and wrong is not smaller.
    """
    out = []
    for way in ways():
        if not way.takes(name, book) or not reads_back(way, name, book):
            continue
        out.append((way.bits(name, book), way.name, way.keep(name, book)))
    out.sort()
    bits, won, kept = out[0]
    return {"way": won, "bits": round(bits, 1), "kept": kept, "of_as_it_is": round(bits / saying(name), 3),
            "ways_that_could": [one[1] for one in out]}
