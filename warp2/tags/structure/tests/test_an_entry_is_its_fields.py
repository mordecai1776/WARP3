# WARP3/warp2/tags/structure/tests/test_an_entry_is_its_fields.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_an_entry_is_its_fields.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/structure/entry_fields.py; warp2/tags/structure/made_of.py (Made);
#              warp2/tags/structure/web_tags.py (WHICH_FORM).
#  Description:
#    THAT KEEPING WHICH FIELD A NUMBER IS, IS THE WHOLE DIFFERENCE. These hold the one thing that cannot be left
#    to a bench: that a number read with its field beats the same numbers read flat, and by how much. Reading a
#    segment flat makes "the number before" a different field every time, which is why context won on the web
#    tags and lost on the signatures and the times the first time it was measured.
#    `entries_in` is not stood in for here - it reads the live record and is measured by bench/entry_fields_bench.py,
#    which is better evidence than any stand-in segment would be.
#  User intention (Andrew, 2026-12-01): "we need to use tags like this for all structure types that we can find
#    as well" - every change gets its tests. BUILD_LOG 2483.
# ============================================================================
"""That a number read with its own field beats the same numbers read flat."""
from __future__ import annotations

from warp2.tags.structure import entry_fields
from warp2.tags.structure.made_of import Made
from warp2.tags.structure.web_tags import WHICH_FORM


def made_up(how_many: int) -> list:
    """Intention: entries of the shape a segment really has - a form, a step in the order that climbs, a
    signature that climbs by its own habit, and a time that climbs by another. Not one value repeats."""
    out = []
    for at in range(how_many):
        out.append([(WHICH_FORM, 53), (entry_fields.STEP_IN_THE_ORDER, at),
                    ("53:0", 100000 + at * 3), ("53:1", 900000 + at * 17)])
    return out


def test_an_entry_comes_as_its_fields_and_the_whole_form_is_its_numbers_in_order():
    """Intention: the two doors Made is given. The whole form has to be the numbers the record actually writes,
    or the comparison would be against something the record never spends."""
    entry = [(WHICH_FORM, 53), (entry_fields.STEP_IN_THE_ORDER, 7), ("53:0", 11), ("53:1", 12)]
    assert entry_fields.parts_of(entry) == tuple(entry)
    assert entry_fields.whole_entries(entry) == ((None, (53, 7, 11, 12)),)


def test_numbers_read_with_their_field_beat_the_same_numbers_read_flat():
    """Intention: THE POINT OF THE FILE. The same numbers, in the same order, read twice: once with each one
    keeping which field of which form it is, and once flat, where the number before is a different field every
    time. Flat, no way has anything to say and the stream costs the first-time naming over and over."""
    entries = made_up(400)
    kept = Made(entry_fields.parts_of)
    for entry in entries:
        kept.read(entry)
    flat = Made(lambda number: ((None, number),))
    for entry in entries:
        for _kind, part in entry:
            flat.read(part)
    assert kept.parts == flat.parts == 1600
    # Intention: measured 2026-12-01 - 43 bits with the fields kept, 11,359 read flat. 263 TIMES.
    assert kept.says()["bits"] * 100.0 < flat.says()["bits"]
    assert kept.says()["leading"] == "by its kind's step"
    # Intention: read flat there is only one kind, so the step crosses from one field to the next and says
    # nothing - the way that carries the whole stream when the fields are kept earns no weight at all here.
    assert flat.says()["weights"]["by its kind's step"] < 0.01


def test_a_climbing_field_is_said_by_its_step_and_not_by_its_value():
    """Intention: a segment's steps in the order climb and its times climb; their values never repeat and their
    differences always do. The step way is the only way that can say them at all, and the kind is what lets it -
    read flat, the step from the last number crosses from one field to another and means nothing."""
    entries = made_up(300)
    kept = Made(entry_fields.parts_of)
    for entry in entries:
        kept.read(entry)
    weights = kept.says()["weights"]
    assert weights["by its kind's step"] > 0.9
    # Intention: 300 steps, 300 signatures, 300 times, and the form number is itself one of the steps - so 900
    # distinct values over 1,200 parts, and the step way said them all without one value repeating in its field.
    assert len(kept.first.met) == 900


def test_a_place_the_tag_already_fixed_is_still_a_field():
    """Intention: a place the web tag fixes is written nowhere in the segment, but it IS part of the entry and
    the ways must see it - it is what makes two entries of the same form comparable place by place. Left out,
    the fields of two tags of the same form would not line up."""
    entry = [(WHICH_FORM, 53), (entry_fields.STEP_IN_THE_ORDER, 1), ("53:0", 500), ("53:1", 4)]
    other = [(WHICH_FORM, 53), (entry_fields.STEP_IN_THE_ORDER, 2), ("53:0", 500), ("53:1", 9)]
    made = Made(entry_fields.parts_of)
    made.read(entry)
    made.read(other)
    # Intention: the fixed place repeated, so the second entry's 500 was not a first-time naming.
    assert made.ways[1].counts.share("53:0", 500, 0.0) > 0.0
