# WARP2/projects/game_builder/games/snake.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/games/snake.py
#  Used by   : projects.game_player.coded_arena, warp2.work.side.games.
#  Uses      : stdlib random.
#  Description:
#    Classic Snake arcade game implemented for the WARP2 game interface.
#    A snake navigates an enclosed grid eating food dots while avoiding walls
#    and self-collision.
#  User intention (Andrew, 2026-09-18):
#    "The game maker program should code up games it finds a copy of or a
#    description of and the player should learn to play them."
# ============================================================================
from __future__ import annotations

import random

WIDTH = 10
HEIGHT = 10
MAX_TICKS = 150
WIN_LENGTH = 12


class Game:
    """Classic Snake arcade game conforming to the WARP2 game interface."""

    def __init__(self, seed: int = 0) -> None:
        self.rng = random.Random(seed)
        self.width = WIDTH
        self.height = HEIGHT
        # Start in the center, facing right
        start_x, start_y = self.width // 2, self.height // 2
        self.snake: list[tuple[int, int]] = [(start_x, start_y), (start_x - 1, start_y)]
        self.direction = "right"
        self.ticks = 0
        self.is_done = False
        self.is_won = False
        self.food = self._place_food()

    def _place_food(self) -> tuple[int, int]:
        empty = [
            (x, y)
            for y in range(1, self.height - 1)
            for x in range(1, self.width - 1)
            if (x, y) not in self.snake
        ]
        if not empty:
            return (0, 0)
        return self.rng.choice(empty)

    def actions(self) -> list[str]:
        if self.done():
            return []
        return ["up", "down", "left", "right", "wait"]

    def step(self, action: str) -> None:
        if self.done():
            return
        self.ticks += 1
        opposites = {"up": "down", "down": "up", "left": "right", "right": "left"}
        if action in ("up", "down", "left", "right") and action != opposites.get(self.direction):
            self.direction = action

        head_x, head_y = self.snake[0]
        dx, dy = 0, 0
        if self.direction == "up":
            dy = -1
        elif self.direction == "down":
            dy = 1
        elif self.direction == "left":
            dx = -1
        elif self.direction == "right":
            dx = 1

        new_head = (head_x + dx, head_y + dy)

        # Wall collision
        if new_head[0] <= 0 or new_head[0] >= self.width - 1 or new_head[1] <= 0 or new_head[1] >= self.height - 1:
            self.is_done = True
            return

        # Self collision (exclude tail if it will move)
        body_to_check = self.snake[:-1] if new_head != self.food else self.snake
        if new_head in body_to_check:
            self.is_done = True
            return

        self.snake.insert(0, new_head)

        # Food eaten
        if new_head == self.food:
            if len(self.snake) >= WIN_LENGTH:
                self.is_done = True
                self.is_won = True
                return
            self.food = self._place_food()
        else:
            self.snake.pop()

        if self.ticks >= MAX_TICKS:
            self.is_done = True

    def observe(self) -> str:
        grid = [[" " for _ in range(self.width)] for _ in range(self.height)]
        # Borders
        for x in range(self.width):
            grid[0][x] = "#"
            grid[self.height - 1][x] = "#"
        for y in range(self.height):
            grid[y][0] = "#"
            grid[y][self.width - 1] = "#"

        # Food
        fx, fy = self.food
        if 0 <= fy < self.height and 0 <= fx < self.width:
            grid[fy][fx] = "*"

        # Snake body and head
        for i, (sx, sy) in enumerate(self.snake):
            if 0 <= sy < self.height and 0 <= sx < self.width:
                grid[sy][sx] = "@" if i == 0 else "o"

        return "\n".join("".join(row) for row in grid)

    def done(self) -> bool:
        return self.is_done

    def won(self) -> bool:
        return self.is_done and self.is_won

    def score(self) -> float:
        return float(len(self.snake) - 2)
