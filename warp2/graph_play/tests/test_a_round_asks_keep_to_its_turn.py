# WARP3/warp2/graph_play/tests/test_a_round_asks_keep_to_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/graph_play/tests/test_a_round_asks_keep_to_its_turn.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/graph_play/play.py (GraphRound), warp2/models/turn_wait.py
#              (TurnWait), projects/behemoth_eye/eye/turn_clock.py (turn); pytest.
#  Description:
#    BUILD_LOG 2446: every ask a graph-play round makes keeps to the turn the
#    round runs in. On 2026-11-30 one round held the runner from 08:16 UTC
#    past 10:55, each granite ask allowed 6432 s; nothing tied the asks to the
#    round's turn. Outside a round nothing changes.
#  User intention (Andrew, 2026-10-28): "Evolve on graph ... try to add that
#    in too" (asked: all of it); "just get it all in there". BUILD_LOG 894.
# ============================================================================
"""A graph-play round's asks wait no longer than what is left of its turn."""
from projects.behemoth_eye.eye.turn_clock import turn
from warp2.graph_play.play import GraphRound
from warp2.graph_play.shapes import Shape
from warp2.graph_play.tests.test_graph_play import _Fleet, _graph
from warp2.models.turn_wait import TurnWait

LEARNED = 6432.0


class _WaitFleet(_Fleet):
    """Intention: the test fleet, noting the wait a house ask would be given at each ask."""

    def __init__(self, question):
        super().__init__(question)
        self.waits = []

    def ask(self, model, prompt):
        self.waits.append(TurnWait(LEARNED))
        return super().ask(model, prompt)


def _round(tmp_path, monkeypatch, fleet):
    """Intention: a round on the small test graph with one fixed shape."""
    play = GraphRound(tmp_path / "state", _graph(tmp_path), fleet, None, seed=1)
    monkeypatch.setattr(play, "kind", lambda: "chain 1")
    monkeypatch.setattr(play.shapes, "sample", lambda kind: Shape("chain 1", ["module:eye"], [("contains", "out")],
                                                                  [], ["file:eye_head", "file:eye_lens", "file:eye_loops"]))
    return play


def test_inside_a_turn_every_ask_waits_no_longer_than_the_turn(tmp_path, monkeypatch):
    """Intention: in a 60 s turn, each of the six asks is given at most 60 s, set by the turn."""
    fleet = _WaitFleet("Which files does eye contain?")
    play = _round(tmp_path, monkeypatch, fleet)
    with turn(60.0):
        got = play.turn()
    assert got["did"] == "played" and len(fleet.waits) == 6
    assert all(w.by_turn and w.seconds <= 60.0 for w in fleet.waits)


def test_outside_a_round_an_ask_keeps_its_learned_wait(tmp_path, monkeypatch):
    """Intention: the keeping ends with the round - an ask after it, in the same turn, waits its learned patience."""
    fleet = _WaitFleet("Which files does eye contain?")
    play = _round(tmp_path, monkeypatch, fleet)
    with turn(60.0):
        play.turn()
        after = TurnWait(LEARNED)
    assert not after.by_turn and after.seconds == LEARNED
