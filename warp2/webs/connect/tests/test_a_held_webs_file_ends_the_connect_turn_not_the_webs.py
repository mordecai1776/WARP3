# WARP3/warp2/webs/connect/tests/test_a_held_webs_file_ends_the_connect_turn_not_the_webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/tests/test_a_held_webs_file_ends_the_connect_turn_not_the_webs.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/webs/connect/passes.py, warp2/webs/home.py (db), the made
#              KG of test_the_web_connects_by_separate_sources.py; (stdlib) sqlite3.
#  Description:
#    2026-12-11 01:48 UTC: another opener held webs.sqlite3 while the connect
#    part wrote a slice; "database is locked" failed the whole assemble_webs
#    turn (4 h 20 min) and every webs part after connect. Now:
#      - a slice the file is held against is let go; the turn says "stopped"
#        and returns, its place left where the file has it;
#      - the next turn, with the file free, carries the pass on, and the pass
#        ends with the same links as one whole pass.
#    The old code raised OperationalError out of the turn.
#  User intention (Andrew, 2026-11-15 01:43): "connect the webs"; standing
#    grant 2026-10-16 to fix what goes wrong. BUILD_LOG 2869.
# ============================================================================
"""Intention: a held webs file ends the connect turn quietly; the pass carries on next turn to the same links."""
from __future__ import annotations

import sqlite3

from warp2.webs.connect import passes
from warp2.webs.connect.tests.test_the_web_connects_by_separate_sources import _links, _made
from warp2.webs.home import folder


def _hold(state) -> sqlite3.Connection:
    """Intention: another opener reading the webs file inside an open read - a writer's commit cannot pass it."""
    other = sqlite3.connect(str(folder(state) / "webs.sqlite3"), isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT COUNT(*) FROM term").fetchone()
    return other


# Intention: a held file stops the turn and the next turn carries on.
def test_a_held_file_stops_the_turn_and_the_next_turn_carries_on(tmp_path):
    whole, held = tmp_path / "whole", tmp_path / "held"
    for state in (whole, held):
        _made(state)
    passes.turn(whole)
    first = passes.turn(held, seconds=0.0)
    assert "stopped" not in first
    other = _hold(held)
    try:
        stopped = passes.turn(held, seconds=0.0)
    finally:
        other.close()
    assert "stopped" in stopped and stopped["rows"] == 0
    assert stopped["after"] == first["after"] and stopped["now"] == first["now"]
    while "finished" not in passes.turn(held, seconds=0.0):
        pass
    assert _links(held) == _links(whole)
