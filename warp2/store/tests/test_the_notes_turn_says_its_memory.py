# WARP3/warp2/store/tests/test_the_notes_turn_says_its_memory.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_notes_turn_says_its_memory.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/kg_notes.py (KgNotesStep, private_mb); warp2/store/store.py (a real store on a
#              temp folder).
#  Description:
#    THAT THE NOTES TURN SAYS ITS OWN MEMORY AT ITS START AND END. Codex (732) and Grok (929) asked that the
#    memory be read at the same moment as the turn's times, so a rise can be tied to this turn and not only to
#    an hourly sample. The turn's line must carry both readings.
#  User intention (Andrew, 2026-12-01): a note on each piece of data; (2026-10-16) the warp keeps working.
#    BUILD_LOG 2519.
# ============================================================================
"""That the notes turn's line carries the process's own memory before and after."""
from __future__ import annotations

from types import SimpleNamespace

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


def test_the_notes_turn_says_its_memory_before_and_after(tmp_path, monkeypatch):
    """Intention: the memory read gives 100, 120, then 140 (start, end of finding, end - BUILD_LOG 2521 added the
    middle reading) - the turn's line carries the first and last as before and after."""
    readings = iter([100, 120, 140])
    monkeypatch.setattr(kg_notes, "private_mb", lambda: next(readings), raising=False)
    store = Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("need:0", "has", attr="kind", value="need")
        shared = SimpleNamespace(root=".", state=".", loop=SimpleNamespace(store=store), tell=lambda line: None)
        said = QuickNotes(shared).body()
        assert said["private_mb_before"] == 100
        assert said["private_mb_after"] == 140
    finally:
        store.close()


def test_a_memory_that_cannot_be_read_says_none(monkeypatch):
    """Intention: when the memory cannot be read the reading is None, never a made-up number."""
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "_own_private", lambda: None)
    assert kg_notes.private_mb() is None
