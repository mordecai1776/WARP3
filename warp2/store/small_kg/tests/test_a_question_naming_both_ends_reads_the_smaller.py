# WARP3/warp2/store/small_kg/tests/test_a_question_naming_both_ends_reads_the_smaller.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_a_question_naming_both_ends_reads_the_smaller.py
#  Used by   : pytest.
#  Uses      : warp2/store/store.py, warp2/store/small_kg/kg.py (current, _reach),
#              warp2/store/small_kg/tests/test_the_kg_is_the_dehydrated_tag_one.py (the written store, the replay).
#  Description:
#    A question that names a fact's subject and its object (and no
#    attribute) is read from whichever end has fewer pages of facts. The
#    answer must be the same either way: every (subject, relation, object)
#    of a written store is asked with the object end made the smaller, and
#    with it made the larger, and both answers are checked against a plain
#    replay of the lane.
#  User intention (Andrew, 2026-11-22: "keep going" - the slow steps made
#    quick; the webs' notes read every member of a web for each one asked).
# ============================================================================
from __future__ import annotations

from warp2.store.small_kg.kg import SmallKG
from warp2.store.small_kg.tests.test_the_kg_is_the_dehydrated_tag_one import (  # noqa: F401 - the fixture
    RELATIONS, THINGS, Replayed, _ids, written)
from warp2.store.store import Store


def test_both_ends_give_the_same_answer(written, monkeypatch):  # noqa: F811 - the fixture
    state, _keys = written
    store = Store(state)
    replayed = Replayed(store.lane)
    asked = 0
    for smaller in ("object", "subject"):
        monkeypatch.setattr(SmallKG, "_reach", lambda self, way, text, s=smaller: 0 if way == s else 1)
        for subject in THINGS:
            for obj in THINGS:
                for relation in RELATIONS + [None]:
                    got = _ids(store.current(subject=subject, relation=relation, obj=obj))
                    assert got == _ids(replayed.current(subject=subject, relation=relation, object=obj)), \
                        (smaller, subject, relation, obj)
                    asked += 1
    print(f"\n  [OK] {asked} questions naming both ends answered the same from either end")


def test_said_now_answers_as_current_over_folded_and_edge(written):  # noqa: F811 - the fixture
    """Intention (2026-11-22): store.said_now(attr) - each thing's newest statement of an attribute from the
    attribute's own columns - is what current(attr=) gives, over a store with folded facts and facts since."""
    state, _keys = written
    store = Store(state)
    for attr in ("status", "kind", "name", "learned:x"):
        assert store.said_now(attr) == [(r["subject"], r["value"]) for r in store.current(attr=attr)], attr
    print("\n  [OK] said_now answered as current(attr=) for every attribute, folded and since")
