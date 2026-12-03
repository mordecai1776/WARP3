# WARP3/warp2/webs/use_links.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/use_links.py
#  Used by   : warp2/work/loop.py (Loop.tags_helped, after each settled unit),
#              warp2/webs/{use_webs,builder}.py.
#  Uses      : warp2/webs/home.py, warp2/webs/settings.py, warp2/webs/order.py,
#              warp2/tags/tree.py (each unit kept as tags).
#  Description:
#    The use links: every time work settles, each pair of tags that brought
#    its context moves toward how the work went — up when it passed, down
#    when it did not — by how big a part both played. Every link fades a
#    little with each settled unit, so what is not used goes quiet. A link is
#    only made by work that passed; a failure can only weaken a link that is
#    already there (the mistake sets the weight and is never the lesson).
#    Every unit is also kept in state/webs/use.jsonl, so the links can be
#    rebuilt from the start and come out the same.
#  User intention (Andrew, 2026-09-24): "a connection kg above it that is in
#    the form of several interconnected webs that continually self assemble
#    from use."
# ============================================================================
from __future__ import annotations

import json
import math

from warp2.webs import settings
from warp2.webs.home import db, folder, is_web, set_tick, tick


def faded(weight: float, ticks: int, fade: float) -> float:
    """Intention: a link's weight after `ticks` settled units of fading."""
    return float(weight) * (1.0 - float(fade)) ** max(0, int(ticks))


def floor(state_dir) -> float:
    """A weight too small to matter: less than one fade of one strengthening.

    Intention: measured from the settings, not a number picked — below it a
    link has faded past anything a single unit could still tell apart.
    """
    return settings.value(state_dir, "strengthen") * settings.value(state_dir, "fade")


def encode_unit(row: dict) -> dict:
    """One settled unit as tags (Andrew, 2026-09-24: all of the KG in the three types).

    Intention: the unit is a tag of its tick; when, its kind and whether it
    passed are signatures signed onto it; each tag in its context is a tag
    "used in this unit", with its share signed onto that.
    """
    from warp2.tags.tree import Tree
    tree = Tree()
    unit = tree.tag("use", tree.sig(row.get("tick", "")))
    tree.on("stated_at", row.get("at", ""), unit)
    tree.on("work_kind", row.get("kind", ""), unit)
    tree.on("passed", "yes" if row.get("passed") else "no", unit)
    for via, share in sorted((row.get("shares") or {}).items()):
        used = tree.tag(tree.tag("used_in", unit), tree.tag("thing", tree.sig(via)))
        tree.on("share", repr(float(share)), used)
    return {"tags": tree.records, "act": ["used", unit]}


def decode_unit(obj: dict) -> dict:
    """Intention: a unit back out of its tags; an older plain line is read as it is."""
    if "tags" not in obj:
        return obj
    from warp2.tags.tree import Read
    read, unit = Read(obj["tags"]), obj["act"][1]
    signed = read.on(unit)
    shares = {}
    for place, record in enumerate(obj["tags"]):
        if record[0] == "t" and isinstance(record[1], int):
            kind = obj["tags"][record[1]]
            if kind[0] == "t" and kind[1] == "used_in" and kind[2] == unit:
                shares[read.value(read.data(record[2]))] = float(read.on(place).get("share", 0.0))
    return {"tick": int(read.value(read.data(unit)) or 0), "at": signed.get("stated_at", ""),
            "kind": signed.get("work_kind", ""), "passed": signed.get("passed") == "yes", "shares": shares}


def read_log(state_dir):
    """Intention: every settled unit in the use record, oldest first."""
    try:
        lines = (folder(state_dir) / "use.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        try:
            yield decode_unit(json.loads(line))
        except (ValueError, KeyError, IndexError, TypeError):
            continue


def _log(state_dir, row: dict) -> None:
    """Intention: one settled unit kept, as its tags, one line."""
    with (folder(state_dir) / "use.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(encode_unit(row), ensure_ascii=False, sort_keys=True) + "\n")


def move(con, now: int, shares: dict, outcome: float, rate: float, fade: float) -> int:
    """Intention: every pair in one unit's context moved toward its outcome; how many moved."""
    # Intention: only tags of the base are linked; a web that brought context
    # is credited as a web (order.count), never made a member of another web.
    tags = sorted(t for t, s in shares.items() if s > 0 and not is_web(t))
    rows = []
    for i, a in enumerate(tags):
        for b in tags[i + 1:]:
            both = math.sqrt(shares[a] * shares[b])
            old = con.execute("SELECT weight, at FROM link WHERE a = ? AND b = ?", (a, b)).fetchone()
            weight = faded(old[0], now - old[1], fade) if old else 0.0
            weight += rate * both * (outcome - weight)
            if old or weight > 0:
                rows.append((a, b, weight, now))
    con.executemany("INSERT OR REPLACE INTO link VALUES (?, ?, ?, ?)", rows)
    return len(rows)


def record(state_dir, kind: str, shares: dict, passed: bool, at: str = "") -> dict:
    """Intention: one settled unit folded into the links, the web tallies and the log."""
    from warp2.webs import order
    shares = {str(t): float(s) for t, s in (shares or {}).items() if t}
    if not shares:
        return {"moved": 0}
    outcome = 1.0 if passed else 0.0
    con = db(state_dir)
    with con:
        now = tick(con) + 1
        set_tick(con, now)
        moved = move(con, now, shares, outcome, settings.value(state_dir, "strengthen"),
                     settings.value(state_dir, "fade"))
        order.count(state_dir, con, kind, shares, outcome)
    con.close()
    _log(state_dir, {"tick": now, "at": at, "kind": kind, "passed": bool(passed), "shares": shares})
    settings.learn(state_dir, outcome)
    return {"moved": moved, "tick": now}


def links(state_dir) -> list:
    """(a, b, weight now) for every link still worth keeping; the rest are let go.

    Intention: clean — a link that has faded below the floor is removed, and
    it can always be rebuilt from the log.
    """
    con = db(state_dir)
    fade = settings.value(state_dir, "fade")
    least = floor(state_dir)
    with con:
        now = tick(con)
        kept, gone = [], []
        for a, b, weight, at in con.execute("SELECT a, b, weight, at FROM link"):
            w = faded(weight, now - at, fade)
            (kept if w >= least else gone).append((a, b, w))
        con.executemany("DELETE FROM link WHERE a = ? AND b = ?", [(a, b) for a, b, _ in gone])
    con.close()
    return kept


def rebuild(state_dir) -> int:
    """Intention: the links made again from the log alone — the proof they come from use; units read."""
    con = db(state_dir)
    rate, fade = settings.value(state_dir, "strengthen"), settings.value(state_dir, "fade")
    count = 0
    with con:
        con.execute("DELETE FROM link")
        for row in read_log(state_dir):
            count += 1
            move(con, count, row.get("shares") or {}, 1.0 if row.get("passed") else 0.0, rate, fade)
        set_tick(con, count)
    con.close()
    return count
