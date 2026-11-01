# WARP2/projects/game_builder/games/maze.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/games/maze.py
#  Used by   : projects/game_builder/library.py, projects/game_player/coded_arena.py.
#  Uses      : random.
#  Description:
#    Arcade maze game: navigate through a 7x7 labyrinth to reach the goal.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them."
# ============================================================================
from __future__ import annotations

import random

# A clean 7x7 labyrinth layout
LAYOUT = [
    "#######",
    "#.....#",
    "#.###.#",
    "#...#.#",
    "###.#.#",
    "#.....#",
    "#######",
]
START_X, START_Y = 1, 1
GOAL_X, GOAL_Y = 5, 5
MAX_STEPS = 50


class Game:
    """Arcade maze game conforming strictly to the WARP2 game interface."""

    def __init__(self, seed: int = 0) -> None:
        self._rng = random.Random(seed)
        self._x = START_X
        self._y = START_Y
        self._steps = 0
        self._done = False
        self._won = False
        self._score = 0.0

    def actions(self) -> list[str]:
        return ["up", "down", "left", "right"]

    def step(self, action: str) -> None:
        if self._done:
            return

        self._steps += 1
        nx, ny = self._x, self._y
        if action == "up":
            ny -= 1
        elif action == "down":
            ny += 1
        elif action == "left":
            nx -= 1
        elif action == "right":
            nx += 1

        if 0 <= ny < len(LAYOUT) and 0 <= nx < len(LAYOUT[0]):
            if LAYOUT[ny][nx] != "#":
                self._x, self._y = nx, ny

        if self._x == GOAL_X and self._y == GOAL_Y:
            self._won = True
            self._done = True
            self._score = 10.0 - (self._steps * 0.1)
            return

        if self._steps >= MAX_STEPS:
            self._done = True

    def observe(self) -> str:
        rows = [list(line) for line in LAYOUT]
        rows[GOAL_Y][GOAL_X] = "*"
        rows[self._y][self._x] = "@"
        return "\n".join("".join(r) for r in rows)

    def done(self) -> bool:
        return self._done

    def won(self) -> bool:
        return self._won

    def score(self) -> float:
        return self._score
