# projects/game_player/eye_observer.py
"""EyeVisualObserver: Perceives game state visually from rendered screen frames."""
from __future__ import annotations

from dataclasses import dataclass
from projects.game_builder.grid import Position
from projects.game_builder.generator import GameState
from projects.game_player.observer import Observation


class EyeVisualObserver:
    """The Eye's visual cortex for observing game screens.

    Instead of accessing raw internal game variables directly, the Eye reads
    the rendered visual screen frame, recognizes entity characters and positions,
    and extracts situational understanding.
    """

    def __init__(self, character_mapping: dict[str, str] | None = None) -> None:
        self.character_mapping = character_mapping or {
            "@": "player",
            "G": "goal",
            "^": "hazard",
            "$": "coin",
            "+": "gem",
            "B": "box",
            "*": "dock",
            "K": "key",
            "D": "door",
            "#": "wall",
        }

    def observe_frame(
        self,
        frame_text: str,
        terminated: bool = False,
        won: bool = False,
        has_key: bool = False,
    ) -> Observation:
        """Parse a rendered visual screen frame into an Observation."""
        lines = [line for line in frame_text.splitlines() if line.strip()]
        height = len(lines)
        width = max((len(line) for line in lines), default=0)

        player_pos = Position(0, 0)
        goal_pos: Position | None = None
        hazards: list[Position] = []
        coins: list[Position] = []
        boxes: list[Position] = []
        docks: list[Position] = []
        key_pos: Position | None = None
        door_pos: Position | None = None
        walls: set[Position] = set()

        for y, line in enumerate(lines):
            for x, ch in enumerate(line):
                pos = Position(x, y)
                if ch == "@":
                    player_pos = pos
                elif ch == "G":
                    goal_pos = pos
                elif ch == "^":
                    hazards.append(pos)
                elif ch in ("$", "+"):
                    coins.append(pos)
                elif ch == "B":
                    boxes.append(pos)
                elif ch == "*":
                    docks.append(pos)
                elif ch == "K":
                    key_pos = pos
                elif ch == "D":
                    door_pos = pos
                elif ch == "#":
                    walls.add(pos)

        dist_goal = player_pos.manhattan_distance(goal_pos) if goal_pos else 999

        # Identify blocked directions around the player from what the Eye sees
        blocked = {}
        for action_name, (dx, dy) in [("UP", (0, -1)), ("DOWN", (0, 1)), ("LEFT", (-1, 0)), ("RIGHT", (1, 0))]:
            check_pos = Position(player_pos.x + dx, player_pos.y + dy)
            is_blocked = (
                check_pos.x < 0
                or check_pos.x >= width
                or check_pos.y < 0
                or check_pos.y >= height
                or check_pos in walls
                or (check_pos == door_pos and not has_key)
            )
            blocked[action_name] = is_blocked

        # Determine game archetype from visual entities
        if boxes and docks:
            game_type = "sokoban"
        elif door_pos or key_pos:
            game_type = "dungeon"
        elif hazards and not coins and goal_pos:
            game_type = "dodger"
        elif coins:
            game_type = "collector"
        else:
            game_type = "generic"

        return Observation(
            player_pos=player_pos,
            goal_pos=goal_pos,
            distance_to_goal=dist_goal,
            nearby_hazards=hazards,
            nearby_coins=coins,
            blocked_directions=blocked,
            terminated=terminated,
            won=won,
            boxes=boxes,
            docks=docks,
            has_key=has_key,
            key_pos=key_pos,
            door_pos=door_pos,
            game_type=game_type,
        )

    def observe(self, state: GameState) -> Observation:
        """The Eye visually observes the game state by looking at its rendered visual frame."""
        frame = state.render_ascii()
        player = state.grid.get_actor(state.player_id)
        has_key = player.properties.get("has_key", False) if player else False
        return self.observe_frame(
            frame,
            terminated=state.terminated,
            won=state.won,
            has_key=has_key,
        )
