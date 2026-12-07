# WARP3/warp2/corpus/convert/webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/convert/webs.py
#  Used by   : warp2/corpus/convert/run.py ("webs"); warp2/webs/home.py (db -
#              the connection web given back when its file is not there);
#              warp2/corpus/shelf.py (where it is kept); warp2/corpus/tests/.
#  Uses      : warp2/corpus/{columns,table}.py; warp2/corpus/convert/memory.py;
#              warp2/record/kept_file.py; warp2/record/stop.py (runtime_dir);
#              warp2/util.py (atomic_write_bytes); (stdlib) os, sqlite3, sys,
#              time, pathlib.
#  Description:
#    THE CONNECTION WEB IN CORPUS FORM. The KG's other part - the webs over
#    the base (state/webs/webs.sqlite3: links, webs, members, readings,
#    proofs, decisions, the practice webs) - kept the way the KG's facts are:
#    every table as blocks of columns of tag numbers (table.py), and every
#    text of every table numbered once in one word table, so a name that is
#    a member in one table and a web in another is one tag. The database is
#    first copied whole the way SQLite copies a live database (its backup:
#    every table as it stood at one moment, even if the warp writes the webs
#    meanwhile), then read from the copy, a block at a time - as many rows
#    as half the free memory holds. A block counts only when every column of
#    it reads back as the same values of the same types; the word table the
#    same. With the database's own words for its tables, views, indexes and
#    triggers, that is the whole database: `give_back` makes it again, row
#    for row. The webs are rewritten every turn, so this is a picture of
#    them as they stood (state/corpus/webs/now/); a newer picture takes its
#    place only once it has read back whole, and the one before is moved to
#    state/corpus/webs/older/ - nothing is thrown away.
#    (BUILD_LOG 2440) A picture can stop between blocks when its turn ends
#    and go on from there in a later turn: each block that lands writes one
#    line of where it got to (progress.json in the making folder, with the
#    words numbered so far beside it), and the working copy of the database
#    is kept until the picture is whole. A picture goes on only from the
#    same copy it began on (same size and same write time as when it was
#    made); any other copy starts a new picture, the old making folder left
#    as it is.
#    (BUILD_LOG 2441) A block is cut to fit the time left in the turn: the
#    slowest time a row has taken so far (per table, kept in the progress
#    line), with half again to spare, says how many rows fit; a block that
#    would not fit is made smaller, and when not even a smallest useful block
#    fits, the picture stops and goes on next turn - so a block is never lost
#    to the turn's end (Muse 2738). Blocks then differ in size from one run
#    to the next; the picture is the same rows either way.
#    (BUILD_LOG 2771) Each block that lands also writes one line of what it
#    cost (blocks.jsonl in the making folder, kept with the picture): its
#    rows, the key it began after and the key it ended on, the seconds to
#    read its rows, to number and pack them (BUILD_LOG 2774: split into
#    numbering, the columns' plain-or-steps rule search, and packing the
#    head), to check them back and to write them, the seconds left to
#    the turn's end when it began (none when the turn has no end), and
#    whether memory or the time left sized it. A turn's answer names the key
#    it began from and the key it ended on, so going on can be told apart
#    from doing the same rows again (Codex 838/839, Muse 3299/3302).
#  User intention (Andrew, 2026-11-14 11:16): "lets make sure the connection
#    web that should be over it is dehydrated like it is and that it will be
#    there and working when we get the new kg into the warp." BUILD_LOG 1638c.
# ============================================================================
"""The connection web (state/webs/webs.sqlite3) kept as columns over one word table, and given back from it."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import uuid
from pathlib import Path

from warp2.corpus.columns import Columns, pack_block
from warp2.corpus.convert.memory import free_bytes
from warp2.corpus.table import Words, column_back, column_of, same_values
from warp2.record.kept_file import read_kept, write_kept
from warp2.util import atomic_write_bytes

KEPT = "kept.json"
WORDS = "words.bin"
PROGRESS = "progress.json"        # Intention (2440): where a picture under way got to, one line per block landed
WORDS_SO_FAR = "words-so-far.jsonl"   # Intention (2440): the words numbered so far, one text a line, in number order
ROOM = 1.5        # Intention (2441): half again the slowest time a row took, so a guessed block still fits
FEWEST_ROWS = 1   # fault: ok a database row is indivisible; any whole row that fits is useful progress
BLOCKS = "blocks.jsonl"   # Intention (2771): what each block cost, one line a block, kept with the picture
ROWID = "rowid"   # Intention: the column name a table's own row number is kept under, when it has no column for it


def source_of(state) -> Path:
    """Intention: the connection web's database (warp2/webs/home.py keeps it here)."""
    return Path(state) / "webs" / "webs.sqlite3"


def home_of(state) -> Path:
    """Intention: where the connection web's corpus form lives."""
    return Path(state) / "corpus" / "webs"


def kept_now(state) -> dict:
    """Intention: what the picture now kept holds - {} when there is none."""
    return read_kept(home_of(state) / "now" / KEPT, dict)


def _copied(source: Path, say) -> Path:
    """Intention: the database copied whole as it stands, by SQLite's own backup, to a working file of this run."""
    from warp2.record.stop import runtime_dir
    copy = runtime_dir() / "corpus" / f"webs-reading-{os.getpid()}.sqlite3"
    copy.parent.mkdir(parents=True, exist_ok=True)
    reading = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True, timeout=60)
    writing = sqlite3.connect(str(copy))
    try:
        reading.backup(writing)
    finally:
        writing.close()
        reading.close()
    say(f"webs: copied as it stands ({copy.stat().st_size:,} bytes)")
    return copy


def _key_of(rows: list, names: list, keys: list) -> list:
    """Intention: the key values of the last row in hand - where the next block of the table starts after."""
    return [rows[-1][names.index(key)] for key in keys]


def _same_copy(progress: dict) -> bool:
    """Intention: whether the working copy a picture began on is still there unchanged (its size and write time as
    they were when it was made) - a picture goes on from no other copy."""
    copy = Path(progress.get("copy") or "")
    if not copy.is_file():
        return False
    stat = copy.stat()
    return stat.st_size == progress.get("copy_bytes") and stat.st_mtime_ns == progress.get("copy_mtime_ns")


def under_way(state):
    """(the making folder of a picture that stopped part way and can go on, its progress) - (None, {}) when none.

    Intention (2440): the newest making folder whose progress line names a copy that is still the same.
    """
    home = home_of(state)
    if not home.is_dir():
        return None, {}
    for making in sorted(home.glob("making-*"), key=lambda path: path.stat().st_mtime, reverse=True):
        progress = read_kept(making / PROGRESS, dict)
        if progress and _same_copy(progress):
            return making, progress
    return None, {}


def _words_back(making: Path, count: int) -> Words:
    """Intention: the word numbering as it stood at the last block that landed - the first `count` texts saved, the
    file written again to hold just those (a line torn by a cut is past them and goes)."""
    words = Words()
    file = making / WORDS_SO_FAR
    if count:
        with open(file, encoding="utf-8") as lines:
            for line in lines:
                if len(words.texts) == count:
                    break
                words.of(json.loads(line))
    if len(words.texts) != count:
        raise ValueError(f"webs: {file} holds {len(words.texts)} words, the progress line says {count}")
    with open(file, "w", encoding="utf-8") as out:
        out.writelines(json.dumps(text) + "\n" for text in words.texts)
    return words


def _landed(making: Path, progress: dict, words: Words) -> None:
    """Intention: where the picture got to, written after a block lands - the new words first, then the progress
    line, so the line never names words that are not saved."""
    written = int(progress.get("words") or 0)
    with open(making / WORDS_SO_FAR, "a", encoding="utf-8") as out:
        out.writelines(json.dumps(text) + "\n" for text in words.texts[written:])
        out.flush()
        os.fsync(out.fileno())
    progress["words"] = len(words.texts)
    write_kept(making / PROGRESS, progress, indent=1)


def _tables(con) -> list:
    """Intention: [(table, its columns, whether its row number is kept as a column, the columns it is ordered by)] -
    the `name` table first (every name the held tables point at), then the rest as the database made them."""
    out = []
    for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid"):
        if table.startswith("sqlite_stat"):
            continue  # Intention: what ANALYZE counted - worked out again by the database, not a thing it holds
        info = list(con.execute(f'PRAGMA table_info("{table}")'))
        names = [row[1] for row in info]
        keys = [row[1] for row in sorted(info, key=lambda row: row[5]) if row[5]]
        without_rowid = "WITHOUT ROWID" in (con.execute("SELECT sql FROM sqlite_master WHERE name = ?",
                                                         (table,)).fetchone()[0] or "").upper()
        own_rowid = len(keys) == 1 and [row[2].upper() for row in info if row[1] == keys[0]] == ["INTEGER"]
        if without_rowid or own_rowid:
            out.append((table, names, False, keys))
        elif table == "sqlite_sequence":
            out.append((table, names, False, ["name"]))
        else:
            out.append((table, [ROWID] + names, True, [ROWID]))
    # Intention: `name` first (every name the held tables point at); sqlite_sequence last, so the counters it keeps
    # are set after every row is back.
    return sorted(out, key=lambda entry: (entry[0] == "sqlite_sequence", entry[0] != "name"))


def _bytes_a_row(rows: list, columns: int) -> int:
    """Intention: what a row of this table takes while its block is made - the rows read, the same again as the
    columns given back to check them, and four arrays of 8-byte numbers a column - measured on rows in hand."""
    sample = rows[0] if rows else ()
    size = sys.getsizeof(sample) + sum(sys.getsizeof(value) for value in sample)
    return 2 * size + 4 * 8 * max(1, columns)


def _seconds() -> float:
    """Intention (2441): the clock a block's time is measured on."""
    return time.perf_counter()


def _rows_that_fit(until, progress: dict, table: str):
    """Intention (2441): how many rows of `table` the time left in the turn holds - None when there is no turn end
    or no time measured yet (then memory alone sizes the block), 0 when not even the smallest useful block fits.
    A table not yet measured is guessed at the slowest rate of any table so far."""
    if until is None:
        return None
    left = until - time.monotonic()
    if left <= 0:
        return 0
    rates = progress.get("row_seconds") or {}
    rate = rates.get(table) or max(rates.values(), default=0.0)
    if not rate:
        return None
    many = int(left / (rate * ROOM))
    return many if many >= FEWEST_ROWS else 0


def _pages(con, table: str, names: list, rowid: bool, keys: list, at=None, fit=None, note=None):
    """Intention: the table's rows, a block at a time in key order, each block as many rows as half the free
    memory holds now (measured on the first row) - from after the key `at` when a picture goes on (2440). With
    `fit` (2441), a callable giving the rows the turn's time left holds, a block is no bigger than that, and None
    is yielded (then nothing more) when `fit` says no block fits. With `note` (2771), a dict, each block also leaves
    there the rows memory allowed, the rows the time left allowed (None: no turn end or no rate yet) and the
    seconds its rows took to read."""
    shown = ", ".join(("rowid" if name == ROWID and rowid else f'"{name}"') for name in names)
    ordered = ["rowid" if key == ROWID else f'"{key}"' for key in keys]
    order = ", ".join(ordered)
    after = f"{ordered[0]} > ?" if len(ordered) == 1 else f"({order}) > ({', '.join('?' * len(ordered))})"
    first = con.execute(f'SELECT {shown} FROM "{table}" ORDER BY {order} LIMIT 1').fetchall()
    if not first:
        return
    per_row = _bytes_a_row(first, len(names))
    while True:
        by_memory = max(1, free_bytes() // 2 // per_row)
        many = by_memory
        fits = fit() if fit is not None else None
        if fits == 0:
            yield None
            return
        if fits is not None:
            many = min(many, fits)
        reading = _seconds()
        rows = (con.execute(f'SELECT {shown} FROM "{table}" ORDER BY {order} LIMIT ?', (many,)) if at is None else
                con.execute(f'SELECT {shown} FROM "{table}" WHERE {after} ORDER BY {order} LIMIT ?',
                            (*at, many))).fetchall()
        if not rows:
            return
        if note is not None:
            note.update(memory_rows=by_memory, time_rows=fits, read_seconds=round(_seconds() - reading, 3))
        yield rows
        at = _key_of(rows, names, keys)


def _note_block(making: Path, line: dict) -> None:
    """Intention (2771): one line of what a block cost, added to the picture's blocks.jsonl after the block lands."""
    with open(making / BLOCKS, "a", encoding="utf-8") as out:
        out.write(json.dumps(line, sort_keys=True) + "\n")


def _left(until):
    """Intention (2771): the seconds left to the turn's end now - None when the turn has no end."""
    return None if until is None else round(until - time.monotonic(), 1)


def block_of(table: str, names: list, rows: list, words: Words, clock=None) -> tuple:
    """Intention: (the packed block, its columns' values) - every column of the rows numbered, packed with a head
    that says how each is kept. `clock`, when given, is a dict that gains (BUILD_LOG 2774) number_seconds (the
    columns numbered, the choice left out), search_seconds (each column's plain-or-steps choice - the rule search)
    and head_seconds (the block packed with its head)."""
    began = _seconds()
    values = {name: [row[place] for row in rows] for place, name in enumerate(names)}
    sections, hows = {}, {}
    for name in names:
        made, how = column_of(name, values[name], words, clock)
        sections.update(made)
        hows[name] = how
    numbered = _seconds()
    raw = pack_block(sections, [], {"table": table, "names": names, "rows": len(rows), "columns": hows})
    if clock is not None:
        search = clock.setdefault("search_seconds", 0.0)
        clock["number_seconds"] = round(numbered - began - search, 3)
        clock["search_seconds"] = round(search, 3)
        clock["head_seconds"] = round(_seconds() - numbered, 3)
    return raw, values


def values_of(raw: bytes, words: list) -> dict:
    """Intention: {column: its values} of a packed block - `words` the shared word table with None at place 0."""
    block = Columns(raw)
    head = block.head
    return {name: column_back(block, name, head["columns"][name], words, head["rows"]) for name in head["names"]}


def _same(raw: bytes, values: dict, words: list) -> bool:
    """Intention: whether a packed block gives back every value of every column, as the same type."""
    back = values_of(raw, words)
    return list(back) == list(values) and all(same_values(back[name], values[name]) for name in values)


def keep_webs(state, say=print, until=None) -> dict:
    """Intention: the connection web kept in corpus form, every row read back the same - unless the picture kept
    already is of the database as it is now. A picture that stopped part way goes on first (2440); with `until`
    (a time.monotonic()) it stops between blocks once that time has come, and says so."""
    state = Path(state)
    source = source_of(state)
    if not source.is_file():
        return {"did": "nothing", "why": "there is no connection web yet"}
    now = home_of(state) / "now"
    kept = kept_now(state)
    making, progress = under_way(state)
    if progress:
        copy, done = Path(progress["copy"]), progress["done"]
        words = _words_back(making, int(progress.get("words") or 0))
        say(f"webs: going on from {progress.get('table')} in {making.name}")
    else:
        stat = source.stat()
        if kept.get("db_bytes") == stat.st_size and kept.get("db_mtime_ns") == stat.st_mtime_ns:
            return {"did": "already kept", "bytes": kept.get("bytes", 0), "db_bytes": stat.st_size}
        making = home_of(state) / f"making-{os.getpid()}"
        tried = 1
        while making.exists():
            # Intention (2440): a making folder left by an earlier picture is never written over - it is kept as it is.
            tried += 1
            making = home_of(state) / f"making-{os.getpid()}-{tried}"
        making.mkdir(parents=True)
        copying = time.time()
        copy = _copied(source, say)
        copied = copy.stat()
        words = Words()
        con = sqlite3.connect(f"file:{copy.as_posix()}?mode=ro", uri=True)
        try:
            done = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "db_bytes": stat.st_size,
                    "db_mtime_ns": stat.st_mtime_ns,
                    "db_pages": con.execute("PRAGMA page_count").fetchone()[0],
                    "db_free_pages": con.execute("PRAGMA freelist_count").fetchone()[0],
                    "page_size": con.execute("PRAGMA page_size").fetchone()[0],
                    "schema": [list(row) for row in con.execute("SELECT type, name, tbl_name, sql FROM sqlite_master "
                                                                 "ORDER BY rowid")],
                    "tables": {}, "copy_seconds": round(time.time() - copying, 1), "longest_block_seconds": 0.0}
        finally:
            con.close()
        progress = {"copy": str(copy), "copy_bytes": copied.st_size, "copy_mtime_ns": copied.st_mtime_ns,
                    "done": done, "finished": [], "table": None, "key": None, "words": 0, "seconds": 0.0}
        _landed(making, progress, words)
    began = time.time() - float(progress.get("seconds") or 0.0)
    stopped = False
    # Intention (Codex841): join cost rows to this invocation even across same-PID resumes or PID reuse.
    turn = {"id": uuid.uuid4().hex, "pid": os.getpid(),
            "from": {"table": progress.get("table"), "key": progress.get("key")}, "blocks": 0,
            "left_at_start_seconds": _left(until)}   # Intention (2771): where this turn began, to tell going on from again
    con = sqlite3.connect(f"file:{copy.as_posix()}?mode=ro", uri=True)
    try:
        for table, names, rowid, keys in _tables(con):
            if table in progress["finished"]:
                continue
            if progress["table"] != table:
                done["tables"][table] = {"names": names, "rowid": rowid, "blocks": [], "rows": 0, "bytes": 0}
                progress["table"], progress["key"] = table, None
            entry = done["tables"][table]
            note = {}
            pages = _pages(con, table, names, rowid, keys, progress["key"],
                           fit=lambda table=table: _rows_that_fit(until, progress, table), note=note)
            while True:
                left, after = _left(until), progress["key"]
                rate = (progress.get("row_seconds") or {}).get(table)
                started = _seconds()
                rows = next(pages, ())
                if not rows:
                    stopped = rows is None
                    break
                packing = _seconds()
                parts = {}
                raw, values = block_of(table, names, rows, words, parts)
                checking = _seconds()
                if not _same(raw, values, [None] + words.texts):
                    raise ValueError(f"webs: a block of {table} did not read back the same")
                name = f"{table}-{len(entry['blocks']) + 1:04d}.bin"
                writing = _seconds()
                atomic_write_bytes(making / name, raw)
                wrote = _seconds()
                entry["blocks"].append(name)
                entry["rows"] += len(rows)
                entry["bytes"] += len(raw)
                took = _seconds() - started
                done["longest_block_seconds"] = max(float(done.get("longest_block_seconds") or 0.0), round(took, 1))
                rates = progress.setdefault("row_seconds", {})
                rates[table] = max(float(rates.get(table) or 0.0), took / len(rows))
                progress["key"] = _key_of(rows, names, keys)
                progress["seconds"] = round(time.time() - began, 1)
                _landed(making, progress, words)
                time_rows = note.get("time_rows")
                _note_block(making, {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "table": table, "block": name,
                                     "turn_id": turn["id"], "pid": turn["pid"],
                                     "rows": len(rows), "bytes": len(raw), "after_key": after,
                                     "to_key": progress["key"], "read_seconds": note.get("read_seconds"),
                                     "pack_seconds": round(checking - packing, 3),
                                     "number_seconds": parts.get("number_seconds"),
                                     "search_seconds": parts.get("search_seconds"),
                                     "head_seconds": parts.get("head_seconds"),
                                     "check_seconds": round(writing - checking, 3),
                                     "write_seconds": round(wrote - writing, 3),
                                     "left_seconds": left, "row_seconds_guessed": rate,
                                     "memory_rows": note.get("memory_rows"), "time_rows": time_rows,
                                     "sized_by": "time" if time_rows is not None and time_rows < note.get(
                                         "memory_rows", 0) else "memory"})
                turn["blocks"] += 1
                say(f"webs: {name} - {len(rows):,} rows in {len(raw):,} bytes, every value read back the same")
            if stopped:
                break
            progress["finished"].append(table)
            progress["seconds"] = round(time.time() - began, 1)
            _landed(making, progress, words)
    except Exception:
        con.close()
        copy.unlink(missing_ok=True)  # Intention: a picture that failed does not go on - the next one begins anew
        raise
    con.close()
    if stopped:
        say(f"webs: stopped at the turn's end in {progress['table']} - goes on next turn")
        return {"did": "stopped part way", "why": "the turn ended - it goes on from here next turn",
                "table": progress["table"], "tables_done": len(progress["finished"]),
                "rows": sum(entry["rows"] for entry in done["tables"].values()), "db_bytes": done["db_bytes"],
                "seconds": progress["seconds"],
                "this_turn": {**turn, "to": {"table": progress["table"], "key": progress["key"]}}}
    copy.unlink()  # Intention: the working copy this picture made for itself - not a thing the warp keeps
    raw = pack_block({}, words.texts, {"words_of": "the connection web"})
    if Columns(raw).words() != words.texts:
        raise ValueError("webs: the word table did not read back the same")
    atomic_write_bytes(making / WORDS, raw)
    done["words"] = {"count": len(words.texts), "bytes": len(raw)}
    done["bytes"] = len(raw) + sum(entry["bytes"] for entry in done["tables"].values())
    done["rows"] = sum(entry["rows"] for entry in done["tables"].values())
    done["seconds"] = round(time.time() - began, 1)
    write_kept(making / KEPT, done, indent=1)
    for working in (PROGRESS, WORDS_SO_FAR):
        (making / working).unlink()  # Intention: where the picture got to - it is whole now, kept.json says it all
    if now.is_dir():
        older = home_of(state) / "older" / kept.get("at", "before").replace(":", "-").replace(" ", "_")
        older.parent.mkdir(parents=True, exist_ok=True)
        os.replace(now, older)
    os.replace(making, now)
    say(f"webs: {done['rows']:,} rows of {len(done['tables'])} tables and {len(words.texts):,} words - "
        f"{done['db_bytes']:,} bytes as a database, {done['bytes']:,} in corpus form ({done['seconds']} s)")
    said = {key: value for key, value in done.items() if key != "schema"}
    said["this_turn"] = {**turn, "to": "whole"}   # Intention (2771): the turn that finished the picture
    return said


def give_back(state, target=None, say=print) -> Path:
    """Intention: the connection web made again from its corpus form, row for row, at `target` (its own place when
    none is given) - never over a database that is there."""
    state = Path(state)
    now = home_of(state) / "now"
    kept = read_kept(now / KEPT, dict)
    if not kept:
        raise FileNotFoundError(f"no connection web is kept in corpus form under {now}")
    target = Path(target) if target else source_of(state)
    if target.exists():
        raise FileExistsError(f"{target} is there - the connection web is not given back over it")
    target.parent.mkdir(parents=True, exist_ok=True)
    words = [None] + Columns((now / WORDS).read_bytes()).words()
    making = target.with_name(target.name + f".making-{os.getpid()}")
    con = sqlite3.connect(str(making))
    try:
        later = []
        for kind, name, _table, sql in kept["schema"]:
            if not sql:
                continue  # Intention: an index SQLite makes for itself (a key or a unique column) comes with its table
            if kind == "table" and not name.startswith("sqlite_"):
                con.execute(sql)
            elif kind != "table":
                later.append(sql)
        for table, entry in kept["tables"].items():
            columns = ", ".join(("rowid" if name == ROWID and entry["rowid"] else f'"{name}"')
                                for name in entry["names"])
            marks = ", ".join("?" * len(entry["names"]))
            if table == "sqlite_sequence":
                # Intention: the counters of tables that never reuse a row number - set as they were kept, after
                # the rows put back above moved them.
                con.execute("DELETE FROM sqlite_sequence")
            for block in entry["blocks"]:
                values = values_of((now / block).read_bytes(), words)
                con.executemany(f'INSERT INTO "{table}" ({columns}) VALUES ({marks})', zip(*values.values()))
        for sql in later:
            con.execute(sql)
        con.commit()
    finally:
        con.close()
    try:
        # Intention: put in place only where nothing is - a link made where a file already is fails, so a second
        # opener that gave the webs back at the same moment never lays its copy over one already in use.
        os.link(making, target)
    except FileExistsError:
        say(f"webs: {target} was given back by another opener first")
    making.unlink()  # Intention: this run's own making copy - the webs are in place under their name
    say(f"webs: given back from corpus form - {kept.get('rows', 0):,} rows into {target}")
    return target
