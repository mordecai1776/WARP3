# WARP3/warp2/webs/order.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/order.py
#  Used by   : warp2/webs/{use_links,oracle,builder,reader}.py,
#              warp2/ui/webs_tab.py.
#  Uses      : warp2/webs/home.py, warp2/webs/proof.py (read),
#              warp2/webs/settings.py (given_lead), warp2/webs/shared_counts.py
#              (carry: how many of an old web's members each new web holds, BUILD_LOG 2934).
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


# Intention (Muse 1922/1924, BUILD_LOG 1704): what carry() handed on this turn, so the assemble_webs receipt
# shows beside its time that no record was multiplied: the largest share sum seen (before scaling), how many old
# webs needed scaling, and the record counts in and out (out must never pass in).
_SEEN: dict = {}


def _fresh_seen() -> dict:
    """Intention: an empty tally of what carry() handed on."""
    return {"calls": 0, "old_webs": 0, "largest_share_sum": 0.0, "scaled": 0, "n_in": 0.0, "n_out": 0.0}


def carry_seen() -> dict:
    """Intention: the tally since the last ask, handed out and started again (one tally per webs turn)."""
    global _SEEN
    seen = dict(_SEEN or _fresh_seen())
    _SEEN = _fresh_seen()
    for key in ("largest_share_sum", "n_in", "n_out"):
        seen[key] = round(float(seen[key]), 6)
    return seen


def carry(con, old: dict, new: dict) -> None:
    """A web found again keeps the record of the webs it grew from.

    Intention: smooth — when a web gains or loses a member it gets a new
    name, and its record would start again from nothing. Each new web takes
    each old web's record in the share of the old web's members it now holds;
    when the new webs overlap, those shares are scaled so the old record is
    handed on once in all, never multiplied (BUILD_LOG 1703).
    """
    global _SEEN
    if not _SEEN:
        _SEEN = _fresh_seen()
    _SEEN["calls"] += 1
    rows: dict = {}
    # Intention (BUILD_LOG 929): the record is read once, and an old web with no record to carry is not compared
    # with every new web — those comparisons are set intersections of up to 280k members each, W x W of them
    # (~70 s a run measured 2026-10-29), and most webs have no use record yet (151 of 391).
    kept_by_web: dict = {}
    for web, kind, origin, got, n in con.execute("SELECT web, kind, origin, got, n FROM web_use"):
        kept_by_web.setdefault(str(web), []).append((kind, origin, got, n))
    # Intention (2026-11-22, measured: carry_order 546 s of a 5,749 s webs turn): how many of an old web's members
    # each new web holds is counted from the members' side - each member looked up once in which new webs hold it -
    # instead of a set intersection with every new web. The counts are the same; the shares are made in the new
    # webs' order, as before, so every sum below is added in the same order.
    # Intention (BUILD_LOG 2934): the old webs that have a record to carry are counted against the new webs all at
    # once by warp2/webs/shared_counts.py - member by member as above, or with each web as one number of bits when
    # that takes fewer steps (carry_order was 1,796 s of the 2026-12-13 turn). The same counts, in the same order.
    from warp2.webs.shared_counts import shared_counts
    carried = [oid for oid, omembers in old.items() if omembers and kept_by_web.get(str(oid))]
    counted = dict(zip(carried, shared_counts([old[oid] for oid in carried], new)))
    for oid, omembers in old.items():
        if not omembers:
            continue
        kept = kept_by_web.get(str(oid), [])
        if not kept:
            continue
        held = counted[oid]
        shares = {}
        for nid in new:
            if held.get(nid):
                shares[nid] = held[nid] / len(omembers)
        # Intention (Claude, 2026-11-17, BUILD_LOG 1703): new webs overlap, so one old member can sit in several
        # of them and the shares can add up past 1. Then the old record was handed out more than once and grew
        # every round (seen: a record past 1e154 stopped assemble_webs). The shares are scaled to add up to at
        # most 1, so the record is passed on, never multiplied; each web's pass rate (got / n) is unchanged.
        whole = sum(shares.values())
        _SEEN["old_webs"] += 1
        _SEEN["largest_share_sum"] = max(_SEEN["largest_share_sum"], whole)
        _SEEN["n_in"] += sum(float(n) for _k, _o, _g, n in kept)
        if whole > 1.0:
            _SEEN["scaled"] += 1
            shares = {nid: share / whole for nid, share in shares.items()}
        for nid, share in shares.items():
            for kind, origin, got, n in kept:
                pair = rows.setdefault((nid, kind, origin), [0.0, 0.0])
                pair[0] += got * share
                pair[1] += n * share
    _SEEN["n_out"] += sum(n for _g, n in rows.values())
    con.executemany("DELETE FROM web_use WHERE web = ?", [(w,) for w in old])
    con.executemany("INSERT OR REPLACE INTO web_use VALUES (?, ?, ?, ?, ?)",
                    [(w, k, o, g, n) for (w, k, o), (g, n) in rows.items()])
