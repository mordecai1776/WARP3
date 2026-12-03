# WARP3/projects/game_builder/rules.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/rules.py
#  Used by   : projects/game_builder/generator.py
#              projects/game_builder/reference_game.py
#              projects/game_builder/tests/test_builder.py
#              projects/game_builder/tests/test_reference_game.py
#  Uses      : dataclasses
#              typing
#              projects/game_builder/grid.py
#  Description:
#    Define valid game states, actions, transitions, and win/loss conditions.
#  User intention:
#    Define valid game states, actions, transitions, and win/loss conditions.
#    (from: stated)
# ============================================================================
from dataclasses import dataclass
from typing import Callable

from projects.game_builder.grid import Grid, Position

@dataclass(frozen=True)
class GameAction:
    """A player or agent move."""
    name: str  # e.g., 'UP', 'DOWN', 'LEFT', 'RIGHT', 'WAIT', 'INTERACT'
    dx: int = 0
    dy: int = 0

UP = GameAction("UP", 0, -1)
DOWN = GameAction("DOWN", 0, 1)
LEFT = GameAction("LEFT", -1, 0)
RIGHT = GameAction("RIGHT", 1, 0)
WAIT = GameAction("WAIT", 0, 0)

STANDARD_ACTIONS = (UP, DOWN, LEFT, RIGHT, WAIT)

@dataclass
class RuleOutcome:
    """Result of an action applied to the game state."""
    success: bool
    reward: float = 0.0
    terminated: bool = False
    won: bool = False
    message: str = ""

class RuleEngine:
    """Manages game rules, actor movements, collisions, and state resolution."""

    def __init__(self) -> None:
        self._on_step_rules: list[Callable[[Grid, str, GameAction], RuleOutcome | None]] = []

    def add_rule(self, rule_fn: Callable[[Grid, str, GameAction], RuleOutcome | None]) -> None:
        self._on_step_rules.append(rule_fn)

    def apply_action(self, grid: Grid, actor_id: str, action: GameAction) -> RuleOutcome:
        actor = grid.get_actor(actor_id)
        if not actor:
            return RuleOutcome(success=False, message="Actor not found")

        # Check custom rules first
        for rule in self._on_step_rules:
            res = rule(grid, actor_id, action)
            if res is not None:
                return res

        # Default movement rule
        if action.dx != 0 or action.dy != 0:
            target_pos = actor.position.add(action.dx, action.dy)
            if not grid.in_bounds(target_pos):
                return RuleOutcome(success=False, reward=-0.1, message="Bumped into boundary")

            if grid.get_tile(target_pos) == "wall":
                return RuleOutcome(success=False, reward=-0.1, message="Bumped into wall")

            occupants = grid.actors_at(target_pos)

            # Check pushable boxes (Sokoban mechanics)
            box = next((o for o in occupants if o.kind == "box"), None)
            if box:
                box_target = target_pos.add(action.dx, action.dy)
                if grid.is_blocked(box_target):
                    return RuleOutcome(success=False, reward=-0.1, message="Box is blocked")
                # Move box then player
                grid.move_actor(box.actor_id, box_target)
                grid.move_actor(actor_id, target_pos)

                # Check if all boxes are placed on target docks
                boxes = [a for a in grid.all_actors() if a.kind == "box"]
                docks = [a for a in grid.all_actors() if a.kind == "dock"]
                dock_positions = {d.position for d in docks}
                if boxes and docks and all(b.position in dock_positions for b in boxes):
                    return RuleOutcome(success=True, reward=10.0, terminated=True, won=True, message="All boxes docked! Puzzle solved")
                return RuleOutcome(success=True, reward=0.5, message="Pushed box")

            # Check locked doors (Dungeon mechanics)
            door = next((o for o in occupants if o.kind == "door"), None)
            if door:
                has_key = actor.properties.get("has_key", False)
                if not has_key:
                    return RuleOutcome(success=False, reward=-0.2, message="Door is locked; need key")
                grid.remove_actor(door.actor_id)
                grid.move_actor(actor_id, target_pos)
                return RuleOutcome(success=True, reward=2.0, message="Unlocked door with key")

            # Check keys
            key = next((o for o in occupants if o.kind == "key"), None)
            if key:
                actor.properties["has_key"] = True
                grid.remove_actor(key.actor_id)
                grid.move_actor(actor_id, target_pos)
                return RuleOutcome(success=True, reward=3.0, message="Picked up key")

            for other in occupants:
                if other.kind == "hazard":
                    grid.move_actor(actor_id, target_pos)
                    return RuleOutcome(success=True, reward=-10.0, terminated=True, won=False, message="Hit hazard")
                if other.kind == "goal":
                    grid.move_actor(actor_id, target_pos)
                    return RuleOutcome(success=True, reward=10.0, terminated=True, won=True, message="Reached goal")
                if other.kind in ("coin", "gem"):
                    grid.remove_actor(other.actor_id)
                    grid.move_actor(actor_id, target_pos)
                    remaining = [a for a in grid.all_actors() if a.kind in ("coin", "gem")]
                    has_goal = any(a.kind == "goal" for a in grid.all_actors())
                    if not remaining and not has_goal:
                        return RuleOutcome(success=True, reward=10.0, terminated=True, won=True, message="All collectibles gathered!")
                    return RuleOutcome(success=True, reward=1.0, message=f"Collected {other.kind}")
                if other.solid and other.kind not in ("dock",):
                    return RuleOutcome(success=False, reward=-0.1, message=f"Blocked by {other.kind}")

            grid.move_actor(actor_id, target_pos)
            return RuleOutcome(success=True, reward=-0.01, message="Moved")

        return RuleOutcome(success=True, reward=-0.01, message="Waited")
