# WARP3/projects/behemoth_eye/eye/hierarchy/kept_relations.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/kept_relations.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all hands
#              it to summary(); settle() after hierarchy.json is written);
#              eye/hierarchy/summary.py (side: a side's relations as a Raw);
#              eye/tests/test_hierarchy_relations_are_kept_when_nothing_moved.py.
#  Uses      : eye/hierarchy/summary.py (each_standing), eye/piece_json.py
#              (Raw, the member's bytes), eye/key_receipt.py (the earned
#              gap, the receipts), eye/concept_web_key.py (table_bytes, a
#              table's own bytes), warp2/record/kept_file.py (read_kept,
#              write_kept); stdlib hashlib, json, math, os, sys, pathlib.
#  Description:
#    A SIDE'S RELATIONS KEPT FROM THE LAST WRITE. Measured 2026-11-23
#    (state/models/eye/save_phases.jsonl): the "hierarchy" part took 88-114 s
#    of every save, and 452 MB of hierarchy.json's 454 MB is the concept
#    side's relations - every standing [a, b, value, shared], made again row
#    by row even when the relation book had not moved. Here each side's
#    relations get a key: the code that writes them (summary.py, this file,
#    piece_json.py), the names in order, and the three tables each_standing
#    reads (stands, value, shared) as held. When the key is the one kept AND
#    hierarchy.json is still the file written then (same size and time) AND
#    the kept stretch of it still has the same sha256, that stretch is
#    copied into the new file as it is. Otherwise the rows are made as before.
#    The same cross-check as the concept web (BUILD_LOG 2213): after
#    CHECK_EVERY - 1 copies on the same key the next save makes the rows in
#    full; bytes that come out different then mean the key missed an input,
#    said and kept in hierarchy_relations.key_misses.jsonl beside the file.
#    BUILD_LOG 2215 (Codex 580 / Muse 2262): the gap before a cross-check is
#    earned, not the set CHECK_EVERY (eye/key_receipt.py), and each side's
#    action and reason go in save_keys.jsonl once the file is written.
#    The tree, mixes, space, links and tasks are made every save, as before.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (BUILD_LOG 1574)
#    Keep everything: hierarchy.json is written whole every save; only the
#    work of making the same rows again is left out.
# ============================================================================
"""A side's relations in hierarchy.json, copied from the last write when nothing they are made from moved."""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path

from ..key_receipt import KeyReceipts, check_due, clean_after, gap
from ..piece_json import Raw, _whole

# Intention: the files whose code decides the relations' bytes; a change to any of them makes them again.
# Intention (BUILD_LOG 2931): relations/pair_rows.py decides which twos stand in a row, so it is a maker too.
_MAKERS = ("hierarchy/summary.py", "hierarchy/kept_relations.py", "piece_json.py", "relations/pair_rows.py")
# Intention: the tables each_standing reads.
_KINDS = ("stands", "value", "shared")
# Intention: how much of the old file is read at a time when it is checked and copied (4 MB).
CHUNK = 1 << 22


# Intention (BUILD_LOG 2810): how many relation rows go out as one piece when they are made (about 3 MB).
RUN = 50000


def _row_text(row, said: dict) -> str:
    """One relation row [a, b, value, shared] as json.dumps writes it, as text.

    Intention (BUILD_LOG 2810): a name's JSON is made once and kept in `said`; a finite number is written as
    json.dumps writes it (float repr); anything else (a NaN, an infinity, a row not of four) goes through json.dumps.
    """
    if len(row) != 4:
        return json.dumps(row, ensure_ascii=False)
    a, b, value, shared = row
    if not (type(value) is float and type(shared) is float and math.isfinite(value) and math.isfinite(shared)):
        return json.dumps(row, ensure_ascii=False)
    ja = said.get(a)
    if ja is None:
        ja = said[a] = json.dumps(a, ensure_ascii=False)
    jb = said.get(b)
    if jb is None:
        jb = said[b] = json.dumps(b, ensure_ascii=False)
    return f"[{ja}, {jb}, {value!r}, {shared!r}]"


def relations_key(book) -> str:
    """The key of one side's relations: its writers' code, names and the three tables. Intention: same key, same rows."""
    from ..concept_web_key import table_bytes
    taking = hashlib.sha256()

    def put(label: str, data: bytes) -> None:
        """Intention: one input, labelled and its length given, so two inputs never run together."""
        taking.update(f"{label}:{len(data)}:".encode("utf-8"))
        taking.update(data)

    here = Path(__file__).resolve().parent.parent
    for name in _MAKERS:
        try:
            put("code:" + name, (here / name).read_bytes())
        except OSError:
            put("code:" + name, b"missing")
    names = list(book.train.names)
    put("names", json.dumps(names, ensure_ascii=False).encode("utf-8"))
    if names:
        table = book.table()
        for kind in _KINDS:
            # Intention (BUILD_LOG 2931): a table held as its pairs is fingerprinted as held (table_bytes).
            said, data = table_bytes(table[kind])
            put(kind + ".shape", said.encode("utf-8"))
            put(kind, data)
    return taking.hexdigest()


def _stretch_sha(handle, start: int, length: int) -> str:
    """Intention: the sha256 of one stretch of an open file, read a chunk at a time."""
    taking = hashlib.sha256()
    handle.seek(start)
    left = length
    while left > 0:
        chunk = handle.read(min(CHUNK, left))
        if not chunk:
            break
        taking.update(chunk)
        left -= len(chunk)
    return taking.hexdigest() if left == 0 else ""


class KeptRelations:
    """Where each side's relations lie in the hierarchy.json last written, and under what key.

    Intention: a side's relations are copied only when the key is the same, the file is the one written with it,
    and the stretch still reads the same; anything else makes them again, as before.
    """

    def __init__(self, home) -> None:
        """Intention: the Eye's home; the record lives in hierarchy_relations.key.json beside hierarchy.json."""
        home = Path(home)
        self.source = home / "hierarchy.json"
        self.path = home / "hierarchy_relations.key.json"
        self.miss_path = home / "hierarchy_relations.key_misses.jsonl"
        self.kept = self._read()
        self.pending = {}
        # Intention: per side, "kept" (copied), "made" or "checked" (made as the cross-check) - for the save's log.
        self.how = {}
        # Intention (BUILD_LOG 2215): per side, what the receipt says - prior key, key, action, reason, moved.
        self.receipts = {}

    def _read(self) -> dict:
        """Intention: the kept record, or an empty one when there is none or it cannot be read (said)."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            kept = read_kept(self.path, None)
        except UnreadableKept as exc:  # fault: ok an unreadable record only means the relations are made again; said
            print(f"[WARP3] the hierarchy relations' key could not be read, so they are made again: {exc}",
                  file=sys.stderr, flush=True)
            return {}
        return kept if isinstance(kept, dict) else {}

    def _stat(self):
        """Intention: hierarchy.json's size and time, or None when it is not there."""
        if not self.source.is_file():
            return None
        s = self.source.stat()
        return [int(s.st_size), int(s.st_mtime_ns)]

    def of(self, side: str, book) -> Raw:
        """A side's relations as a Raw member of hierarchy.json. Intention: copied when nothing moved, else made."""
        key = relations_key(book)
        record = self.kept.get(side) if isinstance(self.kept.get(side), dict) else {}
        state = {"sha256": "", "moved": None}

        def told(start: int, length: int) -> None:
            """Intention: where this side's bytes went in the new file, kept until settle() binds it to that file."""
            how = self.how.get(side)
            skipped = int(record.get("skipped", 0)) + 1 if how == "kept" else 0
            clean = clean_after(record, how == "checked", bool(state["moved"]))
            self.pending[side] = {"key": key, "start": start, "length": length, "sha256": state["sha256"],
                                  "skipped": skipped, "clean": clean}

        return Raw(self._chunks(side, book, key, record, state), told)

    def _chunks(self, side: str, book, key: str, record: dict, state: dict):
        """Intention: the side's bytes - copied from the old file when it is safe, otherwise made row by row."""
        same = record.get("key") == key
        due = same and check_due(record)
        reason = "no key kept" if not record.get("key") else "key moved"
        if same and not due:
            reason = yield from self._copy(record)
            if not reason:
                self.how[side] = "kept"
                state["sha256"] = record["sha256"]
                self.receipts[side] = (record.get("key"), key, "kept", "same key, file and stretch", None)
                return
        self.how[side] = "checked" if due else "made"
        if due:
            reason = (f"cross-check due: same key, copied {record.get('skipped', 0)} saves against a gap of "
                      f"{gap(record.get('clean', 0))}")
        state["sha256"] = yield from self._made(book)
        if same and record.get("sha256") and state["sha256"] != record["sha256"]:
            self._missed(side, key)
        state["moved"] = bool(due and record.get("sha256") and state["sha256"] != record["sha256"])
        self.receipts[side] = (record.get("key"), key, self.how[side], reason, state["moved"] if due else None)

    def _copy(self, record: dict):
        """Intention: the kept stretch copied from hierarchy.json as it is; "" when it was, else (nothing given
        out) why not, in words - the file is not the one written with the record, or the stretch no longer reads
        the same."""
        try:
            handle = open(self.source, "rb")
        except OSError:  # fault: ok no old file only means the rows are made again
            return "no old file"
        with handle:
            s = os.fstat(handle.fileno())
            start, length = int(record.get("start", -1)), int(record.get("length", -1))
            if [int(s.st_size), int(s.st_mtime_ns)] != record.get("file"):
                return "file not the one written with the key"
            if start < 0 or length < 2 or start + length > s.st_size \
                    or _stretch_sha(handle, start, length) != record.get("sha256"):
                return "kept stretch no longer reads the same"
            handle.seek(start)
            left = length
            while left > 0:
                chunk = handle.read(min(CHUNK, left))
                left -= len(chunk)
                yield chunk
        return ""

    def _made(self, book):
        """Intention: the rows made as PieceJson writes a stream of them - "[", rows split by ", ", "]"; the sha256
        of all of it handed back. BUILD_LOG 2810 (save_phases.jsonl 2026-12-08 20:38Z: 21.4M pieces, "making"
        120.8 s of a 148 s hierarchy part): the rows come out in runs of RUN rows, one piece a run, each row's text
        made by _row_text; the bytes are the same as one json.dumps per row."""
        from .summary import each_standing
        taking = hashlib.sha256()
        said = {}
        first = True
        run = []
        piece = b"["
        taking.update(piece)
        yield piece
        for row in each_standing(book):
            run.append(_row_text(row, said))
            if len(run) >= RUN:
                piece = ((", " if not first else "") + ", ".join(run)).encode("utf-8")
                first, run = False, []
                taking.update(piece)
                yield piece
        if run:
            piece = ((", " if not first else "") + ", ".join(run)).encode("utf-8")
            taking.update(piece)
            yield piece
        piece = b"]"
        taking.update(piece)
        yield piece
        return taking.hexdigest()

    def settle(self) -> None:
        """Intention: the record bound to the hierarchy.json now on disk - called after it is written in place."""
        here = self._stat()
        if here is None or not self.pending:
            return
        from warp2.record.kept_file import write_kept
        record = {side: dict(entry, file=here) for side, entry in self.pending.items()}
        write_kept(self.path, record)
        receipts = KeyReceipts(self.source.parent)
        for side, (prior, key, action, reason, moved) in self.receipts.items():
            if side in record:
                receipts.add("hierarchy:" + side, prior, key, action, reason, record[side], moved)
        self.kept, self.pending, self.receipts = record, {}, {}

    def _missed(self, side: str, key: str) -> None:
        """Intention: a cross-check found a side's rows changed under the same key - one line kept, and said."""
        from datetime import datetime, timezone
        line = {"at": datetime.now(timezone.utc).isoformat(), "side": side, "key": key,
                "said": "the hierarchy relations came out different under the same key: the key misses an input"}
        with open(self.miss_path, "a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
        print(f"[WARP3] {line['said']} ({side}; kept in {self.miss_path.name})", file=sys.stderr, flush=True)
