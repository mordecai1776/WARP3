# WARP3/projects/game_player/planner.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_player/planner.py
#  Used by   : projects/game_player/learner.py (Learner.episode — the move to
#              make), projects/game_player/tests/test_the_player_looks_ahead.py.
#  Uses      : stdlib copy, math, random, time.
#  Description:
#    The player looks ahead before it moves. Every coded game replays the
#    same way from the same seed and moves (the interface's own rule), so a
#    copy of the game is a true picture of what each move leads to. Each
#    move it may make is tried in copies, played on by what the player has
#    learned (its table) where it knows the screen and at random where it
#    does not; what each move led to is added up, and the move whose best
#    line went furthest is made. What the table knows is the value at the
#    end of each line, so the more it learns, the further it sees.
#    Measured 2026-11-02 (BUILD_LOG 1118): the table alone, keyed by whole
#    screens, won snake 0 times in 419,041 games — snake almost never shows
#    the same screen twice, so nothing it learned carried over. Looking
#    ahead this way won snake 10 of 10 and catch 10 of 10.
#  User intention (Andrew, 2026-11-02): "lets look at logic chat and games and
#    make sure they have proper datasets and that they are given proper
#    leaning methods and test". (2026-09-18: "the player should learn to play them.")
# ============================================================================
"""Trying each move in copies of the game before making one."""
from __future__ import annotations

import copy
import math
import random
import time


def horizon(look_ahead: float) -> int:
    """How many moves a line is played on: as far as the player's own look-ahead reaches.

    Intention: NOT A SET NUMBER. A reward n moves away counts look_ahead**n;
    1 / (1 - look_ahead) is how far that reaches on average (20 moves at 0.95).
    """
    return max(1, int(round(1.0 / max(1e-9, 1.0 - float(look_ahead)))))


def reward_of(game, before: float) -> float:
    """Intention: what one move earned — the score it added, and +1 / -1 when it ended the game won / lost."""
    gained = float(game.score()) - before
    if game.done():
        gained += 1.0 if game.won() else -1.0
    return gained


class GameCopier:
    """A true copy of a game as it stands now.

    Intention: a deep copy is the quick way; a game it cannot copy, or whose
    copy does not show the same screen, is made again from its seed and the
    moves so far — every coded game must replay the same way (interface.py).
    """

    def __init__(self, game_cls, seed: int) -> None:
        """Intention: the game's class and seed, for making it again when a copy cannot be had."""
        self.game_cls, self.seed = game_cls, seed
        self.moves: list = []
        self.deep = True

    def moved(self, move: str) -> None:
        """Intention: every real move, so the game can be made again from its seed."""
        self.moves.append(move)

    def copy(self, game):
        """Intention: a game in the same place as `game`, that can be played on without touching it."""
        if self.deep:
            try:
                twin = copy.deepcopy(game)
                if twin.observe() == game.observe():
                    return twin
            except Exception:  # noqa: BLE001 — a game that cannot be copied is made again instead
                pass
            self.deep = False
        twin = self.game_cls(seed=self.seed)
        for move in self.moves:
            twin.step(move)
        return twin


class Lookahead:
    """Chooses a move by trying each one in copies of the game."""

    def __init__(self, table, look_ahead: float, rng: random.Random, clock=time.perf_counter) -> None:
        """Intention: `table` is what the player learned — `known_best(key, actions)` and `value(key, actions)`."""
        self.table, self.look_ahead, self.rng, self.clock = table, float(look_ahead), rng, clock
        self.depth = horizon(look_ahead)

    def _play_on(self, game, key_of) -> float:
        """Intention: one line played on from here — the table's move where it knows the screen, any move where it
        does not — and what it earned, counted less the further away it is, with the table's value at its end."""
        total, weight, moves = 0.0, 1.0, 0
        while not game.done() and moves < self.depth:
            actions = game.actions()
            if not actions:
                break
            move = self.table.known_best(key_of(game.observe()), actions) or self.rng.choice(actions)
            before = float(game.score())
            game.step(move)
            total += weight * reward_of(game, before)
            weight *= self.look_ahead
            moves += 1
        if not game.done():
            actions = game.actions()
            if actions:
                total += weight * self.table.value(key_of(game.observe()), actions)
        return total

    def choose(self, game, copier: GameCopier, key_of, seconds: float = 0.0, tries: int = 0) -> str:
        """The move whose best line went furthest (its mean breaks a tie).

        Intention: THE BEST LINE, NOT THE AVERAGE. A copy is the same game, so
        a line that was found is a line that can be played; the average only
        says how easy it is to find. Each move is tried in turn until the
        seconds are spent (or `tries` lines, for a test), and every move at
        least once.
        """
        actions = game.actions()
        if len(actions) == 1:
            return actions[0]
        best = {a: -math.inf for a in actions}
        summed = {a: 0.0 for a in actions}
        count = {a: 0 for a in actions}
        ends = self.clock() + max(0.0, float(seconds))
        made = 0
        while made < len(actions) or (made < tries if tries else self.clock() < ends):
            move = actions[made % len(actions)]
            twin = copier.copy(game)
            before = float(twin.score())
            twin.step(move)
            got = reward_of(twin, before)
            if not twin.done():
                got += self.look_ahead * self._play_on(twin, key_of)
            best[move] = max(best[move], got)
            summed[move] += got
            count[move] += 1
            made += 1
        return max(actions, key=lambda a: (best[a], summed[a] / max(1, count[a]), -actions.index(a)))
