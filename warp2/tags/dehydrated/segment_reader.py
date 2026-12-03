# WARP3/warp2/tags/dehydrated/segment_reader.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/segment_reader.py
#  Used by   : warp2/tags/dehydrated/whole_lane.py; anything that reads the lane back.
#  Uses      : warp2/tags/dehydrated/{book,entry_form,time_value,varint}.py; (stdlib) json.
#  Description:
#    One small segment read back into the lines the lane wrote, with the book.
#    Each line's hash is worked out again from its content and the hash before
#    it; the first line is given the hash the segment followed.
#    BUILD_LOG 1565: `read` hands on each entry itself, so a reader of the
#    lane works from the small form without a line being written and read.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""A small segment, read back as the lines it came from."""
from __future__ import annotations

import json

from warp2.tags.dehydrated.entry_form import WHOLE, EntryForm
from warp2.tags.dehydrated.time_value import TimeValue
from warp2.tags.dehydrated.varint import Varint


class SegmentReader:
    """Intention: the lines of one segment, in order, from its small bytes and the book."""

    def __init__(self, book, raw, entries: int, first_prev: str, form: int = 1) -> None:
        """Intention: the book, the segment's bytes, how many lines it holds, the hash its first line followed, and
        the form it was written in (1: against web forms; 2, BUILD_LOG 1504: against web tags; 3, BUILD_LOG 2405:
        form 2's numbers kept as ratio sets; 4, BUILD_LOG 2505: form 2's numbers kept as the fields they are)."""
        self.book, self.raw, self.entries, self.first_prev = book, raw, int(entries), str(first_prev)
        self.format = int(form)
        # Intention (BUILD_LOG 2405, corrected by 2411): form 3 is a re-coding of form 2's numbers, so it is
        # opened back to form 2's bytes here and read as form 2 from then on - one reader, one walk, no second way
        # to read a line. THE RECORD SAYS WHICH FORM A SEGMENT IS IN, not the bytes: a varint stream can begin
        # with any byte at all, so form 2 bytes that happen to begin with form 3's mark (1 in 65,536) must never
        # be opened as form 3. The writer records the form it actually wrote (whole_lane.written_form), so the
        # record is always right; the mark is then only read to tell a segment written in form 2 by a lane that
        # was asking for form 3 (form 3 was no smaller for it) from one that was really written in form 3.
        if self.format >= 3:
            # Intention (BUILD_LOG 2505): form 4 is a re-coding of form 2's numbers too - the fields they are
            # made of, written with the ways and an exact coder - so it is opened back to form 2's bytes here
            # and read as form 2 from then on. One reader, one walk, no third way to read a line. It is tried
            # first because its mark is its own, and a lane asked for form 4 may still have written form 3 or
            # form 2 for a segment neither helped.
            from warp2.tags.dehydrated.fields_segment import is_form_4
            from warp2.tags.dehydrated.fields_segment import opened as opened_4
            from warp2.tags.dehydrated.ratio_segment import is_form_3, opened
            if is_form_4(self.raw):
                self.raw = opened_4(book, self.raw)
            elif is_form_3(self.raw):
                self.raw = opened(book, self.raw)
            self.format = 2
        self._forms: dict = {}

    def _form(self, number: int) -> list:
        """Intention: a web form read from the book once."""
        if number not in self._forms:
            self._forms[number] = json.loads(self.book.forms[number])
        return self._forms[number]

    def _each(self):
        """Intention: (web form, alterations, order number) for each entry in turn."""
        at, seq, time = 0, 0, 0
        for _ in range(self.entries):
            number, at = Varint.get(self.raw, at)
            fixed: dict = {}
            if self.format >= 2:
                number, filled = self.book.web_tags[number]
                fixed = dict(filled)
            step, at = Varint.get(self.raw, at)
            seq += Varint.unfold(step)
            form, alterations = self._form(number), []
            for place in range(EntryForm.needs(form)):
                if place in fixed:
                    alterations.append(self.book.signatures[fixed[place]])
                    continue
                value, at = Varint.get(self.raw, at)
                if value & 1:
                    time += Varint.unfold(value >> 1)
                    alterations.append(TimeValue.written(time))
                else:
                    alterations.append(self.book.signatures[value >> 1])
            yield form, alterations, seq

    def lines(self):
        """Intention: each line as the lane wrote it."""
        prev = self.first_prev
        for form, alterations, seq in self._each():
            line, prev = EntryForm.back(form, alterations, seq, prev)
            yield line

    def read(self):
        """Intention (BUILD_LOG 1565): each entry as the lane holds it - the same thing a reader gets by reading the
        line and taking it apart, without the line being written or taken apart. An entry kept whole (not shaped
        like the lane's entries) is handed on as its line, for the reader to take as it takes any line."""
        prev = self.first_prev
        for form, alterations, seq in self._each():
            if form[0] == WHOLE:
                line, prev = EntryForm.back(form, alterations, seq, prev)
                yield line
                continue
            entry, _body = EntryForm.linked(form, alterations, seq, prev)
            prev = entry["hash"]
            yield entry

    def dehydrated(self):
        """Intention: each entry in its dehydrated web-tag and tag-tree form, with its fixed slots and alterations,
        without writing lines or hashing."""
        at, seq, time = 0, 0, 0
        for _ in range(self.entries):
            raw_number, at = Varint.get(self.raw, at)
            wt_number = raw_number if self.format >= 2 else None
            fixed: dict = {}
            if self.format >= 2:
                form_number, filled = self.book.web_tags[raw_number]
                fixed = dict(filled)
            else:
                form_number = raw_number
            step, at = Varint.get(self.raw, at)
            seq += Varint.unfold(step)
            form = self._form(form_number)
            slots, fixed_slots, delta_slots = [], [], []
            for place in range(EntryForm.needs(form)):
                if place in fixed:
                    val = self.book.signatures[fixed[place]]
                    slots.append(val)
                    fixed_slots.append((place, val))
                    continue
                value, at = Varint.get(self.raw, at)
                if value & 1:
                    time += Varint.unfold(value >> 1)
                    val = TimeValue.written(time)
                else:
                    val = self.book.signatures[value >> 1]
                slots.append(val)
                delta_slots.append((place, val))
            tags, act, ts = EntryForm.unpacked(form, slots)
            yield {
                "seq": seq,
                "ts": ts,
                "web_tag": f"<wt:{wt_number}>" if wt_number is not None else f"<wf:{form_number}>",
                "web_tag_id": wt_number,
                "form_id": form_number,
                "form": form,
                "fixed": fixed_slots,
                "alterations": delta_slots,
                "tags": tags,
                "act": act,
            }
