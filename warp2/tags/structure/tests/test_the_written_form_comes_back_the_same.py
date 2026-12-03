# WARP3/warp2/tags/structure/tests/test_the_written_form_comes_back_the_same.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_the_written_form_comes_back_the_same.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/structure/{written,made_of,entry_fields,web_tags}.py; (stdlib) json, random.
#  Description:
#    THAT THE FORM IS LOSSLESS, AND THAT IT IS SELF-DESCRIBING. These are the two things that decide whether the
#    record could ever be kept this way. Lossless: every part comes back, including values nobody had seen, huge
#    values and backwards steps. Self-describing: the reader is told only how many entries there are - it reads
#    the form, the form says how many places, and each place says whether the tag fixed it, all out of the bytes
#    themselves. And the last test here is the whole claim in small: the record's own bytes, rebuilt from what
#    came back, byte for byte.
#  User intention (Andrew, 2026-12-01 06:00): "then lets get it done" - with a byte-for-byte proof, tested here
#    before it is run on the live record. BUILD_LOG 2486.
# ============================================================================
"""That the written form gives every part back, drives itself, and rebuilds the record's own bytes."""
from __future__ import annotations

import json
import random

from warp2.tags.structure import entry_fields
from warp2.tags.structure.made_of import Made
from warp2.tags.structure.web_tags import WHICH_FORM
from warp2.tags.structure.written import Reading, Writing, unzigzag, zigzag


def pairs_of(thing) -> tuple:
    """Intention: the door Made expects when a thing already comes as its (kind, part) pairs."""
    return tuple(thing)


def there_and_back(stream: list) -> tuple:
    """Intention: a list of (kind, part) written and read back with FRESH ways on each side - which is the real
    test, because a reader in another process has nothing but the bytes and the same code."""
    writing = Writing(Made(pairs_of))
    for kind, part in stream:
        writing.put(kind, part)
    raw = writing.done()
    reading = Reading(Made(pairs_of), raw)
    return [(kind, reading.get(kind)) for kind, _part in stream], raw, writing


def test_a_single_number_comes_back():
    """Intention: the shortest stream there is. A form that needs a run-up is no use for a small segment."""
    got, _raw, _writing = there_and_back([("only", 7)])
    assert got == [("only", 7)]


def test_values_nobody_has_seen_come_back_and_are_spelled_out():
    """Intention: the guesses must be allowed to miss. A value no way could have offered is spelled out in full,
    and the proof it was spelled and not guessed is in the count."""
    stream = [("k", value) for value in (5, 999999, 3, 123456789012345, 0)]
    got, _raw, writing = there_and_back(stream)
    assert got == stream
    assert writing.spelled == len(stream) and writing.guessed == 0


def test_a_huge_value_comes_back_with_no_largest_number_chosen_anywhere():
    """Intention: no set size. A number far past anything a machine word holds must still be written and read,
    because the record will outlive any width anyone picks today."""
    huge = 2 ** 300 + 12345
    got, _raw, _writing = there_and_back([("k", 1), ("k", huge), ("k", 2)])
    assert got == [("k", 1), ("k", huge), ("k", 2)]


def test_a_step_backwards_comes_back():
    """Intention: a kind does not always climb. A step the other way is written just as cheaply, which is what
    the zigzag is for, and it must come back exactly."""
    for value in (0, 1, -1, 7, -7, 2 ** 70, -(2 ** 70)):
        assert unzigzag(zigzag(value)) == value
    stream = [("k", 1000), ("k", 990), ("k", 980), ("k", 970)]
    got, _raw, _writing = there_and_back(stream)
    assert got == stream


def test_a_climbing_kind_costs_almost_nothing():
    """Intention: THE WHOLE POINT, IN BYTES AND NOT IN A READING. A kind that climbs by a habit is guessed by the
    step way every time, and a guess that is right costs a fraction of a bit. Two thousand numbers that no
    history has ever seen before, and under one byte each."""
    stream = [("clock", 500000 + at * 13) for at in range(2000)]
    got, raw, writing = there_and_back(stream)
    assert got == stream
    assert writing.guessed > len(stream) - 40     # all but the first handful
    assert len(raw) < len(stream) / 4.0           # under a quarter of a byte a number


def test_many_kinds_mixed_together_come_back():
    """Intention: the real shape - fields of different kinds interleaved, some climbing, some repeating, some
    random. Read as one flat stream this is hopeless; with each number in its own kind it must come back exact."""
    random.seed(23)
    stream = []
    for at in range(3000):
        stream.append((WHICH_FORM, 53 if at % 9 else 12))
        stream.append(("the step", at))
        stream.append(("53:0", 7))
        stream.append(("53:1", 100000 + at * 3))
        stream.append(("53:2", random.randrange(1 << 18)))
    got, raw, writing = there_and_back(stream)
    assert got == stream
    assert writing.guessed + writing.spelled == len(stream)
    # Intention: measured against WHAT THE RECORD ITSELF WOULD SPEND on the same numbers - seven digits a byte -
    # because that is the only baseline that means anything. 7,678 bytes against 29,676: 0.259 of it.
    flat = sum(len(entry_fields.as_a_varint(part)) for _kind, part in stream)
    assert len(raw) < flat * 0.30
    # Intention: and the one field that is truly random cannot go below its own eighteen bits a number, which is
    # 6,750 bytes of the 7,678 - so everything else in the stream came to under a tenth of a byte each.
    floor = 3000 * 18 / 8.0
    assert len(raw) - floor < len(stream) * 0.1


def test_a_part_that_is_not_a_whole_number_is_refused_plainly():
    """Intention: a form that pretended to take anything would be a form that could not say what it costs. It
    says no, by name, instead of writing something it cannot read back."""
    writing = Writing(Made(pairs_of))
    for bad in ("four", 4.0, None, True, (1, 2)):
        try:
            writing.put("k", bad)
        except TypeError as why:
            assert "whole numbers" in str(why)
        else:
            raise AssertionError("%r should have been refused" % (bad,))


class StandInBook:
    """Intention: a book the way the real one is shaped - web tags as a LIST, where a tag IS its index, and the
    forms as the JSON the record keeps."""

    def __init__(self, tags: list, forms: list) -> None:
        """Intention: the tags and the forms, and the lookup the real book builds as it goes."""
        self.web_tags = list(tags)
        self.forms = [json.dumps(form) for form in forms]
        self._web_tag_at = {(form, tuple(fixed)): at for at, (form, fixed) in enumerate(self.web_tags)}


def test_the_reader_drives_itself_from_the_bytes_and_the_record_s_bytes_rebuild():
    """Intention: BOTH CLAIMS AT ONCE, WHICH IS HOW THE LIVE PROOF RUNS. The reader is told only how many
    entries there are: it reads the form, the form says how many places, and each place says whether the tag
    fixed it. Then the record's own bytes are rebuilt from what came back - the tag named again from its form
    and the places it fixed - and they are the same bytes."""
    # Intention: one form of three places ("s" is a place that takes an alteration), two tags of it that fix
    # DIFFERENT places - which is exactly the case that cannot be worked out from the values alone.
    form = [["s", "s", "s"], "act", 0]
    book = StandInBook([(0, ((0, 11),)), (0, ((1, 22),))], [form])
    assert entry_fields.needs_of(book, 0) == 3
    entries, wrote = [], bytearray()
    for at in range(50):
        tag = at % 2
        _form, fixed = book.web_tags[tag]
        held = dict(fixed)
        entry = [(WHICH_FORM, 0), (entry_fields.STEP_IN_THE_ORDER, at)]
        wrote += entry_fields.as_a_varint(tag) + entry_fields.as_a_varint(at)
        for place in range(3):
            was_fixed = 1 if place in held else 0
            entry.append((f"0:{place}{entry_fields.FIXED}", was_fixed))
            if was_fixed:
                entry.append((f"0:{place}", held[place]))
                continue
            value = 1000 + place * 7 + at
            entry.append((f"0:{place}", value))
            wrote += entry_fields.as_a_varint(value)
        entries.append(entry)
    writing = Writing(Made(entry_fields.parts_of))
    for entry in entries:
        for kind, part in entry:
            writing.put(kind, part)
    raw = writing.done()
    back = entry_fields.entries_back(book, Made(entry_fields.parts_of), raw, len(entries))
    assert back == entries
    assert entry_fields.as_the_record_wrote_it(book, back) == bytes(wrote)
