# WARP2/projects/game_builder/games/catch.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/games/catch.py
#  Used by   : projects/game_builder/library.py, projects/game_player/coded_arena.py.
#  Uses      : random.
#  Description:
#    Arcade catch game: move paddle left or right to catch falling items.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them."
# ============================================================================
from __future__ import annotations

import random

WIDTH = 8
HEIGHT = 8
TARGET_SCORE = 5
MAX_STEPS = 120


class Game:
    """Arcade catch game conforming strictly to the WARP2 game interface."""

    def __init__(self, seed: int = 0) -> None:
        self._rng = random.Random(seed)
        self._paddle_x = WIDTH // 2
        self._ball_x = self._rng.randint(0, WIDTH - 1)
        self._ball_y = 0
        self._score = 0.0
        self._steps = 0
        self._done = False
        self._won = False

    def actions(self) -> list[str]:
        return ["left", "right", "wait"]

    def step(self, action: str) -> None:
        if self._done:
            return

        self._steps += 1
        if action == "left" and self._paddle_x > 0:
            self._paddle_x -= 1
        elif action == "right" and self._paddle_x < WIDTH - 1:
            self._paddle_x += 1

        self._ball_y += 1
        if self._ball_y >= HEIGHT - 1:
            # Reached paddle row
            if self._paddle_x == self._ball_x:
                self._score += 1.0
                if self._score >= TARGET_SCORE:
                    self._won = True
                    self._done = True
                    return
                # Spawn new ball
                self._ball_x = self._rng.randint(0, WIDTH - 1)
                self._ball_y = 0
            else:
                # Missed
                self._done = True
                return

        if self._steps >= MAX_STEPS:
            self._done = True

    def observe(self) -> str:
        grid = [["." for _ in range(WIDTH)] for _ in range(HEIGHT)]
        if 0 <= self._ball_y < HEIGHT and 0 <= self._ball_x < WIDTH:
            grid[self._ball_y][self._ball_x] = "o"
        grid[HEIGHT - 1][self._paddle_x] = "="
        return "\n".join("".join(row) for row in grid)

    def done(self) -> bool:
        return self._done

    def won(self) -> bool:
        return self._won

    def score(self) -> float:
        return self._score
