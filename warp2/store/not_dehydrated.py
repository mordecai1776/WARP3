# WARP3/warp2/store/not_dehydrated.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/not_dehydrated.py
#  Used by   : warp2/work/side/keep_kg_small.py (KeepKgSmallStep.body - the warp's upkeep of its KG: one look a
#              turn); by hand: python -m warp2.store.not_dehydrated <state>   (one whole look, said as it ends); tests.
#  Uses      : warp2/store/store.py (store_home - where the KG is), warp2/corpus/convert/state_text.py (text_parts -
#              the KG's text held small), warp2/corpus/kinds/keep.py (packs_of - its other files held small),
#              warp2/tags/dehydrated/whole_lane.py (WholeLane.record - the lane's segments written small),
#              warp2/record/evidence_small.py (is_small - a file that is a dehydrated part by its first bytes),
#              warp2/record/kept_file.py; (stdlib) os, sys, time, pathlib.
#  Description:
#    THE CHECK FOR THINGS IN THE KG THAT ARE NOT DEHYDRATED. The KG's home (state/store) is gone through a folder
#    at a time, carried from turn to turn - a look always does at least one folder, so a turn with no time left
#    still gets on, and no folder is listed twice in one sweep. Each file is one of:
#      * in a dehydrated home - a folder whose keeper writes only the small form (the lane's small segments, the
#        pieces book, the pictures' book);
#      * held small - the KG's corpus holds it (its text corpus or its kinds' packs), or it is a closed segment of
#        the lane that the record says was written small (its plain original still beside it is counted apart);
#      * dehydrated by itself (BUILD_LOG 2381; 2389: or kept by the function book, told by its mark) - its first bytes are the mark of the warp's own dehydrated part
#        (a payload the evidence door wrote, warp2/record/evidence_small.py). Looked at only for a file nothing
#        else holds, so the files already held are not opened;
#      * NOT DEHYDRATED - everything else, the lane's live segment too. Counted by the folder it is in, with its
#        bytes and one name as an example.
#    Nothing is changed here. What a sweep has found so far, and the last whole sweep, are kept in
#    state/work/kg_not_dehydrated.json for the steps that dehydrate and for a person to read.
#    The other walks of the state pass over state/store/tags as a corpus of its own, so plain files in it were
#    seen by no check before this one.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able
#    to go into it unless it is dehydrated and there should be a check for nondehydrated things in the upkeep
#    step of the warp". BUILD_LOG 2379.
# ============================================================================
"""One look through the KG's home for files not held in a dehydrated form, going on from the last look."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

KEPT = ("work", "kg_not_dehydrated.json")
# Intention: the folders of the KG's home whose keeper writes only the small form - the lane's small segments
# (tags/dehydrated/whole_lane.py), the pieces book (pieces_book/warp_turn.py), the pictures' book (tags/media).
# (BUILD_LOG 2389) The pictures' book has a second home, book_kept_back/book - the same pages in the same form; on
# the first whole look its 231 pages were most of the 661 MB counted under media_small.
DEHYDRATED_HOMES = (("tags", "dehydrated"), ("pieces_book",), ("media_small", "book"),
                    ("media_small", "book_kept_back", "book"))
COLLECTION = "store"
FIRST_BYTES = 2 ** 6   # fault: ok the first bytes read to tell a kept file by its mark - as outside.py already_dehydrated reads


def _fresh() -> dict:
    """Intention: a sweep not begun - the KG's home itself still to list, nothing seen, nothing found."""
    return {"pending": [""], "seen": 0, "found": {}, "originals_beside": {"count": 0, "bytes": 0}}


class Held:
    """Intention: whether a file of the KG is held small - asked of the KG's text corpus, its kinds' packs and the
    lane's record of segments written small, each opened once for the look."""

    def __init__(self, state: Path) -> None:
        """Intention: the state; nothing opened until the first file is asked about."""
        self.state, self.names, self.segments = Path(state), None, None

    def _open(self) -> None:
        """Intention: the names the corpus holds and the segments the lane wrote small, read once."""
        from warp2.corpus.convert.state_text import text_parts
        from warp2.corpus.kinds.keep import packs_of
        from warp2.store.store import store_home
        from warp2.tags.dehydrated.whole_lane import WholeLane
        self.names = set(text_parts(self.state, COLLECTION).where()) | set(packs_of(self.state, COLLECTION).index())
        self.segments = set(WholeLane(store_home(self.state) / "tags", say=lambda text: None, form=2).record())

    def by_corpus(self, name: str) -> bool:
        """Intention: held by the KG's corpus under its name from the state (store/...)."""
        if self.names is None:
            self._open()
        return name in self.names

    def small_segment(self, file_name: str) -> bool:
        """Intention: a closed segment of the lane that the record says was written small."""
        if self.segments is None:
            self._open()
        return file_name in self.segments


def in_a_dehydrated_home(parts: tuple) -> bool:
    """Intention: whether a path (its parts from the KG's home) is inside a folder that only holds the small form."""
    return any(parts[:len(home)] == home for home in DEHYDRATED_HOMES)


def _listing(folder: Path) -> tuple:
    """Intention: a folder's files as (name, bytes) and the folders in it, each in name order; a folder that
    cannot be listed now gives nothing (the next sweep lists it)."""
    try:
        with os.scandir(folder) as listing:
            entries = sorted(listing, key=lambda entry: entry.name)
    except OSError:  # fault: ok a folder that cannot be listed now is passed over; the next sweep lists it
        return [], []
    files, inside = [], []
    for entry in entries:
        try:
            if entry.is_dir(follow_symlinks=False):
                inside.append(entry.name)
            elif entry.is_file(follow_symlinks=False):
                files.append((entry.name, int(entry.stat(follow_symlinks=False).st_size)))
        except OSError:  # fault: ok an entry gone since the listing is passed over
            continue
    return files, inside


def _small_itself(path: Path) -> bool:
    """Intention (BUILD_LOG 2381): whether a file is the warp's own dehydrated part, told by its first bytes; a
    file that cannot be opened now is not called dehydrated (it is counted, and looked at again next sweep)."""
    from warp2.corpus.part import MAGIC
    from warp2.equation_book.kept_files import is_kept
    from warp2.record.evidence_small import is_small
    try:
        with path.open("rb") as handle:
            first = handle.read(max(len(MAGIC), FIRST_BYTES))
        # (BUILD_LOG 2389) or the mark of a file kept by the function book - what `write_kept` and the kept-files
        # door write (the same mark outside.py's `already_dehydrated` reads).
        return is_small(first) or is_kept(first)
    except OSError:  # fault: ok a file that cannot be opened now is counted as not dehydrated and looked at again
        return False


def _note(found: dict, group: str, name: str, size: int) -> None:
    """Intention: one more of a group counted with its bytes, the first of them kept as its example."""
    row = found.setdefault(group, {"count": 0, "bytes": 0, "example": name})
    row["count"], row["bytes"] = row["count"] + 1, row["bytes"] + int(size)


def _folder(home: Path, rel: str, sweep: dict, held: Held) -> None:
    """Intention: one folder of the KG's home gone through - its files counted, the folders in it put next. A
    dehydrated home is not opened: every file in it is the small form."""
    parts = tuple(Path(rel).parts)
    if in_a_dehydrated_home(parts):
        return
    files, inside = _listing(home / rel)
    for name, size in files:
        sweep["seen"] += 1
        if not size:
            continue   # Intention: a file with nothing in it holds nothing to dehydrate
        rel_name = "/".join((*parts, name))
        if parts[:1] == ("tags",) and held.small_segment(name):
            sweep["originals_beside"]["count"] += 1
            sweep["originals_beside"]["bytes"] += size
        elif not held.by_corpus(f"{COLLECTION}/{rel_name}") and not _small_itself(home / rel / name):
            _note(sweep["found"], parts[0] if parts else ".", rel_name, size)
    sweep["pending"].extend("/".join((*parts, name)) for name in reversed(inside))


def _summed(sweep: dict) -> dict:
    """Intention: a sweep in short - how many files and bytes are not dehydrated, and the group with the most (as
    a [name, row] list: the answer is kept in the warp's receipts, which keep only JSON-native bodies)."""
    found = sweep["found"]
    worst = sorted(found.items(), key=lambda each: -each[1]["count"])
    return {"seen": sweep["seen"], "not_dehydrated": sum(row["count"] for row in found.values()),
            "bytes": sum(row["bytes"] for row in found.values()),
            "originals_beside": dict(sweep["originals_beside"]),
            "worst": [worst[0][0], worst[0][1]] if worst else None}


def look(state, seconds: float | None = None) -> dict:
    """Intention: one look - folders of the KG's home gone through from where the last look stopped, for `seconds`
    (None: until the sweep is whole), and always at least one folder. What the sweep has found so far, whether it
    finished, and the last whole sweep. Kept for the next look."""
    from warp2.store.store import store_home
    state = Path(state)
    home, file = store_home(state), state.joinpath(*KEPT)
    kept = read_kept(file, lambda: {"sweep": _fresh(), "last_whole": None})
    sweep, held = kept["sweep"], Held(state)
    until = None if seconds is None else time.monotonic() + max(0.0, float(seconds))
    first = True
    while sweep["pending"] and (first or until is None or time.monotonic() < until):
        _folder(home, sweep["pending"].pop(), sweep, held)
        first = False
    said = {"finished": not sweep["pending"], **_summed(sweep)}
    if said["finished"]:
        kept = {"sweep": _fresh(), "last_whole": {**_summed(sweep), "found": sweep["found"], "at": time.time()}}
    else:
        kept["sweep"] = sweep
    said["last_whole"] = ({key: value for key, value in kept["last_whole"].items() if key != "found"}
                          if kept["last_whole"] else None)
    write_kept(file, kept)
    return said


def words(said: dict) -> str:
    """Intention: a whole sweep in one plain line, for the thread and for a person."""
    if not said["not_dehydrated"]:
        return f"Knowledge graph check: all {said['seen']:,} files of the KG are dehydrated or held small."
    group, row = said["worst"]
    return (f"Knowledge graph check: {said['not_dehydrated']:,} of {said['seen']:,} files in the KG are not dehydrated "
            f"({said['bytes'] / 2 ** 20:,.1f} MB); most in {group} ({row['count']:,}, such as {row['example']}).")


def main(args: list) -> None:
    """Intention: started by hand - `<state>`; one whole look, said as it ends."""
    print(words(look(Path(args[0]))), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
