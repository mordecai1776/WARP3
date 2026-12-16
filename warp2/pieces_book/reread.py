# WARP3/warp2/pieces_book/reread.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/reread.py
#  Used by   : warp2/progress/shelf_reread.py (the health card reads its record); warp2/work/side/shelf_reread.py
#              (the warp's own side step: reread_all, due, longest_file);
#              run by hand: python -m warp2.pieces_book.reread <state> [<seconds> [<pieces_book root>]].
#  Uses      : warp2/pieces_book/{reread_length (base_of, read_seconds_of), run (give_back), shelf (Shelf, lines_of), turn (current, edition), cuts (CUTS)}.py;
#              warp2/record/kept_file.py (read_kept, write_kept); warp2/work/side/failures.py (lines_backwards,
#              _seconds: state/journals/continuous.jsonl read from its end, never written); (stdlib) json, os, sys,
#              time, pathlib.
#  Description:
#    THE SHELF RE-READ: every file on the shelf in use of each cut is read back
#    again, now, and checked against the sha256 it was kept with. Keep time
#    proved each file came back the same on the day it was shelved; this
#    proves the shelf still comes back the same today (a vault part went to
#    zeros on 2026-12-14). One file can take over a minute to read back, so a
#    re-read goes on across calls: each file's answer is added to
#    reread.going.jsonl as it is had, a call stops when its seconds are spent,
#    and the next call carries on where it stopped. When every file is done
#    the record reread.json is written (the count checked, the count not the
#    same, EACH one not the same named with why) and the going file is kept
#    under its finish time (reread-<when>.jsonl), never deleted. The record
#    carries its wall time and its summed reading time apart (BUILD_LOG 3007;
#    reread_length.py). Read only on
#    the shelves: nothing is set aside or re-kept here.
#  User intention (Andrew's protocol: keep everything, measure it, show it;
#    Muse 3850/3852, BUILD_LOG 3004): "the count checked and the count not
#    matching on the face", each one named in the record.
# ============================================================================
"""Every shelf file read back again and checked against the sha256 it was kept with, across as many calls as it takes."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

from warp2.pieces_book.cuts import CUTS
from warp2.pieces_book.reread_length import base_of, read_seconds_of
from warp2.pieces_book.shelf import Shelf, lines_of
from warp2.pieces_book.turn import current, edition
from warp2.record.kept_file import read_kept, write_kept

# Intention: the record, and the answers so far of a re-read still going, beside the shelves they speak of.
RECORD, GOING = "reread.json", "reread.going.jsonl"
# Intention (BUILD_LOG 3006; Muse 3857): why the re-read going was begun, kept beside it and carried into its record,
# so the first finished one is never read later as a normal rest-spaced run.
WHY = "reread.why.json"
# Intention (BUILD_LOG 3006; Muse 3857): the pieces book's own turn - a turn of it that ended in error leaves the
# shelves' state unknown, so it pulls the next full re-read forward once.
BOOK_VERB = "keep_in_the_pieces_book"


def _clock() -> float:
    """Intention: the seconds clock a call's spend is measured by (one place, so a test can set it)."""
    return time.monotonic()


def _wall() -> float:
    """Intention: the wall clock an answer and a record are dated by (one place, so a test can set it)."""
    return time.time()


def _quiet(*said, **how) -> None:
    """Intention: give_back's step-by-step words are not wanted here."""


def home_of(state) -> Path:
    """Intention: where the shelves live under the state folder."""
    return Path(state) / "store" / "pieces_book"


def files_to_read(root) -> list:
    """Intention: (cut, shelf folder, entry) for every file on each cut's shelf in use, in cut order then shelf order."""
    out = []
    for cut in CUTS:
        folder = Path(root) / cut
        if folder.is_dir():
            shelf_folder = edition(folder, current(folder))
            out += [(cut, shelf_folder, entry) for entry in Shelf(shelf_folder).entries()]
    return out


def read_one(shelf_folder, entry) -> str:
    """Intention: one file read back and checked; "" when it is the file that was kept, else why not."""
    from warp2.pieces_book.run import give_back
    try:
        give_back(shelf_folder, entry["name"], _quiet)
    except Exception as why:  # fault: ok a file that cannot be read back is exactly what this counts; named, not raised
        return f"{type(why).__name__}: {why}"
    return ""


def going(state) -> list:
    """Intention: the answers had so far by a re-read still going (empty when none is)."""
    return lines_of(home_of(state) / GOING)


def reread_all(state, seconds=math.inf, root=None, say=print, because="") -> dict:
    """Intention: the re-read carried on for at most `seconds` (a file begun is finished); {"done", "had", "of"}, and
    when done the record as well. `root` is where the shelves are read from (the live ones when not given).
    `because` is why a new one is begun (from `due`): kept with it from its first call (BUILD_LOG 3006)."""
    home = home_of(state)
    root = Path(root) if root else home
    began, todo = _clock(), files_to_read(root)
    had = {(row["cut"], row["edition"], row["name"]) for row in going(state)}
    home.mkdir(parents=True, exist_ok=True)
    if not had and not (home / WHY).is_file():
        write_kept(home / WHY, {"because": str(because or "begun by hand"), "at": round(_wall(), 1)}, indent=1)
    with open(home / GOING, "a", encoding="utf-8") as out:
        for cut, shelf_folder, entry in todo:
            if (cut, shelf_folder.name, entry["name"]) in had:
                continue
            if _clock() - began >= seconds:
                return {"done": False, "had": len(had), "of": len(todo)}
            start = time.perf_counter()
            why = read_one(shelf_folder, entry)
            # Intention (BUILD_LOG 3005): each answer carries how long the file took to read back and when, so the
            # side step's turn is as long as the longest file measured, and its rest as long as a whole re-read took.
            out.write(json.dumps({"cut": cut, "edition": shelf_folder.name, "name": entry["name"],
                                  "place": entry.get("place"), "why": why,
                                  "seconds": round(time.perf_counter() - start, 3), "at": round(_wall(), 1)}) + "\n")
            out.flush()
            had.add((cut, shelf_folder.name, entry["name"]))
            say(f"{cut} {entry['name']}: {'the same' if not why else why}", flush=True)
    return dict(_finish(state, {(c, f.name, e["name"]) for c, f, e in todo}), done=True)


def _finish(state, wanted: set) -> dict:
    """Intention: every file has its answer - the record written (of the shelves in use only: an answer for a shelf
    taken out of use since is kept in the answers file, not counted), the going file kept under the finish time."""
    home = home_of(state)
    rows = [row for row in going(state) if (row["cut"], row["edition"], row["name"]) in wanted]
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    by_cut = {}
    for row in rows:
        cut = by_cut.setdefault(row["cut"], {"edition": row["edition"], "checked": 0, "not_matching": 0})
        cut["checked"] += 1
        cut["not_matching"] += bool(row["why"])
    named = [row for row in rows if row["why"]]
    dated = [float(row["at"]) for row in rows if isinstance(row.get("at"), (int, float))]
    record = {"when": when, "checked": len(rows), "not_matching": len(named), "by_cut": by_cut, "named": named,
              "answers": f"reread-{when.replace(':', '')}.jsonl",
              # Intention (BUILD_LOG 3005): when the re-read began and ended by the wall clock - its length is the rest
              # before the next one (`due`). Answers from before answers were dated give no length.
              "began_at": min(dated) if dated else None, "ended_at": round(_wall(), 1),
              # Intention (BUILD_LOG 3007; Muse 3859): the summed seconds the files took to read back - the work's own
              # cost, which sets the rest (`due`); None when any answer was not timed. Wall time stays apart, above.
              "read_seconds": read_seconds_of(rows),
              # Intention (BUILD_LOG 3006; Muse 3857): why this re-read was begun, named plainly in its record.
              "began_because": _why_begun(home)}
    write_kept(home / RECORD, record, indent=1)
    os.replace(home / GOING, home / record["answers"])
    if (home / WHY).is_file():
        os.replace(home / WHY, home / record["answers"].replace(".jsonl", ".why.json"))
    return record


def _why_begun(home) -> str:
    """Intention (BUILD_LOG 3006): the reason the finished re-read was begun; said so when it was never named."""
    said = read_kept(Path(home) / WHY, dict)
    if isinstance(said, dict) and said.get("because"):
        return str(said["because"])
    return "not named (begun before BUILD_LOG 3006 named why)"


def book_failed_after(state, since: float) -> dict | None:
    """Intention (BUILD_LOG 3006; Muse 3857): the newest pieces-book turn that ended in error after `since` (the last
    finished re-read's end), as {"at", "error"}; None when there was none. The journal is read from its end and the
    walk stops at the first entry older than `since`, so the cost is set by how far back the answer is."""
    from warp2.work.side.failures import _seconds, lines_backwards
    for raw in lines_backwards(Path(state) / "journals" / "continuous.jsonl"):
        try:
            entry = json.loads(raw)
        except ValueError:  # fault: ok a torn or half-written journal line is not an entry; the walk goes on past it
            continue
        if not isinstance(entry, dict):
            continue
        at = _seconds(entry.get("at", ""))
        if at and at < float(since):
            return None
        if entry.get("verb") == BOOK_VERB and entry.get("error"):
            return {"at": at, "error": str(entry["error"])}
    return None


def longest_file(state) -> float:
    """Intention (BUILD_LOG 3005): the longest one file has taken to read back, in the re-read going and the last
    finished one - the smallest whole piece of the side step's work; nought when none is measured."""
    home = home_of(state)
    record = _record(home)
    rows = going(state) + (lines_of(home / record["answers"]) if record.get("answers") else [])
    return max([float(r["seconds"]) for r in rows if isinstance(r.get("seconds"), (int, float))], default=0.0)


def _record(home) -> dict:
    """Intention: the last finished re-read's record; {} when there is none or it cannot be read."""
    record = read_kept(Path(home) / RECORD, dict)
    return record if isinstance(record, dict) else {}


def due(state, now=None) -> tuple:
    """Intention (BUILD_LOG 3005; Muse 3855's two guards, by Andrew's protocol - temperatures, not bars): whether the
    side step reads now, and why. A re-read going is carried on. With none going, a new full one begins when: none was
    ever finished; the last found any file not the same (the bump - read again at once, not on the spacing); or the
    rest since the last has lasted as long as that re-read itself took (its own measured reading time - BUILD_LOG 3007 -
    or its wall time, named as such, when reading was not timed; no set number).
    (True/False, words)."""
    home = home_of(state)
    if going(state):
        return True, "a re-read is going"
    record = _record(home)
    if not record:
        return True, "no re-read finished yet"
    if int(record.get("not_matching") or 0) > 0:
        return True, f"the last re-read found {record['not_matching']} not the same"
    ended = record.get("ended_at")
    rest, basis = base_of(record)
    if rest is None or not isinstance(ended, (int, float)):
        return True, "the last re-read has no measured length"
    # Intention (BUILD_LOG 3006; Muse 3857): a pieces-book turn that ended in error since the last clean re-read
    # pulls the next one forward, once - the re-read it begins is then going (carried on above), and once it has
    # finished it ends after that error, so the same error does not pull again.
    failed = book_failed_after(state, float(ended))
    if failed:
        return True, f"the pieces book's turn ended in error after the last re-read ({failed['error']})"
    # Intention (BUILD_LOG 3007; Muse 3859): the rest is the last re-read's reading time when it was measured, else
    # its wall time - and the words say which, so a wall-based rest is never taken for the work's own cost.
    waited = (_wall() if now is None else float(now)) - float(ended)
    if waited >= rest:
        return True, f"rested {waited / 3600:.1f} h, as long as the last re-read took, by {basis}"
    return False, f"resting: {waited / 3600:.1f} h of {rest / 3600:.1f} h (as long as the last re-read took, by {basis})"


if __name__ == "__main__":
    done = reread_all(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else math.inf,
                      sys.argv[3] if len(sys.argv) > 3 else None)
    print(f"{done.get('checked', done.get('had'))} checked" + (f", {done['not_matching']} not the same" if done["done"] else
                                                                f" of {done['of']} so far, carries on next time"))
