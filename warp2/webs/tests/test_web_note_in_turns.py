# WARP2/warp2/webs/tests/test_web_note_in_turns.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_web_note_in_turns.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/web_tags.py (note), warp2/webs/home.py (db).
#  Description:
#    That writing the webs into the KG (web_tags.note) stops when its turn's
#    share of time is spent, keeps what it wrote, carries on next turn from
#    there, and when it finishes ends exactly as the one-go note did: the same
#    facts in the KG and web_noted equal to what the webs hold.
#  User intention (Andrew, 2026-09-24: web tags formed by use, alterations
#    noted). Measured 2026-10-26 13:30 UTC: 429,074 joins waiting at about 7
#    a second inside one side step; the loop silent from 12:42 (BUILD_LOG 701).
# ============================================================================
from __future__ import annotations

from warp2.webs import web_tags
from warp2.webs.home import db


class Store:
    """Intention: a stand-in KG door — current facts kept by key, every write counted."""

    def __init__(self) -> None:
        self.live: dict = {}
        self.writes = 0

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None):
        """Intention: one fact stated; a restatement changes nothing."""
        self.writes += 1
        key = (subject, relation, obj, attr, value)
        self.live[key] = {"key": key, "subject": subject, "relation": relation, "object": obj, "attr": attr}
        return key

    def current(self, subject=None, relation=None, obj=None, attr=None):
        """Intention: the live facts that match."""
        return [f for f in self.live.values()
                if all(want is None or f[col] == want for col, want in
                       (("subject", subject), ("relation", relation), ("object", obj), ("attr", attr)))]

    def invalidate(self, key, reason=""):
        """Intention: a fact ended."""
        self.live.pop(key, None)


class Clock:
    """Intention: each reading a second later than the last."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        self.t += 1.0
        return self.t


def _webs(state_dir, members: dict) -> None:
    """Intention: a webs database with these meaning webs and members."""
    con = db(state_dir)
    with con:
        for wid, subjects in members.items():
            con.execute("INSERT INTO web (id, kind, name) VALUES (?, 'meaning', ?)", (wid, wid))
            con.executemany("INSERT INTO member (web, subject, strength) VALUES (?, ?, 1.0)",
                            [(wid, s) for s in subjects])
    con.close()


def _noted(state_dir) -> set:
    con = db(state_dir)
    rows = set(con.execute("SELECT web, subject FROM web_noted"))
    con.close()
    return rows


def test_a_short_turn_stops_keeps_and_carries_on(tmp_path):
    """Intention: with a 10-second share, the note stops part way, keeps what it wrote, and the next turns finish it."""
    members = {"meaning:a": [f"a{i}" for i in range(12)], "meaning:b": [f"b{i}" for i in range(12)]}
    _webs(tmp_path / "turns", members)
    store = Store()
    first = web_tags.note(tmp_path / "turns", store, seconds=10, clock=Clock())
    assert first["more_to_do"] is True and 0 < first["joined"] < 24
    assert len(_noted(tmp_path / "turns")) == first["joined"]
    total = first["joined"]
    for _ in range(10):
        went = web_tags.note(tmp_path / "turns", store, seconds=10, clock=Clock())
        total += went["joined"]
        if not went["more_to_do"]:
            break
    assert not went["more_to_do"] and total == 24

    one_go = Store()
    _webs(tmp_path / "once", members)
    web_tags.note(tmp_path / "once", one_go, seconds=0)
    assert set(store.live) == set(one_go.live)
    assert _noted(tmp_path / "turns") == _noted(tmp_path / "once")


def test_no_limit_writes_everything_in_one_go(tmp_path):
    """Intention: seconds=0 is the old note: all of it, once."""
    _webs(tmp_path, {"meaning:a": ["x", "y", "z"]})
    went = web_tags.note(tmp_path, Store(), seconds=0)
    assert went["joined"] == 3 and went["more_to_do"] is False
