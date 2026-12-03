# WARP3/warp2/research/tests/test_open_needs_are_read_from_the_needs_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_open_needs_are_read_from_the_needs_alone.py
#  Used by   : pytest.
#  Uses      : warp2/research/need.py (Needs, OPEN, ANSWERED), warp2/store/store.py (said_now).
#  Description:
#    The open needs are found from the needs said to be open alone, not from
#    the state of every thing: the same needs as the old way (every thing's
#    newest state, kept when it is open and the thing is a need), in the
#    same order - with a need answered after it was open left out, a need
#    opened again kept, and other things with an "open" state left out.
#  User intention (Andrew, 2026-11-22 15:33: "keep looking" - derive_work spent
#    15-33 s a pass reading every thing's state to find the open needs).
# ============================================================================
from __future__ import annotations

from warp2.research.need import ANSWERED, OPEN, Needs
from warp2.store.store import Store


def _old_way(store) -> list:
    """Intention: the open needs as they were found before - every thing's newest state."""
    return [f["subject"] for f in store.current(attr="state")
            if f["value"] == OPEN and str(f["subject"]).startswith("need:")]


def test_the_open_needs_are_the_same_as_before(tmp_path):
    store = Store(tmp_path / "state", run="needs", view_path=tmp_path / "view.sqlite3")
    needs = Needs(store)
    made = [needs.raise_need(f"concept:{n}", f"What is thing {n} for?")["need"] for n in range(12)]
    store.assert_fact("job:7", "has", attr="state", value=OPEN)          # not a need
    for need in made[::3]:
        store.assert_fact(need, "has", attr="state", value=ANSWERED)    # answered after it was open
    store.assert_fact(made[3], "has", attr="state", value=OPEN)         # opened again
    found = [row["need"] for row in needs.open_needs()]
    assert found == _old_way(store)
    assert made[3] in found and made[0] not in found and "job:7" not in found
    print(f"\n  [OK] {len(found)} open needs, the same and in the same order as reading every thing's state")


def test_said_now_is_current_by_attribute_in_two_columns(tmp_path):
    """Intention: store.said_now(attr) gives every thing's newest statement of an attribute, as current(attr=) does,
    in its order - with a thing that said it twice keeping its newest."""
    store = Store(tmp_path / "state", run="said", view_path=tmp_path / "view.sqlite3")
    for n in range(8):
        store.assert_fact(f"concept:{n}", "has", attr="name", value=f"thing {n}")
    store.assert_fact("concept:2", "has", attr="name", value="thing two, renamed")
    store.assert_fact("file:a.py", "has", attr="name", value="a")
    assert store.said_now("name") == [(f["subject"], f["value"]) for f in store.current(attr="name")]
    assert ("concept:2", "thing two, renamed") in store.said_now("name")
    print("\n  [OK] said_now gave what current(attr=) gives, from two columns")


def test_standing_counts_the_same_from_the_columns(tmp_path):
    """Intention (2026-11-22): research's standing read from the state column counts what reading every state row
    counted."""
    store = Store(tmp_path / "state", run="needs", view_path=tmp_path / "view.sqlite3")
    needs = Needs(store)
    made = [needs.raise_need(f"concept:{n}", f"What is thing {n} for?")["need"] for n in range(9)]
    store.assert_fact("job:7", "has", attr="state", value=OPEN)
    for need in made[::3]:
        store.assert_fact(need, "has", attr="state", value=ANSWERED)
    old = {}
    for f in store.current(attr="state"):
        if str(f["subject"]).startswith("need:"):
            old[f["value"]] = old.get(f["value"], 0) + 1
    said = needs.standing()
    assert said["asked"] == sum(old.values()) == 9
    assert said["open"] == old.get(OPEN, 0) == 6 and said["answered"] == old.get(ANSWERED, 0) == 3
