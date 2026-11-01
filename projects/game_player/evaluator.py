# WARP2/projects/game_player/evaluator.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/evaluator.py
#  Used by   : projects/game_player/tests/test_player.py
#  Uses      : dataclasses
#              typing
#              projects/game_builder/generator.py
#              projects/game_player/observer.py
#              projects/game_player/policy.py
#  Description:
#    Measure reward, progress, survivability, and score across game steps.
#    Used by: Game Player Evaluation System Uses: Evaluates the performance of
#    a game-playing policy over multiple episodes. User Intention: To measure
#    reward, progress, survivability, and score across game steps.
#  User intention:
#    Measure reward, progress, survivability, and score across game steps.
#    (from: stated)
# ============================================================================
"""
Measure reward, progress, survivability, and score across game steps.
Used by: Game Player Evaluation System
Uses: Evaluates the performance of a game-playing policy over multiple episodes.
User Intention: To measure reward, progress, survivability, and score across game steps.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List, Dict

from projects.game_builder.generator import GameState
from projects.game_player.observer import Observer
from projects.game_player.policy import PlayPolicy


@dataclass
class SessionMetric:
    """Quantitative performance score of one game run."""
    steps_taken: int
    total_reward: float
    won: bool
    coins_collected: int
    hit_hazard: bool


class Evaluator:
    """Runs and measures gameplay performance across multiple episodes."""

    def __init__(self, observer: Observer | None = None) -> None:
        self.observer = observer or Observer()

    def run_episode(self, state: GameState, policy: PlayPolicy, max_steps: int = 50) -> SessionMetric:
        coins_collected = 0
        hit_hazard = False

        for _ in range(max_steps):
            if state.terminated:
                break
            obs = self.observer.observe(state)
            action = policy.select_action(obs)
            outcome = state.step(action)
            if outcome.message == "Collected coin":
                coins_collected += 1
            elif outcome.message == "Hit hazard":
                hit_hazard = True

        return SessionMetric(
            steps_taken=state.step_count,
            total_reward=state.total_score,
            won=state.won,
            coins_collected=coins_collected,
            hit_hazard=hit_hazard,
        )

    def evaluate_policy(self, make_state_fn, policy: PlayPolicy, episodes: int = 5) -> dict:
        results = [self.run_episode(make_state_fn(), policy) for _ in range(episodes)]
        wins = sum(1 for r in results if r.won)
        rewards = [r.total_reward for r in results]
        steps = [r.steps_taken for r in results]

        return {
            "episodes": episodes,
            "win_rate": wins / episodes if episodes else 0.0,
            "mean_reward": sum(rewards) / len(rewards) if rewards else 0.0,
            "mean_steps": sum(steps) / len(steps) if steps else 0.0,
        }
