# WARP3/warp2/webs/web_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/web_tags.py
#  Used by   : warp2/webs/{use_webs,meaning_webs}.py (match), warp2/webs/builder.py (note).
#  Uses      : warp2/webs/home.py, the store's one door (web tags in the KG), warp2/webs/shared_counts.py
#              (how many members a group shares with each web there, BUILD_LOG 2934).
#  Description:
#    (2026-10-26, BUILD_LOG 696: match looks only at old webs a group shares a member with.)
#    (2026-10-26, BUILD_LOG 701: note writes in turns of a few minutes, keeping what it wrote.)
#    (2026-11-06, BUILD_LOG 1271: match may keep names at their own, lower bar - the name bar.)
#    Web tags, formed by use, in families:
#      match — each group found this turn is matched to the web tags already
#              there by how much they share; a group that shares enough (the
#              learned vigilance) IS that web tag, kept under its own name
#              with its change noted; a new web tag is made only when no
#              existing one fits, and it is the child of the web it shares
#              most with, if any — so the webs grow in families.
#      note  — what changed written into the KG, where it is in tags like
#              everything else: a new web tag and its parent, who joined,
#              who left (ended with the why, never deleted), and a web tag
#              no longer formed (ended, with its why).
#  User intention (Andrew, 2026-09-24): "web tags that should be formed in a
#    sort of family structure where it forms new web forms only when needed
#    and the rest are existing web tags with alterations noted. This should
#    be done by use."
# ============================================================================
from __future__ import annotations

import hashlib
import time

from warp2.settings import number
from warp2.webs.home import db

KG_PREFIX = "webtag:"


def overlap(a: set, b: set) -> float:
    """Intention: how much two groups share — the shared part of both together (Jaccard)."""
    return len(a & b) / len(a | b) if a or b else 0.0


def _shared(groups: list, before: dict) -> list:
    """[{old web: members shared}] for each group, only for old webs it shares a member with.

    Intention: the matching is fast as the webs grow (BUILD_LOG 696: assemble_webs
    went 4 min -> 20 min -> stuck, building every group against every old web).
    A group and an old web with nothing shared have overlap 0, which never
    reaches the vigilance and never makes a parent, so they are not looked at.
    """
    # Intention (BUILD_LOG 2934): counted by warp2/webs/shared_counts.py - member by member as before, or with each
    # web as one number of bits when that takes fewer steps (the meaning webs). The same counts.
    from warp2.webs.shared_counts import shared_counts
    return shared_counts([set(g) for g in groups], before)


def match(before: dict, groups: list, vigilance: float, kind: str, tick: int, name_bar: float | None = None) -> list:
    """[(web id, parent id or "")] for each group, in order.

    Intention: the closest pairs are matched first, each old web tag at most
    once, so a web that split keeps its name on its bigger half and the rest
    are its children. Same answer as the full every-pair check (kept in
    archive/2026-10-26_web_tags_match_speed/), only without the pairs that share nothing.

    Intention (BUILD_LOG 1271, muse-1261): a group keeps an old web's name when it shares at least the
    name bar with it; with no name bar given, that is the vigilance, as before.
    """
    vigilance = vigilance if name_bar is None else float(name_bar)
    if vigilance <= 0:
        return _match_every_pair(before, groups, vigilance, kind, tick)
    sizes = [len(set(g)) for g in groups]
    shared = _shared(groups, before)
    share = [{old: n / (sizes[i] + len(before[old]) - n) for old, n in c.items()} for i, c in enumerate(shared)]
    pairs = sorted(((s, i, old) for i, row in enumerate(share) for old, s in row.items() if s >= vigilance),
                   key=lambda p: (-p[0], p[1], p[2]))
    kept, used = {}, set()
    for _s, i, old in pairs:
        if i not in kept and old not in used:
            kept[i] = old
            used.add(old)
    out = []
    for i, group in enumerate(groups):
        if i in kept:
            out.append((kept[i], ""))
            continue
        near = max(((s, old) for old, s in share[i].items()), default=(0.0, ""))
        wid = f"{kind}:" + hashlib.sha256(("|".join(sorted(group)) + f"@{tick}").encode("utf-8")).hexdigest()[:12]
        out.append((wid, near[1] if near[0] > 0 else ""))
    return out


def _match_every_pair(before: dict, groups: list, vigilance: float, kind: str, tick: int) -> list:
    """Intention: the old every-pair matching, used only when the vigilance is 0 or less (then a pair sharing nothing can still match)."""
    pairs = sorted(((overlap(set(g), m), i, old) for i, g in enumerate(groups) for old, m in before.items()),
                   key=lambda p: (-p[0], p[1], p[2]))
    kept, used = {}, set()
    for share, i, old in pairs:
        if share >= vigilance and i not in kept and old not in used:
            kept[i] = old
            used.add(old)
    out = []
    for i, group in enumerate(groups):
        if i in kept:
            out.append((kept[i], ""))
            continue
        near = max(((overlap(set(group), m), old) for old, m in before.items()), default=(0.0, ""))
        wid = f"{kind}:" + hashlib.sha256(("|".join(sorted(group)) + f"@{tick}").encode("utf-8")).hexdigest()[:12]
        out.append((wid, near[1] if near[0] > 0 else ""))
    return out


def parents(con, pairs: list) -> None:
    """Intention: each new web tag's parent kept, so the family can be read back."""
    for wid, parent in pairs:
        if parent:
            con.execute("INSERT OR REPLACE INTO web_parent VALUES (?, ?)", (wid, parent))


def _noted(con) -> dict:
    """Intention: {web: set of members} as last written into the KG."""
    out: dict = {}
    for web, subject in con.execute("SELECT web, subject FROM web_noted"):
        out.setdefault(web, set()).add(subject)
    return out


def note(state_dir, store, noted_kinds=("use", "meaning", "task", "practice"), seconds=None, clock=None) -> dict:
    """What changed in the webs since the last note, written into the KG as web tags.

    Intention: the old webs' own members are already in the KG as their
    tags (tag:web=...), so for them only the web tag itself is written.
    The practice webs (warp2/webs/practice.py, BUILD_LOG 1076) are noted
    with their members like the use, meaning and task webs, so a file's
    practices are joined to it in the KG too.

    Intention (2026-10-26, BUILD_LOG 701): A NOTE IN TURNS, KEEPING WHAT IT
    WROTE. Measured 13:30 UTC: the meaning webs grew from 135,563 noted
    members to 564,625, so one note had 429,074 joins to write at about 7 a
    second (each fact takes the lane lock) — 17 hours inside one side step,
    the whole loop silent since 12:42. And what it had written was only
    recorded at the very end, so a restart began it all again. Now each web's
    joins and leaves are recorded as they are written, and the note stops
    after `seconds` (WARP3_WEB_NOTE_SECONDS, 300 when not set; 0 = no limit)
    with "more_to_do", carrying on next turn from what it recorded. A note
    that finishes ends exactly as before: web_noted is what the webs hold now.
    """
    budget = float(number("WARP3_WEB_NOTE_SECONDS", 300)) if seconds is None else float(seconds)
    clock = clock or time.monotonic
    began = clock()

    def out_of_time() -> bool:
        """Intention: the turn's share is spent (never when there is no limit)."""
        return budget > 0 and clock() - began >= budget

    con = db(state_dir)
    webs = {wid: (kind, name) for wid, kind, name in con.execute("SELECT id, kind, name FROM web")}
    now: dict = {}
    for web, subject in con.execute("SELECT m.web, m.subject FROM member m JOIN web w ON w.id = m.web "
                                    "WHERE w.kind IN (%s)" % ",".join("?" * len(noted_kinds)), noted_kinds):
        now.setdefault(web, set()).add(subject)
    before = _noted(con)
    family = {c: p for c, p in con.execute("SELECT child, parent FROM web_parent")}
    said = {"made": 0, "joined": 0, "left": 0, "ended": 0, "more_to_do": False}
    # Intention (2026-10-26, muse-628): EACH TURN SAYS HOW FAR IT GOT — webs
    # done and left, members written, members still waiting — so a reader
    # mid-run can tell a slow note from a stuck one, not only at the end.
    waiting_at_start = sum(len(now.get(w, set()) ^ before.get(w, set())) for w in webs)
    said.update({"webs": len(webs), "webs_done": 0})
    # Intention: the joins are written as one batch (lock, view check and disk
    # sync shared, warp2/store/store.py `batch`): one at a time they cost ~140 ms
    # each, and 429,074 waiting took 17 hours.
    from warp2.store.store import writing_many
    with writing_many(store):
        for wid, (kind, name) in sorted(webs.items()):
            if out_of_time():
                said["more_to_do"] = True
                break
            subject = KG_PREFIX + wid
            if wid not in before and not store.current(subject=subject, attr="kind"):
                store.assert_fact(subject, "has", attr="kind", value="web")
                store.assert_fact(subject, "has", attr="web_kind", value=kind)
                if wid in family:
                    store.assert_fact(subject, "derives", KG_PREFIX + family[wid])
                said["made"] += 1
            store.assert_fact(subject, "has", attr="name", value=str(name)[:200])
            joined, left = [], []
            for member in sorted(now.get(wid, set()) - before.get(wid, set())):
                if out_of_time():
                    said["more_to_do"] = True
                    break
                store.assert_fact(subject, "contains", member)
                joined.append(member)
                said["joined"] += 1
            for member in sorted(before.get(wid, set()) - now.get(wid, set())):
                if said["more_to_do"] or out_of_time():
                    said["more_to_do"] = True
                    break
                for fact in store.current(subject=subject, relation="contains", obj=member):
                    store.invalidate(fact["key"], reason="left the web: it no longer fits by use")
                left.append(member)
                said["left"] += 1
            # Intention: what this web's part of the note wrote is kept at once.
            with con:
                con.executemany("INSERT OR IGNORE INTO web_noted VALUES (?, ?)", [(wid, m) for m in joined])
                con.executemany("DELETE FROM web_noted WHERE web = ? AND subject = ?", [(wid, m) for m in left])
            if said["more_to_do"]:
                break
            said["webs_done"] += 1
    said["webs_left"] = len(webs) - said["webs_done"]
    said["waiting"] = max(0, waiting_at_start - said["joined"] - said["left"])
    if said["more_to_do"]:
        con.close()
        return said
    for wid in sorted(set(before) - set(webs)):
        for fact in store.current(subject=KG_PREFIX + wid, attr="kind"):
            store.invalidate(fact["key"], reason="the web is no longer formed by use")
        said["ended"] += 1
    with con:
        con.execute("DELETE FROM web_noted")
        con.executemany("INSERT INTO web_noted VALUES (?, ?)",
                        [(w, s) for w, members in now.items() for s in members])
    con.close()
    return said
