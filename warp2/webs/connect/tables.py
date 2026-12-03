# WARP3/warp2/webs/connect/tables.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/tables.py
#  Used by   : warp2/webs/connect/{passes,read}.py.
#  Uses      : (stdlib) json.
#  Description:
#    The connected web's tables in the webs database, and the pass's place
#    (which phase, how far, how fast rows were read) carried from turn to
#    turn. Every name is a number from the webs' one word table (`name`),
#    so nothing here repeats a text.
#      connect_sketch - this pass: each tag's sixteen min-hashes of its holders
#                       and how many hold it (the forms are found from it);
#      connect_unit   - the last finished forms: each tag held by two or
#                       more things, the form it is in, how many hold it;
#      connect_seen   - this pass: the sources already counted;
#      connect_df     - this pass: how many sources hold each notion;
#      connect_pair   - this pass: how many sources hold both of two notions;
#      connect_link   - the last finished links (both ends, strength, PMI,
#                       how many separate sources show it, and whether one
#                       end is nearly always said inside the other - part).
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it." BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import json

# Intention: sixteen min-hashes a tag - enough that how much two tags' holders overlap is judged to within about a
# tenth (eight left a half-overlap joining one time in seven at the last level).
HASHES = 16
SKETCH = ", ".join(f"h{k} INTEGER" for k in range(HASHES))
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS connect_pass (name TEXT PRIMARY KEY, value TEXT)",
    f"CREATE TABLE IF NOT EXISTS connect_sketch (tag INTEGER PRIMARY KEY, {SKETCH}, df INTEGER)",
    "CREATE TABLE IF NOT EXISTS connect_unit (tag INTEGER PRIMARY KEY, unit INTEGER, df INTEGER)",
    "CREATE INDEX IF NOT EXISTS connect_unit_unit ON connect_unit (unit)",
    "CREATE TABLE IF NOT EXISTS connect_seen (source INTEGER PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS connect_df (unit INTEGER PRIMARY KEY, n INTEGER)",
    "CREATE TABLE IF NOT EXISTS connect_pair (a INTEGER, b INTEGER, n INTEGER, PRIMARY KEY (a, b)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS connect_link (a INTEGER, b INTEGER, strength REAL, pmi REAL, support INTEGER, "
    "part INTEGER, PRIMARY KEY (a, b)) WITHOUT ROWID",
    "CREATE INDEX IF NOT EXISTS connect_link_b ON connect_link (b)",
)
# Intention: where a pass starts - forms first, from the first thing.
START = {"phase": "forms", "after": -1, "pass": 0, "rows_a_second": 0.0, "finished": {}}


def ensure(con) -> None:
    """Intention: the connected web's tables, made the first time."""
    for line in SCHEMA:
        con.execute(line)


def ready(con) -> bool:
    """Intention: whether a pass has made the tables yet - so a reader asks, and never makes them."""
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = 'connect_link'").fetchone() is not None


def place(con) -> dict:
    """Intention: where the pass is - carried from the last turn, or the start."""
    found = dict(START)
    for name, value in con.execute("SELECT name, value FROM connect_pass"):
        found[name] = json.loads(value)
    return found


def keep_place(con, where: dict) -> None:
    """Intention: where the pass is, kept for the next turn."""
    con.executemany("INSERT OR REPLACE INTO connect_pass VALUES (?, ?)",
                    [(name, json.dumps(value)) for name, value in where.items()])
