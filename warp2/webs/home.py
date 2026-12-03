# WARP3/warp2/webs/home.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/home.py
#  Used by   : warp2/webs/{proof,use_links,use_webs,meaning_webs,task_trees,
#              order,oracle,arbiter,builder,reader}.py.
#  Uses      : warp2/webs/held_small.py (the largest tables held with every
#              name kept once, BUILD_LOG 1506); warp2/corpus/convert/webs.py
#              (the webs given back from their corpus form when their file
#              is not there, BUILD_LOG 1638c); stdlib sqlite3, pathlib.
#  Description:
#    Where the connection KG lives: state/webs/ — one small database for the
#    links, webs, members, readings and decisions, and the use record it is
#    rebuilt from. None of it is the base: the store's facts are never here.
#  User intention (Andrew): clean — the layers kept apart.
# ============================================================================
from __future__ import annotations

import sqlite3
from pathlib import Path

# Intention: the tables, made the first time the database is opened.
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS link (a TEXT, b TEXT, weight REAL, at INTEGER, PRIMARY KEY (a, b))",
    "CREATE TABLE IF NOT EXISTS web (id TEXT PRIMARY KEY, kind TEXT, name TEXT, size INTEGER, "
    "score REAL, given REAL, done REAL, made_at INTEGER)",
    "CREATE TABLE IF NOT EXISTS member (web TEXT, subject TEXT, strength REAL, PRIMARY KEY (web, subject))",
    "CREATE TABLE IF NOT EXISTS proof (subject TEXT PRIMARY KEY, level INTEGER, origin TEXT, how TEXT)",
    "CREATE TABLE IF NOT EXISTS decision (thing TEXT PRIMARY KEY, value TEXT, level INTEGER, "
    "evidence TEXT, flips INTEGER, frozen INTEGER)",
    "CREATE INDEX IF NOT EXISTS member_subject ON member (subject)",
    # Intention: the pass counter the fade is measured in, and other small readings.
    "CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT)",
    # Intention: each thing's tags as last read, and when, so the meaning webs
    # read only what is new plus a turn of the oldest, never everything each turn.
    "CREATE TABLE IF NOT EXISTS term (subject TEXT, term TEXT, PRIMARY KEY (subject, term))",
    "CREATE TABLE IF NOT EXISTS term_read (subject TEXT PRIMARY KEY, tick INTEGER)",
    # Intention: the meaning lattice — which web is the more general of two.
    "CREATE TABLE IF NOT EXISTS web_link (general TEXT, specific TEXT, PRIMARY KEY (general, specific))",
    # Intention: how work went when a web's members were in its context, per
    # kind of work, split by where the member came from (given or done).
    "CREATE TABLE IF NOT EXISTS web_use (web TEXT, kind TEXT, origin TEXT, got REAL, n REAL, "
    "PRIMARY KEY (web, kind, origin))",
    # Intention: connections carried over from the old webs (two things with
    # the same name in different webs). Given, so they never fade; how much
    # they count is the learned given_lead.
    "CREATE TABLE IF NOT EXISTS given_link (a TEXT, b TEXT, why TEXT, PRIMARY KEY (a, b))",
    # Intention: how many things two webs share — the webs' own connections
    # to each other, as the old webs counted their crossings.
    "CREATE TABLE IF NOT EXISTS web_cross (a TEXT, b TEXT, shared INTEGER, PRIMARY KEY (a, b))",
    # Intention: the web tags' families — which web a new web grew from.
    "CREATE TABLE IF NOT EXISTS web_parent (child TEXT PRIMARY KEY, parent TEXT)",
    # Intention: each web's members as last written into the KG, so only
    # what changed is written (warp2/webs/web_tags.py).
    "CREATE TABLE IF NOT EXISTS web_noted (web TEXT, subject TEXT, PRIMARY KEY (web, subject))",
)


def folder(state_dir) -> Path:
    """Intention: state/webs, made on first use."""
    path = Path(state_dir) / "webs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db(state_dir) -> sqlite3.Connection:
    """Intention: the connection KG's database, with its tables.

    Intention (Andrew, 2026-11-10 18:30: "The graph itself should be all dehydrated. All of it."; BUILD_LOG 1506): the
    largest tables are held with every name kept once (warp2/webs/held_small.py); under their old names they read
    and write as before. Their lines in SCHEMA are left out once they are held small."""
    from warp2.webs.held_small import HELD, held, hold_small
    path = folder(state_dir) / "webs.sqlite3"
    if not path.exists():
        _given_back(state_dir)
    con = sqlite3.connect(str(path))
    for line in SCHEMA:
        if any(f" {table} " in line and held(con, table) for table in HELD):
            continue
        con.execute(line)
    hold_small(con)
    return con


def _given_back(state_dir) -> None:
    """Intention (Andrew, 2026-11-14 11:16: the connection web "will be there and working when we get the new kg into
    the warp"; BUILD_LOG 1638c): a webs database that is not there is made again from its corpus form when a picture
    of it is kept (warp2/corpus/convert/webs.py) - so the webs come back as they were kept, not empty."""
    from warp2.corpus.convert.webs import give_back, kept_now
    if not kept_now(state_dir):
        return
    try:
        give_back(state_dir)
    except FileExistsError:
        pass  # Intention: another opener gave the webs back between the look and the giving - they are there


# Intention: the kinds of web, and how a web's name starts — so a web that
# brought context (its name as the `via`) is told apart from a tag.
# Intention (2026-11-02, BUILD_LOG 1075): "practice" — one web per code file holding its practices
# (warp2/webs/practice.py).
# Intention (2026-11-15, BUILD_LOG 1654c): "conn" - what a notion of the focus is connected to (warp2/webs/connect/),
# credited like a web, so how much each connection helps the work is counted.
WEB_KINDS = ("use", "meaning", "task", "old", "practice", "conn")


def is_web(name: str) -> bool:
    """Intention: whether a `via` is one of the webs rather than a tag of the base."""
    return str(name).split(":", 1)[0] in WEB_KINDS and ":" in str(name)


def tick(con) -> int:
    """Intention: the pass counter — how many settled units the links have seen."""
    row = con.execute("SELECT value FROM meta WHERE name = 'tick'").fetchone()
    return int(row[0]) if row else 0


def set_tick(con, value: int) -> None:
    """Intention: the pass counter moved on by one settled unit."""
    con.execute("INSERT OR REPLACE INTO meta VALUES ('tick', ?)", (str(int(value)),))
