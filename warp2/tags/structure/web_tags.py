# WARP3/warp2/tags/structure/web_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/web_tags.py
#  Used by   : warp2/tags/structure/lessons.py (through the caller that hands it a stream);
#              warp2/work/side/dehydrated_lessons.py (the warp's turn);
#              warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane - the record and its book);
#              warp2/store/store.py (store_home - the one definition of where the store is);
#              warp2/tags/dehydrated/small_bytes.py (segment_bytes - a segment whether or not it still has its
#              own file); warp2/tags/dehydrated/entry_form.py (EntryForm.needs - how many numbers an entry
#              holds); (stdlib) json, pathlib.
#  Description:
#    THE RECORD'S OWN DEHYDRATED FORM AS A STREAM OF THINGS MADE OF PARTS. This is the one door between the
#    record as it is actually written and the general rule in made_of.py, which knows nothing about web tags.
#    A WEB TAG IS NOT AN ATOM: the book gives (its form, its filled places), so a tag is its form plus one part
#    a filled place, and two tags are comparable exactly where they fill the same place of the same form. The
#    record codes a tag as an opaque index into 785,924 instead; measured 2026-12-01 on the real book and six
#    real segments, 491,542 tags, learning as it read: whole opaque tags 315,018 bytes, as the parts they are
#    built from 249,545 - 0.792 of it.
#    ONE SEGMENT IS ONE READING. The ways rebuild themselves from the segment they are reading and nothing is
#    kept between turns but which segments have been read - a segment holds tens of thousands of entries and
#    hundreds of thousands of parts, which is far more than the ways need to settle, so a turn is bounded by the
#    record's own shape and not by a number anyone chose.
#  User intention (Andrew, 2026-12-01): "also we need to take into acounts web tags that are built out of
#    smaller ones"; and his rule that nothing is written that a reader can rebuild. BUILD_LOG 2483.
# ============================================================================
"""The record's web tags as a stream of things made of parts, one segment at a time."""
from __future__ import annotations

import json
from pathlib import Path

WHICH_FORM = "which form"


def lane_of(state, form: int = 2):
    """Intention: the record's whole lane, opened quietly - the one way in to the book and the segments.

    It is given the STATE folder and asks `store_home` where the store is, because that is the warp's one
    definition of it; a path spelled out here would be a second answer to the same question and was wrong the
    first time it was tried (it found no segment at all).
    """
    from warp2.store.store import store_home
    from warp2.tags.dehydrated.whole_lane import WholeLane
    return WholeLane(store_home(Path(state)) / "tags", say=lambda text: None, form=int(form))


def segment_names(done: dict) -> list:
    """Intention: the record's segments oldest first, so a turn carries on where the last one stopped."""
    return sorted(done)


def tags_in(lane, book, done: dict, name: str) -> list:
    """Intention: the web tag of every entry of one segment, in the order they were written.

    It walks the segment exactly as the warp's own reader does (form 2): a tag, its step, then one number for
    each place of its form the tag did not already fix. Only the tags are kept here - the signatures and the
    times are other streams with their own kinds, and this file is the tag one.
    """
    from warp2.tags.dehydrated.entry_form import EntryForm
    from warp2.tags.dehydrated.small_bytes import segment_bytes
    raw = bytes(segment_bytes(lane.home, done[name]["small"]))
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
    for _ in range(int(done[name]["entries"])):
        tag, at = get(at)
        out.append(tag)
        form_number, filled = book.web_tags[tag]
        if form_number not in needs:
            needs[form_number] = EntryForm.needs(json.loads(book.forms[form_number]))
        _step, at = get(at)
        fixed = dict(filled)   # Intention: the book gives PAIRS; read as a list `place in filled` is never true
        for place in range(needs[form_number]):
            if place not in fixed:
                _value, at = get(at)
    return out


def parts_of(book):
    """Intention: a `parts_of` for Made - a web tag broken into the smaller things it is built from.

    The first part is WHICH FORM the tag has, in its own kind, because that is what says how many parts follow
    and what they mean. Then one part a filled place, each in the kind of that place of that form - so two tags
    of different forms never teach each other, and two tags of the same form teach each other place by place.
    A tag the book does not hold is handed back whole: it is a thing of one unnamed part and says itself.
    """
    def made_of(tag):
        """Intention: this tag's (kind, part) pairs, in the order the form holds them.

        The book holds its web tags as a LIST and a tag IS its place in that list, so the lookup is an index and
        not a key. Asked for a key it quietly answered nothing for every tag in the record and the whole measure
        came out identical both ways - which is how that was caught.
        """
        held = book.web_tags[tag] if 0 <= tag < len(book.web_tags) else None
        if held is None:
            return ((None, tag),)
        form_number, filled = held
        out = [(WHICH_FORM, form_number)]
        for place, value in dict(filled).items():
            out.append((f"{form_number}:{place}", value))
        return tuple(out)
    return made_of
