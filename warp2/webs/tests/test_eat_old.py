# WARP2/warp2/webs/tests/test_eat_old.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_eat_old.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/webs/eat_old.py, warp2/store/store.py, warp2/store/overgraph.py.
#  Description:
#    The old webs eaten whole: copied as they stood; every thing tagged with
#    its old webs through the tag system; each old web a new web whose
#    members hold it by their share of facts; crossings and same-name links
#    kept; stopping and running again carries on; what arrives later is
#    caught up; and the builder waits until it is done.
#  User intention (Andrew, 2026-09-24): "keep all the data that was stored in
#    its structure."
# ============================================================================
from __future__ import annotations

import json


def _world(tmp_path):
    """Intention: a real store with things in several old webs, and a same-name meeting."""
    from warp2.store.overgraph import Overgraph
    from warp2.store.store import Store, store_home
    store = Store(store_home(tmp_path / "state"), run="eat")
    store.assert_fact("warp2/x.py", "has", attr="level", value="2")
    store.assert_fact("warp2/x.py", "contains", "warp2/x.py::run")
    store.assert_fact("warp2/x.py", "derives", "concept:fast_hash")
    store.assert_fact("problem:slow", "has", attr="note", value="it was slow")
    store.assert_fact("concept:fast_hash", "has", attr="same_name_in:action", value="skill:fast hash")
    return store, Overgraph(store)


def test_the_old_webs_are_eaten_whole(tmp_path):
    """Intention: copy, tags, members by share, crossings and links — all of it."""
    from warp2.webs import eat_old
    from warp2.webs.home import db
    state = tmp_path / "state"
    store, overgraph = _world(tmp_path)
    said = eat_old.snapshot(store, state, say=lambda _t: None)
    assert said["did"] == "copied" and said["same_names"] == 1
    copied = [json.loads(l) for l in (eat_old.home(state) / "distribution.jsonl").read_text().splitlines()]
    held = next(r for r in copied if r["subject"] == "warp2/x.py")["webs"]
    assert held == {"semantic": 1, "structural": 1, "provenance": 1}
    assert (eat_old.home(state) / "rules.json").exists()
    assert not eat_old.eaten(state)
    first = eat_old.eat(store, overgraph, state, most=1, say=lambda _t: None)
    assert first["taken"] == 1 and not first["done"]
    rest = eat_old.eat(store, overgraph, state, say=lambda _t: None)
    assert rest["done"] and eat_old.eaten(state)
    assert "warp2/x.py" in {f["object"] for f in store.current(subject="tag:web=structural", relation="derives")}
    con = db(state)
    share = con.execute("SELECT strength FROM member WHERE web = 'old:structural' AND subject = 'warp2/x.py'").fetchone()
    assert abs(share[0] - 1 / 3) < 1e-9
    assert con.execute("SELECT shared FROM web_cross WHERE a = 'old:provenance' AND b = 'old:structural'").fetchone()[0] >= 1
    assert con.execute("SELECT why FROM given_link").fetchone()[0].startswith("same name")
    con.close()
    store.close()


def test_what_arrives_later_is_caught_up_and_the_builder_waits_until_eaten(tmp_path):
    """Intention: the builder waits for the eating; after it, new things are taken in each turn."""
    from warp2.webs import builder, eat_old
    from warp2.webs.home import db
    state = tmp_path / "state"
    store, overgraph = _world(tmp_path)
    assert builder.turn(state, store, overgraph)["did"] == "nothing"
    eat_old.snapshot(store, state, say=lambda _t: None)
    eat_old.eat(store, overgraph, state, say=lambda _t: None)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    said = builder.turn(state, store, overgraph)
    assert said["did"] == "assembled" and said["old"]["things"] >= 1
    con = db(state)
    assert con.execute("SELECT 1 FROM member WHERE web = 'old:problem' AND subject = 'incident:late'").fetchone()
    con.close()
    store.close()


def _full_count(con) -> dict:
    """Intention: the crossings as a full count from the members would give them."""
    return {(a, b): n for a, b, n in con.execute(
        "SELECT x.web, y.web, COUNT(*) FROM member x JOIN member y ON x.subject = y.subject "
        "AND x.web < y.web WHERE x.web LIKE 'old:%' AND y.web LIKE 'old:%' GROUP BY x.web, y.web")}


def test_a_catch_up_moves_only_the_changed_crossings_and_stays_true(tmp_path, monkeypatch):
    """Intention: after the first full count a catch-up does not count every old web again,
    and the stored crossings still equal the full count (Claude, 2026-10-28: the full
    self-join had grown past 1600 s a turn and held the loop)."""
    from warp2.webs import eat_old
    from warp2.webs.home import db
    state = tmp_path / "state"
    store, overgraph = _world(tmp_path)
    eat_old.snapshot(store, state, say=lambda _t: None)
    eat_old.eat(store, overgraph, state, say=lambda _t: None)
    store.assert_fact("incident:late", "has", attr="note", value="came after")
    eat_old.catch_up(store, overgraph, state)
    full = []
    real = eat_old._crossings
    monkeypatch.setattr(eat_old, "_crossings", lambda con: (full.append(1), real(con)))
    store.assert_fact("incident:late", "contains", "incident:late::part")
    store.assert_fact("incident:late", "derives", "concept:fast_hash")
    store.assert_fact("problem:slow", "has", attr="level", value="3")
    said = eat_old.catch_up(store, overgraph, state)
    assert said["things"] >= 1
    assert full == []
    con = db(state)
    stored = {(a, b): n for a, b, n in con.execute(
        "SELECT a, b, shared FROM web_cross WHERE a LIKE 'old:%' AND b LIKE 'old:%'")}
    assert stored == _full_count(con)
    con.close()
    store.close()


def test_a_pair_that_no_longer_shares_is_removed(tmp_path):
    """Intention: a crossing taken down to nothing leaves, as the full count would leave it out."""
    from warp2.webs import eat_old
    from warp2.webs.home import db
    con = db(tmp_path / "state")
    con.execute("INSERT INTO web_cross VALUES ('old:a', 'old:b', 1)")
    eat_old._shift_crossings(con, {("old:a", "old:b"): 1}, {("old:a", "old:c"): 2})
    assert list(con.execute("SELECT a, b, shared FROM web_cross ORDER BY a, b")) == [("old:a", "old:c", 2)]
    con.close()
