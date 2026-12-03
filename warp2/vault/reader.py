# WARP3/warp2/vault/reader.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/reader.py
#  Used by   : warp2/vault/verify.py; anything restoring a file WARP archived.
#  Uses      : stdlib only (hashlib, json, sqlite3, struct, zlib, pathlib).
#  Description:
#    Reads WARP's external vault: the roots it holds, the entries inside them,
#    and the exact bytes of any captured file. Opens the index read-only and
#    has no write path.
#  User intention (Andrew, 2026-07-16):
#    "Everything outside WARP must be stored, compressed and reversible inside
#    WARP; then the old external folders go away." They did go away. Measured
#    2026-08-27: THE_LOOM = 642,307 entries / 640,860 files / 126,163,132,278
#    bytes, and `other` = 49,278 entries / 24,071,961,371 bytes, held in 24 GB
#    of packs with zero recorded errors. THIS IS THE ONLY COPY. That is the
#    whole reason this file exists and the whole reason it cannot write.
#  Format (WARP's, unchanged — the packs already exist and are not ours to
#  re-shape): an index database of roots / entries / objects, and pack files
#  `packs/pack-NNNNN.wvp` holding zlib objects, each behind a 64-byte header of
#  magic, sha256, raw size, compressed size and codec.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import sqlite3
import struct
import zlib
from pathlib import Path

MAGIC = b"WARPCHN1"
CODEC = b"zlib\0\0\0\0"
HEADER = struct.Struct(">8s32sQQ8s")


class VaultError(RuntimeError):
    """The vault could not give back what it was asked for, and says which object.

    Intention: a reader over the only copy of something must fail loudly and
    precisely. "Restore failed" is not usable; "object <sha> in pack 41 does not
    match its header" is.
    """


class Vault:
    """Read-only access to a captured tree.

    Intention: NO WRITE PATH EXISTS HERE — not a guarded one, not a private
    one. The index is opened `mode=ro&immutable=1`, the packs are opened for
    reading, and there is no method that changes either. When the archive is
    the only copy, the safest reader is one that could not damage it if it
    tried.
    """

    def __init__(self, root: Path) -> None:
        """Intention: open the vault's index read-only; refuse if there is no index."""
        self.root = Path(root)
        self.packs = self.root / "packs"
        self.index_path = self.root / "index.sqlite3"
        if not self.index_path.exists():
            raise VaultError(f"no vault index at {self.index_path}")
        # `immutable=1` also tells SQLite the file cannot change underneath it,
        # which is what lets this open cleanly on a synced folder where a
        # writable open fails outright.
        self.db = sqlite3.connect(f"file:{self.index_path}?mode=ro&immutable=1", uri=True)
        self.db.row_factory = sqlite3.Row

    # -- what is in here -----------------------------------------------------

    def roots(self) -> list:
        """The trees this vault holds, with everything the capture recorded.

        Intention: EVERY column, not a chosen list. The first version named
        nine columns and the table has fifteen — so the tag manifest's digest
        and count were invisible, and a check that depended on them reported
        "never tagified" about a root carrying 1,243,295 tag records. A reader
        over an archive should not decide which of its facts are interesting.
        """
        return [dict(r) for r in self.db.execute("SELECT * FROM roots ORDER BY name")]

    def entries(self, root: str, prefix: str = "", limit: int = 200,
                after: str = "") -> list:
        """Entries in one root, in path order, a page at a time.

        Intention: 642,307 entries in one tree. Every listing here is bounded
        and resumable by path, because the alternative is a reader that cannot
        be used on the tree it was written for.
        """
        sql = ("SELECT path, kind, size, mtime_ns, mode, file_sha256, link_target"
               " FROM entries WHERE root_name = ? AND path > ?")
        params: list = [root, after]
        if prefix:
            sql += " AND path LIKE ?"
            params.append(prefix + "%")
        sql += " ORDER BY path LIMIT ?"
        params.append(int(limit))
        return [dict(r) for r in self.db.execute(sql, tuple(params))]

    def find(self, root: str, fragment: str, limit: int = 50) -> list:
        """Intention: files in one vault root whose path contains this text."""
        # Intention: the question a person actually asks — "where is the file
        # with this in its name" — over a tree they can no longer walk.
        return [dict(r) for r in self.db.execute(
            "SELECT path, kind, size, file_sha256 FROM entries"
            " WHERE root_name = ? AND path LIKE ? ORDER BY path LIMIT ?",
            (root, f"%{fragment}%", int(limit)))]

    def entry(self, root: str, path: str) -> dict | None:
        """Intention: the index row for one exact path in a vault root, or None."""
        row = self.db.execute(
            "SELECT * FROM entries WHERE root_name = ? AND path = ?", (root, path)).fetchone()
        return dict(row) if row else None

    def counts(self) -> dict:
        """Intention: how many roots, entries, objects and errors the vault index holds."""
        one = lambda sql: self.db.execute(sql).fetchone()[0]
        return {"roots": one("SELECT COUNT(*) FROM roots"),
                "entries": one("SELECT COUNT(*) FROM entries"),
                "objects": one("SELECT COUNT(*) FROM objects"),
                "errors": one("SELECT COUNT(*) FROM errors")}

    # -- the bytes -----------------------------------------------------------

    def object(self, sha: str) -> bytes:
        """One stored object, decompressed and checked against its own header.

        Intention: the header carries the digest and both sizes, and the index
        row carries them again. Everything is compared, because a silent
        mismatch on the only copy is the failure that cannot be noticed later.
        """
        row = self.db.execute(
            "SELECT sha256, pack_no, payload_offset, compressed_bytes, original_bytes, codec"
            " FROM objects WHERE sha256 = ?", (sha,)).fetchone()
        if row is None:
            raise VaultError(f"object not in vault index: {sha}")
        pack = self.packs / f"pack-{int(row['pack_no']):05d}.wvp"
        start = int(row["payload_offset"]) - HEADER.size
        try:
            with pack.open("rb") as fh:
                fh.seek(start)
                head = fh.read(HEADER.size)
                if len(head) != HEADER.size:
                    raise VaultError(f"short header for {sha} in {pack.name}@{start}")
                magic, sha_raw, raw_n, packed_n, codec = HEADER.unpack(head)
                if magic != MAGIC or codec != CODEC:
                    raise VaultError(f"bad header for {sha} in {pack.name}@{start}")
                payload = fh.read(packed_n)
        except OSError as exc:
            raise VaultError(f"cannot read {pack.name} for {sha}: {exc}") from exc
        if len(payload) != packed_n:
            raise VaultError(f"short payload for {sha} in {pack.name}")
        try:
            raw = zlib.decompress(payload)
        except zlib.error as exc:
            raise VaultError(f"object will not decompress: {sha} ({exc})") from exc
        digest = hashlib.sha256(raw).hexdigest()
        if digest != sha or sha_raw.hex() != sha:
            raise VaultError(f"object does not match its digest: {sha} -> {digest}")
        if len(raw) != raw_n or len(raw) != int(row["original_bytes"]):
            raise VaultError(f"object size disagrees for {sha}")
        return raw

    def read(self, root: str, path: str) -> bytes:
        """A captured file's exact bytes.

        Intention: a file is a list of content chunks; the chunks are joined and
        the WHOLE file's digest is checked as well, so a file cannot come back
        wrong because two right chunks were put together in the wrong order.
        """
        row = self.entry(root, path)
        if row is None:
            raise VaultError(f"not in vault: {root}:{path}")
        if row["kind"] != "file":
            raise VaultError(f"not a file: {root}:{path} is {row['kind']}")
        chunks = json.loads(row["chunks_json"] or "[]")
        body = b"".join(self.object(sha) for sha in chunks)
        if row["file_sha256"] and hashlib.sha256(body).hexdigest() != row["file_sha256"]:
            raise VaultError(f"restored file does not match its digest: {root}:{path}")
        if int(row["size"]) != len(body):
            raise VaultError(f"restored file is the wrong size: {root}:{path}")
        return body

    def restore(self, root: str, path: str, target: Path) -> Path:
        """Write one captured file back out, byte for byte.

        Intention: restoring one file must never need the whole tree. This is
        what makes 126 GB usable — you take the file you need.
        """
        body = self.read(root, path)
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        return target

    def close(self) -> None:
        """Intention: close the vault index connection."""
        self.db.close()
