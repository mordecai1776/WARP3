# WARP3/warp2/store/tests/test_the_warp_builds_its_own_layers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_warp_builds_its_own_layers.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/{own_notes,combine,notes,layers}.py, warp2/work/side/kg_own_layers.py,
#              warp2/tags/grounding.py, warp2/store/store.py.
#  Description:
#    BUILD_LOG 2534. The first layer is the smallest note on each thing, read out of the store and its grades with
#    no model; a note is as sure as what it says; the second layer has a note for each thing several sources point
#    at, made from their combined parts; the layer beyond combines the notes that stand on data in common; an
#    inference one note makes that another proves becomes proven in the note over them; and it stops by itself.
#  User intention (Andrew, 2026-12-02 15:01, 15:14).
# ============================================================================
"""The warp builds its own layers of notes, with its own tools."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.store import combine, layers, notes, own_notes
from warp2.store.store import Store
from warp2.tags import grounding
from warp2.work.side.kg_own_layers import KgCombineStep, KgOwnNotesStep


def a_store(tmp_path):
    return Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")


def filled(store):
    """Intention: two needs, three findings (two answer the first need, one the second), one project all support."""
    for at, need in ((1, "need:a"), (2, "need:a"), (3, "need:b")):
        found = f"finding:{at}"
        store.assert_fact(found, "has", attr="kind", value="finding")
        store.assert_fact(found, "has", attr="summary", value=f"what finding {at} found out about layers")
        store.assert_fact(found, "derives", need)
        store.assert_fact(found, "supports", "project:x")
    with store.as_source(grounding.PROVEN):
        store.assert_fact("finding:1", "has", attr="proved_by", value="a test")


def test_the_first_note_is_read_out_of_the_store_and_its_grades(tmp_path):
    store = a_store(tmp_path)
    try:
        filled(store)
        parts = own_notes.four_parts(store, "finding:1")
        assert parts["says"] == "finding holding: proved_by, summary"       # what is in there
        assert parts["proves"] == "proved_by" and "summary (not known)" in parts["does_not_prove"]
        # Intention (Andrew, 15:39): INFERS IS WHAT THE DATA TELLS US - what its facts say, and about what.
        tells = parts["infers"].split("\n")
        assert tells[0] == "tells us about: need:a, project:x"
        assert "summary: what finding 1 found out about layers" in tells and "proved_by: a test" in tells
        note = own_notes.write_first(store, "finding:1")
        # Intention: as sure as what it says - the summary is "not known", so the note is, and reading a thing
        # never made it surer.
        assert grounding.of_thing(store, note) == grounding.NOT_KNOWN
        assert own_notes.waiting(store, ["finding:1", "finding:2"]) == ["finding:2"]
        store.assert_fact("empty:thing", "has", attr="kind", value="finding")
        assert own_notes.write_first(store, "empty:thing") == ""
    finally:
        store.close()


def test_combined_parts_follow_the_rules():
    one = {"says": "finding: layers grow", "proves": "a", "does_not_prove": "b (not known)", "infers": "c\nd\ng"}
    two = {"says": "finding: layers stop", "proves": "c", "does_not_prove": "e (not known)", "infers": "f\ng"}
    made = combine.combined([one, two], "need:a")
    assert made["proves"] == "a\nc"                                 # what either proves
    assert made["does_not_prove"] == "b (not known)\ne (not known)"
    # Intention: `c` was told by one and PROVEN by the other, so it is proven; `g` is told by both, so it is what
    # the data tells us together; `d` and `f` are each told once and stay one layer down, counted.
    assert made["infers"] == "g\n2 more things are told by one note each, in the notes under this one"
    assert made["says"].startswith("2 notes about need:a") and "layers" in made["says"]


def test_the_layers_climb_by_combining_and_stop_by_themselves(tmp_path):
    store = a_store(tmp_path)
    try:
        filled(store)
        shared = SimpleNamespace(root=".", state=str(tmp_path), loop=SimpleNamespace(store=store), tell=lambda s: None)
        first = KgOwnNotesStep(shared)
        assert first.behind()
        assert first.body()["wrote"] == 3 and not first.behind()
        up = KgCombineStep(shared)
        second = up.body()
        # Intention: need:a (two findings) and project:x (three) are each pointed at by several; need:b by one.
        assert second["wrote"] == 2
        third = up.body()
        assert third["wrote"] == 1                                   # the two second notes stand on data in common
        assert up.body()["wrote"] == 0 and not up.behind()           # nothing left shares anything
        held = layers.layers_of(layers.stands_on(store))
        depth = sorted(held[n] for n in combine.Web(store).mine)
        # Intention: three first notes, two over them, one over those - each a layer above what it was made
        # from (a finding itself stands on its need, so the count starts above the data, not at one).
        assert [at - depth[0] for at in depth] == [0, 0, 0, 1, 1, 2]
        top = [n for n in combine.Web(store).tops()][0]
        assert grounding.of_thing(store, top) == grounding.NOT_KNOWN  # as sure as the least sure note under it
        assert "proved_by" in notes.read(store, top)["proves"]
    finally:
        store.close()


def test_the_receipt_names_what_the_turn_read(tmp_path):
    """Intention (BUILD_LOG 2548): the turn's receipt names the run of sources it read and one note it wrote, so
    the note can be checked against its source by name, with no scan of the store."""
    store = a_store(tmp_path)
    try:
        filled(store)
        shared = SimpleNamespace(root=".", state=str(tmp_path), loop=SimpleNamespace(store=store), tell=lambda s: None)
        said = KgOwnNotesStep(shared).body()
        assert said["read_from"] == "finding:1" and said["read_to"] == "finding:3"
        assert said["a_note"] == notes.name_for("finding:1", own_notes.BY)
        assert notes.about(store, said["a_note"]) == ["finding:1"]
    finally:
        store.close()
