# projects/game_player/replay.py
"""Store game runs, learn from winning and losing sequences, and update play strategies."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from projects.game_builder.rules import GameAction
from projects.game_player.observer import Observation


@dataclass
class ReplayStep:
    observation: Observation
    action: GameAction
    reward: float
    terminated: bool


@dataclass
class EpisodeTrajectory:
    steps: List[ReplayStep] = field(default_factory=list)
    won: bool = False
    total_reward: float = 0.0


class ReplayMemory:
    """Stores game trajectories and samples winning transitions."""

    def __init__(self, max_episodes: int = 100) -> None:
        self.max_episodes = max_episodes
        self.episodes: List[EpisodeTrajectory] = []

    def record_episode(self, episode: EpisodeTrajectory) -> None:
        if len(self.episodes) >= self.max_episodes:
            self.episodes.pop(0)
        self.episodes.append(episode)

    def winning_episodes(self) -> List[EpisodeTrajectory]:
        return [ep for ep in self.episodes if ep.won]

    def winning_actions_at_distance(self, distance: int) -> List[GameAction]:
        actions: List[GameAction] = []
        for ep in self.winning_episodes():
            for s in ep.steps:
                if s.observation.distance_to_goal == distance:
                    actions.append(s.action)
        return actions
