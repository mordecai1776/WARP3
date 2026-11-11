# WARP2/warp2/webs/tests/test_the_connection_layer_held_small.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_the_connection_layer_held_small.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/webs/home.py (db, SCHEMA); warp2/webs/held_small.py.
#  Description:
#    A connection-layer database written the old way (every name in full on
#    every row) is turned, when opened, into the form with every name kept
#    once: every row reads back the same under the old table names, writes
#    and deletes still work, a name written again keeps its number, and the
#    file is smaller once its space is given back.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it." BUILD_LOG 1506.
# ============================================================================
"""The connection layer held with every name kept once."""
from __future__ import annotations

import sqlite3

from warp2.webs.held_small import give_back_space, held
from warp2.webs.home import SCHEMA, db, folder


def _old(state) -> dict:
    """Intention: a database made the old way, with repeated long names; what it holds."""
    con = sqlite3.connect(str(folder(state) / "webs.sqlite3"))
    for line in SCHEMA:
        con.execute(line)
    member = [(f"meaning:{w:04d}", f"archive/2026-09-19_before_links/projects/behemoth_eye/eye/part_{s}.py", s / 7)
              for w in range(40) for s in range(60)]
    term = [(f"archive/2026-09-19_before_links/projects/behemoth_eye/eye/part_{s}.py", f"phrase:term-{t}")
            for s in range(60) for t in range(30)]
    noted = [(w, s) for w, s, _strength in member[:900]]
    con.executemany("INSERT INTO member VALUES (?, ?, ?)", member)
    con.executemany("INSERT INTO term VALUES (?, ?)", term)
    con.executemany("INSERT INTO web_noted VALUES (?, ?)", noted)
    con.commit()
    con.close()
    return {"member": sorted(member), "term": sorted(term), "web_noted": sorted(noted)}


def test_an_old_database_reads_the_same_once_held_small(tmp_path):
    """Intention: nothing thrown out - every row under the old names, exactly; the file smaller."""
    state = tmp_path / "state"
    was = _old(state)
    path = folder(state) / "webs.sqlite3"
    before = path.stat().st_size
    con = db(state)
    assert all(held(con, table) for table in was)
    assert sorted(con.execute("SELECT web, subject, strength FROM member")) == was["member"]
    assert sorted(con.execute("SELECT subject, term FROM term")) == was["term"]
    assert sorted(con.execute("SELECT web, subject FROM web_noted")) == was["web_noted"]
    con.commit()
    give_back_space(con)
    con.close()
    assert path.stat().st_size < before
    again = db(state)
    assert sorted(again.execute("SELECT web, subject, strength FROM member")) == was["member"]


def test_writes_deletes_and_a_name_written_again_keep_their_numbers(tmp_path):
    """Intention: the old statements work as before; INSERT OR REPLACE never renumbers a kept name."""
    con = db(tmp_path / "state")
    con.execute("INSERT OR REPLACE INTO member VALUES ('old:a', 'x', 1.0)")
    con.execute("INSERT OR REPLACE INTO member VALUES ('old:b', 'x', 0.5)")
    con.execute("INSERT OR REPLACE INTO member VALUES ('old:a', 'x', 0.25)")
    con.execute("INSERT OR IGNORE INTO term VALUES ('x', 'phrase:p')")
    con.execute("INSERT OR IGNORE INTO term VALUES ('x', 'phrase:p')")
    assert sorted(con.execute("SELECT web, subject, strength FROM member")) == [("old:a", "x", 0.25), ("old:b", "x", 0.5)]
    assert con.execute("SELECT COUNT(*) FROM name WHERE text = 'x'").fetchone()[0] == 1
    assert list(con.execute("SELECT x.web, y.web, COUNT(*) FROM member x JOIN member y "
                            "ON x.subject = y.subject AND x.web < y.web GROUP BY x.web, y.web")) == [("old:a", "old:b", 1)]
    con.execute("UPDATE member SET strength = 0.75 WHERE web = 'old:b' AND subject = 'x'")
    con.execute("DELETE FROM member WHERE web = 'old:a'")
    assert list(con.execute("SELECT web, subject, strength FROM member")) == [("old:b", "x", 0.75)]
    assert list(con.execute("SELECT subject, term FROM term")) == [("x", "phrase:p")]
