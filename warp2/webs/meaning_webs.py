# WARP2/warp2/webs/meaning_webs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/meaning_webs.py
#  Used by   : warp2/webs/builder.py.
#  Uses      : warp2/webs/home.py, warp2/webs/settings.py (iceberg, vigilance),
#              warp2/webs/order.py (carry), warp2/webs/arbiter.py (apart),
#              warp2/store/overgraph.py (terms_of, read only),
#              warp2/webs/web_tags.py (existing web tags keep their names).
#  Description:
#    The meaning webs, by Formal Concept Analysis: a web is the largest set
#    of things that share exactly a set of tags. For the same tags there is
#    one answer, so they are provable, not guessed. Only webs that hold at
#    least the iceberg share of things are kept (a learned setting). Then,
#    like Adaptive Resonance, a thing that shares only part of a web's tags
#    joins it if the part is at least the vigilance (learned), with that
#    part as its strength — so membership is a gradient, not in or out.
#    Which web is more general than which is kept too, so the webs link.
#    Tags are read a few at a time: as many new things as are known already
#    plus one, and as many of the oldest again, so the work grows with the
#    KG, never all at once.
#  User intention (Andrew, 2026-09-24): "categorical separation" that is
#    provable, with "settings that can be set".
# ============================================================================
from __future__ import annotations

import math
import sys

from warp2.webs import settings
from warp2.webs.home import db, tick

MEANING = "meaning"


def read_terms(state_dir, overgraph, subjects) -> dict:
    """The tags of some new subjects, and as many of the oldest read again.

    Intention: smooth growth — each turn takes as many new things as are
    already known, plus one (1, 2, 4, 8 ...), so a turn's work follows the
    size of what is already built and the first turn on a big KG is small.
    """
    con = db(state_dir)
    with con:
        now = tick(con)
        known = {r[0]: r[1] for r in con.execute("SELECT subject, tick FROM term_read")}
        new = [s for s in subjects if s not in known][:len(known) + 1]
        old = sorted((t, s) for s, t in known.items())[:len(new) + 1]
        todo = new + [s for _t, s in old]
        for subject in todo:
            con.execute("DELETE FROM term WHERE subject = ?", (subject,))
            con.executemany("INSERT OR IGNORE INTO term VALUES (?, ?)",
                            [(subject, t) for t in overgraph.terms_of(subject)])
            con.execute("INSERT OR REPLACE INTO term_read VALUES (?, ?)", (subject, now))
    con.close()
    return {"read": len(todo), "known": len(known) + len(new)}


def context(con) -> dict:
    """Intention: {subject: set of tags} as last read; things with no tags are left out."""
    out: dict = {}
    # Intention (Remy 2026-11-01): one string per name, not one per row. sqlite hands back a new str for every
    # row, so each tag was kept once per thing that has it and each subject once per web it is in (the webs turn
    # took the runner to 12.5 GB private, 2026-11-01 08:02). Interned names compare the same; only copies go.
    one = sys.intern
    for subject, term in con.execute("SELECT subject, term FROM term"):
        out.setdefault(one(subject), set()).add(one(term))
    return out


def concepts(things: dict, least: int) -> list:
    """Every formal concept holding at least `least` things: [(extent, intent)].

    Intention: extents are closed under meeting — each concept's things are
    where two others' things meet — so starting from each tag's things and
    meeting them until nothing new comes gives every concept, and only those.
    """
    by_tag: dict = {}
    for subject, tags in things.items():
        for t in tags:
            by_tag.setdefault(t, set()).add(subject)
    found = {frozenset(e) for e in by_tag.values() if len(e) >= least}
    fresh = list(found)
    while fresh:
        made = []
        for e in fresh:
            for f in list(found):
                g = e & f
                if len(g) >= least and g not in found:
                    found.add(g)
                    made.append(g)
        fresh = made
    out = []
    for extent in found:
        intent = frozenset.intersection(*(frozenset(things[s]) for s in extent))
        if intent:
            out.append((extent, intent))
    return sorted(out, key=lambda c: (-len(c[0]), sorted(c[1])))


def covers(found: list) -> list:
    """Intention: (general, specific) for each concept and the concepts right above it in the lattice."""
    pairs = []
    for i, (e, _t) in enumerate(found):
        above = [j for j, (f, _u) in enumerate(found) if j != i and e < f]
        for j in above:
            if not any(k != j and e < found[k][0] < found[j][0] for k in above):
                pairs.append((j, i))
    return pairs



def _name(intent) -> str:
    """Intention: a readable name — its tags without their prefixes."""
    return ", ".join(sorted(t.split(":", 1)[-1] for t in intent))


def write(state_dir) -> dict:
    """Intention: the meaning webs found again from the tags read so far; what was found."""
    from warp2.webs import arbiter, order, web_tags
    con = db(state_dir)
    with con:
        things = context(con)
        least = max(2, math.ceil(settings.value(state_dir, "iceberg") * len(things)))
        vigilance = settings.value(state_dir, "vigilance")
        found = concepts(things, least)
        before = order.members_of(con, MEANING)
        # Intention (BUILD_LOG 914): the members as they stand, with their strengths, so a web whose members did not
        # change is left as it is — before, every run deleted and rewrote every membership row (7.08 million,
        # measured 2026-10-29) whether anything moved or not, and the webs file grew to 6.3 GB.
        standing = _standing_members(con, before)
        con.execute("DELETE FROM web WHERE kind = ?", (MEANING,))
        con.execute("DELETE FROM web_link")
        now = tick(con)
        by_tag: dict = {}
        for subject, tags in things.items():
            for t in tags:
                by_tag.setdefault(t, set()).add(subject)
        # Intention (BUILD_LOG 914): the oracle's "apart" answers read once, not once per nearby thing.
        set_apart = arbiter.apart_set(con)
        made = []
        for extent, intent in found:
            hub = _name(intent)
            near = set().union(*(by_tag.get(t, set()) for t in intent))
            held = {}
            for subject in near:
                tags = things[subject]
                fit = 1.0 if subject in extent else len(tags & intent) / len(intent)
                if fit >= (1.0 if subject in extent else vigilance) and (hub, subject) not in set_apart:
                    held[subject] = fit
            made.append((hub, len(extent), held))
        # Intention: EXISTING WEB TAGS KEEP THEIR NAMES (web_tags.py): a
        # concept whose things are mostly those of a meaning web already there
        # is that web, changed; a new one is made only when none fits.
        pairs = web_tags.match(before, [list(h) for _n, _s, h in made], vigilance, MEANING, now)
        web_tags.parents(con, pairs)
        ids = [wid for wid, _p in pairs]
        # Intention: several concepts may match ONE standing web (web_tags.match); their members join under that id
        # as they always did (the later fit for a subject wins, as INSERT OR REPLACE did), and the web is compared
        # and rewritten once, whole.
        wanted: dict = {}
        for (hub, size, held), wid in zip(made, ids):
            con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (wid, MEANING, hub, size, 0.5, 0.0, 0.0, now))
            wanted.setdefault(wid, {}).update(held)
        # Intention (BUILD_LOG 929): ONLY THE DIFFERENCE IS WRITTEN. Measured 2026-10-29 after 914: every web's
        # membership shifts a little whenever terms change, so "kept whole" never fired and all 7 million rows
        # were still deleted and written again (the meaning part: 860 s). Now a web's rows that did not change are
        # not touched; members that left are deleted by (web, subject); new and changed ones are written.
        kept_whole, rewritten, written, removed = 0, 0, 0, 0
        for wid, held in wanted.items():
            stand = standing.get(wid, {})
            if stand == held:
                kept_whole += 1
                continue
            rewritten += 1
            gone = [(wid, subject) for subject in stand if subject not in held]
            changed = [(wid, subject, fit) for subject, fit in held.items() if stand.get(subject) != fit]
            con.executemany("DELETE FROM member WHERE web = ? AND subject = ?", gone)
            con.executemany("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", changed)
            written += len(changed)
            removed += len(gone)
        # Intention: a web that is gone (no concept matched it this run) loses its members.
        con.executemany("DELETE FROM member WHERE web = ?", [(w,) for w in before if w not in set(ids)])
        con.executemany("INSERT OR IGNORE INTO web_link VALUES (?, ?)",
                        [(ids[g], ids[s]) for g, s in covers(found)])
        # Intention (Remy 2026-11-01): what is written is let go before the record is carried, so the old and new
        # memberships are not held alongside every other copy of them at once.
        n_webs, n_things = len(found), len(things)
        del made, wanted, standing, by_tag, set_apart, found, things
        order.carry(con, before, order.members_of(con, MEANING))
    con.close()
    return {"webs": n_webs, "things": n_things, "least": least,
            "members_kept_whole": kept_whole, "members_rewritten": rewritten,
            "member_rows_written": written, "member_rows_removed": removed}


def _standing_members(con, before: dict) -> dict:
    """Intention: {web: {subject: strength}} for the meaning webs as they stand, read once."""
    out: dict = {wid: {} for wid in before}
    if not before:
        return out
    for web, subject, strength in con.execute(
            "SELECT m.web, m.subject, m.strength FROM member m JOIN web w ON w.id = m.web WHERE w.kind = ?",
            (MEANING,)):
        out.setdefault(web, {})[sys.intern(subject)] = float(strength)
    return out
