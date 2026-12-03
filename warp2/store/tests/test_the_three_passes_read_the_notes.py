# WARP3/warp2/store/tests/test_the_three_passes_read_the_notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_three_passes_read_the_notes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/store/checks.py; warp2/store/notes.py; warp2/store/store.py (a real store);
#              warp2/work/side/kg_checks.py (which notes a turn has left to read).
#  Description:
#    THAT EACH PASS FINDS WHAT IT IS FOR AND NOTHING ELSE, and that a finding is a NOTE - kept in the same KG,
#    standing beside what it disagrees with rather than changing it. The maths pass gets the most attention here
#    because a check on arithmetic in prose is the one most likely to cry wolf, and a pass that cries wolf is
#    worse than no pass.
#  User intention (Andrew, 2026-12-01): the logic, maths and common-error systems reading the inference web,
#    kept in the same KG, their findings contenders. BUILD_LOG 2500.
# ============================================================================
"""That the three passes find what they are for, and that a finding is a note in the same KG."""
from __future__ import annotations

from warp2.store import checks, notes
from warp2.store.store import Store


def a_store(tmp_path):
    """Intention: a real store - a finding is ordinary facts, so nothing is stood in for."""
    return Store(tmp_path / "state", run="checks", view_path=tmp_path / "view.sqlite3")


def test_the_logic_pass_finds_a_note_that_proves_and_does_not_prove_the_same_thing():
    """Intention: the plainest fault in logic there is, and it must be found whatever the spacing or case."""
    held = {notes.SAYS: "a", notes.PROVES: "the record halves", notes.DOES_NOT_PROVE: "  THE RECORD HALVES ",
            notes.INFERS: ""}
    found = checks.logic_faults(held)
    assert found == ["it says it proves and does not prove the same thing"]


def test_the_logic_pass_finds_an_inference_resting_on_nothing():
    """Intention: a note that infers while stating nothing it proves or does not prove has put its conclusion
    somewhere with nothing under it."""
    held = {notes.SAYS: "a", notes.PROVES: "", notes.DOES_NOT_PROVE: "", notes.INFERS: "that it will scale"}
    assert checks.logic_faults(held) == ["it infers something while stating nothing it proves or does not prove"]
    held[notes.PROVES] = "something"
    assert checks.logic_faults(held) == []


def test_the_logic_pass_finds_the_ring_that_the_layers_leave_to_it():
    """Intention: warp2/store/layers.py walks past a ring on purpose and leaves saying so to this pass, because
    a note standing on a note that stands on it proves nothing and that is a statement about logic."""
    stands = {"note:a": {"note:b"}, "note:b": {"note:c"}, "note:c": {"note:a"}}
    assert checks.logic_faults({}, stands, "note:a") == ["it stands on something that stands on it"]
    assert checks.logic_faults({}, {"note:a": {"paper:1"}}, "note:a") == []


def test_the_maths_pass_passes_a_share_its_own_numbers_give():
    """Intention: THE PASS MOST LIKELY TO CRY WOLF. A share that really is what two of the note's numbers come
    to must be left alone - 650,605 over 922,912 is 0.705, and saying so is right."""
    held = {notes.SAYS: "the fields form came to 650,605 bytes where the record spends 922,912",
            notes.PROVES: "a share of 0.705", notes.DOES_NOT_PROVE: "", notes.INFERS: ""}
    assert checks.maths_faults(held) == []


def test_the_maths_pass_catches_a_share_no_two_of_its_numbers_give():
    """Intention: and a share that is not what any two of them come to is said."""
    held = {notes.SAYS: "650,605 bytes against 922,912", notes.PROVES: "a share of 0.900",
            notes.DOES_NOT_PROVE: "", notes.INFERS: ""}
    found = checks.maths_faults(held)
    assert len(found) == 1 and "0.9" in found[0]


def test_the_maths_pass_is_as_exact_as_the_share_is_written():
    """Intention: the tolerance is the share's OWN PRECISION, so nothing is chosen by anyone: a share to one
    place is checked to one place and a rounder claim is not called wrong for being round."""
    rough = {notes.SAYS: "7 of 10", notes.PROVES: "a share of 0.7", notes.DOES_NOT_PROVE: "", notes.INFERS: ""}
    assert checks.maths_faults(rough) == []
    exact = {notes.SAYS: "7 of 10", notes.PROVES: "a share of 0.7051", notes.DOES_NOT_PROVE: "",
             notes.INFERS: ""}
    assert len(checks.maths_faults(exact)) == 1


def test_the_maths_pass_says_nothing_when_there_is_nothing_to_check():
    """Intention: a note with no share, or with fewer than two other numbers, gives the pass nothing to work
    with, and a pass with nothing to work with must say nothing rather than guess."""
    for held in ({notes.SAYS: "no numbers here at all"},
                 {notes.SAYS: "one number, 42, and a share of 0.5"},
                 {notes.SAYS: "0.5"}):
        full = {part: "" for part in notes.PARTS}
        full.update(held)
        assert checks.maths_faults(full) == []


def test_a_percentage_is_read_as_the_share_it_is():
    """Intention: "47%" and "0.47" are the same number to this pass, so a note written either way is checked
    the same."""
    assert checks.numbers_in("47%") == [0.47]
    held = {notes.SAYS: "47 of 100", notes.PROVES: "47%", notes.DOES_NOT_PROVE: "", notes.INFERS: ""}
    assert checks.maths_faults(held) == []


def test_the_common_pass_finds_a_proof_with_no_limit_and_parts_that_repeat(tmp_path):
    """Intention: what is wrong without being wrong in logic - a reading that states a proof and no limit on it,
    and two parts saying the same words, which is a note that has not done the work of telling them apart."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:one", "has", attr="kind", value="finding")
        held = {notes.SAYS: "the same words", notes.PROVES: "the same words", notes.DOES_NOT_PROVE: "",
                notes.INFERS: ""}
        found = checks.common_faults(store, held, ["finding:one"])
        assert "it states what it proves and no limit on it" in found
        assert any("say the same words" in one for one in found)
    finally:
        store.close()


def test_the_common_pass_finds_a_note_about_something_the_store_does_not_hold(tmp_path):
    """Intention: a note about nothing is the quietest way a web goes wrong, because it reads like a note."""
    store = a_store(tmp_path)
    try:
        held = {part: "" for part in notes.PARTS}
        held[notes.SAYS] = "a reading of something"
        assert checks.common_faults(store, held, []) == ["it is about nothing the store names"]
        found = checks.common_faults(store, held, ["finding:never-written"])
        assert found == ["it is about finding:never-written, which the store holds nothing of"]
    finally:
        store.close()


def test_a_finding_is_a_note_in_the_same_kg_that_stands_beside_what_it_doubts(tmp_path):
    """Intention: Andrew - the passes are "kept in the same kg" and what they find becomes "a contender for what
    should be there". So a finding is a note ABOUT the note, by the pass, and the note it doubts is untouched."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:one", "has", attr="kind", value="finding")
        note = notes.write(store, "finding:one", "maker:eye", says="a reading",
                           proves="that the thing holds")
        said = checks.over(store, note)
        assert not said["clean"]
        assert checks.COMMON in said["wrote"]
        # Intention: the finding is a note on the note - so it is in the KG, graded, and a contender.
        standing = notes.notes_on(store, note)
        assert len(standing) == 1 and standing[0][notes.BY] == checks.COMMON
        assert "no limit" in standing[0][notes.SAYS]
        # Intention: and the note it doubts says exactly what it said before.
        assert notes.read(store, note)[notes.SAYS] == "a reading"
    finally:
        store.close()


def test_a_pass_that_finds_nothing_writes_nothing(tmp_path):
    """Intention: silence from a pass is the pass agreeing. A note saying "I found no fault" would fill the web
    with agreement nobody can use."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:one", "has", attr="kind", value="finding")
        note = notes.write(store, "finding:one", "maker:eye", says="a careful reading",
                           proves="that this much holds", does_not_prove="that anything more does",
                           infers="that the next step is worth taking")
        said = checks.over(store, note)
        assert said["clean"] and said["wrote"] == {} and said["found"] == {}
        assert notes.notes_on(store, note) == []
    finally:
        store.close()


def test_a_turn_does_not_read_a_pass_s_own_findings_for_faults(tmp_path):
    """Intention: a finding is a note, so without this the passes would read their own findings for ever."""
    from warp2.work.side.kg_checks import KgChecksStep
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:one", "has", attr="kind", value="finding")
        note = notes.write(store, "finding:one", "maker:eye", says="a reading", proves="a thing")
        waiting = KgChecksStep._waiting(store, notes, checks)
        assert waiting == [note]
        checks.over(store, note)
        # Intention: the note has been read, so it is not waiting; and the finding written about it is not
        # waiting either, because nothing has been written about the finding.
        left = KgChecksStep._waiting(store, notes, checks)
        assert note not in left
    finally:
        store.close()
