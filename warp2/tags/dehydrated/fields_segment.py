# WARP3/warp2/tags/dehydrated/fields_segment.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/fields_segment.py
#  Used by   : warp2/tags/dehydrated/whole_lane.py (written_form - the form a closed segment is kept in);
#              warp2/tags/dehydrated/segment_reader.py (form 4 opened back to form 2);
#              warp2/tags/dehydrated/tests/test_a_segment_kept_as_its_fields_opens_back_the_same.py.
#  Uses      : warp2/tags/structure/entry_fields.py (entries_of, as_the_record_wrote_it, entries_back);
#              warp2/tags/structure/{made_of,written}.py (the ways and the coder); (stdlib) struct.
#  Description:
#    FORM 4: A CLOSED SEGMENT KEPT AS THE FIELDS ITS ENTRIES ARE MADE OF.
#    The twin of ratio_segment.py's form 3, and it follows its shape exactly, because that shape is right: the
#    bytes are made, OPENED BACK HERE BEFORE THEY ARE GIVEN, and handed on only when they open to the very form-2
#    bytes. Bytes that would not are never handed on, so a reader can never meet a segment that does not read.
#    WHAT IT IS. Form 2 writes a segment's numbers as flat varints: a web tag, a step in the order, then one
#    number for each place the tag did not fix. Form 4 writes the same numbers with each one keeping WHICH PLACE
#    OF WHICH FORM it fills - its kind - and prices them with weighted ways learned as it reads, through an exact
#    range coder (warp2/tags/structure/). Read flat, "the number before" is a different field every time; read
#    with its field, a signature is only ever read against signatures of the same place of the same form.
#    MEASURED ON THE LIVE RECORD, all 188 segments, 2026-12-01: 178,687,089 bytes of form 2 against 74,049,831 in
#    form 4 - 0.414 of it. Best segment 0.256, worst 0.632, middle 0.407. Eight segments spread across the record
#    were opened back and REBUILT THE RECORD'S OWN BYTES EXACTLY. The corpus holds the form-2 bytes at
#    113,791,314, so against what is on disk today it is 0.651 - about 39.7 MB.
#    WHY ONLY A CLOSED SEGMENT. A range coder's state is its span and its learned places, not its bytes, so a
#    part-written form-4 stream cannot be taken up again from the bytes alone. The live segment stays form 2,
#    which resumes across a restart (BUILD_LOG 2399); a segment is kept as its fields when it closes, which is
#    the one moment all of its numbers are known at once.
#  User intention (Andrew, 2026-12-01 19:41): "Get it done and working as described" - the fields form into the
#    record's own write path. BUILD_LOG 2505.
# ============================================================================
"""Form 4: a closed segment's numbers kept as the fields they are, opened back before they are ever handed on."""
from __future__ import annotations

import struct

# Intention: the mark says these bytes are form 4, for telling a segment really written in form 4 from one a lane
# asking for form 4 wrote in form 2 because form 4 was no smaller. THE RECORD SAYS WHICH FORM A SEGMENT IS IN;
# the mark is only ever read to tell those two apart, the same rule form 3 follows and for the same reason.
MARK = b"F4"
HEAD = struct.Struct("<2sI")


def fielded(book, raw, entries: int) -> bytes:
    """Intention: form 4 for these form-2 bytes - the mark, how many lines, then the entries' fields written with
    the ways and the coder. Read back here before it is given: bytes that would not open to the very form-2 bytes
    are never handed on."""
    from warp2.tags.structure import entry_fields
    from warp2.tags.structure.made_of import Made
    from warp2.tags.structure.written import Writing
    held = entry_fields.entries_of(book, bytes(raw), int(entries))
    writing = Writing(Made(entry_fields.parts_of))
    for entry in held:
        for kind, part in entry:
            writing.put(kind, part)
    form = HEAD.pack(MARK, int(entries)) + writing.done()
    if opened(book, form) != bytes(raw):
        raise ValueError("a segment did not open back to its form-2 bytes; form 4 was not kept")
    return form


def is_form_4(raw) -> bool:
    """Intention: whether these bytes carry form 4's mark - read only to tell a segment written in form 4 from
    one written in form 2 by a lane that was asking for form 4."""
    return bytes(raw[:2]) == MARK


def opened(book, form) -> bytes:
    """Intention: the form-2 bytes back, byte for byte, from form 4 and the same book.

    The reader drives itself out of the bytes - it reads an entry's form, the form says how many places there
    are, and each place says whether the tag fixed it - so the only thing it is told from outside is how many
    entries there are, which the mark carries.
    """
    from warp2.tags.structure import entry_fields
    from warp2.tags.structure.made_of import Made
    raw = bytes(form)
    mark, entries = HEAD.unpack_from(raw, 0)
    if mark != MARK:
        raise ValueError("these bytes are not a segment in form 4")
    held = entry_fields.entries_back(book, Made(entry_fields.parts_of), raw[HEAD.size:], int(entries))
    return entry_fields.as_the_record_wrote_it(book, held)
