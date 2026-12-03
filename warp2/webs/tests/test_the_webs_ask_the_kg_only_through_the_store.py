# WARP3/warp2/webs/tests/test_the_webs_ask_the_kg_only_through_the_store.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_webs_ask_the_kg_only_through_the_store.py
#  Used by   : pytest.
#  Uses      : warp2/webs/ (its code, read as text); warp2/webs/eat_old.py;
#              warp2/store/web_membership.py; warp2/store/store.py.
#  Description:
#    The connection web reads the KG only through the store's own package:
#    no file of warp2/webs asks the store's working view (its SQL table of
#    facts) itself, so when the store answers its questions from the KG's
#    corpus form the webs keep working with it. The two questions the webs
#    ask of the old webs are answered by the store's package, the same as
#    before they moved there.
#  User intention (Andrew, 2026-11-14 11:16): "make sure ... it will be there
#    and working when we get the new kg into the warp." BUILD_LOG 1638c.
# ============================================================================
"""Intention: the webs reach the KG through the store's questions only."""
from __future__ import annotations

from pathlib import Path

WEBS = Path(__file__).resolve().parents[1]


def test_no_file_of_the_webs_reads_the_stores_view_itself():
    """Intention: no `.view.` and no `FROM fact` in the webs' own code - those belong to the store's package."""
    found = []
    for path in sorted(WEBS.glob("*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if ".view." in code or "FROM fact" in code:
                found.append(f"{path.name}:{number}: {line.strip()}")
    assert not found, "the webs read the store's view themselves:\n" + "\n".join(found)


def test_the_old_webs_questions_are_answered_by_the_stores_package(tmp_path):
    """Intention: what eat_old asks is what web_membership answers - counts by old web and same-name meetings."""
    from warp2.store import web_membership as membership
    from warp2.store.store import Store, store_home
    from warp2.webs import eat_old
    store = Store(store_home(tmp_path / "state"), run="ask")
    store.assert_fact("warp2/x.py", "contains", "warp2/x.py::run")
    store.assert_fact("problem:slow", "has", attr="note", value="it was slow")
    store.assert_fact("concept:fast_hash", "has", attr="same_name_in:action", value="skill:fast hash")
    try:
        assert eat_old.distribution(store) == membership.live_by_web(store)
        assert eat_old.distribution(store)["warp2/x.py"] == {"structural": 1}
        assert eat_old.distribution(store, subjects=["problem:slow"]) == {"problem:slow": {"problem": 1}}
        assert eat_old.same_names(store) == [("concept:fast_hash", "action", "skill:fast hash")]
    finally:
        store.close()
