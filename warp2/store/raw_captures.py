# WARP3/warp2/store/raw_captures.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/raw_captures.py
#  Used by   : projects/behemoth_eye/eye/in_flight_capture.py (each generation,
#              when it is published); `python -m warp2.store.raw_captures`
#              (the generations written before this, oldest kept as they were);
#              warp2/work/side/raw_capture_backlog.py (the same backlog, one
#              bounded batch a turn, as the Warp's own side step — `Turn`).
#  Uses      : warp2/store/store.py (assert_fact, current, payload, batch — the
#              KG's own writer: facts in tags, anything big in the evidence by
#              its digest), warp2/work/cadence.py (SHARE), warp2/work/memory_gate.py
#              (MIN_FREE_MB, free_commit_bytes — the runner's memory floor), warp2/util.py;
#              stdlib gzip, json, time, ctypes.
#  Description:
#    A cascade's raw capture generation, dehydrated into the KG: the generation
#    is a thing, `eye:cascade:<cascade id>:capture:<generation>`, contained by
#    its cascade `eye:cascade:<cascade id>`, with one fact for its manifest,
#    one for its tag summary and one per field of its records (`record:<field>`,
#    the field's JSON). The store keeps a small value in the tag itself and a
#    big one in the evidence by digest, as it does for every fact. Read back,
#    the facts give the generation's files byte for byte; only when they do is
#    the original compressed in place (compact_records.json → .gz, verified
#    again) — and every such change is written to state/archive/
#    raw_capture.dehydrated.jsonl with its path, sizes and SHA-256.
#  User intention (Andrew, 2026-11-01): "everything it makes should be
#    dehydrated when it makes it and put into the kg right then." "Things are
#    dehydrated into tags. It keeps everything but goes into that form." "the
#    exact knowledge should go into the kg in dehydrated tags and the original
#    should either be deleted or compressed depending on importance."
#    Andrew (2026-07-12, BUILD_LOG 160): "Working files do not get dehydrated
#    but all information is stored in the kg dehydrated." The evidence lane's
#    rule (warp2/record/evidence.py): nothing is deleted, content comes back
#    byte-identical, the same content stored twice costs once.
#    Importance: no reading of a capture's importance exists (captures have no
#    reader; resume_supported is false), so the original is COMPRESSED, never
#    deleted, here — as the cold store does with retired weights (warp2/models/
#    lifecycle/cold.py, Andrew 2026-09-23: "Compress the file and keep the
#    scores and have it get rid of the worst of those when it needs space").
# ============================================================================
from __future__ import annotations

import gzip
import json
import os
import sys
import time
from pathlib import Path

from warp2.util import now_iso, sha256_hex

KIND = "raw_capture"
RECORD = "record:"
LOG_NAME = "raw_capture.dehydrated.jsonl"


def cascade_subject(cascade_id: str) -> str:
    """Intention: the cascade as a KG thing, named as the Eye's other things are (`eye:<kind>:<name>`)."""
    return f"eye:cascade:{cascade_id}"


def capture_subject(cascade_id: str, generation: int) -> str:
    """Intention: one generation of a cascade's capture, inside its cascade's name."""
    return f"{cascade_subject(cascade_id)}:capture:{int(generation)}"


def _canonical(value) -> bytes:
    """Intention: the exact form the capture writer gives its files (in_flight_capture.capture_raw_generation)."""
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def fields_of(records) -> dict:
    """Each field of the records as its own JSON text — the knowledge, one fact per field.

    Intention: from the records themselves when the writer still holds them (no second parse of a file that may be
    a hundred megabytes), from the file's bytes otherwise. Records that are not a mapping are one field, "".
    """
    if isinstance(records, (bytes, bytearray)):
        records = json.loads(bytes(records).decode("utf-8"))
    if not isinstance(records, dict):
        return {"": _canonical(records).decode("utf-8")}
    return {str(name): _canonical(value).decode("utf-8") for name, value in records.items()}


def assemble(fields: dict) -> bytes:
    """The records' file, byte for byte, from its fields' texts — without parsing any of them.

    Intention: `json.dumps(..., sort_keys=True, separators=(",", ":"))` of a mapping is its keys in order, each
    key's JSON, a colon, and the value's own canonical JSON; so the parts put back together are the file.
    """
    if set(fields) == {""}:
        return fields[""].encode("utf-8")
    parts = [json.dumps(name).encode("utf-8") + b":" + fields[name].encode("utf-8") for name in sorted(fields)]
    return b"{" + b",".join(parts) + b"}"


def dehydrate(store, manifest_bytes: bytes, fields: dict, tag_bytes: bytes) -> str:
    """The generation's facts, written to the KG under one hold of the lane; returns its subject.

    Intention: the store decides where each value lives (in the tag, or in the
    evidence when it is a payload) — the same rule every fact goes by.
    """
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    cascade_id, generation = str(manifest["cascade_id"]), int(manifest["generation"])
    subject = capture_subject(cascade_id, generation)
    with store.batch():
        store.assert_fact(cascade_subject(cascade_id), "has", attr="kind", value="eye_cascade")
        store.assert_fact(cascade_subject(cascade_id), "contains", subject)
        store.assert_fact(subject, "has", attr="kind", value=KIND)
        store.assert_fact(subject, "has", attr="manifest", value=manifest_bytes.decode("utf-8"))
        store.assert_fact(subject, "has", attr="tag_summary", value=tag_bytes.decode("utf-8"))
        for name, text in fields.items():
            store.assert_fact(subject, "has", attr=RECORD + name, value=text)
    return subject


def rehydrate(store, subject: str) -> dict:
    """The generation's files back out of the KG: {"manifest", "records", "tag_summary"} as bytes.

    Intention: read through the store's own reader (`payload` fetches the
    evidence when the fact carries a digest, and the evidence checks it).
    """
    manifest = tags = None
    fields = {}
    for fact in store.current(subject=subject):
        attr = str(fact.get("attr") or "")
        if attr == "manifest":
            manifest = store.payload(fact)
        elif attr == "tag_summary":
            tags = store.payload(fact)
        elif attr.startswith(RECORD):
            fields[attr[len(RECORD):]] = store.payload(fact)
    if manifest is None or tags is None or not fields:
        raise KeyError(f"{subject} is not in the KG whole")
    return {"manifest": manifest.encode("utf-8"), "records": assemble(fields), "tag_summary": tags.encode("utf-8")}


def verified(store, subject: str, manifest_bytes: bytes, records_bytes: bytes, tag_bytes: bytes) -> bool:
    """Intention: exact — the KG gives back the same bytes, and the records the SHA-256 the manifest names."""
    back = rehydrate(store, subject)
    want = json.loads(manifest_bytes.decode("utf-8")).get("payloads", {}).get("compact_records", {}).get("sha256")
    return (back["manifest"] == manifest_bytes and back["tag_summary"] == tag_bytes
            and back["records"] == records_bytes and (not want or sha256_hex(back["records"]) == want))


def log_change(state: Path, row: dict) -> None:
    """Intention: every original compressed or let go, written down where it can be audited (one line each)."""
    path = Path(state) / "archive" / LOG_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"at": now_iso(), **row}, sort_keys=True) + "\n"
    with open(path, "a", encoding="utf-8") as out:
        out.write(line)


def compress_in_place(directory: Path, records_bytes: bytes) -> dict:
    """compact_records.json → compact_records.json.gz beside it, read back and checked before the plain file goes.

    Intention: the original is kept, smaller; it goes only after its
    compressed copy is shown to hold the same bytes.
    """
    directory = Path(directory)
    plain, packed = directory / "compact_records.json", directory / "compact_records.json.gz"
    tmp = directory / ".tmp_compact_records.json.gz"
    with open(tmp, "wb") as out:
        out.write(gzip.compress(records_bytes, compresslevel=6))
        out.flush()
        os.fsync(out.fileno())
    if gzip.decompress(tmp.read_bytes()) != records_bytes:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"compressed copy of {plain} does not read back the same")
    os.replace(tmp, packed)
    plain.unlink(missing_ok=True)
    return {"path": str(plain), "action": "compressed", "to": str(packed), "bytes": len(records_bytes),
            "bytes_after": packed.stat().st_size, "sha256": sha256_hex(records_bytes)}


def read_records(directory: Path) -> bytes | None:
    """Intention: a generation's records whether still plain or already compressed in place."""
    directory = Path(directory)
    plain, packed = directory / "compact_records.json", directory / "compact_records.json.gz"
    if plain.is_file():
        return plain.read_bytes()
    if packed.is_file():
        return gzip.decompress(packed.read_bytes())
    return None


def settle(store, state: Path, directory: Path, records=None) -> dict:
    """One published generation: dehydrated into the KG, read back exactly, and only then its original compressed.

    Intention: the same path for a generation just written and one written long
    ago (`records`: the writer's own records, when it still holds them). Returns what was done; nothing is changed
    on disk unless verified.
    """
    directory = Path(directory)
    manifest_bytes = (directory / "manifest.json").read_bytes()
    tag_bytes = (directory / "tag_summary.json").read_bytes()
    records_bytes = read_records(directory)
    if records_bytes is None:
        return {"path": str(directory), "done": "no records"}
    fields = fields_of(records if isinstance(records, (dict, list)) else records_bytes)
    subject = dehydrate(store, manifest_bytes, fields, tag_bytes)
    del fields
    if not verified(store, subject, manifest_bytes, records_bytes, tag_bytes):
        log_change(state, {"path": str(directory), "action": "kept", "why": "KG copy did not read back exactly",
                           "subject": subject})
        return {"path": str(directory), "done": "not verified", "subject": subject}
    row = {"path": str(directory), "done": "verified", "subject": subject, "bytes": len(records_bytes)}
    if (directory / "compact_records.json").is_file():
        change = compress_in_place(directory, records_bytes)
        change["subject"] = subject
        log_change(state, change)
        row.update(compressed=True, bytes_after=change["bytes_after"])
    return row


# -- the generations written before this ---------------------------------------


def _commit_free() -> int | None:
    """Intention: the commit memory free now (Windows), so a big generation waits rather than starve the runner."""
    if os.name != "nt":
        return None
    import ctypes

    class Status(ctypes.Structure):
        """Intention: the MEMORYSTATUSEX record Windows fills (GlobalMemoryStatusEx)."""
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total_phys", ctypes.c_ulonglong),
                    ("avail_phys", ctypes.c_ulonglong), ("total_page", ctypes.c_ulonglong),
                    ("avail_page", ctypes.c_ulonglong), ("total_virtual", ctypes.c_ulonglong),
                    ("avail_virtual", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]

    status = Status()
    status.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.avail_page)


def _peak() -> int:
    """Intention: this process's peak commit so far (Windows), to learn what a byte of records costs to read."""
    if os.name != "nt":
        import resource
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        """Intention: the PROCESS_MEMORY_COUNTERS_EX record Windows fills (GetProcessMemoryInfo)."""
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak_ws", ctypes.c_size_t),
                    ("ws", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
                    ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("pagefile", ctypes.c_size_t),
                    ("peak_pagefile", ctypes.c_size_t)]

    # Intention (BUILD_LOG 2429): THE TYPES ARE SAID HERE, ON THIS PROCESS'S OWN HANDLES. `ctypes.windll` is one
    # cache shared by every module in the process, so whoever touched kernel32 first decided what
    # GetCurrentProcess gives back - and the pseudo-handle it returns is -1, which as an unsigned number is
    # 18,446,744,073,709,551,615 and does not fit where ctypes then tries to put it. Measured 2026-11-29: the raw
    # capture backlog raised `ctypes.ArgumentError: argument 1: OverflowError: int too long to convert` in a test
    # run (and would in any process where another module had set those types), while the same code in the runner
    # worked - the worst kind of defect, one that depends on who else is in the room. Its own WinDLL handles with
    # its own types cannot be decided by anyone else.
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.argtypes = []
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise OSError(ctypes.get_last_error(), "Windows would not say this process's peak commit")
    return int(counters.peak_pagefile)


def _plain(entry) -> bool:
    """Intention: a generation folder still holding its plain original and its manifest."""
    parts = entry.name.split("_")
    return (entry.name.startswith("gen_") and len(parts) >= 3 and entry.is_dir()
            and (Path(entry.path) / "compact_records.json").is_file() and (Path(entry.path) / "manifest.json").is_file())


def has_backlog(archive: Path) -> bool:
    """Intention: whether any generation still waits, stopping at the first — so an empty backlog costs one listing."""
    try:
        with os.scandir(archive) as entries:
            return any(_plain(entry) for entry in entries)
    except OSError:
        return False


def backlog_order(archive: Path) -> list:
    """The generations still holding a plain original, in the order they are taken.

    Intention (Andrew, 2026-11-01, through Remy: the newest of each cascade first, since an older one's records are
    held in it): first the newest generation of every cascade, smallest first (so what a byte costs to read is learned
    cheaply); then the older ones, newest first.
    """
    gens = {}
    if not Path(archive).is_dir():
        return []
    for entry in Path(archive).iterdir():
        parts = entry.name.split("_")
        if not (entry.is_dir() and entry.name.startswith("gen_") and len(parts) >= 3):
            continue
        plain = entry / "compact_records.json"
        if not plain.is_file() or not (entry / "manifest.json").is_file():
            continue
        try:
            gens.setdefault(parts[2], []).append((int(parts[1]), plain.stat().st_size, entry))
        except (ValueError, OSError):
            continue
    newest, older = [], []
    for items in gens.values():
        items.sort()
        newest.append(items[-1])
        older.extend(items[:-1])
    newest.sort(key=lambda item: item[1])
    older.sort(key=lambda item: -item[0])
    return [(entry, size) for _, size, entry in newest + older]


# Intention: a generation the live capture wrote this recently is still its own to settle (in_flight_capture.py
# `_settle`); the backlog leaves it, so the two never compress one file at once.
LIVE_SECONDS = 600.0
# Intention: what reading a byte of records cost before anything was measured in this state (measured 2026-11-01 on
# the Windows box: a 36 MB generation took ~270 MB of commit to read, ~7.4 bytes a byte). Each batch keeps the
# largest it has seen (raw_capture.cost.json), so the guard only ever learns to be more careful.
FIRST_PER_BYTE = 7.4
COST_NAME = "raw_capture.cost.json"
# Intention: the smallest generation whose growth is read as cost per byte (below it the fixed part dominates).
SIZED_FROM = 8 * 2**20


class ReadCost:
    """What settling one generation is expected to take from commit memory: a fixed part plus a part per byte.

    Intention (BUILD_LOG 3059): the old guard kept ONE number, the largest growth-per-byte ever seen, and only let it
    rise. Growth on a settle is mostly fixed (the KG writer's own buffers, the first read in a fresh child), so one
    tiny generation turned that fixed part into 2,367,337 bytes a byte (kept since Dec 10, with no record of what
    it came from), and every generation since then has "needed" terabytes: 2,033 held back, none settled, against
    Andrew's "everything it makes should be dehydrated when it makes it" (2026-11-01). Now the two are kept apart:
    `fixed` is the largest growth any one settle has shown, whatever its size; `per_byte` is learned only from a
    generation big enough (SIZED_FROM) that its size, not the fixed part, is what grew. Both still only rise, so
    the guard still only learns to be more careful. A bare old ratio is kept in the file as `old_per_byte`, read
    by no one, never thrown away.
    """

    def __init__(self, fixed: float = 0.0, per_byte: float = FIRST_PER_BYTE, old_per_byte: float | None = None,
                 fixed_from: dict | None = None):
        """Intention: a cost with nothing measured yet is the first measured ratio and no fixed part."""
        self.fixed = float(fixed)
        self.per_byte = max(float(per_byte), FIRST_PER_BYTE)
        self.old_per_byte = old_per_byte
        # Intention (Muse 3975, BUILD_LOG 3060): where the fixed part came from (when, the generation's size, how much
        # it grew), so a freak growth that set it high shows on the face instead of hiding as the old ratio did.
        self.fixed_from = fixed_from

    def source(self) -> dict | str:
        """Intention: the fixed part's source for a receipt; said in words when it was never kept, never blank."""
        if self.fixed_from:
            return self.fixed_from
        if self.fixed <= 0:
            return "nothing measured yet"
        return "not kept (learned before BUILD_LOG 3060 kept its source)"

    @classmethod
    def load(cls, state: Path) -> "ReadCost":
        """Intention: the cost kept by the last batch (a later batch may run in another process)."""
        try:
            got = json.loads((Path(state) / "archive" / COST_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(got, dict):
            return cls()
        try:
            if "fixed" in got:
                return cls(got.get("fixed") or 0.0, got.get("per_byte") or FIRST_PER_BYTE, got.get("old_per_byte"),
                           got.get("fixed_from"))
            old = got.get("per_byte")
            return cls(old_per_byte=None if old is None else float(old))
        except (TypeError, ValueError):
            return cls()

    def need(self, size: int) -> float:
        """Intention: the commit memory settling `size` bytes of records is expected to take."""
        return self.fixed + self.per_byte * size

    def learn(self, size: int, grew: float) -> bool:
        """Intention: one settle's measured growth raises the fixed part, and the per-byte part only when big."""
        learned = False
        if grew > self.fixed:
            self.fixed, learned = float(grew), True
            self.fixed_from = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "size_bytes": int(size),
                               "grew_mb": round(grew / 2**20, 1)}
        if size >= SIZED_FROM and grew / size > self.per_byte:
            self.per_byte, learned = grew / size, True
        return learned

    def keep(self, state: Path) -> None:
        """Intention: the cost written for the next batch, the old ratio carried along unread."""
        path = Path(state) / "archive" / COST_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        row = {"fixed": round(self.fixed, 1), "per_byte": round(self.per_byte, 3)}
        if self.old_per_byte is not None:
            row["old_per_byte"] = self.old_per_byte
        if self.fixed_from:
            row["fixed_from"] = self.fixed_from
        tmp.write_text(json.dumps(row), encoding="utf-8")
        os.replace(tmp, path)


def _room_for(size: int, cost: ReadCost) -> bool:
    """Whether reading `size` bytes of records leaves the runner's memory floor free.

    Intention: the same floor the loop waits on between passes (warp2/work/memory_gate.py floor_bytes, against free
    commit): a generation whose reading would take the machine under it waits for a later batch.
    """
    from warp2.work.memory_gate import floor_bytes, free_commit_bytes
    free = free_commit_bytes()
    if free is None:
        free = _commit_free()
    if free is None:
        return True
    return free - cost.need(size) >= floor_bytes()


def _turn_counts(state: Path, order: list, done: int, waited: int) -> dict:
    """What a turn's receipt adds so movement can be told from a quiet hold or a moving total.

    Intention (Muse 3975, BUILD_LOG 3060): "left" alone can read as stuck while new generations arrive as fast as
    old ones settle, or as moving while the guard holds a growing share. So the receipt carries the waiting count at
    the start of the turn, the generations that arrived during it (listed now, not listed at the start), and how
    many were held back this turn with the reason in plain words.
    """
    before = {str(entry) for entry, _ in order}
    try:
        after = {str(entry) for entry, _ in backlog_order(Path(state) / "archive" / "raw_capture")}
        arrived = len(after - before)
    except OSError:
        arrived = "not counted (the archive could not be listed again)"
    return {"left_at_start": len(order), "arrived_during_turn": arrived, "held_back": waited,
            "held_back_why": ("not enough free memory above the floor to read them" if waited else "none held back")}


def batch(state: Path, seconds: float | None = None, limit: int | None = None, out=None, pace: bool = False,
          store=None) -> dict:
    """Settle one bounded batch of the generations written before this; what the batch did.

    Intention (Andrew, 2026-11-01: "have the warp itself do it"): one batch is one turn of the Warp's own side step
    (warp2/work/side/raw_capture_backlog.py). It stops at `seconds` or `limit`; a generation already settled has no
    plain original left and is never listed again (`backlog_order`); one the live capture may still be settling is
    left (LIVE_SECONDS); one whose reading would take the machine under its memory floor waits (`_room_for`). With
    `pace`, it sleeps after each generation its own cost × (1 − share) / share (the command line, run outside the
    Warp); inside the Warp the cadence spaces the turns instead.
    """
    from warp2.work.cadence import SHARE
    share = float(SHARE)
    state = Path(state)
    own = store is None
    if own:
        from warp2.store.store import Store, store_home
        store = Store(store_home(state), run="raw_capture_backlog")
    began, done, waited, failed, bytes_in, bytes_out, live = time.monotonic(), 0, 0, 0, 0, 0, 0
    cost, learned = ReadCost.load(state), False
    order = backlog_order(state / "archive" / "raw_capture")
    looked, smallest = 0, None
    from warp2.work.memory_gate import floor_bytes, free_commit_bytes
    free_at_start = free_commit_bytes()
    if free_at_start is None:
        free_at_start = _commit_free()
    try:
        for entry, size in order:
            if limit is not None and done >= limit:
                break
            if seconds is not None and time.monotonic() - began > seconds:
                break
            looked += 1
            try:
                if time.time() - (entry / "manifest.json").stat().st_mtime < LIVE_SECONDS:
                    live += 1
                    continue
            except OSError:
                continue
            if not _room_for(size, cost):
                waited += 1
                # Intention (Remy 2026-11-01): a batch that held everything back says how tight it was, so whether
                # the guard or the machine was the reason can be read from its receipt (04:50 and 06:44 held all 5114).
                smallest = size if smallest is None else min(smallest, size)
                continue
            start, peak_before = time.monotonic(), _peak()
            try:
                row = settle(store, state, entry)
            except Exception as exc:
                failed += 1
                if out:
                    out(f"failed {entry.name}: {type(exc).__name__}: {exc}")
                continue
            if size and cost.learn(size, max(0, _peak() - peak_before)):
                learned = True
            if row.get("done") == "verified":
                done += 1
                bytes_in += int(row.get("bytes") or 0)
                bytes_out += int(row.get("bytes_after") or 0)
            else:
                failed += 1
                if out:
                    out(f"{row.get('done')} {entry.name}")
            if pace:
                time.sleep((time.monotonic() - start) * (1.0 - share) / share)
    finally:
        if own:
            store.close()
    if learned:
        cost.keep(state)
    # Intention: a batch that settled nothing says so in the pathway's own words (pathway.py `_judged`: "nothing"
    # with its why), so its receipt reads worked: false — whether nothing was left or everything left had to wait.
    why = "" if done else ("no generation left to settle" if not order else
                           f"{waited} held back by the memory floor, {live} still the live capture's, {failed} failed")
    summary = {"did": "dehydrated" if done else "nothing", **({"why": why} if why else {}),
               "settled": done, "waited": waited, "live": live, "failed": failed,
               "left": max(0, len(order) - done), "bytes_before": bytes_in, "bytes_after": bytes_out,
               "per_byte": round(cost.per_byte, 3),
               "fixed_mb": round(cost.fixed / 2**20, 1), "fixed_from": cost.source(),
               **_turn_counts(state, order, done, waited),
               "seconds": round(time.monotonic() - began, 1)}
    if waited:
        summary.update({"free_commit_mb_at_start": None if free_at_start is None else int(free_at_start // 2**20),
                        "floor_mb": int(floor_bytes() // 2**20),
                        "smallest_waiting_mb": round((smallest or 0) / 2**20, 1),
                        "smallest_needs_mb": round(cost.need(smallest or 0) / 2**20, 1)})
    if out:
        out(json.dumps(summary))
    return summary


def backlog(state: Path, limit: int | None = None, seconds: float | None = None, out=print) -> dict:
    """Intention: the command line's run — batches paced by the cadence's share, outside the Warp."""
    return batch(state, seconds=seconds, limit=limit, out=out, pace=True)


class Turn:
    """One batch as a body the Warp's supervisor can run in a child process.

    Intention: only a path and two numbers, so it crosses a spawn on Windows; the child opens its own store and lets
    go of every byte it read when it ends, so the runner's memory is never the one that grows.
    """

    def __init__(self, state, seconds: float, limit: int | None = None) -> None:
        """Intention: the state folder and this turn's bounds."""
        self.state, self.seconds, self.limit = str(state), float(seconds), limit

    def __call__(self) -> dict:
        """Intention: run one batch and hand back what it did."""
        return {**batch(Path(self.state), seconds=self.seconds, limit=self.limit), "in_child": True}


def main(argv=None) -> int:
    """Intention: `python -m warp2.store.raw_captures STATE [--limit N] [--seconds S]`."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--seconds", type=float, default=None)
    args = parser.parse_args(argv)
    backlog(Path(args.state), args.limit, args.seconds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
