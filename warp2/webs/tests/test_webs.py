# WARP3/warp2/webs/tests/test_webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_webs.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/webs/*, warp2/store/store.py, warp2/store/context.py.
#  Description:
#    The connection KG proven part by part: links grow only from work that
#    passed and fade; the use webs are connected and come out the same with
#    or without Leiden; the meaning webs are the formal concepts; the
#    arbiter's rules hold; settings learn; given leads until done has a
#    record; the research seeds once; a builder turn runs end to end; the
#    context slice is handed what the webs hold.
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import random


def _store(tmp_path):
    """Intention: a real store in a scratch state folder."""
    from warp2.store.store import Store, store_home
    return Store(store_home(tmp_path / "state"), run="webs")


def test_links_grow_from_passes_and_fade(tmp_path):
    """Intention: a pass makes links, a failure only weakens, and the log rebuilds the same links."""
    from warp2.webs import use_links
    state = tmp_path / "state"
    use_links.record(state, "build", {"a": 0.5, "b": 0.5}, passed=False)
    assert use_links.links(state) == []
    use_links.record(state, "build", {"a": 0.5, "b": 0.3, "c": 0.2}, passed=True)
    first = {(a, b): w for a, b, w in use_links.links(state)}
    assert first[("a", "b")] > first[("b", "c")] > 0
    use_links.record(state, "build", {"a": 0.5, "b": 0.5}, passed=False)
    after = {(a, b): w for a, b, w in use_links.links(state)}
    assert after[("a", "b")] < first[("a", "b")]
    assert after[("b", "c")] < first[("b", "c")]
    use_links.rebuild(state)
    again = {(a, b): round(w, 9) for a, b, w in use_links.links(state)}
    assert again == {k: round(v, 9) for k, v in after.items()}


def test_use_webs_are_connected_either_way(tmp_path, monkeypatch):
    """Intention: two tight groups tied weakly are two webs, and the fallback finds the same."""
    from warp2.webs import use_webs
    pairs = [("a", "b", 1.0), ("b", "c", 1.0), ("a", "c", 1.0),
             ("x", "y", 1.0), ("y", "z", 1.0), ("x", "z", 1.0), ("c", "x", 0.05), ("p", "q", 0.0001)]
    found = use_webs.find(pairs, 1.0)
    monkeypatch.setattr(use_webs, "_leiden", lambda graph, resolution: None)
    fallback = use_webs.find(pairs, 1.0)
    assert sorted(map(sorted, found)) == sorted(map(sorted, fallback)) == [["a", "b", "c"], ["p", "q"], ["x", "y", "z"]]
    assert use_webs.connected(use_webs._graph(pairs), ["a", "b", "x"]) == [["a", "b"], ["x"]]


def test_meaning_webs_are_the_formal_concepts():
    """Intention: the same tags give exactly the concepts, and none under the iceberg."""
    from warp2.webs.meaning_webs import concepts, covers
    things = {"t1": {"sort", "list"}, "t2": {"sort", "list", "fast"}, "t3": {"sort", "fast"}, "t4": {"tree"}}
    found = concepts(things, 2)
    as_sets = {(frozenset(e), frozenset(i)) for e, i in found}
    assert as_sets == {
        (frozenset({"t1", "t2", "t3"}), frozenset({"sort"})),
        (frozenset({"t1", "t2"}), frozenset({"sort", "list"})),
        (frozenset({"t2", "t3"}), frozenset({"sort", "fast"})),
    }
    assert len(covers(found)) == 2


def test_the_arbiter_keeps_the_peace(tmp_path):
    """Intention: stronger proof wins; the same evidence never flips; a tie stands and is sent up."""
    from warp2.webs import arbiter
    from warp2.webs.home import db
    state = tmp_path / "state"
    con = db(state)
    assert arbiter.decide(state, con, "t", "in", 2, "e1", "models")["applied"]
    assert not arbiter.decide(state, con, "t", "out", 2, "e2", "code")["applied"]
    assert not arbiter.decide(state, con, "t", "out", 1, "e3", "one")["applied"]
    assert not arbiter.decide(state, con, "t", "out", 3, "e1", "code")["applied"]
    assert arbiter.decide(state, con, "t", "out", 3, "e4", "record")["applied"]
    con.commit()
    con.close()
    assert "t" in arbiter.up_for_oracle(state)


def test_settings_learn_and_start_from_the_hand_set_value(tmp_path):
    """Intention: a hand-set value leads at first; a value that keeps failing loses its lead."""
    import json
    from warp2.webs import settings
    from warp2.webs.home import folder
    state = tmp_path / "state"
    (folder(state) / "settings_set.json").write_text(json.dumps({"fade": 0.03}))
    assert settings.value(state, "fade") == 0.03
    assert settings.best(state)["fade"]["value"] == 0.03
    for _ in range(40):
        settings.choose(state, random.Random(1))
        settings.learn(state, 0.0 if settings.value(state, "fade") == 0.03 else 1.0)
    assert settings.best(state)["fade"]["value"] != 0.03


def test_given_leads_until_done_has_a_record(tmp_path):
    """Intention: with no record a web reads a half; done work with a record moves it most."""
    from warp2.webs import order
    from warp2.webs.home import db
    state = tmp_path / "state"
    con = db(state)
    assert abs(order.lift(state, con, "use:w") - 0.5) < 1e-9
    con.execute("INSERT INTO web_use VALUES ('use:w', 'build', 'done', 9, 10)")
    con.execute("INSERT INTO web_use VALUES ('use:w', 'build', 'given', 0, 1)")
    assert order.lift(state, con, "use:w", "build") > 0.7
    con.close()


def test_research_is_seeded_once_as_given(tmp_path):
    """Intention: every idea goes in with its sources and a need, once, as given and one reader's word."""
    from warp2.webs import proof, research_seed
    store = _store(tmp_path)
    first = research_seed.seed(store)
    assert first["ideas"] == first["known"] == len(research_seed.IDEAS)
    assert research_seed.seed(store)["ideas"] == 0
    about = research_seed.subject("leiden community detection")
    assert store.current(relation="supports", obj=about)
    assert proof.of(store, about)[:2] == (proof.ONE_MODEL, proof.GIVEN)
    store.close()


def test_a_builder_turn_runs_and_the_slice_is_handed_the_webs(tmp_path, monkeypatch):
    """Intention: links from use become a web, and the context slice offers its members' facts.

    The settings are held at their start for this turn, so the one pair is
    cut the same way every time (a fine enough resolution splits any pair).
    """
    from warp2.store.context import Context
    from warp2.webs import builder, use_links
    monkeypatch.setattr(builder.settings, "choose", lambda state_dir: {})
    monkeypatch.setattr(builder.eat_old, "eaten", lambda state_dir: True)
    from warp2.webs.reader import WebReader
    state = tmp_path / "state"
    store = _store(tmp_path)
    store.assert_fact("term:sort", "has", attr="kind", value="term")
    store.assert_fact("term:heap", "has", attr="note", value="a heap keeps the least on top")
    for _ in range(5):
        use_links.record(state, "build", {"term:sort": 0.5, "term:heap": 0.5}, passed=True)
    said = builder.turn(state, store)
    assert said["did"] == "assembled" and said["use"]["webs"] == 1
    sliced = Context(store, webs=WebReader(state)).slice("term:sort", action_kind="build")
    mates = [i for i in sliced["items"] if i["via"].startswith("use:")]
    assert mates and mates[0]["subject"] == "term:heap"
    store.close()


def test_meaning_webs_keep_unchanged_members_whole_and_ask_apart_once(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 914): a second run with the same tags rewrites no membership rows, and the oracle's
    "apart" answers are read as one set — the same webs, the same members, a fraction of the work."""
    from warp2.webs import arbiter, home, meaning_webs, settings
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        rows = []
        for i in range(12):
            rows.append((f"thing:{i}", "tag:a"))
            if i % 2 == 0:
                rows.append((f"thing:{i}", "tag:b"))
            if i % 3 == 0:
                rows.append((f"thing:{i}", "tag:c"))
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)", rows)
        con.execute("INSERT OR REPLACE INTO decision VALUES (?, ?, ?, ?, ?, ?)",
                    ("apart:a|thing:1", arbiter.APART, 1, "", 0, 0))
    assert arbiter.apart_set(con) == {("a", "thing:1")}
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    first = meaning_webs.write(state)
    assert first["webs"] >= 1 and first["members_rewritten"] >= 1 and first["members_kept_whole"] == 0
    con = home.db(state)
    members = sorted(con.execute("SELECT web, subject, strength FROM member"))
    assert ("thing:1" not in {m[1] for m in members if m[0] in
                             {w for (w, n) in con.execute("SELECT id, name FROM web") if n == "a"}})
    con.close()
    second = meaning_webs.write(state)
    assert second["webs"] == first["webs"] and second["members_rewritten"] == 0
    assert second["members_kept_whole"] == first["members_rewritten"]
    con = home.db(state)
    assert sorted(con.execute("SELECT web, subject, strength FROM member")) == members
    assert second["member_rows_written"] == 0 and second["member_rows_removed"] == 0
    # Intention (BUILD_LOG 929): one thing gains a tag — only the rows that changed are written, and the members
    # read back are exactly what a full rewrite would have given.
    with con:
        con.execute("INSERT OR REPLACE INTO term VALUES (?, ?)", ("thing:12", "tag:a"))
    con.close()
    third = meaning_webs.write(state)
    assert 0 < third["member_rows_written"] < len(members)
    by_name = "SELECT w.name, m.subject, m.strength FROM member m JOIN web w ON w.id = m.web"
    con = home.db(state)
    after = sorted(con.execute(by_name))
    con.close()
    # Intention: the same tags from nothing (a full write) give the same members, web by web (names are the webs'
    # stable identity; ids follow the members a web had before).
    with home.db(state) as con:
        con.execute("DELETE FROM member")
    con.close()
    meaning_webs.write(state)
    con = home.db(state)
    assert sorted(con.execute(by_name)) == after, "the diff equals a full rewrite"
    con.close()
