# WARP2/warp2/tags/dehydrated/lane_source.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/lane_source.py
#  Used by   : warp2/record/journal.py (a closed segment whose original is not
#              on disk is read from here), the tests.
#  Uses      : warp2/tags/dehydrated/{book,segment_reader}.py; (stdlib) json,
#              threading, pathlib.
#  Description:
#    THE WARP READS THE LANE IN ITS SMALL FORM. A lane's closed segments that
#    were written small (whole_lane.py, into <lane folder>/dehydrated/) are
#    read back from there as the very lines they were, so the record, its
#    replay, its count, its tail and its check all work the same when the
#    original segment is no longer beside it. While the original is there,
#    the original is read and nothing here is used.
#    The book (every signature and web form, kept once) is read in once and
#    kept, and read again only when more segments have been written small.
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

FOLDER = "dehydrated"
RECORD = "done.json"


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
        self._tagged = None if home is not None else LaneSource(lane_folder, self.home / "web_tagged")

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
            self._record = json.loads(path.read_text(encoding="utf-8"))  # fault: ok a record that cannot be read raises; nothing is guessed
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
        if self._book is None or self._book_pages != len(done):
            book = Book()
            for name in sorted(done):
                book.read_page(self.home / done[name]["page"])
            self._book, self._book_pages = book, len(done)
        return self._book

    def lines(self, path):
        """Intention: the segment's lines as text, each exactly as it was written, oldest first."""
        source = self._which(path)
        if source is not self:
            yield from source.lines(path)
            return
        name = Path(path).name
        with self._lock:
            book = self._whole_book()
            kept = self.record()[name]
            raw = (self.home / kept["small"]).read_bytes()
        for line in SegmentReader(book, raw, kept["entries"], kept["first_prev"], kept.get("format", 1)).lines():
            yield line.decode("utf-8")
