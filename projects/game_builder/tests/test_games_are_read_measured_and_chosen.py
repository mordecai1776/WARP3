# WARP3/projects/game_builder/tests/test_games_are_read_measured_and_chosen.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/tests/test_games_are_read_measured_and_chosen.py
#  Used by   : pytest.
#  Uses      : projects/game_builder/{game_spec,game_measure,game_choice,
#              commission,cards,library}.py.
#  Description:
#    A found copy is read into its spec (by its code, and by a model when one
#    answers in JSON); the spec goes into the build work and a card that gains
#    one is commissioned again; a made game is measured by playing it; new
#    games and variants are chosen from what is on the shelf and measured.
#  User intention (Andrew, 2026-11-08 20:44): "try to make those games either
#    as good as it is seen or better." (BUILD_LOG 1466.)
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from projects.game_builder.cards import CardShelf, GameCard  # noqa: E402
from projects.game_builder.commission import Commission  # noqa: E402
from projects.game_builder.game_choice import NewGames, Variants, novelty  # noqa: E402
from projects.game_builder.game_measure import GameMeasure, measure_slug  # noqa: E402
from projects.game_builder.game_spec import CodeReading, SpecShelf, read_spec, spec_text  # noqa: E402

COPY = """import pygame
class PacMan:
    pass
class PowerPellet:
    pass
def tick(keys, man, ghosts):
    if keys[pygame.K_LEFT]: man.x -= 1
    if keys[pygame.K_RIGHT]: man.x += 1
    if keys[pygame.K_SPACE]: man.wait()
    if collide(man, ghosts): lives -= 1  # a ghost hit
    if lives <= 0: game_over = True
    score += 10
    if not pellets: win = True
"""


def test_a_copy_is_read_by_its_code():
    """Intention: keys become moves, classes become things, and the lines that hit, score, win and lose are rules."""
    spec = CodeReading.read(COPY)
    assert spec["actions"] == ["left", "right", "fire"]
    assert spec["things"] == ["pac man", "power pellet"]
    assert any("collide" in r for r in spec["rules"]) and any("score += 10" in s for s in spec["score_events"])
    assert any("win = True" in w for w in spec["win"]) and any("lives <= 0" in w for w in spec["lose"])


def test_a_models_reading_is_joined_and_one_that_is_not_json_is_said():
    """Intention: what a model adds stands after what the code shows; an answer without JSON is said, not used."""
    spec = read_spec("Pac-Man", COPY, ask=lambda p: 'Here: {"things": ["ghost"], "win": ["eat every pellet"]}')
    assert spec["things"] == ["pac man", "power pellet", "ghost"] and "eat every pellet" in spec["win"]
    assert "read by the model too" in spec["read"]
    plain = read_spec("Pac-Man", COPY, ask=lambda p: "I think it is a maze game.")
    assert "no JSON" in plain["read"] and plain["things"] == ["pac man", "power pellet"]
    broken = read_spec("Pac-Man", COPY, ask=lambda p: (_ for _ in ()).throw(OSError("down")))
    assert "could not be asked" in broken["read"]


def test_a_card_that_gains_a_spec_is_commissioned_again_with_it(tmp_path):
    """Intention: the builder is told every thing, move and rule the found copy has."""
    class _Store:
        def __init__(self):
            self.said = {}

        def current(self, subject=None, attr=None):
            return [{"value": self.said[subject]}] if subject in self.said else []

    class _Projects:
        def __init__(self):
            self.store, self.added = _Store(), []

        def add_area(self, project, area, intention, artifact=""):
            self.store.said[artifact] = intention
            self.added.append(intention)
            return {"artifact": artifact}

    projects = _Projects()
    card = GameCard(name="Pac-Man", description="Eat pellets.", source=COPY, url="found/pac_man.py", found_from="copy")
    commission = Commission(projects)
    assert commission.ensure(card)["made"] and not commission.ensure(card)["made"]
    words = spec_text(SpecShelf(tmp_path).put("pac_man", read_spec("Pac-Man", COPY)))
    assert commission.ensure(card, words)["made"] and "- actions: left; right; fire" in projects.added[-1]
    assert not commission.ensure(card, words)["made"]


class _Counter:
    """Intention: a small game where looking ahead wins - step "up" scores, "down" does not."""

    def __init__(self, seed=0):
        self.points, self.moves = 0, 0

    def actions(self):
        return ["up", "down"]

    def step(self, action):
        self.moves += 1
        self.points += 1 if action == "up" else 0

    def observe(self):
        return f"{self.points}/{self.moves}"

    def done(self):
        return self.moves >= 6

    def won(self):
        return self.points >= 6

    def score(self):
        return self.points


def test_a_made_game_is_measured_by_playing_it():
    """Intention: it runs, it has the copy's moves, room for skill shows when looking ahead beats chance."""
    got = GameMeasure(_Counter, "class Counter: up down", {"actions": ["up", "left"], "things": ["counter"]}, 0.0).run()
    parts = got["parts"]
    assert parts["runs"] == 1.0 and parts["actions"] == 0.5 and parts["things"] == 1.0
    assert parts["skill"] > 0.5 and got["won"]["ahead"] == got["games"] // 2
    assert 0.0 < got["measure"] <= 1.0


def test_a_coded_game_in_the_library_is_measured_against_its_spec(tmp_path):
    """Intention: the child's door measures a real coded game; one that does not exist is said."""
    got = measure_slug(ROOT, tmp_path, "catch", 0.0)
    assert got["status"] == "measured" and got["parts"]["runs"] == 1.0 and got["parts"]["actions"] is None
    assert measure_slug(ROOT, tmp_path, "no_such_game", 0.0)["status"] == "no such coded game"


def test_new_games_are_names_not_on_the_shelf(tmp_path):
    """Intention: a model's list becomes cards, without the games already there and without numbering."""
    shelf = CardShelf(tmp_path)
    shelf.put(GameCard(name="Snake", description="Grow."))
    made = NewGames(lambda p: "1. Snake\n2. Tetris\n- Lunar Lander\n\n3) Tetris").carded(shelf)
    assert [c.name for c in made] == ["Tetris", "Lunar Lander"]
    assert novelty({"things": ["ghost maze"]}, [{"things": ["ghost maze"]}]) == 0.0
    assert novelty({"things": ["paddle ball"]}, []) == 1.0


def test_a_game_that_measures_above_the_rest_gets_one_changed_rule(tmp_path):
    """Intention: the variant keeps the parent's copy, adds the changed rule, and the next goes to the least varied."""
    shelf = CardShelf(tmp_path)
    shelf.put(GameCard(name="Snake", description="Grow.", source=COPY, found_from="copy"))
    shelf.put(GameCard(name="Maze", description="Find the way."))
    assert Variants.worth_varying({}, shelf) == ""
    pick = Variants.worth_varying({"snake": 0.8, "maze": 0.4}, shelf)
    assert pick == "snake"
    card = Variants(lambda p: "The snake speeds up after each meal.\nmore").make(shelf, pick, {"rules": ["grow"]})
    assert card.name == "Snake variant 1" and card.source == COPY and card.description.endswith(
        "Changed rule: The snake speeds up after each meal.")
    assert Variants(lambda p: "").make(shelf, pick, {}) is None
