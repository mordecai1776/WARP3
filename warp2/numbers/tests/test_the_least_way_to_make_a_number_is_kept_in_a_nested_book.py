# WARP3/warp2/numbers/tests/test_the_least_way_to_make_a_number_is_kept_in_a_nested_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/numbers/tests/
#              test_the_least_way_to_make_a_number_is_kept_in_a_nested_book.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/numbers/{book,form,least}.py; warp2/equation_book/
#              kept_files.py (is_kept - that the book's own file is kept by
#              the function book).
#  Description:
#    THE NUMBER BOOK. The least form found for a number is what is kept; every
#    number comes back exactly whichever way won; a number already in the book
#    costs a pointer; a number that is made of numbers the book holds is kept
#    as that making (the nest); a long number is kept as pieces, each piece its
#    own form; and the book's own file is kept in the warp's own compression.
#    The plain number is always one of the ways tried, so no entry is ever
#    longer than the number itself.
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number and we need to store that in a nested form that is
#    compressed in its own compression." BUILD_LOG 2437.
# ============================================================================
"""The number book: least forms, nested, read back exactly, in the warp's own compression."""
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.numbers import form
from warp2.numbers.book import FILE, Book, _ways_back, _ways_written, bits_a_way


def test_every_number_comes_back_exactly_whichever_way_won(tmp_path):
    # Intention: the one rule the whole book rests on - a form is kept only when it gives back the very number it
    # was made for. Walked over numbers of every size the search behaves differently on.
    book = Book(tmp_path)
    numbers = [0, 1, 7, 255, 256, 1000, 65535, 123456789, 2 ** 31 - 1, 10 ** 18 + 7, 2 ** 64 + 1]
    for number in numbers:
        book.keep(number, seconds=0.5)
    assert [book.number_at(book.place_of(number)) for number in numbers] == numbers
    assert len(book) == len(numbers)


def test_the_plain_number_is_the_floor_so_the_book_never_costs_more(tmp_path):
    # Intention: a book that made numbers bigger would be worse than no book. The plain form is always tried, so
    # an entry is at worst the number written in as few bytes as it needs.
    book = Book(tmp_path)
    for number in (5, 70000, 10 ** 12, 2 ** 40 + 3):
        place = book.keep(number, seconds=0.2)
        assert len(book.forms[place]) <= len(form.plain(number))


def test_a_number_met_twice_is_paid_for_once(tmp_path):
    # Intention: the reason for a book at all - the second time a number is met it is a place, not an entry.
    book = Book(tmp_path)
    first = book.keep(123456789012345, seconds=0.3)
    again = book.keep(123456789012345, seconds=0.3)
    assert first == again and len(book) == 1
    # and a number that is written down as a pointer reads back through the book
    pointed = form.pointer(first)
    assert form.number_of(pointed, book.number_at) == 123456789012345
    assert len(pointed) < len(form.plain(123456789012345))


def test_a_number_made_of_numbers_the_book_holds_is_kept_as_that_making(tmp_path):
    # Intention: the nest. A big number whose parts are already here costs a few bytes, and the form says the
    # making - not the number.
    book = Book(tmp_path)
    book.keep(1000000007, seconds=0.3)
    book.keep(3, seconds=0.1)
    together = 1000000007 * 3 + 11
    book.keep(together, seconds=1.0)
    assert book.way_of(together) in ("times", "sum", "power", "chunks")
    assert book.number_at(book.place_of(together)) == together
    assert book.cost(together) < book.cost(1000000007)        # the made number costs less than the one it is made of
    # a power pays most of all: a few bytes for an enormous number
    book.keep(7, seconds=0.1)
    big = 7 ** 40 + 5
    book.keep(big, seconds=1.0)
    assert book.way_of(big) == "power"
    # measured: 7 ** 40 + 5 is 15 bytes of number (18 as a plain form) and 5 bytes as an entry here
    assert book.cost(big) * 3 < len(form.plain(big))


def test_a_long_number_is_kept_as_pieces_each_with_its_own_form(tmp_path):
    # Intention (Andrew, 2026-11-17 23:34: "storing the number as chunks that have to be worked out again in some
    # way, where just a group of seeds is stored"): the pieces are forms themselves, so a piece the book holds is
    # a pointer inside the nest.
    book = Book(tmp_path)
    piece = 0xDEADBEEFCAFEBABE
    for _each in range(1):
        book.keep(piece, seconds=0.3)
    repeated = 0
    for at in range(6):
        repeated += piece << (64 * at)
    book.keep(repeated, seconds=3.0)
    assert book.number_at(book.place_of(repeated)) == repeated
    assert book.way_of(repeated) == "chunks"
    assert book.cost(repeated) * 2 < len(form.plain(repeated))


def test_the_books_own_file_is_kept_in_the_warps_own_compression(tmp_path):
    # Intention (Andrew, 2026-11-18 02:26: "parts of the system can be stored with its own system and bring the
    # whole system's size down"): the store of least forms is itself kept as the rules that make it, and it opens
    # again to the same numbers.
    book = Book(tmp_path)
    numbers = [11 * at + 7 for at in range(300)] + [10 ** 15 + at for at in range(20)]
    for number in numbers:
        book.keep(number, seconds=0.05)
    said = book.write()
    assert said["numbers"] == len(numbers) and said["kept_bytes"] > 0
    raw = Path(tmp_path / FILE).read_bytes()
    assert kept_files.is_kept(raw)                              # the book's file is a function-book form
    assert kept_files.read(tmp_path / FILE) == book.written()    # and it gives its own bytes back exactly
    again = Book(tmp_path)
    assert len(again) == len(book)
    assert [again.number_at(place) for place in range(len(again))] == \
           [book.number_at(place) for place in range(len(book))]


def test_what_the_book_says_of_itself_is_measured_not_guessed(tmp_path):
    # Intention: the book says what it cost against what the numbers would have cost written plainly, and how
    # many of each way won - which is what a mine reads and what the Eye is taught.
    book = Book(tmp_path)
    book.keep(2, seconds=0.1)
    for power in range(40, 80):
        book.keep(2 ** power + 1, seconds=0.5)
    said = book.says()
    assert said["numbers"] == len(book) and said["plain_bytes"] > 0
    assert said["book_bytes"] == len(book.written())
    assert said["share"] < 1.0                                  # these numbers cost less here than written plainly
    assert sum(said["ways"].values()) == len(book) and said["ways"].get("power", 0) > 0
    # and the honest other side of it: SMALL numbers cost MORE in a book than written plainly, because an entry
    # says how long it is and a form says which way it is. The book is for the numbers that pay for it.
    small = Book(tmp_path / "small")
    for number in range(2, 60):
        small.keep(number, seconds=0.05)
    assert small.says()["share"] > 1.0


def test_the_ways_are_a_signature_of_bits_not_a_byte_each(tmp_path):
    # Intention (Andrew, 2026-11-17 00:17-00:34: a signature stores "only the minimum for each decided choice",
    # "the least we can get away with and still store the chain of choice"): which way each entry is costs three
    # bits while there are seven ways, not a byte, and the width comes from the count of ways itself.
    assert bits_a_way() == 3
    ways = [0, 1, 2, 3, 4, 5, 6, 0, 1]
    written = _ways_written(ways, 3)
    assert len(written) == (len(ways) * 3 + 7) // 8                 # bits, not bytes
    assert _ways_back(written, 0, len(ways), 3) == (ways, len(written))
    # in the book: the parts are what is left, and a number's cost is its form alone
    book = Book(tmp_path)
    book.keep(3, seconds=0.1)
    big = 3 ** 50 + 1
    book.keep(big, seconds=1.0)
    assert book.cost(big) == len(book.forms[book.place_of(big)])
    whole = book.written()
    assert len(whole) < sum(len(entry) for entry in book.forms) + len(book.forms)
    again = Book(tmp_path)   # nothing is written yet, so this one is empty
    assert len(again) == 0
    book.write()
    assert [Book(tmp_path).number_at(place) for place in range(len(book))] == \
           [book.number_at(place) for place in range(len(book))]


def test_a_book_is_opened_from_bytes_alone(tmp_path):
    # Intention (BUILD_LOG 2466): a set of numbers kept as a book must read back from its own bytes, with no file
    # behind it - that is what lets the compression mine set the book beside the other ways on the same numbers.
    book = Book(tmp_path)
    numbers = [2, 3, 7 ** 20 + 1, 123456789, 2 ** 40]
    for number in numbers:
        book.keep(number, seconds=0.3)
    raw = book.written()
    again = Book.opened(raw)
    assert len(again) == len(book)
    assert [again.number_at(place) for place in range(len(again))] == \
           [book.number_at(place) for place in range(len(book))]
    assert again.written() == raw                       # and it writes back the very same bytes
    assert len(Book.opened(b"")) == 0                   # nothing is a book of nothing
