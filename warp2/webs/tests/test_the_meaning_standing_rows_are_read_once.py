# WARP3/warp2/webs/tests/test_the_meaning_standing_rows_are_read_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_meaning_standing_rows_are_read_once.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/order.py, warp2/webs/home.py.
#  Description:
#    The meaning webs' standing rows are read once a write, not twice
#    (BUILD_LOG 2949): read_standing took 2,745 s of the 2026-12-14 webs turn.
#    The one read gives the same webs, members and order as the two did.
#  User intention (see warp2/webs/meaning_webs.py): preserve the requested
#    categorical separation; measure its cost before changing it.
# ============================================================================
from __future__ import annotations


def _state(tmp_path):
    """Intention: a small KG of tags, written into meaning webs once, so the next write has standing rows."""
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


def test_one_read_gives_what_the_two_reads_gave(tmp_path):
    """Intention: the sets equal order.members_of, in the same order; the strengths equal _standing_members."""
    from warp2.webs import meaning_webs, order
    from warp2.webs.home import db
    state = _state(tmp_path)
    con = db(state)
    two_before = order.members_of(con, meaning_webs.MEANING)
    two_standing = meaning_webs._standing_members(con, two_before)
    before, standing = meaning_webs._standing_and_before(con)
    con.close()
    assert before and before == two_before and list(before) == list(two_before)
    # Intention (BUILD_LOG 3064): the same members for each web; the order members come in within one web is not
    # read by anything (they are a view of the standing row's keys now, not a set).
    assert all(set(before[w]) == set(two_before[w]) and len(before[w]) == len(two_before[w]) for w in before)
    assert standing == two_standing


def test_a_write_reads_the_meaning_rows_once_before_writing(tmp_path, monkeypatch):
    """Intention: in one write, members_of is asked once (after the rows are written, for the carry), not also
    before them; the old code asked it twice."""
    from warp2.webs import meaning_webs, order
    state = _state(tmp_path)
    calls = []
    real = order.members_of

    # Intention: count each read of a kind's members, then read for real.
    def counted(con, kind):
        calls.append(kind)
        return real(con, kind)

    monkeypatch.setattr(order, "members_of", counted)
    said = meaning_webs.write(state)
    assert calls == [meaning_webs.MEANING]
    assert said["webs"] >= 1 and said["members_kept_whole"] >= 1
