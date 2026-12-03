# WARP3/warp2/tags/dehydrated/segment_writer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/segment_writer.py
#  Used by   : warp2/tags/dehydrated/whole_lane.py.
#  Uses      : warp2/tags/dehydrated/{book,entry_form,varint}.py.
#  Description:
#    One closed segment written small. For each line: its web form's number
#    (format 1) or its web tag's number and only the places the web tag does
#    not fill (format 2, BUILD_LOG 1504, web_tagger.py),
#    its order number as the step from the line before, then its alterations -
#    a signature as twice its number in the book, a time as the step from the
#    time before it (folded, doubled, plus one). The segment starts from
#    nothing for order and time, so it can be read with the book alone.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""A closed segment of the lane, written small."""
from __future__ import annotations

from warp2.tags.dehydrated.entry_form import EntryForm
from warp2.tags.dehydrated.varint import Varint
from warp2.tags.dehydrated.web_tagger import WebTagger


class SegmentWriter:
    """Intention: lines in, the segment's small bytes out; the book grows as it goes."""

    def __init__(self, book, form: int = 1, tagger=None, resume=None) -> None:
        """Intention: the book this segment's signatures, web forms and web tags go in; the form it is written in
        (1: each entry against its web form; 2, BUILD_LOG 1504: each entry against its web tag); the web tagger the
        lane shares across its segments. `resume` (BUILD_LOG 2399) carries a segment already part written - its
        bytes, how many lines are in them, and the order number and time the next line steps from - so the live
        segment goes on being written small across a restart instead of being written again from its first line."""
        self.book = book
        self.format = int(form)
        self.tagger = tagger if tagger is not None else WebTagger(book)
        self.raw = bytearray(resume["raw"] if resume else b"")
        self.entries = int(resume["entries"]) if resume else 0
        self._seq = int(resume["seq"]) if resume else 0
        self._time = int(resume["time"]) if resume else 0

    def where(self) -> dict:
        """Intention (BUILD_LOG 2399): what a later writer needs to go on from here - everything but the bytes,
        which the caller already holds."""
        return {"entries": self.entries, "seq": self._seq, "time": self._time}

    def add(self, line: bytes) -> None:
        """Intention: one line of the lane, added."""
        form, alterations, seq = EntryForm.of(line)
        number = self.book.form(form)
        fixed: dict = {}
        if self.format >= 2:
            slots = [(place, self.book.signature(value)) for place, (kind, value) in enumerate(alterations)
                     if kind == "s"]
            tag, filled = self.tagger.choose(number, slots)
            fixed = dict(filled)
            Varint.put(tag, self.raw)
        else:
            Varint.put(number, self.raw)
        Varint.put(Varint.fold(seq - self._seq), self.raw)
        self._seq = seq
        for place, (kind, value) in enumerate(alterations):
            if place in fixed:
                continue
            if kind == "t":
                Varint.put(Varint.fold(value - self._time) * 2 + 1, self.raw)
                self._time = value
            else:
                Varint.put(self.book.signature(value) * 2, self.raw)
        self.entries += 1
