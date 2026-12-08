# WARP3/warp2/corpus/kinds/keep.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/keep.py
#  Used by   : warp2/corpus/convert/rest.py (each turn: the files the text
#              corpus found not to be text); tests/.
#  Uses      : warp2/corpus/kinds/{way,choose,packs,doing,tried_before,attempts}.py
#              (attempts - every way tried on every file written small, for the analysis)
#              (tried_before - ways that already failed on a file as written
#              now are not tried again, and a turn that died is named); (doing - the
#              file and way on now, said before each way: BUILD_LOG 2565);
#              warp2/corpus/convert/state_text.py (OwnForm - files whose own
#              form is the smallest, noted so they are not tried again until
#              written since); warp2/tags/media/door.py (the pictures book),
#              projects/behemoth_eye/eye/held_small/door.py (the Eye's book),
#              warp2/house/held_small/door.py (the house's book) - what those
#              books already hold is theirs; warp2/vault/mined/touch.py
#              (touched - every file kept and every file given back is told
#              to the vault's mine); (stdlib) hashlib, time.
#  Description:
#    ONE TURN OF KEEPING EVERY FILE THAT IS NOT TEXT (KindsTurn), AND A KEPT
#    FILE GIVEN BACK (file_back). For each file handed in (the text corpus's walk found it not to
#    be text): passed over when it is kept here as it is now, when its own
#    form was found the smallest and it has not been written since, or when
#    another book holds it (the pictures', the Eye's, the house's - their
#    own turns keep them; asked once for each writing of the file, then
#    known from elsewhere.json). A file written since it was last kept is kept
#    again only once it has been still for longer than the time between its
#    last two writings (one that is written over and over is caught when it
#    rests, not every time). The kinds that saved the most a second go
#    first, a kind never seen before ahead of all. Each file: the ways tried
#    in the order learned for its kind (choose.py); the smallest form that
#    gives back the very bytes is put in its collection's packs with its
#    sha256 - or, when no way is smaller than the file, its own form is
#    noted as the smallest. A file whose kind has taken longer a byte than
#    the turn has left waits for the next turn. What was tried and what won
#    is learned either way.
#  User intention (Andrew, 2026-11-14 23:42): "Then we need to adapt it to
#    adapt it to everything"; 22:25: "a system to look for nondehydrated
#    things and dehydrates them and puts them in the smaller kg". BUILD_LOG
#    1652c.
# ============================================================================
# BUILD_LOG 2386 (Andrew 2026-11-28 14:23: "We need to keep the warp files dehydrated"): QUICK FIRST, MINED AFTER.
# A file whose mining does not fit the turn is held small at once by the quick ways (way.py quick_ways - lanes
# against Zipf's law, seconds); it then stands in line for the mined ways in a turn that has the time, and the
# smaller form takes its place. Files held quick never hold the walk back.
"""Every file that is not text kept its least way inside a turn, learned kind by kind; a kept file given back."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from warp2.corpus.kinds.attempts import FORM, NO_FORM, AttemptBook
from warp2.corpus.kinds.attempts import NOT_BACK as BOOK_NOT_BACK
from warp2.corpus.kinds.choose import QUICK, Learned
from warp2.corpus.kinds.doing import DOING, Doing
from warp2.corpus.kinds.packs import Packs
from warp2.corpus.kinds.spans import Spans
from warp2.corpus.kinds.tried_before import NOT_BACK, TriedBefore
from warp2.corpus.kinds.way import given_back, kept_form, keeping_ways, quick_ways, ways

SPANS = Spans.number   # Intention (BUILD_LOG 2395): the way whose form is improved span by span, turn by turn

HOME = ("corpus", "kinds")
LEARNED = "learned.json"
ELSEWHERE = "elsewhere.json"   # Intention: files another book was found to hold, by the write time they had then
# Intention: the endings of the files the pictures book keeps (warp2/tags/media) - only these are asked of it.
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def kinds_home(state) -> Path:
    """Intention: where every collection's packs and the learned tallies live."""
    return Path(state).joinpath(*HOME)


def packs_of(state, collection: str) -> Packs:
    """Intention: one collection's packs (the files right in state/ are the collection "_top", as in the text corpus)."""
    return Packs(kinds_home(state) / ("_top" if collection == "." else collection))


def kind_of(path) -> str:
    """Intention: a file's kind - its ending, as the learning is kept by (a file with none is "-")."""
    return Path(path).suffix.lower() or "-"


def held_elsewhere(state, path) -> str:
    """Intention: which other book already keeps this file ("" when none): the pictures', the Eye's, the house's."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in PICTURES:
        from warp2.tags.media.door import media_door_of, media_home
        if media_door_of(media_home(state)).has(path):
            return "pictures"
    if suffix == ".pt" and "eye" in path.parts:
        from projects.behemoth_eye.eye.held_small.door import has_beside, has_home
        if has_beside(path) or has_home(path):
            return "eye"
    if suffix == ".safetensors":
        from warp2.house.held_small.door import safe, small_home
        if (small_home(state) / safe(path.parent.name) / (safe(path.name) + ".json")).is_file():
            return "house"
    return ""


def settled(last_stamp, seen: int, now_ns: int) -> bool:
    """Intention: whether a file written since it was last kept (or noted) has rested long enough to keep again -
    for longer than the time between its last two writings; a file never kept before always has."""
    if last_stamp is None:
        return True
    return now_ns - int(seen) >= int(seen) - int(last_stamp)


class KindsTurn:
    """Intention: one turn of keeping files that are not text - handed in as many times as the turn walks folders,
    what was learned and noted written back once, at the end."""

    def __init__(self, state, say=print, rng=None) -> None:
        """Intention: the state, where progress is said, and what was learned so far (`rng` draws the chances)."""
        self.state = Path(state)
        self.say = say
        self.began = time.monotonic()
        self.learned = Learned(kinds_home(self.state) / LEARNED, rng)
        self.known = ways()
        # Intention (WARP3 A2): new files are kept only by the ways with the warp's own compression inside; every way
        # stays known so what was kept before is given back.
        self.keeping = keeping_ways()
        # Intention (BUILD_LOG 2386): the quick ways - a file whose mining does not fit the turn is held small by
        # these at once (seconds), and the mined ways are tried after, in a turn that has the time.
        self.quick = quick_ways()
        self.done = {"files": 0, "bytes_were": 0, "bytes_now": 0, "own_form_smaller": {"files": 0, "bytes": 0},
                     "held": 0, "in_other_books": {}, "still_being_written": 0, "not_looked_at": 0,
                     "waits_for_time": 0, "not_given_back": 0, "by_kind": {}, "seconds": 0.0,
                     "kept_quick": 0, "mined_after": 0}
        self.packs, self.owns, self.own_found, self.others, self.other_found = {}, {}, {}, {}, {}
        self.stopped = False   # Intention: whether the last `keep` stopped because the time had come
        # Intention (Andrew 2026-12-07 22:17, "makes sure is dosnt keep doing the same work over and over again"):
        # what failed before is not done again - read BEFORE the doing note is written over, so a turn that died
        # inside a way is found from the note it left, named in the log, and that way is not tried on that file again
        # until the file or the keeping code changes (tried_before.py).
        self.tried_before = TriedBefore(kinds_home(self.state), say=say)
        died = self.tried_before.from_last_turn(kinds_home(self.state) / DOING)
        # Intention (Andrew 2026-12-07 22:30, "analyze these attempts and put that data in a thing that takes up less
        # space"): every way tried is written to the attempts book (attempts.py), the death of the last turn too.
        self.attempts = AttemptBook(kinds_home(self.state))
        if died is not None:
            self.attempts.died(str(died.get("kind", "")), int(died.get("bytes", 0)), int(died["way"]))
        # Intention (BUILD_LOG 2565): which file and way the keeping is on now, said for whoever looks.
        self.doing = Doing(kinds_home(self.state))

    def _of(self, collection: str) -> tuple:
        """Intention: a collection's packs and its two notes (own form the smallest; held by another book)."""
        if collection not in self.packs:
            from warp2.corpus.convert.state_text import OwnForm
            self.packs[collection] = packs_of(self.state, collection)
            self.owns[collection] = OwnForm(self.packs[collection].folder)
            self.others[collection] = OwnForm(self.packs[collection].folder, ELSEWHERE)
        return self.packs[collection], self.owns[collection], self.others[collection]

    def keep(self, files, until: float | None = None, stop=None) -> None:
        """Intention: these files kept their least way while the time lasts - those already kept, noted, held by
        another book or still being written passed over; the kinds that saved the most a second first.
        BUILD_LOG 2568: an odd-job stop ends before the next file, after the current file has settled."""
        done, waiting, now_ns = self.done, [], time.time_ns()
        self.stopped = False
        for collection, name, path, seen, size in files:
            packs, own, others = self._of(collection)
            entry = packs.entry(name)
            own_stamp = own.found.get(name)
            if (entry is not None and int(entry["stamp"]) == int(seen)) or own_stamp == seen:
                done["held"] += 1
                # Intention (BUILD_LOG 2386): held by a quick way and not mined yet - it is held, and it also stands
                # in line (after every file not held) for the mined ways, in a turn that has the time.
                if (entry is not None and int(entry["stamp"]) == int(seen) and int(entry.get("way", -1)) in self.quick
                        and not entry.get("mined")):
                    waiting.append((collection, name, path, seen, size, kind_of(path), entry))
                continue
            # Intention: what another book holds is asked of it once for each writing of the file, then known from the
            # note (asking the pictures book of tens of thousands of pictures every turn is a look at the disk each).
            book = "noted before" if others.found.get(name) == seen else held_elsewhere(self.state, path)
            if book:
                done["in_other_books"][book] = done["in_other_books"].get(book, 0) + 1
                if book != "noted before":
                    self.other_found.setdefault(collection, []).append((name, path, seen, size))
                continue
            last = entry["stamp"] if entry is not None else own_stamp
            if not settled(last, seen, now_ns):
                done["still_being_written"] += 1
                continue
            waiting.append((collection, name, path, seen, size, kind_of(path), None))
        waiting.sort(key=lambda each: (each[6] is not None, -self.learned.saved_a_second(each[5]), each[4]))
        for at, (collection, name, path, seen, size, kind, held_quick) in enumerate(waiting):
            stop_asked = stop is not None and stop()
            if stop_asked or (until is not None and time.monotonic() >= until):
                # Intention (BUILD_LOG 2386): only files NOT held make the turn "stopped" (the folder is then the next
                # turn's first); files held quick that wait for mining do not hold the walk back.
                not_held = sum(1 for each in waiting[at:] if each[6] is None)
                done["not_looked_at"] += not_held
                self.stopped = bool(not_held) or stop_asked
                break
            fits = until is None or self.learned.seconds_for(kind, size) <= until - time.monotonic()
            if held_quick is not None:
                if fits:
                    self._mine_after(collection, name, path, seen, kind, held_quick)
                continue
            # Intention (BUILD_LOG 2386): QUICK FIRST. A file whose mining does not fit what the turn has left is
            # not left waiting as it is - it is held small by the quick ways now. Before, it waited for a turn
            # long enough (4 to 6 minutes a megabyte): weights stayed plain for days.
            self._one(collection, name, path, seen, kind, quick=not fits)

    def _mine_after(self, collection: str, name: str, path: Path, seen: int, kind: str, entry: dict) -> None:
        """Intention (BUILD_LOG 2386): a file held by a quick way tried with every way, the mined ones too. A form
        smaller than the one held takes its place; otherwise the held form is noted as mined, so it is not mined
        again until the file is written again."""
        # Intention (BUILD_LOG 2395): a file held as spans is not kept again from nothing - only the spans not
        # mined yet are mined now, for as long as the turn gives, and the spans already mined stay as they were.
        if int(entry.get("way", -1)) == SPANS:
            self._mine_spans(collection, name, path, seen, kind, entry)
            return
        self._on(path, kind, "mined after")
        kept = _kept_one(path, seen, kind, self.learned, self.known, self.say, self.keeping, doing=self.doing,
                         tried_before=self.tried_before, attempts=self.attempts)
        if kept is None:
            return
        number, form, raw = kept
        packs = self.packs[collection]
        if number is not None and number >= 0 and len(form) < int(entry["n"]):
            packs.add(name, kind, number, form, seen, len(raw), hashlib.sha256(raw).hexdigest())
            self.done["mined_after"] += 1
            self.done["bytes_now"] -= int(entry["n"]) - len(form)
        else:
            packs.note(name, mined=True)

    def _mine_spans(self, collection: str, name: str, path: Path, seen: int, kind: str, entry: dict) -> None:
        """Intention (BUILD_LOG 2395): one turn of mining a file held as spans - the spans not mined yet mined now.
        A form whose every span is mined is noted as mined, so it is left alone from then on; a form with spans
        still to mine is written as it now stands and comes round again next turn."""
        packs = self.packs[collection]
        try:
            raw = path.read_bytes()
            if path.stat().st_mtime_ns != int(seen):
                return
        except OSError:  # fault: ok a file in use or gone now is the next turn's
            return
        # Intention: a spans mining that did not give the bytes back on this writing of the file is not done again.
        if SPANS in self.tried_before.ways_failed(path, seen):
            return
        # Intention: spans are offered by quick_ways, not the whole-file draw; later turns use their own miner.
        self._on(path, kind, "spans mined", len(raw))
        self.doing.way(SPANS, 0, 1)
        began = time.monotonic()
        got = self.quick[SPANS].improve(raw, memoryview(packs.read(name))[1:])
        self.attempts.file(kind + " spans", len(raw))
        if got is None:
            self.attempts.way(SPANS, NO_FORM, 0, time.monotonic() - began)
            packs.note(name, mined=True)   # nothing left to mine now: the whole form is mined, or no span fitted
            return
        body, inside = got
        form = kept_form(SPANS, body)
        if given_back(form, self.known) != raw:
            self.say(f"  {path.name}: the spans way did not give the very bytes back after mining; left as it was")
            self.tried_before.note(path, seen, SPANS, NOT_BACK)
            self.attempts.way(SPANS, BOOK_NOT_BACK, len(form), time.monotonic() - began)
            return
        self.attempts.way(SPANS, FORM, len(form), time.monotonic() - began)
        packs.add(name, kind, SPANS, form, seen, len(raw), hashlib.sha256(raw).hexdigest())
        self.done["mined_after"] += 1
        self.done["bytes_now"] -= int(entry["n"]) - len(form)
        if inside.get("mined") == inside.get("spans"):
            packs.note(name, mined=True)

    def _one(self, collection: str, name: str, path: Path, seen: int, kind: str, quick: bool = False) -> None:
        """Intention: one file kept its least way and put in its collection's packs - or its own form noted as the
        smallest, or (said) left when its smallest form did not give it back. `quick` (BUILD_LOG 2386): only the
        quick ways are tried, their tallies kept apart from the kind's own; a file no quick way makes smaller waits
        for a turn that has the time to mine it."""
        began = time.monotonic()
        self._on(path, kind, "quick" if quick else "kept")
        kept = _kept_one(path, seen, kind, self.learned, self.known, self.say,
                         self.quick if quick else self.keeping, kind + QUICK if quick else None, doing=self.doing,
                         tried_before=self.tried_before, attempts=self.attempts)
        if kept is None:
            return
        number, form, raw = kept
        done = self.done
        if number is None and quick:
            done["waits_for_time"] += 1
            return
        if number is None:
            self.own_found.setdefault(collection, []).append((name, path, seen, len(raw)))
            done["own_form_smaller"]["files"] += 1
            done["own_form_smaller"]["bytes"] += len(raw)
            return
        if number < 0:
            done["not_given_back"] += 1
            return
        self.packs[collection].add(name, kind, number, form, seen, len(raw), hashlib.sha256(raw).hexdigest())
        done["kept_quick"] += int(quick)
        done["files"] += 1
        done["bytes_were"] += len(raw)
        done["bytes_now"] += len(form)
        files_, were, now = done["by_kind"].get(kind, (0, 0, 0))
        done["by_kind"][kind] = (files_ + 1, were + len(raw), now + len(form))
        # Intention (0345v): a thing saved adds a little to the vault - the mine is told how long the keeping took.
        from warp2.vault.mined.touch import touched
        touched(self.state, time.monotonic() - began, True)

    def _on(self, path: Path, kind: str, phase: str, size: int | None = None) -> None:
        """Intention (Andrew 2026-12-07 22:17): a file begun is noted for whoever looks, and a big one (the size the
        doing note keeps) is also said in the log by name - so if the turn dies inside it, the log says which file."""
        size = _size(path) if size is None else int(size)
        self.doing.on(path, size, kind, phase)
        if self.doing.now is not None:
            self.say(f"  on {path} ({size:,} bytes, {kind}, {phase})")

    def close(self) -> dict:
        """Intention: the notes written (one write a collection), the packs closed, what was learned saved; what the
        turn came to."""
        for collection, found in self.own_found.items():
            self.owns[collection].note(found)
        for collection, found in self.other_found.items():
            self.others[collection].note(found)
        self.own_found, self.other_found = {}, {}
        for each in self.packs.values():
            each.close()
        self.learned.save()
        self.tried_before.save()
        self.attempts.close()
        self.doing.ended()
        self.done["seconds"] = round(time.monotonic() - self.began, 1)
        return self.done


def _size(path: Path) -> int:
    """Intention: a file's bytes for the doing note; 0 when it is gone or in use (the keeping finds that itself)."""
    try:
        return path.stat().st_size
    except OSError:  # fault: ok only the note's number; _kept_one decides what a missing file means
        return 0


def _kept_one(path: Path, seen: int, kind: str, learned: Learned, known: dict, say, keeping: dict | None = None,
              tally: str | None = None, doing: Doing | None = None, tried_before: TriedBefore | None = None,
              attempts: AttemptBook | None = None):
    """Intention: one file tried with the ways in the order learned for its kind: (way, kept form, the bytes) for
    the smallest form that gives back the very bytes; (None, None, bytes) when no way is smaller than the file;
    (-1, None, bytes) when the smallest did not give the file back (said); None when the file changed or went while
    it was read (the next turn takes it). The ways tried are `keeping` (the warp's own compression inside - WARP3 A2);
    `known` gives the winner back to check it. `tally` (BUILD_LOG 2386): the name what is learned is kept under,
    when it is not the kind itself (a quick keeping is tallied apart, so the kind's seconds stay its mining's).
    `tried_before` (Andrew 2026-12-07 22:17): a way that already died on this writing of the file, or whose form did
    not give it back, is not tried again; a way whose form does not give it back now is noted so. `attempts`
    (Andrew 2026-12-07 22:30): every way that ran is written to the attempts book - its outcome, bytes and time."""
    kind = tally or kind
    try:
        raw = path.read_bytes()
        if path.stat().st_mtime_ns != int(seen):
            return None
    except OSError:  # fault: ok a file in use or gone now is the next turn's
        return None
    began = time.monotonic()
    hints = learned.hints(kind)
    tried, used, best, ran = {}, {}, None, []
    keeping = keeping if keeping is not None else keeping_ways()
    order = list(learned.order(kind, keeping))
    failed_before = tried_before.ways_failed(path, seen) if tried_before is not None else set()
    for at, (number, go) in enumerate(order):
        if number in failed_before:
            continue
        # Intention (BUILD_LOG 2404; found in 2398): a way drawn not to be tried is still tried while no way so far
        # has given a form SMALLER THAN THE FILE. Before, it was while no way had FITTED the file - and a way
        # "fits" by giving any form at all, however big, which the pieces book does for every file. So the first
        # way tried fitted, the ways the draw marked not-to-be-tried were skipped, nothing smaller was found, and
        # the file was noted "smallest in its own form" - a note that stands until the file is written again.
        # Measured: with a shifted draw, two pictures whose picture way wins were noted that way for good. With a
        # win in hand the skip stands: a smaller form is already kept, and the mining pass improves it later. With
        # nothing smaller in hand every way is tried, so "its own form is the smallest" is earned when it is said,
        # and the file is then left alone for good - a file nothing can shrink costs one full look, once.
        if not go and best is not None:
            continue
        if doing is not None:
            # Intention (BUILD_LOG 2565): said before the way runs - one way on a whole file has no clock inside.
            doing.way(number, at, len(order))
        way_began = time.monotonic()
        got = keeping[number].keep(raw, hints)
        if got is None:
            tried[number] = None
            ran.append([number, NO_FORM, 0, time.monotonic() - way_began])
            continue
        body, inside = got
        form = kept_form(number, body)
        tried[number] = len(form)
        ran.append([number, FORM, len(form), time.monotonic() - way_began])
        used[number] = inside
        if len(form) < len(raw) and (best is None or len(form) < len(best[1])):
            best = (number, form)
    winner = None
    if best is not None and given_back(best[1], known) == raw:
        winner = best[0]
    elif best is not None:
        say(f"  {path.name}: way {best[0]} did not give the very bytes back - kept as it is, and said")
        if tried_before is not None:
            tried_before.note(path, seen, best[0], NOT_BACK)
        for each in ran:
            each[1] = BOOK_NOT_BACK if each[0] == best[0] else each[1]
    if attempts is not None and ran:
        attempts.file(kind, len(raw))
        for number, outcome, out, seconds in ran:
            attempts.way(number, outcome, out, seconds)
    if not tried and failed_before:
        # Intention: every way it has was one that failed on this writing of the file - nothing was tried, so nothing
        # is learned or noted about its own form; it waits for the file or the keeping code to change.
        return None
    learned.noted(kind, tried, winner, len(raw), time.monotonic() - began, used)
    if best is not None and winner is None:
        return -1, None, raw
    if winner is not None:
        return winner, best[1], raw
    # Intention (BUILD_LOG 2404): nothing smaller was found, and by the draw above that means every way was tried -
    # so the file's own form IS the smallest, and saying so is earned.
    return None, None, raw


def file_back(state, name: str) -> bytes:
    """Intention: a kept file's very bytes from its form - checked against the sha256 it had when kept; a form that
    does not give it back is an error, never a guess."""
    began, collection = time.monotonic(), name.split("/", 1)[0] if "/" in name else "."
    packs = packs_of(state, collection)
    entry = packs.entry(name)
    if entry is None:
        raise KeyError(name)
    raw = given_back(packs.read(name))
    if hashlib.sha256(raw).hexdigest() != entry["sha"]:
        raise ValueError(f"{name}: its kept form does not give back the file it was kept from")
    # Intention (0345v): a thing brought back adds a little to the vault - the mine is told how long the reading took.
    from warp2.vault.mined.touch import touched
    touched(state, time.monotonic() - began, False)
    return raw
