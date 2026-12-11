# WARP3/projects/behemoth_eye/eye/held_small/upkeep.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/upkeep.py
#  Used by   : warp2/work/side/eye_book_small.py (KeepEyeBookSmallStep - one turn of it, in a child process),
#              eye/held_small/tests/test_the_book_keeps_itself_small.py.
#  Uses      : eye/held_small/book.py (TensorBook; kept_back - its let-go tensors), eye/held_small/kept_back.py (the
#              kept-back book, keep_page), eye/held_small/compact.py (_one_byte, _named, PAGE - a byte's pages
#              rewritten with no room, the pages nothing names found), eye/held_small/epochs.py
#              (ModelSeparationEpochs - tensors kept in their least form), projects/behemoth_eye/eye/turn_clock.py
#              (current - the turn's time), eye/held_small/compact.py (sweep - the book's own test of a page nothing
#              names, which is the only thing that takes a page away here), warp2/record/kept_file.py (read_kept,
#              write_kept - the measures);
#              (stdlib) time, pathlib.
#  Description:
#    THE TENSOR BOOK KEPT SMALL AS IT IS USED, NOT ONLY BY HAND. Measured 2026-11-23 on the Eye's book: its 4,210
#    pairs point at 7.20 GB of tensors, kept once each as 2.97 GB - but the pages were 7.97 GB, 5.00 GB of them room
#    left by saves (a save writes a pair's changed weights as new tensors and frees the old; room is used again only
#    by a tensor that fits in it). It was compacted by hand once (2026-11-21, compact.py) and nothing did it again. And
#    not one of its 318,528 tensors was in a smaller form: the keeping turn gave the books' epochs a second or two, and
#    one epoch of the Eye's book takes about ten (one 68 MB tensor of trained weights - which then kept at 18 MB).
#    One turn, inside the turn's time:
#      1. the pages nothing in the index names any more (left by the last compaction) moved, whole, beside the book
#         (pages_retired/) - never deleted, so the old versions they hold are kept (BUILD_LOG 2223);
#      2. then in turns, whichever has measurably given back more bytes a second goes next (one never measured is
#         tried first):
#         compact - the tag byte whose room is most of what it would copy (room given back for each byte of tensors
#         copied), only when the turn has the seconds it will take at the copying speed measured;
#         separate - one epoch, given what is left shrunk by how far epochs have run past the time they were given
#         (measured), so the turn ends on time. An upgrade moves a tensor and leaves room, which a later compaction
#         gives back;
#         take in retired pages - one of THIS book's retired pages read into its kept-back book and its raw file let
#         go (BUILD_LOG 2224);
#         give back retired pages - one of the KEPT-BACK BOOK'S OWN retired pages checked against the index and, only
#         where the index names nothing of it, put back beside that book so the book's own sweep judges it
#         (BUILD_LOG 2506). Nothing else in the machine would ever look at those again: taking in is for a book that
#         HAS a kept-back book, and the one that piles them up IS the kept-back book. Measured 2026-12-01: 99 pages,
#         27,454,962,955 bytes.
#    Every measure it goes by is kept beside the book (upkeep.json), so the next turn starts from what was seen.
#    BUILD_LOG 2866: whether a byte's compaction fits in the turn is judged by what a compaction costs whatever it
#    copies plus the copying speed, each measured on its own (Measures.compact_seconds).
#    BUILD_LOG 2234 (Andrew 2026-11-24 12:52: the warp's own compression, mining better forms, "an entire system"): every
#    kind of work gets its go each round, the turn's time shared among them; the epochs keep tensors by the warp's own
#    compression (form 7) and mine which form suits which kind of tensor (own_tries.py).
#    BUILD_LOG 2224 (Andrew 2026-11-23 22:09: "fix it and have it dehydrate it then compress it insted"): a tensor the
#    book lets go is kept back first (book.py _free, kept_back.py); the turn also runs the epochs on the kept-back
#    book, so what is kept back is kept compressed, and takes each retired page into the kept-back book whole (checked
#    byte for byte, then its raw file let go) - all chosen by the same measured worth.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before either it was built or used incorrectly"; 18:28: "then fix it").
# ============================================================================
"""One turn of keeping a tensor book small: old pages swept, room given back, tensors put in their least form."""
from __future__ import annotations

import time
from pathlib import Path

KEPT = "upkeep.json"
# Intention (2026-12-10, MakingSmaller.do): a byte's pages are written again only when the forms made would give back
# at least this share of what that byte's pages hold (what the rewrite costs to write).
REWRITE_MIN_GAIN_BYTES = 1
REWRITE_MIN_GAIN_SHARE = 0.05
# Intention: how many of the largest untried tensors one epoch looks at - the same as the keeping turn gives its
# epochs (warp2/work/side/keep_kg_small.py), so a cohort of same-shaped tensors can be tried together. How many are
# actually tried is set by the time: an epoch stops when its seconds are spent.
LOOKED_AT = 32
# Intention (BUILD_LOG 2866): a compaction that copies at least this many bytes measures the copying speed; one that
# copies less measures only what every compaction costs whatever it copies (opening, the index, the read-back). Mixed
# in one sum, the many near-empty bytes made the speed 33 KB a second (1.1 MB in 33 s), so no byte with real tensors
# was ever judged to fit in a turn and 55 GB of room stayed in the Eye's book while C: filled.
SPEED_FROM = 64 * 1024 * 1024


class Measures:
    """Intention: what earlier turns measured - bytes copied a second when compacting, bytes given back a second by
    compacting and by the epochs, and how far an epoch runs past the seconds it was given - kept beside the book;
    nothing known yet is said as None, never guessed."""

    def __init__(self, home) -> None:
        """Intention: read what is kept, or begin with nothing measured."""
        from warp2.record.kept_file import read_kept
        self.file = Path(home) / KEPT
        self.kept = read_kept(self.file, dict)
        if not isinstance(self.kept, dict):
            self.kept = {}
        self.kept.setdefault("copied", {"bytes": 0, "seconds": 0.0, "given_back": 0})
        self.kept["copied"].setdefault("given_back", 0)
        # Intention (BUILD_LOG 2866): what each compaction costs whatever it copies, and the copying speed, kept apart.
        self.kept["copied"].setdefault("goes", {"count": 0, "seconds": 0.0})
        self.kept["copied"].setdefault("large", {"bytes": 0, "seconds": 0.0})
        self.kept.setdefault("epochs", {"given": 0.0, "took": 0.0, "gained": 0})
        self.kept["epochs"].setdefault("gained", 0)
        # Intention (BUILD_LOG 2224): what each kind of work in a turn gave a second - bytes given back, made smaller
        # or taken in - by its name, so the turn can choose between them.
        self.kept.setdefault("worth", {})

    def worth(self, name: str):
        """Intention: the bytes a second this kind of work has given, so far; None before it was ever done."""
        done = self.kept["worth"].get(name)
        return done["gained"] / done["seconds"] if done and done["seconds"] > 0 else None

    def did(self, name: str, gained: int, seconds: float) -> None:
        """Intention: one piece of this kind of work folded into its worth."""
        done = self.kept["worth"].setdefault(name, {"gained": 0, "seconds": 0.0})
        done["gained"] += int(gained)
        done["seconds"] += float(seconds)

    def copy_rate(self):
        """Intention: bytes copied a second when compacting, from every byte compacted so far; None before any."""
        done = self.kept["copied"]
        return done["bytes"] / done["seconds"] if done["seconds"] > 0 and done["bytes"] > 0 else None

    def compact_seconds(self, size: int):
        """Intention (BUILD_LOG 2866): the seconds compacting a byte that copies `size` bytes will take - what a
        compaction costs whatever it copies, plus `size` at the copying speed measured on compactions that copied at
        least SPEED_FROM; None while what it needs is not yet measured (then the compaction is tried, and measured)."""
        goes, large = self.kept["copied"]["goes"], self.kept["copied"]["large"]
        if goes["count"] <= 0:
            return None
        each = goes["seconds"] / goes["count"]
        if size < SPEED_FROM:
            return each
        if large["bytes"] <= 0 or large["seconds"] <= 0:
            return None
        return each + size / (large["bytes"] / large["seconds"])

    def compact_worth(self):
        """Intention: bytes of room given back a second by compacting, so far; None before any."""
        done = self.kept["copied"]
        return done["given_back"] / done["seconds"] if done["seconds"] > 0 else None

    def epoch_worth(self):
        """Intention: bytes made smaller a second by the epochs, so far; None before any."""
        done = self.kept["epochs"]
        return done["gained"] / done["took"] if done["took"] > 0 else None

    def overrun(self) -> float:
        """Intention: how many times the seconds it was given an epoch takes, from every epoch so far; one before any."""
        done = self.kept["epochs"]
        return max(1.0, done["took"] / done["given"]) if done["given"] > 0 else 1.0

    def copied(self, size: int, given_back: int, seconds: float) -> None:
        """Intention: one byte's compaction folded in."""
        self.kept["copied"]["bytes"] += int(size)
        self.kept["copied"]["given_back"] += int(given_back)
        self.kept["copied"]["seconds"] += float(seconds)
        # Intention (BUILD_LOG 2866): a small copy tells what a compaction costs; a large one tells the speed.
        if int(size) >= SPEED_FROM:
            self.kept["copied"]["large"]["bytes"] += int(size)
            self.kept["copied"]["large"]["seconds"] += float(seconds)
        else:
            self.kept["copied"]["goes"]["count"] += 1
            self.kept["copied"]["goes"]["seconds"] += float(seconds)

    def ran(self, given: float, took: float, gained: int) -> None:
        """Intention: one epoch's seconds given and taken, and what it made smaller, folded in."""
        self.kept["epochs"]["given"] += float(given)
        self.kept["epochs"]["took"] += float(took)
        self.kept["epochs"]["gained"] += int(gained)

    def write(self) -> None:
        """Intention: the measures written whole."""
        from warp2.record.kept_file import write_kept
        write_kept(self.file, self.kept, indent=1, sort_keys=True)


def _left():
    """Intention: the seconds left of the turn this process is in; None with no turn (then every step runs once)."""
    from ..turn_clock import current
    clock = current()
    return clock.left() if clock is not None else None


def by_worth(book) -> list:
    """Intention: each tag byte with room, as (byte, its room, the tensor bytes compacting it copies), the byte that
    gives back most room for each byte it copies first."""
    from .compact import PAGE
    q = book.index.execute
    room = {}
    for page, size in q("SELECT page, SUM(bytes) FROM room GROUP BY page"):
        found = PAGE.match(str(page))
        if found:
            room[found.group(1)] = room.get(found.group(1), 0) + int(size)
    copied = {}
    for page, size in q("SELECT page, SUM(bytes) FROM tensor GROUP BY page"):
        found = PAGE.match(str(page))
        if found and found.group(1) in room:
            copied[found.group(1)] = copied.get(found.group(1), 0) + int(size)
    rows = [(byte, size, copied.get(byte, 0)) for byte, size in room.items() if size > 0]
    return sorted(rows, key=lambda row: (-(row[1] / max(1, row[2])), row[0]))


RETIRED = "pages_retired"


def keep_retired(book, say) -> list:
    """Intention (Andrew, 2026-11-23 22:03: "all should be saved so none are lost"; BUILD_LOG 2223): THE PAGES NOTHING
    NAMES ANY MORE ARE KEPT, NOT TAKEN AWAY. A page left by a compaction still holds the tensors that were let go from
    it (old versions of the pairs' weights) - they are moved, whole, beside the book (pages_retired/), never deleted.
    A page another process still holds open is left where it is and moved by a later turn, and said.
    (BUILD_LOG 2244, Andrew 2026-11-25 08:24: "what is holding on to useless data"): a page the compaction marked as
    held elsewhere in full (compact.LET_GO - its tensors on the new page, its room kept back, room_cover.py) is let go
    instead: keeping it too was the same bytes on disk twice. Gives the pages kept beside the book."""
    return _unnamed_pages(book, say)[0]


def _unnamed_pages(book, say) -> tuple:
    """Intention: every page nothing names any more - let go when it is held elsewhere in full, else moved beside the
    book; (kept beside, let go)."""
    from .compact import LET_GO, _named
    named, kept, gone = _named(book), [], []
    with book.one_at_a_time:
        book.index.execute(LET_GO)
        safe = {r[0] for r in book.index.execute("SELECT name FROM let_go_page")}
    folder = Path(book.home).parent / RETIRED
    for path in sorted(Path(book.home).glob("page-*.bin")):
        if path.name in named:
            continue
        handle = book.open_pages.pop(path.name, None)
        if handle is not None:
            handle.close()
        try:
            if path.name in safe:
                path.unlink()
                with book.one_at_a_time:
                    book.index.execute("DELETE FROM let_go_page WHERE name = ?", (path.name,))
                gone.append(path.name)
                continue
            folder.mkdir(parents=True, exist_ok=True)
            path.replace(folder / path.name)
            kept.append(path.name)
        except OSError as held:  # fault: ok a page another process still has open stays where it is for a later turn
            say(f"  {path.name} is still held open ({type(held).__name__}); a later turn takes it")
    return kept, gone


def pages_size(book) -> int:
    """Intention: the bytes the book's pages take on disk."""
    return sum(page.stat().st_size for page in Path(book.home).glob("page-*.bin"))


class Compacting:
    """Intention: the next byte to compact - the one worth most - and doing it, measured."""

    name = "compact"

    def __init__(self, book, measures: Measures, say) -> None:
        """Intention: the book, the measures, and where its lines are said."""
        self.book, self.measures, self.say = book, measures, say
        self.done = {"bytes_compacted": 0, "room_given_back": 0, "tensors_moved": 0}

    def next(self, left):
        """Intention: (byte, its room, what it copies) worth most that the turn has the seconds for, or None."""
        for byte, room, copies in by_worth(self.book):
            # Intention (BUILD_LOG 2866): judged by what a compaction costs plus the copying speed, each measured on
            # its own - not by one sum the near-empty bytes made 33 KB a second.
            seconds = self.measures.compact_seconds(copies)
            if left is None or seconds is None or seconds <= left:
                return byte, room, copies
        return None

    def do(self, task, left) -> None:
        """Intention: one byte compacted and measured."""
        from .compact import _one_byte
        byte, _room, copies = task
        began = time.monotonic()
        got = _one_byte(self.book, byte, self.say)
        took = time.monotonic() - began
        self.measures.copied(copies, int(got["room_given_back"]), took)
        self.measures.did(self.name, int(got["room_given_back"]), took)
        self.done["bytes_compacted"] += 1
        self.done["room_given_back"] += int(got["room_given_back"])
        self.done["tensors_moved"] += int(got["moved"])


class Separating:
    """Intention: one epoch of a book (the book itself, or its kept-back book), given what the turn has left shrunk by
    the measured overrun, measured."""

    def __init__(self, book, measures: Measures, name: str = "separate") -> None:
        """Intention: the book, the measures, and this work's name; whether anything is left is learned by trying."""
        self.book, self.measures, self.name = book, measures, str(name)
        self.done = {"epochs": 0, "upgraded": 0, "gain_bytes": 0, "left_to_try": None}
        self.spent = False

    def next(self, left):
        """Intention: something to do while the epochs are not spent."""
        return None if self.spent else True

    def do(self, task, left) -> None:
        """Intention: one epoch; when it tried nothing, or nothing is left, the epochs are spent for this turn."""
        from .epochs import ModelSeparationEpochs
        given = (left if left is not None else 1.0) / self.measures.overrun()
        began = time.monotonic()
        epoch = ModelSeparationEpochs(self.book, max_tensors=LOOKED_AT, time_budget_s=given).run_epoch()
        took = time.monotonic() - began
        gained = int(epoch.get("gain_bytes") or 0)
        self.measures.ran(given, took, gained)
        self.measures.did(self.name, gained, took)
        self.done["epochs"] += 1
        self.done["upgraded"] += int(epoch.get("upgraded") or 0)
        self.done["gain_bytes"] += gained
        self.done["left_to_try"] = epoch.get("left_to_try")
        # Intention (BUILD_LOG 2232): retain every name the turn's measured-time epochs produced; no identity is
        # dropped at a fixed count. Older epoch results may still report unnamed work, which stays explicit.
        named = list(epoch.get("upgraded_tensors") or [])
        if named or epoch.get("upgraded_tensors_not_named"):
            kept = self.done.setdefault("upgraded_tensors", [])
            kept.extend(named)
            self.done["upgraded_tensors_not_named"] = (int(self.done.get("upgraded_tensors_not_named", 0))
                                                       + int(epoch.get("upgraded_tensors_not_named") or 0))
        if left is None or not epoch.get("left_to_try") or not (epoch.get("upgraded") or epoch.get("inspected")):
            self.spent = True


class MakingSmaller:
    """Intention (Andrew, 2026-12-03 16:45: "IT NEEDS TO RUN IN A DEHYDRATED FOR"): THE BOOK'S WHOLE TENSORS PUT IN
    THEIR LANE FORM, A BYTE OF THE BOOK A GO, BY THE WARP ITSELF. The pass that does this for a whole book
    (smaller_pass.py) was only ever run by hand, so the book the Eye runs from stood uncompressed: measured that
    day, 550,103 of its 550,346 tensors were kept whole, and the pass run by hand took its tensors from 4.37 GB
    to under 3 GB. Every lesson writes new tensors whole; without this they stay whole until someone remembers.
    The byte holding most whole weight goes first. Each tensor's form is made and read back before it is used
    (WeightsMaker.make); a tensor whose trying would take more memory than the machine has now waits; the byte's
    pages are written again once with what was made (rewrite.py). Its gain is measured like every other work of
    the turn, so it gets the turn's time only while it gives back more bytes a second than the others."""

    name = "make smaller"

    def __init__(self, book, measures: Measures, say) -> None:
        """Intention: the book, the measures, where lines are said; which bytes hold whole weights is asked once."""
        self.book, self.measures, self.say = book, measures, say
        self.done = {"made_smaller": 0, "made_smaller_gain_bytes": 0, "made_smaller_waiting": 0}
        self.tried: set = set()
        self.wanted = None

    def _whole_weights(self) -> dict:
        """Intention: {byte: [(tag, page, place, bytes, dtype, shape)]} - every tensor kept whole whose values take
        two bytes or more, by the byte of the page it is on (what smaller_pass.WeightsMaker wants)."""
        import numpy as np
        from .compact import PAGE
        with self.book.one_at_a_time:
            rows = self.book.index.execute(
                "SELECT tag, page, place, bytes, dtype, shape FROM tensor WHERE form = 0").fetchall()
        by_byte: dict = {}
        for tag, page, place, size, dtype, shape in rows:
            found = PAGE.match(str(page))
            if found is None or np.dtype(str(dtype)).itemsize < 2:
                continue
            by_byte.setdefault(found.group(1), []).append(
                (bytes(tag), str(page), int(place), int(size), str(dtype),
                 tuple(int(n) for n in str(shape).split(",") if n)))
        return by_byte

    def next(self, left):
        """Intention: (byte, its whole weights) holding most bytes that this turn has not tried, or None."""
        if self.wanted is None:
            self.wanted = self._whole_weights()
        waiting = {byte: rows for byte, rows in self.wanted.items() if byte not in self.tried}
        if not waiting:
            return None
        byte = max(waiting, key=lambda one: sum(row[3] for row in waiting[one]))
        return byte, waiting[byte]

    def do(self, task, left) -> None:
        """Intention: one byte's whole weights made smaller while the go has time, the byte's pages written again
        once with them, and the bytes that came back measured."""
        import numpy as np
        from .epochs import room_now
        from .forms import trying_room
        from .rewrite import rewrite_byte
        from .smaller_pass import WeightsMaker
        byte, rows = task
        self.tried.add(byte)
        maker, made, began = WeightsMaker(), {}, time.monotonic()
        for tag, page, place, size, dtype, shape in sorted(rows, key=lambda row: -row[3]):
            if left is not None and time.monotonic() - began >= left:
                break
            if trying_room(size, np.dtype(dtype).itemsize) > room_now():
                self.done["made_smaller_waiting"] += 1
                continue
            with open(Path(self.book.home) / page, "rb") as kept_page:
                kept_page.seek(place)
                raw = kept_page.read(size)
            kept = maker.make(raw, dtype, shape)
            if kept is not None:
                made[tag] = (maker.number, (page, place, size), kept)
        gained = 0
        # Intention (Andrew, 2026-12-10: "This is why we build in safeguards ... fix it"): A BYTE'S PAGES ARE WRITTEN
        # AGAIN ONLY WHEN WHAT COMES BACK IS WORTH THE WRITE. rewrite_byte copies every tensor on the byte's pages
        # (often over a GB) and keeps the old pages back before letting them go, so a rewrite that gives back 0.1 MB
        # cost gigabytes written and kept back. Measured 2026-12-10 in journals/continuous.jsonl: gains of 0-12 MB per
        # rewrite, the whole 74 GB book written again in under an hour, book_kept_back growing with it, and the disk
        # filled. What the made forms would give back is known before writing (each made form beside the bytes it
        # replaces); below the worth, nothing is written and the byte waits for more to be made smaller.
        if made:
            expected = sum(max(0, int(where[2]) - len(kept)) for _, where, kept in made.values())
            with self.book.one_at_a_time:
                found = self.book.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor WHERE page LIKE ?",
                                                (f"page-{byte}%",)).fetchone()
            on_pages = int(found[0] or 0)
            worth = max(REWRITE_MIN_GAIN_BYTES, int(REWRITE_MIN_GAIN_SHARE * on_pages))
            if expected < worth:
                self.done["made_smaller_not_worth_rewrite"] = int(self.done.get("made_smaller_not_worth_rewrite", 0)) + 1
                made = {}
        if made:
            got = rewrite_byte(self.book, byte, made, self.say)
            gained = int(got["bytes_before"]) - int(got["bytes_after"])
            self.done["made_smaller"] += int(got["smaller"])
            self.done["made_smaller_gain_bytes"] += gained
            # Intention (BUILD_LOG 2591; Codex 768 via Muse 3041): THE FIRST TENSOR MADE SMALLER IS NAMED - its tag
            # (the blake2b of its kind, shape and values, so the tag IS the original content's hash), the form it is
            # kept in now and its bytes now - so a fresh process can read that very tensor back from the closed book
            # and tie the check to this unit. Only the first: every other one is named by the book's own index
            # (its form column), which this turn's said line is not needed to keep.
            if got["smaller"] and "made_smaller_first" not in self.done:
                self.done["made_smaller_first"] = self._first_named(made, maker.number)
        self.measures.did(self.name, gained, time.monotonic() - began)

    def _first_named(self, made: dict, number: int) -> dict | None:
        """Intention (BUILD_LOG 2591): the first tensor of `made` the book now keeps in the form it was made in, as
        {tag, form, bytes}; None when the rewrite kept none of them in it."""
        for tag in made:
            found = self.book.where(tag)
            if found is not None and int(found[6]) == int(number):
                return {"tag": bytes(tag).hex(), "form": int(found[6]), "bytes": int(found[3])}
        return None


class TakingInPages:
    """Intention (BUILD_LOG 2224): a page a compaction retired taken into the kept-back book whole and checked, then
    its file let go - so it is held dehydrated and compressed, not as a raw page. One page a time, the smallest
    first; a page another process still holds open waits for a later turn."""

    name = "take in retired pages"

    def __init__(self, book, measures: Measures, say) -> None:
        """Intention: the book (whose kept-back folder takes the pages), the measures, where lines are said."""
        self.book, self.measures, self.say = book, measures, say
        self.folder = Path(book.home).parent / RETIRED
        self.done = {"pages_taken_in": 0, "page_bytes_taken_in": 0}
        self.waiting: set = set()

    def next(self, left):
        """Intention: the smallest retired page not yet tried this turn, or None."""
        if not self.folder.is_dir():
            return None
        pages = [p for p in self.folder.glob("page-*.bin") if p.name not in self.waiting]
        return min(pages, key=lambda p: (p.stat().st_size, p.name)) if pages else None

    def do(self, task, left) -> None:
        """Intention: the page taken in and checked; its file let go only once its bytes read back the same."""
        began = time.monotonic()
        size = task.stat().st_size
        if self.book.kept_back().keep_page(task):
            try:
                task.unlink()
            except OSError as held:  # fault: ok a page still held open is kept as it is and tried by a later turn
                self.say(f"  {task.name} is held open ({type(held).__name__}); a later turn lets its file go")
                self.waiting.add(task.name)
                return
            self.done["pages_taken_in"] += 1
            self.done["page_bytes_taken_in"] += size
        else:
            self.waiting.add(task.name)
        self.measures.did(self.name, size, time.monotonic() - began)


def is_kept_back_book(book) -> bool:
    """Intention (BUILD_LOG 2506): whether THIS book is a book of kept-back tensors. Said by what is on disk and not
    by any name chosen here: a kept-back book is the `book` inside a folder that holds the kept-back index
    (kept_back.py - folder_of names the folder, KeptBack puts kept.sqlite3 in it). It matters because a page nothing
    names means two different things in the two kinds of book: in an ordinary book it still holds the OLD VERSIONS of
    weights, which are what the kept-back book is for and must never be lost; in the kept-back book itself it holds
    old versions of what was already kept back - the same bytes twice."""
    home = Path(book.home)
    return home.name == "book" and (home.parent / "kept.sqlite3").is_file()


class GivingBackRetired:
    """Intention (BUILD_LOG 2506): A KEPT-BACK BOOK'S OWN RETIRED PAGES, GIVEN BACK. TakingInPages takes an ordinary
    book's retired pages into its kept-back book and lets the raw file go - but it is only built for a book that HAS
    a kept-back book, and the book that piles them up IS the kept-back book, which has none of its own. Measured
    2026-12-01: 99 pages, 27,454,962,955 bytes, sitting retired with nothing in the machine that would ever look at
    them again; cleared by hand that night and 19.2 GB had already built up again hours later. Clearing it by hand
    every night is not an answer, so it is work the turn does.
    NO NEW WAY TO DELETE A PAGE IS WRITTEN HERE, and that is the point. Each page is checked against the index ONE
    AT A TIME and, only where the index names nothing of it, moved back beside the book so that the book's OWN SWEEP
    (compact.sweep) judges it - the same test, the same tool, already tested. A page the index does name is left
    exactly where it is and said. A page whose name is already taken beside the book is left too: moving it would
    write over a live page.
    One page a turn, the smallest first, measured like every other kind of work so the turn can weigh it."""

    name = "give back retired pages"

    def __init__(self, book, measures: Measures, say) -> None:
        """Intention: the kept-back book, the measures, where lines are said."""
        self.book, self.measures, self.say = book, measures, say
        self.folder = Path(book.home).parent / RETIRED
        self.done = {"pages_given_back": 0, "page_bytes_given_back": 0}
        self.waiting: set = set()

    def next(self, left):
        """Intention: the smallest retired page not yet tried this turn, or None - and NOTHING AT ALL unless this
        book really is a kept-back book, so an ordinary book's history can never come down this path."""
        if not is_kept_back_book(self.book) or not self.folder.is_dir():
            return None
        pages = [p for p in self.folder.glob("page-*.bin") if p.name not in self.waiting]
        return min(pages, key=lambda p: (p.stat().st_size, p.name)) if pages else None

    def do(self, task, left) -> None:
        """Intention: one page given back - checked against the index, then put where the book's own sweep can judge
        it. Counted only when the sweep really took it.
        EVERY GO IS MEASURED, NOT ONLY THE ONES THAT GAVE SOMETHING BACK (BUILD_LOG 2523). Measured 2026-12-02: the
        123 retired pages of the kept-back book sat untouched for a day and this work had NO measured worth at all -
        and with no worth recorded there was no way to tell, from any file I could read, whether a turn had tried it
        and found nothing or had never reached it. Run by hand against the same live book it gave back all 123 pages
        and 19,238,504,847 bytes in 51 seconds, so the work is sound and what was missing was the trace. A go that
        gained nothing still took time, which is exactly what a measure is for, so now every path records one."""
        from .compact import _named, sweep
        began, size = time.monotonic(), task.stat().st_size

        def nothing_gained(why: str) -> None:
            """Intention: the page left where it is, said, and the go still measured - so a turn that tried and
            gained nothing is on the record and cannot be mistaken for a turn that never tried."""
            self.say(f"  {task.name} {why}")
            self.waiting.add(task.name)
            self.measures.did(self.name, 0, time.monotonic() - began)

        if task.name in _named(self.book):
            nothing_gained("IS named by the index; it stays retired")
            return
        beside = Path(self.book.home) / task.name
        if beside.exists():
            nothing_gained("is already a page beside the book; it stays retired")
            return
        try:
            task.replace(beside)
        except OSError as held:  # fault: ok a page another process holds open stays retired for a later turn
            nothing_gained(f"could not be moved ({type(held).__name__}); a later turn gives it back")
            return
        if task.name in sweep(self.book, self.say):
            self.done["pages_given_back"] += 1
            self.done["page_bytes_given_back"] += size
            self.measures.did(self.name, size, time.monotonic() - began)
            return
        # Intention: the sweep left it (something holds it open). It is beside the book now and the index names
        # nothing of it, so the next sweep takes it; nothing is lost either way.
        nothing_gained("is beside the book and unnamed; the next sweep takes it")


def _round(options: list, left) -> list:
    """Intention (Andrew, 2026-11-24 12:52: "It should be an entire system ... get it in there and running"; BUILD_LOG
    2234): one round of the turn - every kind of work that has something to do gets its go, the ones never measured
    first, then the most bytes a second. Before, the work that gave most a second took every go, so the epochs (and
    so the warp's own compression) were given about 13 minutes in all while room was given back."""
    ready = [(work, task) for work in options if (task := work.next(left)) is not None]
    unmeasured = [pair for pair in ready if pair[0].measures.worth(pair[0].name) is None]
    measured = sorted((pair for pair in ready if pair not in unmeasured),
                      key=lambda pair: -pair[0].measures.worth(pair[0].name))
    return unmeasured + measured


_STEERING = {"thread": None}


def _steer_footprint(book, say) -> None:
    """Intention (Andrew, 2026-12-10: "The warp should have a 200 gb limit it trys to stay at"): the Eye's own book's
    turn checks the warp's whole disk footprint (warp2/room/footprint.py) at most once an hour and, over the limit,
    steers it back without losing anything - on a thread of its own, so the turn never waits for it."""
    import threading
    home = Path(book.home).resolve()
    if home.parts[-4:] != ("models", "eye", "pairs_small", "book"):
        return
    state = home.parents[3]
    running = _STEERING["thread"]
    if running is not None and running.is_alive():
        return
    try:
        from warp2.room.footprint import Footprint, due
    except Exception:  # fault: ok - a warp without the footprint keeper runs as before
        return
    if not due(state):
        return
    thread = threading.Thread(target=lambda: Footprint(state.parent, state).steer(say), name="footprint", daemon=True)
    _STEERING["thread"] = thread
    thread.start()


def one_turn(book, say=lambda line: None) -> dict:
    """Intention: the old pages moved out of the book (kept, never deleted), then - while the turn has time -
    compacting, the book's epochs, the kept-back book's epochs, and taking retired pages into the kept-back book, in
    turns, whichever has given back more bytes a second going next; with no turn, each once. Sizes said."""
    measures = Measures(book.home)
    _steer_footprint(book, say)
    before = {"pages": pages_size(book), "room": book.room()}
    swept, let_go = ([], []) if (_left() is not None and _left() <= 0.0) else _unnamed_pages(book, say)
    compacting, separating = Compacting(book, measures, say), Separating(book, measures)
    kept_back = Separating(book.kept_back().book, measures, "separate kept back") if book.keep_back else None
    taking = TakingInPages(book, measures, say) if book.keep_back else None
    # Intention (2506): and the kept-back book's OWN retired pages given back - nothing else in the machine would
    # ever look at them again (TakingInPages is for a book that HAS a kept-back book; this is for the one that is).
    giving = GivingBackRetired(book.kept_back().book, measures, say) if book.keep_back else None
    # Intention (2026-12-03): and the book's whole weights put in their lane form (MakingSmaller) - the pass that
    # was only ever run by hand, now one of the turn's own works.
    making = MakingSmaller(book, measures, say)
    options = [work for work in (compacting, making, separating, kept_back, taking, giving) if work is not None]
    once = _left() is None
    while True:
        left = _left()
        if left is not None and left <= 0.0:
            break
        goes = _round(options, left)
        if not goes:
            break
        for at, (work, task) in enumerate(goes):
            left = _left()
            if left is not None and left <= 0.0:
                break
            # Intention: what is left of the turn shared among the goes still to come this round, so one go never
            # takes the rest of the turn from the others.
            work.do(task, None if left is None else left / (len(goes) - at))
        if once:
            break
    measures.write()
    after = {"pages": pages_size(book), "room": book.room()}
    with book.one_at_a_time:
        tensors = int(book.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor").fetchone()[0])
    said = {"pages_before": before["pages"], "pages_after": after["pages"], "room_before": before["room"],
            "room_after": after["room"], "tensor_bytes": tensors, "pages_retired": len(swept),
            "pages_let_go": len(let_go), **compacting.done,
            **separating.done, **making.done}
    if kept_back is not None:
        said.update({"kept_back_" + key: value for key, value in kept_back.done.items()})
        said.update(taking.done)
        said.update(giving.done)
        said["kept_back_book_bytes"] = kept_back.book.size()
    return said
