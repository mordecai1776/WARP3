# WARP3/warp2/webs/oracle.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/oracle.py
#  Used by   : warp2/webs/builder.py.
#  Uses      : warp2/webs/home.py, warp2/webs/order.py (tallies),
#              warp2/webs/arbiter.py (decide), warp2/webs/proof.py (levels),
#              warp2/chat_learning/asking.py (ask), warp2/make/scoring.py
#              (_objects), warp2/make/trust.py and warp2/make/ledger.py.
#              asking.ask_why since BUILD_LOG 2242 (the reason a model gave
#              nothing); (stdlib) time. asking.ask_why_id and
#              warp2/house/residency.py (house_said) since BUILD_LOG 2250.
#  Description:
#    A web is a claim that its members belong together. The web whose record
#    is least sure (the widest spread of how the work went) is the one to
#    test, and its weakest member is the one that would most change the
#    claim. The code asks first: the use record, when the member's own
#    record and the web's are far enough apart to tell. Only when the record
#    cannot tell is every model asked, each weighted by how often it was
#    right before. The answer goes through the arbiter, so it can only stand
#    if nothing stronger says otherwise (propose, find the case, repair).
#    A model's answer is read by belongs()/said_in(): true/false or yes/no
#    as booleans or words; any other shape is no answer.
#  User intention (Andrew, 2026-09-24): "oracle driven actions".
# ============================================================================
from __future__ import annotations

import math

from warp2.webs import arbiter, order, proof
from warp2.webs.home import db


def spread(got: float, n: float) -> float:
    """Intention: how unsure a pass rate is — its Beta spread from one even start."""
    a, b = got + 1.0, (n - got) + 1.0
    # Intention (Claude, 2026-11-17, BUILD_LOG 1702): the same Beta spread, worked as shares of the whole,
    # so a record grown past 1e154 (seen: assemble_webs stopped with OverflowError after 5050 s) gives a
    # spread near nothing instead of stopping the step. A record that is not a number, or a share pushed
    # below zero, reads as sure (0.0), never as a crash.
    total = a + b
    if not math.isfinite(total) or total <= 0.0:
        return 0.0
    share_a, share_b = a / total, b / total
    return math.sqrt(max(share_a * share_b, 0.0) / (total + 1.0))


def least_sure(con) -> tuple | None:
    """Intention: (web, its hub name, its weakest member) for the web least sure of itself, or None."""
    best = None
    for web, name, size in con.execute("SELECT id, name, size FROM web WHERE size > 1"):
        counts = order.tallies(con, web)
        got = sum(c[0] for c in counts.values())
        n = sum(c[1] for c in counts.values())
        if n <= 0:
            continue
        key = (spread(got, n), size)
        if best is None or key > best[0]:
            best = (key, web, name)
    if best is None:
        return None
    _key, web, name = best
    row = con.execute("SELECT subject FROM member WHERE web = ? ORDER BY strength, subject LIMIT 1",
                      (web,)).fetchone()
    return (web, name, row[0]) if row else None


def by_record(state_dir, web: str, member: str) -> str | None:
    """The use record's answer: out when the member's work goes clearly worse than the web's.

    Intention: clearly means further apart than both spreads together — the
    record says nothing it cannot tell apart.
    """
    mine, all_ = [0.0, 0.0], [0.0, 0.0]
    con = db(state_dir)
    webs = {w for (w,) in con.execute("SELECT web FROM member WHERE subject = ?", (member,))}
    others = {s for (s,) in con.execute("SELECT subject FROM member WHERE web = ?", (web,))} - {member}
    con.close()
    from warp2.webs.use_links import read_log
    for row in read_log(state_dir):
        shares = row.get("shares") or {}
        outcome = 1.0 if row.get("passed") else 0.0
        if member in shares:
            mine[0] += outcome
            mine[1] += 1
        if others & set(shares):
            all_[0] += outcome
            all_[1] += 1
    if not mine[1] or not all_[1] or web not in webs:
        return None
    rate = lambda p: (p[0] + 1.0) / (p[1] + 2.0)
    gap = rate(all_) - rate(mine)
    if abs(gap) <= spread(*mine) + spread(*all_):
        return None
    return arbiter.APART if gap > 0 else arbiter.KEEP


def question(name: str, others: list, member: str) -> str:
    """Intention: the one thing asked of every model, with an example of the answer."""
    return (f"A group of things in a knowledge graph is known by '{name}'. It holds: {', '.join(others)}.\n"
            f"Does '{member}' belong in this group? Answer only with JSON like this example:\n"
            '{"belongs": true, "why": "it is used for the same job as the others"}')


# Intention (2026-10-04): the words a model uses for in and out. The live
# assemble_webs runs of 2026-09-26 died when an answer came back as a string;
# and a "belongs" given as the word "false" was counted as a yes, because any
# non-empty string is true in Python.
_YES = {"true", "yes", "y", "in", "1"}
_NO = {"false", "no", "n", "out", "0"}


def belongs(value) -> bool | None:
    """In (True), out (False), or None when the value says neither.

    Intention (2026-10-04): a model may write true, "true", "yes" or "No".
    Each is read as what it says; anything else (a list, "maybe", nothing)
    is no answer, never a guess.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        word = value.strip().lower()
        return True if word in _YES else False if word in _NO else None
    return None


def said_in(objects: list) -> bool | None:
    """The first readable in-or-out among a reply's JSON objects (last written first), or None.

    Intention (2026-10-04): only text that is not JSON is passed over
    (ValueError). Any other error is a real fault and is raised, not hidden.
    A JSON value that is not an object (a string, a list) is no answer.
    """
    import json
    for text in reversed(list(objects)):
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if isinstance(data, dict) and "belongs" in data:
            said = belongs(data["belongs"])
            if said is not None:
                return said
    return None


def by_models(state_dir, fleet, web: str, name: str, member: str, tried: list | None = None) -> tuple:
    """Intention: (in or out, how many answered) — every model's answer, weighted by 1 + how often it was right.

    Intention (Claude, 2026-11-25, BUILD_LOG 2242; asked by Codex 604 via Muse 2366): one assemble_webs oracle
    took 707 s and said "2 models", and nothing told which models were asked, how long each took, or why the
    others gave no answer. Each model asked is now added to `tried` (when given): its name, its seconds, what
    came of it (yes, no, said nothing, no readable answer, error) and the error's short reason. The question
    and the reply text are never kept. The answers are read and weighed exactly as before.
    """
    import time
    from warp2.chat_learning.asking import ask_why_id
    from warp2.make import trust
    from warp2.make.ledger import RIGHT, make_ledger
    from warp2.make.scoring import _objects
    con = db(state_dir)
    others = [s for (s,) in con.execute("SELECT subject FROM member WHERE web = ? AND subject != ? "
                                        "ORDER BY strength DESC, subject", (web, member))]
    con.close()
    ledger = make_ledger(state_dir)
    asked = question(name, others, member)
    yes = no = 0.0
    answered = 0
    for model in (fleet.names() if fleet is not None else []):
        began = time.monotonic()
        # Intention: ask_why gives the same text ask gives ("" when it could not answer) and, when "", why.
        # Intention (BUILD_LOG 2250): and the house attempt's id, so the tried line joins the house's line by it.
        text, why, sent = ask_why_id(fleet, model, asked)
        said = said_in(_objects(text))
        if tried is not None:
            tried.append(attempt(model, time.monotonic() - began, text, why, said, request_id=sent, state=state_dir))
        if said is None:
            continue
        answered += 1
        weight = 1.0 + trust.of(ledger, RIGHT, model)
        if said:
            yes += weight
        else:
            no += weight
    if not answered:
        return None, 0
    return (arbiter.KEEP if yes >= no else arbiter.APART), answered


def attempt(model: str, seconds: float, text: str, why: str, said, request_id: str = "", state=None) -> dict:
    """Intention (BUILD_LOG 2242): one model's ask as kept on the oracle's receipt — no question or reply text.

    got is "yes" or "no" for a readable answer, "said nothing" for an empty reply, "error" when the ask
    raised (error holds ask_why's one-line reason), and "no readable answer" when text came back but no
    in-or-out could be read from it.
    """
    if said is not None:
        got = "yes" if said else "no"
    elif text:
        got = "no readable answer"
    elif why and why != "said nothing":
        got = "error"
    else:
        got = "said nothing"
    line = {"model": str(model), "seconds": round(float(seconds), 3), "got": got,
            "error": why if got == "error" else ""}
    if request_id:
        # Intention (BUILD_LOG 2250; Codex 613/615): the house attempt's id, unchanged, and how the house's own
        # line for that id went - "pending" while the house has not written it (a timed-out ask's line comes late).
        from warp2.house.residency import house_said
        line["request_id"] = str(request_id)
        line["house"] = house_said(state, request_id) if state is not None else "pending"
    return line


def turn(state_dir, fleet=None) -> dict:
    """Intention: one web tested — by the record first, by every model only if the record cannot tell."""
    con = db(state_dir)
    picked = least_sure(con)
    con.close()
    if picked is None:
        return {"did": "nothing", "why": "no web has a record to test yet"}
    web, name, member = picked
    answer, level, by, evidence = by_record(state_dir, web, member), proof.CHECKED, "the use record", ""
    if answer is None:
        if fleet is None:
            return {"did": "nothing", "why": "the record cannot tell and no models are here", "web": web}
        tried = []  # Intention (BUILD_LOG 2242): who was asked, how long, what came of it — on the receipt.
        answer, answered = by_models(state_dir, fleet, web, name, member, tried=tried)
        if answer is None:
            return {"did": "nothing", "why": "no model gave a usable answer", "web": web, "tried": tried}
        level, by = proof.JUDGED, f"{answered} models"
    con = db(state_dir)
    with con:
        hub = con.execute("SELECT name FROM web WHERE id = ?", (web,)).fetchone()[0]
        n = sum(c[1] for c in order.tallies(con, web).values())
        evidence = f"{by}|{round(n, 3)}"
        said = arbiter.decide(state_dir, con, f"apart:{hub}|{member}", answer, level, evidence, by)
        # Intention: a member set apart leaves now — the webs that are found
        # again each turn would drop it anyway; the old webs are not found again.
        if said["applied"] and said["value"] == arbiter.APART:
            con.execute("DELETE FROM member WHERE web = ? AND subject = ?", (web, member))
    con.close()
    out = {"did": "tested", "web": web, "member": member, "answer": answer, "by": by, **said}
    if level == proof.JUDGED:
        out["tried"] = tried  # Intention (BUILD_LOG 2242): only when the models were asked.
    return out
