# WARP3/warp2/webs/tests/test_meaning_strengths_are_shared.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_strengths_are_shared.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py.
#  Description:
#    The meaning webs' standing rows keep ONE float object per distinct
#    strength (BUILD_LOG 3061): on 2026-12-18 read_standing grew the runner
#    7.9 -> 18.9 GB and gather_members to 26.6 GB, each row holding its own
#    float. The values and the answers stay the same; only the memory falls.
#    Fails on the code before 3061 (no SharedStrengths; every row's float is
#    its own object).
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
                        [(f"s{i}", t) for i in range(12) for t in
                         (["kind:a", "kind:b"] if i < 5 else ["kind:a", "kind:c"] if i < 9 else ["kind:a"])])
    con.close()
    meaning_webs.write(tmp_path / "state")
    return tmp_path / "state"


def _objects_by_value(standing: dict) -> dict:
    """Intention: {strength value: the distinct float objects holding it} over every standing row."""
    out: dict = {}
    for members in standing.values():
        for strength in members.values():
            out.setdefault(strength, set()).add(id(strength))
    return out


def test_one_float_holds_each_strength(tmp_path):
    """Intention: rows with the same strength hold the same float object, in both standing reads."""
    from warp2.webs import meaning_webs
    from warp2.webs.home import db
    state = _state(tmp_path)
    con = db(state)
    before, standing = meaning_webs._standing_and_before(con)
    alone = meaning_webs._standing_members(con, before)
    con.close()
    rows = sum(len(m) for m in standing.values())
    assert rows > len(_objects_by_value(standing))
    assert all(len(ids) == 1 for ids in _objects_by_value(standing).values())
    assert all(len(ids) == 1 for ids in _objects_by_value(alone).values())
    assert alone == standing


def test_shared_strengths_keep_the_value(tmp_path):
    """Intention: the shared float equals what it stands for, and the same value always gives the same object."""
    from warp2.webs.meaning_webs import SharedStrengths
    shared = SharedStrengths()
    a, b = shared.one(2 / 3), shared.one(float("0.6666666666666666"))
    assert a == 2 / 3 and a is b
    assert shared.one(1) == 1.0 and isinstance(shared.one(1), float)
