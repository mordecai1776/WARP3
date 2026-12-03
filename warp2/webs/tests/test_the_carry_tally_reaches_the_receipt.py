# WARP3/warp2/webs/tests/test_the_carry_tally_reaches_the_receipt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_carry_tally_reaches_the_receipt.py
#  Used by   : pytest (run_tests.py, CHECK_FIXES.bat).
#  Uses      : warp2/webs/order.py (carry, carry_seen), warp2/webs/builder.py (read as text).
#  Description:
#    Muse's check (1922/1924): each assemble_webs receipt shows what carry()
#    handed on that turn - the largest share sum, how many old webs were
#    scaled, and the record in and out - so it can be seen that no record is
#    multiplied (BUILD_LOG 1702/1703/1704).
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import math
import sqlite3
from pathlib import Path


def _con():
    """Intention: a bare web_use table with one old record."""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE web_use (web TEXT, kind TEXT, origin TEXT, got REAL, n REAL, "
                "PRIMARY KEY (web, kind, origin))")
    con.execute("INSERT INTO web_use VALUES ('old', 'use', 'done', 6.0, 10.0)")
    return con


def test_the_tally_names_the_share_sum_and_the_record_in_and_out():
    """Intention: two overlapping new webs -> share sum 2, one scaled, 10 in, 10 out."""
    from warp2.webs import order
    order.carry_seen()
    members = {"a", "b", "c", "d"}
    order.carry(_con(), {"old": members}, {"n1": set(members), "n2": set(members)})
    seen = order.carry_seen()
    assert seen["calls"] == 1 and seen["old_webs"] == 1 and seen["scaled"] == 1
    assert math.isclose(seen["largest_share_sum"], 2.0)
    assert math.isclose(seen["n_in"], 10.0) and math.isclose(seen["n_out"], 10.0)


def test_the_tally_starts_again_after_each_ask():
    """Intention: one tally per webs turn - asked twice with no carry between, the second is empty."""
    from warp2.webs import order
    order.carry(_con(), {"old": {"a"}}, {"n1": {"a"}})
    order.carry_seen()
    assert order.carry_seen()["calls"] == 0


def test_the_builder_puts_the_tally_on_the_receipt():
    """Intention: assemble_webs' receipt carries the tally beside its part times."""
    text = (Path(__file__).resolve().parents[1] / "builder.py").read_text(encoding="utf-8")
    assert 'said["carry"] = order.carry_seen()' in text
