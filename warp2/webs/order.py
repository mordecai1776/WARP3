# WARP2/warp2/webs/order.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/order.py
#  Used by   : warp2/webs/{use_links,oracle,builder,reader}.py,
#              warp2/ui/webs_tab.py.
#  Uses      : warp2/webs/home.py, warp2/webs/proof.py (read),
#              warp2/webs/settings.py (given_lead).
#  Description:
#    The webs put in order for each kind of work by how much they helped it,
#    counted two ways: when what they brought was GIVEN (found outside) and
#    when it was DONE (made here). Each is a pass rate with its own count.
#    How much each counts is its record: given knowledge leads at the start
#    (by the learned given_lead), and done work takes over as its own record
#    grows — a gradient, never a switch.
#  User intention (Andrew, 2026-09-24): "knowledge of what is given vs what
#    if done in the warp" and webs that order themselves.
# ============================================================================
from __future__ import annotations

import sys

from warp2.webs import proof, settings
from warp2.webs.home import db, is_web


def webs_of(con, subjects) -> dict:
    """Intention: {web: [the subjects of these it holds]} — which webs a context touched."""
    subjects = list(subjects)
    out: dict = {}
    for start in range(0, len(subjects), 500):
        part = subjects[start:start + 500]
        marks = ",".join("?" * len(part))
        for web, subject in con.execute(f"SELECT web, subject FROM member WHERE subject IN ({marks})", part):
            out.setdefault(web, []).append(subject)
    return out


def count(state_dir, con, kind: str, shares: dict, outcome: float) -> int:
    """Intention: one unit's outcome counted for every web it drew on, by share and origin; how many webs."""
    touched = webs_of(con, [t for t in shares if not is_web(t)])
    for web in (t for t in shares if is_web(t)):
        touched.setdefault(web, []).append(web)
    for web, members in touched.items():
        for subject in members:
            # Intention: a web credited as itself is work done here.
            origin = proof.DONE if subject == web else proof.read(state_dir, subject, con)[1]
            share = float(shares.get(subject) or 0.0)
            row = con.execute("SELECT got, n FROM web_use WHERE web = ? AND kind = ? AND origin = ?",
                              (web, kind, origin)).fetchone()
            got, n = row if row else (0.0, 0.0)
            con.execute("INSERT OR REPLACE INTO web_use VALUES (?, ?, ?, ?, ?)",
                        (web, kind, origin, got + share * outcome, n + share))
    return len(touched)


def tallies(con, web: str, kind: str = "") -> dict:
    """Intention: {given: (got, n), done: (got, n)} for one web, one kind or all kinds."""
    out = {proof.GIVEN: [0.0, 0.0], proof.DONE: [0.0, 0.0]}
    query = "SELECT origin, got, n FROM web_use WHERE web = ?" + (" AND kind = ?" if kind else "")
    for origin, got, n in con.execute(query, (web, kind) if kind else (web,)):
        pair = out.setdefault(origin, [0.0, 0.0])
        pair[0] += got
        pair[1] += n
    return {k: tuple(v) for k, v in out.items()}


def lift(state_dir, con, web: str, kind: str = "") -> float:
    """How much a web helps this kind of work, 0 to 1.

    Intention: each origin's pass rate (counted from one even start so an
    unused web reads a half, not nothing), weighted by the learned lead plus
    its own count — so the origin with more record leads, smoothly.
    """
    counts = tallies(con, web, kind)
    lead = settings.value(state_dir, "given_lead")
    g_got, g_n = counts[proof.GIVEN]
    d_got, d_n = counts[proof.DONE]
    w_given, w_done = lead + g_n, (1.0 - lead) + d_n
    given = (g_got + 1.0) / (g_n + 2.0)
    done = (d_got + 1.0) / (d_n + 2.0)
    return (w_given * given + w_done * done) / (w_given + w_done)


def order(state_dir, kind: str = "") -> list:
    """Intention: [(web, lift)] best first, for one kind of work; also kept on each web for the cockpit."""
    con = db(state_dir)
    with con:
        ranked = []
        for (web,) in con.execute("SELECT id FROM web").fetchall():
            ranked.append((web, lift(state_dir, con, web, kind)))
            if not kind:
                counts = tallies(con, web)
                con.execute("UPDATE web SET score = ?, given = ?, done = ? WHERE id = ?",
                            (ranked[-1][1], counts[proof.GIVEN][1], counts[proof.DONE][1], web))
    con.close()
    ranked.sort(key=lambda pair: (-pair[1], pair[0]))
    return ranked


def members_of(con, kind: str) -> dict:
    """Intention: {web: set of members} for every web of one kind, as it stands."""
    out: dict = {}
    # Intention (Remy 2026-11-01): one string per subject however many webs hold it (sqlite gives a new str per row).
    one = sys.intern
    for web, subject in con.execute(
            "SELECT m.web, m.subject FROM member m JOIN web w ON w.id = m.web WHERE w.kind = ?", (kind,)):
        out.setdefault(web, set()).add(one(subject))
    return out


def carry(con, old: dict, new: dict) -> None:
    """A web found again keeps the record of the webs it grew from.

    Intention: smooth — when a web gains or loses a member it gets a new
    name, and its record would start again from nothing. Each new web takes
    each old web's record in the share of the old web's members it now holds.
    """
    rows: dict = {}
    # Intention (BUILD_LOG 929): the record is read once, and an old web with no record to carry is not compared
    # with every new web — those comparisons are set intersections of up to 280k members each, W x W of them
    # (~70 s a run measured 2026-10-29), and most webs have no use record yet (151 of 391).
    kept_by_web: dict = {}
    for web, kind, origin, got, n in con.execute("SELECT web, kind, origin, got, n FROM web_use"):
        kept_by_web.setdefault(str(web), []).append((kind, origin, got, n))
    for oid, omembers in old.items():
        if not omembers:
            continue
        kept = kept_by_web.get(str(oid), [])
        if not kept:
            continue
        for nid, nmembers in new.items():
            share = len(omembers & nmembers) / len(omembers)
            if share <= 0:
                continue
            for kind, origin, got, n in kept:
                pair = rows.setdefault((nid, kind, origin), [0.0, 0.0])
                pair[0] += got * share
                pair[1] += n * share
    con.executemany("DELETE FROM web_use WHERE web = ?", [(w,) for w in old])
    con.executemany("INSERT OR REPLACE INTO web_use VALUES (?, ?, ?, ?, ?)",
                    [(w, k, o, g, n) for (w, k, o), (g, n) in rows.items()])
