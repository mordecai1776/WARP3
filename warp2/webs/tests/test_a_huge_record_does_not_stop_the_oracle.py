# WARP3/warp2/webs/tests/test_a_huge_record_does_not_stop_the_oracle.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_huge_record_does_not_stop_the_oracle.py
#  Used by   : pytest (run_tests.py, CHECK_FIXES.bat).
#  Uses      : warp2/webs/oracle.py, warp2/webs/home.py (table shapes).
#  Description:
#    On 2026-11-17 assemble_webs stopped after 5050 s with OverflowError in
#    oracle.spread(): a web's use record had grown past 1e154, and squaring
#    the total overflowed. The spread must give the same answer as before on
#    ordinary records, a tiny finite answer on huge ones, and least_sure()
#    must still pick a web when one record is huge (BUILD_LOG 1702).
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import math
import sqlite3


def _old_spread(got, n):
    """Intention: the spread as first written, to check the new one agrees on ordinary records."""
    a, b = got + 1.0, (n - got) + 1.0
    return math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1.0)))


def test_ordinary_records_give_the_same_spread():
    """Intention: the fix changes no answer the old spread could give."""
    from warp2.webs.oracle import spread
    for got, n in ((0.0, 0.0), (3.0, 10.0), (7.5, 8.0), (120.0, 400.0), (1e6, 3e6)):
        assert math.isclose(spread(got, n), _old_spread(got, n), rel_tol=1e-12)


def test_a_huge_record_gives_a_small_spread_not_an_error():
    """Intention: a record past 1e154 (the one that stopped assemble_webs) reads as very sure."""
    from warp2.webs.oracle import spread
    value = spread(1e200, 3e200)
    assert math.isfinite(value) and 0.0 <= value < 1e-90
    assert spread(float("inf"), float("inf")) == 0.0
    assert spread(float("nan"), 5.0) == 0.0


def test_least_sure_still_picks_a_web_beside_a_huge_record():
    """Intention: one huge record must not stop the pick; the less sure web is still chosen."""
    from warp2.webs.oracle import least_sure
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE web (id TEXT PRIMARY KEY, kind TEXT, name TEXT, size INTEGER, "
                "score REAL, given REAL, done REAL, made_at INTEGER)")
    con.execute("CREATE TABLE member (web TEXT, subject TEXT, strength REAL, PRIMARY KEY (web, subject))")
    con.execute("CREATE TABLE web_use (web TEXT, kind TEXT, origin TEXT, got REAL, n REAL, "
                "PRIMARY KEY (web, kind, origin))")
    con.execute("INSERT INTO web VALUES ('big', 'use', 'hub_big', 3, 0, 0, 0, 0)")
    con.execute("INSERT INTO web VALUES ('small', 'use', 'hub_small', 3, 0, 0, 0, 0)")
    for web in ("big", "small"):
        for s, k in (("a", 1.0), ("b", 0.5)):
            con.execute("INSERT INTO member VALUES (?, ?, ?)", (web, web + s, k))
    con.execute("INSERT INTO web_use VALUES ('big', 'use', 'done', 1e200, 3e200)")
    con.execute("INSERT INTO web_use VALUES ('small', 'use', 'done', 2.0, 5.0)")
    assert least_sure(con) == ("small", "hub_small", "smallb")
