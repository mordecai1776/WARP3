# WARP3/warp2/store/tests/test_a_note_says_when_it_read_its_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_note_says_when_it_read_its_source.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/own_notes.py, warp2/store/notes.py, warp2/store/store.py (a real store on a temp folder).
#  Description:
#    BUILD_LOG 2558. The warp's own note keeps READ_AS_OF: the newest valid_from among the facts it was read from.
#    Then store.as_of(read_as_of, source) gives back exactly what the note was made from, even after the source
#    changes. Fails on the old code (no such fact on the note).
#  User intention: Muse 2987 (for the audit Codex runs) asked for it; Claude 868 proposed it.
# ============================================================================
"""A note says up to when it read its source, so its input can be found again."""
from __future__ import annotations

import time

from warp2.store import own_notes
from warp2.store.store import Store
from warp2.tags import grounding


def a_store(tmp_path):
    """Intention: a real store - the moment is an ordinary fact, so nothing is stood in for."""
    return Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")


def kept(store, note: str) -> str:
    """Intention: the read_as_of fact on a note, as the store holds it now."""
    rows = [row for row in store.current(subject=note) if row.get("attr") == own_notes.READ_AS_OF]
    return str(rows[0]["value"]) if rows else ""


def test_the_note_keeps_the_newest_moment_it_read(tmp_path):
    """Intention: the moment is the newest of the facts read, from the same read as the parts."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:1", "has", attr="kind", value="finding")
        store.assert_fact("finding:1", "has", attr="summary", value="first words")
        store.assert_fact("finding:1", "supports", "project:x")
        newest = max(str(row["valid_from"]) for row in store.current(subject="finding:1"))
        assert own_notes.four_parts(store, "finding:1")[own_notes.READ_AS_OF] == newest
        note = own_notes.write_first(store, "finding:1")
        assert kept(store, note) == newest
    finally:
        store.close()


def test_as_of_that_moment_gives_back_what_the_note_was_made_from(tmp_path):
    """Intention: the point of the fact - after the source changes, the old input can still be read back."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:2", "has", attr="kind", value="finding")
        store.assert_fact("finding:2", "has", attr="summary", value="before")
        note = own_notes.write_first(store, "finding:2")
        when = kept(store, note)
        assert when
        time.sleep(0.01)
        store.assert_fact("finding:2", "has", attr="summary", value="after")
        then = [row for row in store.as_of(when, "finding:2") if row.get("attr") == "summary"]
        assert [str(row.get("value")) for row in then] == ["before"]
    finally:
        store.close()


def test_a_thing_that_says_nothing_still_writes_no_note(tmp_path):
    """Intention: the new fact never makes a note where there was none."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("empty:thing", "has", attr="kind", value="finding")
        assert own_notes.write_first(store, "empty:thing") == ""
    finally:
        store.close()


def test_an_ended_fact_is_not_given_back_as_input(tmp_path):
    """Intention: Codex 755's case (BUILD_LOG 2559). A from t1, B from t2, A ends at t3 > t2, the note is read
    after t3: it read B only. as_of(read_as_of) also gives A, so the moment alone is not the input; the kept keys
    give back B and only B. Fails on the old code (no read_facts, no read_back)."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:3", "has", attr="kind", value="finding")
        old = store.assert_fact("finding:3", "has", attr="first", value="a")
        time.sleep(0.01)
        store.assert_fact("finding:3", "has", attr="second", value="b")
        time.sleep(0.01)
        store.invalidate(old, "ended for the test")
        note = own_notes.write_first(store, "finding:3")
        when = kept(store, note)
        by_moment = sorted(str(row.get("attr")) for row in store.as_of(when, "finding:3"))
        assert "first" in by_moment
        by_key = sorted(str(row.get("attr")) for row in own_notes.read_back(store, note))
        assert by_key == ["kind", "second"]
    finally:
        store.close()


def test_a_note_without_kept_keys_gives_back_nothing(tmp_path):
    """Intention: an old note's input is unknown, and read_back says so by giving back nothing - never a guess."""
    store = a_store(tmp_path)
    try:
        assert own_notes.read_back(store, "note:never") == []
    finally:
        store.close()


def test_a_claim_said_again_at_another_grade_does_not_change_an_old_notes_input(tmp_path):
    """Intention: Codex 756's case (BUILD_LOG 2560). The summary is written CHECKED, the note is written, the summary
    is ended and the SAME claim is said again NOT_KNOWN: same key, newer row. read_back must give the row the note
    read - grade CHECKED, its own valid_from - not the newer one. Fails on the old code (it gave the newest row)."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:4", "has", attr="kind", value="finding")
        with store.as_source(grounding.CHECKED):
            first = store.assert_fact("finding:4", "has", attr="summary", value="same words")
        read = [row for row in store.current(subject="finding:4") if row.get("attr") == "summary"][0]
        note = own_notes.write_first(store, "finding:4")
        time.sleep(0.01)
        store.invalidate(first, "ended for the test")
        time.sleep(0.01)
        with store.as_source(grounding.NOT_KNOWN):
            store.assert_fact("finding:4", "has", attr="summary", value="same words")
        newer = store.stood(read["key"])
        assert str(newer["valid_from"]) != str(read["valid_from"])
        back = [row for row in own_notes.read_back(store, note) if row.get("attr") == "summary"]
        assert len(back) == 1
        assert str(back[0]["valid_from"]) == str(read["valid_from"])
        assert grounding.of(back[0]) == grounding.CHECKED
    finally:
        store.close()


def test_a_line_kept_before_2560_is_still_read_by_its_key(tmp_path):
    """Intention: a note written under 2559 kept keys with no moment; read_back still gives the newest row by key."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("finding:5", "has", attr="kind", value="finding")
        store.assert_fact("finding:5", "has", attr="summary", value="words")
        row = [r for r in store.current(subject="finding:5") if r.get("attr") == "summary"][0]
        store.assert_fact("note:old", "has", attr=own_notes.READ_FACTS, value=str(row["key"]))
        back = own_notes.read_back(store, "note:old")
        assert [str(r.get("value")) for r in back] == ["words"]
    finally:
        store.close()
