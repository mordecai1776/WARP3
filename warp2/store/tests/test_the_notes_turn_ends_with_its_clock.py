# WARP3/warp2/store/tests/test_the_notes_turn_ends_with_its_clock.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_notes_turn_ends_with_its_clock.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/kg_notes.py (KgNotesStep); projects/behemoth_eye/eye/turn_clock.py (turn);
#              warp2/store/store.py (a real store on a temp folder).
#  Description:
#    THAT THE NOTES TURN STOPS WHEN ITS TURN ENDS. Measured 2026-12-02: its first turn ever was still asking a
#    model, source after source, 63 minutes in against the 900 s it was given, and the runner did nothing else.
#    The room says how many a turn may take; the clock says how long it may run. What is left waits for the next
#    turn, and the turn says it stopped for time.
#  User intention (Andrew, 2026-12-01): a note on each piece of data; (2026-10-16) the warp keeps working.
#    BUILD_LOG 2516.
# ============================================================================
"""That the notes turn ends with its clock and leaves the rest for the next turn."""
from __future__ import annotations

import time
from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.store.store import Store
from warp2.work.side.kg_notes import KgNotesStep

FOUR = ("SAYS: what is in there\nPROVES: this much\nDOES NOT PROVE: any more than that\n"
        "INFERS: the next thing is worth a look")


class SlowNotes(KgNotesStep):
    """Intention: the notes step with a stand-in model that takes a little time per source, and room for all."""

    def __init__(self, shared, seconds_each) -> None:
        """Intention: how long the stand-in model takes for each source."""
        super().__init__(shared)
        self.seconds_each, self.calls = seconds_each, 0

    def asker(self):
        """Intention: a model that takes its time and counts how often it was asked."""
        def ask(prompt):
            self.calls += 1
            time.sleep(self.seconds_each)
            return FOUR
        return ask

    def _most(self) -> int:
        """Intention: room for every source, so only the clock can stop the turn."""
        return 1000


def test_the_notes_turn_stops_when_its_turn_ends(tmp_path):
    """Intention: with 20 sources at 0.1 s each and a 0.35 s turn, a few are asked and the rest wait."""
    store = Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")
    try:
        for at in range(20):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        shared = SimpleNamespace(root=".", state=".", loop=SimpleNamespace(store=store), tell=lambda line: None)
        step = SlowNotes(shared, 0.1)
        with turn(0.35):
            said = step.body()
        assert 1 <= step.calls < 20
        assert said["asked"] == step.calls and said["stopped_for_time"] is True
        assert said["without_a_note"] == 20 - step.calls
        # Intention: the next turn takes up what is left, not the same sources again.
        again = SlowNotes(shared, 0.0)
        said = again.body()
        assert said["asked"] == 20 - step.calls and said["stopped_for_time"] is False
    finally:
        store.close()
