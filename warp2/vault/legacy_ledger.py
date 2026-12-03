# WARP3/warp2/vault/legacy_ledger.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/legacy_ledger.py
#  Used by   : warp2/run.py (legacy commands), warp2/vault/reader.py, tests.
#  Uses      : (stdlib only) sqlite3, json, pathlib.
#  Description:
#    Fast O(1) seek-based hash -> byte-offset indexer over the legacy append-only
#    dehydrated ledger (state/archive/dehydrated_ledger.jsonl). Enables instant
#    rehydration without scanning gigabytes. (Its per-category record cache was
#    archived 2026-09-18 — archive/2026-09-18_wiring_sweep/.)
#  User intention (Andrew):
#    "Dehydrate, never delete — which means the permanent archive only ever
#    grows, so every read against it must be O(1) in the size of the history."
# ============================================================================
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


_SCHEMA_VERSION = 1
_MAX_INCREMENTAL_BYTES = 256 * 1024 * 1024


class LedgerOffsetIndex:
    """Where in the legacy ledger each content hash was last written.

    Intention: the append-only ledger means the newest record for a hash is the
    right one. An index storing the newest offset per hash allows instant seek-based
    rehydration without loading 2.1+ GB into memory.
    """

    def __init__(self, ledger_path: str | Path) -> None:
        """Intention: name the ledger and the offsets index file kept beside it."""
        self.ledger_path = Path(ledger_path)
        self.db_path = self.ledger_path.with_suffix(
            self.ledger_path.suffix + ".offsets.sqlite3"
        )

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """Intention: an index connection inside one transaction, closed afterwards."""
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        """Intention: open the offsets index and make its tables if they are missing."""
        connection = sqlite3.connect(self.db_path, timeout=30.0)
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS offsets ("
            "  sha256 TEXT PRIMARY KEY,"
            "  byte_offset INTEGER NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS cursor ("
            "  id INTEGER PRIMARY KEY CHECK (id = 1),"
            "  schema_version INTEGER NOT NULL,"
            "  indexed_bytes INTEGER NOT NULL)"
        )
        return connection

    def sync(self) -> dict[str, Any]:
        """Bring the index level with the ledger, and say what that cost."""
        if not self.ledger_path.is_file():
            return {"state": "no_ledger", "indexed_bytes": 0, "added": 0}
        size = self.ledger_path.stat().st_size
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as connection:
            row = connection.execute(
                "SELECT schema_version, indexed_bytes FROM cursor WHERE id = 1"
            ).fetchone()
            version, indexed = (row if row else (_SCHEMA_VERSION, 0))
            rebuilt = False
            if version != _SCHEMA_VERSION or indexed > size:
                connection.execute("DELETE FROM offsets")
                indexed, rebuilt = 0, True
            if size - indexed > _MAX_INCREMENTAL_BYTES and indexed:
                connection.execute("DELETE FROM offsets")
                indexed, rebuilt = 0, True
            if indexed == size:
                return {"state": "current", "indexed_bytes": indexed, "added": 0}
            added = self._absorb(connection, start=indexed)
            connection.execute(
                "INSERT INTO cursor (id, schema_version, indexed_bytes) "
                "VALUES (1, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                "schema_version = excluded.schema_version, "
                "indexed_bytes = excluded.indexed_bytes",
                (_SCHEMA_VERSION, size),
            )
            return {
                "state": "rebuilt" if rebuilt else "extended",
                "indexed_bytes": size,
                "added": added,
            }

    def _absorb(self, connection: sqlite3.Connection, *, start: int) -> int:
        """Intention: read the ledger from `start` and store each record's hash and byte offset, in batches;
        returns how many were added."""
        added = 0
        batch: list[tuple[str, int]] = []
        with self.ledger_path.open("rb") as handle:
            handle.seek(start)
            offset = start
            for line in handle:
                position, offset = offset, offset + len(line)
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    record = json.loads(stripped)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if not isinstance(record, dict):
                    continue
                sha = record.get("sha256")
                if not sha:
                    continue
                batch.append((str(sha), position))
                added += 1
                if len(batch) >= 5000:
                    connection.executemany(
                        "INSERT INTO offsets (sha256, byte_offset) VALUES (?, ?) "
                        "ON CONFLICT(sha256) DO UPDATE SET "
                        "byte_offset = excluded.byte_offset",
                        batch,
                    )
                    batch.clear()
        if batch:
            connection.executemany(
                "INSERT INTO offsets (sha256, byte_offset) VALUES (?, ?) "
                "ON CONFLICT(sha256) DO UPDATE SET "
                "byte_offset = excluded.byte_offset",
                batch,
            )
        return added

    def record_for(self, sha256: str) -> dict[str, Any] | None:
        """The ledger record for a hash, read by seeking to its line."""
        try:
            self.sync()
            with self._open() as connection:
                row = connection.execute(
                    "SELECT byte_offset FROM offsets WHERE sha256 = ?",
                    (str(sha256),),
                ).fetchone()
        except sqlite3.Error:
            return None
        if not row:
            return None
        try:
            with self.ledger_path.open("rb") as handle:
                handle.seek(int(row[0]))
                line = handle.readline()
            record = json.loads(line.strip())
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        if not isinstance(record, dict) or record.get("sha256") != str(sha256):
            return None
        return record
