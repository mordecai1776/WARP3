# projects/game_builder/grid.py
"""Spatial 2D and grid representations for maps, boards, and actor positions."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator


@dataclass(frozen=True)
class Position:
    """2D integer coordinates."""
    x: int
    y: int

    def add(self, dx: int, dy: int) -> Position:
        return Position(self.x + dx, self.y + dy)

    def manhattan_distance(self, other: Position) -> int:
        return abs(self.x - other.x) + abs(self.y - other.y)

    def neighbors(self) -> list[Position]:
        return [
            Position(self.x, self.y - 1),  # Up
            Position(self.x, self.y + 1),  # Down
            Position(self.x - 1, self.y),  # Left
            Position(self.x + 1, self.y),  # Right
        ]


@dataclass
class Actor:
    """An active or static entity located on a grid."""
    actor_id: str
    kind: str
    position: Position
    solid: bool = True
    properties: dict = field(default_factory=dict)


class Grid:
    """A bounded 2D tile map containing actors and terrain."""

    def __init__(self, width: int, height: int, default_tile: str = "empty") -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Grid dimensions must be positive integers")
        self.width = width
        self.height = height
        self.default_tile = default_tile
        self._tiles: dict[Position, str] = {}
        self._actors: dict[str, Actor] = {}

    def in_bounds(self, pos: Position) -> bool:
        return 0 <= pos.x < self.width and 0 <= pos.y < self.height

    def set_tile(self, pos: Position, tile_kind: str) -> None:
        if not self.in_bounds(pos):
            raise IndexError(f"Position {pos} outside grid bounds")
        self._tiles[pos] = tile_kind

    def get_tile(self, pos: Position) -> str:
        if not self.in_bounds(pos):
            return "wall"
        return self._tiles.get(pos, self.default_tile)

    def add_actor(self, actor: Actor) -> None:
        if not self.in_bounds(actor.position):
            raise IndexError(f"Actor position {actor.position} outside grid bounds")
        self._actors[actor.actor_id] = actor

    def remove_actor(self, actor_id: str) -> Actor | None:
        return self._actors.pop(actor_id, None)

    def get_actor(self, actor_id: str) -> Actor | None:
        return self._actors.get(actor_id)

    def actors_at(self, pos: Position) -> list[Actor]:
        return [a for a in self._actors.values() if a.position == pos]

    def is_blocked(self, pos: Position) -> bool:
        if not self.in_bounds(pos):
            return True
        if self.get_tile(pos) == "wall":
            return True
        return any(a.solid for a in self.actors_at(pos))

    def move_actor(self, actor_id: str, new_pos: Position) -> bool:
        actor = self.get_actor(actor_id)
        if not actor:
            return False
        if self.is_blocked(new_pos):
            return False
        actor.position = new_pos
        return True

    def all_actors(self) -> Iterator[Actor]:
        yield from self._actors.values()
