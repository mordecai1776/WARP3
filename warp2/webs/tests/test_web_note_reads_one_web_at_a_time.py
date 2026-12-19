# WARP3/warp2/webs/tests/test_web_note_reads_one_web_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_web_note_reads_one_web_at_a_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/web_tags.py (note), warp2/webs/home.py (db),
#              warp2/webs/tests/test_web_note_in_turns.py (Store, Clock, _webs, _noted).
#  Description:
#    That the web note reads a web's members only when it comes to that web
#    (a short turn reads only the webs it reaches), that its waiting count is
#    still the members to join or leave over every web, and that a web no
#    longer formed is ended and cleared from web_noted when the note finishes.
#  User intention (Andrew, 2026-09-24: web tags formed by use, alterations
#    noted). Measured 2026-12-18: the web_tags part took 1,467 s a turn,
#    reading 107 M waiting members before writing, and wrote 0 of 2,324 webs
#    every turn (BUILD_LOG 3068).
# ============================================================================
from __future__ import annotations

from warp2.webs import web_tags
from warp2.webs.home import db
from warp2.webs.tests.test_web_note_in_turns import Clock, Store, _noted, _webs


class _Counting:
    """Intention: a connection that counts the member rows handed out to Python."""

    def __init__(self, con, seen: list) -> None:
        """Intention: the real connection to pass through, and the list the member rows read are put in."""
        self.con, self.seen = con, seen

    def execute(self, sql, *args):
        """Intention: rows from a query on the member view are counted as they are read."""
        rows = self.con.execute(sql, *args)
        if "FROM member " in sql + " " and "COUNT(" not in sql:
            return self._counted(rows)
        return rows

    def _counted(self, rows):
        """Intention: each member row is put in the list as Python reads it, then handed on unchanged."""
        for row in rows:
            self.seen.append(row)
            yield row

    def __getattr__(self, name):
        """Intention: anything else the note asks of the connection is the real connection's own."""
        return getattr(self.con, name)

    def __enter__(self):
        """Intention: `with db(...)` still opens the real connection's transaction."""
        return self.con.__enter__()

    def __exit__(self, *exc):
        """Intention: and closes it the real connection's way."""
        return self.con.__exit__(*exc)


def test_a_short_turn_reads_only_the_webs_it_reaches(tmp_path, monkeypatch):
    """Intention: with time for one web, the note does not read all 40 webs' members first (old code read 800)."""
    _webs(tmp_path, {f"meaning:{i:02d}": [f"s{i}_{j}" for j in range(20)] for i in range(40)})
    seen: list = []
    monkeypatch.setattr(web_tags, "db", lambda state_dir: _Counting(db(state_dir), seen))
    went = web_tags.note(tmp_path, Store(), seconds=15, clock=Clock())
    assert went["more_to_do"] is True and went["joined"] > 0
    assert len(seen) <= 40, f"read {len(seen)} member rows for a turn that reached {went['webs_done'] + 1} webs"
    assert went["waiting"] == 800 - went["joined"]


def test_the_waiting_count_is_every_web_still_to_change(tmp_path):
    """Intention: |now ^ noted| over every web - joins and leaves both counted, as the old count did."""
    _webs(tmp_path, {"meaning:a": ["x", "y"], "meaning:b": ["p", "q", "r"]})
    store = Store()
    web_tags.note(tmp_path, store, seconds=0)
    con = db(tmp_path)
    with con:
        con.execute("DELETE FROM member WHERE web = 'meaning:a' AND subject = 'x'")
        con.execute("INSERT INTO member (web, subject, strength) VALUES ('meaning:b', 's', 1.0)")
    con.close()
    went = web_tags.note(tmp_path, store, seconds=0)
    assert (went["joined"], went["left"], went["waiting"]) == (1, 1, 0)
    con = db(tmp_path)
    assert web_tags._waiting(con, ("meaning",)) == 0
    con.close()


def test_a_web_no_longer_formed_is_ended_and_cleared(tmp_path):
    """Intention: a web gone from the webs is ended in the KG and its noted rows go, the rest stay as they are."""
    _webs(tmp_path, {"meaning:a": ["x", "y"], "meaning:b": ["p"]})
    store = Store()
    web_tags.note(tmp_path, store, seconds=0)
    con = db(tmp_path)
    with con:
        con.execute("DELETE FROM member WHERE web = 'meaning:b'")
        con.execute("DELETE FROM web WHERE id = 'meaning:b'")
    con.close()
    went = web_tags.note(tmp_path, store, seconds=0)
    assert went["ended"] == 1
    assert _noted(tmp_path) == {("meaning:a", "x"), ("meaning:a", "y")}
    assert not store.current(subject="webtag:meaning:b", attr="kind")
