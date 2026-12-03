# WARP3/projects/game_player/observer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_player/observer.py
#  Used by   : projects/game_player/evaluator.py
#              projects/game_player/eye_observer.py
#              projects/game_player/interactive.py
#              projects/game_player/policy.py
#              projects/game_player/replay.py
#              projects/game_player/tests/test_player.py
#  Uses      : dataclasses
#              projects/game_builder/grid.py
#              projects/game_builder/generator.py
#  Description:
#    Read screen or grid states into structured feature representations.
#  User intention:
#    Read screen or grid states into structured feature representations.
#    (from: stated)
# ============================================================================
from __future__ import annotations
from dataclasses import dataclass, field
from projects.game_builder.grid import Position
from projects.game_builder.generator import GameState


@dataclass
class Observation:
    """Structured perception of the current game state."""
    player_pos: Position
    goal_pos: Position | None
    distance_to_goal: int
    nearby_hazards: list[Position]
    nearby_coins: list[Position]
    blocked_directions: dict[str, bool]  # 'UP', 'DOWN', 'LEFT', 'RIGHT'
    terminated: bool
    won: bool
    boxes: list[Position] = field(default_factory=list)
    docks: list[Position] = field(default_factory=list)
    has_key: bool = False
    key_pos: Position | None = None
    door_pos: Position | None = None
    game_type: str = "generic"


class Observer:
    """Extracts situational feature observations from a game state."""

    def observe(self, state: GameState) -> Observation:
        """Read screen or grid states into structured feature representations."""
        player = state.grid.get_actor(state.player_id)
        player_pos = player.position if player else Position(0, 0)
        has_key = player.properties.get("has_key", False) if player else False

        # Locate goal
        goal = next((a for a in state.grid.all_actors() if a.kind == "goal"), None)
        goal_pos = goal.position if goal else None
        dist_goal = player_pos.manhattan_distance(goal_pos) if goal_pos else 999

        # Collect entities
        hazards = [a.position for a in state.grid.all_actors() if a.kind == "hazard"]
        coins = [a.position for a in state.grid.all_actors() if a.kind in ("coin", "gem")]
        boxes = [a.position for a in state.grid.all_actors() if a.kind == "box"]
        docks = [a.position for a in state.grid.all_actors() if a.kind == "dock"]

        key_actor = next((a for a in state.grid.all_actors() if a.kind == "key"), None)
        key_pos = key_actor.position if key_actor else None

        door_actor = next((a for a in state.grid.all_actors() if a.kind == "door"), None)
        door_pos = door_actor.position if door_actor else None

        # Determine game archetype
        if boxes and docks:
            game_type = "sokoban"
        elif door_actor or key_actor:
            game_type = "dungeon"
        elif coins and not goal_pos:
            game_type = "collector"
        elif goal_pos and not boxes and not door_actor:
            game_type = "maze"
        else:
            game_type = "generic"

        # Check adjacent movement viability (doors unlock with key; boxes push if space behind)
        def can_step(dx: int, dy: int) -> bool:
            target = Position(player_pos.x + dx, player_pos.y + dy)
            if not state.grid.in_bounds(target):
                return False
            if state.grid.get_tile(target) == "wall":
                return False
            for a in state.grid.actors_at(target):
                if a.kind == "door" and has_key:
                    continue
                if a.kind == "box":
                    behind = target.add(dx, dy)
                    if not state.grid.is_blocked(behind):
                        continue
                if a.solid:
                    return False
            return True

        blocked = {
            "UP": not can_step(0, -1),
            "DOWN": not can_step(0, 1),
            "LEFT": not can_step(-1, 0),
            "RIGHT": not can_step(1, 0),
        }

        return Observation(
            player_pos=player_pos,
            goal_pos=goal_pos,
            distance_to_goal=dist_goal,
            nearby_hazards=hazards,
            nearby_coins=coins,
            blocked_directions=blocked,
            terminated=state.terminated,
            won=state.won,
            boxes=boxes,
            docks=docks,
            has_key=has_key,
            key_pos=key_pos,
            door_pos=door_pos,
            game_type=game_type,
        )
