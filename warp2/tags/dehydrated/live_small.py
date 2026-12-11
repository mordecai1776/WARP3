# WARP3/warp2/tags/dehydrated/live_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/live_small.py
#  Used by   : warp2/tags/lane.py (TagLane.append - each line of the KG's live segment handed on as it is written);
#              by hand: python -m warp2.tags.dehydrated.live_small <state>   (what it holds now); tests.
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane - the record and the book as the warp keeps them),
#              segment_writer.py (SegmentWriter - a line at a time, resumable), segment_reader.py (SegmentReader -
#              read back), design_search.py (chosen_design), web_tagger.py (WebTagger), warp2/record/kept_file.py,
#              warp2/util.py (atomic_write_bytes); (stdlib) sys, time, pathlib.
#  Description:
#    THE KG'S LIVE SEGMENT WRITTEN SMALL AS EACH LINE GOES IN. The closed segments are written small by the
#    upkeep; the live segment (tags.jsonl) was written plain and only taken in once it closed, so for as long as a
#    segment was open its facts were in the KG in no dehydrated form at all. Here each line, as the lane writes
#    it, is also written to the live segment's small bytes (state/store/tags/dehydrated/web_tagged/live/).
#      * The bytes and the book's new page are put on disk every `EVERY` lines and whenever the lane is asked to
#        sync, so a stop loses no more than the lines since the last one - and what it holds is said in at.json
#        (how many lines, the hash the first line followed, the order number and time the next line steps from),
#        so a restart goes on from there instead of writing the segment again from its first line.
#      * `from_line` says how many lines of the segment came before the ones it holds: a form that began while a
#        segment was already open covers it from there, and `covers_whole_segment` is what a reader must ask
#        before it may keep this form as the segment's own.
#      * It is a second form beside the plain line, not instead of it: the lane's own reading, its chain and its
#        tail are untouched. When the segment closes, the plain file is taken in by the upkeep as before and this
#        starts again at nothing (`closed`).
#      * `holds` says what it has, and `reads_back` sets its bytes beside the plain lines, line by line - the
#        proof, which the warp can take whenever it likes.
#    Measured on the real live segment before this was built (bench/live_lane_shadow.py, command live_shadow_1):
#    20,000 lines, 13,326,244 bytes plain -> 273,490 + 5,984 page = 0.021 of plain; 0.54 ms a line to write,
#    0.03 ms a line to read back; every line the same.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able to
#    go into it unless it is dehydrated". 21:59: "Then build it". BUILD_LOG 2399.
# ============================================================================
"""Each line of the KG's live segment written small as it goes in, carried across restarts, provable line by line."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.util import atomic_write_bytes, replace

FOLDER = ("dehydrated", "web_tagged", "live")
BYTES, PAGE, AT = "entries.bin", "book.json", "at.json"
# Intention (BUILD_LOG 2402): where a closed segment's form is set aside under the name it closed as, so the next
# segment's writing does not write over it and the upkeep can keep it instead of writing that segment again.
CLOSED = "closed"
BESIDE = (".signatures", ".web_tags")   # fault: ok the two files the book writes beside a page (book.py)
# Intention: how many lines may be held in memory before the bytes and the page are put on disk. It is what a stop
# may cost, not a limit on anything: the lane also puts them down whenever it syncs (`add(line, sync=True)`).
EVERY = 1024   # fault: ok what a stop may cost, in lines - the lane's own sync puts them down sooner


def home_of(tags_folder) -> Path:
    """Intention: where the live segment's small form is kept, beside the closed segments' own."""
    return Path(tags_folder).joinpath(*FOLDER)


class LiveSmall:
    """Intention: the live segment's small bytes, grown a line at a time. Opened once by the process that writes
    the lane; the book and the tagger are read the first time a line comes, not before."""

    def __init__(self, tags_folder, every: int = EVERY) -> None:
        """Intention: where the lane is; nothing is read or written until the first line arrives."""
        self.tags = Path(tags_folder)
        self.home = home_of(self.tags)
        self.every = int(every)
        self.writer = None
        self.book = None
        self.since_kept = 0
        self.first_prev = ""
        # Intention (BUILD_LOG 2401): how many lines of the live file came BEFORE the first line this form holds.
        # A form that began while a segment was already open covers the segment from there, not from its first
        # line - seen on the live lane at 23:04: the form held 21 lines of a segment of about 66,000, and its own
        # proof compared its first line against the file's first line and said they differ.
        self.from_line = 0
        # Intention (BUILD_LOG 2399): where the book stood when this segment's writing began. Every page this
        # writes covers everything added since that mark - the page is ONE FILE written over, so a page that held
        # only what came since the page before would lose what the earlier ones held.
        self.mark = None
        # Intention (BUILD_LOG 2651): which pages the book was read from - the folder, and how many of its closed
        # segments' pages - so the lane's reader can tell whether this book covers what it would read (`lends`).
        self.read_from = None
        self.pages = 0
        # Intention (BUILD_LOG 2814): THE FORM FOLLOWS THE CLOSED PAGES AS THEY MOVE. `standing` is which closed
        # segments had their pages, and which closed segments there were (stems), when the book was last brought
        # up to date; `base` is where the book stood at those pages; `carried` is each segment this process closed
        # whose form is in the book above `base` and whose page the upkeep has not put down yet:
        # (stem, mark at its start, mark at its end).
        self.standing = None
        self.base = None
        self.carried = []
        self.design = {}

    def lends(self, home, pages: int):
        """The book this writer holds, to a reader of the same pages; None when it does not cover them.

        Intention (BUILD_LOG 2651; Andrew 2026-11-09 17:45: "get the ram use down to reasonable levels"): ONE BOOK
        IN A PROCESS, NOT TWO. Measured on the live warp 2026-12-04 20:45 (state/control/memory.card.json): the
        runner held the whole book twice - 1,593,617 web tags under this writer and 1,589,019 under the lane's
        reader, the same pages read in twice - and so did the web side. The writer's book is the reader's book
        with the open segment's page on top: the same numbers stand for the same things, and the book only grows.
        So a reader of the same folder, at the same count of closed pages, is lent this one and keeps none.
        """
        if self.book is None or self.read_from is None or int(pages) != self.pages:
            return None
        return self.book if Path(home) == self.read_from else None

    def _open(self) -> None:
        """Intention: the book as the warp keeps it, and the writer carried on from what is already held."""
        from warp2.tags.dehydrated.design_search import chosen_design
        from warp2.tags.dehydrated.segment_writer import SegmentWriter
        from warp2.tags.dehydrated.web_tagger import WebTagger
        from warp2.tags.dehydrated.whole_lane import WholeLane
        lane = WholeLane(self.tags, say=lambda text: None, form=2)
        record = lane.record()
        self.book = lane.book(record)
        self.read_from, self.pages = Path(lane.home), len(record)
        design = chosen_design(self.tags)
        self.design = design
        tagger = WebTagger(self.book, settled=int(design.get("settled", 50)), near=bool(design.get("near", True)))
        self.standing = (frozenset(Path(name).stem for name in record),
                         frozenset(path.stem for path in lane.segments()))
        self.base, self.carried = self.book.mark(), []
        if self.standing[1] - self.standing[0]:
            # Intention (BUILD_LOG 2814): A CLOSED SEGMENT IS STILL WAITING FOR ITS PAGE. A form begun now would
            # take its mark before that page and stop following the moment the upkeep puts it down - seen on the
            # live warp 2026-12-08: the runner's form marked 1,800,272 signatures, page 0202 was put down beside
            # it, and every later reader set its page aside (17 times that day). It waits, writing nothing, until
            # the page is down (`_caught_up`); what is on disk is another writer's and is left alone.
            self.writer, self.mark = None, None
            return
        held = self.holds()
        if "closed" in held:
            held = {}   # Intention: what is there is of a segment that has closed; this one starts from nothing
        if held and "from_line" not in held:
            # Intention (BUILD_LOG 2401): a record written before `from_line` was kept cannot say which line of the
            # segment its bytes begin at, so it cannot be proved against the file or offered as the segment's own.
            # This form starts again from the line being added now; the lines in that record stay where they are.
            held = {}
        raw = (self.home / BYTES).read_bytes() if held and (self.home / BYTES).is_file() else b""
        if held and raw:
            # Intention (BUILD_LOG 2406): THE MARK IS TAKEN BEFORE THE PAGE THIS FORM WILL WRITE OVER IS READ.
            # The page is one file written again and again, and it must carry everything added since the CLOSED
            # segments' pages. A mark taken after reading the old page starts the next page past what that page
            # held, so those signatures are in no page at all and the page stops following the ones before it.
            # Measured on the live lane 2026-11-29: the page said signatures_from 1,467,920 where the closed pages
            # ended at 1,467,906 - 14 lost over two resumes, and the form could no longer be read back.
            self.mark = self.book.mark()
            try:
                self.book.read_page(self.home / PAGE)
            except Exception as trouble:  # noqa: BLE001 - a page that does not follow is set aside; this form starts again
                from warp2.record.swallowed import noted
                noted("warp2/tags/dehydrated/live_small.py:_open.read_page", trouble)
                self.book.forget_since(self.mark)
                self._set_aside()
                held, raw = {}, b""
        if held and raw:
            self.first_prev = str(held.get("first_prev") or "")
            self.from_line = int(held.get("from_line") or 0)
            self.writer = SegmentWriter(self.book, 2, tagger,
                                        resume={"raw": raw, "entries": int(held.get("lines") or 0),
                                                "seq": int(held.get("seq") or 0), "time": int(held.get("time") or 0)})
        else:
            self.writer = SegmentWriter(self.book, 2, tagger)
            # Intention (BUILD_LOG 2401): the lines the open segment already holds are not this form's - the line
            # being added now is its first. Counted once, when the form opens, from the file as it stands.
            self.from_line = max(0, self._lines_in(self.tags / "tags.jsonl") - 1)
            self.mark = self.book.mark()

    def _set_aside(self) -> None:
        """Intention (BUILD_LOG 2406): a form that cannot be read back is MOVED, never thrown away - into
        live/not_followed/<stamp>/ with everything it held, so what went wrong can still be looked at. The segment's
        own plain lines are untouched in tags.jsonl, so nothing of the record is lost by starting again."""
        import shutil
        import time as clock
        aside = self.home / "not_followed" / clock.strftime("%Y-%m-%d_%H%M%S")
        aside.mkdir(parents=True, exist_ok=True)
        for name in (AT, BYTES, PAGE, Path(PAGE).with_suffix(".signatures").name,
                     Path(PAGE).with_suffix(".web_tags").name):
            here = self.home / name
            if here.is_file():
                shutil.move(str(here), str(aside / name))

    @staticmethod
    def _lines_in(path) -> int:
        """Intention: how many lines the live file holds now; nought when it is not there."""
        try:
            with open(path, "rb") as handle:
                return sum(1 for _line in handle)
        except OSError:  # fault: ok a live file that cannot be read now counts as none; the form starts from here
            return 0

    def holds(self) -> dict:
        """Intention: what is held now - {} when nothing is. `from_line` says how many lines of the live file came
        before the ones held, so a reader can tell whether this form covers the whole segment (from_line 0)."""
        return read_kept(self.home / AT, dict) or {}

    def covers_whole_segment(self) -> bool:
        """Intention (BUILD_LOG 2401): whether what is held is the whole open segment, from its very first line -
        which is what a reader needs before it may keep this form as the segment's own."""
        held = self.holds()
        return bool(held) and "closed" not in held and int(held.get("from_line", -1)) == 0

    def add(self, line: bytes, sync: bool = False) -> None:
        """Intention: one line of the live segment written small as it goes in; the bytes and the page go down
        every `every` lines, and whenever the lane says to sync."""
        if self.writer is None and self.book is None:
            self._open()
        if self.writer is None:
            # Intention (BUILD_LOG 2814): waiting for a closed segment's page; looked at again every `every` lines.
            self.since_kept += 1
            if self.since_kept >= self.every:
                self.since_kept = 0
                self._follow()
            return
        if not self.writer.entries and not self.first_prev:
            from warp2.tags.dehydrated.whole_lane import WholeLane
            self.first_prev = WholeLane._prev(bytes(line))
        self.writer.add(bytes(line))
        self.since_kept += 1
        if sync or self.since_kept >= self.every:
            self.keep()

    def keep(self) -> dict:
        """Intention: the bytes, the book's new page and what is held, all on disk; what is held."""
        if self.writer is None or not self.writer.entries:
            return self.holds()
        if self._follow():
            return self.holds()   # Intention (BUILD_LOG 2814): what it held no longer followed; it is not written
        self.home.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.home / BYTES, bytes(self.writer.raw))
        page_bytes = self.book.write_page(self.home / PAGE, since=self.mark)
        held = {"lines": self.writer.entries, "from_line": int(self.from_line), "first_prev": self.first_prev,
                "bytes": len(self.writer.raw), "page_bytes": int(page_bytes),
                "at": time.strftime("%Y-%m-%d %H:%M:%S"), **self.writer.where()}
        write_kept(self.home / AT, held, indent=1)
        self.since_kept = 0
        return held

    def closed(self, name: str = "") -> None:
        """Intention: the live segment has closed - what is held is set aside and the next segment starts from
        nothing. (BUILD_LOG 2402) When the name it closed as is known, the bytes and the page are MOVED into
        closed/<name>/ under that name, where the next segment's writing cannot write over them and the upkeep can
        find them (`for_segment`). Nothing is removed."""
        # Intention (BUILD_LOG 2416): THE FORM GOES DOWN HERE, at the close, before it is set aside - so what is
        # set aside covers every line of the segment that just closed, which is what the upkeep needs to take it
        # (whole_lane.from_live checks line for line). Before, this was paid for on every sync of the lane, which
        # cost the lane a disk sync of its own for each one: warp2/store/tests/test_kg_batch_write.py measured 5
        # syncs where a batch is meant to cost 3, and the KG's writes go through OneDrive, where a sync is dear.
        # Between closes the form still goes down every `every` lines, so a process that dies loses at most that
        # many lines OF THE FORM - never of the record, whose lines are the lane's own file.
        stem = Path(str(name)).stem if name else ""
        if self.book is not None and self.writer is None:
            # Intention (BUILD_LOG 2814): a form that is waiting holds nothing; what is on disk is another writer's.
            if self.standing is not None and stem:
                self.standing = (self.standing[0], self.standing[1] | {stem})
            return
        if self.writer is not None and self.standing is not None and stem:
            self.standing = (self.standing[0], self.standing[1] | {stem})   # Intention: this close is its own
        if self.writer is not None and self._follow():
            # Intention (BUILD_LOG 2814): this form had stopped following - another process closed its segment, or
            # a page that is not its own was put down. It sets nothing aside (what is on disk is another writer's).
            if self.writer is not None:
                # Intention: the line that follows this close is already in the file and is added next, so the
                # new form `_follow` began starts one line before the count it took.
                self.from_line = max(0, self.from_line - 1)
            return
        self.keep()
        held = self.holds()
        if held and name:
            folder = self.home / CLOSED / Path(str(name)).stem
            folder.mkdir(parents=True, exist_ok=True)
            for each in (BYTES, PAGE, *(PAGE.replace(".json", end) for end in BESIDE)):
                here = self.home / each
                if here.is_file():
                    replace(here, folder / each)
            write_kept(folder / AT, held, indent=1)
        if held:
            write_kept(self.home / AT, {"closed": held, "as": str(name or "")}, indent=1)
        if self.writer is not None and self.standing is not None and stem:
            # Intention (BUILD_LOG 2814): THE BOOK IS KEPT AND THE NEXT SEGMENT'S FORM BEGINS ON TOP OF IT. A form
            # that covered the segment from its first line is carried: the upkeep takes it as that segment's page
            # (whole_lane.from_live), the very page already in this book, so the next form follows it. One that did
            # not is dropped from the book; the upkeep writes that segment the ordinary way, and the next form waits
            # for that page.
            if held and int(held.get("from_line", -1)) == 0:
                self.carried.append((stem, list(self.mark), self.book.mark()))
            else:
                self.book.forget_since(self.mark)
            self.writer, self.mark = None, None
            if not self._waiting():
                self._start(0)
            return
        self._reset()

    def _reset(self) -> None:
        """Intention: nothing held in memory; the next line opens the book again."""
        self.writer, self.book, self.since_kept, self.first_prev, self.mark = None, None, 0, "", None
        self.read_from, self.pages = None, 0
        self.from_line = 0
        self.standing, self.base, self.carried = None, None, []

    def _start(self, from_line: int) -> None:
        """Intention (BUILD_LOG 2814): a new form on the book as it stands, its first line the next to come."""
        from warp2.tags.dehydrated.segment_writer import SegmentWriter
        from warp2.tags.dehydrated.web_tagger import WebTagger
        design = self.design
        tagger = WebTagger(self.book, settled=int(design.get("settled", 50)), near=bool(design.get("near", True)))
        self.writer = SegmentWriter(self.book, 2, tagger)
        self.from_line, self.mark, self.first_prev, self.since_kept = int(from_line), self.book.mark(), "", 0

    def _drop_form(self) -> None:
        """Intention (BUILD_LOG 2814): the form being written is dropped from the book; nothing on disk changes."""
        if self.mark is not None:
            self.book.forget_since(self.mark)
        self.writer, self.mark, self.first_prev, self.since_kept = None, None, "", 0

    def _waiting(self) -> bool:
        """Intention (BUILD_LOG 2814): a closed segment's page is not down and its form is not in this book."""
        done, closed = self.standing
        return bool(closed - done - {stem for stem, _start, _end in self.carried})

    def _moved(self, allow: str = ""):
        """Intention (BUILD_LOG 2814): (record, closed stems) when the closed pages or the closed segments are not
        what they were when the book was last brought up to date - None when they are. `allow` is the stem of the
        segment this process itself is closing, which is no move. One small file and one small folder read; asked
        every `every` lines, never per line."""
        from warp2.tags.dehydrated.whole_lane import WholeLane
        if self.standing is None:
            return None
        lane = WholeLane(self.tags, say=lambda text: None, form=2)
        record = lane.record()
        closed = frozenset(path.stem for path in lane.segments())
        done, was_closed = self.standing
        if frozenset(Path(name).stem for name in record) == done and closed - was_closed <= ({allow} - {""}):
            return None
        return record, closed

    def _follow(self) -> bool:
        """Intention (BUILD_LOG 2814): the book brought up to the closed pages as they stand now, WITHOUT READING
        IT AGAIN; True when the form being written was dropped. A segment closed by another process ends this
        form (its lines from here are the next segment's). A page put down that is a carried form of this
        process, the very page in this book, is taken as it is; any other page means the book above `base` is
        forgotten and the new pages are read on top. A new form then starts at the next line, unless a closed
        segment is still waiting for its page."""
        moved = self._moved()
        if moved is None:
            return False
        record, closed = moved
        dropped = False
        if self.writer is not None and closed - self.standing[1]:
            self._drop_form()
            dropped = True
        keys = {Path(name).stem: name for name in record}
        new = sorted(set(keys) - self.standing[0])
        taken = 0
        while taken < len(new) and taken < len(self.carried) and self.carried[taken][0] == new[taken] \
                and self._same_page(record[keys[new[taken]]], *self.carried[taken][1:]):
            taken += 1
        if taken < len(new):
            if self.writer is not None:
                self._drop_form()
                dropped = True
            self.book.forget_since(self.base)
            for stem in new:
                self.book.read_page(self.read_from / record[keys[stem]]["page"])
            self.base, self.carried = self.book.mark(), []
        else:
            self.carried = self.carried[taken:]
            self.base = self.carried[0][1] if self.carried else (self.mark or self.book.mark())
        self.standing, self.pages = (frozenset(keys), frozenset(closed)), len(record)
        if self.writer is None and not self._waiting():
            self._start(self._lines_in(self.tags / "tags.jsonl"))
        return dropped

    def _same_page(self, entry: dict, start: list, end: list) -> bool:
        """Intention (BUILD_LOG 2814): whether the page the upkeep put down for a segment is the form this
        process carried for it - taken from that form (from_live), beginning where it began and holding as much."""
        import json
        from warp2.corpus.convert.kg_book import page_bytes
        if not entry.get("from_live"):
            return False
        page = json.loads(page_bytes(self.read_from, Path(entry["page"]).name).decode("utf-8"))
        # Intention: a part kept as a number or as a list is read as how many it holds.
        def count(value):
            return value if isinstance(value, int) else len(value)
        return ([page["signatures_from"], page["forms_from"], page.get("web_tags_from"), page.get("pieces_from")]
                == list(start)
                and [count(page["signatures"]), count(page["forms"]), count(page.get("web_tags", 0)),
                     count(page.get("pieces", 0))] == [b - a for a, b in zip(start, end)])

    def for_segment(self, name: str) -> dict:
        """Intention (BUILD_LOG 2402): what was set aside for the segment that closed under this name - {} when
        there is none, and only when it says it covered that segment from its very first line. The paths of its
        bytes and its page come with it, so the upkeep can read them without knowing where they live."""
        folder = self.home / CLOSED / Path(str(name)).stem
        held = read_kept(folder / AT, dict) or {}
        if not held or int(held.get("from_line", -1)) != 0 or not (folder / BYTES).is_file():
            return {}
        return {**held, "bytes_path": folder / BYTES, "page_path": folder / PAGE}

    def reads_back(self, live_path) -> dict:
        """Intention: THE PROOF - the bytes read back through the reader and set beside the plain lines, line by
        line, FROM THE LINE THIS FORM BEGINS AT (`from_line`; BUILD_LOG 2401). {lines, from_line, same,
        first_difference} - and `same` is False with the line of the file that differs when one does."""
        from warp2.tags.dehydrated.segment_reader import SegmentReader
        held = self.holds()
        raw = (self.home / BYTES).read_bytes() if (self.home / BYTES).is_file() else b""
        if not held or not raw or "closed" in held:
            return {"lines": 0, "from_line": 0, "same": True, "first_difference": None}
        from_line = int(held.get("from_line") or 0)
        if self.book is None:
            self._open()
        reader = SegmentReader(self.book, raw, int(held["lines"]), str(held.get("first_prev") or ""), 2)
        with open(live_path, "rb") as handle:
            for _skipped in range(from_line):
                if not handle.readline():
                    break
            for at, (was, now) in enumerate(zip(handle, reader.lines())):
                if was != now:
                    return {"lines": int(held["lines"]), "from_line": from_line, "same": False,
                            "first_difference": from_line + at}
        return {"lines": int(held["lines"]), "from_line": from_line, "same": True, "first_difference": None}


def main(args: list) -> None:
    """Intention: started by hand - `<state>`; what is held now, and whether it reads back."""
    from warp2.store.store import store_home
    tags = store_home(Path(args[0])) / "tags"
    live = LiveSmall(tags)
    held = live.holds()
    print(f"held: {held}", flush=True)
    print(f"reads back: {live.reads_back(tags / 'tags.jsonl')}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
