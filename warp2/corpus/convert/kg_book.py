# WARP3/warp2/corpus/convert/kg_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/convert/kg_book.py
#  Used by   : warp2/tags/dehydrated/book.py (a page read from the corpus when
#              its file is not there); warp2/work/side/keep_kg_small.py (the
#              turn keeps what is waiting, then frees what the corpus holds);
#              bench/pages_in_one_corpus_bench.py;
#              warp2/corpus/tests/.
#  Uses      : warp2/corpus/parts.py (Parts, TEXT - a thing kept as a part and
#              read back exactly); warp2/equation_book/kept_files.py (what a
#              page holds now, unfolded if it is kept by function);
#              warp2/record/kept_file.py (read_kept - the record's done.json,
#              which says which pages are finished);
#              (stdlib) time, threading, pathlib.
#  Description:
#    THE RECORD'S BOOK PAGES IN A CORPUS OF THEIR OWN. The KG's segments live
#    in the corpus of tags (convert/kg.py) and their own files are freed; the
#    BOOK PAGES that the segments are read against - book-NNNN.json, its
#    .signatures and its .web_tags - were the one part of the record still
#    kept file by file. Here each page file becomes a thing in a corpus part
#    of its own: its text over the part's own tokens, with the runs that
#    repeat lifted into higher tags.
#      * ONE PART A PAGE FILE, not one part for many. Measured on three real
#        pages (bench/pages_in_one_corpus_bench.py, BUILD_LOG 2418): the nine
#        files take 1,671,892 bytes as they are now (each kept by function);
#        all nine in one shared part come to 883,642 (0.529 of that) and each
#        in a part of its own to 843,136 (0.504). Sharing between pages costs
#        more than it saves, and a part a page is read on its own.
#      * A part goes in only when every thing in it reads back the same AND it
#        is smaller than the file as it stands (Parts.add `worth`).
#      * A FINISHED PAGE'S OWN FILE IS FREED (free_book_pages, BUILD_LOG
#        2474), once the corpus gives back its very bytes - each file read
#        back and compared before it is taken out, and one that differs
#        stays. A page is finished when its segment is in done.json: a page
#        is written once, when its segment is done, and never again. No copy
#        is made anywhere - the corpus is on the same disk and holds the very
#        bytes, so a copy would free nothing. From then on the warp reads the
#        page through `page_bytes`, which answers from the corpus when the
#        file is gone.
#  User intention (Andrew, 2026-11-13 21:03): "hide higher forms in each things
#    corpus of tags"; 2026-11-15 13:59: "The KG should be the dehydrated tag
#    one. All of its files should be stored through ... compression by
#    function"; 2026-11-15 00:56: "if we have the old files ... in exact forms
#    we can free up at least disk space removing the originals". His standing
#    rule: measure on the real thing first. BUILD_LOG 2418, 2474.
# ============================================================================
"""Each page of the record's book kept as a thing in a corpus part of its own."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from warp2.corpus.parts import TEXT, Parts
from warp2.equation_book import kept_files

FOLDER = "book_corpus"
BESIDE = (".json", ".signatures", ".web_tags")

_OPEN: dict = {}   # Intention: each record's book corpus opened once in this process (its parts stay mapped)
_LOCK = threading.Lock()


def book_parts(record_folder) -> Parts:
    """Intention: the book pages' corpus parts, beside the record's book."""
    return Parts(Path(record_folder) / FOLDER)


def page_bytes(record_folder, name: str, corpus=None) -> bytes:
    """Intention: one page file's bytes, from the file while it is there, else from the book corpus - so a reader
    gets the same bytes either way and the record reads the same when the corpus form is the only form."""
    path = Path(record_folder) / str(name)
    try:
        return kept_files.read(path)   # Intention: unfolded when the file is kept by function
    except FileNotFoundError:  # fault: ok the page's own file is gone (freed); it is read from the corpus below
        pass
    with _LOCK:
        parts = corpus if corpus is not None else _OPEN.setdefault(str(Path(record_folder)), book_parts(record_folder))
    return bytes(parts.read(str(name)))


def waiting(record_folder) -> list:
    """Intention: the page files of the record that the book corpus does not hold yet, oldest page first."""
    record_folder = Path(record_folder)
    parts = book_parts(record_folder)
    names = []
    for page in sorted(record_folder.glob("book-0*.json")):
        for end in BESIDE:
            beside = page.with_suffix(end)
            if beside.is_file() and not parts.holds(beside.name):
                names.append(beside.name)
    return names


def keep_book_pages(record_folder, say=print, until: float | None = None) -> dict:
    """Intention: every page file waiting, kept as its own part while the time lasts - read back inside Parts.add
    before the part goes in, and only when the part is smaller than the file as it stands. What it came to."""
    record_folder = Path(record_folder)
    parts = book_parts(record_folder)
    done = {"files": 0, "bytes_were": 0, "bytes_now": 0, "left_as_they_are": [], "waiting": 0, "seconds": 0.0}
    began, names = time.monotonic(), waiting(record_folder)
    for at, name in enumerate(names):
        if until is not None and time.monotonic() >= until:
            done["waiting"] = len(names) - at
            break
        path = record_folder / name
        try:
            raw = bytes(kept_files.read(path))
        except OSError:  # fault: ok a page in use or gone now is the next turn's
            continue
        worth = path.stat().st_size
        measures = parts.add([(name, TEXT, raw)], TEXT, worth=worth)
        if not measures.get("kept", True):
            done["left_as_they_are"].append(name)   # its own form is the smaller: it stays in it
            continue
        done["files"] += 1
        done["bytes_were"] += worth
        done["bytes_now"] += int(measures.get("bytes") or 0)
        say(f"  {name}: {worth:,} -> {int(measures.get('bytes') or 0):,} bytes in the book corpus")
    done["seconds"] = round(time.monotonic() - began, 1)
    return done


SAY_SO = "free_the_page_files.ok"


def said_so(record_folder) -> bool:
    """Intention: whether the pages' own files may actually be taken out. FREEING IS PERMANENT - the file is gone
    from the disk, and only the corpus has it after that. So the warp does not do it on its own say-so: it counts
    and measures what it would free every turn and frees nothing until Andrew puts a file named
    `free_the_page_files.ok` in the record's folder. His own rule (2026-11-20): nothing is thrown away without his
    word, even where the warp can prove the bytes come back. Taking the file away stops the freeing again."""
    return (Path(record_folder) / SAY_SO).exists()


def free_book_pages(record_folder, say=print, until: float | None = None, allowed: bool | None = None) -> dict:
    """Intention (BUILD_LOG 2418's named next build; the segments' own files are freed the same way in
    small_to_deep.py): a FINISHED page's file taken out of the record's folder once the book corpus gives back its
    very bytes - the warp reads it from the corpus from then on (page_bytes). What it came to.

    A page is finished when its segment is in done.json: a page is written once, when its segment is done
    (whole_lane.py), and never written again - so freeing it cannot take a file a writer still has to fill. The
    live form's own page is book.json, which is written over and over and is not one of these.
    No copy anywhere: the corpus is on the same disk and gives back the very bytes, so a copy frees nothing
    (Andrew 2026-11-15 00:56, "if we have the old files ... in exact forms we can free up at least disk space
    removing the originals"). A file whose bytes do not come back the same STAYS, and says so."""
    from warp2.record.kept_file import read_kept
    record_folder = Path(record_folder)
    record = read_kept(record_folder / "done.json", dict)
    parts = book_parts(record_folder)
    may = said_so(record_folder) if allowed is None else bool(allowed)
    done = {"freed": 0, "bytes": 0, "left": 0, "in_their_own_form": 0, "why": "", "seconds": 0.0,
            "would_free": 0, "would_free_bytes": 0, "allowed": may}
    began = time.monotonic()
    for kept in record.values():
        page = str(kept.get("page", "")) if isinstance(kept, dict) else ""
        if not page:
            continue
        for end in BESIDE:
            name = Path(str(page)).with_suffix(end).name
            path = record_folder / name
            if not path.is_file():
                continue
            if not parts.holds(name):
                # Intention (2418): its own form was the smaller, so it was never put in the corpus; it stays.
                done["in_their_own_form"] += 1
                continue
            if until is not None and time.monotonic() >= until:
                done["left"] += 1
                continue
            try:
                mine = bytes(kept_files.read(path))
            except OSError:  # fault: ok a page in use or gone now is the next turn's
                continue
            if bytes(parts.read(name)) != mine:
                done["why"] = f"{name} does not come back from the book corpus the same; it stays"
                continue
            size = path.stat().st_size
            # Intention: the bytes have been proved to come back, so this file COULD go; whether it does is
            # Andrew's word (said_so). Counted either way, so the turn can say what is waiting on him.
            done["would_free"] += 1
            done["would_free_bytes"] += size
            if not may:
                continue
            try:
                path.unlink()
            except OSError as err:
                done["why"] = f"{name} could not be taken out of the record's folder ({type(err).__name__})"
                continue
            done["freed"] += 1
            done["bytes"] += size
            say(f"  {name}: {size:,} bytes freed - read from the book corpus from now on")
    done["seconds"] = round(time.monotonic() - began, 1)
    return done


def main(args: list) -> None:
    """Intention: by hand - `<state folder> [seconds] [free]`; the pages waiting kept, and with "free" what the
    corpus already holds counted and measured. The files only actually go when Andrew's word is there
    (free_the_page_files.ok in the record's folder) or "now" is given after "free". What each came to."""
    import sys
    from warp2.store.store import store_home
    home = store_home(Path(args[0])) / "tags" / "dehydrated" / "web_tagged"
    seconds = float(args[1]) if len(args) > 1 and args[1] not in ("free", "-") else None
    freeing = "free" in args[2:] or "free" in args[1:2]
    if not freeing or seconds is None or seconds > 0:
        said = keep_book_pages(home, say=lambda line: print(line, flush=True),
                               until=None if seconds is None else time.monotonic() + seconds)
        print(said, flush=True)
    if freeing:
        # Intention (BUILD_LOG 2474): by hand on the real record, the way 2418's keeping was first run by hand.
        gone = free_book_pages(home, say=lambda line: print(line, flush=True),
                               until=None if seconds is None else time.monotonic() + seconds,
                               allowed=True if "now" in args else None)
        print(gone, flush=True)
    sys.stdout.flush()


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
