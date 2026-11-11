# WARP2/warp2/store/projection.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/projection.py
#  Used by   : warp2/store/store.py (the only writer and reader of the view).
#  Uses      : warp2/store/schema.py (DDL and vocabulary); stdlib sqlite3.
#  Description:
#    The queryable view, built from the fact lane. It holds no original — every
#    row here was replayed from an append-only record and can be replayed
#    again, so this file may be dropped at any moment without losing anything.
#  User intention (Andrew, 2026-08-27):
#    "Projection — rebuildable from the record." Three of WARP's incidents
#    dissolve at this line: a save that wiped the graph to three nodes becomes
#    a rebuild; canonical-versus-archive stops being a distinction anyone has
#    to maintain; and "dehydrate, never delete" is guaranteed by the ledger
#    rather than by keeping everything live in a 680 MB working file.
# ============================================================================
from __future__ import annotations

import sqlite3
from pathlib import Path

from warp2.store import schema
from warp2.settings import number
from warp2.util import ensure_dir

# How long a second connection waits for the first to finish before giving up.
# Long enough for a rebuild of a large view, short enough that a genuinely
# stuck writer is still reported rather than waited on forever.
BUSY_MS = number("WARP2_VIEW_BUSY_MS", 15000, minimum=100)


class Projection:
    """The SQLite view of the facts, and the replay that builds it.

    Intention: one owner of the database file. Everything else asks it
    questions or hands it entries; nothing else opens the connection, so there
    is exactly one place where a schema change or a transaction boundary lives.
    """

    def __init__(self, path: Path) -> None:
        """Intention: open the SQLite view at this path, set it up to wait and not block, and make sure its
        tables exist.
        """
        self.path = Path(path)
        ensure_dir(self.path.parent)
        self._connect()
        self._create()

    def _connect(self) -> None:
        """Intention: open the connection with the settings below. Split out of __init__ (BUILD_LOG 1476) so a
        connection that hit a disk I/O error can be opened again the same way, by ViewReopen."""
        self.db = sqlite3.connect(str(self.path))
        self.db.row_factory = sqlite3.Row
        # Intention: WAL so a reader never blocks the writer, and NORMAL sync
        # because the durable copy is the append-only lane — this file is
        # rebuildable, so paying full fsync per commit here buys nothing.
        # MEASURED 2026-08-27: on the OneDrive-backed mount, WAL fails outright
        # with "disk I/O error". The view must not live in a synced folder at
        # all (see store.py), but a store pointed there by hand should degrade
        # to a working database rather than to no database.
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=NORMAL")
        # Intention: A SECOND CONNECTION WAITS RATHER THAN FAILING. Two Loops
        # open on one view — a person running two commands, or a test doing it
        # twice — met `database is locked` immediately, because SQLite's
        # default is to give up at once. Waiting is what a caller wants: the
        # other writer is finishing, not stuck.
        self.db.execute(f"PRAGMA busy_timeout={int(BUSY_MS)}")

    def _create(self) -> None:
        """Intention: make the tables, add columns an older view lacks, add text search if SQLite has it, and
        stamp the version.
        """
        for statement in schema.DDL:
            self.db.execute(statement)
        # Intention: A VIEW MADE BEFORE GRADES GETS THE COLUMN (2026-09-25,
        # warp2/tags/grounding.py). A fact written before it has none, and is
        # graded by its shape when read.
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(fact)")}
        if "proof" not in columns:
            self.db.execute("ALTER TABLE fact ADD COLUMN proof INTEGER")
        # Intention: FTS is a nicety, not the store. A SQLite built without it
        # must degrade to a working store, never to no store.
        self.has_text = True
        try:
            for statement in schema.FTS_DDL:
                self.db.execute(statement)
        except sqlite3.OperationalError:
            self.has_text = False
        self.db.execute(
            "INSERT OR REPLACE INTO meta(name, value) VALUES('schema_version', ?)",
            (str(schema.SCHEMA_VERSION),),
        )
        self.db.commit()

    # -- applying the record -------------------------------------------------

    # Intention: one entry from the fact lane becomes rows here. The lane is the
    # truth, so this method is deliberately dumb: it does not decide anything,
    # it only reflects. Anything clever belongs on the write side, where it is
    # recorded and can be replayed.
    def apply(self, entry: dict) -> None:
        # Intention: rows and the replay checkpoint commit together, or neither does.
        with self.db:
            self._apply_row(entry)
            self._counted(entry)

    def _apply_row(self, entry: dict) -> None:
        """Intention: send one lane entry to assert or invalidate, the one place both replay and live writes go
        through.
        """
        # Intention: replay and live writes share row logic without per-row commits.
        if entry.get("fact") == "assert":
            self._assert(entry)
        elif entry.get("fact") == "invalidate":
            self._invalidate(entry)
        elif entry.get("fact") == "repeated":
            self._repeated(entry)

    def _repeated(self, entry: dict) -> None:
        """Intention (BUILD_LOG 908): a `repeated` lane entry — a fact said again `count` times between `first` and
        `last` — added to the fact's told count. A live repeat is counted in `unsealed` as it happens (note_repeat)
        and the lane told at the seal (store.flush_repeats), whose entry comes back through here and moves the count
        from `unsealed` to `count`; a rebuild replays the entries and gets the same counts."""
        key = str(entry.get("key") or "")
        try:
            count = int(entry.get("count") or 0)
        except (TypeError, ValueError):
            count = 0
        if not key or count <= 0:
            return
        first, last = entry.get("first"), entry.get("last")
        self.db.execute(
            """
            INSERT INTO repeat(key, count, first, last, unsealed) VALUES (?, ?, ?, ?, 0)
            ON CONFLICT(key) DO UPDATE SET
                count = repeat.count + excluded.count,
                unsealed = MAX(0, repeat.unsealed - excluded.count),
                first = CASE WHEN repeat.first IS NULL OR (excluded.first IS NOT NULL AND excluded.first < repeat.first)
                             THEN excluded.first ELSE repeat.first END,
                last  = CASE WHEN repeat.last IS NULL OR (excluded.last IS NOT NULL AND excluded.last > repeat.last)
                             THEN excluded.last ELSE repeat.last END
            """, (key, count, first, last))

    def note_repeat(self, key: str, when: str) -> None:
        """Intention (BUILD_LOG 908): one live restatement of a standing fact — counted, not written. `count` is what
        the lane has been told (it grows when the `repeated` entry is applied); `unsealed` is what it has not, so the
        two together are the whole and nothing is counted twice when the entry comes back through `apply`."""
        with self.db:
            self.db.execute(
                """
                INSERT INTO repeat(key, count, first, last, unsealed) VALUES (?, 0, ?, ?, 1)
                ON CONFLICT(key) DO UPDATE SET
                    unsealed = repeat.unsealed + 1,
                    first = COALESCE(repeat.first, excluded.first),
                    last  = excluded.last
                """, (str(key), when, when))

    def unsealed_repeats(self) -> list:
        """Intention: every fact with repeats the lane has not been told — (key, unsealed, first, last)."""
        return [tuple(row) for row in self.db.execute(
            "SELECT key, unsealed, first, last FROM repeat WHERE unsealed > 0 ORDER BY key")]

    def repeats_of(self, key: str) -> dict | None:
        """Intention: how often a fact was said again, and when — None when never."""
        row = self.db.execute("SELECT count + unsealed, first, last FROM repeat WHERE key = ?", (str(key),)).fetchone()
        return None if row is None or int(row[0]) <= 0 else {"count": int(row[0]), "first": row[1], "last": row[2]}

    def _assert(self, entry: dict) -> None:
        """Intention: add one fact to the view (a repeat is ignored), and to the text search when it has text.
        """
        row = entry.get("row") or {}
        # Intention: the same claim asserted twice is one fact. INSERT OR IGNORE
        # against the (key, valid_from) index is what makes re-running a replay,
        # or asserting the same thing from two runs, cost nothing and change
        # nothing.
        inserted = self.db.execute(
            """
            INSERT OR IGNORE INTO fact
                (key, subject, relation, object, attr, value, evidence, confidence,
                 valid_from, valid_to, reason, recorded_at, seq, run, stamp, proof)
            VALUES (:key, :subject, :relation, :object, :attr, :value, :evidence,
                    :confidence, :valid_from, NULL, NULL, :recorded_at, :seq, :run, :stamp, :proof)
            """,
            {
                "key": row.get("key"), "subject": row.get("subject"),
                "relation": row.get("relation"), "object": row.get("object"),
                "attr": row.get("attr"), "value": row.get("value"),
                "evidence": row.get("evidence"), "confidence": row.get("confidence"),
                "valid_from": row.get("valid_from"), "recorded_at": entry.get("ts"),
                "seq": entry.get("seq"), "run": row.get("run"), "stamp": row.get("stamp"),
                "proof": row.get("proof"),
            },
        )
        if inserted.rowcount and self.has_text and (row.get("value") or row.get("attr")):
            self.db.execute(
                "INSERT INTO fact_text(rowid, subject, attr, value) VALUES (?,?,?,?)",
                (self.db.execute("SELECT last_insert_rowid()").fetchone()[0],
                 row.get("subject"), row.get("attr") or "", row.get("value") or ""),
            )

    def _invalidate(self, entry: dict) -> None:
        """Intention: close a fact that stopped being true by giving it an end time and a reason; nothing is
        deleted.
        """
        # Intention: nothing is overwritten and nothing is deleted. A fact that
        # stopped being true gets an end date and a reason, and stays readable —
        # which is what lets anyone ask later what was believed at the time a
        # decision was made.
        self.db.execute(
            "UPDATE fact SET valid_to = ?, reason = ? WHERE key = ? AND valid_to IS NULL",
            (entry.get("at"), entry.get("reason"), entry.get("key")),
        )

    # Intention: throw the view away and build it again from the record. This is
    # the recovery path, and it is deliberately the SAME code as the normal
    # path — a recovery route that is only exercised in a disaster is a recovery
    # route that does not work.
    # Intention: WHICH LANE THIS VIEW IS OF, AND HOW MUCH OF IT IT HAS SEEN.
    # Without this a view outlives the record it was built from and quietly
    # becomes a lie — measured on 2026-08-27 when a state folder was deleted
    # and the view in the runtime folder was not: the store reported 32 facts
    # and the queue read twelve open items out of a projection of a lane that
    # no longer existed. A projection is only true of the thing it projects.
    # Intention: `one()` returns a ROW, not a value — `weight()` two methods
    # down reads it as `self.one(...)["n"]`, which is the shape. This read did
    # not, so `owner` was the string "{'value': '/…/facts.jsonl'}" and could
    # never equal a path, and `int(dict)` raised straight into the except that
    # made `applied` zero. The answer was therefore ALWAYS "this view is of a
    # different lane", and `_match_view_to_lane` REBUILT THE WHOLE PROJECTION
    # ON EVERY SINGLE STORE OPEN. Measured 2026-09-04 on the live record:
    # 328,250 entries replayed, 35 seconds, every time anything opened the
    # store — every `warp2.run` verb, every Loop, and twice per second inside
    # the GUI cockpit, on its own UI thread, which is what "it seems to be
    # frozen" was. The check was right and worth having; it was reading the
    # row wrong.
    def belongs_to(self) -> tuple:
        found = self.one("SELECT value FROM meta WHERE name = 'lane'") or {}
        seen = self.one("SELECT value FROM meta WHERE name = 'applied'") or {}
        owner = str(found.get("value") or "")
        try:
            return (owner, int(seen.get("value") or 0))
        except (TypeError, ValueError):
            return (owner, 0)

    def belongs(self, lane: str, applied: int) -> None:
        """Intention: record which lane this view belongs to and how many of its entries it has applied."""
        self.db.execute("INSERT OR REPLACE INTO meta(name, value) VALUES('lane', ?)",
                        (str(lane),))
        self.db.execute("INSERT OR REPLACE INTO meta(name, value) VALUES('applied', ?)",
                        (str(int(applied)),))
        self.db.commit()

    def rebuild(self, entries) -> int:
        """Replace the projection atomically; interrupted recovery preserves the old view."""
        with self.db:
            self.db.execute("DELETE FROM fact")
            # Intention (BUILD_LOG 908): the repeat counts are replayed from the `repeated` entries too.
            self.db.execute("DELETE FROM repeat")
            if self.has_text:
                self.db.execute("DROP TABLE IF EXISTS fact_text")
                for statement in schema.FTS_DDL:
                    self.db.execute(statement)
            count = 0
            last = {}
            for entry in entries:
                self._apply_row(entry)
                count += 1
                last = entry
            self._checkpoint(count, last.get("hash", ""))
        return count

    def catch_up(self, entries, applied: int, head: str) -> int:
        """Apply only the missing suffix in one transaction, checking its continuity."""
        with self.db:
            count = applied
            for entry in entries:
                if entry.get("seq") != count or entry.get("prev") != head:
                    raise ValueError("fact lane does not continue the projection checkpoint")
                self._apply_row(entry)
                count += 1
                head = entry.get("hash", "")
            self._checkpoint(count, head)
        return count - applied

    def _checkpoint(self, count: int, head: str) -> None:
        """Intention: record how far the view has applied the lane and the hash it reached, inside the caller's
        transaction.
        """
        # Intention: the version marker forces one repair of legacy partial projections.
        self.db.executemany("INSERT OR REPLACE INTO meta(name, value) VALUES(?, ?)",
                            [("applied", str(count)), ("head", head), ("replay_version", "2")])

    def done(self) -> None:
        """Intention: close the database; the name callers use when they are finished with the view."""
        # Intention: explicit release of the database connection.
        self.close()

    def _counted(self, entry: dict) -> int:
        """Intention: move the applied count on by one for this entry and return the new count."""
        # Intention: the caller owns the transaction containing both rows and checkpoint.
        _, seen = self.belongs_to()
        self._checkpoint(seen + 1, entry.get("hash", ""))
        return seen + 1

    # -- reading -------------------------------------------------------------

    def query(self, sql: str, params: tuple = ()) -> list:
        """Intention: run a read query and return every row as a dict. A disk I/O error is met by ViewReopen."""
        return ViewReopen(self).read(lambda: [dict(row) for row in self.db.execute(sql, params).fetchall()])

    def rows(self, sql: str, params: tuple = ()) -> list:
        """The selected columns as plain tuples, with no dict per row.

        Intention: `query` turns every row into a dict because most callers
        want a fact. The ones that want two columns of a quarter of a million
        rows do not, and MEASURED on the live store 2026-09-11 that dict-making
        was 1.4 s of a 5.8 s refinement — more than the work it was feeding.
        Same connection, same view, one less shape.

        AND THEY ARE REALLY TUPLES. The connection hands out `sqlite3.Row`,
        which unpacks like a tuple and is not one: it will not sort, it is
        never equal to a tuple, and `("a", "b") in rows` is False. So a caller
        that only unpacks is fine and the first one that compares, sorts or
        builds a set gets a `TypeError` from a line that reads correctly.
        Converting costs a few tens of milliseconds on a quarter of a million
        rows — against the 1.4 s of dict-making this exists to avoid — and it
        makes the sentence above true.
        """
        return ViewReopen(self).read(lambda: [tuple(row) for row in self.db.execute(sql, params)])

    def one(self, sql: str, params: tuple = ()):
        """Intention: run a read query and return the first row as a dict, or None."""
        row = ViewReopen(self).read(lambda: self.db.execute(sql, params).fetchone())
        return dict(row) if row else None

    # Intention: the store's own weight, per fact, so the number that ruined
    # the first tree is watched from the first day instead of discovered at
    # 105 GB. Reported for BOTH files, because a small database beside a huge
    # lane is not a small store.
    def weight(self) -> dict:
        facts = self.one("SELECT COUNT(*) AS n FROM fact")["n"]
        size = self.path.stat().st_size if self.path.exists() else 0
        return {"facts": facts, "db_bytes": size,
                "bytes_per_fact": round(size / facts, 1) if facts else 0.0}

    def close(self) -> None:
        """Intention: close the database connection."""
        self.db.close()


class ViewReopen:
    """One read of the view that survives a single disk I/O error (BUILD_LOG 1476).

    Intention: the view is a rebuildable copy, so a read that fails with SQLite's
    "disk I/O error" (seen twice in the journal: a train step, and build_context at
    2026-11-09 18:42 UTC after 28 minutes of work) should not throw that work away.
    The connection is closed and opened again the same way, and the read is tried
    ONCE more. If it fails again the fault is the disk, not the connection, and the
    error is raised plainly — never retried in a loop. Any other error is raised at
    once, untouched.
    """

    def __init__(self, view: "Projection") -> None:
        """Intention: hold the view whose connection may be opened again."""
        self.view = view

    def read(self, run):
        """Intention: run the read; on a disk I/O error, reopen once and run it again."""
        try:
            return run()
        except sqlite3.OperationalError as error:
            if "disk i/o error" not in str(error).lower():
                raise
            self.reopen()
            return run()

    def reopen(self) -> None:
        """Intention: close the failed connection (ignoring a second failure while closing) and open a fresh one."""
        try:
            self.view.db.close()
        except sqlite3.Error:
            pass
        self.view._connect()
