# WARP3/warp2/work/side/tests/test_coded_games_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_coded_games_turn.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/games.py, projects/game_builder/*,
#              projects/game_player/coded_arena.py (as a child process).
#  Description:
#    The game turn puts every found game into the work to be coded, then has
#    the player take its turn in a child process, and records what it cost.
#    BUILD_LOG 1466: it also reads, measures and chooses games, and writes
#    nothing in the tree.
#  User intention (Andrew, 2026-09-18):
#    "we need to make it actually able to code games." "It should also train
#    on what resources said game takes."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.work.side.games import GamesStep

ROOT = Path(__file__).resolve().parents[4]


class _Projects:
    """Intention: records the areas the turn commissions."""

    def __init__(self):
        self.added = []
        self.store = self

    def current(self, subject=None, attr=None):
        return [{"value": "x"}] if any(a[2] == subject for a in self.added) else []

    def add_area(self, project, area, intention, artifact=""):
        self.added.append((project, area, artifact))
        return {"area": area, "artifact": artifact}


class _Stop:
    def raised(self):
        return False


class _Ingestor:
    def __init__(self):
        self.games = []

    def ingest_game(self, **said):
        self.games.append(said)


class _Shared:
    def __init__(self, state):
        self.root, self.state = ROOT, state
        self.loop = type("L", (), {})()
        self.loop.projects = _Projects()
        self.loop.pathway = type("P", (), {"stop": _Stop()})()
        self.ingestor, self.told = _Ingestor(), []

    def tell(self, said, **fields):
        self.told.append(said)


class _Step(GamesStep):
    """Intention (BUILD_LOG 1466): found copies go to the test's own folder - a test writes nothing in the tree
    (found 2026-11-08: this test's look for a copy left two "not found" notes in projects/game_builder/found/)."""

    found_here = None

    def found_folder(self):
        return self.found_here


def test_found_games_go_into_the_work_and_the_turn_runs_apart(tmp_path, monkeypatch):
    """Intention: every known game is commissioned once; the turn answers from its own process; one game is measured."""
    import warp2.work.side.games as games
    monkeypatch.setattr(games, "TURN_SECONDS", 1)
    shared = _Shared(tmp_path / "state")
    _Step.found_here = tmp_path / "found"
    said = _Step(shared).body()
    assert said["commissioned"] and all(p.startswith("projects/game_builder/games/") for p in said["commissioned"])
    assert _Step(shared).body()["commissioned"] == []
    assert said["status"] in ("played", "no coded game can be played yet")
    assert said["fetched"]["looked"] and (tmp_path / "found" / "sources").is_dir()
    assert said["measured"].get("measure") is not None, said["measured"]
    assert said["new_games"]["said"] == "no model to ask" and said["variant"]["said"] == "no model to ask"


def test_a_played_turn_is_recorded_with_what_the_game_costs(tmp_path):
    """Intention: the training block carries the resources the game took."""
    shared = _Shared(tmp_path / "state")
    GamesStep(shared)._record({"game": "snake", "won": 3, "episodes": 4, "last_frame": "@..",
                               "learned": {"win_rate": 0.7, "episodes": 40,
                                           "resources": {"seconds_per_step": 0.001, "peak_kb": 12.0}}})
    block = shared.ingestor.games[0]
    assert block["resources"] == {"seconds_per_step": 0.001, "peak_kb": 12.0}
    assert block["won"] is True and "won 3 of 4" in shared.told[0]
