# WARP3/warp2/store/tests/test_the_notes_turn_reads_memory_at_its_finding.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_notes_turn_reads_memory_at_its_finding.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/kg_notes.py (KgNotesStep, memory_now, commit_free_mb); warp2/store/store.py (a real
#              store on a temp folder); warp2/store/notes.py (without_a_note, watched to mark the finding).
#  Description:
#    THAT THE NOTES TURN READS ITS MEMORY AT BOTH ENDS OF ITS FINDING. Codex (733) and Grok (930) asked for the
#    process's own memory and the machine's free commit read with their moment, right before and right after the
#    whole-store read, so its memory can be told from the model calls' without the nearest hourly census.
#  User intention (Andrew, 2026-12-01): a note on each piece of data; (2026-10-16) the warp keeps working.
#    BUILD_LOG 2521.
# ============================================================================
"""That the notes turn's line carries timestamped memory readings at the start, after finding, and at the end."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.store import notes
from warp2.store.store import Store
from warp2.work.side import kg_notes
from warp2.work.side.kg_notes import KgNotesStep

FOUR = ("SAYS: what is in there\nPROVES: this much\nDOES NOT PROVE: any more than that\n"
        "INFERS: the next thing is worth a look")


class QuickNotes(KgNotesStep):
    """Intention: the notes step with a stand-in model that answers at once, and room for all."""

    def asker(self):
        """Intention: a model that answers at once."""
        return lambda prompt: FOUR

    def _most(self) -> int:
        """Intention: room for every source."""
        return 1000


def test_the_memory_is_read_on_both_sides_of_the_finding(tmp_path, monkeypatch):
    """Intention: the reading taken before the whole-store read is 'start', the one after it 'after_finding', the
    last 'end'; each has its moment, the process's memory and the free commit."""
    phase = {"now": "before"}
    readings = iter([100, 130, 160])
    monkeypatch.setattr(kg_notes, "private_mb", lambda: next(readings))
    monkeypatch.setattr(kg_notes, "commit_free_mb", lambda: {"before": 9000, "after": 8000}[phase["now"]])
    real = notes.without_a_note

    def finding(store, sources):
        """Intention: the real finding, which marks that the turn is past it."""
        found = real(store, sources)
        phase["now"] = "after"
        return found

    monkeypatch.setattr(notes, "without_a_note", finding)
    store = Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("need:0", "has", attr="kind", value="need")
        shared = SimpleNamespace(root=".", state=".", loop=SimpleNamespace(store=store), tell=lambda line: None)
        memory = QuickNotes(shared).body()["memory"]
        assert [memory[k]["private_mb"] for k in ("start", "after_finding", "end")] == [100, 130, 160]
        assert memory["start"]["commit_free_mb"] == 9000
        assert memory["after_finding"]["commit_free_mb"] == 8000
        assert all(memory[k]["at"] for k in ("start", "after_finding", "end"))
        assert memory["start"]["at"] <= memory["after_finding"]["at"] <= memory["end"]["at"]
    finally:
        store.close()


def test_a_commit_that_cannot_be_read_says_none(monkeypatch):
    """Intention: where the machine cannot say its free commit, the reading is None, never a made-up number."""
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    assert kg_notes.commit_free_mb() is None
    assert kg_notes.memory_now()["commit_free_mb"] is None
