# WARP3/warp2/webs/arbiter.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/arbiter.py
#  Used by   : warp2/webs/{use_webs,meaning_webs,task_trees,oracle,builder}.py.
#  Uses      : warp2/webs/home.py, warp2/webs/proof.py (the levels),
#              warp2/store/store.py (the one door, for base facts).
#  Description:
#    The rules that stop the models and the automations fighting. Every
#    change the webs make — a member set apart, a fact offered to the base —
#    is a decision passed through here first:
#      1. one writer each: only the web builder calls this; models only give
#         verdicts, which come here as evidence with a level;
#      2. the stronger proof wins: Andrew 5 > a test 4 > a checked source or
#         the measured outcome 3 > every model 2 > one model 1 > observed 0;
#      3. no change without new evidence: the same evidence never flips it;
#      4. a disagreement at the same level is not acted on by both: the old
#         value stands, and the disagreement is kept and sent up (oracle);
#      5. flip-flops are counted; a thing that flips more than decisions
#         usually do is frozen and sent to the oracle.
#  User intention (Andrew, 2026-09-24): "we need to make sure that the models
#    and the automations do not fight each other".
# ============================================================================
from __future__ import annotations

import json
import statistics

from warp2.webs.home import db, folder

KEEP, APART = "in", "out"


def _row(con, thing: str):
    """Intention: (value, level, evidence, flips, frozen) as decided, or None."""
    return con.execute("SELECT value, level, evidence, flips, frozen FROM decision WHERE thing = ?",
                       (thing,)).fetchone()


def _usual_flips(con) -> float:
    """How often decisions flip here: the mean plus two spreads of every flip count.

    Intention: measured from the decisions themselves, never a picked number;
    with little record it still allows one flip, since one change of mind
    on new evidence is what the rules are for.
    """
    flips = [r[0] for r in con.execute("SELECT flips FROM decision")]
    if len(flips) < 2:
        return 1.0
    return max(1.0, statistics.mean(flips) + 2 * statistics.pstdev(flips))


def _disagree(state_dir, row: dict) -> None:
    """Intention: a disagreement kept, one line, for the oracle and the cockpit."""
    with (folder(state_dir) / "disagree.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def decide(state_dir, con, thing: str, value: str, level: int, evidence: str, by: str) -> dict:
    """Intention: one proposed decision judged by the rules; {"applied", "why", "value"}."""
    old = _row(con, thing)
    if old is None:
        con.execute("INSERT INTO decision VALUES (?, ?, ?, ?, 0, 0)", (thing, value, level, evidence))
        return {"applied": True, "why": "first word on it", "value": value}
    was, was_level, was_evidence, flips, frozen = old
    if was == value:
        if level > was_level:
            con.execute("UPDATE decision SET level = ?, evidence = ? WHERE thing = ?", (level, evidence, thing))
        return {"applied": True, "why": "agrees with what stands", "value": value}
    said = {"thing": thing, "stands": was, "stands_level": was_level, "offered": value,
            "offered_level": level, "by": by, "evidence": evidence}
    if frozen:
        _disagree(state_dir, {**said, "why": "frozen"})
        return {"applied": False, "why": "frozen for flipping; sent to the oracle", "value": was}
    if evidence == was_evidence:
        return {"applied": False, "why": "no new evidence", "value": was}
    if level < was_level:
        _disagree(state_dir, {**said, "why": "weaker proof"})
        return {"applied": False, "why": "a stronger proof stands", "value": was}
    if level == was_level:
        _disagree(state_dir, {**said, "why": "same proof, different answer"})
        return {"applied": False, "why": "disagreement at the same proof; sent up", "value": was}
    flips += 1
    freeze = 1 if flips > _usual_flips(con) else 0
    con.execute("UPDATE decision SET value = ?, level = ?, evidence = ?, flips = ?, frozen = ? WHERE thing = ?",
                (value, level, evidence, flips, freeze, thing))
    return {"applied": True, "why": "stronger proof" + ("; now frozen" if freeze else ""), "value": value}


def apart(con, hub: str, member: str) -> bool:
    """Intention: whether the oracle set this member apart from the web known by `hub`."""
    row = _row(con, f"apart:{hub}|{member}")
    return bool(row and row[0] == APART)


def apart_set(con) -> set:
    """Intention (BUILD_LOG 914): every (hub, member) the oracle set apart, read ONCE — the meaning webs asked
    `apart` for every nearby thing of every web, 7.05 million questions a run against a table holding 5 answers
    (measured 2026-10-29; ~590 s per million on the mount). The same answers, as one set."""
    out = set()
    for thing, value in con.execute("SELECT thing, value FROM decision WHERE thing LIKE 'apart:%'"):
        if value != APART:
            continue
        hub, _, member = str(thing)[len("apart:"):].partition("|")
        out.add((hub, member))
    return out


def up_for_oracle(state_dir) -> list:
    """Intention: every frozen decision and every recent disagreement — what goes up the ladder."""
    con = db(state_dir)
    frozen = [r[0] for r in con.execute("SELECT thing FROM decision WHERE frozen = 1")]
    con.close()
    try:
        lines = (folder(state_dir) / "disagree.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    seen = []
    for line in reversed(lines):
        try:
            thing = json.loads(line).get("thing")
        except ValueError:
            continue
        if thing and thing not in seen and thing not in frozen:
            seen.append(thing)
    return frozen + seen


def offer_fact(state_dir, store, thing: str, facts: list, level: int, evidence: str, by: str) -> dict:
    """A fact for the base, offered through the rules and then the store's one door.

    Intention: the webs never write the base any other way. `facts` is a
    list of assert_fact keyword sets; they are written only when the
    decision about `thing` is taken.
    """
    con = db(state_dir)
    with con:
        said = decide(state_dir, con, thing, "offered", level, evidence, by)
    con.close()
    if said["applied"]:
        for fact in facts:
            store.assert_fact(**fact)
    return said
