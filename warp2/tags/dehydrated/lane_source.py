# WARP3/warp2/tags/dehydrated/lane_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/lane_source.py
#  Used by   : warp2/record/journal.py (a closed segment whose original is not
#              on disk is read from here; handed_on - the count of the ways
#              entries were handed on, BUILD_LOG 1601c), the tests.
#  Uses      : warp2/tags/dehydrated/{book,segment_reader,small_bytes}.py;
#              (stdlib) json, threading, pathlib.
#  Description:
#    THE WARP READS THE LANE IN ITS SMALL FORM. A lane's closed segments that
#    were written small (whole_lane.py, into <lane folder>/dehydrated/) are
#    read back from there as the very lines they were, so the record, its
#    replay, its count, its tail and its check all work the same when the
#    original segment is no longer beside it. While the original is there,
#    the original is read and nothing here is used.
#    The book (every signature and web form, kept once) is read in once and
#    kept, and read again only when more segments have been written small.
#    A segment whose own small file is gone is read from the KG's corpus of
#    tags beside the book (small_bytes.py, BUILD_LOG 1621c) - the same bytes.
#  User intention (Andrew, 2026-11-10 20:00): "Now we need to get everything
#    training and working on the dehydrated forms." (20:03): "It should not
#    change what it sees just make it all in dehydrated tag forms."
#    BUILD_LOG 1503.
# ============================================================================
"""A lane's closed segments, read from their small form."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from warp2.tags.dehydrated.book import Book
from warp2.tags.dehydrated.segment_reader import SegmentReader
from warp2.tags.dehydrated.small_bytes import segment_bytes

FOLDER = "dehydrated"
RECORD = "done.json"
LAST = "last.json"


class LaneSource:
    """Intention: for one lane folder, which closed segments are held small, and their lines."""

    def __init__(self, lane_folder, home=None) -> None:
        """Intention: the folder the lane's live file sits in; its small form is in `dehydrated/` beside it. A segment
        held against web tags (`dehydrated/web_tagged/`, BUILD_LOG 1504) is read from there first."""
        self.home = Path(home) if home is not None else Path(lane_folder) / FOLDER
        self._lock = threading.Lock()
        self._record: dict = {}
        self._record_at = None
        self._book: Book | None = None
        self._book_pages = 0
        self._last = None
        self._tagged = None if home is not None else LaneSource(lane_folder, self.home / "web_tagged")
        # Intention (BUILD_LOG 1601c): how many entries this process was handed from here, by the way they were handed.
        self.handed = {"lines": 0, "whole": 0, "dehydrated": 0}
        # Intention (BUILD_LOG 2651): who may lend this reader a book already held in this process (`borrow_from`).
        self.lender = None

    def borrow_from(self, lender) -> None:
        """Intention (BUILD_LOG 2651): `lender(home, pages)` gives a book that covers `pages` closed pages of
        `home`, or None. Told to the reader of the web-tagged segments too, which is the one the writer matches."""
        self.lender = lender
        if self._tagged is not None:
            self._tagged.borrow_from(lender)

    def let_own_go(self) -> bool:
        """Whether this reader's own book was let go because the lender's covers the same pages.

        Intention (BUILD_LOG 2654): AT ONCE, NOT AT THE NEXT READ. Measured on the live runner 2026-12-04 21:37,
        after BUILD_LOG 2651: it still held the book twice (1,594,159 web tags under the writer, 1,589,019 under
        this reader). A process reads the lane first and writes after, so this reader had built its own book
        before the writer opened one - and it only looked for a lender the next time it read a closed segment,
        which a running warp may not do again in a whole sitting. The lane calls this as its writer opens. It
        costs two looks when nothing is held.
        """
        gone = self._tagged.let_own_go() if self._tagged is not None else False
        if self._book is None or self.lender is None:
            return gone
        with self._lock:
            if self._book is None or self.lender(self.home, self._book_pages) is None:
                return gone
            self._book, self._book_pages = None, 0
        return True

    def _which(self, path):
        """Intention: the source that holds this segment - the web-tagged form first, else the first form."""
        if self._tagged is not None and self._tagged.holds(path):
            return self._tagged
        return self

    def record(self) -> dict:
        """Intention: the segments held small, read again only when the record has changed on disk."""
        path = self.home / RECORD
        try:
            at = path.stat().st_mtime_ns
        except OSError:  # fault: ok no record means no segment is held small; the files are read as they are
            return {}
        if at != self._record_at:
            from warp2.equation_book import kept_files
            self._record = json.loads(kept_files.read(path).decode("utf-8"))  # fault: ok a record that cannot be read raises; nothing is guessed
            self._record_at = at
        return self._record

    def names(self, stem: str) -> list:
        """Intention: the names of this lane's segments that are held small, oldest first."""
        tagged = set(self._tagged.names(stem)) if self._tagged is not None else set()
        return sorted(tagged | {name for name in self.record() if name.startswith(f"{stem}-")})

    def holds(self, path) -> bool:
        """Intention: whether this segment is held small."""
        return Path(path).name in self.record() or (self._tagged is not None and self._tagged.holds(path))

    def entries(self, path) -> int:
        """Intention: how many lines this segment holds, without reading it."""
        source = self._which(path)
        return int(source.record()[Path(path).name]["entries"])

    def size(self, path) -> int:
        """Intention: what this segment weighs held small (its bytes and its page of the book)."""
        source = self._which(path)
        kept = source.record()[Path(path).name]
        return int(kept["bytes"]) + int(kept["page_bytes"])

    def _whole_book(self) -> Book:
        """Intention: the book with every page written so far, read in once and kept."""
        done = self.record()
        # Intention (BUILD_LOG 2651): THE BOOK THE WRITER ALREADY HOLDS IS USED, and this reader's own copy is let
        # go. Measured 2026-12-04: every process that writes the lane held the whole book twice (live_small.lends).
        lent = self.lender(self.home, len(done)) if self.lender is not None else None
        if lent is not None:
            self._book, self._book_pages = None, 0
            return lent
        if self._book is None or self._book_pages != len(done):
            book = Book(reading=True)   # BUILD_LOG 1565: a reader keeps no way back from a thing to its number
            for name in sorted(done):
                book.read_page(self.home / done[name]["page"])
            self._book, self._book_pages = book, len(done)
        return self._book

    def _reader(self, path) -> SegmentReader:
        """Intention: the reader of one segment held here, with the whole book."""
        name = Path(path).name
        with self._lock:
            book = self._whole_book()
            kept = self.record()[name]
            raw = segment_bytes(self.home, kept["small"])   # Intention (1621c): its file, else its anchor in the corpus
        return SegmentReader(book, raw, kept["entries"], kept["first_prev"], kept.get("format", 1))

    def lines(self, path):
        """Intention: the segment's lines as text, each exactly as it was written, oldest first."""
        source = self._which(path)
        if source is not self:
            yield from source.lines(path)
            return
        for line in self._reader(path).lines():
            self.handed["lines"] += 1
            yield line.decode("utf-8")

    def read(self, path):
        """Intention (BUILD_LOG 1565): the segment's entries themselves, oldest first - what a reader of the lane works
        from. An entry kept whole comes as its line of text, for the reader to take as it takes any line."""
        source = self._which(path)
        if source is not self:
            yield from source.read(path)
            return
        for entry in self._reader(path).read():
            self.handed["whole" if isinstance(entry, dict) else "lines"] += 1
            yield entry if isinstance(entry, dict) else entry.decode("utf-8")

    def dehydrated(self, path):
        """Intention: the segment's entries in their dehydrated web-tag and tag-tree form, oldest first."""
        source = self._which(path)
        if source is not self:
            yield from source.dehydrated(path)
            return
        for entry in self._reader(path).dehydrated():
            self.handed["dehydrated"] += 1
            yield entry

    def handed_on(self) -> dict:
        """Intention (BUILD_LOG 1601c): how many of the lane's entries this process has been handed from the small
        form, by the way: `lines` - written out again as text; `whole` - rebuilt as whole entries (what the store
        reads its facts from); `dehydrated` - in their web-tag and tag-tree form, nothing rebuilt. The number that
        says how much of the reading still makes entries whole."""
        mine = dict(self.handed)
        if self._tagged is not None:
            for way, many in self._tagged.handed_on().items():
                mine[way] += many
        return mine

    def last(self, path) -> str:
        """Intention (BUILD_LOG 1565): the segment's last line, without reading the segment. A closed segment never
        changes, so its last line is worked out once and kept beside the record (last.json); asking again reads
        that. Measured before this: 3 s a segment to reach the last line through the small form, where the original
        file gave it at once - and a reader catching up asks every segment for it."""
        source = self._which(path)
        if source is not self:
            return source.last(path)
        from warp2.record.kept_file import read_kept, write_kept
        name = Path(path).name
        with self._lock:
            if self._last is None:
                self._last = dict(read_kept(self.home / LAST, {}))
            if name in self._last:
                return self._last[name]
        line = ""
        for line in self.lines(path):
            pass
        with self._lock:
            self._last = {**dict(read_kept(self.home / LAST, {})), name: line.strip()}
            write_kept(self.home / LAST, self._last)
            return self._last[name]
