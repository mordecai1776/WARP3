# WARP3/warp2/tags/structure/coder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/coder.py
#  Used by   : warp2/tags/structure/written.py (the fields form of a segment);
#              warp2/tags/structure/tests/test_the_coder_gives_back_exactly_what_it_took.py.
#  Uses      : nothing - no imports at all, on purpose. This is the floor everything else stands on and it must
#              not be able to change behaviour because something else changed.
#  Description:
#    THE EXACT CODER. Everything in this package has been a READING so far - a price in bits that nothing could
#    collect. This is what collects it: a binary range coder that turns a chance into bits and the bits back into
#    the same decision, with nothing lost and nothing guessed.
#    HOW IT STAYS EXACT. All of it is whole-number arithmetic on a 32-bit span, so there is no float anywhere in
#    the path and no machine can round it differently from another. A chance is a whole number out of 4096 and is
#    never allowed to reach 0 or 4096, so no value is ever made impossible - the same rule the ways follow, here
#    in the bits. The decoder is told nothing the encoder did not already write: it rebuilds every chance from
#    what it has already read back, in the same order, so the two sides cannot drift.
#    THE ONE THING TO HOLD ON TO: the reader must be asked for its bits in exactly the order the writer wrote
#    them, with the same `Bits` in the same state. That is not a limitation of this file - it is what makes the
#    form smaller than a flat one, because the chance of the next thing depends on everything before it.
#  User intention (Andrew, 2026-12-01 06:00): "then lets get it done" - the fields form written into the record
#    with a byte-for-byte proof, not another reading. BUILD_LOG 2486.
# ============================================================================
"""An exact binary range coder: a chance in, bits out, and the same decision back."""
from __future__ import annotations

# Intention: the chance of a bit is a whole number out of this many, and the span is shifted down by its width.
# It is a power of two so the arithmetic is a shift and cannot round; twelve bits is fine enough that the loss
# against a true chance is under a thousandth of a bit and coarse enough to stay inside whole-number arithmetic.
WHOLE = 1 << 12                     # fault: ok - the width of a chance, fixed by the arithmetic itself
TOP = 1 << 24                       # fault: ok - the span is renormalised below this, one byte at a time
SPAN = 0xFFFFFFFF                   # fault: ok - a 32-bit span, which is what the shifting above is built on
EDGE = 31                           # fault: ok - no chance may come closer than this to certain, so that
#                                     nothing is ever unsayable; 31/4096 is about seven thousandths
SETTLE = 5                          # fault: ok - how fast a chance moves to what it sees: a fifth of the way
#                                     each time, which is the usual choice and is measured against, not chosen


class Bits:
    """Intention: ONE PLACE'S CHANCE OF SAYING YES, learned from what that place has actually said.

    It is its own class because the whole form is built out of these: every decision anywhere in the stream is a
    yes or no asked at some named place, and each place learns on its own. Nothing is stored between runs - the
    reader rebuilds every one of them by asking the same questions in the same order.
    """

    __slots__ = ("chance",)

    def __init__(self) -> None:
        """Intention: knowing nothing, yes and no are equally likely."""
        self.chance = WHOLE // 2

    def learn(self, yes: int) -> None:
        """Intention: moved a fifth of the way towards what was just said, and never all the way - a place that
        has only ever said yes must still leave room for a no, or the one no that comes could not be written."""
        if yes:
            self.chance += (WHOLE - self.chance) >> SETTLE
        else:
            self.chance -= self.chance >> SETTLE
        if self.chance < EDGE:
            self.chance = EDGE
        elif self.chance > WHOLE - EDGE:
            self.chance = WHOLE - EDGE


class Writer:
    """Intention: decisions in, bytes out. The span is narrowed by each decision and a byte falls out of the top
    whenever the span has grown too fine to hold more - which is why a likely decision costs almost nothing and
    an unlikely one costs a lot, exactly in proportion to its chance."""

    def __init__(self) -> None:
        """Intention: the whole span, nothing written, one byte held back because the first carry may change it."""
        self.low = 0
        self.span = SPAN
        self.out = bytearray()
        self._held = 0
        self._holding = 1

    def bit(self, place: Bits, yes: int) -> None:
        """Intention: one yes or no written at `place`, and `place` learns from it. The order of these calls IS
        the form - the reader asks the same places in the same order and gets the same answers back."""
        edge = (self.span >> 12) * place.chance
        if yes:
            self.span = edge
        else:
            self.low += edge
            self.span -= edge
        place.learn(yes)
        while self.span < TOP:
            self.span <<= 8
            self._carry()

    def _carry(self) -> None:
        """Intention: the top byte of the span let go, carrying into the byte held back if the sum has grown past
        what fits. The held byte and the run of 0xFF behind it are the whole of the carry problem, and this is
        the one place that deals with it."""
        if self.low < 0xFF000000 or self.low > SPAN:
            carry = self.low >> 32
            byte = self._held
            while self._holding:
                self.out.append((byte + carry) & 0xFF)
                byte = 0xFF
                self._holding -= 1
            self._held = (self.low >> 24) & 0xFF
        self._holding += 1
        self.low = (self.low << 8) & SPAN

    def done(self) -> bytes:
        """Intention: the bytes, with the span emptied so the reader sees the same ones. It may be called once -
        afterwards the writer has nothing left to narrow."""
        for _ in range(5):
            self._carry()
        return bytes(self.out)


class Reader:
    """Intention: bytes in, the same decisions out. It holds the same span the writer held and reads it down the
    same way, so every answer it gives is the answer the writer put there."""

    def __init__(self, raw) -> None:
        """Intention: the first byte is the one the writer held back before anything could carry into it, so it
        carries no decision and is stepped over; the next four start the span."""
        self.raw = bytes(raw)
        self.at = 1
        self.span = SPAN
        self.held = 0
        for _ in range(4):
            self.held = (self.held << 8) | self._byte()

    def _byte(self) -> int:
        """Intention: the next byte, or nothing once they run out - a stream read past its end must not throw
        here, because the span can ask for a byte it does not strictly need."""
        if self.at < len(self.raw):
            byte = self.raw[self.at]
            self.at += 1
            return byte
        self.at += 1
        return 0

    def bit(self, place: Bits) -> int:
        """Intention: the yes or no the writer wrote at `place`, and `place` learns from it exactly as the
        writer's did - which is why the next chance is the same on both sides."""
        edge = (self.span >> 12) * place.chance
        if self.held < edge:
            self.span = edge
            yes = 1
        else:
            self.held -= edge
            self.span -= edge
            yes = 0
        place.learn(yes)
        while self.span < TOP:
            self.span <<= 8
            self.held = ((self.held << 8) | self._byte()) & SPAN
        return yes


class Places:
    """Intention: THE PLACES, FOUND BY NAME AND MADE ON FIRST USE - so neither side has to be told in advance how
    many there will be or what they are called.

    This is what keeps the form free of set sizes: a decision can be asked at any name at all, and because both
    sides ask the same names in the same order, both make the same places at the same moment.
    """

    def __init__(self) -> None:
        """Intention: no places yet; every one of them is made the first time it is asked for."""
        self.held: dict = {}

    def at(self, name) -> Bits:
        """Intention: the place of this name, made now if this is the first time anything was asked there."""
        place = self.held.get(name)
        if place is None:
            place = self.held[name] = Bits()
        return place

    def how_many(self) -> int:
        """Intention: how many places the stream has used - what a bench can say about its own size."""
        return len(self.held)
