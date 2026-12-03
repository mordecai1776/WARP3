# WARP3/warp2/tags/structure/made_of.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/made_of.py
#  Used by   : warp2/tags/structure/tests/test_a_thing_is_said_as_the_parts_it_is_made_of.py; the coders built on
#              this package.
#  Uses      : warp2/tags/structure/ways.py (Mixed, FirstTime); warp2/tags/structure/ways_over.py (the ways
#              themselves, one small class each).
#  Description:
#    WHAT A THING IS MADE OF, AND WHAT SAYING IT THAT WAY IS WORTH.
#    Andrew, 2026-12-01: "we need to take into acounts web tags that are built out of smaller ones". A web tag in
#    the record is not an atom - the book gives (its FORM, its FILLED PLACES) - and the record codes it as an
#    opaque index into 785,924 anyway. The composition is tiny beside the tags: 120 forms (form 53 alone holds
#    201,042 tags), 394 distinct (form, place) slots, 206,984 values ever filled in, 4 to 6 filled places a tag.
#    AND ON THE WEB TAG STREAM ALONE THE SPLIT LOSES. Measured on the live record, segment tags-0001, 97,105 real
#    tags, the SAME arithmetic both ways: 388,786 bits whole against 509,178 as its parts - 1.31 times worse
#    apart, at 5.38 parts a tag. (An earlier 20.8% in favour of the parts was against a weaker baseline and is
#    withdrawn.) What is worth having is the WAYS: said whole they come to 4.004 bits a tag where the record
#    spends a flat 19.58, which is 4.9 times. The split wins hugely elsewhere - a stream climbing by a habit goes
#    from 18,656 bits whole to 110 as its parts, 169 times - and on the WHOLE segment read as its fields
#    (entry_fields.py) it takes the record's own bytes to 0.705 of what it spends today. `Either` is here so that
#    which form is used is always read and never assumed.
#    So the rule this file is: A THING IS SAID AS ITS PARTS, EACH AGAINST ITS OWN KIND'S OWN HISTORY, while it
#    is made of smaller things that repeat, EACH WAY WEIGHED BY ITS OWN RECORD. A part's KIND is what makes
#    two parts comparable - the same slot of
#    the same form, the same field of the same entry - and a part with no kind of its own is said plainly.
#    Nothing here knows what a web tag or a sentence is: `Made` is given a way to break a thing into
#    (kind, part) pairs, so the record's tags, an entry's fields, a sentence's words and a file's parts all come
#    through the same door.
#  User intention (Andrew, 2026-12-01): the smaller parts cover it to exact replication; nothing is an atom while
#    it is made of smaller things that repeat. BUILD_LOG 2483.
# ============================================================================
"""A thing said as the parts it is made of, each part against its own kind's history."""
from __future__ import annotations

from warp2.tags.structure.ways import FirstTime, Mixed
from warp2.tags.structure.ways_over import all_of

# Intention: the names of the ways, for anything that wants them without building a Made. They come FROM the
# ways themselves, so adding a way in ways_over.py is the only place a way is ever added.
WAYS = tuple(way.name for way in all_of())


class Made:
    """Intention: one stream of things, each said as its parts; what that costs and what it would cost whole."""

    def __init__(self, parts_of) -> None:
        """Intention: `parts_of(thing)` gives the (kind, part) pairs a thing is made of - the only thing this
        class is told about what it is reading. The ways come from ways_over.all_of(), so this class holds the
        context they share (what last stood in each kind, and which values have been met) and nothing of how any
        one of them works."""
        self.parts_of = parts_of
        self.ways = all_of()
        self.first = FirstTime()
        self.last: dict = {}
        self.mixed = Mixed(tuple(way.name for way in self.ways))
        self.parts = 0
        self.things = 0

    def says_for(self, kind, part, fresh: bool = False) -> list:
        """Intention: every way's chance for this part, in the order they fall back - each way handed what the
        simpler way before it said, so none of them can make a part unsayable.

        `fresh` says the part's VALUE has never been met: then each way answers its own `fresh`, which for the
        ways that say a value is the naming price and for the way that says the step is its ordinary answer.
        """
        under = (2.0 ** -self.first.cost(part)) if fresh else 1.0 / max(2.0, len(self.first.met) + 2.0)
        out = []
        for way in self.ways:
            under = way.fresh(self, kind, part, under) if fresh else way.chance(self, kind, part, under)
            out.append(under)
        return out

    def guesses(self, kind) -> list:
        """Intention: WHAT THE WAYS WOULD PUT THEIR MONEY ON FOR THIS KIND, best first and each named once.

        The order is the mixture's own weights - the way that has been right most often is asked first - so the
        order is itself learned and is the same on both sides of a coder, which is what lets a reader walk the
        same guesses the writer did. A way with nothing to offer is simply absent.
        """
        weights = self.mixed.weights()
        asked = sorted(range(len(self.ways)), key=lambda at: -weights.get(self.ways[at].name, 0.0))
        out, already = [], set()
        for at in asked:
            guess = self.ways[at].guess(self, kind)
            if guess is None or guess in already:
                continue
            already.add(guess)
            out.append((self.ways[at].name, guess))
        return out

    def step(self, kind, part):
        """Intention: the difference from what last stood in this kind, where there is one to take - both this
        part and the last a plain whole number. Anything else has no step and the way that uses it falls back.
        It lives here and not in the way, because it is a fact about the stream and not about the way."""
        before = self.last.get(kind)
        if isinstance(before, int) and not isinstance(before, bool) \
                and isinstance(part, int) and not isinstance(part, bool):
            return part - before
        return None

    def learned(self, kind, part) -> None:
        """Intention: every way told of the part, and only then this kind's last part replaced - the ways that
        look at what came before must see what really came before."""
        for way in self.ways:
            way.saw(self, kind, part)
        self.first.saw(part)
        self.last[kind] = part

    def read(self, thing) -> None:
        """Intention: one thing of the stream - broken into its parts, each part said and then learned from.

        A part whose value has never been met is asked the same question with `fresh`, so the ways that say a
        value pay the naming and the way that says the step is still allowed to speak. Before that was separated
        out, a stream with a new value every time silenced the step way entirely.
        """
        self.things += 1
        for kind, part in self.parts_of(thing):
            self.took(kind, part)

    def took(self, kind, part) -> None:
        """Intention: ONE PART TAKEN IN - priced by every way, then learned from. It is its own method because a
        coder has to move the reading on by exactly this much after it has written or read a part, and both
        sides of a coder must move by the same amount or their chances drift apart from that point on."""
        self.parts += 1
        self.mixed.said(self.says_for(kind, part, fresh=self.first.new(part)))
        self.learned(kind, part)

    def says(self) -> dict:
        """Intention: what this came to - the bits, the parts, and which way is carrying it."""
        said = dict(self.mixed.says())
        said.update({"parts": self.parts, "things": self.things,
                     "parts_a_thing": round(self.parts / self.things, 2) if self.things else 0.0,
                     "kinds": self.ways[1].counts.how_many()})
        return said


class Whole:
    """Intention: the same stream said as WHOLE things, to set against `Made` - the floor the parts have to beat.

    It is the same arithmetic with one kind for everything, so the two numbers differ only by whether the thing
    was taken apart.
    """

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.made = Made(lambda thing: ((None, thing),))

    def read(self, thing) -> None:
        """Intention: one thing, said whole."""
        self.made.read(thing)

    def says(self) -> dict:
        """Intention: what saying them whole came to."""
        return self.made.says()


class Either:
    """Intention: THE BETTER WAY OF SAYING A STREAM, MEASURED - whole, or as the parts it is made of.

    Which way is better is a fact about the stream and not a thing to assume: both are read, and the smaller is
    the answer. Measured 2026-12-01 with the honest naming price (ways.plainly): where the parts repeat, apart
    comes to 0.328 of whole; where NO part repeats at all the two are level within three per cent (0.97), because
    a run never met costs its members either way; and where the WHOLE thing repeats while every part belongs to
    just one of them, whole wins - 927 bits against 1,673.
    (An earlier reading here said 3.68 TIMES WORSE apart. It came from charging a thing never met the price of
    pointing into the list of things already met, which flattered the whole side badly for runs. Withdrawn.)
    Andrew, 2026-12-01 04:23: "we need the best for that form as well." This is that, for any form: the best way
    of saying it is the one measured smaller, and the measuring costs only the reading, which is not written.
    """

    def __init__(self, parts_of) -> None:
        """Intention: the same `parts_of` Made takes; both readers are kept and fed the same things."""
        self.parts = Made(parts_of)
        self.whole = Whole()

    def read(self, thing) -> None:
        """Intention: one thing of the stream, read both ways."""
        self.parts.read(thing)
        self.whole.read(thing)

    def better(self) -> str:
        """Intention: which way is smaller so far - "its parts" or "whole"."""
        return "its parts" if self.parts.says()["bits"] < self.whole.says()["bits"] else "whole"

    def says(self) -> dict:
        """Intention: both costs, which won, and what the winner is worth against the loser."""
        parts, whole = self.parts.says(), self.whole.says()
        best = min(parts["bits"], whole["bits"])
        worst = max(parts["bits"], whole["bits"])
        return {"better": self.better(), "parts_bits": round(parts["bits"], 1),
                "whole_bits": round(whole["bits"], 1),
                "of_the_better": round(best / best, 3) if best else 0.0,
                "the_other_is": round(worst / best, 3) if best else 0.0,
                "things": whole["things"], "parts_a_thing": parts["parts_a_thing"],
                "leading_apart": parts["leading"], "leading_whole": whole["leading"]}
