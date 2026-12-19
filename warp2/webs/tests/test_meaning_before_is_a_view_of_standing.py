# WARP3/warp2/webs/tests/test_meaning_before_is_a_view_of_standing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_before_is_a_view_of_standing.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/shared_counts.py, warp2/webs/home.py.
#  Description:
#    The meaning webs' `before` holds each web's members as a VIEW of its
#    standing row's keys, not as a second set of the same names (BUILD_LOG
#    3064): the runner held both copies through the whole meaning part
#    (30.9 GB at write_rows on 2026-12-18; sets were 6.2 GB of its Python
#    objects). The views still go the quicker (bits) way in shared_counts,
#    and the counts and the whole write stay the same. Fails on the code
#    before 3064 (`before` held its own sets; a keys view went member by
#    member).
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
from __future__ import annotations


def _state(tmp_path):
    """Intention: a small KG of tags, written into meaning webs once, so the next read has standing rows."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    con = db(tmp_path / "state")
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)",
                        [(f"s{i}", t) for i in range(9) for t in
                         (["kind:a", "kind:b"] if i < 4 else ["kind:a", "kind:c"] if i < 7 else ["kind:a"])])
    con.close()
    meaning_webs.write(tmp_path / "state")
    return tmp_path / "state"


def test_before_holds_no_second_copy_of_the_members(tmp_path):
    """Intention: each web's members in `before` are the keys of its standing row itself (one copy, not two)."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    con = db(_state(tmp_path))
    before, standing = meaning_webs._standing_and_before(con)
    con.close()
    assert before and list(before) == list(standing)
    for web, members in before.items():
        assert not isinstance(members, (set, frozenset))
        # Intention: a name added to the standing row shows in `before` at once - the same object, not a copy.
        standing[web]["only-in-standing"] = 1.0
        assert "only-in-standing" in members


def test_a_keys_view_is_counted_the_quicker_way_with_the_same_counts(monkeypatch):
    """Intention: keys views go by bits, as sets do, when that takes fewer steps; the counts equal the sets'."""
    from warp2.webs import shared_counts as sc
    members = [f"m{i}" for i in range(40)]
    as_sets = {f"w{k}": set(members[k:k + 30]) for k in range(8)}
    as_views = {w: dict.fromkeys(sorted(m)).keys() for w, m in as_sets.items()}
    groups = [set(members[:25]), set(members[10:40])]
    want = sc.shared_counts(groups, as_sets)

    # Intention: going member by member here is the slow way the meaning webs must not fall back to.
    def refused(_groups, _sets):
        raise AssertionError("keys views went member by member")

    monkeypatch.setattr(sc, "by_member", refused)
    assert sc.shared_counts(groups, as_views) == want
    view_groups = [dict.fromkeys(g).keys() for g in groups]
    assert sc.shared_counts(view_groups, as_views) == want


def test_the_second_write_is_the_same_with_views(tmp_path):
    """Intention: a turn over standing rows (before read as views) leaves the same webs and rows as the first."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    state = _state(tmp_path)
    con = db(state)
    first = sorted(con.execute("SELECT web, subject, strength FROM member"))
    con.close()
    said = meaning_webs.write(state)
    con = db(state)
    second = sorted(con.execute("SELECT web, subject, strength FROM member"))
    con.close()
    assert first and second == first
    assert said["members_rewritten"] == 0 and said["members_kept_whole"] >= 1
