# WARP2/projects/game_player/tests/test_the_player_looks_ahead.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/tests/test_the_player_looks_ahead.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/game_player/planner.py (Lookahead, GameCopier, horizon),
#              projects/game_player/learner.py (Learner), projects/game_player/
#              coded_arena.py (read as text), projects/game_builder/games/
#              {snake,catch,maze}.py (the coded games).
#  Description:
#    The player looks ahead before each move (BUILD_LOG 1118): it wins snake,
#    which the table alone never won in 419,041 games; catch and maze too;
#    the look-ahead reaches as far as the player's own look-ahead; a game
#    that cannot be deep-copied is made again from its seed and moves; the
#    table still learns from every real move; one game fits the turn; and
#    the arena plays this way.
#  User intention (Andrew, 2026-11-02): "make sure they have proper datasets
#    and that they are given proper leaning methods and test".
# ============================================================================
"""Tests that the game player looks ahead in copies of the game, and wins."""
from __future__ import annotations

import importlib.util
import random
from pathlib import Path

from projects.game_player.learner import LOOK_AHEAD, Learner, frame_key
from projects.game_player.planner import GameCopier, Lookahead, horizon

GAMES = Path(__file__).resolve().parents[2] / "game_builder" / "games"


def _game(slug):
    """Intention: a coded game's class, loaded from its file as the library loads it."""
    spec = importlib.util.spec_from_file_location(f"test_coded_{slug}", GAMES / f"{slug}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Game


def test_the_player_wins_snake_by_looking_ahead(tmp_path):
    """Intention: three snake games from fresh, every one won; the table alone won none in 419,041."""
    learner = Learner(tmp_path, "snake")
    won = [learner.episode(_game("snake"), seed=s, plan_tries=60)["won"] for s in (100, 101, 102)]
    assert won == [True, True, True]
    assert learner.says()["states"] > 0, "the table learned from the real moves"


def test_catch_and_maze_are_won_too(tmp_path):
    """Intention: the other coded games, from fresh tables."""
    for slug in ("catch", "maze"):
        learner = Learner(tmp_path, slug)
        won = [learner.episode(_game(slug), seed=s, plan_tries=60)["won"] for s in (100, 101, 102)]
        assert sum(won) >= 2, slug


def test_the_lines_reach_as_far_as_the_look_ahead():
    """Intention: 1 / (1 - look_ahead) moves — 20 at 0.95."""
    assert horizon(0.95) == 20 and horizon(LOOK_AHEAD) == round(1 / (1 - LOOK_AHEAD))


class _Uncopyable:
    """Intention: a tiny game that refuses to be deep-copied — counting to 3 with "up" wins."""

    def __init__(self, seed=0):
        self.n, self.over = 0, False

    def __deepcopy__(self, memo):
        raise TypeError("no copies")

    def actions(self):
        return [] if self.over else ["down", "up"]

    def step(self, move):
        self.n += 1 if move == "up" else -1
        self.over = abs(self.n) >= 3

    def observe(self):
        return str(self.n)

    def done(self):
        return self.over

    def won(self):
        return self.over and self.n > 0

    def score(self):
        return float(self.n)


def test_a_game_that_cannot_be_copied_is_made_again_from_its_moves():
    """Intention: the copy is the same game, made from the seed and the moves so far, and the right move is found."""
    copier = GameCopier(_Uncopyable, 0)
    game = _Uncopyable()
    for move in ("up", "up"):
        game.step(move)
        copier.moved(move)
    twin = copier.copy(game)
    assert twin is not game and twin.observe() == "2" and copier.deep is False

    class _Blank:
        def known_best(self, key, actions):
            return None

        def value(self, key, actions):
            return 0.0

    assert Lookahead(_Blank(), 0.95, random.Random(0)).choose(game, copier, frame_key, tries=4) == "up"


def test_one_game_fits_the_turn(tmp_path):
    """Intention: the turn's seconds over the game's length — the longest finished, or the cap before any."""
    learner = Learner(tmp_path, "g")
    assert learner.move_seconds(10.0) == 10.0 / learner.cap()
    learner.data["longest"] = 50
    assert learner.move_seconds(10.0) == 0.2


def test_the_arena_plays_by_looking_ahead():
    """Intention: the arena gives each game its seconds per move."""
    text = (Path(__file__).resolve().parents[1] / "coded_arena.py").read_text(encoding="utf-8")
    assert "per_move = learner.move_seconds(seconds)" in text and "plan_seconds=per_move" in text
