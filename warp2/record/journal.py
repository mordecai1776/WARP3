# WARP3/warp2/record/journal.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/journal.py
#  Used by   : warp2/record/pathway.py (the one writer), audits, and any reader
#              that wants to know what happened.
#  Uses      : warp2/record/chain.py (links entries), warp2/record/bounds.py
#              (keeps entries and their cost small), warp2/record/evidence.py
#              (holds anything too big to inline), warp2/record/slice.py
#              (traces artifact history), warp2/util.py,
#              warp2/tags/dehydrated/lane_source.py (closed segments held small,
#              BUILD_LOG 1503).
#  Description:
#    One lane of the record: an append-only, hash-chained JSONL file of entries,
#    rotated by size WITHOUT breaking the chain, where any value too big to be
#    a fact about what happened is stored in the evidence lane and referred to
#    by digest.
#  User intention (Andrew):
#    Lanes, not one log. WARP put everything in one journal (249 MB) and
#    everything else in one ledger (2.1 GB); the research on durable execution
#    is blunt that identity, conversation, execution, receipts and observability
#    are different records with different retentions. This file is the
#    EXECUTION lane and knows nothing about the others.
#    One writer per piece of state (Clean): the pathway serialises actions, so
#    this file assumes a single appender and does not pretend to arbitrate.
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path

from warp2.record import bounds, chain
from warp2.record.locks import Lock
from warp2.record.evidence import Evidence
from warp2.util import ensure_dir, now_iso

# Intention: when a live file is retired. With entries bounded above, 50 MB is
# a long history that is still tailable by a person. A setting, not a constant.
ROTATE_AFTER_BYTES = bounds._cap("WARP3_JOURNAL_ROTATE_BYTES", 50 * 1024 * 1024)

# How much a lane that could not be retired must GROW before the rename is
# tried again, as a share of the threshold itself. A share of the THRESHOLD and
# not of the current size, so the gap between attempts is the same whether the
# lane is at 50 MB or 500 — measured in bytes of real growth rather than in
# seconds, so the retry rate follows how fast the lane is actually written and
# needs no clock. At the default that is one attempt per 512 KB, roughly one
# per 700 facts at this store's measured cost.
RETRY_SHARE = 0.01

# The fields the journal owns. A caller that sets one of these is overwriting
# the record's own account of itself, so they are stripped from payloads.
_OWNED = ("seq", "ts", chain.PREV_FIELD, chain.HASH_FIELD)

# How much of the end of a lane to read when only the last entry is wanted.
# One entry is bounded well under this; the window grows if a line does not fit.
_TAIL_BYTES = 64 * 1024


# How much of the end of a file a tail reads at a time, and how far it will
# grow that before giving up and taking what it has.
TAIL_BYTES = 131072
TAIL_LIMIT = 8


def last_lines(path, count: int = 20, window: int = TAIL_BYTES) -> list:
    """The last `count` non-empty lines of a file, read FROM THE END.

    Intention: MEASURED, 2026-09-12. Andrew's execution lane was 20 MB and the
    cockpit re-read all of it every two seconds to show the last twenty-five
    actions — `read_text().splitlines()`, twenty-one thousand lines parsed and
    reversed, on the same machine whose vision reader was already timing out
    for want of a spare moment. `Journal.tail` said in its own docstring that
    it read backwards "without reading the whole lane", and then called
    `readlines()`.

    This seeks to the end and walks backwards a block at a time, growing the
    window only while it still needs more lines, so the cost is set by how much
    is asked for and not by how long the machine has been running.
    """
    want = max(1, int(count))
    lines = []
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            step = max(1024, int(window))
            read = 0
            for _ in range(TAIL_LIMIT):
                read = min(size, read + step)
                handle.seek(size - read)
                block = handle.read(read)
                whole = read >= size
                lines = block.split(b"\n")
                if not whole:
                    # the first line is very likely cut in half
                    lines = lines[1:]
                if len(lines) > want or whole:
                    break
                step *= 2
    except OSError:
        return []
    said = [one.decode("utf-8", "replace").strip() for one in lines]
    return [one for one in said if one][-want:]


def next_archive(archive_dir: Path, stem: str, held=()) -> Path:
    """The archive file a lane rotates into next: one past the HIGHEST index there.

    Intention (2026-10-09, check G4): the next name was the COUNT of archive
    files plus one, so one missing file made the next rotation take the name
    of the newest archive — overwritten on Linux, refused for good on Windows.
    BUILD_LOG 1565 (Andrew 2026-11-12 09:38: "The small form of the kg should
    be the only thing there"): `held` is the names of the segments held small.
    Once their originals are no longer in the archive folder the highest
    number is theirs, and a new segment must never take a number one of them
    has.
    """
    import re
    names = [p.name for p in Path(archive_dir).glob(f"{stem}-*.jsonl")] + [str(name) for name in held]
    found = [int(m.group(1)) for name in names
             if (m := re.fullmatch(re.escape(stem) + r"-(\d+)\.jsonl", name))]
    return Path(archive_dir) / f"{stem}-{(max(found) if found else 0) + 1:04d}.jsonl"

class Journal:
    """One append-only, hash-chained lane.

    Intention: the journal decides WHAT is written and where it goes; chain.py
    decides only that it cannot be quietly changed; bounds.py decides only what
    it costs. Three jobs, three files — so each can be tested for its own
    promise.
    """

    def __init__(self, path: Path, evidence: Evidence | None = None) -> None:
        """Intention: open the lane file and its archive folder and pick up the chain head and next number from the last entry."""
        self.path = Path(path)
        ensure_dir(self.path.parent)
        # Intention: the archive sits BESIDE the live file, in its own
        # directory, so "the current lane" is always one predictable filename
        # and a rotated file never becomes the thing readers tail by accident.
        self.archive_dir = ensure_dir(self.path.parent / "archive")
        self.evidence = evidence
        # Intention: WHAT THE LANE COULD NOT DO TO ITSELF, READABLE. Empty
        # means retirement is working; a filled dict is the one piece of
        # housekeeping this lane is failing at, with the reason the operating
        # system gave, so it shows up in a report rather than as a lane that
        # quietly never shrinks. `_rotation_refused_at` is the size it failed
        # at, which is what the growth-gradient retry is measured against.
        self.rotation_refused: dict = {}
        self._rotation_refused_at = 0
        last = self._last_entry()
        self._prev = chain.head(last)
        self._seq = int(last.get("seq", -1)) + 1 if last else 0

    # -- writing ------------------------------------------------------------

    def append(self, payload: dict) -> dict:
        """Record one thing that happened, and return the entry as stored.

        Intention: this is the only way anything enters the lane. Every entry
        gets its sequence, its clock reading, its link to the entry before it,
        and its own digest — none of which a caller may supply, because a record
        that lets its subject write its own provenance is not a record.
        """
        # ONE WRITER AT A TIME, ACROSS PROCESSES, AND THE CHAIN IS WHY.
        # Intention: two appends interleaving would not merely mix the order —
        # each entry's digest links to the one before it, so a second writer
        # that read `_prev` before the first wrote would produce a chain that
        # does not verify, and the corruption would look like tampering. The
        # lock is taken WITHOUT a deadline: this is short, it always finishes,
        # and giving up on it would lose the entry.
        with Lock(self.path, forever=True):
            self._catch_up()
            body = {key: value for key, value in dict(payload).items()
                    if key not in _OWNED}
            body = self._fit(body)
            body["seq"] = self._seq
            body["ts"] = now_iso()
            entry = chain.link(body, self._prev)
            self._rotate_if_needed()
            line = json.dumps(entry, sort_keys=True, separators=(",", ":"),
                              default=repr)
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
                handle.flush()
                # Intention: ONE DISK SYNC PER BATCH, NOT PER LINE, when a
                # writer holding the lane for many facts asks for it
                # (Store.batch). The line is flushed to the operating system
                # either way, so a crash of this process loses nothing; only
                # the sync to the platter waits for `sync_now`, a second or two.
                if getattr(self, "sync_later", False):
                    self._unsynced = True
                else:
                    os.fsync(handle.fileno())
            # Intention (BUILD_LOG 2399): THE LINE AS IT WAS WRITTEN, for a reader of this lane that keeps its own
            # form of it (warp2/tags/dehydrated/live_small.py writes the KG's live segment small as each line goes
            # in). Kept rather than built again by the caller, so there is one place that says what a line is.
            # The name is not `_last_line`: this class already has a method of that name, which reads the last line
            # of the file back - and a value of that name hid it (TypeError: 'bytes' object is not callable).
            self._line_written = (line + "\n").encode("utf-8")
            self._prev = chain.head(entry)
            self._seq += 1
            # Intention: WE KNOW WHAT WE JUST WROTE. Without this the next
            # append sees a file that has grown — because this append grew it —
            # and re-reads the tail to learn what it already knows. Taken from
            # a stat rather than from the bytes written, because a rotation may
            # have just moved the file out from under this size.
            try:
                self._seen_bytes = self.path.stat().st_size
            except OSError:
                self._seen_bytes = -1
            return entry

    # Intention: ANOTHER PROCESS MAY HAVE APPENDED SINCE THIS ONE LAST LOOKED.
    # Under the lock, before linking, the tail is re-read — because `_prev` and
    # `_seq` are this process's memory of a file that two processes share, and
    # memory of a shared thing is a guess until it is checked. Cheap: it reads
    # only the last line, and only when the file has grown.
    def _catch_up(self) -> None:
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size == getattr(self, "_seen_bytes", -1):
            return
        last = self._last_line(size)
        self._seen_bytes = size
        if last is None:
            return
        try:
            entry = json.loads(last)
        except ValueError:
            return
        head = chain.head(entry)
        if head and head != self._prev:
            self._prev = head
            try:
                self._seq = int(entry.get("seq", self._seq)) + 1
            except (TypeError, ValueError):
                pass

    # Intention: HOW MANY ENTRIES, WITHOUT PARSING ONE. `_match_view_to_lane`
    # already asks for this — `self.lane.count() if hasattr(self.lane, "count")`
    # — and no lane had it, so it fell back to parsing every entry in every
    # file to count them: 1.3 s of the 7.7 s a Loop takes to build, on every
    # command, for a number. An entry is one line, so the lines are the count.
    def count(self) -> int:
        total = 0
        for path in self.files():
            if self._from_small(path):
                total += self._small().entries(path)
                continue
            try:
                with open(path, "rb") as handle:
                    while True:
                        block = handle.read(1024 * 1024)
                        if not block:
                            break
                        total += block.count(b"\n")
            except OSError:
                continue
        return total

    # Intention: THE LAST LINE, WITHOUT READING THE WHOLE LANE. The note above
    # has always said this is cheap because "it reads only the last line" — and
    # it did read only the last line, by iterating every line in the file to
    # reach it. MEASURED 2026-09-04 on the 33 MB live lane: 26 ms per append,
    # 11.6 s of the 24 s a Loop takes to build, and every fact the system
    # writes pays it — an index pass that states 5,558 facts spends about two
    # and a half minutes doing nothing but re-reading what it has just written.
    #
    # Read backwards from the end instead. The window grows if the tail does
    # not contain a whole line, so a long entry is still found; the file always
    # ends in a newline, so the last non-empty piece is a complete line.
    def _last_line(self, size: int) -> str | None:
        window = _TAIL_BYTES
        while True:
            start = max(0, size - window)
            try:
                with open(self.path, "rb") as handle:
                    handle.seek(start)
                    block = handle.read()
            except OSError:
                return None
            lines = [line for line in block.split(b"\n") if line.strip()]
            if lines and (start == 0 or len(lines) > 1):
                return lines[-1].decode("utf-8", "replace")
            if start == 0:
                return None
            window *= 4

    # Intention: make an entry small enough to belong in the lane WITHOUT losing
    # anything. Values that are payloads go to the evidence lane and leave a
    # reference; if the entry is still over the ceiling because it has many
    # legal-sized fields, the WHOLE original payload is preserved in evidence
    # and the entry says which fields it had to drop. Nothing is ever silently
    # thinned — the record says what it did to itself.
    def _fit(self, body: dict) -> dict:
        fitted: dict = {}
        for key, value in body.items():
            if isinstance(value, (dict, list, tuple, str, bytes)) and bounds.is_payload(value):
                fitted[key] = self._offload(value)
            else:
                fitted[key] = value
        if self._entry_bytes(fitted) <= bounds.MAX_ENTRY_BYTES:
            return fitted
        overflow = self._offload(body)
        kept: dict = {}
        dropped: list[str] = []
        for key in sorted(fitted, key=lambda k: self._entry_bytes({k: fitted[k]})):
            candidate = dict(kept)
            candidate[key] = fitted[key]
            if self._entry_bytes(candidate) <= bounds.MAX_ENTRY_BYTES // 2:
                kept = candidate
            else:
                dropped.append(key)
        kept["overflow"] = overflow
        kept["dropped"] = sorted(dropped)
        return kept

    # Intention: one way to put a value out of line. With an evidence lane the
    # entry carries a verifiable address; without one it carries the condensed
    # stand-in, so a journal still works standalone (tests, tools, a first boot)
    # instead of requiring a store to exist before anything can be recorded.
    def _offload(self, value: object) -> dict:
        if self.evidence is not None:
            return self.evidence.reference(value, bounds.PREVIEW_CHARS)
        return bounds.condense(value)

    @staticmethod
    def _entry_bytes(body: dict) -> int:
        """Intention: how many bytes this entry body takes once encoded, used to fit entries under the size cap."""
        raw, _ = bounds.encode_capped(body, bounds.MAX_ENTRY_BYTES * 4)
        return len(raw)

    def sync_now(self) -> None:
        """Intention: put on the disk what a batch flushed but did not sync yet; nothing to do when nothing waits."""
        if not getattr(self, "_unsynced", False):
            return
        try:
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.flush()
                os.fsync(handle.fileno())
        except OSError:
            return
        self._unsynced = False

    # Intention: retire the live file by SIZE, and keep the chain running across
    # the boundary — the first entry of the new file still points at the last
    # entry of the old one, so a rotation is invisible to verification. WARP
    # rotated on a stem that itself contained the rotation marker and produced
    # names nine rotations deep; the index lives in the archive filename here
    # and the live name never changes.
    def _rotate_if_needed(self) -> None:
        if not self.path.exists() or self.path.stat().st_size < ROTATE_AFTER_BYTES:
            return
        # Intention: a file set into the archive leaves with every line synced.
        self.sync_now()
        size = self.path.stat().st_size
        # Intention: A REFUSED ROTATION IS NOT RETRIED ON EVERY APPEND. Growth
        # is the clock, not a timer — the next attempt is due when the file has
        # grown by another RETRY_SHARE of itself, so a lane nobody can rotate
        # costs one failed rename per half-megabyte instead of one per fact.
        refused_at = getattr(self, "_rotation_refused_at", 0)
        if refused_at and size < refused_at + ROTATE_AFTER_BYTES * RETRY_SHARE:
            return
        try:
            self.archive_dir.mkdir(parents=True, exist_ok=True)   # it may hold nothing once the small form is all there is
            self.path.rename(next_archive(self.archive_dir, self.path.stem, self._small().names(self.path.stem)))
            # Intention (BUILD_LOG 2399): the segment that was open has closed, said for a reader of this lane that
            # keeps its own form of the open segment (warp2/tags/dehydrated/live_small.py) and must start again.
            # (BUILD_LOG 2402) And WHAT IT CLOSED AS, so that reader can set its form aside under that name for the
            # upkeep to keep instead of writing the closed segment small all over again.
            self._rotated = True
            self._rotated_to = sorted(self.archive_dir.glob(f"{self.path.stem}-*.jsonl"))[-1].name
        except OSError as refusal:
            # Intention: HOUSEKEEPING MAY NOT END A RUN. Measured 2026-08-31:
            # the fact lane crossed 50 MB on a OneDrive-backed tree and the
            # rename came back `WinError 32, the process cannot access the file
            # because it is being used by another process` — the sync client
            # holding a file it did not write. That exception left the append
            # it was tidying up for, ended a 48-hour sitting mid-pass, and
            # would have ended every later one within a single fact, because
            # the lane stays over the threshold forever. Retiring an old file
            # is not what the caller asked for; losing the entry is the only
            # real failure available here, and this is the line that refuses
            # it. The lane keeps growing and SAYS SO rather than stopping.
            self._rotation_refused_at = size
            self.rotation_refused = {
                "at_bytes": size, "why": f"{type(refusal).__name__}: {refusal}",
                "when": now_iso()}
            return
        self._rotation_refused_at = 0
        self.rotation_refused = {}

    # -- reading ------------------------------------------------------------

    # Intention: the files of this lane in the order they were written, so a
    # reader sees one continuous history rather than a live file and a pile.
    def files(self) -> list[Path]:
        archived = set(self.archive_dir.glob(f"{self.path.stem}-*.jsonl"))
        # Intention (Andrew, 2026-11-10 20:00: "get everything ... working on the dehydrated forms"; BUILD_LOG 1503):
        # a closed segment held small whose original is not on disk is still part of the lane, read from its
        # small form (warp2/tags/dehydrated/lane_source.py).
        archived |= {self.archive_dir / name for name in self._small().names(self.path.stem)}
        return sorted(archived, key=lambda path: path.name) + ([self.path] if self.path.exists() else [])

    def _small(self):
        """Intention (BUILD_LOG 1503): this lane's closed segments held small, read once and kept."""
        if getattr(self, "_small_source", None) is None:
            from warp2.tags.dehydrated.lane_source import LaneSource
            self._small_source = LaneSource(self.path.parent)
        return self._small_source

    def handed_on(self) -> dict:
        """Intention (BUILD_LOG 1601c): how this process has been handed this lane's entries from the small form -
        as text lines, as whole entries rebuilt, or in their dehydrated form (lane_source.py)."""
        return self._small().handed_on()

    def _from_small(self, path: Path) -> bool:
        """Intention (BUILD_LOG 1503): whether this file is read from its small form. BUILD_LOG 1565 (Andrew
        2026-11-12 09:35: "do the kg first and get it working"; 2026-11-10 20:00: "everything ... working on the
        dehydrated forms"): a segment held small is read from there FIRST, whether or not its original is still on
        disk - until now the original was read while it was there, so the warp never worked from the small form at
        all. The originals are left where they are, unread."""
        return self._small().holds(path)

    def _lines_of(self, path: Path):
        """Intention (BUILD_LOG 1503): one file's lines as text, from the file or, when it is held small, from there."""
        if self._from_small(path):
            yield from self._small().lines(path)
            return
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            yield from handle

    def _last_of(self, path: Path) -> str:
        """Intention (BUILD_LOG 1503): one file's last line, read from the end, or - held small - the last line its
        small form keeps (BUILD_LOG 1565: kept once, not found by reading the whole segment)."""
        if self._from_small(path):
            return self._small().last(path)
        return _last_line(path)

    def _entries_of(self, path: Path):
        """Intention (BUILD_LOG 1565): one file's entries. Held small, they come as the entries themselves - no line
        is written out and taken apart again; a line that is not one of the lane's entries, and every line of a file
        read as it is, is handed on as text for the caller to take."""
        if self._from_small(path):
            yield from self._small().read(path)
            return
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            yield from handle

    def entries_after(self, seq: int):
        """Read a missing suffix, skipping archived files older than the checkpoint."""
        for path in self.files():
            last = json.loads(self._last_of(path) or "{}")
            if int(last.get("seq", -1)) <= seq:
                continue
            for line in self._entries_of(path):
                if isinstance(line, dict):
                    entry = line
                elif line.strip():
                    entry = json.loads(line)
                else:
                    continue
                if int(entry.get("seq", -1)) > seq:
                    yield entry

    def entries(self):
        """Every well-formed entry, oldest first, one line in memory at a time.

        Intention: a reader must never need to hold the whole lane. WARP's first
        GUI froze parsing an 89 MB file on the UI thread, and its graph loader
        hit MemoryError at 177 MB; streaming is the shape that does not have
        that failure.
        """
        for path in self.files():
            for line in self._entries_of(path):
                if isinstance(line, dict):
                    yield line
                    continue
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    # A torn last line is a real thing after a hard kill.
                    # It is reported by verify(), not silently skipped here.
                    yield {"malformed": line[:200]}

    def tail(self, count: int = 20) -> list:
        """The last `count` entries, without reading the whole lane.

        Intention: reading backwards from the end of the newest file, and only
        stepping to an older one when the newest cannot supply enough. A tail
        that streams the entire history to find its last twenty lines is the
        thing `verify_tail` exists to avoid.
        """
        want = max(1, int(count))
        found: list = []
        for path in reversed(self.files()):
            # Intention: AND IT NOW DOES WHAT IT SAYS. This called
            # `readlines()` — the whole file — under a docstring promising it
            # did not. See `last_lines` above for what that cost.
            tail = ([line.strip() for line in self._small().lines(path) if line.strip()][-want:]
                    if self._from_small(path) else last_lines(path, want))
            for line in reversed(tail):
                try:
                    found.append(json.loads(line))
                except ValueError:
                    continue
                if len(found) >= want:
                    break
            if len(found) >= want:
                break
        return list(reversed(found))

    def verify_tail(self, count: int = 20) -> dict:
        """Verify the last `count` entries, AND SAY THAT IS ALL IT DID.

        Intention: LIVE FINDING IN WARP, 2026-08-08. The read model the console
        and the cockpit displayed returned a **hard-coded** `{"ok": True}`. It
        never called verify at all. So the one surface reporting whether the
        tamper-evident record was intact was a constant, and would have shown a
        green chain over a broken one forever — the observer snapshot from
        Andrew's run has `verify: {ok: True}`, computed by nobody.

        Verifying the whole lane rescans every file, which is why the constant
        was tempting on a refresh. So this checks what it can afford to and is
        explicit about the boundary: `scope` says "tail", and tampering EARLIER
        in the file is out of scope and says so. **An honest partial answer, not
        a confident whole one.**
        """
        entries = self.tail(count)
        # Intention: the first entry of a tail links to one this check did not
        # read, so `None` says "start from whatever it claims". Requiring
        # genesis here would report every healthy lane as broken — which the
        # first version of this did.
        report = chain.verify(entries, previous=None)
        report["scope"] = "tail"
        report["checked"] = len(entries)
        report["says"] = (f"the last {len(entries)} entries link correctly; "
                          f"anything earlier was not read")
        if not report["ok"] and report.get("at") is not None:
            report["says"] = (f"the chain breaks {report['at']} entries into the "
                              f"last {len(entries)}")
        return report

    def verify(self) -> dict:
        """Is this lane intact, and if not, where does it first stop being.

        Intention: an index and a filename, because "the journal is broken" is
        not actionable and "entry 412, in journal-0003.jsonl" is.
        """
        report = chain.verify(self.entries())
        report["scope"] = "whole"
        if report["ok"]:
            return report
        report["file"] = str(self._file_of(report["at"]))
        return report


    def _file_of(self, index: int) -> Path:
        """Intention: which lane file holds the entry at this position, so verify can name the broken file."""
        seen = 0
        for path in self.files():
            for line in self._lines_of(path):
                if line.strip():
                    if seen == index:
                        return path
                    seen += 1
        return self.path

    # Intention: the last entry, read from the end rather than by walking the
    # file, because opening a lane must cost the same whether it holds ten
    # entries or ten million.
    def _last_entry(self) -> dict:
        # Intention: THE LIVE FILE FIRST, WITHOUT LISTING THE ARCHIVE. Every
        # fact written asks for the lane's last entry, and `files()` globs the
        # archive folder to answer — measured 2026-09-18 at about 6 ms a write
        # on the OneDrive tree, for an answer that is in the live file unless
        # it has just rotated. Same answer; the archive is read only when the
        # live file has nothing.
        if self.path.exists():
            line = _last_line(self.path)
            if line:
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    pass
        for path in reversed(self.files()):
            line = self._last_of(path)
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
        return {}

    # Intention: the lane's own weight, so growth is a number that can be
    # watched rather than discovered.
    def weight(self) -> dict:
        files = self.files()
        return {
            "files": len(files),
            "bytes": sum(self._small().size(p) if self._from_small(p) else p.stat().st_size for p in files),
            "next_seq": self._seq,
        }


# Intention: read the final line of a file without reading the file. Walks
# backwards in small blocks; used on every open, which is why it may not be
# linear in file size.
def _last_line(path: Path, block: int = 4096) -> str:
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    if size == 0:
        return ""
    with open(path, "rb") as handle:
        tail = b""
        offset = size
        while offset > 0:
            step = min(block, offset)
            offset -= step
            handle.seek(offset)
            tail = handle.read(step) + tail
            lines = [chunk for chunk in tail.split(b"\n") if chunk.strip()]
            if len(lines) >= 1 and (offset == 0 or len(lines) > 1):
                return lines[-1].decode("utf-8", "replace")
    return ""
