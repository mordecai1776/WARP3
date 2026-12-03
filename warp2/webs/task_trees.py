# WARP3/warp2/webs/task_trees.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/task_trees.py
#  Used by   : warp2/webs/builder.py.
#  Uses      : warp2/make/book.py (JobBook) and warp2/make/home.py (jobs),
#              warp2/webs/home.py, warp2/webs/order.py (carry),
#              warp2/webs/arbiter.py (offer_fact), warp2/webs/proof.py.
#  Description:
#    Each make-cycle job's tree — task, plan, breakdown, parts, and what each
#    stage looked up — kept as its own web, apart from every other. A new
#    task never rewrites an old one (the task trees are separate, like
#    options: a tree whose job passed is one reusable unit). What shows up
#    together in two or more trees whose jobs passed is offered to the base
#    as a pattern, "done, proven across N tasks" — the slow store learning
#    from the fast one, and only from what repeated and worked.
#  User intention (Andrew, 2026-09-24): "separation of task trees" and stock
#    knowledge kept apart from what previous tasks did.
# ============================================================================
from __future__ import annotations

import hashlib
import json

from warp2.webs.home import db, tick

TASK = "task"


def _jobs(state_dir) -> list:
    """Intention: every job's saved row — open ones and finished ones."""
    from warp2.make.book import JobBook
    from warp2.make.home import jobs
    rows = [job.row for job in JobBook(state_dir).all()]
    for path in sorted((jobs(state_dir) / "done").glob("*.json")):
        try:
            rows.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return rows


def members(row: dict) -> list:
    """Intention: what a job's tree touched in the base — its target, what it is about, what it looked up."""
    found = {str(row.get("target") or ""), str(row.get("target_about") or "")}
    for node in (row.get("nodes") or {}).values():
        found.update(str(n) for n in node.get("needs") or [])
    return sorted(f for f in found if f)


def passed(row: dict) -> bool:
    """Intention: whether the whole job passed its final evaluation."""
    final = row.get("final") or {}
    return bool(final.get("passed")) if isinstance(final, dict) else False


def share_done(row: dict) -> float:
    """Intention: how far the tree got — the share of its nodes that passed."""
    nodes = list((row.get("nodes") or {}).values())
    return sum(1 for n in nodes if n.get("status") == "done") / len(nodes) if nodes else 0.0


def write(state_dir) -> dict:
    """Intention: one web per job tree, put in place of the last reading; how many and how many passed."""
    from warp2.webs import order
    rows = _jobs(state_dir)
    con = db(state_dir)
    with con:
        before = order.members_of(con, TASK)
        con.executemany("DELETE FROM member WHERE web = ?", [(w,) for w in before])
        con.execute("DELETE FROM web WHERE kind = ?", (TASK,))
        now = tick(con)
        count = 0
        for row in rows:
            held = members(row)
            if not held:
                continue
            wid = f"{TASK}:{row.get('item')}"
            con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (wid, TASK, str(row.get("item")), len(held), share_done(row), 0.0, 0.0, now))
            con.executemany("INSERT OR REPLACE INTO member VALUES (?, ?, ?)",
                            [(wid, m, 1.0 if passed(row) else share_done(row)) for m in held])
            count += 1
        order.carry(con, before, order.members_of(con, TASK))
    con.close()
    return {"trees": count, "passed": sum(1 for r in rows if passed(r))}


def patterns(state_dir) -> list:
    """Intention: [(a, b, the passed jobs they were in together)] for pairs in two or more passed trees."""
    together: dict = {}
    for row in _jobs(state_dir):
        if not passed(row):
            continue
        held = members(row)
        for i, a in enumerate(held):
            for b in held[i + 1:]:
                together.setdefault((a, b), []).append(str(row.get("item")))
    return sorted(((a, b, jobs) for (a, b), jobs in together.items() if len(jobs) >= 2),
                  key=lambda p: (-len(p[2]), p[0], p[1]))


def consolidate(state_dir, store) -> dict:
    """Intention: each repeated, proven pattern offered to the base through the arbiter; how many went in."""
    from warp2.webs import arbiter, proof
    went = 0
    found = patterns(state_dir)
    for a, b, jobs in found:
        subject = "pattern:" + hashlib.sha256(f"{a}|{b}".encode("utf-8")).hexdigest()[:16]
        facts = [
            {"subject": subject, "relation": "has", "attr": "kind", "value": "pattern"},
            {"subject": subject, "relation": "contains", "obj": a},
            {"subject": subject, "relation": "contains", "obj": b},
            {"subject": subject, "relation": "has", "attr": "proven_across", "value": str(len(jobs))},
            {"subject": subject, "relation": "has", "attr": "origin", "value": proof.DONE},
        ]
        said = arbiter.offer_fact(state_dir, store, subject, facts, proof.PROVEN,
                                  "|".join(sorted(jobs)), "task trees")
        went += 1 if said["applied"] else 0
    return {"patterns": len(found), "offered": went}
