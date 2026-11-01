# projects/game_builder/assets.py
"""Sprites, tiles, visual descriptions, and entity attributes."""

from dataclasses import dataclass, field

@dataclass(frozen=True)
class Sprite:
    """Visual asset for a tile or actor."""
    name: str
    ascii_char: str
    color: str = "white"
    description: str = ""
    tags: tuple[str, ...] = ()

class AssetCatalog:
    """Registry of visual game assets and tile symbols."""

    def __init__(self) -> None:
        self._assets: dict[str, Sprite] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = [
            Sprite("empty", ".", color="black", description="Open floor", tags=("walkable", "floor")),
            Sprite("wall", "#", color="gray", description="Solid stone wall", tags=("solid", "obstacle")),
            Sprite("player", "@", color="cyan", description="Player hero", tags=("actor", "player")),
            Sprite("goal", "G", color="gold", description="Level exit portal", tags=("target", "exit")),
            Sprite("hazard", "^", color="red", description="Spike hazard", tags=("dangerous", "trap")),
            Sprite("coin", "$", color="yellow", description="Golden treasure coin", tags=("collectible", "item")),
            Sprite("gem", "+", color="blue", description="Rare magical gem", tags=("collectible", "gem")),
            Sprite("enemy", "E", color="magenta", description="Patrolling enemy", tags=("actor", "enemy")),
            Sprite("box", "B", color="brown", description="Pushable crate", tags=("pushable", "block")),
            Sprite("dock", "*", color="green", description="Storage dock spot for crate", tags=("target", "spot")),
            Sprite("key", "K", color="orange", description="Brass key to unlock doors", tags=("item", "key")),
            Sprite("door", "D", color="purple", description="Locked heavy oak door", tags=("obstacle", "door")),
        ]
        for s in defaults:
            self.register(s)

    def register(self, sprite: Sprite) -> None:
        self._assets[sprite.name] = sprite

    def get(self, name: str) -> Sprite:
        return self._assets.get(name, Sprite(name, "?", color="white", description="Unknown asset"))

    def render_char(self, name: str) -> str:
        return self.get(name).ascii_char
