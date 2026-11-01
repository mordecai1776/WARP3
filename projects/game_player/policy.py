# WARP2/projects/game_player/policy.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/policy.py
#  Used by   : projects/game_player/evaluator.py
#              projects/game_player/interactive.py
#              projects/game_player/tests/test_player.py
#  Uses      : random
#              dataclasses
#              typing
#              projects/game_builder/grid.py
#              projects/game_builder/rules.py
#              projects/game_player/observer.py
#  Description:
#    Situational firing and action-value selection to choose the next move.
#  User intention:
#    Situational firing and action-value selection to choose the next move.
#    (from: stated)
# ============================================================================
"""Situational firing and action-value selection to choose the next move."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, List, Optional
from projects.game_builder.grid import Position
from projects.game_builder.rules import GameAction, UP, DOWN, LEFT, RIGHT, WAIT
from projects.game_player.observer import Observation


@dataclass
class FiringRule:
    """A situational rule that activates when conditions match, recommending an action."""
    name: str
    condition: Callable[[Observation], bool]
    recommended_action: GameAction
    weight: float = 1.0


class PlayPolicy:
    """Selects actions using situational firing rules, objective tracking, and goal orientation."""

    def __init__(self, exploration_rate: float = 0.05, seed: int | None = None) -> None:
        self.exploration_rate = exploration_rate
        self.rng = random.Random(seed)
        self.rules: List[FiringRule] = []
        self._init_default_rules()

    def _init_default_rules(self) -> None:
        # Rule: Adjacent goal finish
        def goal_adjacent(obs: Observation) -> bool:
            return obs.goal_pos is not None and obs.distance_to_goal == 1

        self.rules.append(
            FiringRule(
                name="adjacent_goal_finish",
                condition=goal_adjacent,
                recommended_action=RIGHT,  # dynamically computed in select_action
                weight=10.0,
            )
        )

    def add_rule(self, rule: FiringRule) -> None:
        self.rules.append(rule)

    def get_active_target(self, obs: Observation) -> Position | None:
        """Determine current priority objective based on game type and state."""
        px, py = obs.player_pos.x, obs.player_pos.y

        # Dungeon: need key first
        if obs.game_type == "dungeon":
            if not obs.has_key and obs.key_pos:
                return obs.key_pos
            if obs.door_pos:
                return obs.door_pos
            return obs.goal_pos

        # Collector: nearest coin
        if obs.game_type == "collector" and obs.nearby_coins:
            return min(obs.nearby_coins, key=lambda c: obs.player_pos.manhattan_distance(c))

        # Sokoban: navigate behind box relative to dock to push forward
        if obs.game_type == "sokoban" and obs.boxes and obs.docks:
            docks_set = set(obs.docks)
            undocked = [b for b in obs.boxes if b not in docks_set]
            if undocked:
                target_box = undocked[0]
                target_dock = min(obs.docks, key=lambda d: target_box.manhattan_distance(d))
                pdx = 1 if target_dock.x > target_box.x else (-1 if target_dock.x < target_box.x else 0)
                pdy = 1 if target_dock.y > target_box.y else (-1 if target_dock.y < target_box.y else 0)
                push_stand_pos = Position(target_box.x - pdx, target_box.y - pdy)
                if obs.player_pos == push_stand_pos:
                    return target_box
                return push_stand_pos

        # Default: goal
        return obs.goal_pos

    def select_action(self, obs: Observation) -> GameAction:
        if obs.terminated:
            return WAIT

        actions = [UP, DOWN, LEFT, RIGHT]
        # Avoid moving into known blocked directions
        valid_actions = [a for a in actions if not obs.blocked_directions.get(a.name, False)]
        if not valid_actions:
            return WAIT

        # Exploration move
        if self.rng.random() < self.exploration_rate:
            return self.rng.choice(valid_actions)

        target = self.get_active_target(obs)
        if not target:
            return valid_actions[0]

        px, py = obs.player_pos.x, obs.player_pos.y
        hazard_set = set(obs.nearby_hazards)

        # Score actions: minimize distance to target while avoiding hazards
        best_action = valid_actions[0]
        best_score = -99999.0

        for a in valid_actions:
            nx, ny = px + a.dx, py + a.dy
            new_pos = Position(nx, ny)

            # High penalty for stepping on hazards unless it's a goal
            hazard_penalty = -50.0 if new_pos in hazard_set else 0.0

            # Distance heuristic (closer is better)
            dist = abs(nx - target.x) + abs(ny - target.y)
            score = -dist + hazard_penalty

            if score > best_score:
                best_score = score
                best_action = a

        return best_action
