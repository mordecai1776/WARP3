# WARP3/warp2/store/tests/test_a_note_says_what_it_proves_and_what_it_does_not.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_note_says_what_it_proves_and_what_it_does_not.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/store/notes.py; warp2/store/layers.py; warp2/store/store.py (a real store on a temp folder).
#  Description:
#    THAT A NOTE IS THE FOUR THINGS IT IS SUPPOSED TO BE, AND THAT A SECOND MAKER'S NOTE CONTENDS RATHER THAN
#    REPLACES. Those are the two things the layers above rest on. Also held here: that the layer of a note comes
#    out one above what it is about WITHOUT ANYONE SETTING IT, which is the whole reason the note `derives` its
#    data instead of pointing at it some other way.
#  User intention (Andrew, 2026-12-01): notes that give the shortest full accurate description, what it proves,
#    what it doesn't and what it infers, with every model's correction a contender. BUILD_LOG 2499.
# ============================================================================
"""That a note holds its four parts, that makers contend, and that its layer needs no setting."""
from __future__ import annotations

from warp2.store import layers, notes
from warp2.store.store import Store
from warp2.tags import grounding


def a_store(tmp_path):
    """Intention: a real store on a temp folder - the notes are ordinary facts, so nothing is stood in for."""
    return Store(tmp_path / "state", run="notes", view_path=tmp_path / "view.sqlite3")


def test_a_note_holds_its_four_parts_and_who_wrote_it(tmp_path):
    """Intention: the shape a reader is allowed to trust. Four questions answered for every note there is."""
    store = a_store(tmp_path)
    try:
        note = notes.write(store, "paper:zipf-1949", "maker:eye",
                           says="a count against its place is a straight line in logs",
                           proves="the places of the counts are ordered",
                           does_not_prove="that any one count is right",
                           infers="a corpus can be priced by place instead of by value")
        held = notes.read(store, note)
        assert held[notes.SAYS].startswith("a count against its place")
        assert held[notes.PROVES] == "the places of the counts are ordered"
        assert held[notes.DOES_NOT_PROVE] == "that any one count is right"
        assert held[notes.INFERS].startswith("a corpus can be priced")
        assert held[notes.BY] == "maker:eye"
        assert notes.about(store, note) == ["paper:zipf-1949"]
    finally:
        store.close()


def test_a_part_never_written_reads_back_empty_and_not_as_a_word(tmp_path):
    """Intention: a note that proves nothing says so by having nothing there. A word standing in for silence
    would be read later as a reading somebody made."""
    store = a_store(tmp_path)
    try:
        note = notes.write(store, "result:run-7", "maker:master", says="the run closed no units")
        held = notes.read(store, note)
        assert held[notes.SAYS] == "the run closed no units"
        assert held[notes.PROVES] == "" and held[notes.DOES_NOT_PROVE] == "" and held[notes.INFERS] == ""
    finally:
        store.close()


def test_a_note_with_nothing_to_say_is_refused(tmp_path):
    """Intention: the description of what is in the data is the whole reason a note exists. An empty one would
    be read as a real reading of the data, which is worse than no note at all."""
    store = a_store(tmp_path)
    try:
        for bad in ("", "   ", "\n"):
            try:
                notes.write(store, "paper:x", "maker:eye", says=bad)
            except ValueError as why:
                assert "say what is in the data" in str(why)
            else:
                raise AssertionError("a note saying nothing should have been refused")
    finally:
        store.close()


def test_a_second_maker_contends_and_the_same_maker_improves_its_own(tmp_path):
    """Intention: Andrew - "all models propose corrections with that becoming a contender for what should be
    there". So a second maker stands beside the first and both are offered; the same maker writing again
    improves its own note and does not multiply it."""
    store = a_store(tmp_path)
    try:
        first = notes.write(store, "paper:zipf-1949", "maker:eye", says="counts fall away with place")
        second = notes.write(store, "paper:zipf-1949", "maker:master", says="a count is one over its place")
        assert first != second
        again = notes.write(store, "paper:zipf-1949", "maker:eye", says="counts fall away with place, in logs")
        assert again == first
        held = notes.notes_on(store, "paper:zipf-1949")
        assert len(held) == 2
        assert {one[notes.BY] for one in held} == {"maker:eye", "maker:master"}
        # Intention: the improved note is the one that is read, not the words it replaced.
        mine = [one for one in held if one["note"] == first][0]
        assert mine[notes.SAYS] == "counts fall away with place, in logs"
        # Intention: every note carries a grade - the store grades every fact as it is written, so even a note
        # nobody vouched for has the grade its own shape earns.
        assert all(isinstance(one["grade"], int) for one in held)
    finally:
        store.close()


def test_a_notes_layer_is_one_above_what_it_is_about_with_nobody_setting_it(tmp_path):
    """Intention: THE REASON A NOTE `derives` ITS DATA. The layers are read off the graph's shape, so a note is
    at layer 1 the moment it is written, and a note over notes is at layer 2, with nothing to keep consistent."""
    store = a_store(tmp_path)
    try:
        first = notes.write(store, "paper:zipf-1949", "maker:eye", says="counts fall away with place")
        second = notes.write(store, "result:corpus-measure", "maker:eye", says="the corpus came to 0.661")
        stands = layers.stands_on(store)
        held = layers.layers_of(stands)
        assert held["paper:zipf-1949"] == 0 and held["result:corpus-measure"] == 0
        assert held[first] == 1 and held[second] == 1
        # Intention: a note over two notes - the layer above, which is what "glean any new insight" writes.
        over = notes.write(store, first, "maker:master", says="place-priced corpora agree with the measured 0.661",
                           infers="the places and the measure are the same fact twice")
        store.assert_fact(over, notes.ABOUT, second)
        held = layers.layers_of(layers.stands_on(store))
        assert held[over] == 2
        assert sorted(notes.about(store, over)) == sorted([first, second])
    finally:
        store.close()


def test_the_data_with_no_note_yet_is_what_a_turn_is_for(tmp_path):
    """Intention: a turn has to be able to ask what is left to do without reading every note there is."""
    store = a_store(tmp_path)
    try:
        notes.write(store, "paper:one", "maker:eye", says="something")
        assert notes.written_on(store) == {"paper:one"}
        left = notes.without_a_note(store, ["paper:one", "paper:two", "result:three"])
        assert left == ["paper:two", "result:three"]
    finally:
        store.close()


def test_what_a_turn_can_say_about_its_notes(tmp_path):
    """Intention: a step says what happened in its own words, and "how many are whole" is the thing worth
    knowing - a note missing three of its four parts is not yet a reading."""
    store = a_store(tmp_path)
    try:
        whole = notes.write(store, "paper:one", "maker:eye", says="a", proves="b", does_not_prove="c", infers="d")
        thin = notes.write(store, "paper:two", "maker:eye", says="a")
        said = notes.says_about(store, [whole, thin])
        assert said == {"notes": 2, "all_four_parts": 1}
    finally:
        store.close()


def test_a_note_written_under_who_is_speaking_is_graded_and_sorts_first(tmp_path):
    """Intention: what makes a contender a contender. A note written under its maker's own source level is
    graded by the store as it is written, so the contenders come out in order of what the store thinks of them
    and the judging system has something to choose on. The ungraded note goes last, because nobody is standing
    behind it yet - not because it is wrong. The grade is the store's own, not a number notes.py works out."""
    store = a_store(tmp_path)
    try:
        notes.write(store, "paper:one", "maker:quiet", says="something nobody vouched for")
        notes.write(store, "paper:one", "maker:trusted", says="something somebody stood behind",
                    # Intention (BUILD_LOG 2558): a grade ON the ladder (0..5, Andrew's word). The old 90 was off it,
                    # and since 2556 a grade off the ladder is read as no grade, which is what that rule is for.
                    level=grounding.CHECKED)
        held = notes.notes_on(store, "paper:one")
        assert len(held) == 2
        assert held[0][notes.BY] == "maker:trusted" and held[1][notes.BY] == "maker:quiet"
        assert held[0]["grade"] > held[1]["grade"]
        # Intention: and the graded one says the same four things as any other note - grading changes what it is
        # worth, never what it is.
        assert notes.read(store, held[0]["note"])[notes.SAYS] == "something somebody stood behind"
    finally:
        store.close()
