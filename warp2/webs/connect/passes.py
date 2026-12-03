# WARP3/warp2/webs/connect/passes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/passes.py
#  Used by   : warp2/webs/builder.py (one part of the webs' turn).
#  Uses      : warp2/webs/home.py (db), warp2/webs/connect/{tables,names,
#              slices,sketches,forms,counting,links}.py; (stdlib) time.
#  Description:
#    THE CONNECTED WEB'S PASS, CARRIED FROM TURN TO TURN. A pass walks every
#    thing's tags twice: first for the forms (each tag's min-hashes), then
#    for the links (each source counted once). Each turn goes on from where
#    the last stopped, a slice at a time, each slice sized by how fast rows
#    were read so far and the time the turn has left - so a turn costs what
#    it has time for, never the whole KG at once (the webs' turns once grew
#    from 96 s to 4,048 s doing everything every turn - BUILD_LOG 914, 1328).
#    When the forms are found they replace the last pass's forms; when the
#    links are worked out they replace the last pass's links, and the next
#    pass starts in the next turn. With no time given, a whole pass is done.
#  User intention (Andrew, 2026-11-15 01:43): "connect the webs"; 01:56:
#    remember what failed before. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import time

from warp2.webs.connect import counting, forms, links, sketches, slices, tables
from warp2.webs.connect.names import Names
from warp2.webs.home import db

# Intention: the first slice of a pass on a machine with no measured pace yet - small, so it is a look, not a load.
FIRST_ROWS = 1 << 12
# Intention: with no turn time given (a whole pass asked for) the rows read at once.
WHOLE_ROWS = 1 << 18


def _rows(where: dict, left: float | None) -> int:
    """Intention: how many rows the next slice reads - half of what the time left allows at the pace measured."""
    if left is None:
        return WHOLE_ROWS
    pace = float(where.get("rows_a_second") or 0.0)
    return max(1, int(pace * left / 2.0)) if pace > 0 else FIRST_ROWS


def _forms_done(con, say) -> dict:
    """Intention: the pass's forms found from every tag's min-hashes and put in place of the last forms."""
    tags, sketch, held_by = sketches.all_of(con)
    units, made = forms.units(tags, sketch, say)
    con.execute("DELETE FROM connect_unit")
    con.executemany("INSERT INTO connect_unit VALUES (?, ?, ?)",
                    [(int(t), int(u), int(n)) for t, u, n in zip(tags, units, held_by)])
    con.execute("DELETE FROM connect_sketch")
    return {"tags": int(len(tags)), "forms": int(len(set(units.tolist()))), "joined_by_level": made}


def turn(state_dir, seconds: float | None = None, say=None) -> dict:
    """Intention: as much of the pass as `seconds` allows (None: the rest of the pass); what it did."""
    began = time.monotonic()
    deadline = None if seconds is None else began + max(0.0, float(seconds))
    con = db(state_dir)
    try:
        with con:
            tables.ensure(con)
        where = tables.place(con)
        names = Names(con)
        held = None
        did = {"phase": where["phase"], "pass": where["pass"], "things": 0, "rows": 0}
        while True:
            left = None if deadline is None else deadline - time.monotonic()
            # Intention: every turn moves the pass on by at least one slice (a turn with no time left reads one thing).
            if left is not None and left <= 0 and did["rows"]:
                break
            t0 = time.monotonic()
            things, tags, last = slices.after(con, where["after"], _rows(where, left))
            with con:
                if where["phase"] == "forms":
                    if len(things) == 0:
                        did["forms"] = _forms_done(con, say)
                        where.update(phase="links", after=-1)
                    else:
                        sketches.take(con, things, names.folded(tags))
                        where["after"] = last
                else:
                    if len(things) == 0:
                        did["finished"] = links.finish(con)
                        where.update(phase="forms", after=-1, finished=did["finished"])
                        where["pass"] = int(where["pass"]) + 1
                        tables.keep_place(con, where)
                        break
                    held = held or counting.Counted(con)
                    folded = names.folded(tags)
                    counting.take(con, held, things, folded, names.words(tags))
                    where["after"] = last
                spent = time.monotonic() - t0
                if len(tags) and spent > 0:
                    where["rows_a_second"] = len(tags) / spent
                did["things"] += int(len(slices.starts(things)))
                did["rows"] += int(len(tags))
                tables.keep_place(con, where)
            if say is not None:
                say(f"connect: {where['phase']} - {did['things']:,} things, {did['rows']:,} rows this turn, "
                    f"{where['rows_a_second']:,.0f} rows a second")
        did.update(now=where["phase"], after=where["after"], seconds=round(time.monotonic() - began, 3))
        return did
    finally:
        con.close()
