# WARP3/warp2/tags/structure/entry_fields.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/entry_fields.py
#  Used by   : bench/entry_fields_bench.py (what it is worth on the live record);
#              bench/fields_written_bench.py (the byte-for-byte proof); warp2/tags/structure/written.py is used
#              BY it, not the other way round - the import is inside entries_back;
#              warp2/tags/structure/tests/test_an_entry_is_its_fields.py.
#  Uses      : warp2/tags/structure/web_tags.py (lane_of, segment_names, WHICH_FORM);
#              warp2/tags/dehydrated/entry_form.py (EntryForm.needs); (stdlib) json.
#  Description:
#    A WHOLE ENTRY OF THE RECORD AS THE FIELDS IT IS MADE OF - the next structure type up from a web tag.
#    A kept segment is one long run of written numbers, and the warp's reader walks it as: the entry's web tag,
#    its step in the order, then one number for each place of its form the tag did not already fix. Read flat -
#    one number after another, the next number predicted from the last whatever it was - "the number before" is a
#    DIFFERENT FIELD every time, and that is exactly why context won on the web tags and lost on the signatures
#    and the times when it was first measured. Here each number keeps WHICH FIELD OF WHICH FORM it is, which is
#    its kind, so a signature is only ever read against signatures of the same place of the same form.
#    THE STEP MATTERS MOST HERE. A segment's steps in the order climb, and its times climb; their values never
#    repeat and their differences almost always do, so `ByItsKindsStep` is the way that can say them at all.
#    Nothing about the bytes changes: this reads a segment exactly as the reader does and spends nothing.
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well". BUILD_LOG 2483.
# ============================================================================
"""A whole entry of the record said as the fields it is made of, each field in its own kind."""
from __future__ import annotations

import json

from warp2.tags.structure.web_tags import WHICH_FORM

STEP_IN_THE_ORDER = "the step in the order"
# Intention: a place's kind for whether the tag fixed it, said once here so the writer of an entry and the
# reader that takes one apart cannot spell it differently.
FIXED = " fixed"


def entries_in(lane, book, done: dict, name: str) -> list:
    """Intention: one segment of the record as a list of entries, each entry a list of (kind, part) pairs.

    It walks the segment the way the warp's own reader does (form 2) and keeps WHICH FIELD each number is, which
    is the whole point: a number's kind is which place of which form it fills, so numbers are only ever compared
    with the numbers that mean the same thing.
    """
    from warp2.tags.dehydrated.small_bytes import segment_bytes
    return entries_of(book, bytes(segment_bytes(lane.home, done[name]["small"])), int(done[name]["entries"]))


def entries_of(book, raw: bytes, how_many: int) -> list:
    """Intention: THE SAME WALK, GIVEN THE BYTES RATHER THAN THE SEGMENT'S NAME - so a writer that already holds
    a segment's form-2 bytes (whole_lane, writing a closed segment) takes them apart without going back to disk.

    `entries_in` above is this with the bytes fetched for it; there is one walk and not two.
    """
    from warp2.tags.dehydrated.entry_form import EntryForm
    at, needs, out = 0, {}, []

    def get(place: int) -> tuple:
        """Intention: one written number from `place`, and where the next one starts."""
        number = shift = 0
        while True:
            byte = raw[place]
            place += 1
            number |= (byte & 0x7F) << shift
            shift += 7
            if not byte & 0x80:
                return number, place
    for _ in range(int(how_many)):
        tag, at = get(at)
        # Intention: a tag the book does not hold gets form -1 and no places - a whole number, because every
        # part of an entry has to be a whole number for the written form to take it, and nothing in the record
        # may become unwritable because the book is missing a tag.
        form_number, filled = book.web_tags[tag] if 0 <= tag < len(book.web_tags) else (-1, ())
        if form_number not in needs:
            needs[form_number] = 0 if form_number < 0 else EntryForm.needs(json.loads(book.forms[form_number]))
        step, at = get(at)
        # Intention: the tag is kept as its FORM and its filled places, so an entry's structure and its values
        # are the same kind of thing to the ways; and the step in the order is its own kind, because it climbs.
        entry = [(WHICH_FORM, form_number), (STEP_IN_THE_ORDER, step)]
        fixed = dict(filled)
        for place in range(needs[form_number]):
            # Intention: WHETHER A PLACE WAS FIXED BY THE TAG IS PART OF THE ENTRY and has to be kept, or the
            # tag cannot be named again. A tag IS its form and the places it fixes, with their values; two tags
            # of one form may fix different places, so which ones were fixed cannot be worked out from the
            # values. It is its own kind, so it costs a learned yes-or-no per place of per form - which is
            # almost nothing, because a place of a form is nearly always fixed or nearly always written.
            was_fixed = 1 if place in fixed else 0
            entry.append((f"{form_number}:{place}{FIXED}", was_fixed))
            if was_fixed:
                entry.append((f"{form_number}:{place}", fixed[place]))
                continue
            value, at = get(at)
            entry.append((f"{form_number}:{place}", value))
        out.append(entry)
    return out


def parts_of(entry) -> tuple:
    """Intention: the `parts_of` for Made - an entry already comes as its (kind, part) pairs, so this is only
    the door Made expects, and `entries_in` above is where the real taking apart happens."""
    return tuple(entry)


def whole_entries(entry) -> tuple:
    """Intention: an entry as ONE part of no kind - the floor the fields have to beat. The whole entry is its
    numbers in order, which is exactly what the record writes, so this IS what the record spends now."""
    return ((None, tuple(part for _kind, part in entry)),)


def tag_of(book, form: int, fixed) -> int:
    """Intention: THE TAG'S OWN NUMBER, NAMED AGAIN FROM ITS FORM AND THE PLACES IT FIXES - which is what makes
    the fields form lossless against the record's own bytes.

    The record writes a tag as an opaque index into the book. That index is not a fact about the entry; it is a
    fact about the book, and the book can give it back from the tag's identity. So the fields form never has to
    write the index at all, and the bytes still rebuild exactly.
    """
    key = (int(form), tuple((int(place), int(value)) for place, value in fixed))
    at = getattr(book, "_web_tag_at", None)
    if at is not None and key in at:
        return int(at[key])
    # Intention: a book that was read back rather than built up may not carry the lookup; the list itself is
    # the same fact said the long way round, so it is walked once and remembered here.
    held = _walked(book)
    return int(held[key])


_WALKED: dict = {}


def _walked(book) -> dict:
    """Intention: the book's web tags as a lookup from identity to number, walked once per book."""
    held = _WALKED.get(id(book))
    if held is None:
        held = _WALKED[id(book)] = {(int(form), tuple((int(p), int(v)) for p, v in fixed)): at
                                    for at, (form, fixed) in enumerate(book.web_tags)}
    return held


def fixed_in(entry) -> tuple:
    """Intention: an entry read back, taken apart into (form, the places it fixed, the step, the places that were
    written) - what a rebuild of the record's own bytes needs, and nothing else. It is walked twice because the
    fixed-or-not of a place is written before its value, and the places come in the form's own order."""
    form, step = None, None
    fixed, written, flags = [], [], {}
    for kind, part in entry:
        if kind == WHICH_FORM:
            form = part
        elif kind == STEP_IN_THE_ORDER:
            step = part
        elif str(kind).endswith(FIXED):
            flags[str(kind)[:-len(FIXED)]] = part
    for kind, part in entry:
        if kind in (WHICH_FORM, STEP_IN_THE_ORDER) or str(kind).endswith(FIXED):
            continue
        place = int(str(kind).split(":")[1])
        if flags.get(str(kind)):
            fixed.append((place, part))
        else:
            written.append((place, part))
    return form, tuple(fixed), step, tuple(value for _place, value in written)


def needs_of(book, form: int) -> int:
    """Intention: how many places a form has - asked of the book, which is where the answer lives. A form below
    zero is a tag the book does not hold and has no places."""
    if int(form) < 0:
        return 0
    held = _NEEDS.setdefault(id(book), {})
    if form not in held:
        from warp2.tags.dehydrated.entry_form import EntryForm
        held[form] = EntryForm.needs(json.loads(book.forms[form]))
    return int(held[form])


_NEEDS: dict = {}


def entries_back(book, made, raw, how_many: int) -> list:
    """Intention: THE ENTRIES READ BACK OUT OF THE WRITTEN FORM, with the reader driving itself.

    Nothing tells the reader the shape of an entry: it reads the form, the form says how many places there are,
    and each place says whether the tag fixed it before it says its value. That is what makes the form
    self-describing - the only thing it is told from outside is how many entries there are, which the record
    already keeps for every segment of its own.
    """
    from warp2.tags.structure.written import Reading
    reading = Reading(made, raw)
    out = []
    for _ in range(int(how_many)):
        form = reading.get(WHICH_FORM)
        entry = [(WHICH_FORM, form), (STEP_IN_THE_ORDER, reading.get(STEP_IN_THE_ORDER))]
        for place in range(needs_of(book, form)):
            entry.append((f"{form}:{place}{FIXED}", reading.get(f"{form}:{place}{FIXED}")))
            entry.append((f"{form}:{place}", reading.get(f"{form}:{place}")))
        out.append(entry)
    return out


def as_a_varint(value: int) -> bytes:
    """Intention: one number in the form the record itself writes - seven digits a byte, the top bit saying
    there is more. It is here so a rebuild can be compared with the record's own bytes and not with an idea of
    them."""
    out, held = bytearray(), int(value)
    while True:
        byte = held & 0x7F
        held >>= 7
        if held:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def as_the_record_wrote_it(book, entries: list) -> bytes:
    """Intention: THE RECORD'S OWN BYTES, REBUILT FROM THE ENTRIES - the tag named again from its form and the
    places it fixed, then the step, then the places that were written. This is the proof: if these bytes are the
    bytes on disk, the fields form carried everything the record's own form carries."""
    out = bytearray()
    for entry in entries:
        form, fixed, step, written = fixed_in(entry)
        out += as_a_varint(tag_of(book, form, fixed))
        out += as_a_varint(step)
        for value in written:
            out += as_a_varint(value)
    return bytes(out)
