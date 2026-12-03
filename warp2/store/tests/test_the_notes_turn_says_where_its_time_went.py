# WARP3/warp2/store/tests/test_the_notes_turn_says_where_its_time_went.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_notes_turn_says_where_its_time_went.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/kg_notes.py (KgNotesStep); warp2/store/bottom.py (sources, slowed here);
#              warp2/store/store.py (a real store on a temp folder).
#  Description:
#    THAT THE NOTES TURN SAYS WHERE ITS TIME WENT. The 12-02 stall's one stack dump was inside the whole-store
#    read that finds the sources with no note, before any model call. Codex (731) and Grok (928) asked that the
#    next turn keep that time apart from the time spent asking the model. Here the finding is made slow and the
#    model quick, and the turn's line must show the time on the finding, not on the asking.
#  User intention (Andrew, 2026-12-01): a note on each piece of data; (2026-10-16) the warp keeps working.
#    BUILD_LOG 2518.
# ============================================================================
"""That the notes turn keeps its finding, asking and counting times apart."""
from __future__ import annotations

import time
from types import SimpleNamespace

from warp2.store import bottom
from warp2.store.store import Store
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


def test_the_notes_turn_keeps_the_finding_time_apart(tmp_path, monkeypatch):
    """Intention: a 0.3 s finding and an instant model - the turn's line puts the 0.3 s on the finding."""
    real = bottom.sources

    def slow_sources(store):
        time.sleep(0.3)
        return real(store)

    monkeypatch.setattr(bottom, "sources", slow_sources)
    store = Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")
    try:
        for at in range(3):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        shared = SimpleNamespace(root=".", state=".", loop=SimpleNamespace(store=store), tell=lambda line: None)
        said = QuickNotes(shared).body()
        assert said["asked"] == 3
        assert said["seconds_finding"] >= 0.3
        assert said["seconds_asking"] < said["seconds_finding"]
        assert said["seconds_counting"] >= 0.0
    finally:
        store.close()
