# WARP3/warp2/numbers/book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/numbers/book.py
#  Used by   : warp2/numbers/tests/; whatever keeps numbers by what makes them
#              (the compression mine and the creation work next).
#  Uses      : warp2/numbers/{form,least}.py; warp2/equation_book/
#              kept_files.py (read and write - THE BOOK'S OWN FILE IS KEPT BY
#              THE FUNCTION BOOK, which is the warp's own compression);
#              warp2/tags/dehydrated/varint.py; (stdlib) pathlib.
#  Description:
#    THE BOOK OF NUMBERS AND THE LEAST IT TAKES TO MAKE EACH. One entry a
#    number: the least form found for it (least.py), one after another, with
#    NOTHING SAYING HOW LONG AN ENTRY IS - every form is read from its own
#    bytes and says where it ends, so forms written one after another are read
#    one after another (as a set of numbers is in ratio_set.py). Measured
#    2026-11-29 on real numbers of the warp: a length before each entry was a
#    whole byte against numbers that are one to four bytes, which is most of
#    what the book costs on small numbers.
#    THE WAYS ARE A SIGNATURE, NOT A BYTE EACH. Which way each entry is, for
#    the whole book, is written as one run of bits - as many bits as the count
#    of ways needs, which is three while there are seven of them (Andrew,
#    2026-11-17 00:17-00:34: a signature stores "only the minimum for each
#    decided choice", "the least we can get away with and still store the
#    chain of choice"). The parts follow, one after another. A form handed out
#    on its own still carries its way in its first byte, so nothing outside
#    the book has to know this.
#    NESTED. A form may point at a place in this same book, so the numbers
#    hold each other up: the bigger a number, the more likely it is a few
#    bytes over numbers already here. A form only ever points at a place that
#    was already in the book when it was made, so reading walks down and never
#    round.
#    IN ITS OWN COMPRESSION. The book's file is written through the function
#    book (`kept_files.write`), so the store of least forms is itself kept as
#    the rules that make it. Andrew, 2026-11-18 02:26: "parts of the system
#    can be stored with its own system and bring the whole system's size
#    down."
#    THE BOOK NEVER MAKES A NUMBER COST MORE. The plain number is always one
#    of the ways tried, so an entry is at worst the number itself.
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number and we need to store that in a nested form that is
#    compressed in its own compression." 2026-11-16 17:47: "the numbers in a
#    book holding each number's shortest known generation." BUILD_LOG 2437.
# ============================================================================
"""The number book: an entry a number, each the least form known to make it, kept in the warp's own compression."""
from __future__ import annotations

from pathlib import Path

from warp2.numbers import form
from warp2.numbers.least import least
from warp2.tags.dehydrated.varint import Varint

FILE = "numbers.book"


def bits_a_way() -> int:
    """Intention: how many bits one entry's way takes - worked out from how many ways there are, so a way added
    later widens the signature by itself and nothing is set here."""
    return max(1, (len(form.NAMES) - 1).bit_length())


def _ways_written(ways: list, bits: int) -> bytes:
    """Intention: the ways of every entry as one run of bits, the first entry's way in the highest bits of the
    first byte - the smallest notation that still says every choice."""
    out, held, how_many = bytearray(), 0, 0
    for way in ways:
        held = (held << int(bits)) | (int(way) & ((1 << int(bits)) - 1))
        how_many += int(bits)
        while how_many >= 8:
            how_many -= 8
            out.append((held >> how_many) & 0xFF)
    if how_many:
        out.append((held << (8 - how_many)) & 0xFF)
    return bytes(out)


def _ways_back(raw: bytes, at: int, how_many: int, bits: int) -> tuple:
    """Intention: (the ways of every entry, the place after the signature) - read back the same way round."""
    took = (int(how_many) * int(bits) + 7) // 8
    held = int.from_bytes(bytes(raw[at:at + took]), "big") if took else 0
    spare = took * 8 - int(how_many) * int(bits)
    held >>= spare
    mask = (1 << int(bits)) - 1
    ways = [(held >> (int(bits) * (int(how_many) - 1 - which))) & mask for which in range(int(how_many))]
    return ways, at + took


class Book:
    """Every number met, and the least form known to generate it."""

    def __init__(self, home) -> None:
        """Intention: the folder the book lives in; what is there is read in now, and nothing is written until it
        is asked for (`write`)."""
        self.home = Path(home)
        self.path = self.home / FILE
        self.forms: list = []
        self._numbers: list = []
        self.where: dict = {}
        self._by_size: list | None = None
        self._open()

    # ---- what is in it ----------------------------------------------------

    @classmethod
    def opened(cls, raw: bytes, home=None) -> "Book":
        """A book read out of bytes alone, with no file behind it.

        Intention (BUILD_LOG 2466): a set of numbers kept as a book must read back from its own bytes, like every
        other form the compression mine reads - so the mine can set the book beside the ratio form and the lane's
        own varints on the same numbers and see which is smaller.
        """
        book = cls.__new__(cls)
        book.home = Path(home) if home is not None else Path(".")
        book.path = book.home / FILE
        book.forms, book._numbers, book.where, book._by_size = [], [], {}, None
        book._take_in(bytes(raw))
        return book

    def _take_in(self, raw: bytes) -> None:
        """Intention: every entry of a book's bytes read in, in order - the ways from the signature, then each
        form's parts where the one before ended."""
        if not raw:
            return
        how_many, at = Varint.get(raw, 0)
        bits, at = Varint.get(raw, at)
        ways, at = _ways_back(raw, at, int(how_many), int(bits))
        for way in ways:
            _number, after = form.read_parts(raw, at, int(way), self.number_at)
            self._add(form.joined(int(way), raw[at:after]))
            at = after

    def _open(self) -> None:
        """Intention: the book as it was left - the entries walked once, each number worked out as it is read, so
        a place asked for later costs nothing."""
        from warp2.equation_book.kept_files import read
        if not self.path.is_file():
            return
        # Intention: a form's parts say where they end, so the next entry starts there; the way comes from the
        # signature. Each form is put back together as it was, so everything else sees a whole form.
        self._take_in(read(self.path))

    def _add(self, entry: bytes) -> int:
        """Intention: one entry taken in - its number worked out from the places already here, and where it is
        kept so the same number is never written twice."""
        number = form.number_of(entry, self.number_at)
        self.forms.append(bytes(entry))
        self._numbers.append(int(number))
        self.where.setdefault(int(number), len(self.forms) - 1)
        self._by_size = None
        return len(self.forms) - 1

    def __len__(self) -> int:
        """Intention: how many numbers the book holds."""
        return len(self.forms)

    def place_of(self, number: int):
        """Intention: where the book holds this number, or None - how a form becomes a pointer."""
        return self.where.get(int(number))

    def number_at(self, place: int) -> int:
        """Intention: the number the book holds at a place. This is what a form's parts are read through, so it
        is the one door the nest is walked by."""
        return int(self._numbers[int(place)])

    def by_size(self) -> list:
        """Intention: the places, the largest number first - the order `least` walks, because a large part leaves
        a small one to say. Worked out once until a number is added."""
        if self._by_size is None:
            self._by_size = sorted(range(len(self._numbers)), key=lambda place: -self._numbers[place])
        return self._by_size

    # ---- putting a number in ---------------------------------------------

    def keep(self, number: int, seconds: float = 0.0) -> int:
        """Intention: this number in the book, at its least known form, and where it is. A number already here is
        not written again: its place IS the answer, which is the whole saving."""
        number = int(number)
        place = self.place_of(number)
        if place is not None:
            return place
        return self._add(least(self, number, seconds=seconds))

    def cost(self, number: int) -> int:
        """Intention: what this number costs the book, in bytes - its form, and nothing else, because a form says
        where it ends. A number not in the book costs nothing because it is not in it."""
        place = self.place_of(number)
        if place is None:
            return 0
        return len(self.forms[place])

    def way_of(self, number: int) -> str:
        """Intention: which way the book holds this number, in a word - for the record a mine keeps and for the
        Eye, which learns on what kind of form won."""
        place = self.place_of(number)
        if place is None:
            return "not in the book"
        return form.NAMES.get(self.forms[place][0], "a way the book does not know")

    # ---- the book itself --------------------------------------------------

    def written(self) -> bytes:
        """Intention: the whole book as bytes - how many entries, how many bits a way takes, the signature of
        every entry's way, then the parts one after another, each saying where it ends."""
        bits = bits_a_way()
        out = bytearray()
        Varint.put(len(self.forms), out)
        Varint.put(bits, out)
        out += _ways_written([form.way_of(entry) for entry in self.forms], bits)
        for entry in self.forms:
            out += form.parts_of(entry)
        return bytes(out)

    def write(self) -> dict:
        """Intention: the book put down, KEPT IN THE WARP'S OWN COMPRESSION - the function book over the book of
        least forms. What it came to, plainly and kept."""
        from warp2.equation_book.kept_files import write
        self.home.mkdir(parents=True, exist_ok=True)
        raw = self.written()
        kept = write(self.path, raw)
        return {"numbers": len(self.forms), "bytes": len(raw), "kept_bytes": int(kept),
                "share": (int(kept) / len(raw)) if raw else 1.0}

    def says(self) -> dict:
        """Intention: what the book has done - how many numbers, what they would have cost written plainly, what
        they cost here, and how many of each way won. Plainly means each number in as few bytes as it needs,
        which is what the warp writes without a book."""
        plain = 0
        for number in self._numbers:
            out = bytearray()
            Varint.put(int(number), out)
            plain += len(out)
        ways: dict = {}
        for entry in self.forms:
            name = form.NAMES.get(entry[0], "unknown")
            ways[name] = ways.get(name, 0) + 1
        mine = len(self.written())
        return {"numbers": len(self.forms), "plain_bytes": plain, "book_bytes": mine,
                "share": (mine / plain) if plain else 1.0, "ways": ways}
