# WARP3/warp2/webs/connect/links.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/links.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy.
#  Description:
#    The end of a pass: every pair of notions that two or more separate
#    sources hold becomes a link when they meet more often than chance would
#    give - its PMI, log(n S / (n_a n_b)) over the S sources, is above
#    nought. A tag on nearly everything (a filing label) meets everything as
#    often as chance, so it links to nothing by the sum alone - no list is
#    kept of what to leave out. Its strength, from nought to one, grows with
#    both how far above chance it is and how many sources show it:
#    pmi/(1+pmi) * n/(1+n). A notion that is with the other in three
#    quarters or more of the sources holding the rarer one is PART of it -
#    said inside the same statement (a sentence copied into many files),
#    kept and marked, not counted as meeting. The links replace the last
#    pass's links at once, and the pass's counts are cleared for the next.
#  User intention (Andrew, 2026-11-15 01:43): "sometimes you think of dog and
#    cleanliness in the same sense because your particular dog always hits
#    the cleanliness box" - one dog is one source; what holds across many is
#    the universal form. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

# Intention: a link needs two separate sources - one source showing it is that source, not a connection.
SEPARATE = 2
# Intention: rows read at a time while the links are worked out (memory used in the moment, not all at once).
READ = 1 << 16
# Intention: one notion is PART of another when it is with it in at least three quarters of the sources that hold
# the rarer of the two - it is said inside the same statement, not met with it (measured on the live webs
# 2026-11-15: "depth" with "generated", 673 of the 690 sources holding "generated" - one note said in many files).
INSIDE = 0.75


def _strength(pmi: np.ndarray, support: np.ndarray) -> np.ndarray:
    """Intention: from nought to one - how far above chance, and how many sources show it, both counted."""
    return (pmi / (1.0 + pmi)) * (support / (1.0 + support))


def finish(con) -> dict:
    """Intention: the pass's links worked out and put in place of the last ones; the counts cleared."""
    sources = int(con.execute("SELECT COUNT(*) FROM connect_seen").fetchone()[0])
    con.execute("DELETE FROM connect_link")
    kept = 0
    if sources:
        cursor = con.execute(
            "SELECT p.a, p.b, p.n, da.n, db.n FROM connect_pair p JOIN connect_df da ON da.unit = p.a "
            "JOIN connect_df db ON db.unit = p.b WHERE p.n >= ?", (SEPARATE,))
        while True:
            part = cursor.fetchmany(READ)
            if not part:
                break
            rows = np.asarray(part, dtype=np.float64)
            n, na, nb = rows[:, 2], rows[:, 3], rows[:, 4]
            pmi = np.log(n * sources / (na * nb))
            above = pmi > 0
            strength = _strength(pmi[above], n[above])
            part = n[above] >= INSIDE * np.minimum(na[above], nb[above])
            con.executemany("INSERT INTO connect_link VALUES (?, ?, ?, ?, ?, ?)",
                            [(int(a), int(b), float(s), float(p), int(k), int(q)) for a, b, s, p, k, q in
                             zip(rows[above, 0], rows[above, 1], strength, pmi[above], n[above], part)])
            kept += int(above.sum())
    pairs = int(con.execute("SELECT COUNT(*) FROM connect_pair").fetchone()[0])
    for table in ("connect_pair", "connect_df", "connect_seen"):
        con.execute(f"DELETE FROM {table}")
    return {"sources": sources, "pairs": pairs, "links": kept}
