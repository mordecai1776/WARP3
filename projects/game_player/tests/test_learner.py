# WARP2/projects/game_player/tests/test_learner.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/tests/test_learner.py
#  Used by   : pytest.
#  Uses      : projects/game_player/{learner,coded_arena,coded_session}.py.
#  Description:
#    The player learns a coded game by playing it, keeps what the game costs
#    to play, chooses games by what there is to learn for the cost, and can
#    be driven by hand in the panel.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them." "It should also train on what
#    resources said game takes."
# ============================================================================
from __future__ import annotations

from projects.game_player.coded_arena import turn, worth_playing
from projects.game_player.coded_session import CodedSession
from projects.game_player.learner import Learner

CORRIDOR = '''
class Game:
    def __init__(self, seed=0):
        self.x = 0
        self.t = 0
    def actions(self):
        return [] if self.done() else ["left", "right"]
    def step(self, action):
        self.x += 1 if action == "right" else -1
        self.t += 1
    def observe(self):
        return "".join("@" if i == self.x else "." for i in range(-3, 6))
    def done(self):
        return self.x >= 4 or self.x <= -2 or self.t >= 30
    def won(self):
        return self.x >= 4
    def score(self):
        return float(self.x)
'''


def _game():
    space = {}
    exec(CORRIDOR, space)
    return space["Game"]


def test_the_player_learns_to_win_and_keeps_what_it_costs(tmp_path):
    """Intention: from not knowing the way to winning nearly always, with its cost measured."""
    learner = Learner(tmp_path, "corridor")
    game = _game()
    for seed in range(60):
        learner.episode(game, seed, weigh=(seed == 0))
    said = learner.says()
    assert said["win_rate"] > 0.8
    assert learner.episode(game, 99, learning=False)["won"] is True
    cost = said["resources"]
    assert cost["seconds_per_step"] > 0 and cost["cpu_per_step"] >= 0 and cost["peak_kb"] > 0
    learner.save()
    assert Learner(tmp_path, "corridor").says()["episodes"] == 61


def test_cheaper_games_and_games_with_more_to_learn_come_first():
    """Intention: room to learn, for what a game costs to play."""
    new = {"episodes": 0}
    mastered = {"episodes": 200, "win_rate": 0.99, "resources": {"seconds_per_episode": 0.01}}
    slow = {"episodes": 200, "win_rate": 0.2, "resources": {"seconds_per_episode": 5.0}}
    quick = {"episodes": 200, "win_rate": 0.2, "resources": {"seconds_per_episode": 0.5}}
    assert worth_playing(quick) > worth_playing(slow)
    assert worth_playing(new) > worth_playing(slow)
    assert worth_playing(quick) > worth_playing(mastered) * 0.1


def test_a_turn_plays_a_coded_game_and_a_person_can_play_it_too(tmp_path):
    """Intention: the loop's turn and the panel's play both use the coded game itself."""
    home = tmp_path / "projects" / "game_builder" / "games"
    home.mkdir(parents=True)
    (home / "corridor.py").write_text(CORRIDOR)
    said = turn(tmp_path, tmp_path / "state", seconds=0.2, seed=1)
    assert said["status"] == "played" and said["game"] == "corridor" and said["episodes"] >= 1
    session = CodedSession.open(tmp_path, tmp_path / "state", "corridor")
    assert "right" in session.get_legend()["summary"]
    session.apply_action("right")
    assert session.steps == 1 and session.state.render_ascii().index("@") == 4
    assert "no move" in session.apply_action("up").message
    for _ in range(3):
        session.eye_step()
    session.reset()
    assert session.steps == 0 and not session.terminated
