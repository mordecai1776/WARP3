# WARP3/warp2/webs/proof.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/proof.py
#  Used by   : warp2/webs/{builder,order,arbiter,oracle}.py.
#  Uses      : warp2/store/store.py (read only), warp2/webs/home.py,
#              warp2/tags/grounding.py (the one ladder every fact is graded on).
#  Description:
#    How each thing in the base is known, and whether it was GIVEN (found
#    outside: research, datasets, what Andrew said) or DONE (made here: the
#    tree itself, built, proven, judged). Worked out from what is already
#    recorded, never guessed, and each with how it can be checked again:
#      5 stated     — Andrew said it (a stated intention)      — the ask record
#      4 proven     — a test passed on these exact bytes, or code read it exactly
#      3 checked    — from a source whose bytes were kept       — re-fetch, compare
#      2 judged     — judged right by the models                — recount
#      1 one model  — one model's word                          — nothing
#      0 not known  — nothing says where it came from
#  User intention (Andrew, 2026-09-24): "give the best result of having it
#    have a provable base" ... "knowledge of what is given vs what if done in
#    the warp".
# ============================================================================
from __future__ import annotations

from warp2.webs.home import db

STATED, PROVEN, CHECKED, JUDGED, ONE_MODEL, OBSERVED = 5, 4, 3, 2, 1, 0
GIVEN, DONE = "given", "done"


def of(store, subject: str) -> tuple:
    """(level, given or done, how to check it again) for one subject.

    Intention: ONE LADDER (2026-09-25). A thing's level is the best grade of
    what is true of it now, as warp2/tags/grounding.py grades every fact;
    this only adds whether that came from outside (given) or was made here
    (done), and how it can be checked again.
    """
    from warp2.tags import grounding
    level = grounding.of_thing(store, subject)
    return level, ORIGIN[level], HOW[level]


# Intention: where each grade comes from, and how it is checked again.
ORIGIN = {STATED: GIVEN, PROVEN: DONE, CHECKED: GIVEN, JUDGED: DONE, ONE_MODEL: GIVEN, OBSERVED: DONE}
HOW = {STATED: "the ask record where Andrew said it",
       PROVEN: "re-run its test on the same bytes, or read the tree again",
       CHECKED: "re-fetch the source and compare its digest",
       JUDGED: "recount the judges' verdicts in the make lessons",
       ONE_MODEL: "nothing yet — look it up to check it",
       OBSERVED: "nothing says where it came from"}


def label(state_dir, store, subjects) -> int:
    """Intention: each subject's proof written into the connection KG (a reading, not a fact); how many."""
    con = db(state_dir)
    count = 0
    with con:
        for subject in subjects:
            level, origin, how = of(store, subject)
            con.execute("INSERT OR REPLACE INTO proof VALUES (?, ?, ?, ?)", (subject, level, origin, how))
            count += 1
    con.close()
    return count


def read(state_dir, subject: str, con=None) -> tuple:
    """Intention: (level, origin) as last labelled; (0, done) when not yet. Reads on `con` when one is open."""
    own = con is None
    con = db(state_dir) if own else con
    row = con.execute("SELECT level, origin FROM proof WHERE subject = ?", (subject,)).fetchone()
    if own:
        con.close()
    return (int(row[0]), str(row[1])) if row else (OBSERVED, DONE)
