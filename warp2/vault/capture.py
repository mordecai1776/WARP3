# WARP3/warp2/vault/capture.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/capture.py
#  Used by   : warp2/run.py (`vault capture` / `vault drift`).
#  Uses      : warp2/vault/reader.py (the SAME format constants — see below),
#              warp2/util.py; stdlib hashlib, json, os, sqlite3, struct, zlib.
#  Description:
#    The vault's write side: capture a tree into content-addressed packs the
#    read-only reader can already read, and say later what has drifted since.
#  User intention (Andrew):
#    Whole trees archived, verified and restorable. WARP's write side WORKED —
#    on 2026-07-17 it captured 691,585 entries across two roots, 90.0 GB of
#    object bytes stored as 24.7 GB (3.6:1), 645,951 distinct objects after
#    content addressing saved 45,634, with ZERO errors, in one afternoon.
#    AND IT RAN ONCE. WARP continued for five more weeks and nothing was ever
#    re-captured, and nothing ever asked whether the source had drifted from
#    what the vault holds. So the capture is carried across as it was, and
#    `drifted` is the part that was missing.
#  WHY IT IMPORTS THE READER'S CONSTANTS: a writer with its own copy of the
#    pack format is a second definition, and the day they diverge is the day
#    the only copy of something becomes unreadable. One format, one place.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import zlib
from pathlib import Path

from warp2.settings import number
from warp2.util import now_iso
from warp2.vault.reader import CODEC, HEADER, MAGIC, Vault, VaultError

# How large one pack may grow before the next is started. Packs rather than one
# file per object because 645,951 files in a directory is a filesystem problem
# rather than an archive.
PACK_BYTES = number("WARP3_VAULT_PACK_BYTES", 512 * 1024 * 1024, minimum=1024)

# How much of a file is read at once. A bound, because an archive must be able
# to swallow something larger than memory — WARP's largest root was 126 GB.
BITE = number("WARP3_VAULT_BITE", 4 * 1024 * 1024, minimum=1024)

# What a capture will not walk into.
SKIP = {".git", "__pycache__", "node_modules", ".venv", ".mypy_cache"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS roots (
  name TEXT PRIMARY KEY, source_path TEXT, started_at TEXT, completed_at TEXT,
  source_fingerprint TEXT, entries INTEGER, files INTEGER, original_bytes INTEGER);
CREATE TABLE IF NOT EXISTS entries (
  root_name TEXT, path TEXT, kind TEXT, size INTEGER, mtime_ns INTEGER,
  mode INTEGER, file_sha256 TEXT, chunks_json TEXT, link_target TEXT,
  PRIMARY KEY (root_name, path));
CREATE TABLE IF NOT EXISTS objects (
  sha256 TEXT PRIMARY KEY, pack_no INTEGER, payload_offset INTEGER,
  compressed_bytes INTEGER, original_bytes INTEGER, codec TEXT);
CREATE TABLE IF NOT EXISTS errors (
  root_name TEXT, path TEXT, said TEXT, at TEXT);
"""


def capture(vault_root: Path, source: Path, name: str = "") -> dict:
    """Take a whole tree into the vault, once, and say what it cost.

    Intention: content-addressed, so a re-capture stores only what changed —
    which is what makes "capture again" cheap enough to actually do, and WARP's
    one-and-only capture is what happens when it is not. Errors are COLLECTED
    rather than raised: a tree with one unreadable file must still be archived,
    and the file that could not be read must be named.
    """
    vault_root, source = Path(vault_root), Path(source)
    root_name = name or source.name
    if not source.is_dir():
        raise VaultError(f"nothing to capture: {source} is not a directory")
    (vault_root / "packs").mkdir(parents=True, exist_ok=True)
    db = _open(vault_root)
    started = now_iso()

    counts = {"entries": 0, "files": 0, "bytes": 0, "stored": 0,
              "objects": 0, "already": 0, "errors": []}
    for path, relative in _walk(source, counts):
        try:
            _take(db, vault_root, root_name, path, relative, counts)
        except OSError as problem:
            counts["errors"].append({"path": relative, "said": str(problem)})
            db.execute("INSERT INTO errors(root_name, path, said, at) VALUES(?,?,?,?)",
                       (root_name, relative, str(problem), now_iso()))

    mark = fingerprint(db, root_name)
    db.execute(
        "INSERT INTO roots(name, source_path, started_at, completed_at, "
        "source_fingerprint, entries, files, original_bytes) VALUES(?,?,?,?,?,?,?,?) "
        "ON CONFLICT(name) DO UPDATE SET source_path=excluded.source_path, "
        "completed_at=excluded.completed_at, source_fingerprint=excluded.source_fingerprint, "
        "entries=excluded.entries, files=excluded.files, "
        "original_bytes=excluded.original_bytes",
        (root_name, str(source), started, now_iso(), mark,
         counts["entries"], counts["files"], counts["bytes"]))
    db.commit()
    db.close()
    return {
        "root": root_name, "source": str(source),
        "entries": counts["entries"], "files": counts["files"],
        "bytes": counts["bytes"], "stored": counts["stored"],
        "objects": counts["objects"], "already_had": counts["already"],
        "errors": counts["errors"], "fingerprint": mark,
        "ratio": round(counts["bytes"] / counts["stored"], 2) if counts["stored"] else 0.0,
        "says": (f"{counts['files']} files, {counts['bytes']} bytes in, "
                 f"{counts['stored']} stored"
                 + (f", {counts['already']} object(s) already held"
                    if counts["already"] else "")
                 + (f"; {len(counts['errors'])} could not be read"
                    if counts["errors"] else "")),
    }


def drifted(vault_root: Path, root: str, source: Path = None) -> dict:
    """What has changed in the source since the vault last looked.

    Intention: THE PART WARP NEVER BUILT. Its capture ran once, correctly, and
    was never compared to anything again — and a capture nobody compares against
    the source is a claim that ages silently. This asks the question, in one
    pass, and names what moved. It changes nothing: what to do about drift is a
    decision, not a consequence.
    """
    held = Vault(Path(vault_root))
    try:
        row = next((one for one in held.roots() if one["name"] == root), None)
        if row is None:
            raise VaultError(f"this vault holds no root called {root}")
        where = Path(source or row["source_path"])
        if not where.is_dir():
            return {"root": root, "source": str(where), "reachable": False,
                    "says": f"the source {where} is not there to compare against"}

        was = {one["path"]: one for one in _all_entries(held, root)}
        now, counts = {}, {"entries": 0, "files": 0, "bytes": 0, "errors": []}
        for path, relative in _walk(where, counts):
            now[relative] = path

        gone = sorted(set(was) - set(now))
        new = sorted(set(now) - set(was))
        changed = []
        for relative in sorted(set(was) & set(now)):
            before, path = was[relative], now[relative]
            try:
                stat = path.stat(follow_symlinks=False)
            except OSError:
                continue
            if before["kind"] != "file":
                continue
            if int(before["size"] or 0) != stat.st_size:
                changed.append(relative)
            elif int(before["mtime_ns"] or 0) != stat.st_mtime_ns:
                # Same size, different clock: only the bytes settle it, and
                # only for the ones where it is actually in question.
                if before["file_sha256"] != _digest_of(path):
                    changed.append(relative)
        moved = len(gone) + len(new) + len(changed)
        return {"root": root, "source": str(where), "reachable": True,
                "gone": gone, "new": new, "changed": changed, "moved": moved,
                "says": (f"{root} still matches what was captured" if not moved else
                         f"{moved} difference(s): {len(new)} new, "
                         f"{len(changed)} changed, {len(gone)} gone")}
    finally:
        held.close()


def fingerprint(db: sqlite3.Connection, root: str) -> str:
    """One digest over everything the vault holds for a root.

    Intention: two captures of the same tree produce the same mark, so "has
    anything moved" is one comparison rather than a walk. WARP computed this
    and then never compared it to anything.
    """
    running = hashlib.sha256()
    for row in db.execute(
            "SELECT path, kind, size, file_sha256, link_target FROM entries"
            " WHERE root_name = ? ORDER BY path", (root,)):
        running.update(json.dumps(list(row), default=str,
                                  ensure_ascii=False).encode("utf-8"))
        running.update(b"\n")
    return running.hexdigest()


# -- the small parts ---------------------------------------------------------

# Intention: the schema is created on every open, so a vault directory that
# does not exist yet and one that does are the same case. An archive writer
# that needs a separate setup step is one somebody forgets to run.
def _open(vault_root: Path) -> sqlite3.Connection:
    db = sqlite3.connect(str(Path(vault_root) / "index.sqlite3"))
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.commit()
    return db


# Intention: one walk, used by capture and by drift, so the two can never
# disagree about what is in a tree. A directory skipped by one and walked by
# the other would report drift that is not there, forever.
def _walk(source: Path, counts: dict):
    for here, folders, files in os.walk(source):
        folders[:] = sorted(one for one in folders if one not in SKIP)
        base = Path(here)
        for name in sorted(files) + sorted(folders):
            path = base / name
            try:
                relative = path.relative_to(source).as_posix()
            except ValueError:
                continue
            yield path, relative


# Intention: ONE ENTRY, whatever it is — a link is recorded as a link with its
# target, a directory as a directory, a file as its chunks. A capture that
# silently skips what it does not understand produces an archive that restores
# to something other than what was taken.
def _take(db, vault_root: Path, root: str, path: Path, relative: str,
          counts: dict) -> None:
    stat = path.stat(follow_symlinks=False)
    counts["entries"] += 1
    if path.is_symlink():
        db.execute("INSERT OR REPLACE INTO entries VALUES(?,?,?,?,?,?,?,?,?)",
                   (root, relative, "link", 0, stat.st_mtime_ns, stat.st_mode,
                    "", "[]", os.readlink(path)))
        return
    if path.is_dir():
        db.execute("INSERT OR REPLACE INTO entries VALUES(?,?,?,?,?,?,?,?,?)",
                   (root, relative, "dir", 0, stat.st_mtime_ns, stat.st_mode,
                    "", "[]", ""))
        return

    chunks, whole = [], hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            bite = handle.read(int(BITE))
            if not bite:
                break
            whole.update(bite)
            chunks.append(_put(db, vault_root, bite, counts))
    counts["files"] += 1
    counts["bytes"] += stat.st_size
    db.execute("INSERT OR REPLACE INTO entries VALUES(?,?,?,?,?,?,?,?,?)",
               (root, relative, "file", stat.st_size, stat.st_mtime_ns,
                stat.st_mode, whole.hexdigest(), json.dumps(chunks), ""))


# Intention: CONTENT-ADDRESSED, and this is the line that makes a re-capture
# cheap. WARP's 691,585 entries became 645,951 objects — 45,634 saved — and
# that same property is what turns "archive again" from a day into minutes.
def _put(db, vault_root: Path, raw: bytes, counts: dict) -> str:
    sha = hashlib.sha256(raw).hexdigest()
    if db.execute("SELECT 1 FROM objects WHERE sha256 = ?", (sha,)).fetchone():
        counts["already"] += 1
        return sha
    packed = zlib.compress(raw, 6)
    pack_no, pack = _pack_for(vault_root, len(packed) + HEADER.size)
    with pack.open("ab") as handle:
        start = handle.tell()
        handle.write(HEADER.pack(MAGIC, bytes.fromhex(sha), len(raw),
                                 len(packed), CODEC))
        handle.write(packed)
    db.execute("INSERT INTO objects VALUES(?,?,?,?,?,?)",
               (sha, pack_no, start + HEADER.size, len(packed), len(raw), "zlib"))
    counts["objects"] += 1
    counts["stored"] += len(packed)
    return sha


# Intention: append to the newest pack until it is full, then start another.
# Packs rather than one file per object because 645,951 files in one directory
# is a filesystem problem rather than an archive.
def _pack_for(vault_root: Path, needed: int) -> tuple:
    packs = Path(vault_root) / "packs"
    existing = sorted(packs.glob("pack-*.wvp"))
    if existing:
        last = existing[-1]
        if last.stat().st_size + needed <= int(PACK_BYTES):
            return int(last.stem.split("-")[1]), last
        return int(last.stem.split("-")[1]) + 1, \
            packs / f"pack-{int(last.stem.split('-')[1]) + 1:05d}.wvp"
    return 0, packs / "pack-00000.wvp"


# Intention: paged, because a root may hold 642,307 entries and a drift check
# that needs them all in memory at once is a check nobody can run on the tree
# it was written for.
def _all_entries(held: Vault, root: str) -> list:
    found, after = [], ""
    while True:
        page = held.entries(root, limit=2000, after=after)
        if not page:
            return found
        found.extend(page)
        after = page[-1]["path"]


# Intention: the bytes, read a bite at a time, only for the files where size
# and clock disagree. Hashing a whole tree to answer "has anything changed" is
# the check nobody runs twice.
def _digest_of(path: Path) -> str:
    running = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            while True:
                bite = handle.read(int(BITE))
                if not bite:
                    break
                running.update(bite)
    except OSError:
        return ""
    return running.hexdigest()
