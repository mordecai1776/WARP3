# WARP3/warp2/webs/tests/test_a_carried_record_is_never_multiplied.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_carried_record_is_never_multiplied.py
#  Used by   : pytest (run_tests.py, CHECK_FIXES.bat).
#  Uses      : warp2/webs/order.py (carry), warp2/webs/home.py (table shape).
#  Description:
#    order.carry() hands an old web's use record to the new webs that hold
#    its members. New webs overlap, so the shares could add up past 1 and the
#    record grew every round until it overflowed (1e154; assemble_webs
#    stopped, BUILD_LOG 1702). The record must be handed on once in all, the
#    pass rate kept, and a web that kept only part of the members must still
#    take only that part (BUILD_LOG 1703).
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import math
import sqlite3


def _con():
    """Intention: a bare web_use table, the only one carry() writes."""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE web_use (web TEXT, kind TEXT, origin TEXT, got REAL, n REAL, "
                "PRIMARY KEY (web, kind, origin))")
    con.execute("INSERT INTO web_use VALUES ('old', 'use', 'done', 6.0, 10.0)")
    return con


def _totals(con):
    """Intention: (got, n) summed over every web."""
    return con.execute("SELECT SUM(got), SUM(n) FROM web_use").fetchone()


def test_overlapping_new_webs_share_the_old_record_once():
    """Intention: two new webs holding all the old members take half each, not all each."""
    from warp2.webs.order import carry
    con = _con()
    members = {"a", "b", "c", "d"}
    carry(con, {"old": members}, {"n1": set(members), "n2": set(members) | {"e"}})
    got, n = _totals(con)
    assert math.isclose(got, 6.0) and math.isclose(n, 10.0)
    for g, k in con.execute("SELECT got, n FROM web_use"):
        assert math.isclose(g / k, 0.6)


def test_many_rounds_do_not_grow_the_record():
    """Intention: round after round of overlapping webs, the total stays where it was."""
    from warp2.webs.order import carry
    con = _con()
    members = {"a", "b", "c"}
    old = {"old": members}
    for round_no in range(40):
        new = {f"w{round_no}_{i}": set(members) for i in range(3)}
        carry(con, old, new)
        old = new
    got, n = _totals(con)
    assert math.isclose(got, 6.0) and math.isclose(n, 10.0)


def test_a_web_that_kept_part_of_the_members_takes_only_that_part():
    """Intention: no overlap, half the members kept -> half the record, as before the fix."""
    from warp2.webs.order import carry
    con = _con()
    carry(con, {"old": {"a", "b", "c", "d"}}, {"n1": {"a", "b", "x"}})
    got, n = _totals(con)
    assert math.isclose(got, 3.0) and math.isclose(n, 5.0)
