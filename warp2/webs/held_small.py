# WARP3/warp2/webs/held_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/held_small.py
#  Used by   : warp2/webs/home.py (db - every connection to the connection KG).
#  Uses      : stdlib sqlite3.
#  Description:
#    THE CONNECTION LAYER HELD DEHYDRATED. Its three largest tables - which
#    things are in which tag web (member), each thing's tags as last read
#    (term), and each tag web's members as last written into the KG
#    (web_noted) - wrote every name out in full on every row: measured
#    2026-11-10 on the live database (7.61 GB), 21.8 million member rows,
#    6.4 million term rows and 5.8 million web_noted rows of repeated text.
#    Here every name is kept once, as a signature, in one table (`name`), and
#    those tables hold only the names' numbers (`member_n`, `term_n`,
#    `web_noted_n`). Under their old names they are read and written exactly
#    as before - each is a view that gives back the names, with the writes
#    turned into numbers on the way in - so nothing that reads or writes the
#    connection layer has to change.
#    A database made before is turned into this form once, table by table,
#    each in one transaction, and the space given back after.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part" (18:44): "two layers of
#    it the raw and the connection which sits on top of it". (21:17): "Build
#    it all in". BUILD_LOG 1506.
# ============================================================================
"""The connection layer's largest tables, with every name kept once."""
from __future__ import annotations

import sqlite3

# Intention: each table held small, and its columns - the names first, the plain values after.
HELD = {
    "member": (("web", "subject"), ("strength",)),
    "term": (("subject", "term"), ()),
    "web_noted": (("web", "subject"), ()),
}
# Intention: the old indexes on these tables, each made again on the numbers.
INDEXES = {"member": ("member_subject", "subject")}


def kind_of(con, name: str) -> str:
    """Intention: 'table', 'view', or '' - what an object of this name is in the database."""
    row = con.execute("SELECT type FROM sqlite_master WHERE name = ?", (name,)).fetchone()
    return str(row[0]) if row else ""


def held(con, table: str) -> bool:
    """Intention: whether this table is held small (its old name is a view)."""
    return kind_of(con, table) == "view"


def _id(column: str, row: str) -> str:
    """Intention: the SQL that turns a name in the new or old row into its number."""
    return f"(SELECT id FROM name WHERE text = {row}.{column})"


class SmallTable:
    """Intention: one table of the connection layer, as numbers under the old name."""

    def __init__(self, table: str) -> None:
        """Intention: the table's name, its name columns and its plain columns."""
        self.table = table
        self.names, self.values = HELD[table]
        self.small = f"{table}_n"

    def make(self, con) -> None:
        """Intention: the numbered table, its index, the view under the old name and its three triggers."""
        cols = ", ".join([f"{c} INTEGER" for c in self.names] + [f"{c} REAL" for c in self.values])
        con.execute(f"CREATE TABLE IF NOT EXISTS {self.small} ({cols}, PRIMARY KEY ({', '.join(self.names)})) "
                    f"WITHOUT ROWID")
        if self.table in INDEXES:
            index, column = INDEXES[self.table]
            con.execute(f"CREATE INDEX IF NOT EXISTS {index}_n ON {self.small} ({column})")
        joins = " ".join(f"JOIN name n{i} ON n{i}.id = t.{c}" for i, c in enumerate(self.names))
        shown = ", ".join([f"n{i}.text AS {c}" for i, c in enumerate(self.names)] + [f"t.{c} AS {c}" for c in self.values])
        con.execute(f"CREATE VIEW {self.table} AS SELECT {shown} FROM {self.small} t {joins}")
        # Intention: no statement in a trigger leans on a conflict clause. An outer INSERT OR REPLACE passes its
        # REPLACE down into every statement of the trigger (SQLite), so an INSERT OR IGNORE of a name already kept
        # would replace it with a new number and cut every row that pointed at the old one - found by the test.
        named = " ".join(f"INSERT INTO name (text) SELECT NEW.{c} WHERE NOT EXISTS "
                         f"(SELECT 1 FROM name WHERE text = NEW.{c});" for c in self.names)
        into = ", ".join([_id(c, "NEW") for c in self.names] + [f"NEW.{c}" for c in self.values])
        new_where = " AND ".join(f"{c} = {_id(c, 'NEW')}" for c in self.names)
        con.execute(f"CREATE TRIGGER {self.table}_in INSTEAD OF INSERT ON {self.table} BEGIN {named} "
                    f"DELETE FROM {self.small} WHERE {new_where}; "
                    f"INSERT INTO {self.small} VALUES ({into}); END")
        where = " AND ".join(f"{c} = {_id(c, 'OLD')}" for c in self.names)
        con.execute(f"CREATE TRIGGER {self.table}_out INSTEAD OF DELETE ON {self.table} BEGIN "
                    f"DELETE FROM {self.small} WHERE {where}; END")
        con.execute(f"CREATE TRIGGER {self.table}_set INSTEAD OF UPDATE ON {self.table} BEGIN {named} "
                    f"DELETE FROM {self.small} WHERE {where}; DELETE FROM {self.small} WHERE {new_where}; "
                    f"INSERT INTO {self.small} VALUES ({into}); END")

    def convert(self, con) -> int:
        """Intention: a table written the old way, turned into numbers in one transaction; its rows."""
        old = f"{self.table}_old"
        con.execute("BEGIN")
        try:
            con.execute(f"ALTER TABLE {self.table} RENAME TO {old}")
            if self.table in INDEXES:
                con.execute(f"DROP INDEX IF EXISTS {INDEXES[self.table][0]}")
            for column in self.names:
                con.execute(f"INSERT OR IGNORE INTO name (text) SELECT DISTINCT {column} FROM {old}")
            self.make(con)
            picks = ", ".join([f"n{i}.id" for i in range(len(self.names))] + [f"o.{c}" for c in self.values])
            joins = " ".join(f"JOIN name n{i} ON n{i}.text = o.{c}" for i, c in enumerate(self.names))
            con.execute(f"INSERT OR REPLACE INTO {self.small} SELECT {picks} FROM {old} o {joins}")
            rows = con.execute(f"SELECT COUNT(*) FROM {self.small}").fetchone()[0]
            before = con.execute(f"SELECT COUNT(*) FROM {old}").fetchone()[0]
            if rows != before:
                raise ValueError(f"{self.table}: {before} rows were there and {rows} came across")
            con.execute(f"DROP TABLE {old}")
            con.execute("COMMIT")
            return int(rows)
        except BaseException:
            con.execute("ROLLBACK")
            raise


def hold_small(con, say=None) -> dict:
    """Intention: every held table in its small form - made so in a new database, turned so in an old one; what moved.

    Intention: a table already held small is left as it is, so this is safe on every open."""
    con.execute("CREATE TABLE IF NOT EXISTS name (id INTEGER PRIMARY KEY, text TEXT UNIQUE)")
    moved = {}
    for table in HELD:
        what = kind_of(con, table)
        if what == "view":
            continue
        small = SmallTable(table)
        if what == "table":
            moved[table] = small.convert(con)
            if say:
                say(f"{table}: {moved[table]} rows held as numbers")
        else:
            small.make(con)
    if moved:
        give_back_space(con)
        if say:
            say("the space the old text took given back")
    return moved


def give_back_space(con) -> None:
    """Intention: the space the old text took, given back to the disk."""
    con.execute("VACUUM")
