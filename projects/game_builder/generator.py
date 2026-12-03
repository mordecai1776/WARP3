# WARP3/projects/game_builder/generator.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/generator.py
#  Used by   : projects/game_builder/reference_game.py
#              projects/game_builder/tests/test_builder.py
#              projects/game_builder/tests/test_reference_game.py
#  Uses      : random
#              dataclasses
#              projects/game_builder/grid.py
#              projects/game_builder/rules.py
#              projects/game_builder/assets.py
#  Description:
#    Procedural and learned generator composing game levels and rules into
#    playable specifications.
#  User intention:
#    Procedural and learned generator that composes game levels and rules into
#    playable specifications. (from: stated)
# ============================================================================
"""Procedural and learned generator composing game levels and rules into playable specifications."""
from __future__ import annotations

import random
from dataclasses import dataclass
from projects.game_builder.grid import Grid, Position, Actor
from projects.game_builder.rules import RuleEngine, GameAction, RuleOutcome, STANDARD_ACTIONS
from projects.game_builder.assets import AssetCatalog

@dataclass
class GameState:
    """Full snapshot of an active game run."""
    grid: Grid
    rules: RuleEngine
    catalog: AssetCatalog
    player_id: str = "player" 
    step_count: int = 0
    total_score: float = 0.0
    terminated: bool = False
    won: bool = False

    def step(self, action: GameAction) -> RuleOutcome:
        if self.terminated:
            return RuleOutcome(success=False, terminated=True, won=self.won, message="Game already ended")
        outcome = self.rules.apply_action(self.grid, self.player_id, action)
        self.step_count += 1
        self.total_score += outcome.reward
        self.terminated = outcome.terminated
        self.won = outcome.won
        return outcome

    def render_ascii(self) -> str:
        lines = []
        for y in range(self.grid.height):
            row = []
            for x in range(self.grid.width):
                pos = Position(x, y)
                actors = self.grid.actors_at(pos)
                if actors:
                    char = self.catalog.render_char(actors[-1].kind)
                else:
                    char = self.catalog.render_char(self.grid.get_tile(pos))
                row.append(char)
            lines.append("".join(row))
        return "\n".join(lines)


class LevelGenerator:
    """Creates configurable, deterministic game levels."""

    def build_grid_level(
        self,
        width: int = 8,
        height: int = 8,
        wall_ratio: float = 0.15,
        num_coins: int = 3,
        num_hazards: int = 2,
        seed: int | None = None,
    ) -> GameState:
        rng = random.Random(seed)
        grid = Grid(width, height, default_tile="empty")
        rules = RuleEngine()

        # Place outer perimeter walls
        for x in range(width):
            grid.set_tile(Position(x, 0), "wall")
            grid.set_tile(Position(x, height - 1), "wall")
        for y in range(height):
            grid.set_tile(Position(0, y), "wall")
            grid.set_tile(Position(width - 1, y), "wall")

        # Collect interior coordinates
        interior = [
            Position(x, y)
            for x in range(1, width - 1)
            for y in range(1, height - 1)
        ]
        rng.shuffle(interior)

        # Player start at top-left interior
        player_pos = Position(1, 1)
        if player_pos in interior:
            interior.remove(player_pos)
        grid.add_actor(Actor("player", "player", player_pos, solid=True))

        # Goal at bottom-right interior
        goal_pos = Position(width - 2, height - 2)
        if goal_pos in interior:
            interior.remove(goal_pos)
        grid.add_actor(Actor("goal", "goal", goal_pos, solid=False))

        # Place obstacles
        num_walls = int(len(interior) * wall_ratio)
        for _ in range(min(num_walls, len(interior))):
            pos = interior.pop()
            grid.set_tile(pos, "wall")

        # Place coins
        for i in range(min(num_coins, len(interior))):
            pos = interior.pop()
            grid.add_actor(Actor(f"coin_{i}", "coin", pos, solid=False))

        # Place hazards
        for i in range(min(num_hazards, len(interior))):
            pos = interior.pop()
            grid.add_actor(Actor(f"hazard_{i}", "hazard", pos, solid=False))

        return GameState(grid=grid, rules=rules, catalog=AssetCatalog())

# Test the LevelGenerator
if __name__ == "__main__":
    generator = LevelGenerator()
    game_state = generator.build_grid_level()
    print(game_state.render_ascii())
