# WARP3/warp2/tags/structure/written.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/written.py
#  Used by   : bench/fields_written_bench.py (the byte-for-byte proof on the live record);
#              warp2/tags/structure/tests/test_the_written_form_comes_back_the_same.py.
#  Uses      : warp2/tags/structure/coder.py (Bits, Places, Reader, Writer);
#              warp2/tags/structure/made_of.py (Made - the ways and their guesses).
#  Description:
#    THE FIELDS FORM, WRITTEN AND READ BACK. Everything else in this package prices a stream; this spends the
#    price and gets the stream back. The two sides are the SAME WALK driven by two different drivers, in `walk`
#    below, so there is no second copy of the form to drift from the first.
#    HOW A NUMBER IS WRITTEN. The ways each offer the one part they would put their money on, best first in the
#    order the mixture trusts them (Made.guesses). Each guess is one yes-or-no at its own place: "is it this
#    one?". A guess that is usually right costs a fraction of a bit, and because the places learn, a way that
#    stops being right stops being expensive to refuse. When every guess has missed, the number is written out:
#    as the STEP from this kind's last part when that is shorter, else whole, the choice itself one learned
#    yes-or-no per kind. The number's own bits are a length in ones and then its digits, every bit at its own
#    learned place, so a kind whose numbers are all about the same size pays almost nothing for the length.
#    NO SET SIZES ANYWHERE. Not how many guesses (the ways say), not how wide a number is (it says its own
#    length), not how many places there are (they are made by name on first use), not which of step or whole to
#    use (measured per kind as it goes). Nothing is written to disk but the bytes of the stream itself.
#    WHAT IT CANNOT DO: the parts must be whole numbers. The record's fields are whole numbers, and a form that
#    pretended to take anything would be a form that could not say what it costs.
#  User intention (Andrew, 2026-12-01 06:00): "then lets get it done" - the fields form written into the record
#    with a byte-for-byte proof. BUILD_LOG 2486.
# ============================================================================
"""The fields form: a stream of (kind, part) written exactly, and read back exactly."""
from __future__ import annotations

from warp2.tags.structure.coder import Places, Reader, Writer


def zigzag(step: int) -> int:
    """Intention: a step that may be backwards turned into a whole number with no sign, so one length-and-digits
    writer serves both directions and a small backwards step stays small."""
    return (step << 1) if step >= 0 else ((-step << 1) - 1)


def unzigzag(held: int) -> int:
    """Intention: the step back out of it."""
    return (held >> 1) if not held & 1 else -((held + 1) >> 1)


def walk(made, kind, decide, rest):
    """Intention: THE FORM ITSELF, WALKED ONCE AND DRIVEN TWICE - the writer and the reader call this with the
    same `made` and different drivers, so there is only ever one description of the form.

    `decide(name)` answers one yes-or-no at the place of that name: the writer answers from what it is writing,
    the reader from what it reads. `rest()` resolves the number when every guess has missed.
    """
    for at, (way, guess) in enumerate(made.guesses(kind)):
        if decide(("guessed", kind, at, way)):
            return guess
    return rest()


class Writing:
    """Intention: a stream of parts turned into bytes. It holds the coder, the places, and the reading of the
    stream so far; `put` is the whole of its use."""

    def __init__(self, made) -> None:
        """Intention: the ways as they stand (usually fresh - a reader has to be able to rebuild them), a coder
        with the whole span, and no places yet."""
        self.made = made
        self.writer = Writer()
        self.places = Places()
        self.guessed = 0
        self.spelled = 0

    def put(self, kind, part: int) -> None:
        """Intention: one part written, then taken into the reading so the next part's chances have it."""
        if not isinstance(part, int) or isinstance(part, bool):
            raise TypeError("the written form takes whole numbers; got %r" % (part,))
        hit = [False]

        def decide(name) -> int:
            """Intention: yes exactly when this guess is the part, written at this guess's own place."""
            index = made_guess_index(name)
            yes = 1 if part == self.made.guesses(kind)[index][1] else 0
            self.writer.bit(self.places.at(name), yes)
            if yes:
                hit[0] = True
            return yes

        def rest() -> int:
            """Intention: every guess missed, so the number is spelled out - as a step where that is shorter."""
            self._spell(kind, part)
            return part
        walk(self.made, kind, decide, rest)
        if hit[0]:
            self.guessed += 1
        else:
            self.spelled += 1
        self.made.took(kind, part)

    def _spell(self, kind, part: int) -> None:
        """Intention: a number written out - the choice of step or whole first, then its length in ones and then
        its digits, every bit at its own learned place."""
        before = self.made.last.get(kind)
        whole = zigzag(part)
        step, as_step = whole, 0
        if isinstance(before, int) and not isinstance(before, bool):
            step = zigzag(part - before)
            if step.bit_length() < whole.bit_length():
                as_step = 1
        self.writer.bit(self.places.at(("as a step", kind)), as_step)
        if as_step:
            number(self.writer, self.places, ("number", kind, as_step), step)
        else:
            number(self.writer, self.places, ("number", kind, as_step), whole)

    def done(self) -> bytes:
        """Intention: the bytes of the whole stream."""
        return self.writer.done()


class Reading:
    """Intention: the bytes turned back into the same parts. It holds the same coder state and the same reading
    of the stream so far, and it must be asked for its parts in the order they were put."""

    def __init__(self, made, raw) -> None:
        """Intention: the ways fresh, exactly as the writer's were, and the bytes to read down."""
        self.made = made
        self.reader = Reader(raw)
        self.places = Places()

    def get(self, kind) -> int:
        """Intention: the next part of this kind, then taken into the reading as the writer took it."""
        def decide(name) -> int:
            """Intention: the yes or no the writer wrote at this guess's place."""
            return self.reader.bit(self.places.at(name))

        def rest() -> int:
            """Intention: every guess missed, so the number was spelled out - read back the same way."""
            return self._spelled(kind)
        part = walk(self.made, kind, decide, rest)
        self.made.took(kind, part)
        return part

    def _spelled(self, kind) -> int:
        """Intention: a spelled-out number read back - the choice first, then the length and the digits."""
        as_step = self.reader.bit(self.places.at(("as a step", kind)))
        held = number_back(self.reader, self.places, ("number", kind, as_step))
        if as_step:
            before = self.made.last.get(kind)
            return before + unzigzag(held)
        return unzigzag(held)


def made_guess_index(name) -> int:
    """Intention: which guess a place's name is for - the name carries it, so the writer's decide needs nothing
    passed to it but the name the walk gave."""
    return int(name[2])


def number(writer, places, under, value: int) -> None:
    """Intention: A WHOLE NUMBER WRITTEN WITH NO LARGEST NUMBER CHOSEN ANYWHERE - one more than it, so there is
    always at least one digit, its length said in ones at learned places, then its digits below the top one.

    The length being learned is what makes this cheap: a kind whose numbers are all about the same size says its
    length in a fraction of a bit, and a kind whose numbers vary pays only for the variation.
    """
    held = value + 1
    width = held.bit_length()
    for at in range(1, width):
        writer.bit(places.at((under, "longer", at)), 1)
    writer.bit(places.at((under, "longer", width)), 0)
    for at in range(width - 2, -1, -1):
        writer.bit(places.at((under, "digit", at)), (held >> at) & 1)


def number_back(reader, places, under) -> int:
    """Intention: the same number read back - the length counted in ones, then the digits under the top one."""
    width = 1
    while reader.bit(places.at((under, "longer", width))):
        width += 1
    held = 1
    for at in range(width - 2, -1, -1):
        held = (held << 1) | reader.bit(places.at((under, "digit", at)))
    return held - 1
