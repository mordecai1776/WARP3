# WARP2/warp2/webs/eat_old.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/eat_old.py
#  Used by   : warp2/webs/builder.py (waits for it, then keeps it caught up),
#              warp2/run.py (`eat_old_webs`, run by EAT_OLD_WEBS.bat),
#              warp2/webs/tests/test_eat_old.py.
#  Uses      : warp2/store/web_membership.py (the old webs' rules — read only),
#              warp2/store/overgraph.py (carry — the existing tag system),
#              warp2/store/store.py (the fact view, read), warp2/webs/home.py.
#  Description:
#    The new webs eat the old ones, keeping everything they held:
#      1. a copy of the old webs as they stand, in state/webs/old/: their
#         rules and what feeds each, their last readings (webs.json), every
#         thing's count of facts in each web, what crosses between webs, and
#         the same-name meetings. Nothing is dropped; this is the record.
#      2. through the existing tag system first: every thing is hung off the
#         category tag `tag:web=<name>` of each old web it has facts in
#         (overgraph.carry), so the old grouping is ordinary tags the whole
#         KG can search and the meaning webs read.
#      3. into the new webs: each old web becomes a web of kind "old", each
#         thing a member with a strength that is its share of its facts in
#         that web (so a thing mostly in one web belongs to it most); the
#         crossings become connections between those webs; the same-name
#         meetings become given links that never fade.
#    It keeps its place, so it can be stopped and run again, and after the
#    first full run it only takes in what arrived since.
#  User intention (Andrew, 2026-09-24): "all the old webs need to get
#    converted first with the existing tag system. The new should eat the old
#    and gain all that it had in it in its connections ... we need to try to
#    keep all the data that was stored in its structure."
# ============================================================================
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from warp2.webs.home import db, folder

OLD = "old"
TAG_ATTR = "web"
# Intention: how often the crossings are counted again in full (seconds).
FULL_COUNT_EVERY = 24 * 3600


def home(state_dir) -> Path:
    """Intention: state/webs/old — the copy of the old webs, made once."""
    path = folder(state_dir) / "old"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _meta(con, name: str, default: str = "") -> str:
    """Intention: one small reading kept in the webs' meta table."""
    row = con.execute("SELECT value FROM meta WHERE name = ?", (name,)).fetchone()
    return str(row[0]) if row else default


def _set(con, name: str, value) -> None:
    """Intention: one small reading written."""
    con.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (name, str(value)))


def web_id(name: str) -> str:
    """Intention: the new name of an old web."""
    return f"{OLD}:{name}"


def distribution(store, since: str = "", subjects=None) -> dict:
    """{thing: {old web: how many of its live facts are in it}}.

    Intention: the old webs were never stored as lists — a fact's web is
    worked out by the rules. So the whole of their structure is this count,
    read by the rules themselves. With `since`, only things with a fact
    recorded since then; with `subjects`, only those things.
    """
    from warp2.store import web_membership as membership
    if subjects is not None:
        out: dict = {}
        subjects = list(subjects)
        for start in range(0, len(subjects), 500):
            part = subjects[start:start + 500]
            marks = ",".join("?" * len(part))
            out.update(_counts(store, membership, f"valid_to IS NULL AND subject IN ({marks})", part))
        return out
    where, args = "valid_to IS NULL", []
    if since:
        where += " AND subject IN (SELECT DISTINCT subject FROM fact WHERE recorded_at >= ?)"
        args.append(since)
    return _counts(store, membership, where, args)


def _counts(store, membership, where: str, args) -> dict:
    """Intention: the grouped count for one WHERE, as {thing: {web: n}}."""
    out: dict = {}
    for subject, web, n in store.view.rows(
            f"SELECT subject, {membership.case()}, count(*) FROM fact WHERE {where} GROUP BY subject, web",
            tuple(args)):
        out.setdefault(str(subject), {})[str(web)] = int(n)
    return out


def same_names(store, since: str = "") -> list:
    """Intention: every same-name meeting the old joins wrote: (thing, the web it met in, the other thing)."""
    where = "valid_to IS NULL AND attr LIKE 'same_name_in:%'" + (" AND recorded_at >= ?" if since else "")
    return [(str(s), str(a).split(":", 1)[1], str(v))
            for s, a, v in store.view.rows(f"SELECT subject, attr, value FROM fact WHERE {where}",
                                           (since,) if since else ())]


def crossings(dist: dict) -> dict:
    """Intention: {(web, web): how many things have facts in both} — what the old webs shared."""
    out: dict = {}
    for webs in dist.values():
        names = sorted(w for w, n in webs.items() if n > 0)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                out[(a, b)] = out.get((a, b), 0) + 1
    return out


def snapshot(store, state_dir, say=print) -> dict:
    """The old webs copied as they stand, once; the new webs made ready to take them.

    Intention: the time is taken BEFORE the reading, so anything written
    while it reads is caught up afterwards rather than missed.
    """
    from warp2.store import web_membership as membership
    from warp2.util import now_iso
    con = db(state_dir)
    if _meta(con, "old_snapshot_at"):
        con.close()
        return {"did": "already copied"}
    at = now_iso()
    say("Reading the old webs by their own rules (one pass over the live facts) ...")
    started = time.time()
    dist = distribution(store)
    say(f"  {len(dist)} things, in {time.time() - started:.1f} s")
    out = home(state_dir)
    with (out / "distribution.jsonl").open("w", encoding="utf-8") as f:
        for subject in sorted(dist):
            f.write(json.dumps({"subject": subject, "webs": dist[subject]}, ensure_ascii=False) + "\n")
    (out / "rules.json").write_text(json.dumps({
        "rules": [list(r) for r in membership.RULES], "webs": list(membership.WEBS),
        "fed_by": membership.FED_BY, "copied_at": at}, indent=1, ensure_ascii=False), encoding="utf-8")
    readings = Path(state_dir) / "knowledge" / "webs.json"
    if readings.exists():
        shutil.copy2(readings, out / "readings.json")
    met = same_names(store)
    with (out / "same_names.jsonl").open("w", encoding="utf-8") as f:
        for subject, web, other in met:
            f.write(json.dumps({"subject": subject, "web": web, "other": other}, ensure_ascii=False) + "\n")
    crossed = crossings(dist)
    (out / "crossings.json").write_text(json.dumps(
        [{"a": a, "b": b, "shared": n} for (a, b), n in sorted(crossed.items())], indent=1), encoding="utf-8")
    say(f"  copied to {out}: {len(met)} same-name meeting(s), {len(crossed)} pair(s) of webs that cross")
    with con:
        for name in membership.WEBS:
            con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (web_id(name), OLD, name, 0, 0.5, 0.0, 0.0, 0))
        con.executemany("INSERT OR REPLACE INTO web_cross VALUES (?, ?, ?)",
                        [(web_id(a), web_id(b), n) for (a, b), n in crossed.items()])
        con.executemany("INSERT OR IGNORE INTO given_link VALUES (?, ?, ?)",
                        [(min(s, o), max(s, o), f"same name, in the old {w} web") for s, w, o in met if s != o])
        _set(con, "old_snapshot_at", at)
        _set(con, "old_cursor", 0)
        _set(con, "old_total", len(dist))
    con.close()
    return {"did": "copied", "things": len(dist), "same_names": len(met), "crossings": len(crossed)}


def take(con, overgraph, subject: str, webs: dict) -> int:
    """One thing taken in: tagged with each old web it is in, and a member of each by its share.

    Intention: the tag first (the existing tag system), then the new web.
    A thing the oracle already set apart from a web is not put back.
    """
    from warp2.webs import arbiter
    # Intention: the old webs' own tags are what this conversion made; they
    # are not things the old webs held, so they are never made members.
    if subject.startswith(f"tag:{TAG_ATTR}="):
        return 0
    total = sum(webs.values()) or 1
    con.execute(f"DELETE FROM member WHERE subject = ? AND web LIKE '{OLD}:%'", (subject,))
    tagged = 0
    for name, n in sorted(webs.items()):
        if n <= 0:
            continue
        if overgraph is not None:
            tagged += int(overgraph.carry(subject, TAG_ATTR, name).get("tags", 0))
        if not arbiter.apart(con, name, subject):
            con.execute("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", (web_id(name), subject, n / total))
    return tagged


def _sizes(con) -> None:
    """Intention: each old web's size, as its members now stand."""
    con.execute(f"UPDATE web SET size = (SELECT COUNT(*) FROM member WHERE member.web = web.id) "
                f"WHERE kind = '{OLD}'")


def _crossings(con) -> None:
    """Intention: how many things each two old webs share, counted again from their members."""
    con.execute(f"DELETE FROM web_cross WHERE a LIKE '{OLD}:%' AND b LIKE '{OLD}:%'")
    con.execute(f"INSERT INTO web_cross SELECT x.web, y.web, COUNT(*) FROM member x "
                f"JOIN member y ON x.subject = y.subject AND x.web < y.web "
                f"WHERE x.web LIKE '{OLD}:%' AND y.web LIKE '{OLD}:%' GROUP BY x.web, y.web")


def _pairs(con, subjects) -> dict:
    """{(old web, old web): how many of these things are members of both}.

    Intention: the crossings of only the things named, read from their
    member rows, so a catch-up counts what changed and not every old web
    again (Claude, 2026-10-28: the full self-join on a 6 GB webs file had
    grown to over 1600 s a turn and held the whole loop).
    """
    out: dict = {}
    subjects = list(subjects)
    for start in range(0, len(subjects), 500):
        part = subjects[start:start + 500]
        marks = ",".join("?" * len(part))
        rows = con.execute(f"SELECT x.web, y.web, COUNT(*) FROM member x "
                           f"JOIN member y ON x.subject = y.subject AND x.web < y.web "
                           f"WHERE x.subject IN ({marks}) AND x.web LIKE '{OLD}:%' AND y.web LIKE '{OLD}:%' "
                           f"GROUP BY x.web, y.web", part)
        for a, b, n in rows:
            out[(a, b)] = out.get((a, b), 0) + int(n)
    return out


def _shift_crossings(con, before: dict, after: dict) -> None:
    """Intention: the stored crossings moved by what changed — old pairs taken off, new pairs put on.

    A pair that no longer shares anything is removed, as the full count
    would leave it out.
    """
    change: dict = {}
    for pair, n in before.items():
        change[pair] = change.get(pair, 0) - n
    for pair, n in after.items():
        change[pair] = change.get(pair, 0) + n
    moved = [(a, b, n) for (a, b), n in change.items() if n]
    con.executemany("INSERT INTO web_cross VALUES (?, ?, ?) ON CONFLICT (a, b) "
                    "DO UPDATE SET shared = shared + excluded.shared", moved)
    con.executemany("DELETE FROM web_cross WHERE a = ? AND b = ? AND shared <= 0",
                    [(a, b) for a, b, _n in moved])


def eat(store, overgraph, state_dir, most: int | None = None, say=print) -> dict:
    """The copied things taken in from where it last stopped; all of them unless `most` is given.

    Intention: its place is written each time it says how far it has got, so
    stopping it loses at most what it did since the last line.
    """
    con = db(state_dir)
    cursor = int(_meta(con, "old_cursor", "0") or 0)
    total = int(_meta(con, "old_total", "0") or 0)
    path = home(state_dir) / "distribution.jsonl"
    done = tagged = 0
    started = last = time.time()
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f):
            if number < cursor:
                continue
            if most is not None and done >= most:
                break
            row = json.loads(line)
            tagged += take(con, overgraph, row["subject"], row["webs"])
            done += 1
            if time.time() - last >= 2.0:
                _set(con, "old_cursor", cursor + done)
                con.commit()
                last = time.time()
                rate = done / max(last - started, 1e-9)
                say(f"  {cursor + done} of {total} things taken in ({rate:.0f} a second, "
                    f"about {max(0, total - cursor - done) / max(rate, 1e-9) / 60:.1f} min left)")
    with con:
        _set(con, "old_cursor", cursor + done)
        if cursor + done >= total:
            _set(con, "old_eaten", 1)
            _crossings(con)
        _sizes(con)
    con.close()
    return {"taken": done, "tags": tagged, "at": cursor + done, "of": total, "done": cursor + done >= total}


def eaten(state_dir) -> bool:
    """Intention: whether every old web has been taken in once."""
    con = db(state_dir)
    try:
        return _meta(con, "old_eaten") == "1"
    finally:
        con.close()


def catch_up(store, overgraph, state_dir) -> dict:
    """Intention: what the old rules would put in a web since the last look, taken in the same way."""
    from warp2.util import now_iso
    con = db(state_dir)
    since = _meta(con, "old_snapshot_at")
    if not since:
        con.close()
        return {"things": 0, "same_names": 0, "why": "the old webs were never copied"}
    at = now_iso()
    dist = distribution(store, since=since)
    met = same_names(store, since=since)
    with con:
        # Intention: a full count the first time and once a day after, so
        # the stored crossings start true and anything else that moved an
        # old member (the oracle setting one apart) is set right; between
        # those, only the changed things move them.
        if time.time() - float(_meta(con, "old_cross_full_at", "0") or 0) >= FULL_COUNT_EVERY:
            _crossings(con)
            _set(con, "old_cross_full_at", time.time())
        before = _pairs(con, dist)
        for subject, webs in dist.items():
            take(con, overgraph, subject, webs)
        con.executemany("INSERT OR IGNORE INTO given_link VALUES (?, ?, ?)",
                        [(min(s, o), max(s, o), f"same name, in the old {w} web") for s, w, o in met if s != o])
        if dist:
            _shift_crossings(con, before, _pairs(con, dist))
            _sizes(con)
        _set(con, "old_snapshot_at", at)
    con.close()
    return {"things": len(dist), "same_names": len(met)}


def given_links(state_dir) -> list:
    """Intention: (a, b) for every link carried over from the old webs."""
    con = db(state_dir)
    try:
        return [(a, b) for a, b in con.execute("SELECT a, b FROM given_link")]
    finally:
        con.close()
