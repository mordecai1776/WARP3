# WARP3/warp2/tags/dehydrated/whole_lane.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/whole_lane.py
#  Used by   : the command lane (python -m warp2.tags.dehydrated.whole_lane); the tests.
#  Uses      : warp2/tags/dehydrated/{book,segment_writer,segment_reader,small_bytes}.py; warp2/tags/lane.py (tags_dir); warp2/util.py (atomic_write_bytes); (stdlib) json, hashlib, time, pathlib.
#  Description:
#    Every closed segment of the tag lane written small, one after another,
#    each checked before it counts.
#      * In order, from the first segment not yet done.
#      * A segment is written (segment_writer.py), then read back from the
#        small bytes and the book (segment_reader.py) and set beside the
#        original line by line. Only when every line is the same, byte for
#        byte, are its bytes (entries-NNNN.bin), its page of the book
#        (book-NNNN.json) and its line in the record (done.json) written.
#      * A segment that does not read back the same is not written, what it
#        added to the book is dropped, and the run stops and says where.
#      * (BUILD_LOG 2402) A segment the lane already wrote small line by line while it was open (live_small.py) is
#        TAKEN AS IT IS once its bytes read back as its lines, instead of being written small all over again.
#      * KEPT AS IT GOES: each segment is on disk before the next starts, so a
#        run that is stopped carries on from the next segment. It works inside
#        the seconds it is given and says how far it got.
#        (BUILD_LOG 2388) A run with a segment to do always does one, however
#        few seconds it is given - else a turn shorter than the reading of the
#        book would never write a segment at all.
#      * The original segments are never touched, moved or removed here.
#      * A kept segment is read through small_bytes.py - its file, or its
#        anchor in the KG's corpus of tags when the file is gone (1621c).
#    The live segment (tags.jsonl) is still being written and is left as it is.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (18:52): "We don't need to throw any of that out." (17:02): "I
#    told you things save so that loss doesn't happen". BUILD_LOG 1502.
# ============================================================================
"""The whole tag lane, written small and read back, segment by segment."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

from warp2.tags.dehydrated.book import Book
from warp2.tags.dehydrated.segment_reader import SegmentReader
from warp2.tags.dehydrated.small_bytes import segment_bytes
from warp2.tags.dehydrated.segment_writer import SegmentWriter
from warp2.util import atomic_write_bytes

FOLDER = "dehydrated"
RECORD = "done.json"
# Intention (BUILD_LOG 1504): format 2 - each entry against its web tag - is kept in its own folder inside, so the
# format 1 copy stays whole until format 2 covers every segment.
WEB_TAGGED = "web_tagged"


class WholeLane:
    """Intention: the closed segments of one tag lane, each written small once it reads back the same."""

    def __init__(self, tags_folder, say=print, form: int = 1) -> None:
        """Intention: where the lane is (state/store/tags), how progress is said, and the form it is written in
        (1: against web forms; 2, BUILD_LOG 1504: against web tags, in its own folder)."""
        self.tags = Path(tags_folder)
        self.format = int(form)
        self.home = self.tags / FOLDER / WEB_TAGGED if self.format >= 2 else self.tags / FOLDER
        self.say = say
        self._tagger = None

    def segments(self) -> list:
        """Intention: the closed segments, oldest first."""
        return sorted((self.tags / "archive").glob("tags-*.jsonl"))

    def record(self) -> dict:
        """Intention: which segments are done, and what each came to."""
        path = self.home / RECORD
        from warp2.equation_book import kept_files
        return json.loads(kept_files.read(path).decode("utf-8")) if path.is_file() else {}  # fault: ok no record yet means no segment is done; a record that cannot be read raises

    def book(self, done: dict) -> Book:
        """Intention: the book as the done segments left it, read from their pages in order."""
        book = Book()
        for name in sorted(done):
            book.read_page(self.home / done[name]["page"])
        return book

    def run(self, seconds: float = 0.0) -> dict:
        """Intention: segments written small from where the last run stopped, until all are done or the seconds are used."""
        began = time.monotonic()
        self.home.mkdir(parents=True, exist_ok=True)
        done = self.record()
        book = self.book(done)
        todo = [path for path in self.segments() if path.name not in done]
        self.say(f"{len(done)} segment(s) already done, {len(todo)} to do; the book holds {len(book.signatures)} "
                 f"signatures and {len(book.forms)} web forms")
        for at, path in enumerate(todo):
            # Intention (BUILD_LOG 2388): THE FIRST SEGMENT IS ALWAYS DONE. Reading the book comes before the first
            # segment and takes longer as the book grows; a non-learning step's turn is 30 s (600 s by its 0.05
            # share). Seen 2026-11-27 to 11-28: with 184 segments done the book took about 50 s to read, every turn
            # was over before its first segment, and segments 0185 and 0186 (52 MB each) stayed plain for 39 hours
            # while the step said "ok". The cadence spaces the step by what its turn cost, so a turn that does one
            # whole segment keeps the step inside its share; a turn that does none never ends the wait.
            if at and seconds and time.monotonic() - began >= seconds:
                break
            said = self.one(path, book)
            if not said["same"]:
                self.say(f"STOPPED: {path.name} did not read back the same at line {said['line']}; nothing written for it")
                return self.total(self.record(), stopped=path.name)
            done[path.name] = said["kept"]
            atomic_write_bytes(self.home / RECORD, json.dumps(done, indent=1, sort_keys=True).encode("utf-8"))
            kept = said["kept"]
            self.say(f"{path.name}: {kept['entries']} entries, {kept['was'] / 2**20:.1f} MB -> "
                     f"{(kept['bytes'] + kept['page_bytes']) / 2**20:.2f} MB, every line the same | "
                     f"{len(done)} of {len(self.segments())} done, "
                     f"{time.monotonic() - began:.0f} s")
        return self.total(self.record())

    def written_form(self, book: Book, raw: bytes, entries: int) -> tuple:
        """Intention (BUILD_LOG 2405): (the bytes to write, the form they are in). While this lane is asked for
        form 3, the segment's numbers are kept as ratio sets (ratio_segment.py) and those bytes are written only
        when they are SMALLER and open back to the very form-2 bytes (squeezed checks that itself). Anything else -
        no smaller, or any trouble at all - and form 2's bytes are written as they are and said to be form 2: the
        segment is never left unwritten over a form that did not pay. Segments already written stay as they are;
        nothing is re-coded behind them, and a reader asks the bytes what they are."""
        if self.format < 3:
            return raw, self.format
        # Intention (BUILD_LOG 2505): a lane asked for form 4 reads BOTH re-codings and keeps the smallest that
        # opens back to the very form-2 bytes - the same rule as everywhere else in this tree, read and never
        # assumed. Measured on the live record, all 188 segments: form 4 came to 0.414 of form 2. Neither
        # smaller, or any trouble at all, and form 2's bytes are written as they are and said to be form 2: the
        # segment is never left unwritten over a form that did not pay.
        from warp2.tags.dehydrated.fields_segment import fielded
        from warp2.tags.dehydrated.ratio_segment import squeezed
        tried = [(4, fielded)] if self.format >= 4 else []
        tried.append((3, squeezed))
        best, at = raw, 2
        for number, make in tried:
            try:
                form = make(book, raw, int(entries))
            except Exception as trouble:  # noqa: BLE001 - said, and the next form, or form 2, is written
                from warp2.record.swallowed import noted
                noted(f"warp2/tags/dehydrated/whole_lane.py:written_form:{number}", trouble)
                continue
            if len(form) < len(best):
                best, at = form, number
        return best, at

    def from_live(self, path: Path, book: Book) -> dict | None:
        """Intention (BUILD_LOG 2402): THE SEGMENT ALREADY WRITTEN SMALL, LINE BY LINE, WHILE IT WAS OPEN. The lane
        writes each line into the open segment's small form as it goes in (live_small.py) and sets that form aside
        under the name the segment closed as. When one is there for this segment and says it covered it from its
        very first line, its page is read into the book and its bytes are set beside the segment's lines, line by
        line. Every line the same: those bytes ARE this segment's small form, so they are written as they are and
        the segment is not written small all over again - which is the work this step has been failing to finish
        (seen 2026-11-27/28: nothing written small for 39 hours, and the reading is 0.03 ms a line). Any line that
        differs, or a page that does not follow the pages before it: what the page added is dropped and None is
        given back, and the segment is written the ordinary way."""
        from warp2.tags.dehydrated.live_small import LiveSmall
        held = LiveSmall(self.tags).for_segment(path.name)
        if not held:
            return None
        # Intention: where the book stands before its page is read, so what the page added can be dropped again
        # if the bytes turn out not to hold this segment - reading a page advances the mark, so `forget_new` alone
        # would drop nothing (BUILD_LOG 2402).
        mark = book.mark()
        try:
            book.read_page(Path(held["page_path"]))
        except Exception as trouble:  # noqa: BLE001 - a page that does not follow is not this segment's; the ordinary way
            from warp2.record.swallowed import noted
            noted("warp2/tags/dehydrated/whole_lane.py:from_live.read_page", trouble)
            book.forget_since(mark)
            return None
        raw = Path(held["bytes_path"]).read_bytes()
        reader = SegmentReader(book, raw, int(held["lines"]), str(held.get("first_prev") or ""), self.format)
        was, digest, lines = 0, hashlib.sha256(), 0
        try:
            with open(path, "rb") as plain:
                for line, back in zip(plain, reader.lines()):
                    if line != back:
                        raise ValueError(f"line {lines} is not the line the live form holds")
                    was, lines = was + len(line), lines + 1
                    digest.update(line)
                if lines != int(held["lines"]) or plain.readline():
                    raise ValueError(f"the live form holds {held['lines']} lines of a segment of more")
        except Exception as trouble:  # noqa: BLE001 - said, and the segment is written the ordinary way
            from warp2.record.swallowed import noted
            noted("warp2/tags/dehydrated/whole_lane.py:from_live.lines", trouble)
            book.forget_since(mark)
            return None
        number = path.stem.split("-")[-1]
        raw, form = self.written_form(book, raw, lines)
        atomic_write_bytes(self.home / f"entries-{number}.bin", raw)
        page_bytes = book.write_page(self.home / f"book-{number}.json", since=mark)
        self.say(f"{path.name}: taken from the form written while it was open - {lines} lines, "
                 f"{was / 2**20:.1f} MB -> {(len(raw) + page_bytes) / 2**20:.2f} MB, every line the same")
        return {"same": True, "kept": {"format": form, "entries": lines, "was": was, "bytes": len(raw),
                                       "page_bytes": page_bytes, "page": f"book-{number}.json",
                                       "small": f"entries-{number}.bin", "from_live": True,
                                       "first_prev": str(held.get("first_prev") or ""),
                                       "sha256_of_original": digest.hexdigest()}}

    def one(self, path: Path, book: Book) -> dict:
        """Intention: one segment written small and read back; kept only when every line is the same. (BUILD_LOG
        2402) The form written while the segment was open is taken when there is one that holds."""
        already = self.from_live(path, book)
        if already is not None:
            return already
        if self._tagger is None or self._tagger.book is not book:
            from warp2.tags.dehydrated.design_search import chosen_design
            from warp2.tags.dehydrated.web_tagger import WebTagger
            design = chosen_design(self.tags)
            self._tagger = WebTagger(book, settled=int(design["settled"] if "settled" in design else 50),
                                     near=bool(design["near"] if "near" in design else True))
        writer, digest, was, first_prev = SegmentWriter(book, self.format, self._tagger), hashlib.sha256(), 0, ""
        with open(path, "rb") as lines:
            for line in lines:
                if not was:
                    first_prev = self._prev(line)
                writer.add(line)
                digest.update(line)
                was += len(line)
        raw = bytes(writer.raw)
        at = self._first_difference(path, SegmentReader(book, raw, writer.entries, first_prev, self.format))
        if at is not None:
            book.forget_new()
            return {"same": False, "line": at}
        number = path.stem.split("-")[-1]
        raw, form = self.written_form(book, raw, writer.entries)
        atomic_write_bytes(self.home / f"entries-{number}.bin", raw)
        page_bytes = book.write_page(self.home / f"book-{number}.json")
        return {"same": True, "kept": {"format": form, "entries": writer.entries, "was": was, "bytes": len(raw),
                                       "page_bytes": page_bytes,
                                       "page": f"book-{number}.json", "small": f"entries-{number}.bin",
                                       "first_prev": first_prev, "sha256_of_original": digest.hexdigest()}}

    @staticmethod
    def _prev(line: bytes) -> str:
        """Intention: the hash a segment's first line followed; nothing when the line is not an entry."""
        try:
            return str(json.loads(line).get("prev") or "")
        except (ValueError, AttributeError):  # fault: ok a first line that is not an entry has no hash before it; the line itself is kept whole
            return ""

    @staticmethod
    def _first_difference(path: Path, reader: SegmentReader):
        """Intention: the number of the first line that does not read back the same, or None when all do."""
        with open(path, "rb") as lines:
            back = reader.lines()
            for at, line in enumerate(lines):
                if next(back, None) != line:
                    return at
            return None if next(back, None) is None else reader.entries

    def read(self, name: str):
        """Intention: a done segment's lines, read from the small form alone."""
        done = self.record()
        book = self.book({key: done[key] for key in sorted(done) if key <= name})
        kept = done[name]
        return SegmentReader(book, segment_bytes(self.home, kept["small"]), kept["entries"], kept["first_prev"],
                             kept.get("format", 1)).lines()

    def dehydrated_entries(self, name: str):
        """Intention: a done segment's entries in their dehydrated web-tag and tag-tree form, from the small form alone."""
        done = self.record()
        book = Book(reading=True)
        for key in sorted(done):
            if key <= name:
                book.read_page(self.home / done[key]["page"])
        kept = done[name]
        return SegmentReader(book, segment_bytes(self.home, kept["small"]), kept["entries"], kept["first_prev"],
                             kept.get("format", 1)).dehydrated()

    def total(self, done: dict, stopped: str = "") -> dict:
        """Intention: what the done segments come to, said and handed back."""
        was = sum(kept["was"] for kept in done.values())
        now = sum(kept["bytes"] + kept["page_bytes"] for kept in done.values())
        left = sum(path.name not in done for path in self.segments())
        self.say(f"TOTAL: {len(done)} segment(s) done, {left} left; {sum(k['entries'] for k in done.values())} entries; "
                 f"{was / 2**30:.2f} GB -> {now / 2**30:.3f} GB" + (f" ({100 * now / was:.1f}%)" if was else ""))
        return {"done": len(done), "left": left, "was": was, "now": now, "stopped": stopped}


def main(argv: list) -> int:
    """Intention: `python -m warp2.tags.dehydrated.whole_lane <state folder> [seconds] [format]` - run, saying progress
    as it goes."""
    state = Path(argv[1]) if len(argv) > 1 else Path.cwd() / "state"
    seconds = float(argv[2]) if len(argv) > 2 else 0.0
    form = int(argv[3]) if len(argv) > 3 else 2
    said = WholeLane(state / "store" / "tags", say=lambda text: print(text, flush=True), form=form).run(seconds)
    return 1 if said["stopped"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
