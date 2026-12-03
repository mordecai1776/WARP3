# WARP3/warp2/tags/structure/ways.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/ways.py
#  Used by   : warp2/tags/structure/tests/test_the_ways_are_weighed_by_how_they_have_done.py; the coders built on
#              this package.
#  Uses      : (stdlib) collections, math.
#  Description:
#    SEVERAL EXACT WAYS OF SAYING WHERE THE NEXT THING IS, MIXED BY HOW WELL EACH HAS DONE SO FAR.
#    Every way gives a whole chance for the thing in hand. They are mixed with each way's weight being its OWN
#    ACCUMULATED LIKELIHOOD - the exact Bayesian weight, not a number anybody chose - so:
#      * a way that predicts well takes the weight over, and the mixture is as good as it;
#      * a way that predicts nothing loses its weight by itself and costs almost nothing;
#      * THE MIXTURE CANNOT BE MUCH WORSE THAN ITS BEST WAY, and measured three times on 2026-12-01 it came out
#        EQUAL to its best way to three figures.
#    Every way learns as it reads, so NOTHING of any of them is written. Andrew, 2026-12-01 02:04: "Table size
#    does not matter only the part" - the ways may hold as much as they like, because the reader builds the same
#    ones from what it has already taken back.
#    Measured on the record's own numbers (20 real segments, 8,698,437 numbers, learning as it read):
#      plain 0.605 of form 2 | its field 0.578 | after its field's last 0.539 | after its last two 0.545 |
#      its step 0.550 | its form 0.628 | the field before it in the entry 0.646 | MIXED 0.539.
#    Four of those seven ways lose, and the mixture pays nothing for them. That is why the ways are offered and
#    not chosen.
#    EXACTNESS: every way is a chance over the WHOLE alphabet, never a shortlist, so anything the structure did
#    not expect is still sayable and nothing can be unsayable. A coder on top of this can always give the bytes
#    back.
#  User intention (Andrew, 2026-12-01): the structure used to kill the spaces that cannot happen while the
#    repeats are used, and smaller parts covering it to exact replication. BUILD_LOG 2483.
# ============================================================================
"""Several exact ways of saying the next thing, mixed by how well each has done."""
from __future__ import annotations

import collections
import math

TINY = 1e-300   # fault: ok a chance of nothing has no logarithm; this is the smallest a float holds


class Counts:
    """Intention: one way's own counts - how often each thing has stood here, and how many times anything has.

    It is kept as its own small class because every way is the same shape: counts under a context, and a total
    under that context. What differs between ways is only WHAT THEY CALL THE CONTEXT.
    Asking for a share does NOT make a context - a coder asks about contexts it has never seen, and a dictionary
    that grew one entry for every such question would grow with the questions and not with the record.
    """

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.seen: dict = collections.defaultdict(collections.Counter)
        self.total: collections.Counter = collections.Counter()
        # Intention: THE COMMONEST THING UNDER EACH CONTEXT, KEPT AS IT GOES. A coder has to offer a guess for
        # every single number it writes, and asking a Counter for its commonest walks the whole context every
        # time - which is fine for a reading and hopeless for writing a segment. Because a count only ever goes
        # up by one, the thing just counted is the commonest exactly when its new count has reached the highest,
        # so it can be kept here for nothing. A tie goes to the one counted most recently, on both sides alike.
        self.most: dict = {}
        self._highest: dict = {}

    def best(self, context):
        """Intention: the commonest thing under this context, or nothing if nothing has stood here - the guess a
        way offers the coder, got without walking anything."""
        return self.most.get(context)

    def share(self, context, thing, falling_back: float) -> float:
        """Intention: the chance of `thing` here - its count plus what the simpler way says, over the times
        anything has stood here plus one.

        The fall-back is what makes this exact and safe: with nothing seen under this context the whole chance is
        the simpler way's, so a way can never make a thing unsayable, and a context met for the first time costs
        exactly what the simpler way would have cost.
        """
        held = self.seen.get(context)
        count = held[thing] if held is not None else 0
        return (count + float(falling_back)) / (self.total[context] + 1.0)

    def saw(self, context, thing) -> None:
        """Intention: one more time that `thing` stood here, and the commonest kept up to date."""
        self.seen[context][thing] += 1
        self.total[context] += 1
        now = self.seen[context][thing]
        if now >= self._highest.get(context, 0):
            self._highest[context] = now
            self.most[context] = thing

    def how_many(self) -> int:
        """Intention: how many contexts this way has met - what a turn can say about its own size."""
        return len(self.total)


class Mixed:
    """Intention: the ways together - each way's say weighted by its own record, and every weight moved on."""

    def __init__(self, names) -> None:
        """Intention: the ways' names, in the order their says will be given; each starts even with the rest."""
        self.names = list(names)
        self.log_weight = [0.0] * len(self.names)
        self.bits = 0.0
        self.things = 0

    def chance(self, says) -> float:
        """Intention: the one chance the coder uses - each way's say times its weight, over the weights.

        The weights are kept as logarithms and shifted by the largest before they are used, so a way that has
        done well for a million things cannot overflow and one that has done badly cannot fall to nothing.
        """
        big = max(self.log_weight)
        weights = [2.0 ** (held - big) for held in self.log_weight]
        return sum(a * b for a, b in zip(weights, says)) / sum(weights)

    def said(self, says) -> float:
        """Intention: the bits this thing costs the mixture, with every way's weight moved on by how it did."""
        chance = self.chance(says)
        for at, say in enumerate(says):
            self.log_weight[at] += math.log2(max(float(say), TINY))
        self.bits += -math.log2(max(chance, TINY))
        self.things += 1
        return self.bits

    def weights(self) -> dict:
        """Intention: what each way is worth now, as shares - what a turn says about which way is carrying it."""
        big = max(self.log_weight)
        weights = [2.0 ** (held - big) for held in self.log_weight]
        whole = sum(weights)
        return {name: weight / whole for name, weight in zip(self.names, weights)}

    def leading(self) -> str:
        """Intention: the way carrying the most weight right now."""
        return max(self.weights().items(), key=lambda pair: pair[1])[0] if self.names else ""

    def says(self) -> dict:
        """Intention: what this mixture has cost and who is carrying it - for a turn's own words."""
        return {"bits": round(self.bits, 1), "things": self.things,
                "bits_a_thing": round(self.bits / self.things, 3) if self.things else 0.0,
                "leading": self.leading(),
                "weights": {name: round(share, 3) for name, share in self.weights().items()}}


class FirstTime:
    """Intention: what a thing never seen before costs - THE THING ITSELF, WRITTEN OUT, not a pointer into a list
    it is not in.

    THIS WAS WRONG AND IT MATTERED (found 2026-12-01). It used to charge log2(how many have been met) - the cost
    of pointing at a slot in the list of things already seen. A thing never seen is not in that list, so that is
    not its price; it is the price of a thing that IS in it. For single numbers in the record's range the two
    happen to come out close, which is how it went unnoticed; for a WHOLE ENTRY - a run of nine numbers - it
    charged about 17 bits for something that cannot be written in fewer than seventy, and made saying entries
    whole look five times better than what the record really spends. Numbers that rested on it are withdrawn.
    Now a thing is priced as it would have to be written with nothing known: each whole number self-delimiting
    (Elias gamma's exact length), a run as its length and then its members, text as its bytes and its length.
    No set size anywhere - the price comes from the thing. Because it is the same in every way, it can never
    tilt which way the mixture trusts.
    """

    def __init__(self) -> None:
        """Intention: nothing met yet."""
        self.met: set = set()

    def new(self, thing) -> bool:
        """Intention: whether this thing has never been met."""
        return thing not in self.met

    def cost(self, thing=None) -> float:
        """Intention: the bits of naming a thing never met before. Given the thing, its own written length; given
        nothing, the old pointer price, which is kept only so a caller that has no thing to offer still gets an
        answer rather than an error."""
        if thing is None:
            return math.log2(max(2.0, len(self.met) + 2.0))
        return plainly(thing)

    def saw(self, thing) -> None:
        """Intention: met now."""
        self.met.add(thing)


def plainly(thing) -> float:
    """Intention: THE BITS OF WRITING A THING WITH NOTHING KNOWN ABOUT IT, self-delimiting, so a reader could get
    it back from the bits alone. This is the floor every way is measured against and it must never flatter them.

    A whole number costs Elias gamma's exact length - 2*floor(log2 n) + 1 bits - which says its own length and
    then its digits, and needs no largest number to be chosen in advance. A run of things costs its length said
    the same way and then its members, so a run of nine numbers can never cost less than the nine numbers. Text
    costs its length and then its bytes. Anything else is priced as the text it prints as, which is an honest
    upper bound on writing it down.
    """
    if isinstance(thing, bool):
        return 1.0
    if isinstance(thing, int):
        return 2.0 * math.floor(math.log2(abs(thing) + 1.0)) + 1.0 + (1.0 if thing < 0 else 0.0)
    if isinstance(thing, float):
        return 64.0   # fault: ok a float that no history knows is written as the double it is
    if isinstance(thing, (tuple, list)):
        return plainly(len(thing)) + sum(plainly(part) for part in thing)
    if isinstance(thing, (bytes, bytearray)):
        return plainly(len(thing)) + 8.0 * len(thing)
    if isinstance(thing, str):
        return plainly(len(thing.encode("utf-8"))) + 8.0 * len(thing.encode("utf-8"))
    return plainly(repr(thing))
