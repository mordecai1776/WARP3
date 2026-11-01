# projects/game_player/tests/test_player.py
import pytest
from projects.game_builder.generator import LevelGenerator
from projects.game_player.observer import Observer
from projects.game_player.policy import PlayPolicy, FiringRule
from projects.game_player.evaluator import Evaluator
from projects.game_player.replay import ReplayMemory, EpisodeTrajectory, ReplayStep
from projects.game_builder.rules import RIGHT


def test_observer_perceptions():
    gen = LevelGenerator()
    state = gen.build_grid_level(width=6, height=6, wall_ratio=0.0, num_coins=1, num_hazards=1, seed=123)
    obs = Observer().observe(state)

    assert obs.player_pos is not None
    assert obs.goal_pos is not None
    assert obs.distance_to_goal > 0
    assert not obs.terminated
    assert not obs.won
    assert isinstance(obs.blocked_directions, dict)




def test_evaluator_and_replay_memory():
    gen = LevelGenerator()
    make_state = lambda: gen.build_grid_level(width=5, height=5, wall_ratio=0.0, num_coins=1, num_hazards=0, seed=7)
    policy = PlayPolicy(exploration_rate=0.0)
    evaluator = Evaluator()

    summary = evaluator.evaluate_policy(make_state, policy, episodes=2)
    assert summary["episodes"] == 2
    assert "win_rate" in summary
    assert "mean_reward" in summary

    # Replay
    mem = ReplayMemory(max_episodes=5)
    ep = EpisodeTrajectory(won=True, total_reward=10.0)
    ep.steps.append(ReplayStep(observation=evaluator.observer.observe(make_state()), action=RIGHT, reward=1.0, terminated=False))
    mem.record_episode(ep)
    assert len(mem.winning_episodes()) == 1





